"""Experiment harness.

For each (condition, repetition) the harness:

1. creates a fresh, marked research sub-directory and generates canaries;
2. starts the monitor as a *separate process* (so its CPU/RAM can be measured
   in isolation) and waits for its ``ready`` status record;
3. executes a plan of labelled synthetic operations, timestamping each one
   with ``time.time_ns()`` (same wall clock as the monitor's records);
4. stops the monitor via a stop-file (portable across Windows and Linux);
5. attributes logged alerts to operations post hoc, by canary id and time
   window, and stores per-trial ground truth and outcomes.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

from craion.canary.generator import generate_canaries
from craion.canary.registry import Registry
from craion.config import PROJECT_ROOT, Config
from craion.evaluation.operations import OPS, OpContext
from craion.evaluation.resources import ResourceSampler
from craion.logging.event_log import read_jsonl
from craion.monitoring.hashing import sha256_file
from craion.safety import SafetyError, assert_inside, ensure_research_directory, is_marked

# A plan step: (operation name, canary id or None for decoys, path suffix or None)
PlanStep = tuple[str, "str | None", "str | None"]
PlanBuilder = Callable[[Registry, random.Random], list[PlanStep]]


@dataclass
class Condition:
    experiment: str
    name: str
    variable: str
    value: Any
    gen: dict[str, Any]
    plan: PlanBuilder
    inter_op_delay_s: float | None = None
    idle_before_s: float = 0.0
    idle_after_s: float = 0.0
    measure_verify: bool = False
    extra: dict[str, Any] = field(default_factory=dict)
    v2_overrides: dict[str, Any] = field(default_factory=dict)
    pre_plan: "PlanBuilder | None" = None   # operations executed while the monitor is NOT running


@dataclass
class RunResult:
    trials: list[dict]
    events: list[dict]
    resources: list[dict]
    meta: dict


def _safe_rmtree(path: Path, research_root: Path) -> None:
    if not path.exists():
        return
    root = research_root.resolve()
    if root not in path.resolve().parents:
        raise SafetyError(f"Refusing to delete {path}: not inside {root}")
    if not is_marked(path):
        raise SafetyError(f"Refusing to delete {path}: missing research marker")
    shutil.rmtree(path)


def _wait_ready(events_path: Path, proc: subprocess.Popen, timeout: float) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Monitor exited early with code {proc.returncode}")
        for r in read_jsonl(events_path):
            if r.get("record_type") == "status" and r.get("status") == "ready":
                return r
        time.sleep(0.05)
    raise TimeoutError("Monitor did not become ready in time")


def run_condition(cfg: Config, cond: Condition, rep: int, out_root: Path, observer: str = "auto",
                  engine: str = "v1") -> RunResult:
    base_research = ensure_research_directory(cfg.research.directory)
    runs_root = ensure_research_directory(base_research / "runs")
    run_dir = runs_root / cond.experiment / cond.name / f"rep{rep}"
    _safe_rmtree(run_dir, base_research)
    ensure_research_directory(run_dir)

    raw_dir = out_root / "raw" / cond.experiment / cond.name / f"rep{rep}"
    raw_dir.mkdir(parents=True, exist_ok=True)
    events_path = raw_dir / "events.jsonl"
    stop_file = raw_dir / "STOP"
    for f in (events_path, stop_file):
        if f.exists():
            f.unlink()

    seed = cfg.canary.seed + 1000 * rep
    run_cfg = cfg.with_overrides(research={"directory": str(run_dir)},
                                 logging={"directory": str(raw_dir), "terminal_alerts": False},
                                 **({"v2": cond.v2_overrides} if cond.v2_overrides else {}))
    t0 = time.perf_counter()
    registry = generate_canaries(run_cfg, seed=seed, **cond.gen)
    gen_time = time.perf_counter() - t0

    verify_time = None
    if cond.measure_verify:
        t0 = time.perf_counter()
        for rec in registry:
            sha256_file(rec.path(run_dir))
        verify_time = time.perf_counter() - t0

    cfg_path = raw_dir / "run_config.yaml"
    cfg_path.write_text(yaml.safe_dump(run_cfg.raw, sort_keys=False), encoding="utf-8")

    env = dict(os.environ)
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "craion.cli", "--config", str(cfg_path), "monitor",
           "--events", str(events_path), "--stop-file", str(stop_file), "--quiet", "--observer", observer, "--engine", engine]
    ctx = OpContext(research_dir=run_dir, scratch_dir=run_cfg.research.scratch_dir)
    trials: list[dict] = []
    if cond.pre_plan is not None:
        pre = cond.pre_plan(registry, random.Random(seed + 7))
        trials += _execute(pre, registry, run_dir, run_cfg, ctx, 0.0, phase="offline", start_index=0)
    startup_retries = 0
    while True:
        spawn_ns = time.time_ns()
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            ready = _wait_ready(events_path, proc, cfg.experiments.startup_timeout_s * (1 + startup_retries))
            break
        except (TimeoutError, RuntimeError) as exc:
            # A monitor that fails to start is a harness problem, not a measurement: record it,
            # discard that attempt and retry once with a doubled timeout (seen once in a Windows VM).
            proc.kill()
            proc.communicate()
            with (raw_dir / "startup_failures.txt").open("a", encoding="utf-8") as fh:
                fh.write(f"{time.time_ns()} attempt {startup_retries + 1}: {exc}\n")
            if startup_retries >= 1:
                raise
            startup_retries += 1
            if events_path.exists():
                events_path.unlink()
    sampler: ResourceSampler | None = None
    try:
        sampler = ResourceSampler(proc.pid, cfg.experiments.resource_sample_interval_s)
        sampler.start()
        sampler.mark("idle_start")
        time.sleep(max(cond.idle_before_s, 0.2))
        sampler.mark("ops_start")

        rng = random.Random(seed)
        plan = cond.plan(registry, rng)
        delay = cfg.experiments.inter_op_delay_s if cond.inter_op_delay_s is None else cond.inter_op_delay_s
        trials += _execute(plan, registry, run_dir, run_cfg, ctx, delay, phase="online", start_index=len(trials))
        sampler.mark("ops_end")
        time.sleep(cfg.experiments.settle_time_s + cond.idle_after_s)
        sampler.mark("settle_end")
    finally:
        if sampler is not None:
            sampler.stop()
        stop_file.write_text("stop", encoding="utf-8")
        try:
            _, err = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            _, err = proc.communicate()
        if proc.returncode not in (0, None):
            (raw_dir / "monitor_stderr.txt").write_bytes(err or b"")

    records = read_jsonl(events_path)
    events = [r for r in records if r.get("record_type") == "event"]
    status = [r for r in records if r.get("record_type") == "status"]
    stopped = next((s for s in status if s.get("status") == "stopped"), {})
    attributed = attribute(trials, events, cfg.experiments.detection_deadline_s)
    targeted = {t["canary_id"] for t in trials if t["canary_id"]}
    spurious = [e for e in events if e.get("alert") and e.get("canary_id") not in targeted]

    resources = []
    if sampler is not None:
        marks = dict((label, ts) for ts, label in sampler.marks)
        for s in sampler.samples:
            phase = "idle" if s["ts_ns"] < marks.get("ops_start", 0) else (
                "ops" if s["ts_ns"] < marks.get("ops_end", 1 << 62) else "settle")
            resources.append({**s, "phase": phase})
        cpu_seconds = (sampler.cpu_times_end - sampler.cpu_times_start
                       if sampler.cpu_times_end is not None and sampler.cpu_times_start is not None else None)
    else:
        cpu_seconds = None

    tag = {"experiment": cond.experiment, "condition": cond.name, "variable": cond.variable,
           "value": cond.value, "rep": rep, "engine": engine}
    for t in attributed:
        t.update(tag)
    for e in events:
        e.update(tag)
    for r in resources:
        r.update(tag)
    meta = {
        **tag,
        "seed": seed,
        "n_canaries": len(registry),
        "total_canary_bytes": sum(r.size_bytes for r in registry),
        "mean_canary_bytes": (sum(r.size_bytes for r in registry) / len(registry)) if len(registry) else None,
        "generation_time_s": gen_time,
        "verify_all_time_s": verify_time,
        "monitor_startup_s": ready.get("startup_s"),
        "monitor_ready_after_spawn_s": (ready["ts_ns"] - spawn_ns) / 1e9,
        "n_trials": len(trials),
        "n_events": len(events),
        "n_alerts": sum(1 for e in events if e.get("alert")),
        "n_spurious_alerts": len(spurious),
        "monitor_stats": stopped.get("stats", {}),
        "monitor_cpu_seconds": cpu_seconds,
        "monitor_returncode": proc.returncode,
        "monitor_startup_retries": startup_retries,
    }
    _safe_rmtree(run_dir, base_research)  # disposable data; regenerable from the seed
    return RunResult(attributed, events, resources, meta)


def alert_time_ns(e: dict) -> int:
    """Time the alert record was emitted (after hashing).

    Uses the monitor's ``emitted_ts_ns`` when present; for datasets recorded
    before that field existed it is reconstructed from two measured values:
    observation time ``ts_ns`` plus in-handler ``processing_time_s``.
    """
    v = e.get("emitted_ts_ns")
    if v is not None and not (isinstance(v, float) and v != v):
        return int(v)
    return int(e["ts_ns"] + float(e.get("processing_time_s") or 0.0) * 1e9)


def _execute(plan: list[PlanStep], registry: Registry, run_dir: Path, run_cfg: Config, ctx: OpContext,
             delay: float, phase: str, start_index: int) -> list[dict]:
    """Run plan steps; return trial records with ground truth and timestamps."""
    out = []
    for k, (op_name, cid, suffix) in enumerate(plan):
        i = start_index + k
        spec = OPS[op_name]
        if cid is not None:
            rec = registry.get(cid)
            path = rec.path(run_dir)
            if suffix == "@scratch":
                path = run_cfg.research.scratch_dir / path.name
            elif suffix:
                path = path.with_name(path.name + suffix)
        else:
            rec = None
            path = run_cfg.research.canary_dir / f"decoy_{i:05d}.txt"
        assert_inside(path, run_dir)
        start = time.time_ns()
        error = None
        try:
            spec.func(path, ctx)
        except OSError as exc:
            error = f"{type(exc).__name__}: {exc}"
        end = time.time_ns()
        out.append({
            "trial": i, "op": op_name, "label": spec.label, "phase": phase,
            "expected_types": "|".join(spec.expected_types),
            "canary_id": cid, "file_format": rec.file_format if rec else "txt",
            "category": rec.category if rec else "decoy",
            "size_bytes": rec.size_bytes if rec else None,
            "path_suffix": suffix, "op_start_ns": start, "op_end_ns": end,
            "op_duration_s": (end - start) / 1e9, "op_error": error,
        })
        if delay:
            time.sleep(delay)
    return out


def attribute(trials: list[dict], events: list[dict], deadline_s: float) -> list[dict]:
    """Attribute monitor events to trials by canary id and time window.

    Window membership uses the observation time (``ts_ns``); latency and the
    deadline use the alert emission time (see ``alert_time_ns``).
    """
    by_canary: dict[str, list[dict]] = {}
    for e in events:
        by_canary.setdefault(e.get("canary_id"), []).append(e)
    for evs in by_canary.values():
        evs.sort(key=lambda e: e["ts_ns"])

    starts: dict[str, list[int]] = {}
    for t in trials:
        if t["canary_id"]:
            starts.setdefault(t["canary_id"], []).append(t["op_start_ns"])

    out = []
    for t in trials:
        t = dict(t)
        evs: list[dict] = []
        if t["canary_id"]:
            later = [s for s in starts[t["canary_id"]] if s > t["op_start_ns"]]
            win_end = min(later) if later else 1 << 63
            evs = [e for e in by_canary.get(t["canary_id"], []) if t["op_start_ns"] <= e["ts_ns"] < win_end]
        alerts = [e for e in evs if e.get("alert")]
        timely = sorted((e for e in alerts if (alert_time_ns(e) - t["op_end_ns"]) / 1e9 <= deadline_s),
                        key=alert_time_ns)
        first = timely[0] if timely else None
        observed = sorted({e["event_type"] for e in evs})
        expected = set(filter(None, t["expected_types"].split("|")))
        t.update({
            "n_events": len(evs),
            "n_alerts": len(alerts),
            "predicted": int(bool(timely)),
            "detected": bool(timely) if t["label"] == 1 else None,
            "latency_s": (alert_time_ns(first) - t["op_end_ns"]) / 1e9 if first else None,
            "latency_from_start_s": (alert_time_ns(first) - t["op_start_ns"]) / 1e9 if first else None,
            "delivery_latency_s": (first["ts_ns"] - t["op_end_ns"]) / 1e9 if first else None,
            "observed_types": "|".join(observed),
            "type_correct": bool(expected & set(observed)) if expected else None,
            "duplicate_alerts": max(0, len(alerts) - 1),
            "first_processing_s": first.get("processing_time_s") if first else None,
            "first_hash_time_s": first.get("hash_time_s") if first else None,
            "late_alerts": len(alerts) - len(timely),
        })
        out.append(t)
    return out
