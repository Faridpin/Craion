"""CRAION v2.0 dashboard (Streamlit).

Run from the project root:

    streamlit run dashboard/app.py

Shows real CRAION data only: the canary registry, the live events log of the
monitor, and the experiment datasets under results/. When something has not
been produced yet, the page says so instead of showing placeholder numbers.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import altair as alt  # noqa: E402  (bundled with Streamlit)
import pandas as pd  # noqa: E402
import psutil  # noqa: E402
import streamlit as st  # noqa: E402

from craion import __version__  # noqa: E402
from craion import dashboard_data as dd  # noqa: E402
from craion.config import load_config  # noqa: E402

SEVERITY_COLORS = {"high": "#e34948", "medium": "#eda100", "info": "#8a8f98"}
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]

st.set_page_config(page_title="CRAION dashboard", page_icon="🛡️", layout="wide")
st.markdown("""
<style>
  [data-testid="stMetricValue"] { font-size: 1.6rem; }
  .craion-note { color: #8a8f98; font-size: 0.85rem; }
  .craion-badge { display:inline-block; padding:2px 10px; border-radius:10px; font-weight:600; font-size:0.85rem; }
</style>""", unsafe_allow_html=True)


@st.cache_resource
def _cfg(path: str | None):
    return load_config(path or None)


with st.sidebar:
    st.markdown(f"## 🛡️ CRAION\n<span class='craion-note'>v{__version__} · research prototype</span>",
                unsafe_allow_html=True)
    cfg_path = st.text_input("Config file", value="", placeholder="config/default.yaml")
    cfg = _cfg(cfg_path or None)
    events_path = Path(st.text_input("Events log", value=str(cfg.logging.events_path)))
    page = st.radio("View", ["Overview", "Canaries & integrity", "Alerts & incidents", "Event timeline",
                             "Detection statistics", "Resources", "Experiments", "v1 vs v2", "Export"])
    if st.button("Refresh data"):
        st.cache_data.clear()
    st.markdown("<span class='craion-note'>Detection-only prototype: CRAION never blocks processes or "
                "quarantines files. Results come from synthetic experiments and do not establish "
                "effectiveness against real ransomware.</span>", unsafe_allow_html=True)


@st.cache_data(ttl=5)
def _events(p: str):
    return dd.events_log(Path(p))


events, status = _events(str(events_path))
alerts_df = dd.alerts(events)
state = dd.monitor_state(status)


def _empty(msg: str) -> None:
    st.info(msg)


def _download(label: str, df: pd.DataFrame, name: str) -> None:
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=name, mime="text/csv",
                       disabled=df.empty)


# ------------------------------------------------------------------ Overview
if page == "Overview":
    st.title("System overview")
    can = dd.canaries(cfg)
    color = {"running": "#1baf7a", "stopped": "#8a8f98"}.get(state.state, "#eda100")
    st.markdown(f"Monitoring status: <span class='craion-badge' style='background:{color};color:white'>"
                f"{state.state}</span> &nbsp; engine: **{state.engine or 'n/a'}** &nbsp; "
                f"started: {state.started or 'n/a'}", unsafe_allow_html=True)
    c = st.columns(5)
    c[0].metric("Registered canaries", len(can))
    c[1].metric("Events logged", len(events))
    c[2].metric("Alerts", len(alerts_df))
    inc = dd.incidents(events)
    c[3].metric("Incidents (v2)", len(inc) if not inc.empty else 0)
    c[4].metric("High-severity alerts",
                int((alerts_df.get("severity") == "high").sum()) if "severity" in alerts_df else len(alerts_df))
    st.caption(f"Research directory: `{cfg.research.directory}` · events log: `{events_path}`")
    if alerts_df.empty:
        _empty("No alerts in the events log yet. Start monitoring with `craion monitor`.")
    else:
        st.subheader("Recent alerts")
        st.dataframe(alerts_df.head(15), use_container_width=True, hide_index=True)
        per_min = alerts_df.set_index("time").resample("1min").size().rename("alerts").reset_index()
        st.altair_chart(alt.Chart(per_min).mark_bar(color=SERIES[0]).encode(
            x=alt.X("time:T", title="Time (UTC)"), y=alt.Y("alerts:Q", title="Alerts per minute"),
            tooltip=["time:T", "alerts:Q"]).properties(height=220), use_container_width=True)

# ------------------------------------------------------- Canaries & integrity
elif page == "Canaries & integrity":
    st.title("Registered canaries")
    can = dd.canaries(cfg)
    if can.empty:
        _empty("No registry found. Generate canaries with `craion generate`.")
    else:
        fmts = st.multiselect("Formats", sorted(can.file_format.unique()), default=sorted(can.file_format.unique()))
        view = can[can.file_format.isin(fmts)]
        st.dataframe(view[["short_id", "relative_path", "file_format", "category", "size_bytes", "sha256",
                           "created_at"]], use_container_width=True, hide_index=True)
        st.subheader("File integrity status")
        st.caption("Hashes every canary now and compares it with the registered SHA-256 baseline.")
        if st.button("Run integrity check"):
            res = dd.integrity_status(cfg)
            cols = st.columns(4)
            for col, s in zip(cols, ["intact", "changed", "missing", "error"]):
                col.metric(s.capitalize(), int((res.status == s).sum()))
            st.dataframe(res, use_container_width=True, hide_index=True)

# --------------------------------------------------------- Alerts & incidents
elif page == "Alerts & incidents":
    st.title("Security alerts")
    if alerts_df.empty:
        _empty("No alerts recorded in this events log.")
    else:
        sev = sorted(alerts_df["severity"].dropna().unique()) if "severity" in alerts_df else []
        chosen = st.multiselect("Severity", sev, default=sev) if sev else None
        view = alerts_df[alerts_df.severity.isin(chosen)] if chosen is not None else alerts_df
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.caption("Process and user are reported as 'unavailable': the filesystem monitoring backend does not "
                   "expose them, and CRAION does not guess.")
    inc = dd.incidents(events)
    st.subheader("Incidents (v2 correlation)")
    if inc.empty:
        _empty("No incident data (the v1 engine does not group events into incidents).")
    else:
        st.dataframe(inc, use_container_width=True, hide_index=True)

# ------------------------------------------------------------- Event timeline
elif page == "Event timeline":
    st.title("Event timeline")
    if events.empty:
        _empty("No events recorded.")
    else:
        ev = events.copy()
        ev["severity"] = ev.get("severity", pd.Series(["high" if a else "info" for a in ev["alert"]], index=ev.index))
        ev["alert"] = ev["alert"].fillna(False).astype(bool)
        chart = alt.Chart(ev).mark_circle(size=70).encode(
            x=alt.X("time:T", title="Time (UTC)"),
            y=alt.Y("event_type:N", title="Event type"),
            color=alt.Color("severity:N", scale=alt.Scale(domain=list(SEVERITY_COLORS),
                                                          range=list(SEVERITY_COLORS.values()))),
            shape=alt.Shape("alert:N", title="Alert raised"),
            tooltip=["time:T", "event_type:N", "severity:N", "file_path:N", "alert:N"],
        ).properties(height=380).interactive()
        st.altair_chart(chart, use_container_width=True)
        st.dataframe(ev.sort_values("time", ascending=False).head(200), use_container_width=True, hide_index=True)

# ------------------------------------------------------- Detection statistics
elif page == "Detection statistics":
    st.title("Detection statistics")
    if events.empty:
        _empty("No live events recorded; see the Experiments view for measured results.")
    else:
        c = st.columns(3)
        c[0].metric("Events", len(events))
        c[1].metric("Alerts", len(alerts_df))
        c[2].metric("Median handler time (ms)", f"{events.processing_time_s.median() * 1e3:.2f}")
        by = events.groupby(["event_type"] + (["severity"] if "severity" in events else [])).size()
        st.dataframe(by.rename("events").reset_index(), use_container_width=True, hide_index=True)
    sets = dd.result_sets()
    if sets:
        st.subheader("Measured detection metrics (experiments)")
        name = st.selectbox("Result set", list(sets))
        st.dataframe(dd.summary_table(dd.load_summary(sets[name])), use_container_width=True, hide_index=True)

# ------------------------------------------------------------------- Resources
elif page == "Resources":
    st.title("Resource consumption")
    if state.state == "running" and state.pid:
        try:
            p = psutil.Process(state.pid)
            procs = [p] + p.children(recursive=True)
            rss = sum(x.memory_info().rss for x in procs) / 2**20
            cpu = sum(x.cpu_percent(0.3) for x in procs)
            c = st.columns(2)
            c[0].metric("Live monitor CPU (% of one core)", f"{cpu:.1f}")
            c[1].metric("Live monitor RSS (MiB)", f"{rss:.1f}")
        except psutil.Error:
            st.warning("Monitor process not accessible.")
    sets = dd.result_sets()
    if not sets:
        _empty("No experiment datasets found under results/.")
    else:
        name = st.selectbox("Result set", list(sets))
        r = dd.resources(sets[name])
        if r.empty:
            _empty("This result set has no valid resource samples.")
        else:
            agg = r.groupby(["experiment", "condition", "phase"]).agg(
                cpu=("cpu_percent", "mean"), rss_mib=("rss_bytes", lambda s: s.max() / 2**20)).reset_index()
            st.dataframe(agg.round(2), use_container_width=True, hide_index=True)
            st.altair_chart(alt.Chart(agg[agg.phase != "settle"]).mark_bar().encode(
                x=alt.X("condition:N", sort=None), y=alt.Y("cpu:Q", title="Mean CPU (% of one core)"),
                color=alt.Color("phase:N", scale=alt.Scale(range=SERIES)), xOffset="phase:N",
                tooltip=["experiment", "condition", "phase", "cpu"]).properties(height=280),
                use_container_width=True)

# ----------------------------------------------------------------- Experiments
elif page == "Experiments":
    st.title("Experimental results")
    sets = dd.result_sets()
    if not sets:
        _empty("No experiment datasets found. Run `craion experiment ...` then `craion analyze`.")
    else:
        name = st.selectbox("Result set", list(sets))
        summ = dd.load_summary(sets[name])
        sysi = summ.get("_system") or {}
        st.caption(f"Platform: {sysi.get('platform')} · Python {sysi.get('python')} · "
                   f"{sysi.get('cpu_logical')} vCPU · {sysi.get('ram_total_gb')} GB")
        st.dataframe(dd.summary_table(summ), use_container_width=True, hide_index=True)
        figs = sorted((ROOT / "reports").rglob("*.png"))
        if figs:
            st.subheader("Figures")
            pick = st.selectbox("Figure", [f.relative_to(ROOT / "reports").as_posix() for f in figs])
            st.image(str(ROOT / "reports" / pick), use_container_width=True)

# --------------------------------------------------------------------- v1 vs v2
elif page == "v1 vs v2":
    st.title("Baseline (v1) versus improved (v2)")
    final = ROOT / "results" / "final"
    platforms = sorted(p.name for p in final.iterdir() if (p / "v1" / "summary.json").is_file()
                       and (p / "v2" / "summary.json").is_file()) if final.is_dir() else []
    if not platforms:
        _empty("No final comparison datasets yet (expected under results/final/<platform>/v1 and v2).")
    else:
        plat = st.selectbox("Platform", platforms)
        cmp = dd.compare_engines(dd.load_summary(final / plat / "v1"), dd.load_summary(final / plat / "v2"))
        st.caption("Same scenarios, seeds and settings for both engines; scenarios were not used to develop v2.")
        st.dataframe(cmp, use_container_width=True, hide_index=True)
        metric = st.selectbox("Chart metric", ["recall", "fpr", "covered (event-based)", "latency median ms",
                                               "latency p95 ms", "alerts per detected op", "cpu % mean"])
        long = pd.concat([cmp[["experiment", "condition"]].assign(engine=v, value=cmp[f"{metric} {v}"])
                          for v in ("v1", "v2")])
        long["label"] = long.experiment + " · " + long.condition
        st.altair_chart(alt.Chart(long.dropna()).mark_bar().encode(
            y=alt.Y("label:N", sort=None, title=None), x=alt.X("value:Q", title=metric),
            color=alt.Color("engine:N", scale=alt.Scale(domain=["v1", "v2"], range=SERIES[:2])), yOffset="engine:N",
            tooltip=["label", "engine", "value"]).properties(height=max(240, 28 * len(cmp))),
            use_container_width=True)

# ---------------------------------------------------------------------- Export
elif page == "Export":
    st.title("Export")
    _download("Events log as CSV", events.drop(columns=["time"], errors="ignore"), "craion_events.csv")
    _download("Alerts as CSV", alerts_df, "craion_alerts.csv")
    sets = dd.result_sets()
    if sets:
        name = st.selectbox("Result set summary", list(sets))
        st.download_button("Summary (JSON)", json.dumps(dd.load_summary(sets[name]), indent=2).encode(),
                           file_name=f"summary_{name.replace('/', '_')}.json", mime="application/json")
        buf = io.StringIO()
        dd.summary_table(dd.load_summary(sets[name])).to_csv(buf, index=False)
        st.download_button("Summary table (CSV)", buf.getvalue().encode(), file_name="summary_table.csv",
                           mime="text/csv")
    reps = dd.reports()
    if reps:
        r = st.selectbox("Report", list(reps))
        st.download_button("Download report (Markdown)", reps[r].read_bytes(), file_name=Path(r).name,
                           mime="text/markdown")
