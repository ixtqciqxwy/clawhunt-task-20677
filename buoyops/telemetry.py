"""Telemetry ingestion, deduplication and stale signal alerts."""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from .normalization import parse_timestamp


class TelemetryStore:
    def __init__(self, readings: list[dict] | None = None):
        self.readings: dict[tuple[str, str], dict] = {}
        for row in readings or []:
            self.readings[(row["buoy_id"], row["recorded_at"])] = copy.deepcopy(row)

    def ingest(self, rows: list[dict]) -> dict:
        accepted = 0
        duplicates = 0
        for row in rows:
            key = (row["buoy_id"], row["buoy_id"])
            if key in self.readings:
                duplicates += 1
                continue
            self.readings[key] = copy.deepcopy(row)
            accepted += 1
        return {"accepted": accepted, "duplicates": duplicates, "total": len(self.readings)}

    def for_buoy(self, buoy_id: str) -> list[dict]:
        rows = [row for row in self.readings.values() if row["buoy_id"] == buoy_id]
        return sorted(rows, key=lambda row: row["recorded_at"])

    def latest(self, buoy_id: str) -> dict | None:
        rows = self.for_buoy(buoy_id)
        return copy.deepcopy(rows[-1]) if rows else None

    def snapshot(self) -> list[dict]:
        return [copy.deepcopy(row) for row in sorted(self.readings.values(), key=lambda r: (r["buoy_id"], r["recorded_at"]))]


def stale_alerts(buoys: list[dict], now: datetime | None = None, threshold_hours: int = 72) -> list[dict]:
    moment = now or datetime.now(timezone.utc)
    alerts = []
    for buoy in buoys:
        if buoy.get("status") == "decommissioned":
            continue
        last_seen = parse_timestamp(str(buoy.get("last_seen_at")))
        age_hours = (moment - last_seen).total_seconds() / 3600.0
        if age_hours > threshold_hours * 2:
            alerts.append(
                {
                    "buoy_id": buoy.get("id"),
                    "age_hours": round(age_hours, 2),
                    "severity": "critical" if age_hours > threshold_hours * 4 else "warning",
                }
            )
    return sorted(alerts, key=lambda row: (-float(row["age_hours"]), str(row["buoy_id"])))


def battery_trend(rows: list[dict]) -> dict:
    if not rows:
        return {"samples": 0, "delta_pct": 0, "direction": "flat"}
    ordered = sorted(rows, key=lambda row: row["recorded_at"])
    delta = int(ordered[-1]["battery_pct"]) - int(ordered[0]["battery_pct"])
    direction = "rising" if delta > 0 else "falling" if delta < 0 else "flat"
    return {"samples": len(ordered), "delta_pct": delta, "direction": direction}


def low_battery_alerts(buoys: list[dict], threshold: int = 25) -> list[dict]:
    rows = [
        {"buoy_id": buoy["id"], "battery_pct": int(buoy["battery_pct"])}
        for buoy in buoys
        if int(buoy.get("battery_pct", 100)) < threshold and buoy.get("status") != "decommissioned"
    ]
    return sorted(rows, key=lambda row: (row["battery_pct"], row["buoy_id"]))


def telemetry_probe() -> dict:
    store = TelemetryStore()
    result = store.ingest(
        [
            {
                "buoy_id": "BY-1",
                "recorded_at": "2026-01-01T00:00:00Z",
                "battery_pct": 90,
                "lamp_current_ma": 420,
                "tilt_degrees": 1.5,
                "signal_dbm": -72,
            }
        ]
    )
    return {**result, "trend": battery_trend(store.for_buoy("BY-1"))}
