"""Detection rules.

v1.0 baseline rule: any observed, non-ignored filesystem event affecting a
registered canary file is an *unexpected modification* and raises an alert.
There is no allow-listing, de-duplication, correlation or content check: the
baseline is intentionally naive so that its weaknesses can be measured.
"""

from __future__ import annotations

from dataclasses import dataclass

ALERTING_EVENT_TYPES = frozenset({"modified", "closed_write", "deleted", "renamed", "moved", "replaced"})


@dataclass(frozen=True)
class Decision:
    alert: bool
    severity: str
    reason: str


class BaselineRule:
    name = "baseline-any-change-v1"

    def evaluate(self, event_type: str, is_canary: bool, integrity_changed: bool | None) -> Decision:
        if not is_canary:
            return Decision(False, "none", "path is not a registered canary")
        if event_type in ALERTING_EVENT_TYPES:
            if integrity_changed is True:
                why = "content hash differs from registered baseline"
            elif integrity_changed is False:
                why = "content hash unchanged (metadata/no-op change)"
            else:
                why = "integrity could not be verified"
            return Decision(True, "high", f"unexpected '{event_type}' on registered canary; {why}")
        return Decision(False, "none", f"event type '{event_type}' is not alerting")
