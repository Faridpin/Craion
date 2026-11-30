"""Cross-platform comparison (e.g. Linux vs Windows) of two baseline result sets.

All values are computed from the two datasets; nothing is entered by hand.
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
from craion.reporting.figures import INK2, SERIES, SURFACE  # noqa: E402
from craion.reporting.report import _f, _table  # noqa: E402


def _trials(root: Path, exp: str) -> pd.DataFrame:
    p = root / exp / "trials.csv"
    return pd.read_csv(p) if p.is_file() else pd.DataFrame()


def _events(root: Path, exp: str) -> pd.DataFrame:
    p = root / exp / "events.csv"
    return pd.read_csv(p, low_memory=False) if p.is_file() else pd.DataFrame()


def _runs(root: Path, exp: str) -> pd.DataFrame:
    p = root / exp / "runs.csv"
    return pd.read_csv(p) if p.is_file() else pd.DataFrame()


def _q(s: pd.Series, q: float, scale: float = 1e3) -> float | None:
    s = s.dropna()
    return float(s.quantile(q) * scale) if len(s) else None


def metric_rows(roots: dict[str, Path]) -> list[list]:
    rows: list[list] = []

    def add(label, fn):
        rows.append([label] + [fn(r) for r in roots.values()])

    add("A: recall (single-op trials)", lambda r: _trials(r, "A").pipe(lambda t: t[t.label == 1].predicted.mean()))
    add("A: alerts after deadline (5 s)", lambda r: int(_trials(r, "A").late_alerts.sum()))
    add("A: median latency op start→alert (ms)",
        lambda r: _q(_trials(r, "A").query("label == 1").latency_from_start_s, 0.5))
    add("A: p95 latency op start→alert (ms)",
        lambda r: _q(_trials(r, "A").query("label == 1").latency_from_start_s, 0.95))
    add("A: median event delivery delay (ms)",
        lambda r: _q(_trials(r, "A").query("label == 1").delivery_latency_s, 0.5))
    add("A: median handler processing per event (ms)", lambda r: _q(_events(r, "A").processing_time_s, 0.5))
    add("A: mean alerts per operation", lambda r: _trials(r, "A").query("label == 1").n_alerts.mean())
    add("A: cross-folder move classified as 'moved'",
        lambda r: _trials(r, "A").query("op == 'move'").type_correct.astype(float).mean())
    add("E: false-positive rate", lambda r: _trials(r, "E").pipe(lambda t: t[t.label == 0].predicted.mean()))
    add("E: precision", lambda r: _trials(r, "E").pipe(
        lambda t: ((t.label == 1) & (t.predicted == 1)).sum() / max(1, (t.predicted == 1).sum())))
    add("F: events recorded / ops, burst of 500",
        lambda r: len(_events(r, "F").query("condition == 'burst_500'")) / max(1, len(_trials(r, "F").query("condition == 'burst_500'"))))
    add("F: burst-500 ops with no event at all",
        lambda r: int((_trials(r, "F").query("condition == 'burst_500'").n_events == 0).sum()))
    add("F: burst-500 p95 latency (ms)",
        lambda r: _q(_trials(r, "F").query("condition == 'burst_500'").latency_from_start_s, 0.95))
    # Counted from events, not per-operation attribution: when delivery is slower than the gap between
    # the rename and the follow-up operation, the rename alert falls into the follow-up's window.
    add("F: events for follow-up ops on renamed canaries (of 100)",
        lambda r: int(_events(r, "F").pipe(
            lambda e: (e.condition.str.startswith("chained") & (e.event_type != "renamed")).sum())))
    add("F: events for 5 rapid appends × 50 files", lambda r: len(_events(r, "F").query("condition == 'repeat_append_x5'")))
    add("B: SHA-256 verification per 16 MB file (ms)", lambda r: _runs(r, "B").query("condition == 'size_16384KB'").pipe(
        lambda g: float((g.verify_all_time_s / g.n_canaries).mean() * 1e3)))
    add("C: full scan of 5,000 × 4 KB canaries (s)",
        lambda r: float(_runs(r, "C").query("value == 5000").verify_all_time_s.mean()))
    add("C: canary generation, 5,000 × 4 KB TXT (s)",
        lambda r: float(_runs(r, "C").query("value == 5000").generation_time_s.mean()))
    return rows


def build_comparison(roots: dict[str, Path], out_path: Path, notes: str = "") -> Path:
    for r in roots.values():
        analyze_all(r)
    fig_dir = out_path.parent / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    names = list(roots)
    colors = {n: SERIES[i] for i, n in enumerate(names)}
    figs: list[tuple[str, str]] = []

    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for n, r in roots.items():
        v = np.sort(_trials(r, "A").query("label == 1").latency_from_start_s.dropna() * 1e3)
        v = v[v > 0]
        ax.step(v, np.arange(1, len(v) + 1) / len(v), where="post", color=colors[n], label=n)
    ax.set_xscale("log")
    ax.set_xlabel("Latency from operation start to alert (ms, log)")
    ax.set_ylabel("Cumulative fraction of trials")
    ax.set_title("Exp. A — detection latency by platform")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(fig_dir / "compare_latency_cdf.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)
    figs.append(("compare_latency_cdf.png", "Empirical CDF of latency from test-operation start to first alert "
                 "(Experiment A, all formats and operations), per platform."))

    e = {n: _trials(r, "E") for n, r in roots.items()}
    ops = sorted(set().union(*[set(t.loc[t.label == 0, "op"]) for t in e.values()]))
    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    w = 0.38
    y = np.arange(len(ops))
    for i, n in enumerate(names):
        t = e[n]
        vals = [t.loc[(t.op == o) & (t.label == 0), "predicted"].mean() * 100 for o in ops]
        ax.barh(y + (i - 0.5) * w, vals, height=w, color=colors[n], label=n, edgecolor=SURFACE, linewidth=1.5)
    ax.set_yticks(y, ops)
    ax.set_xlim(0, 105)
    ax.set_xlabel("Benign trials raising ≥1 alert (%)")
    ax.set_title("Exp. E — false alerts per benign operation")
    ax.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(fig_dir / "compare_false_positives.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)
    figs.append(("compare_false_positives.png", "Share of benign trials that raised at least one alert, per benign "
                 "operation and platform (Experiment E)."))

    g = {n: pd.read_csv(r / "G" / "resources.csv") if (r / "G" / "resources.csv").is_file() else pd.DataFrame()
         for n, r in roots.items()}
    if all(not d.empty for d in g.values()):
        conds = sorted(set.intersection(*[set(d.condition) for d in g.values()]),
                       key=lambda c: (not c.startswith("idle"), c))
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
        for metric, ax, label in (("cpu", axes[0], "Mean monitor CPU (% of one core)"),
                                  ("rss", axes[1], "Peak monitor RSS (MiB)")):
            x = np.arange(len(conds))
            for i, n in enumerate(names):
                d = g[n]
                vals = []
                for c in conds:
                    sel = d[(d.condition == c) & (d.phase == ("idle" if c.startswith("idle") else "ops"))]
                    per = sel.groupby("rep").agg(cpu=("cpu_percent", "mean"), rss=("rss_bytes", "max"))
                    vals.append(per.cpu.mean() if metric == "cpu" else per.rss.mean() / 2**20)
                ax.bar(x + (i - 0.5) * w, vals, width=w, color=colors[n], label=n, edgecolor=SURFACE, linewidth=1.5)
            ax.set_xticks(x, [c.replace("_", "\n", 1) for c in conds], fontsize=8)
            ax.set_ylabel(label)
            ax.legend()
        axes[0].set_title("Exp. G — monitor CPU")
        axes[1].set_title("Exp. G — monitor memory")
        fig.tight_layout()
        fig.savefig(fig_dir / "compare_resources.png", dpi=200, facecolor=SURFACE)
        plt.close(fig)
        figs.append(("compare_resources.png", "Monitor CPU and peak memory during idle monitoring and sustained "
                     "load (Experiment G), per platform; mean over repetitions."))

    sysinfo = {}
    for n, r in roots.items():
        s = json.loads((r / "summary.json").read_text(encoding="utf-8")).get("_system") or {}
        sysinfo[n] = s
    md = [f"# CRAION v1.0 — Platform comparison ({' vs '.join(names)})\n",
          f"*Generated {_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} from "
          + ", ".join(f"`{n}`: `{r.name}`" for n, r in roots.items())
          + ". Same CRAION code, same experiment definitions, 5 repetitions per condition.*\n",
          "## Platforms\n",
          _table(["property"] + names, [
              ["OS", *[f"{s.get('os')} {s.get('os_release')} ({s.get('platform')})" for s in sysinfo.values()]],
              ["CPU / RAM", *[f"{s.get('cpu_logical')} vCPU / {s.get('ram_total_gb')} GB" for s in sysinfo.values()]],
              ["Python", *[s.get("python") for s in sysinfo.values()]],
              ["watchdog", *[(s.get("packages") or {}).get("watchdog") for s in sysinfo.values()]],
          ]),
          "\n## Key metrics\n",
          _table(["metric"] + names, [[m] + [_f(v) for v in vals] for m, *vals in metric_rows(roots)]),
          ""]
    for name, cap in figs:
        md.append(f"\n![{name}](figures/{name})\n\n*{cap}*\n")
    if notes:
        md.append(notes)
    out_path.write_text("\n".join(md), encoding="utf-8")
    return out_path
