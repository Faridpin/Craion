"""Compute metrics and summary tables from experiment datasets."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from craion.evaluation.harness import attribute
from craion.evaluation.metrics import classification, latency_stats, mean_ci, reliability


def _clean(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def load_experiment(d: Path) -> dict[str, pd.DataFrame]:
    out = {}
    for name in ("trials", "runs", "resources", "events"):
        p = d / f"{name}.csv"
        try:
            out[name] = pd.read_csv(p, low_memory=False) if p.is_file() else pd.DataFrame()
        except pd.errors.EmptyDataError:
            out[name] = pd.DataFrame()
    return out


def _per_rep(trials: pd.DataFrame, fn) -> list[float | None]:
    return [fn(g) for _, g in trials.groupby("rep")]


def summarize_condition(trials: pd.DataFrame, runs: pd.DataFrame, res: pd.DataFrame, events: pd.DataFrame) -> dict:
    s: dict[str, Any] = {}
    if not trials.empty:
        s["classification"] = classification(trials)
        s["per_rep"] = {
            "recall": mean_ci(_per_rep(trials, lambda g: classification(g)["recall"])),
            "precision": mean_ci(_per_rep(trials, lambda g: classification(g)["precision"])),
            "fpr": mean_ci(_per_rep(trials, lambda g: classification(g)["fpr"])),
            "median_latency_ms": mean_ci(_per_rep(
                trials, lambda g: (g.loc[g.label == 1, "latency_s"].median() * 1e3)
                if g.loc[g.label == 1, "latency_s"].notna().any() else None)),
        }
        pos = trials[trials.label == 1]
        s["latency_ms"] = latency_stats((pos["latency_s"] * 1e3).tolist())
        s["latency_from_start_ms"] = latency_stats((pos["latency_from_start_s"] * 1e3).tolist())
        s["op_duration_ms"] = latency_stats((pos["op_duration_s"] * 1e3).tolist())
        s["reliability"] = reliability(trials)
        s["late_alerts"] = int(trials["late_alerts"].sum())
    if not runs.empty:
        s["runs"] = {k: mean_ci(runs[k].tolist()) for k in
                     ("generation_time_s", "verify_all_time_s", "monitor_startup_s", "monitor_ready_after_spawn_s",
                      "n_events", "n_alerts", "n_spurious_alerts", "monitor_cpu_seconds", "mean_canary_bytes",
                      "n_canaries") if k in runs}
        s["runs"]["n_reps"] = int(len(runs))
        s["runs"]["monitor_nonzero_exit"] = int((runs["monitor_returncode"].fillna(0) != 0).sum())
    if not res.empty:
        rr = {}
        for phase, g in res.groupby("phase"):
            per = g.groupby("rep").agg(cpu=("cpu_percent", "mean"), rss=("rss_bytes", "mean"),
                                       rss_max=("rss_bytes", "max"), cpu_max=("cpu_percent", "max"))
            rr[phase] = {"cpu_percent_mean": mean_ci(per["cpu"].tolist()),
                         "cpu_percent_max": float(per["cpu_max"].max()),
                         "rss_mb_mean": mean_ci((per["rss"] / 2**20).tolist()),
                         "rss_mb_max": float(per["rss_max"].max() / 2**20),
                         "n_samples": int(len(g))}
        s["resources"] = rr
    if not events.empty:
        s["event_processing_ms"] = latency_stats((events["processing_time_s"] * 1e3).tolist())
        hashed = events.loc[events["hash_time_s"] > 0, "hash_time_s"]
        s["event_hash_ms"] = latency_stats((hashed * 1e3).tolist())
        s["event_types"] = events["event_type"].value_counts().to_dict()
        s["events_with_error"] = int(events["error"].notna().sum())
    return s


def breakdown(trials: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    rows = []
    for key, g in trials.groupby(by):
        key = key if isinstance(key, tuple) else (key,)
        c = classification(g)
        lat = latency_stats((g.loc[g.label == 1, "latency_s"] * 1e3).tolist())
        rows.append({**dict(zip(by, key)), "n": len(g), "label": int(g.label.iloc[0]) if g.label.nunique() == 1 else None,
                     "alert_rate": float(g.predicted.mean()), "recall": c["recall"], "fpr": c["fpr"],
                     "mean_alerts": float(g.n_alerts.mean()), "mean_events": float(g.n_events.mean()),
                     "type_correct_rate": float(g.type_correct.dropna().astype(bool).mean())
                     if g.type_correct.notna().any() else None,
                     "latency_median_ms": lat["median"], "latency_p95_ms": lat["p95"],
                     "observed_types": "; ".join(sorted(set("|".join(g.observed_types.fillna("")).split("|")) - {""}))})
    return pd.DataFrame(rows)


_ATTR_COLS = ["n_events", "n_alerts", "predicted", "detected", "latency_s", "latency_from_start_s",
              "delivery_latency_s", "observed_types", "type_correct", "duplicate_alerts", "first_processing_s",
              "first_hash_time_s", "late_alerts"]


def reattribute(trials: pd.DataFrame, events: pd.DataFrame, deadline_s: float) -> pd.DataFrame:
    """Recompute trial outcomes from the raw trial and event tables (idempotent).

    Keeps a single source of truth: outcomes always derive from recorded
    timestamps with the current attribution rules. Grouped per (condition, rep)
    because canary ids repeat across conditions that share a seed.
    """
    if trials.empty:
        return trials
    base = trials.drop(columns=[c for c in _ATTR_COLS if c in trials.columns])
    out = []
    for (cond, rep), tg in base.groupby(["condition", "rep"], sort=False):
        eg = events[(events["condition"] == cond) & (events["rep"] == rep)] if not events.empty else events
        tl = tg.to_dict("records")
        for t in tl:
            t["expected_types"] = "" if pd.isna(t.get("expected_types")) else str(t["expected_types"])
            t["canary_id"] = None if pd.isna(t.get("canary_id")) else t["canary_id"]
        el = eg.to_dict("records") if not eg.empty else []
        for e in el:
            e["alert"] = bool(e.get("alert")) if not pd.isna(e.get("alert")) else False
        out += attribute(tl, el, deadline_s)
    return pd.DataFrame(out)


def analyze_experiment(d: Path) -> dict:
    data = load_experiment(d)
    trials, runs, res, events = data["trials"], data["runs"], data["resources"], data["events"]
    meta = json.loads((d / "experiment_meta.json").read_text(encoding="utf-8"))
    if not trials.empty:
        trials = reattribute(trials, events, float(meta.get("detection_deadline_s", 5.0)))
        trials.to_csv(d / "trials.csv", index=False)
    out: dict[str, Any] = {"meta": {k: meta[k] for k in ("experiment", "description", "repetitions",
                                                         "detection_deadline_s", "observer") if k in meta},
                           "conditions": {}}
    names = runs["condition"].unique().tolist() if not runs.empty else []
    for cond in names:
        sel = lambda df: df[df["condition"] == cond] if not df.empty and "condition" in df else pd.DataFrame()
        out["conditions"][cond] = summarize_condition(sel(trials), sel(runs), sel(res), sel(events))
        out["conditions"][cond]["value"] = runs.loc[runs.condition == cond, "value"].iloc[0]
    if not trials.empty:
        tables = d / "tables"
        tables.mkdir(exist_ok=True)
        if "op" in trials:
            breakdown(trials, ["condition", "op"]).to_csv(tables / "by_condition_op.csv", index=False)
        if trials["file_format"].nunique() > 1:
            breakdown(trials, ["file_format", "op"]).to_csv(tables / "by_format_op.csv", index=False)
            breakdown(trials, ["file_format"]).to_csv(tables / "by_format.csv", index=False)
    return out


def analyze_all(root: Path) -> dict:
    summary: dict[str, Any] = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "experiment_meta.json").is_file()):
        summary[d.name] = analyze_experiment(d)
    sysfile = next((root / d / "experiment_meta.json" for d in summary), None)
    if sysfile:
        summary["_system"] = json.loads(sysfile.read_text(encoding="utf-8")).get("system")
    (root / "summary.json").write_text(json.dumps(_clean(summary), indent=2, default=str), encoding="utf-8")
    return summary
