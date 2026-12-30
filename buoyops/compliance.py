"""Inspection and operating compliance evaluation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .normalization import parse_timestamp

INSPECTION_INTERVAL_DAYS = 365


def inspection_due_at(buoy: dict) -> datetime:
    return parse_timestamp(str(buoy["inspected_at"])) + timedelta(days=INSPECTION_INTERVAL_DAYS)


def evaluate_buoy(buoy: dict, now: datetime | None = None) -> dict:
    moment = now or datetime.now(timezone.utc)
    issues: list[str] = []
    if buoy.get("status") != "decommissioned":
        if inspection_due_at(buoy) < moment:
            issues.append("inspection_overdue")
        if int(buoy.get("battery_pct", 100)) < 20:
            issues.append("battery_critical")
        last_seen = parse_timestamp(str(buoy["last_seen_at"]))
        if moment - last_seen > timedelta(hours=72):
            issues.append("telemetry_stale")
        if int(buoy.get("lamp_intensity_cd", 0)) < 500 and buoy.get("status") == "active":
            issues.append("lamp_intensity_low")
    return {
        "buoy_id": buoy.get("id"),
        "compliant": not issues,
        "issues": issues,
        "inspection_due_at": inspection_due_at(buoy).isoformat().replace("+00:00", "Z"),
    }


def evaluate_fleet(buoys: list[dict], now: datetime | None = None) -> dict:
    rows = [evaluate_buoy(buoy, now) for buoy in buoys]
    noncompliant = [row for row in rows if not row["compliant"]]
    return {
        "total": len(rows),
        "compliant": len(rows) - len(noncompliant),
        "noncompliant": len(noncompliant),
        "items": sorted(noncompliant, key=lambda row: str(row["buoy_id"])),
    }


def due_within(buoys: list[dict], now: datetime, days: int = 30) -> list[dict]:
    horizon = now + timedelta(days=days)
    rows = []
    for buoy in buoys:
        due = inspection_due_at(buoy)
        if now <= due <= horizon and buoy.get("status") != "decommissioned":
            rows.append(
                {
                    "buoy_id": buoy.get("id"),
                    "inspection_due_at": due.isoformat().replace("+00:00", "Z"),
                }
            )
    return sorted(rows, key=lambda row: (row["inspection_due_at"], str(row["buoy_id"])))


def compliance_probe() -> dict:
    buoy = {
        "id": "BY-1",
        "status": "active",
        "battery_pct": 90,
        "lamp_intensity_cd": 1200,
        "last_seen_at": "2026-01-01T00:00:00Z",
        "inspected_at": "2025-12-01T00:00:00Z",
    }
    return evaluate_buoy(buoy, datetime(2026, 1, 2, tzinfo=timezone.utc))
