"""Spare parts ledger with reservation and idempotency state."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone

from .errors import ConflictError, NotFoundError
from .models import public_inventory
from .normalization import normalize_sku


def reservation_fingerprint(order_id: str, items: list[dict]) -> str:
    canonical = json.dumps(
        {"order_id": order_id, "items": sorted(items, key=lambda item: item["sku"])},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class InventoryLedger:
    def __init__(self, items: list[dict], reservations: list[dict] | None = None):
        self.items = {normalize_sku(item["sku"]): copy.deepcopy(item) for item in items}
        self.reservations = {row["id"]: copy.deepcopy(row) for row in (reservations or [])}
        self.idempotency: dict[str, dict] = {}
        for row in self.reservations.values():
            key = str(row.get("idempotency_key", ""))
            if key:
                self.idempotency[key] = {
                    "fingerprint": reservation_fingerprint(row["order_id"], row["items"]),
                    "reservation_id": row["id"],
                }

    def snapshot(self) -> list[dict]:
        return [public_inventory(self.items[sku]) for sku in sorted(self.items)]

    def get(self, sku: str) -> dict:
        key = normalize_sku(sku)
        if key not in self.items:
            raise NotFoundError(f"inventory item {key} was not found")
        return public_inventory(self.items[key])

    def available(self, sku: str) -> int:
        item = self.get(sku)
        return int(item["available"])

    def restock(self, sku: str, quantity: int) -> dict:
        key = normalize_sku(sku)
        if key not in self.items:
            raise NotFoundError(f"inventory item {key} was not found")
        if quantity < 1:
            raise ConflictError("restock quantity must be positive")
        self.items[key]["quantity_on_hand"] = int(self.items[key]["quantity_on_hand"]) + quantity
        return self.get(key)

    def low_stock(self) -> list[dict]:
        rows = []
        for item in self.snapshot():
            if int(item["available"]) <= int(item.get("reorder_point", 0)):
                rows.append(item)
        return rows

    def reserve(self, order_id: str, items: list[dict], idempotency_key: str) -> tuple[dict, bool]:
        fingerprint = reservation_fingerprint(order_id, items)
        if idempotency_key and idempotency_key in self.idempotency:
            record = self.idempotency[idempotency_key]
            if record.get("fingerprint") != fingerprint:
                raise ConflictError("idempotency key was used with a different payload")
            reservation_id = record.get("reservation_id")
            if reservation_id in self.reservations:
                return copy.deepcopy(self.reservations[reservation_id]), True
        reservation_id = "RSV-" + hashlib.sha256(
            f"{order_id}:{fingerprint}:{idempotency_key}".encode("utf-8")
        ).hexdigest()[:12].upper()
        if idempotency_key:
            self.idempotency[idempotency_key] = {
                "fingerprint": fingerprint,
                "reservation_id": reservation_id,
            }
        for item in items:
            sku = normalize_sku(item["sku"])
            if sku not in self.items:
                raise NotFoundError(f"inventory item {sku} was not found")
            available = int(self.items[sku]["quantity_on_hand"]) - int(self.items[sku].get("reserved", 0))
            if int(item["quantity"]) > available:
                raise ConflictError(f"insufficient stock for {sku}")
            self.items[sku]["reserved"] = int(self.items[sku].get("reserved", 0)) + int(item["quantity"])
        reservation = {
            "id": reservation_id,
            "order_id": order_id,
            "items": copy.deepcopy(items),
            "idempotency_key": idempotency_key,
            "status": "reserved",
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        self.reservations[reservation_id] = reservation
        return copy.deepcopy(reservation), False

    def release(self, reservation_id: str) -> dict:
        if reservation_id not in self.reservations:
            raise NotFoundError(f"reservation {reservation_id} was not found")
        reservation = self.reservations[reservation_id]
        if reservation.get("status") == "released":
            return copy.deepcopy(reservation)
        for item in reservation["items"]:
            sku = normalize_sku(item["sku"])
            current = int(self.items[sku].get("reserved", 0))
            self.items[sku]["reserved"] = max(0, current - int(item["quantity"]))
        reservation["status"] = "released"
        return copy.deepcopy(reservation)


def inventory_probe() -> dict:
    ledger = InventoryLedger(
        [{"sku": "LAMP-LED-01", "name": "LED lamp", "quantity_on_hand": 4, "reserved": 1}]
    )
    return {"available": ledger.available("LAMP-LED-01"), "low_stock": len(ledger.low_stock())}
