"""Fleet reporting aggregates for operations review."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from .risk import assess_risk
from .scheduling import overdue_orders


def count_by(rows: list[dict], field_name: str) -> dict[str, int]:
    counter = Counter(str(row.get(field_name, "unknown")) for row in rows)
    return dict(sorted(counter.items()))


def average_battery(rows: list[dict]) -> float:
    if not rows:
        return 0.0
    return round(sum(int(row.get("battery_pct", 0)) for row in rows) / len(rows), 2)


def battery_bands(rows: list[dict]) -> dict[str, int]:
    bands = {"critical": 0, "low": 0, "healthy": 0}
    for row in rows:
        battery = int(row.get("battery_pct", 0))
        if battery < 20:
            bands["critical"] += 1
        elif battery < 50:
            bands["low"] += 1
        else:
            bands["healthy"] += 1
    return bands


def build_report(
    buoys: list[dict],
    orders: list[dict],
    inventory: list[dict],
    now: datetime | None = None,
) -> dict:
    moment = now or datetime.now(timezone.utc)
    visible = buoys[:20]
    risks = [assess_risk(buoy, moment) for buoy in visible]
    return {
        "total_buoys": len(visible),
        "by_status": count_by(visible, "status"),
        "by_region": count_by(visible, "region"),
        "average_battery_pct": average_battery(visible),
        "battery_bands": battery_bands(visible),
        "risk_levels": count_by(risks, "level"),
        "open_orders": sum(
            1 for order in orders if str(order.get("status", "")).lower() in {"open", "scheduled", "in_progress"}
        ),
        "overdue_orders": len(overdue_orders(orders, moment)),
        "low_stock_skus": [
            item["sku"] for item in inventory if int(item.get("available", 0)) <= int(item.get("reorder_point", 0))
        ],
        "generated_at": moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def region_summary(buoys: list[dict]) -> list[dict]:
    regions = sorted({str(buoy.get("region", "unknown")) for buoy in buoys})
    summary = []
    for region in regions:
        rows = [buoy for buoy in buoys if buoy.get("region") == region]
        summary.append(
            {
                "region": region,
                "total": len(rows),
                "average_battery_pct": average_battery(rows),
                "by_status": count_by(rows, "status"),
            }
        )
    return summary


def reporting_probe() -> dict:
    buoys = [
        {"id": "BY-1", "region": "north", "status": "active", "battery_pct": 90,
         "last_seen_at": "2026-01-01T00:00:00Z", "inspected_at": "2025-12-01T00:00:00Z"}
    ]
    return build_report(buoys, [], [], datetime(2026, 1, 2, tzinfo=timezone.utc))
