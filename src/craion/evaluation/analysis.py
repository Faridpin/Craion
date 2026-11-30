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
              "first_hash_time_s", "late_alerts", "covered", "expected_observed", "eventually_alerted", "seq_len"]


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


def _alert_time(e: pd.Series) -> float:
    v = e.get("emitted_ts_ns")
    if v is not None and not pd.isna(v):
        return float(v)
    return float(e["ts_ns"]) + float(e.get("processing_time_s") or 0.0) * 1e9


def event_and_sequence_metrics(trials: pd.DataFrame, events: pd.DataFrame, deadline_s: float) -> pd.DataFrame:
    """Improvement I6: metrics that do not depend on splitting time into per-operation windows.

    Adds per-trial columns:

    * ``covered``: within [op start, op end + deadline] the canary has an alert, or an event that
      belongs to an incident that raised an alert (v2 merges related events into one incident);
    * ``expected_observed``: an event of an expected type was recorded for the canary in that interval;
    * ``eventually_alerted``: any alert for the canary after the operation started, before the
      monitor stopped (detects late recovery, e.g. by the v2 integrity sweep);
    * ``seq_id`` / ``seq_len``: operation sequence on the same canary in the same run.
    """
    if trials.empty:
        return trials
    t = trials.copy()
    for c in ("covered", "expected_observed", "eventually_alerted"):
        t[c] = np.nan
    t["seq_len"] = t.groupby(["condition", "rep", "canary_id"], dropna=False)["trial"].transform("count")
    if events.empty:
        t.loc[t.label == 1, ["covered", "expected_observed", "eventually_alerted"]] = 0
        return t
    ev = events.copy()
    ev["alert_ns"] = ev.apply(_alert_time, axis=1)
    ev["alert"] = ev["alert"].fillna(False).astype(bool)
    has_inc = "incident_id" in ev.columns
    for (cond, rep), g in t.groupby(["condition", "rep"]):
        e = ev[(ev.condition == cond) & (ev.rep == rep)]
        alerted_inc = set(e.loc[e.alert & e["incident_id"].notna(), "incident_id"]) if has_inc else set()
        by_c = {k: v for k, v in e.groupby("canary_id")}
        for idx, row in g.iterrows():
            if pd.isna(row.canary_id):
                continue
            ec = by_c.get(row.canary_id)
            if ec is None:
                t.loc[idx, ["covered", "expected_observed", "eventually_alerted"]] = 0
                continue
            start, end = row.op_start_ns, row.op_end_ns + deadline_s * 1e9
            win = ec[(ec.ts_ns >= start) & (ec.alert_ns <= end)]
            cov = bool(win.alert.any()) or (has_inc and bool(win["incident_id"].isin(alerted_inc).any()))
            exp = set(filter(None, str(row.expected_types or "").replace("nan", "").split("|")))
            t.loc[idx, "covered"] = int(cov)
            t.loc[idx, "expected_observed"] = int(bool(exp & set(win.event_type))) if exp else np.nan
            t.loc[idx, "eventually_alerted"] = int(bool(ec[(ec.ts_ns >= start) & ec.alert].shape[0]))
    return t


def sequence_summary(t: pd.DataFrame, events: pd.DataFrame, deadline_s: float) -> dict:
    """Sequence-level detection: one unit = all operations on one canary in one run (I6)."""
    seq = t[(t.label == 1) & t.canary_id.notna() & (t.seq_len > 1)]
    if seq.empty or events.empty:
        return {"n_sequences": 0}
    ev = events.copy()
    ev["alert_ns"] = ev.apply(_alert_time, axis=1)
    ev["alert"] = ev["alert"].fillna(False).astype(bool)
    rows = []
    for (cond, rep, cid), g in seq.groupby(["condition", "rep", "canary_id"]):
        e = ev[(ev.condition == cond) & (ev.rep == rep) & (ev.canary_id == cid) & ev.alert]
        start, end = g.op_start_ns.min(), g.op_end_ns.max() + deadline_s * 1e9
        e = e[(e.ts_ns >= start) & (e.alert_ns <= end)]
        rows.append({"detected": int(not e.empty), "alerts": len(e),
                     "latency_ms": (e.alert_ns.min() - start) / 1e6 if not e.empty else None,
                     "all_steps_covered": int(g.covered.fillna(0).astype(bool).all())})
    df = pd.DataFrame(rows)
    return {"n_sequences": int(len(df)), "sequence_recall": float(df.detected.mean()),
            "all_steps_covered_rate": float(df.all_steps_covered.mean()),
            "alerts_per_sequence": float(df.alerts.mean()),
            "sequence_latency_ms": latency_stats(df.latency_ms.tolist())}


def analyze_experiment(d: Path) -> dict:
    data = load_experiment(d)
    trials, runs, res, events = data["trials"], data["runs"], data["resources"], data["events"]
    meta = json.loads((d / "experiment_meta.json").read_text(encoding="utf-8"))
    deadline = float(meta.get("detection_deadline_s", 5.0))
    if not trials.empty:
        trials = reattribute(trials, events, deadline)
        trials = event_and_sequence_metrics(trials, events, deadline)
        trials.to_csv(d / "trials.csv", index=False)
    out: dict[str, Any] = {"meta": {k: meta[k] for k in ("experiment", "description", "repetitions",
                                                         "detection_deadline_s", "observer", "engine",
                                                         "v2_settings") if k in meta},
                           "conditions": {}}
    names = runs["condition"].unique().tolist() if not runs.empty else []
    for cond in names:
        sel = lambda df: df[df["condition"] == cond] if not df.empty and "condition" in df else pd.DataFrame()
        out["conditions"][cond] = summarize_condition(sel(trials), sel(runs), sel(res), sel(events))
        out["conditions"][cond]["value"] = runs.loc[runs.condition == cond, "value"].iloc[0]
        tc = sel(trials)
        if not tc.empty and "covered" in tc:
            pos = tc[tc.label == 1]
            out["conditions"][cond]["event_based"] = {
                "covered_rate": float(pos.covered.mean()) if pos.covered.notna().any() else None,
                "expected_type_observed_rate": float(pos.expected_observed.dropna().mean())
                if pos.expected_observed.notna().any() else None,
                "eventually_alerted_rate": float(pos.eventually_alerted.mean()) if pos.eventually_alerted.notna().any() else None,
            }
            out["conditions"][cond]["sequences"] = sequence_summary(tc, sel(events), deadline)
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
