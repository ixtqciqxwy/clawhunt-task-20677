"""Append only audit events with a hash chain."""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from .security import fingerprint, redact_mapping


class AuditTrail:
    def __init__(self, events: list[dict] | None = None):
        self.events = [copy.deepcopy(event) for event in (events or [])]
        self.events.sort(key=lambda event: int(event.get("sequence", 0)))

    def record(self, event_type: str, subject_id: str, details: dict | None = None) -> dict:
        previous = self.events[-1]["event_hash"] if self.events else "GENESIS"
        event = {
            "sequence": len(self.events) + 1,
            "event_type": event_type,
            "subject_id": subject_id,
            "occurred_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "details": redact_mapping(details or {}),
            "previous_hash": previous,
        }
        event["event_hash"] = fingerprint(event)
        self.events.append(event)
        return copy.deepcopy(event)

    def list_events(self, event_type: str | None = None, limit: int = 100) -> list[dict]:
        rows = self.events
        if event_type:
            rows = [event for event in rows if event.get("event_type") == event_type]
        return copy.deepcopy(rows[-max(1, limit) :])

    def verify_chain(self) -> bool:
        previous = "GENESIS"
        for expected, event in enumerate(self.events, start=1):
            if int(event.get("sequence", 0)) != expected:
                return False
            if event.get("previous_hash") != previous:
                return False
            unsigned = {key: value for key, value in event.items() if key != "event_hash"}
            if fingerprint(unsigned) != event.get("event_hash"):
                return False
            previous = str(event["event_hash"])
        return True

    def snapshot(self) -> list[dict]:
        return copy.deepcopy(self.events)


def audit_probe() -> dict:
    trail = AuditTrail()
    trail.record("probe", "BY-1", {"battery_pct": 90})
    return {"events": len(trail.events), "chain_valid": trail.verify_chain()}
