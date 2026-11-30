"""v1.0 vs v2.0 comparison report, generated from the final evaluation datasets.

Expects ``results/final/<platform>/{v1,v2}/`` (as written by
``experiments/run_final.*``). Every number is computed from those datasets.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from craion.evaluation.analysis import analyze_all  # noqa: E402
from craion.reporting.figures import SERIES, SURFACE  # noqa: E402
from craion.reporting.report import _f, _table  # noqa: E402

ENG_COLORS = {"v1": SERIES[0], "v2": SERIES[1]}


def _read(root: Path, exp: str, name: str) -> pd.DataFrame:
    p = root / exp / f"{name}.csv"
    if not p.is_file():
        return pd.DataFrame()
    try:
        return pd.read_csv(p, low_memory=False)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def _mean(s: pd.Series) -> float | None:
    s = pd.to_numeric(s, errors="coerce").dropna()
    return float(s.mean()) if len(s) else None


def _q(s: pd.Series, q: float, scale: float = 1e3) -> float | None:
    s = pd.to_numeric(s, errors="coerce").dropna()
    return float(s.quantile(q) * scale) if len(s) else None


def metrics(root: Path) -> dict[str, float | int | None]:
    """Headline metrics for one engine on one platform."""
    m: dict[str, float | int | None] = {}
    v1 = _read(root, "V1", "trials")
    if not v1.empty:
        pos = v1[v1.label == 1]
        m["V1 recall (per op)"] = _mean(pos.predicted)
        m["V1 covered (event-based)"] = _mean(pos.covered)
        m["V1 alerts per operation"] = _mean(pos.n_alerts)
        m["V1 median latency (ms)"] = _q(pos.latency_from_start_s, 0.5)
        m["V1 p95 latency (ms)"] = _q(pos.latency_from_start_s, 0.95)
        m["V1 move classified correctly"] = _mean(pos[pos.op == "move"].type_correct.astype(float))
    v2 = _read(root, "V2", "trials")
    if not v2.empty:
        neg, pos = v2[v2.label == 0], v2[v2.label == 1]
        tp, fp = int(((pos.predicted == 1)).sum()), int((neg.predicted == 1).sum())
        m["V2 false-positive rate"] = _mean(neg.predicted)
        m["V2 precision"] = tp / (tp + fp) if tp + fp else None
        m["V2 recall"] = _mean(pos.predicted)
        m["V2 false alerts, save_identical"] = _mean(neg[neg.op == "save_identical"].predicted)
    v3 = _read(root, "V3", "trials")
    if not v3.empty:
        follow = v3[(v3.label == 1) & v3.path_suffix.notna()]
        first = v3[(v3.label == 1) & v3.path_suffix.isna()]
        m["V3 first step detected"] = _mean(first.predicted)
        m["V3 follow-up step detected (own alert)"] = _mean(follow.predicted)
        m["V3 follow-up step covered"] = _mean(follow.covered)
    v4 = _read(root, "V4", "trials")
    v4e = _read(root, "V4", "events")
    if not v4.empty:
        for cond, label in (("burst_1000", "V4 burst 1000"), ("burst_250", "V4 burst 250"),
                            ("burst_rename_200", "V4 200 renames")):
            g = v4[v4.condition == cond]
            if g.empty:
                continue
            m[f"{label}: detected ≤5 s"] = _mean(g.predicted)
            m[f"{label}: eventually alerted"] = _mean(g.eventually_alerted)
            m[f"{label}: median latency (ms)"] = _q(g.latency_from_start_s, 0.5)
            m[f"{label}: p95 latency (ms)"] = _q(g.latency_from_start_s, 0.95)
        if not v4e.empty and "source" in v4e:
            m["V4 alerts raised by sweep"] = int((v4e.source.eq("sweep") & v4e.alert.fillna(False).astype(bool)).sum())
    v5 = _read(root, "V5", "trials")
    if not v5.empty:
        for cond in ("size_4MB", "size_32MB"):
            g = v5[(v5.condition == cond) & (v5.label == 1)]
            m[f"V5 {cond[5:]}: median latency (ms)"] = _q(g.latency_from_start_s, 0.5)
            m[f"V5 {cond[5:]}: alerts per op"] = _mean(g.n_alerts)
    v6 = _read(root, "V6", "trials")
    if not v6.empty:
        m["V6 offline changes detected"] = _mean(v6[v6.label == 1].eventually_alerted)
        m["V6 offline reads falsely alerted"] = _mean(v6[v6.label == 0].predicted)
    r = _read(root, "V7", "resources")
    if not r.empty:
        for cond, phase, label in (("idle_2000", "idle", "V7 idle 2000"), ("load_8KB_30ops_s", "ops", "V7 load 30/s")):
            g = r[(r.condition == cond) & (r.phase == phase)]
            per = g.groupby("rep").agg(cpu=("cpu_percent", "mean"), rss=("rss_bytes", "max"))
            m[f"{label}: CPU % (one core)"] = _mean(per.cpu)
            if phase == "idle" and not g.empty:
                # steady state: drop the first second (v2 runs its startup integrity check there)
                t0 = g.groupby("rep").ts_ns.transform("min")
                steady = g[g.ts_ns - t0 > 1e9].groupby("rep").cpu_percent.mean()
                m[f"{label}: CPU % after first 1 s"] = _mean(steady)
            m[f"{label}: peak RSS (MiB)"] = (_mean(per.rss) or 0) / 2**20 if len(per) else None
    runs = _read(root, "V7", "runs")
    if not runs.empty:
        m["V7 monitor ready after spawn, 2000 canaries (s)"] = _mean(runs[runs.condition == "idle_2000"].monitor_ready_after_spawn_s)
    return m


def _figures(platforms: dict[str, dict[str, Path]], fig_dir: Path) -> list[tuple[str, str]]:
    fig_dir.mkdir(parents=True, exist_ok=True)
    figs = []
    keys = [("V1 alerts per operation", "Alerts per operation (V1)"),
            ("V2 false-positive rate", "False-positive rate (V2)"),
            ("V3 follow-up step covered", "Follow-up after rename/move covered (V3)"),
            ("V6 offline changes detected", "Offline changes detected (V6)")]
    data = {p: {e: metrics(r) for e, r in d.items()} for p, d in platforms.items()}
    fig, axes = plt.subplots(1, len(keys), figsize=(3.2 * len(keys), 3.4))
    for ax, (k, title) in zip(np.atleast_1d(axes), keys):
        x = np.arange(len(data))
        for i, eng in enumerate(("v1", "v2")):
            vals = [data[p][eng].get(k) if eng in data[p] else None for p in data]
            vals = [np.nan if v is None else v for v in vals]
            xs = x + (i - 0.5) * 0.38
            ax.bar(xs, vals, width=0.38, color=ENG_COLORS[eng], label=eng, edgecolor=SURFACE, linewidth=1.5)
            for xi, v in zip(xs, vals):  # label every bar so that a value of 0 stays visible
                if not np.isnan(v):
                    ax.annotate(f"{eng}: {v:.2f}", (xi, v), textcoords="offset points", xytext=(0, 3),
                                ha="center", fontsize=7.5, color="#52514e")
        ax.margins(y=0.15)
        ax.set_xticks(x, list(data))
        ax.set_title(title, fontsize=9.5)
    np.atleast_1d(axes)[0].legend()
    fig.tight_layout()
    fig.savefig(fig_dir / "v2_headline.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)
    figs.append(("v2_headline.png", "Headline metrics of v1.0 and v2.0 per platform on the unseen final suite."))

    fig, axes = plt.subplots(1, len(platforms), figsize=(5.6 * len(platforms), 3.6), squeeze=False)
    for ax, (plat, d) in zip(axes[0], platforms.items()):
        for eng, root in d.items():
            t = _read(root, "V1", "trials")
            if t.empty:
                continue
            v = np.sort(t.loc[t.label == 1, "latency_from_start_s"].dropna() * 1e3)
            v = v[v > 0]
            ax.step(v, np.arange(1, len(v) + 1) / max(1, len(v)), where="post", color=ENG_COLORS[eng], label=eng)
        ax.set_xscale("log")
        ax.set_title(f"{plat}: latency, op start → first alert (V1)", fontsize=10)
        ax.set_xlabel("ms (log)")
        ax.set_ylabel("Cumulative fraction")
        ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(fig_dir / "v2_latency_cdf.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)
    figs.append(("v2_latency_cdf.png", "Detection latency CDF of v1.0 and v2.0 (V1, all positive operations)."))
    return figs


def build_v2_report(final_root: Path, out_path: Path, notes: str = "") -> Path:
    platforms: dict[str, dict[str, Path]] = {}
    for p in sorted(final_root.iterdir()) if final_root.is_dir() else []:
        engines = {e: p / e for e in ("v1", "v2") if (p / e).is_dir()}
        if len(engines) == 2:
            platforms[p.name] = engines
    for d in platforms.values():
        for r in d.values():
            analyze_all(r)
    figs = _figures(platforms, out_path.parent / "figures")
    md = ["# CRAION v2.0 vs v1.0: comparative evaluation\n",
          f"*Generated {_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} from "
          f"`{final_root.name}/`. Final suite V1–V7 (not used to develop v2.0), base seed 7919, 5 repetitions "
          "per condition, identical plans and configuration for both engines. All values are computed from "
          "the datasets.*\n"]
    for plat, d in platforms.items():
        sysi = json.loads((d["v1"] / "summary.json").read_text(encoding="utf-8")).get("_system") or {}
        a, b = metrics(d["v1"]), metrics(d["v2"])
        md.append(f"## {plat.capitalize()}\n")
        md.append(f"Platform: {sysi.get('platform')}, {sysi.get('cpu_logical')} vCPU, {sysi.get('ram_total_gb')} GB, "
                  f"Python {sysi.get('python')}, watchdog {(sysi.get('packages') or {}).get('watchdog')}.\n")
        rows = [[k, _f(a.get(k)), _f(b.get(k))] for k in dict.fromkeys(list(a) + list(b))]
        md.append(_table(["metric", "v1.0", "v2.0"], rows))
        md.append("")
    for name, cap in figs:
        md.append(f"\n![{name}](figures/{name})\n\n*{cap}*\n")
    if notes:
        md.append(notes)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(md), encoding="utf-8")
    return out_path
