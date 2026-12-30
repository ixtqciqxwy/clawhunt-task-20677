"""Record shapes for buoys, work orders, inventory and telemetry."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any

BUOY_STATUSES = ("active", "maintenance", "offline", "decommissioned")
ORDER_STATUSES = ("open", "scheduled", "in_progress", "completed", "cancelled")
PRIORITIES = ("low", "normal", "high", "critical")
REGIONS = ("north", "east", "south", "west", "central")


@dataclass(slots=True)
class Buoy:
    id: str
    name: str
    region: str
    status: str
    latitude: float
    longitude: float
    depth_m: str
    battery_pct: int
    last_seen_at: str
    inspected_at: str
    lamp_intensity_cd: int = 1200
    mooring_type: str = "chain"
    version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Buoy":
        allowed = {name for name in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{key: value for key, value in data.items() if key in allowed})


@dataclass(slots=True)
class WorkOrder:
    id: str
    buoy_id: str
    title: str
    priority: str
    status: str
    crew_id: str
    scheduled_start: str
    scheduled_end: str
    notes: str = ""
    version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkOrder":
        allowed = {name for name in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{key: value for key, value in data.items() if key in allowed})


@dataclass(slots=True)
class InventoryItem:
    sku: str
    name: str
    quantity_on_hand: int
    reserved: int = 0
    reorder_point: int = 2
    unit: str = "each"

    @property
    def available(self) -> int:
        return self.quantity_on_hand - self.reserved

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["available"] = self.available
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InventoryItem":
        allowed = {name for name in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{key: value for key, value in data.items() if key in allowed})


@dataclass(slots=True)
class Reservation:
    id: str
    order_id: str
    items: list[dict[str, Any]]
    idempotency_key: str
    status: str = "reserved"
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class TelemetryReading:
    buoy_id: str
    recorded_at: str
    battery_pct: int
    lamp_current_ma: int
    tilt_degrees: float
    signal_dbm: int

    def key(self) -> tuple[str, str]:
        return (self.buoy_id, self.recorded_at)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class AuditEvent:
    sequence: int
    event_type: str
    subject_id: str
    occurred_at: str
    details: dict[str, Any] = field(default_factory=dict)
    previous_hash: str = ""
    event_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def buoy_depth_value(buoy: dict[str, Any]) -> Decimal:
    return Decimal(str(buoy.get("depth_m", "0")))


def public_buoy(data: dict[str, Any]) -> dict[str, Any]:
    buoy = Buoy.from_dict(dict(data))
    result = buoy.to_dict()
    result["depth_m"] = float(Decimal(buoy.depth_m))
    return result


def public_order(data: dict[str, Any]) -> dict[str, Any]:
    return WorkOrder.from_dict(dict(data)).to_dict()


def public_inventory(data: dict[str, Any]) -> dict[str, Any]:
    return InventoryItem.from_dict(dict(data)).to_dict()


def model_catalog() -> dict[str, list[str]]:
    return {
        "buoy_statuses": list(BUOY_STATUSES),
        "order_statuses": list(ORDER_STATUSES),
        "priorities": list(PRIORITIES),
        "regions": list(REGIONS),
    }
