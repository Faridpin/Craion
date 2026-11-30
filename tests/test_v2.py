"""Tests for the v2.0 engine: rule, incident correlation, tracking, async hashing, sweep."""

from __future__ import annotations

import os
import time

import pytest

from craion.canary.generator import generate_canaries
from craion.detection.incidents import IncidentManager
from craion.detection.rules_v2 import IntegrityAwareRule
from craion.logging.event_log import read_jsonl
from craion.monitoring.engine_v2 import CanaryMonitorV2
from craion.monitoring.tracker import CanaryTracker

# ---------------------------------------------------------------- unit tests


def test_rule_severities():
    r = IntegrityAwareRule()
    assert r.evaluate("modified", True).severity == "high"
    assert r.evaluate("modified", False).severity == "info" and not r.evaluate("modified", False).alert
    assert r.evaluate("attrib", False).severity == "info"
    assert r.evaluate("closed_write", None, "PermissionError").severity == "medium"
    for t in ("deleted", "renamed", "moved", "missing"):
        assert r.evaluate(t, None).severity == "high"
    assert r.evaluate("replaced", False).severity == "info"
    assert r.evaluate("replaced", True).severity == "high"


def test_incident_dedup_and_escalation():
    m = IncidentManager(window_s=1.0)
    s = 1_000_000_000
    inc1, a1 = m.observe("c", 10 * s, "modified", "high", True)
    inc2, a2 = m.observe("c", 10 * s + 5_000_000, "closed_write", "high", True)
    assert a1 and not a2 and inc1.incident_id == inc2.incident_id
    inc3, a3 = m.observe("c", 13 * s, "modified", "high", True)          # after window: new incident
    assert a3 and inc3.incident_id != inc1.incident_id
    i4, a4 = m.observe("d", 20 * s, "attrib", "info", False)             # info only: no alert
    i5, a5 = m.observe("d", 20 * s + 1000, "modified", "high", True)     # escalates once
    assert not a4 and a5 and i4.incident_id == i5.incident_id
    assert m.n_alerts == 3


def test_tracker_rename_and_id_match(cfg):
    cfg = cfg.with_overrides(canary={"formats": ["txt"], "quantity_per_format": 2, "target_size_bytes": 4096})
    reg = generate_canaries(cfg)
    t = CanaryTracker(reg)
    rec = list(reg)[0]
    p = rec.path(reg.research_dir)
    new = p.with_name("renamed.txt")
    os.rename(p, new)
    t.moved(rec.canary_id, str(new))
    assert t.lookup(str(new)) == rec.canary_id and t.lookup(str(p)) is None
    # Windows-style move: deletion reported first, then the file appears elsewhere
    dest = cfg.research.scratch_dir / "elsewhere.txt"
    os.replace(new, dest)
    t.deleted(rec.canary_id)
    assert t.match_created(str(dest)) == rec.canary_id
    # an unrelated new file is not matched
    other = cfg.research.scratch_dir / "unrelated.txt"
    other.write_text("x")
    assert t.match_created(str(other)) is None


# ---------------------------------------------------------- integration tests



def _wait_for(pred, timeout=6.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture()
def v2(cfg):
    cfg = cfg.with_overrides(canary={"formats": ["txt"], "quantity_per_format": 8, "target_size_bytes": 4096},
                             v2={"correlation_window_s": 0.5, "sweep_interval_s": 0.5, "startup_check": True})
    reg = generate_canaries(cfg)
    mon = CanaryMonitorV2(cfg, reg)
    mon.start()
    time.sleep(0.4)
    yield cfg, reg, mon
    mon.stop()


def _ev(cfg):
    return [r for r in read_jsonl(cfg.logging.events_path) if r.get("record_type") == "event"]


@pytest.mark.integration
def test_v2_single_alert_per_modification(v2):
    cfg, reg, mon = v2
    rec = list(reg)[0]
    with open(rec.path(reg.research_dir), "ab") as fh:
        fh.write(b"x")
    assert _wait_for(lambda: any(e["canary_id"] == rec.canary_id and e["alert"] for e in _ev(cfg)))
    time.sleep(0.6)
    alerts = [e for e in _ev(cfg) if e["canary_id"] == rec.canary_id and e["alert"]]
    assert len(alerts) == 1 and alerts[0]["severity"] == "high"


@pytest.mark.integration
def test_v2_metadata_change_is_info(v2):
    cfg, reg, mon = v2
    rec = list(reg)[1]
    t = time.time()
    os.utime(rec.path(reg.research_dir), (t, t))
    assert _wait_for(lambda: any(e["canary_id"] == rec.canary_id for e in _ev(cfg)))
    time.sleep(1.2)  # also lets a sweep run: the sweep must not alert on an unchanged hash
    evs = [e for e in _ev(cfg) if e["canary_id"] == rec.canary_id]
    assert not any(e["alert"] for e in evs)
    assert all(e["severity"] == "info" for e in evs)


@pytest.mark.integration
def test_v2_follows_renamed_canary(v2):
    cfg, reg, mon = v2
    rec = list(reg)[2]
    p = rec.path(reg.research_dir)
    new = p.with_name(p.name + ".renamed")
    os.rename(p, new)
    assert _wait_for(lambda: any(e["canary_id"] == rec.canary_id and e["event_type"] == "renamed" for e in _ev(cfg)))
    time.sleep(0.7)  # let the rename incident close
    t_follow = time.time_ns()
    with open(new, "ab") as fh:
        fh.write(b"follow-up")
    # The follow-up change must raise an alert for this canary. On Windows the periodic sweep (0.5 s here)
    # can detect it before the delayed filesystem event arrives, so an "integrity" alert also counts.
    assert _wait_for(lambda: any(e["canary_id"] == rec.canary_id and e["alert"] and e["ts_ns"] > t_follow
                                 and e["event_type"] in ("modified", "closed_write", "integrity")
                                 for e in _ev(cfg)))


@pytest.mark.integration
def test_v2_sweep_detects_change_missed_by_events(v2):
    cfg, reg, mon = v2
    rec = list(reg)[3]
    mon.observer.unschedule_all()   # simulate lost events: the observer stops reporting
    with open(rec.path(reg.research_dir), "ab") as fh:
        fh.write(b"unseen change")
    assert _wait_for(lambda: any(e["canary_id"] == rec.canary_id and e["source"] == "sweep" and e["alert"]
                                 for e in _ev(cfg)))


def test_v2_startup_check_detects_offline_tampering(cfg):
    cfg = cfg.with_overrides(canary={"formats": ["txt"], "quantity_per_format": 3, "target_size_bytes": 4096},
                             v2={"sweep_interval_s": 0})
    reg = generate_canaries(cfg)
    recs = list(reg)
    with open(recs[0].path(reg.research_dir), "ab") as fh:
        fh.write(b"changed while monitor was off")
    os.remove(recs[1].path(reg.research_dir))
    mon = CanaryMonitorV2(cfg, reg)
    mon.start()
    try:
        assert _wait_for(lambda: {recs[0].canary_id, recs[1].canary_id}
                         <= {e["canary_id"] for e in _ev(cfg) if e["alert"] and e["source"] == "startup"})
    finally:
        mon.stop()
    assert not any(e["canary_id"] == recs[2].canary_id and e["alert"] for e in _ev(cfg))
