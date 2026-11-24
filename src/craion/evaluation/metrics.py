"""Evaluation metrics.

Unit of measurement for classification metrics: one *trial* = one labelled
synthetic operation. A trial is predicted positive if at least one alert is
attributed to it within the detection deadline. Duplicate alerts for the same
trial do not create extra true positives; they are reported separately.
"""

from __future__ import annotations

import math
from typing import Iterable

import numpy as np
import pandas as pd

# Two-sided 95% Student-t critical values for small samples (df -> t).
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 15: 2.131, 20: 2.086, 30: 2.042, 60: 2.000}


def _safe_div(a: float, b: float) -> float | None:
    return a / b if b else None


def confusion(df: pd.DataFrame) -> dict[str, int]:
    lab = df["label"].astype(int)
    pred = df["predicted"].astype(int)
    return {
        "TP": int(((lab == 1) & (pred == 1)).sum()),
        "FN": int(((lab == 1) & (pred == 0)).sum()),
        "FP": int(((lab == 0) & (pred == 1)).sum()),
        "TN": int(((lab == 0) & (pred == 0)).sum()),
    }


def classification(df: pd.DataFrame) -> dict[str, float | int | None]:
    c = confusion(df)
    tp, fn, fp, tn = c["TP"], c["FN"], c["FP"], c["TN"]
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    if precision is None or recall is None:
        f1 = None
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {**c, "n_trials": tp + fn + fp + tn, "precision": precision, "recall": recall, "f1": f1,
            "fpr": _safe_div(fp, fp + tn), "fnr": _safe_div(fn, fn + tp)}


def latency_stats(values: Iterable[float | None]) -> dict[str, float | int | None]:
    arr = np.array([v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))], dtype=float)
    if arr.size == 0:
        return {"n": 0, "mean": None, "median": None, "p95": None, "min": None, "max": None, "std": None}
    return {"n": int(arr.size), "mean": float(arr.mean()), "median": float(np.median(arr)),
            "p95": float(np.percentile(arr, 95)), "min": float(arr.min()), "max": float(arr.max()),
            "std": float(arr.std(ddof=1)) if arr.size > 1 else 0.0}


def mean_ci(values: Iterable[float | None]) -> dict[str, float | int | None]:
    """Mean, sample SD and 95% t-interval half-width across independent repetitions."""
    arr = np.array([v for v in values if v is not None and not pd.isna(v)], dtype=float)
    n = int(arr.size)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "ci95": None}
    if n == 1:
        return {"n": 1, "mean": float(arr[0]), "sd": None, "ci95": None}
    sd = float(arr.std(ddof=1))
    df = n - 1
    t = _T95.get(df) or _T95[max(k for k in _T95 if k <= df)]
    return {"n": n, "mean": float(arr.mean()), "sd": sd, "ci95": t * sd / math.sqrt(n)}


def reliability(df: pd.DataFrame) -> dict[str, float | int | None]:
    """Event-recording reliability over positive trials."""
    pos = df[df["label"] == 1]
    if pos.empty:
        return {"n_positive": 0}
    recorded = pos["n_events"] > 0
    tc = pos["type_correct"].dropna().astype(bool)
    return {
        "n_positive": int(len(pos)),
        "event_recorded_rate": float(recorded.mean()),
        "type_correct_rate": float(tc.mean()) if len(tc) else None,
        "mean_events_per_trial": float(pos["n_events"].mean()),
        "mean_alerts_per_detected_trial": float(pos.loc[pos["predicted"] == 1, "n_alerts"].mean())
        if (pos["predicted"] == 1).any() else None,
        "duplicate_alert_rate": float((pos["duplicate_alerts"] > 0).mean()),
    }
