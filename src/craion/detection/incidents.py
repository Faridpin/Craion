"""Per-canary incident correlation and alert de-duplication (improvement I3).

Problem (baseline F4): one operation produced 1.75 alerts on average on Linux
(``modified`` + ``closed_write``; up to 4 for delete-and-recreate).

Events for the same canary that arrive within ``window_s`` of the previous
event of an open incident are merged into that incident. The *first*
alert-worthy event of an incident raises the alert immediately (no added
latency); later events update the incident without raising new alerts. An
incident that so far contains only informational events escalates once, when
its first alert-worthy event arrives.
"""

from __future__ import annotations

import itertools
import threading
from dataclasses import dataclass, field


@dataclass
class Incident:
    incident_id: int
    canary_id: str
    first_ns: int
    last_ns: int
    alerted: bool = False
    severity: str = "info"
    event_types: list[str] = field(default_factory=list)
    n_events: int = 0


_RANK = {"info": 0, "medium": 1, "high": 2}


class IncidentManager:
    def __init__(self, window_s: float = 1.0):
        self.window_ns = int(window_s * 1e9)
        self._open: dict[str, Incident] = {}
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self.n_incidents = 0
        self.n_alerts = 0

    def observe(self, canary_id: str, ts_ns: int, event_type: str, severity: str, alert_worthy: bool) -> tuple[Incident, bool]:
        """Register an event. Returns (incident, raise_alert_now)."""
        with self._lock:
            inc = self._open.get(canary_id)
            if inc is None or ts_ns - inc.last_ns > self.window_ns:
                inc = Incident(next(self._ids), canary_id, ts_ns, ts_ns)
                self._open[canary_id] = inc
                self.n_incidents += 1
            inc.last_ns = max(inc.last_ns, ts_ns)
            inc.n_events += 1
            if event_type not in inc.event_types:
                inc.event_types.append(event_type)
            if _RANK.get(severity, 0) > _RANK.get(inc.severity, 0):
                inc.severity = severity
            raise_now = alert_worthy and not inc.alerted
            if raise_now:
                inc.alerted = True
                self.n_alerts += 1
            return inc, raise_now

    def is_open_alerted(self, canary_id: str, now_ns: int) -> bool:
        with self._lock:
            inc = self._open.get(canary_id)
            return bool(inc and inc.alerted and now_ns - inc.last_ns <= self.window_ns)
