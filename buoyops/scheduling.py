"""Crew and buoy scheduling conflict checks."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from .normalization import parse_timestamp

ACTIVE_ORDER_STATUSES = {"open", "scheduled", "in_progress"}


def intervals_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a <= end_b and start_b <= end_a


def order_window(order: dict) -> tuple[datetime, datetime]:
    return (
        parse_timestamp(order["scheduled_start"], "scheduled_start"),
        parse_timestamp(order["scheduled_end"], "scheduled_end"),
    )


def find_conflicts(candidate: dict, orders: list[dict]) -> list[dict]:
    start, end = order_window(candidate)
    conflicts = []
    for order in orders:
        if order.get("id") == candidate.get("id"):
            continue
        if str(order.get("status", "")).lower() not in ACTIVE_ORDER_STATUSES:
            continue
        other_start, other_end = order_window(order)
        if not intervals_overlap(start, end, other_start, other_end):
            continue
        if order.get("crew_id") == candidate.get("crew_id"):
            conflicts.append({"order_id": order.get("id"), "reason": "crew_overlap"})
    return conflicts


def crew_daily_load(orders: list[dict]) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for order in orders:
        if str(order.get("status", "")).lower() not in ACTIVE_ORDER_STATUSES:
            continue
        day = str(order.get("scheduled_start", ""))[:10]
        counter[f"{order.get('crew_id')}:{day}"] += 1
    return dict(sorted(counter.items()))


def crew_capacity_exceeded(candidate: dict, orders: list[dict], limit: int = 3) -> bool:
    day = str(candidate.get("scheduled_start", ""))[:10]
    key = f"{candidate.get('crew_id')}:{day}"
    return crew_daily_load(orders).get(key, 0) >= limit


def next_available_slot(
    crew_id: str,
    orders: list[dict],
    earliest: datetime,
    duration: timedelta,
) -> dict:
    cursor = earliest
    relevant = [
        order
        for order in orders
        if order.get("crew_id") == crew_id
        and str(order.get("status", "")).lower() in ACTIVE_ORDER_STATUSES
    ]
    windows = sorted(order_window(order) for order in relevant)
    for start, end in windows:
        if cursor + duration <= start:
            break
        if cursor < end:
            cursor = end
    return {
        "crew_id": crew_id,
        "scheduled_start": cursor.isoformat().replace("+00:00", "Z"),
        "scheduled_end": (cursor + duration).isoformat().replace("+00:00", "Z"),
    }


def overdue_orders(orders: list[dict], now: datetime) -> list[dict]:
    rows = []
    for order in orders:
        if str(order.get("status", "")).lower() not in ACTIVE_ORDER_STATUSES:
            continue
        _start, end = order_window(order)
        if end < now:
            rows.append(order)
    return sorted(rows, key=lambda row: (str(row.get("scheduled_end")), str(row.get("id"))))


def scheduling_probe() -> dict:
    orders = [
        {
            "id": "WO-1",
            "buoy_id": "BY-1",
            "crew_id": "CREW-A",
            "status": "scheduled",
            "scheduled_start": "2026-01-02T08:00:00Z",
            "scheduled_end": "2026-01-02T10:00:00Z",
        }
    ]
    candidate = {
        "id": "WO-2",
        "buoy_id": "BY-2",
        "crew_id": "CREW-B",
        "status": "scheduled",
        "scheduled_start": "2026-01-02T11:00:00Z",
        "scheduled_end": "2026-01-02T12:00:00Z",
    }
    return {"conflicts": find_conflicts(candidate, orders), "load": crew_daily_load(orders)}
