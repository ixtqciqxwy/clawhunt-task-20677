"""Risk scoring for buoy condition and inspection urgency."""

from __future__ import annotations

from datetime import datetime, timezone

from .normalization import parse_timestamp

STATUS_POINTS = {
    "active": 0,
    "maintenance": 18,
    "offline": 42,
    "decommissioned": 8,
}


def _age_days(value: str, now: datetime) -> float:
    then = parse_timestamp(value)
    return max(0.0, (now - then).total_seconds() / 86400.0)


def battery_points(battery_pct: int) -> int:
    battery = max(0, min(100, int(battery_pct)))
    if battery >= 70:
        return 0
    if battery >= 50:
        return 8
    if battery >= 30:
        return 18
    if battery >= 15:
        return 30
    return 42


def staleness_points(last_seen_at: str, now: datetime) -> int:
    age = _age_days(last_seen_at, now)
    if age <= 1:
        return 0
    if age <= 7:
        return 6
    if age <= 30:
        return 14
    return 24


def inspection_points(inspected_at: str, now: datetime) -> int:
    age = _age_days(inspected_at, now)
    if age <= 90:
        return 0
    if age <= 180:
        return 8
    if age <= 365:
        return 16
    return 24


def risk_band(score: int) -> str:
    if score >= 80:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def assess_risk(buoy: dict, now: datetime | None = None) -> dict:
    moment = now or datetime.now(timezone.utc)
    factors = {
        "status": STATUS_POINTS.get(str(buoy.get("status", "active")), 12),
        "battery": battery_points(int(buoy.get("battery_pct", 100))),
        "staleness": staleness_points(str(buoy.get("last_seen_at")), moment),
        "inspection": inspection_points(str(buoy.get("inspected_at")), moment),
    }
    score = min(100, sum(factors.values()))
    return {
        "buoy_id": buoy.get("id"),
        "score": score,
        "level": risk_band(score),
        "factors": factors,
        "assessed_at": moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def rank_by_risk(buoys: list[dict], now: datetime | None = None) -> list[dict]:
    ranked = [assess_risk(buoy, now) for buoy in buoys]
    return sorted(ranked, key=lambda row: (-int(row["score"]), str(row["buoy_id"])))


def risk_probe() -> dict:
    buoy = {
        "id": "BY-PROBE",
        "status": "active",
        "battery_pct": 95,
        "last_seen_at": "2026-01-01T00:00:00Z",
        "inspected_at": "2025-12-01T00:00:00Z",
    }
    return assess_risk(buoy, datetime(2026, 1, 2, tzinfo=timezone.utc))
