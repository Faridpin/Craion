"""Markdown baseline report generator.

Measured values (tables, figures) are generated automatically from the
experiment datasets. Interpretation (weaknesses, limitations, proposed
improvements) is written by the researcher in ``docs/baseline_findings.md``
and appended verbatim, so the two are clearly separated.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from typing import Any

from craion.config import PROJECT_ROOT
from craion.evaluation.analysis import analyze_all
from craion.reporting.figures import make_figures


def _f(v: Any, digits: int = 3) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        if abs(v) >= 1000:
            return f"{v:,.0f}"
        return f"{v:.{digits}g}" if abs(v) < 1 else f"{v:.{digits}f}".rstrip("0").rstrip(".")
    return str(v)


def _mci(d: dict | None, scale: float = 1.0, digits: int = 3) -> str:
    if not d or d.get("mean") is None:
        return "n/a"
    s = _f(d["mean"] * scale, digits)
    if d.get("ci95") is not None:
        s += f" ± {_f(d['ci95'] * scale, 2)}"
    return s


def _table(header: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(_f(c) if not isinstance(c, str) else c for c in r) + " |" for r in rows]
    return "\n".join(out)


def _cls_rows(conds: dict) -> list[list[Any]]:
    rows = []
    for name, c in conds.items():
        k = c.get("classification", {})
        lat = c.get("latency_from_start_ms", {})
        rel = c.get("reliability", {})
        rows.append([name, k.get("n_trials"), k.get("TP"), k.get("FN"), k.get("FP"), k.get("TN"),
                     k.get("precision"), k.get("recall"), k.get("fpr"), lat.get("mean"), lat.get("median"),
                     lat.get("p95"), rel.get("mean_alerts_per_detected_trial"), rel.get("type_correct_rate")])
    return rows


CLS_HEADER = ["condition", "trials", "TP", "FN", "FP", "TN", "precision", "recall", "FPR",
              "lat. mean ms", "lat. median ms", "lat. p95 ms", "alerts / detected op", "type correct"]


def _res_rows(conds: dict, phase: str) -> list[list[Any]]:
    rows = []
    for name, c in conds.items():
        r = c.get("resources", {}).get(phase)
        if r:
            rows.append([name, _mci(r["cpu_percent_mean"]), r["cpu_percent_max"], _mci(r["rss_mb_mean"]),
                         r["rss_mb_max"]])
    return rows


def build_report(results_root: Path, out_path: Path | None = None, findings: Path | None = None) -> Path:
    summary = analyze_all(results_root)
    reports_dir = (out_path.parent if out_path else PROJECT_ROOT / "reports")
    out_path = out_path or reports_dir / "baseline_report.md"
    fig_dir = reports_dir / "figures"
    figs = dict(make_figures(results_root, fig_dir))
    rel_fig = fig_dir.relative_to(reports_dir).as_posix()

    def fig(name: str, n: list[int]) -> str:
        if name not in figs:
            return ""
        n[0] += 1
        return f"\n![{name}]({rel_fig}/{name})\n\n*Figure {n[0]}. {figs[name]}*\n"

    fn = [0]
    sysi = summary.get("_system") or {}
    md: list[str] = []
    md.append("# CRAION v1.0 — Baseline Experimental Report\n")
    md.append(f"*Generated {_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} from the datasets in "
              f"`{results_root.relative_to(PROJECT_ROOT).as_posix() if PROJECT_ROOT in results_root.parents else results_root}`. "
              "All numbers below are computed from recorded measurements; none are estimated or hand-entered.*\n")
    md.append("> **Scope.** These are synthetic filesystem experiments on disposable, harmless files. They measure the "
              "behaviour of the CRAION monitor; they do **not** establish effectiveness against real ransomware, and no "
              "pre-encryption detection claim is made.\n")

    md.append("## 1. Experimental platform\n")
    pk = sysi.get("packages", {})
    md.append(_table(["property", "value"], [
        ["OS / platform", f"{sysi.get('os')} {sysi.get('os_release')} ({sysi.get('platform')})"],
        ["CPU (logical / physical)", f"{sysi.get('cpu_logical')} / {sysi.get('cpu_physical')}"],
        ["RAM", f"{sysi.get('ram_total_gb')} GB"],
        ["Python", f"{sysi.get('python')} ({sysi.get('implementation')})"],
        ["CRAION", sysi.get("craion_version")],
        ["watchdog / psutil", f"{pk.get('watchdog')} / {pk.get('psutil')}"],
        ["reportlab / python-docx / openpyxl", f"{pk.get('reportlab')} / {pk.get('python-docx')} / {pk.get('openpyxl')}"],
        ["pandas / matplotlib", f"{pk.get('pandas')} / {pk.get('matplotlib')}"],
    ]))
    md.append("\nMethodology, ground-truth labels and metric definitions: see `docs/methodology.md`. Unit of "
              "classification: one labelled synthetic operation (*trial*). Latency is measured from wall-clock "
              "timestamps (`time.time_ns()`) taken by the harness around each operation and by the monitor when it "
              "processes the event. Intervals `± x` are 95% Student-t confidence half-widths across independent "
              "repetitions.\n")

    exps = {k: v for k, v in summary.items() if not k.startswith("_")}
    md.append("## 2. Results\n")
    for exp_id, e in exps.items():
        meta, conds = e["meta"], e["conditions"]
        md.append(f"### Experiment {exp_id} — {meta.get('description')}\n")
        md.append(f"Repetitions per condition: **{meta.get('repetitions')}**; detection deadline "
                  f"{meta.get('detection_deadline_s')} s; observer: {meta.get('observer')}.\n")
        if any("classification" in c for c in conds.values()):
            md.append(_table(CLS_HEADER, _cls_rows(conds)))
            md.append("")
        if exp_id in ("B", "C", "D"):
            rows = []
            for name, c in conds.items():
                r = c.get("runs", {})
                n = (r.get("n_canaries") or {}).get("mean") or 1
                rows.append([name, _mci(r.get("mean_canary_bytes"), 1 / 1024),
                             _mci(r.get("generation_time_s"), 1e3 / n), _mci(r.get("verify_all_time_s"), 1e3 / n),
                             _mci(r.get("verify_all_time_s"), 1e3),
                             _mci(r.get("monitor_ready_after_spawn_s"), 1e3),
                             (c.get("event_processing_ms") or {}).get("median"),
                             (c.get("event_processing_ms") or {}).get("p95")])
            md.append(_table(["condition", "mean size KiB", "gen. ms/file", "verify ms/file", "verify all ms",
                              "monitor ready ms", "handler median ms", "handler p95 ms"], rows))
            md.append("")
        if exp_id in ("C", "G"):
            phase = "idle"
            md.append("Monitor process resources during the idle phase (before operations):\n")
            md.append(_table(["condition", "CPU % mean", "CPU % max", "RSS MiB mean", "RSS MiB max"],
                             _res_rows(conds, phase)))
            md.append("")
        if exp_id in ("A", "E", "F", "G"):
            rows = _res_rows(conds, "ops")
            if rows:
                md.append("Monitor process resources while test operations were running:\n")
                md.append(_table(["condition", "CPU % mean", "CPU % max", "RSS MiB mean", "RSS MiB max"], rows))
                md.append("")
        tdir = results_root / exp_id / "tables"
        if exp_id in ("A", "E", "F") and (tdir / "by_condition_op.csv").is_file():
            import pandas as pd
            t = pd.read_csv(tdir / "by_condition_op.csv")
            keep = [c for c in ("condition", "op", "n", "label", "alert_rate", "mean_events",
                                "mean_alerts", "type_correct_rate", "latency_median_ms", "observed_types") if c in t]
            md.append("<details><summary>Per-operation breakdown</summary>\n")
            md.append(_table(keep, t[keep].values.tolist()))
            md.append("\n</details>\n")
        for name in sorted(n for n in figs if n.startswith(exp_id + "_")):
            md.append(fig(name, fn))

    files = [findings] if findings else [PROJECT_ROOT / "docs" / "baseline_findings.md",
                                         PROJECT_ROOT / "docs" / "platform_findings.md"]
    md.append("## 3. Analysis, weaknesses, limitations and proposed improvements\n")
    present = [f for f in files if f.is_file()]
    for f in present:
        md.append(f.read_text(encoding="utf-8"))
    if not present:
        md.append("_Not yet written: see docs/baseline_findings.md._\n")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(md), encoding="utf-8")
    (results_root / "figures_index.json").write_text(json.dumps(figs, indent=2), encoding="utf-8")
    return out_path
