"""CRAION command-line interface.

Examples
--------
    craion generate                    # create canaries from config/default.yaml
    craion list                        # show registered canaries
    craion verify                      # integrity check against registered hashes
    craion monitor --duration 60       # monitor (Ctrl+C to stop)
    craion stats                       # statistics from the events log
    craion export --out events.csv     # export events log to CSV
    craion experiment A B --reps 5     # run safe baseline experiments
    craion analyze                     # compute metrics -> results/baseline/summary.json
    craion report                      # figures + reports/baseline_report.md
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from craion import __version__
from craion.config import ConfigError, load_config
from craion.safety import SafetyError


def _cmd_generate(cfg, a) -> int:
    from craion.canary.generator import generate_canaries

    if cfg.registry_path.exists() and not a.force:
        print(f"Registry already exists at {cfg.registry_path}. Use --force to regenerate.", file=sys.stderr)
        return 2
    if a.force and cfg.registry_path.exists():
        cfg.registry_path.unlink()
    reg = generate_canaries(cfg, formats=a.formats, quantity_per_format=a.quantity,
                            target_size_bytes=a.size, seed=a.seed)
    print(f"Generated {len(reg)} canaries in {cfg.research.canary_dir}")
    print(f"Registry: {cfg.registry_path}")
    return 0


def _cmd_list(cfg, a) -> int:
    from craion.canary.generator import load_registry

    reg = load_registry(cfg)
    print(f"{'id':10} {'format':6} {'category':12} {'size':>10}  sha256[:16]       path")
    for r in reg:
        print(f"{r.canary_id[:8]:10} {r.file_format:6} {r.category:12} {r.size_bytes:>10}  {r.sha256[:16]}  {r.relative_path}")
    print(f"\n{len(reg)} registered canaries")
    return 0


def _cmd_verify(cfg, a) -> int:
    from craion.canary.generator import load_registry
    from craion.monitoring.hashing import try_hash

    reg = load_registry(cfg)
    bad = 0
    for r in reg:
        digest, size, _, err = try_hash(r.path(reg.research_dir))
        state = "OK" if digest == r.sha256 else ("MISSING" if err == "not_found" else "CHANGED" if digest else f"ERROR {err}")
        if state != "OK":
            bad += 1
        if state != "OK" or a.verbose:
            print(f"{state:8} {r.canary_id[:8]} {r.relative_path}")
    print(f"{len(reg) - bad}/{len(reg)} canaries intact")
    return 1 if bad else 0


def _cmd_monitor(cfg, a) -> int:
    from craion.canary.generator import load_registry
    from craion.logging.event_log import setup_error_logging
    from craion.monitoring.monitor import CanaryMonitor

    if a.quiet:
        cfg = cfg.with_overrides(logging={"terminal_alerts": False})
    engine = a.engine or cfg.monitoring.engine
    setup_error_logging(cfg.logging.errors_path, cfg.logging.level)
    reg = load_registry(cfg)
    events = Path(a.events) if a.events else None
    if engine == "v1":
        mon = CanaryMonitor(cfg, reg, events_path=events, observer_kind=a.observer)
    else:
        from craion.monitoring.engine_v2 import CanaryMonitorV2
        mon = CanaryMonitorV2(cfg, reg, events_path=events, observer_kind=a.observer)
    if not a.quiet:
        print(f"CRAION {__version__} [{engine} engine] monitoring {len(reg)} canaries under {reg.research_dir}")
        print(f"Events log: {mon.events_path}  (Ctrl+C to stop)")
    stats = mon.run(duration_s=a.duration, stop_file=Path(a.stop_file) if a.stop_file else None)
    if not a.quiet:
        print(f"Stopped. stats={stats}")
    return 0


def _events_path(cfg, a) -> Path:
    return Path(a.events) if getattr(a, "events", None) else cfg.logging.events_path


def _cmd_stats(cfg, a) -> int:
    from craion.logging.event_log import read_jsonl

    recs = [r for r in read_jsonl(_events_path(cfg, a)) if r.get("record_type") == "event"]
    if not recs:
        print("No events recorded.")
        return 0
    types = Counter(r["event_type"] for r in recs)
    alerts = sum(1 for r in recs if r.get("alert"))
    canaries = len({r["canary_id"] for r in recs})
    proc = [r["processing_time_s"] for r in recs]
    print(f"events={len(recs)} alerts={alerts} distinct_canaries={canaries}")
    print("by type: " + ", ".join(f"{k}={v}" for k, v in types.most_common()))
    print(f"processing time per event: mean={sum(proc) / len(proc) * 1e3:.3f} ms max={max(proc) * 1e3:.3f} ms")
    print("process/user attribution: unavailable (not exposed by the monitoring backend)")
    return 0


def _cmd_export(cfg, a) -> int:
    from craion.logging.event_log import export_events_csv, read_jsonl

    n = export_events_csv(read_jsonl(_events_path(cfg, a)), Path(a.out))
    print(f"Exported {n} events to {a.out}")
    return 0


def _cmd_experiment(cfg, a) -> int:
    from craion.evaluation.runner import run_experiment

    from craion.evaluation.experiments import EXPERIMENTS

    if a.ids == ["all"]:
        ids = ["A", "B", "C", "D", "E", "F", "G"]
    elif a.ids == ["final"]:
        ids = sorted(k for k in EXPERIMENTS if k.startswith("V"))
    else:
        ids = a.ids
    out = Path(a.out).resolve() if a.out else None
    for exp in ids:
        d = run_experiment(cfg, exp, reps=a.reps, out_root=out, observer=a.observer,
                           engine=a.engine or cfg.monitoring.engine, seed=a.seed)
        print(f"[{exp}] results written to {d}")
    return 0


def _cmd_analyze(cfg, a) -> int:
    from craion.evaluation.analysis import analyze_all

    root = Path(a.results).resolve() if a.results else cfg.experiments.output_directory
    summary = analyze_all(root)
    print(json.dumps({k: list(v.keys()) if isinstance(v, dict) else v for k, v in summary.items()}, indent=1))
    print(f"Summary written to {root / 'summary.json'}")
    return 0


def _cmd_report(cfg, a) -> int:
    from craion.reporting.report import build_report

    root = Path(a.results).resolve() if a.results else cfg.experiments.output_directory
    path = build_report(root, Path(a.out).resolve() if a.out else None,
                        findings=Path(a.findings).resolve() if a.findings else None)
    print(f"Report written to {path}")
    return 0


def _cmd_compare(cfg, a) -> int:
    from craion.reporting.compare import build_comparison

    if len(a.results) != len(a.names):
        print("error: --results and --names need the same number of entries", file=sys.stderr)
        return 2
    roots = {n: Path(r).resolve() for n, r in zip(a.names, a.results)}
    notes = Path(a.notes).read_text(encoding="utf-8") if a.notes else ""
    path = build_comparison(roots, Path(a.out).resolve(), notes)
    print(f"Comparison written to {path}")
    return 0


def _cmd_compare_engines(cfg, a) -> int:
    from craion.reporting.v2_report import build_v2_report

    notes = Path(a.notes).read_text(encoding="utf-8") if a.notes else ""
    path = build_v2_report(Path(a.results).resolve(), Path(a.out).resolve(), notes)
    print(f"v1 vs v2 report written to {path}")
    return 0


def _cmd_sysinfo(cfg, a) -> int:
    from craion.evaluation.sysinfo import collect

    print(json.dumps(collect(), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="craion", description="CRAION canary-based detection research prototype")
    p.add_argument("--config", help="path to YAML config (default: config/default.yaml)")
    p.add_argument("--version", action="version", version=f"craion {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="generate canary files and registry")
    g.add_argument("--formats", nargs="+", choices=["pdf", "docx", "xlsx", "txt"])
    g.add_argument("--quantity", type=int, help="files per format")
    g.add_argument("--size", type=int, help="target size in bytes")
    g.add_argument("--seed", type=int)
    g.add_argument("--force", action="store_true", help="overwrite an existing registry")
    g.set_defaults(func=_cmd_generate)

    sub.add_parser("list", help="list registered canaries").set_defaults(func=_cmd_list)

    v = sub.add_parser("verify", help="verify canary integrity against registered hashes")
    v.add_argument("-v", "--verbose", action="store_true")
    v.set_defaults(func=_cmd_verify)

    m = sub.add_parser("monitor", help="start the monitoring agent")
    m.add_argument("--duration", type=float, help="seconds to run (default: until Ctrl+C)")
    m.add_argument("--events", help="events JSONL path (default from config)")
    m.add_argument("--stop-file", help="stop when this file appears (used by the harness)")
    m.add_argument("--observer", choices=["auto", "polling"], default="auto")
    m.add_argument("--engine", choices=["v1", "v2"], help="detection engine (default from config)")
    m.add_argument("--quiet", action="store_true")
    m.set_defaults(func=_cmd_monitor)

    s = sub.add_parser("stats", help="statistics from an events log")
    s.add_argument("--events")
    s.set_defaults(func=_cmd_stats)

    e = sub.add_parser("export", help="export events log to CSV")
    e.add_argument("--events")
    e.add_argument("--out", required=True)
    e.set_defaults(func=_cmd_export)

    x = sub.add_parser("experiment", help="run safe synthetic experiments")
    x.add_argument("ids", nargs="+", help="experiment ids (A-G baseline, V1-V6 final), 'all' or 'final'")
    x.add_argument("--reps", type=int, help="repetitions per condition (default from config)")
    x.add_argument("--out", help="output root (default experiments.output_directory)")
    x.add_argument("--observer", choices=["auto", "polling"], default="auto")
    x.add_argument("--engine", choices=["v1", "v2"], help="detection engine (default from config)")
    x.add_argument("--seed", type=int, help="override the base seed (final evaluation uses unseen seeds)")
    x.set_defaults(func=_cmd_experiment)

    an = sub.add_parser("analyze", help="compute metrics from experiment datasets")
    an.add_argument("--results")
    an.set_defaults(func=_cmd_analyze)

    r = sub.add_parser("report", help="generate figures and the Markdown report")
    r.add_argument("--results")
    r.add_argument("--out")
    r.add_argument("--findings", help="Markdown file with the researcher's interpretation to append")
    r.set_defaults(func=_cmd_report)

    c = sub.add_parser("compare", help="compare result sets from different platforms")
    c.add_argument("--results", nargs="+", required=True)
    c.add_argument("--names", nargs="+", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--notes", help="Markdown file appended to the comparison")
    c.set_defaults(func=_cmd_compare)

    ce = sub.add_parser("compare-engines", help="v1 vs v2 report from results/final/<platform>/{v1,v2}")
    ce.add_argument("--results", default="results/final")
    ce.add_argument("--out", default="reports/v2_comparison.md")
    ce.add_argument("--notes", help="Markdown file appended to the report")
    ce.set_defaults(func=_cmd_compare_engines)

    sub.add_parser("sysinfo", help="print software/hardware information").set_defaults(func=_cmd_sysinfo)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
        return int(args.func(cfg, args) or 0)
    except (ConfigError, SafetyError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
