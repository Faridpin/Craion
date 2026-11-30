"""Run experiments and persist their datasets."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

from craion.config import Config
from craion.evaluation import sysinfo
from craion.evaluation.experiments import DESCRIPTIONS, EXPERIMENTS
from craion.evaluation.harness import run_condition

EVENT_COLUMNS = ["experiment", "condition", "variable", "value", "rep", "event_seq", "ts_ns", "emitted_ts_ns", "canary_id",
                 "file_format", "raw_event_type", "event_type", "integrity_changed", "alert",
                 "current_size", "previous_size", "hash_time_s", "processing_time_s", "error",
                 "process", "user", "engine", "severity", "incident_id", "source", "merged_events",
                 "queue_delay_s", "matched_by"]


def run_experiment(cfg: Config, exp_id: str, reps: int | None = None, out_root: Path | None = None,
                   observer: str = "auto", progress: bool = True, engine: str = "v1", seed: int | None = None) -> Path:
    exp_id = exp_id.upper()
    if seed is not None:
        cfg = cfg.with_overrides(canary={"seed": seed})
    if exp_id not in EXPERIMENTS:
        raise ValueError(f"Unknown experiment {exp_id}; choose from {sorted(EXPERIMENTS)}")
    reps = reps or cfg.experiments.repetitions
    out_root = out_root or cfg.experiments.output_directory
    out_dir = out_root / exp_id
    out_dir.mkdir(parents=True, exist_ok=True)

    trials, events, resources, runs = [], [], [], []
    t_start = time.time()
    conditions = EXPERIMENTS[exp_id]()
    for cond in conditions:
        for rep in range(reps):
            if progress:
                print(f"[{exp_id}] {cond.name} rep {rep + 1}/{reps} ...", flush=True)
            res = run_condition(cfg, cond, rep, out_root, observer=observer, engine=engine)
            trials += res.trials
            events += res.events
            resources += res.resources
            runs.append(res.meta)

    pd.DataFrame(trials).to_csv(out_dir / "trials.csv", index=False)
    ev = pd.DataFrame(events)
    if not ev.empty:
        ev = ev[[c for c in EVENT_COLUMNS if c in ev.columns]]
    ev.to_csv(out_dir / "events.csv", index=False)
    pd.DataFrame(resources).to_csv(out_dir / "resources.csv", index=False)
    runs_df = pd.DataFrame(runs)
    runs_df["monitor_stats"] = runs_df["monitor_stats"].apply(json.dumps)
    runs_df.to_csv(out_dir / "runs.csv", index=False)
    meta = {
        "experiment": exp_id,
        "description": DESCRIPTIONS[exp_id],
        "repetitions": reps,
        "conditions": [{"name": c.name, "variable": c.variable, "value": c.value, "generation": c.gen,
                        "inter_op_delay_s": c.inter_op_delay_s if c.inter_op_delay_s is not None
                        else cfg.experiments.inter_op_delay_s,
                        "idle_before_s": c.idle_before_s} for c in conditions],
        "observer": observer,
        "engine": engine,
        "v2_settings": vars(cfg.v2) if engine == "v2" else None,
        "detection_deadline_s": cfg.experiments.detection_deadline_s,
        "settle_time_s": cfg.experiments.settle_time_s,
        "base_seed": cfg.canary.seed,
        "started_at_unix": t_start,
        "duration_s": time.time() - t_start,
        "system": sysinfo.collect(),
    }
    (out_dir / "experiment_meta.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    return out_dir
