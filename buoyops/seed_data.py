"""Deterministic seed records and fixture loading."""

from __future__ import annotations

import copy
import json
from pathlib import Path

REGIONS = ("north", "east", "south", "west")
STATUSES = ("active", "active", "active", "maintenance", "offline", "active")


def fixture_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "fixtures"


def generated_buoys(count: int = 24) -> list[dict]:
    rows = []
    for index in range(1, count + 1):
        region = REGIONS[(index - 1) % len(REGIONS)]
        status = STATUSES[(index - 1) % len(STATUSES)]
        rows.append(
            {
                "id": f"BY-{index:03d}",
                "name": f"{region.title()} Channel Buoy {index:02d}",
                "region": region,
                "status": status,
                "latitude": round(30.8 + index * 0.017, 6),
                "longitude": round(121.2 + index * 0.021, 6),
                "depth_m": f"{8 + index * 0.375:.3f}",
                "battery_pct": 38 + ((index * 13) % 61),
                "last_seen_at": f"2026-01-{(index % 9) + 1:02d}T08:00:00Z",
                "inspected_at": f"2025-{(index % 12) + 1:02d}-15T09:00:00Z",
                "lamp_intensity_cd": 900 + index * 25,
                "mooring_type": "chain" if index % 2 else "elastic",
                "version": 1,
            }
        )
    return rows


def generated_inventory() -> list[dict]:
    return [
        {"sku": "LAMP-LED-01", "name": "LED lamp module", "quantity_on_hand": 18, "reserved": 2, "reorder_point": 4, "unit": "each"},
        {"sku": "BAT-LIPO-02", "name": "Lithium battery pack", "quantity_on_hand": 12, "reserved": 1, "reorder_point": 3, "unit": "each"},
        {"sku": "CHAIN-GALV-03", "name": "Galvanized mooring chain", "quantity_on_hand": 40, "reserved": 5, "reorder_point": 8, "unit": "metre"},
        {"sku": "SENSOR-TILT-04", "name": "Tilt sensor", "quantity_on_hand": 9, "reserved": 0, "reorder_point": 2, "unit": "each"},
        {"sku": "SOLAR-PANEL-05", "name": "Solar panel", "quantity_on_hand": 7, "reserved": 1, "reorder_point": 2, "unit": "each"},
        {"sku": "SEAL-KIT-06", "name": "Watertight seal kit", "quantity_on_hand": 25, "reserved": 3, "reorder_point": 5, "unit": "kit"},
        {"sku": "ANTENNA-07", "name": "Telemetry antenna", "quantity_on_hand": 11, "reserved": 0, "reorder_point": 2, "unit": "each"},
        {"sku": "SHACKLE-08", "name": "Mooring shackle", "quantity_on_hand": 60, "reserved": 6, "reorder_point": 10, "unit": "each"},
    ]


def generated_crews() -> list[dict]:
    return [
        {"id": "CREW-A", "name": "Harbor Crew A", "home_region": "north", "capacity": 3},
        {"id": "CREW-B", "name": "Harbor Crew B", "home_region": "east", "capacity": 3},
        {"id": "CREW-C", "name": "Harbor Crew C", "home_region": "south", "capacity": 3},
        {"id": "CREW-D", "name": "Harbor Crew D", "home_region": "west", "capacity": 3},
    ]


def generated_orders() -> list[dict]:
    return [
        {
            "id": "WO-SEED-001",
            "buoy_id": "BY-004",
            "title": "Inspect lamp and battery",
            "priority": "high",
            "status": "scheduled",
            "crew_id": "CREW-A",
            "scheduled_start": "2026-01-12T08:00:00Z",
            "scheduled_end": "2026-01-12T10:00:00Z",
            "notes": "Seed maintenance window",
            "version": 1,
        },
        {
            "id": "WO-SEED-002",
            "buoy_id": "BY-005",
            "title": "Restore telemetry link",
            "priority": "critical",
            "status": "open",
            "crew_id": "CREW-B",
            "scheduled_start": "2026-01-12T11:00:00Z",
            "scheduled_end": "2026-01-12T13:00:00Z",
            "notes": "Seed maintenance window",
            "version": 1,
        },
    ]


def _load_json(name: str, fallback: list[dict]) -> list[dict]:
    path = fixture_dir() / name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return copy.deepcopy(fallback)
    if isinstance(data, list) and data:
        return copy.deepcopy(data)
    return copy.deepcopy(fallback)


def load_seed_state() -> dict:
    return {
        "buoys": _load_json("buoys.json", generated_buoys()),
        "inventory": _load_json("inventory.json", generated_inventory()),
        "crews": _load_json("crews.json", generated_crews()),
        "work_orders": generated_orders(),
        "reservations": [],
        "telemetry": [],
        "audit_events": [],
    }


def seed_summary(state: dict | None = None) -> dict:
    data = state or load_seed_state()
    return {
        "buoys": len(data.get("buoys", [])),
        "inventory": len(data.get("inventory", [])),
        "crews": len(data.get("crews", [])),
        "work_orders": len(data.get("work_orders", [])),
    }
