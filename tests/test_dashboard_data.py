"""Dashboard data layer (runs without Streamlit). An AppTest smoke test runs when Streamlit is installed."""

from __future__ import annotations

import importlib.util
import time
from pathlib import Path

import pytest

from craion import dashboard_data as dd
from craion.canary.generator import generate_canaries
from craion.config import PROJECT_ROOT
from craion.monitoring.engine_v2 import CanaryMonitorV2


def test_data_layer_with_live_v2_log(cfg):
    cfg = cfg.with_overrides(canary={"formats": ["txt"], "quantity_per_format": 4, "target_size_bytes": 4096},
                             v2={"sweep_interval_s": 0})
    reg = generate_canaries(cfg)
    mon = CanaryMonitorV2(cfg, reg)
    mon.start()
    time.sleep(0.4)
    rec = list(reg)[0]
    with open(rec.path(reg.research_dir), "ab") as fh:
        fh.write(b"x")
    # wait for the alert instead of a fixed delay: Windows delivers events up to ~1.5 s late
    end = time.monotonic() + 8
    while time.monotonic() < end and dd.alerts(dd.events_log(cfg.logging.events_path)[0]).empty:
        time.sleep(0.1)
    ev, st = dd.events_log(cfg.logging.events_path)
    assert dd.monitor_state(st).state == "running"
    mon.stop()
    ev, st = dd.events_log(cfg.logging.events_path)
    assert dd.monitor_state(st).state == "stopped"
    assert len(dd.alerts(ev)) == 1
    assert not dd.incidents(ev).empty
    assert len(dd.canaries(cfg)) == 4
    integ = dd.integrity_status(cfg)
    assert sorted(integ.status.value_counts().to_dict().items()) == [("changed", 1), ("intact", 3)]


def test_result_sets_and_summary_table():
    sets = dd.result_sets()
    assert "baseline" in sets
    t = dd.summary_table(dd.load_summary(sets["baseline"]))
    assert {"experiment", "recall", "fpr"} <= set(t.columns) and len(t) > 10


def test_empty_inputs(tmp_path):
    ev, st = dd.events_log(tmp_path / "none.jsonl")
    assert ev.empty and dd.monitor_state(st).state == "never started"
    assert dd.alerts(ev).empty and dd.incidents(ev).empty


@pytest.mark.skipif(importlib.util.find_spec("streamlit") is None, reason="streamlit not installed")
def test_dashboard_renders_all_views():
    from streamlit.testing.v1 import AppTest

    app = Path(PROJECT_ROOT, "dashboard", "app.py")
    views = ["Overview", "Canaries & integrity", "Alerts & incidents", "Event timeline", "Detection statistics",
             "Resources", "Experiments", "v1 vs v2", "Export"]
    for view in views:
        at = AppTest.from_file(str(app), default_timeout=60).run()
        at.sidebar.radio[0].set_value(view).run()
        assert not at.exception, f"{view}: {at.exception}"
