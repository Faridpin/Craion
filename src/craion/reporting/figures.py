"""Publication-quality static figures (PNG, 200 dpi) from experiment datasets."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Categorical palette, fixed order (validated reference palette, light mode).
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
FORMAT_COLORS = {"pdf": SERIES[0], "docx": SERIES[1], "xlsx": SERIES[2], "txt": SERIES[3]}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": INK, "legend.frameon": False,
    "lines.linewidth": 2, "lines.markersize": 7,
})


def _save(fig, out: Path, caption: str, registry: list[tuple[str, str]]) -> None:
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)
    registry.append((out.name, caption))


def _read(root: Path, exp: str, name: str) -> pd.DataFrame:
    p = root / exp / f"{name}.csv"
    if not p.is_file():
        return pd.DataFrame()
    try:
        return pd.read_csv(p, low_memory=False)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def _bar(ax, labels, values, color=SERIES[0], errors=None, fmt="{:.2f}"):
    x = np.arange(len(labels))
    ax.bar(x, values, color=color, width=0.6, yerr=errors, capsize=3, ecolor=INK2, edgecolor=SURFACE, linewidth=2)
    ax.set_xticks(x, labels)
    for xi, v in zip(x, values):
        if pd.notna(v):
            ax.annotate(fmt.format(v), (xi, v), textcoords="offset points", xytext=(0, 3),
                        ha="center", fontsize=8, color=INK2)


def make_figures(root: Path, out_dir: Path) -> list[tuple[str, str]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    figs: list[tuple[str, str]] = []

    # --- A: latency by format ---------------------------------------------------
    a = _read(root, "A", "trials")
    if not a.empty:
        fmts = [f for f in ("pdf", "docx", "xlsx", "txt") if f in set(a.file_format)]
        data = [a.loc[(a.file_format == f) & (a.label == 1), "latency_s"].dropna() * 1e3 for f in fmts]
        fig, ax = plt.subplots(figsize=(6.4, 3.8))
        bp = ax.boxplot(data, tick_labels=[f.upper() for f in fmts], showfliers=True, patch_artist=True,
                        medianprops={"color": INK}, flierprops={"markersize": 3, "markeredgecolor": INK2})
        for patch, f in zip(bp["boxes"], fmts):
            patch.set_facecolor(FORMAT_COLORS[f])
            patch.set_alpha(0.8)
        ax.set_ylabel("Detection latency (ms, alert − op end)")
        ax.set_title("Exp. A — detection latency by canary format")
        ax.set_yscale("symlog", linthresh=1)
        _save(fig, out_dir / "A_latency_by_format.png",
              "Detection latency per positive trial by file format (Experiment A). Negative values: the alert was "
              "logged before the test operation returned. Symmetric-log y axis.", figs)

        g = a[a.label == 1].groupby("op")["n_alerts"].mean().sort_values()
        fig, ax = plt.subplots(figsize=(6.8, 3.6))
        _bar(ax, list(g.index), g.values, fmt="{:.2f}")
        ax.set_ylabel("Mean alerts per test operation")
        ax.set_title("Exp. A — alerts raised per single operation")
        ax.tick_params(axis="x", rotation=30)
        ax.axhline(1, color=INK2, linewidth=1, linestyle="--")
        _save(fig, out_dir / "A_alerts_per_op.png",
              "Mean number of alerts raised by one test operation (Experiment A, all formats). Values above the "
              "dashed line (1.0) are duplicate alerts.", figs)

        fig, ax = plt.subplots(figsize=(6.4, 3.8))
        for f in fmts:
            v = np.sort(a.loc[(a.file_format == f) & (a.label == 1), "latency_from_start_s"].dropna() * 1e3)
            if len(v):
                ax.step(v, np.arange(1, len(v) + 1) / len(v), where="post", color=FORMAT_COLORS[f], label=f.upper())
        ax.set_xscale("log")
        ax.set_xlabel("Latency from op start to first alert (ms, log)")
        ax.set_ylabel("Cumulative fraction of trials")
        ax.set_title("Exp. A — latency CDF by format")
        ax.legend(loc="lower right")
        _save(fig, out_dir / "A_latency_cdf.png",
              "Empirical CDF of latency from test-operation start to first alert, by format (Experiment A).", figs)

    # --- B: size ----------------------------------------------------------------
    b_runs, b_ev, b_tr = _read(root, "B", "runs"), _read(root, "B", "events"), _read(root, "B", "trials")
    if not b_runs.empty:
        order = b_runs.groupby("condition")["value"].first().sort_values()
        labels = list(order.index.str.replace("size_", ""))
        vt = [b_runs.loc[b_runs.condition == c, "verify_all_time_s"] / b_runs.loc[b_runs.condition == c, "n_canaries"] * 1e3
              for c in order.index]
        fig, ax = plt.subplots(figsize=(6.0, 3.6))
        _bar(ax, labels, [v.mean() for v in vt], errors=[v.std(ddof=1) for v in vt], fmt="{:.3g}")
        ax.set_yscale("log")
        ax.set_xlabel("Canary size (TXT)")
        ax.set_ylabel("SHA-256 verification time per file (ms, log)")
        ax.set_title("Exp. B — integrity verification time vs file size")
        _save(fig, out_dir / "B_verify_time_vs_size.png",
              "Mean full-file SHA-256 verification time per canary vs size (Experiment B, mean ± SD over repetitions).",
              figs)
        if not b_tr.empty:
            pos = b_tr[b_tr.label == 1]
            med = [pos.loc[pos.condition == c, "latency_from_start_s"].median() * 1e3 for c in order.index]
            p95 = [pos.loc[pos.condition == c, "latency_from_start_s"].quantile(0.95) * 1e3 for c in order.index]
            fig, ax = plt.subplots(figsize=(6.0, 3.6))
            ax.plot(labels, med, marker="o", color=SERIES[0], label="median")
            ax.plot(labels, p95, marker="s", color=SERIES[1], label="95th percentile")
            ax.set_yscale("log")
            ax.set_xlabel("Canary size (TXT)")
            ax.set_ylabel("Latency op start → alert (ms, log)")
            ax.set_title("Exp. B — detection latency vs file size")
            ax.legend()
            _save(fig, out_dir / "B_latency_vs_size.png",
                  "Median and 95th-percentile latency from operation start to first alert vs canary size (Experiment B).",
                  figs)
        if not b_ev.empty:
            pt = [b_ev.loc[b_ev.condition == c, "processing_time_s"].median() * 1e3 for c in order.index]
            fig, ax = plt.subplots(figsize=(6.0, 3.6))
            _bar(ax, labels, pt, color=SERIES[2], fmt="{:.3g}")
            ax.set_yscale("log")
            ax.set_xlabel("Canary size (TXT)")
            ax.set_ylabel("Median handler time per event (ms, log)")
            ax.set_title("Exp. B — monitor processing overhead vs size")
            _save(fig, out_dir / "B_processing_vs_size.png",
                  "Median in-handler processing time per recorded event (dominated by re-hashing) vs size (Experiment B).",
                  figs)

    # --- C: quantity --------------------------------------------------------------
    c_runs, c_res = _read(root, "C", "runs"), _read(root, "C", "resources")
    if not c_runs.empty:
        grp = c_runs.groupby("value")
        q = sorted(grp.groups)
        fig, ax = plt.subplots(figsize=(6.0, 3.6))
        ax.errorbar(q, grp["verify_all_time_s"].mean()[q] * 1e3, yerr=grp["verify_all_time_s"].std()[q] * 1e3,
                    marker="o", color=SERIES[0], capsize=3, label="full integrity scan")
        ax.errorbar(q, grp["monitor_ready_after_spawn_s"].mean()[q] * 1e3,
                    yerr=grp["monitor_ready_after_spawn_s"].std()[q] * 1e3,
                    marker="s", color=SERIES[1], capsize=3, label="monitor start-up (spawn → ready)")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("Number of monitored canaries (log)")
        ax.set_ylabel("Time (ms, log)")
        ax.set_title("Exp. C — scan and start-up time vs canary count")
        ax.legend()
        _save(fig, out_dir / "C_time_vs_quantity.png",
              "Full SHA-256 integrity-scan time and monitor start-up time vs number of canaries (Experiment C, "
              "mean ± SD).", figs)
        if not c_res.empty:
            r = c_res.groupby(["value", "rep"])["rss_bytes"].max().groupby("value")
            fig, ax = plt.subplots(figsize=(6.0, 3.6))
            _bar(ax, [str(v) for v in q], (r.mean()[q] / 2**20).values, errors=(r.std()[q] / 2**20).values,
                 fmt="{:.1f}")
            ax.set_xlabel("Number of monitored canaries")
            ax.set_ylabel("Peak monitor RSS (MiB)")
            ax.set_title("Exp. C — monitor memory vs canary count")
            _save(fig, out_dir / "C_rss_vs_quantity.png",
                  "Peak resident memory of the monitor process vs number of canaries (Experiment C, mean ± SD).", figs)

    # --- D: content -----------------------------------------------------------------
    d_runs = _read(root, "D", "runs")
    if not d_runs.empty:
        g = d_runs.groupby("value")
        cats = sorted(g.groups)
        per_file = d_runs["generation_time_s"] / d_runs["n_canaries"] * 1e3
        d_runs = d_runs.assign(gen_ms=per_file)
        g = d_runs.groupby("value")
        fig, ax = plt.subplots(figsize=(6.4, 3.6))
        _bar(ax, cats, g["gen_ms"].mean()[cats].values, errors=g["gen_ms"].std()[cats].values, color=SERIES[6],
             fmt="{:.0f}")
        ax.set_ylabel("Generation time per file (ms)")
        ax.set_xlabel("Content category (TXT + DOCX, 64 KB target)")
        ax.set_title("Exp. D — generation time by content category")
        _save(fig, out_dir / "D_generation_by_category.png",
              "Mean generation time per canary by content category (Experiment D, mean ± SD over repetitions). "
              "Includes the iterative size-targeting search.", figs)

    # --- E: false positives ------------------------------------------------------------
    e = _read(root, "E", "trials")
    if not e.empty:
        g = e.groupby(["op", "label"])["predicted"].mean().reset_index().sort_values(["label", "predicted"])
        fig, ax = plt.subplots(figsize=(6.8, 4.6))
        y = np.arange(len(g))
        colors = [SERIES[0] if lab == 1 else SERIES[1] for lab in g.label]
        ax.barh(y, g.predicted * 100, color=colors, height=0.6, edgecolor=SURFACE, linewidth=2)
        ax.set_yticks(y, g.op)
        for yi, v in zip(y, g.predicted * 100):
            ax.annotate(f"{v:.0f}%", (v, yi), textcoords="offset points", xytext=(3, -3), fontsize=8, color=INK2)
        ax.set_xlim(0, 112)
        ax.set_xlabel("Trials raising ≥1 alert (%)")
        ax.set_title("Exp. E — alert rate per operation type")
        from matplotlib.patches import Patch
        ax.legend(handles=[Patch(color=SERIES[0], label="ground truth: should alert"),
                           Patch(color=SERIES[1], label="ground truth: benign")], loc="lower right")
        _save(fig, out_dir / "E_alert_rate_by_op.png",
              "Share of trials raising at least one alert, per operation (Experiment E, all formats, all repetitions). "
              "Orange bars above 0% are false positives.", figs)

    # --- F: bursts ----------------------------------------------------------------------
    f = _read(root, "F", "trials")
    if not f.empty:
        bursts = f[f.condition.str.startswith("burst_")].copy()
        if not bursts.empty:
            bursts["n"] = bursts["value"].astype(int)
            grp = bursts[bursts.label == 1].groupby("n")
            ns = sorted(grp.groups)
            fig, ax = plt.subplots(figsize=(6.0, 3.6))
            ax.plot(ns, grp["latency_from_start_s"].median()[ns] * 1e3, marker="o", color=SERIES[0], label="median")
            ax.plot(ns, grp["latency_from_start_s"].quantile(0.95)[ns] * 1e3, marker="s", color=SERIES[1],
                    label="95th percentile")
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlabel("Burst size (back-to-back appends, log)")
            ax.set_ylabel("Latency op start → alert (ms, log)")
            ax.set_title("Exp. F — latency under event bursts")
            ax.legend()
            _save(fig, out_dir / "F_burst_latency.png",
                  "Detection latency vs number of back-to-back modifications (Experiment F).", figs)

    # --- G: resources ----------------------------------------------------------------------
    g_res = _read(root, "G", "resources")
    if not g_res.empty:
        phase_of = lambda c: "idle" if c.startswith("idle") else "ops"
        rows = []
        for cond, gg in g_res.groupby("condition"):
            sel = gg[gg.phase == phase_of(cond)]
            per = sel.groupby("rep").agg(cpu=("cpu_percent", "mean"), rss=("rss_bytes", "max"))
            rows.append((cond, per.cpu.mean(), per.cpu.std(), per.rss.mean() / 2**20, per.rss.std() / 2**20))
        rows.sort(key=lambda r: (not r[0].startswith("idle"), r[0]))
        labels = [r[0].replace("_", "\n", 1) for r in rows]
        fig, ax = plt.subplots(figsize=(7.0, 3.6))
        _bar(ax, labels, [r[1] for r in rows], errors=[r[2] for r in rows], color=SERIES[0], fmt="{:.2f}")
        ax.set_ylabel("Mean monitor CPU (% of one core)")
        ax.set_title("Exp. G — monitor CPU utilisation")
        _save(fig, out_dir / "G_cpu.png",
              "Mean CPU utilisation of the monitor process (% of one logical core) during idle monitoring and "
              "sustained modification load (Experiment G, mean ± SD over repetitions).", figs)
        fig, ax = plt.subplots(figsize=(7.0, 3.6))
        _bar(ax, labels, [r[3] for r in rows], errors=[r[4] for r in rows], color=SERIES[2], fmt="{:.1f}")
        ax.set_ylabel("Peak monitor RSS (MiB)")
        ax.set_title("Exp. G — monitor memory")
        _save(fig, out_dir / "G_rss.png",
              "Peak resident memory of the monitor process (Experiment G, mean ± SD over repetitions).", figs)
    return figs
