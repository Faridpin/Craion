from __future__ import annotations

import pandas as pd
import pytest

from craion.detection.rules import BaselineRule
from craion.evaluation.harness import attribute
from craion.evaluation.metrics import classification, latency_stats, mean_ci


def test_classification_counts():
    df = pd.DataFrame({"label": [1, 1, 1, 0, 0, 0, 0], "predicted": [1, 1, 0, 1, 0, 0, 0]})
    m = classification(df)
    assert (m["TP"], m["FN"], m["FP"], m["TN"]) == (2, 1, 1, 3)
    assert m["precision"] == pytest.approx(2 / 3)
    assert m["recall"] == pytest.approx(2 / 3)
    assert m["f1"] == pytest.approx(2 / 3)
    assert m["fpr"] == pytest.approx(0.25)
    assert m["fnr"] == pytest.approx(1 / 3)


def test_classification_undefined_metrics_are_none():
    m = classification(pd.DataFrame({"label": [1, 1], "predicted": [1, 1]}))
    assert m["fpr"] is None and m["recall"] == 1.0


def test_latency_stats():
    s = latency_stats([1.0, 2.0, 3.0, None, 4.0])
    assert s["n"] == 4 and s["median"] == 2.5 and s["mean"] == 2.5
    assert latency_stats([])["mean"] is None


def test_mean_ci():
    r = mean_ci([1.0, 2.0, 3.0])
    assert r["mean"] == 2.0 and r["ci95"] == pytest.approx(4.303 * 1.0 / 3 ** 0.5)


def test_baseline_rule():
    rule = BaselineRule()
    assert rule.evaluate("modified", True, True).alert
    assert rule.evaluate("modified", True, False).alert          # naive: metadata change still alerts
    assert rule.evaluate("deleted", True, None).alert
    assert not rule.evaluate("modified", False, True).alert
    assert not rule.evaluate("opened", True, None).alert


def _trial(i, cid, label, start, end, types="modified"):
    return {"trial": i, "op": "x", "label": label, "expected_types": types, "canary_id": cid,
            "op_start_ns": start, "op_end_ns": end}


def test_attribution_windows_and_deadline():
    s = 1_000_000_000
    trials = [_trial(0, "a", 1, 10 * s, 11 * s), _trial(1, "a", 1, 20 * s, 21 * s),
              _trial(2, "b", 0, 10 * s, 11 * s, ""), _trial(3, "c", 1, 10 * s, 11 * s)]
    events = [
        {"canary_id": "a", "ts_ns": 11 * s + 5_000_000, "alert": True, "event_type": "modified"},
        {"canary_id": "a", "ts_ns": 12 * s, "alert": True, "event_type": "modified"},
        {"canary_id": "a", "ts_ns": 22 * s, "alert": True, "event_type": "deleted"},
        {"canary_id": "c", "ts_ns": 30 * s, "alert": True, "event_type": "modified"},  # too late
    ]
    out = {t["trial"]: t for t in attribute(trials, events, deadline_s=5.0)}
    assert out[0]["predicted"] == 1 and out[0]["n_alerts"] == 2 and out[0]["duplicate_alerts"] == 1
    assert out[0]["latency_s"] == pytest.approx(0.005)
    assert out[1]["n_alerts"] == 1 and out[1]["type_correct"] is False
    assert out[2]["predicted"] == 0 and out[2]["type_correct"] is None
    assert out[3]["predicted"] == 0 and out[3]["late_alerts"] == 1


def test_latency_uses_alert_emission_time():
    s = 1_000_000_000
    trials = [_trial(0, "a", 1, 10 * s, 10 * s + 1_000_000)]
    ev_new = [{"canary_id": "a", "ts_ns": 10 * s + 2_000_000, "emitted_ts_ns": 10 * s + 9_000_000,
               "alert": True, "event_type": "modified"}]
    ev_old = [{"canary_id": "a", "ts_ns": 10 * s + 2_000_000, "processing_time_s": 0.007,
               "alert": True, "event_type": "modified"}]
    for evs in (ev_new, ev_old):
        t = attribute(trials, evs, 5.0)[0]
        assert t["latency_s"] == pytest.approx(0.008)
        assert t["delivery_latency_s"] == pytest.approx(0.001)
