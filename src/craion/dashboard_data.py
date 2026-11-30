"""Data access for the Streamlit dashboard.

Kept separate from the UI so it can be unit-tested without Streamlit. Every
function returns real CRAION data (registry, live events log, experiment
datasets). Nothing is fabricated: when data is missing, functions return
empty frames and the dashboard says so.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import psutil

from craion.config import PROJECT_ROOT, Config
from craion.logging.event_log import read_jsonl
from craion.monitoring.hashing import try_hash


def canaries(cfg: Config) -> pd.DataFrame:
    p = cfg.registry_path
    if not p.is_file():
        return pd.DataFrame()
    data = json.loads(p.read_text(encoding="utf-8"))
    df = pd.DataFrame(data.get("canaries", []))
    if not df.empty:
        df["short_id"] = df["canary_id"].str[:8]
    return df


def integrity_status(cfg: Config) -> pd.DataFrame:
    """Hash every registered canary now and compare with the registered baseline."""
    df = canaries(cfg)
    if df.empty:
        return df
    rows = []
    for r in df.itertuples():
        digest, size, secs, err = try_hash(cfg.research.directory / Path(r.relative_path))
        state = "intact" if digest == r.sha256 else ("missing" if err == "not_found" else
                                                    "changed" if digest else "error")
        rows.append({"short_id": r.short_id, "path": r.relative_path, "format": r.file_format,
                     "status": state, "registered_size": r.size_bytes, "current_size": size,
                     "hash_ms": round(secs * 1e3, 3), "error": err})
    return pd.DataFrame(rows)


def events_log(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (events, status records) from a JSONL events log."""
    recs = read_jsonl(path)
    ev = pd.DataFrame([r for r in recs if r.get("record_type") == "event"])
    st = pd.DataFrame([r for r in recs if r.get("record_type") == "status"])
    for df in (ev, st):
        if not df.empty and "ts_ns" in df:
            df["time"] = pd.to_datetime(df["ts_ns"], unit="ns", utc=True)
    return ev, st


@dataclass
class MonitorState:
    state: str            # running | stopped | never started | unknown
    engine: str | None
    pid: int | None
    started: str | None
    canaries: int | None


def monitor_state(status: pd.DataFrame) -> MonitorState:
    if status.empty:
        return MonitorState("never started", None, None, None, None)
    last_ready = status[status.status == "ready"].tail(1)
    if last_ready.empty:
        return MonitorState("unknown", None, None, None, None)
    r = last_ready.iloc[0]
    stopped_after = status[(status.status == "stopped") & (status.ts_ns > r.ts_ns)]
    pid = int(r.pid) if pd.notna(r.get("pid")) else None
    alive = pid is not None and psutil.pid_exists(pid)
    state = "stopped" if not stopped_after.empty or not alive else "running"
    return MonitorState(state, r.get("engine", "v1") if pd.notna(r.get("engine", None)) else "v1", pid,
                        str(r.get("timestamp")), int(r.canaries) if pd.notna(r.get("canaries")) else None)


def alerts(events: pd.DataFrame) -> pd.DataFrame:
    if events.empty or "alert" not in events:
        return pd.DataFrame()
    a = events[events["alert"].fillna(False).astype(bool)].copy()
    cols = [c for c in ("time", "severity", "event_type", "file_path", "file_format", "canary_id", "incident_id",
                        "source", "integrity_changed", "process", "user", "alert_message") if c in a]
    return a[cols].sort_values("time", ascending=False) if "time" in a else a[cols]


def incidents(events: pd.DataFrame) -> pd.DataFrame:
    """Group v2 events by incident id (v1 has no incidents: each alert is its own)."""
    if events.empty or "incident_id" not in events:
        return pd.DataFrame()
    g = events.dropna(subset=["incident_id"]).groupby("incident_id")
    return pd.DataFrame({
        "first": g["time"].min(), "last": g["time"].max(),
        "canary": g["file_path"].first(), "events": g.size(),
        "event_types": g["event_type"].agg(lambda s: ", ".join(dict.fromkeys(s))),
        "severity": g["severity"].agg(lambda s: max(s, key={"info": 0, "medium": 1, "high": 2}.get)),
        "alerted": g["alert"].any(),
    }).sort_values("first", ascending=False).reset_index()


def result_sets(root: Path | None = None) -> dict[str, Path]:
    """All experiment result sets (directories containing summary.json) under results/."""
    root = root or PROJECT_ROOT / "results"
    if not root.is_dir():
        return {}
    return {str(p.parent.relative_to(root)).replace("\\", "/"): p.parent
            for p in sorted(root.rglob("summary.json"))}


def load_summary(path: Path) -> dict:
    p = path / "summary.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def summary_table(summary: dict) -> pd.DataFrame:
    rows = []
    for exp, e in summary.items():
        if exp.startswith("_"):
            continue
        for cond, c in e.get("conditions", {}).items():
            k = c.get("classification", {})
            lat = c.get("latency_from_start_ms", {})
            rel = c.get("reliability", {})
            eb = c.get("event_based", {}) or {}
            res = c.get("resources", {})
            ph = res.get("ops") or res.get("idle") or {}
            rows.append({
                "experiment": exp, "condition": cond, "engine": e.get("meta", {}).get("engine", "v1"),
                "trials": k.get("n_trials"), "precision": k.get("precision"), "recall": k.get("recall"),
                "fpr": k.get("fpr"), "covered (event-based)": eb.get("covered_rate"),
                "eventually alerted": eb.get("eventually_alerted_rate"),
                "latency median ms": lat.get("median"), "latency p95 ms": lat.get("p95"),
                "alerts per detected op": rel.get("mean_alerts_per_detected_trial"),
                "cpu % mean": (ph.get("cpu_percent_mean") or {}).get("mean"),
                "rss MiB max": ph.get("rss_mb_max"),
            })
    return pd.DataFrame(rows)


def compare_engines(v1: dict, v2: dict) -> pd.DataFrame:
    """Side-by-side table of the same conditions run with both engines."""
    a, b = summary_table(v1), summary_table(v2)
    if a.empty or b.empty:
        return pd.DataFrame()
    keys = ["experiment", "condition"]
    metrics = ["precision", "recall", "fpr", "covered (event-based)", "eventually alerted",
               "latency median ms", "latency p95 ms", "alerts per detected op", "cpu % mean", "rss MiB max"]
    m = a[keys + metrics].merge(b[keys + metrics], on=keys, suffixes=(" v1", " v2"))
    return m[keys + [f"{x} {v}" for x in metrics for v in ("v1", "v2")]]


def resources(result_dir: Path) -> pd.DataFrame:
    frames = []
    for p in sorted(result_dir.glob("*/resources.csv")):
        try:
            frames.append(pd.read_csv(p))
        except pd.errors.EmptyDataError:
            pass
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def reports() -> dict[str, Path]:
    d = PROJECT_ROOT / "reports"
    return {p.relative_to(d).as_posix(): p for p in sorted(d.rglob("*.md"))} if d.is_dir() else {}
