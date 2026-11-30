"""v2.0 integrity-aware detection rule (improvement I2).

Problem (baseline F3): every observed change alerted, including metadata-only
changes whose content hash was unchanged (40 % FPR on Linux).

Rule: severity follows what actually changed.

* content changed (hash differs from the registered baseline)   -> high
* availability changed (deleted, renamed, moved, replaced)       -> high
  (a replacement with byte-identical content is info: e.g. an editor's
  atomic save that wrote the same bytes back)
* content could not be verified (file locked / unreadable)       -> medium
* metadata-only change (hash unchanged: timestamps, attributes,
  open-for-write without writing)                                -> info (logged, no alert)

Trade-off (documented, measured in the evaluation): a change that is fully
reverted before CRAION hashes the file is classified as info.
"""

from __future__ import annotations

from dataclasses import dataclass

AVAILABILITY_TYPES = frozenset({"deleted", "renamed", "moved", "missing"})
CONTENT_TYPES = frozenset({"modified", "closed_write", "attrib", "integrity"})
ALERT_SEVERITIES = frozenset({"high", "medium"})


@dataclass(frozen=True)
class DecisionV2:
    severity: str          # high | medium | info
    reason: str

    @property
    def alert(self) -> bool:
        return self.severity in ALERT_SEVERITIES


class IntegrityAwareRule:
    name = "integrity-aware-v2"

    def evaluate(self, event_type: str, integrity_changed: bool | None, verify_error: str | None = None) -> DecisionV2:
        if event_type in AVAILABILITY_TYPES:
            return DecisionV2("high", f"canary {event_type} (availability changed)")
        if event_type == "replaced":
            if integrity_changed is False:
                return DecisionV2("info", "canary replaced by byte-identical content")
            if integrity_changed is None:
                return DecisionV2("high", "canary replaced; new content could not be verified")
            return DecisionV2("high", "canary replaced with different content")
        if event_type in CONTENT_TYPES:
            if integrity_changed is True:
                return DecisionV2("high", "canary content differs from registered baseline")
            if integrity_changed is False:
                return DecisionV2("info", "metadata-only change; content hash unchanged")
            return DecisionV2("medium", f"content could not be verified ({verify_error or 'unknown'})")
        return DecisionV2("info", f"event type '{event_type}' is informational")
