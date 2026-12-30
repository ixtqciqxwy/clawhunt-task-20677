"""Application service coordinating records, parts, cache and transport."""

from __future__ import annotations

import copy
import json
import threading
from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote

from .audit_trail import AuditTrail
from .cache import CacheGateway
from .compliance import evaluate_fleet
from .errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    PreconditionFailedError,
    PreconditionRequiredError,
    ValidationError,
    error_payload,
    field_error,
)
from .geo import bounding_box, centroid, within_radius
from .importers import parse_buoy_csv
from .inventory import InventoryLedger
from .models import model_catalog, public_buoy, public_inventory, public_order
from .normalization import clean_text, normalize_code, normalize_region, normalize_status, parse_timestamp
from .pagination import paginate, parse_page, parse_page_size, stable_sort
from .reporting import build_report, region_summary
from .repository import RepositoryGateway
from .risk import assess_risk, rank_by_risk
from .routing import plan_route
from .scheduling import crew_capacity_exceeded, find_conflicts, next_available_slot, overdue_orders
from .security import etag_for, fingerprint, redact_mapping
from .telemetry import TelemetryStore, battery_trend, low_battery_alerts, stale_alerts
from .validation import (
    validate_buoy_payload,
    validate_reservation_payload,
    validate_telemetry_payload,
    validate_work_order_payload,
)

VERSION = "3.0.0"


class BuoyOpsApplication:
    def __init__(
        self,
        repository: RepositoryGateway | None = None,
        cache: CacheGateway | None = None,
        state: dict | None = None,
    ):
        self.repository = repository or RepositoryGateway()
        self.cache = cache or CacheGateway()
        loaded = copy.deepcopy(state) if state is not None else self.repository.load_state()
        self.buoys = {row["id"]: copy.deepcopy(row) for row in loaded.get("buoys", [])}
        self.orders = {row["id"]: copy.deepcopy(row) for row in loaded.get("work_orders", [])}
        self.crews = {row["id"]: copy.deepcopy(row) for row in loaded.get("crews", [])}
        self.inventory = InventoryLedger(loaded.get("inventory", []), loaded.get("reservations", []))
        self.telemetry = TelemetryStore(loaded.get("telemetry", []))
        self.audit = AuditTrail(loaded.get("audit_events", []))
        self.lock = threading.RLock()

    def _record(self, event_type: str, subject_id: str, details: dict | None = None) -> dict:
        event = self.audit.record(event_type, subject_id, details or {})
        self.repository.save_record("audit_events", {**event, "id": str(event["sequence"])})
        return event

    def _invalidate(self) -> None:
        return None

    def health(self) -> dict:
        database = self.repository.health()
        cache = self.cache.health()
        return {
            "status": "ok" if database["ok"] and cache["ok"] else "degraded",
            "version": VERSION,
            "database": database,
            "cache": cache,
            "buoys": len(self.buoys),
            "work_orders": len(self.orders),
        }

    def catalog(self) -> dict:
        return {"version": VERSION, **model_catalog(), "crews": [self.crews[key] for key in sorted(self.crews)]}

    def list_buoys(
        self,
        region: str | None = None,
        status: str | None = None,
        page: object = 1,
        page_size: object = 20,
        sort: str = "name",
    ) -> dict:
        with self.lock:
            rows = [public_buoy(row) for row in self.buoys.values()]
            if region:
                rows = [row for row in rows if row["region"] == region]
            if status:
                rows = [row for row in rows if row["status"] == status]
            ordered = stable_sort(rows, sort)
            return paginate(ordered, parse_page(page), parse_page_size(page_size))

    def get_buoy(self, buoy_id: str) -> dict:
        key = normalize_code(buoy_id)
        with self.lock:
            if key not in self.buoys:
                raise NotFoundError(f"buoy {key} was not found")
            return public_buoy(self.buoys[key])

    def buoy_etag(self, buoy_id: str) -> str:
        return "W/" + etag_for(self.get_buoy(buoy_id))

    def upsert_buoy(self, payload: dict, *, path_id: str | None = None, if_match: str | None = None) -> dict:
        with self.lock:
            cleaned = validate_buoy_payload(payload, path_id=path_id)
            existing = self.buoys.get(cleaned["id"])
            if path_id is not None and existing is not None:
                if if_match is None:
                    raise PreconditionRequiredError("If-Match header is required")
            cleaned["version"] = int(existing.get("version", 1)) + 1 if existing else 1
            self.buoys[cleaned["id"]] = copy.deepcopy(cleaned)
            self.repository.save_record("buoys", cleaned)
            self._record("buoy_upserted", cleaned["id"], {"region": cleaned["region"], "status": cleaned["status"]})
            self._invalidate()
            return public_buoy(cleaned)

    def delete_buoy(self, buoy_id: str) -> dict:
        key = normalize_code(buoy_id)
        with self.lock:
            if key not in self.buoys:
                raise NotFoundError(f"buoy {key} was not found")
            removed = self.buoys.pop(key)
            removed["status"] = "decommissioned"
            removed["version"] = int(removed.get("version", 1)) + 1
            self.repository.save_record("buoys", removed)
            self._record("buoy_decommissioned", key, {})
            self._invalidate()
            return {"id": key, "status": "decommissioned", "version": removed["version"]}

    def nearby_buoys(self, latitude: float, longitude: float, radius_km: float) -> dict:
        origin = {"latitude": latitude, "longitude": longitude}
        rows = [public_buoy(row) for row in self.buoys.values()]
        return {
            "origin": origin,
            "radius_km": radius_km,
            "items": within_radius(origin, rows, radius_km),
            "bounding_box": bounding_box(rows),
            "centroid": centroid(rows),
        }

    def risk_for(self, buoy_id: str, now: str | None = None) -> dict:
        buoy = self.get_buoy(buoy_id)
        moment = parse_timestamp(now, "now") if now else datetime.now(timezone.utc)
        return assess_risk(buoy, moment)

    def risk_ranking(self, now: str | None = None, limit: int = 10) -> dict:
        moment = parse_timestamp(now, "now") if now else datetime.now(timezone.utc)
        rows = rank_by_risk([public_buoy(row) for row in self.buoys.values()], moment)
        return {"items": rows[: max(1, limit)], "total": len(rows)}

    def route(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ValidationError([field_error("body", "must be a JSON object")])
        origin = payload.get("origin") or {}
        try:
            origin_point = {"latitude": float(origin["latitude"]), "longitude": float(origin["longitude"])}
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError([field_error("origin", "must contain latitude and longitude")]) from exc
        buoy_ids = [normalize_code(value) for value in payload.get("buoy_ids", [])]
        with self.lock:
            return plan_route(origin_point, buoy_ids, self.buoys)

    def list_orders(self, crew_id: str | None = None, status: str | None = None) -> dict:
        with self.lock:
            rows = [public_order(row) for row in self.orders.values()]
            if crew_id:
                rows = [row for row in rows if row["crew_id"] == normalize_code(crew_id)]
            if status:
                rows = [row for row in rows if row["status"] == normalize_status(status)]
            rows.sort(key=lambda row: (row["scheduled_start"], row["id"]))
            return {"items": rows, "total": len(rows)}

    def schedule_order(self, payload: dict) -> dict:
        with self.lock:
            cleaned = validate_work_order_payload(payload)
            if cleaned["buoy_id"] not in self.buoys:
                raise NotFoundError(f"buoy {cleaned['buoy_id']} was not found")
            if cleaned["crew_id"] not in self.crews:
                raise NotFoundError(f"crew {cleaned['crew_id']} was not found")
            if cleaned["id"] in self.orders:
                raise ConflictError(f"work order {cleaned['id']} already exists")
            conflicts = find_conflicts(cleaned, list(self.orders.values()))
            if conflicts:
                raise ConflictError("schedule conflict: " + json.dumps(conflicts, sort_keys=True))
            if crew_capacity_exceeded(cleaned, list(self.orders.values()), limit=3):
                raise ConflictError("crew daily capacity exceeded")
            self.orders[cleaned["id"]] = copy.deepcopy(cleaned)
            self.repository.save_record("work_orders", cleaned)
            self._record("work_order_scheduled", cleaned["id"], {"crew_id": cleaned["crew_id"]})
            self._invalidate()
            return public_order(cleaned)

    def next_slot(self, crew_id: str, earliest: str, duration_hours: float = 2.0) -> dict:
        from datetime import timedelta

        moment = parse_timestamp(earliest, "earliest")
        return next_available_slot(
            normalize_code(crew_id),
            list(self.orders.values()),
            moment,
            timedelta(hours=float(duration_hours)),
        )

    def inventory_snapshot(self) -> dict:
        with self.lock:
            rows = self.inventory.snapshot()
            return {"items": rows, "total": len(rows), "low_stock": self.inventory.low_stock()}

    def reserve_parts(self, payload: dict, idempotency_key: str | None = None) -> tuple[dict, bool]:
        with self.lock:
            cleaned = validate_reservation_payload(payload)
            if cleaned["order_id"] not in self.orders:
                raise NotFoundError(f"work order {cleaned['order_id']} was not found")
            key = clean_text(idempotency_key or cleaned.get("idempotency_key"))
            if not key:
                raise ValidationError([field_error("idempotency_key", "is required")])
            reservation, replayed = self.inventory.reserve(cleaned["order_id"], cleaned["items"], key)
            if not replayed:
                self.repository.save_record("reservations", reservation)
                for item in cleaned["items"]:
                    self.repository.save_record("inventory", self.inventory.items[item["sku"]])
                self._record("parts_reserved", reservation["id"], {"order_id": cleaned["order_id"]})
                self._invalidate()
            return reservation, replayed

    def release_reservation(self, reservation_id: str) -> dict:
        with self.lock:
            reservation = self.inventory.release(normalize_code(reservation_id))
            self.repository.save_record("reservations", reservation)
            for item in reservation["items"]:
                self.repository.save_record("inventory", self.inventory.items[item["sku"]])
            self._record("parts_released", reservation["id"], {})
            self._invalidate()
            return reservation

    def import_buoys_csv(self, text: str) -> dict:
        with self.lock:
            parsed = parse_buoy_csv(text)
            imported = []
            for row in parsed["imported"]:
                existing = self.buoys.get(row["id"])
                row["version"] = int(existing.get("version", 1)) + 1 if existing else 1
                self.buoys[row["id"]] = copy.deepcopy(row)
                self.repository.save_record("buoys", row)
                imported.append(public_buoy(row))
            if imported:
                self._record("buoys_imported", "csv", {"count": len(imported)})
                self._invalidate()
            return {
                "imported": len(imported),
                "rejected": len(parsed["rejected"]),
                "items": imported,
                "errors": parsed["rejected"],
            }

    def ingest_telemetry(self, payload: dict) -> dict:
        with self.lock:
            rows = validate_telemetry_payload(payload)
            for row in rows:
                if row["buoy_id"] not in self.buoys:
                    raise NotFoundError(f"buoy {row['buoy_id']} was not found")
            result = self.telemetry.ingest(rows)
            for row in rows:
                self.repository.save_record(
                    "telemetry",
                    {**row, "id": f"{row['buoy_id']}:{row['recorded_at']}"},
                )
                buoy = self.buoys[row["buoy_id"]]
                if row["recorded_at"] >= str(buoy.get("last_seen_at", "")):
                    buoy["last_seen_at"] = row["recorded_at"]
                    buoy["battery_pct"] = row["battery_pct"]
                    self.repository.save_record("buoys", buoy)
            self._record("telemetry_ingested", "batch", result)
            self._invalidate()
            return result

    def telemetry_for(self, buoy_id: str) -> dict:
        key = normalize_code(buoy_id)
        if key not in self.buoys:
            raise NotFoundError(f"buoy {key} was not found")
        rows = self.telemetry.for_buoy(key)
        return {"buoy_id": key, "items": rows, "total": len(rows), "trend": battery_trend(rows)}

    def alerts(self, now: str | None = None) -> dict:
        moment = parse_timestamp(now, "now") if now else datetime.now(timezone.utc)
        rows = [public_buoy(row) for row in self.buoys.values()]
        return {
            "stale": stale_alerts(rows, moment),
            "low_battery": low_battery_alerts(rows),
            "overdue_orders": [public_order(row) for row in overdue_orders(list(self.orders.values()), moment)],
        }

    def compliance(self, now: str | None = None) -> dict:
        moment = parse_timestamp(now, "now") if now else datetime.now(timezone.utc)
        return evaluate_fleet([public_buoy(row) for row in self.buoys.values()], moment)

    def report(self, now: str | None = None, use_cache: bool = True) -> dict:
        with self.lock:
            if use_cache and now is None:
                cached = self.cache.cached_report()
                if cached is not None:
                    return {**cached, "cache": "hit"}
            moment = parse_timestamp(now, "now") if now else datetime.now(timezone.utc)
            result = build_report(
                [public_buoy(row) for row in self.buoys.values()],
                list(self.orders.values()),
                self.inventory.snapshot(),
                moment,
            )
            result["regions"] = region_summary([public_buoy(row) for row in self.buoys.values()])
            if use_cache and now is None:
                self.cache.store_report(result)
                result = {**result, "cache": "miss"}
            return result

    def audit_events(self, event_type: str | None = None) -> dict:
        rows = self.audit.list_events(event_type)
        return {"items": rows, "total": len(rows), "chain_valid": self.audit.verify_chain()}

    def state_digest(self) -> dict:
        state = {
            "buoys": [self.buoys[key] for key in sorted(self.buoys)],
            "orders": [self.orders[key] for key in sorted(self.orders)],
            "inventory": self.inventory.snapshot(),
            "reservations": [self.inventory.reservations[key] for key in sorted(self.inventory.reservations)],
        }
        return {"digest": fingerprint(redact_mapping(state)), "buoys": len(self.buoys), "orders": len(self.orders)}

    def dispatch_http(
        self,
        method: str,
        path: str,
        query: dict,
        headers: dict,
        body: bytes,
    ) -> tuple[int, dict, bytes]:
        cors = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        }
        try:
            if method == "OPTIONS":
                return 204, {**cors, "Content-Length": "0"}, b""
            status, payload, extra = self._route(method, path, query, headers, body)
            encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
            return status, {**cors, "Content-Type": "application/json", **extra}, encoded
        except DomainError as exc:
            status, payload = error_payload(exc)
            if isinstance(exc, ValidationError):
                status = 400
            encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
            return status, {**cors, "Content-Type": "application/json"}, encoded

    def _json_body(self, body: bytes) -> dict:
        if not body:
            raise ValidationError([field_error("body", "must contain JSON")])
        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError([field_error("body", "must contain valid JSON")]) from exc
        if not isinstance(data, dict):
            raise ValidationError([field_error("body", "must be a JSON object")])
        return data

    def _route(self, method: str, path: str, query: dict, headers: dict, body: bytes) -> tuple[int, dict, dict]:
        parts = [unquote(part) for part in path.strip("/").split("/") if part]
        if method == "GET" and parts == ["health"]:
            health = self.health()
            return (200 if health["status"] == "ok" else 503), health, {}
        if method == "GET" and parts == ["catalog"]:
            return 200, self.catalog(), {}
        if method == "GET" and parts == ["buoys"]:
            return 200, self.list_buoys(
                region=query.get("region"),
                status=query.get("status"),
                page=query.get("page", 1),
                page_size=query.get("page_size", 20),
                sort=query.get("sort", "name"),
            ), {}
        if method == "POST" and parts == ["buoys"]:
            created = self.upsert_buoy(self._json_body(body))
            return 201, created, {"ETag": self.buoy_etag(created["id"])}
        if len(parts) == 2 and parts[0] == "buoys":
            buoy_id = parts[1]
            if method == "GET":
                return 200, self.get_buoy(buoy_id), {"ETag": self.buoy_etag(buoy_id)}
            if method == "PUT":
                updated = self.upsert_buoy(
                    self._json_body(body),
                    path_id=buoy_id,
                    if_match=headers.get("if-match"),
                )
                return 200, updated, {"ETag": self.buoy_etag(updated["id"])}
            if method == "DELETE":
                return 200, self.delete_buoy(buoy_id), {}
        if method == "GET" and parts == ["work-orders"]:
            return 200, self.list_orders(query.get("crew_id"), query.get("status")), {}
        if method == "POST" and parts == ["work-orders"]:
            return 201, self.schedule_order(self._json_body(body)), {}
        if method == "POST" and parts == ["reservations"]:
            reservation, replayed = self.reserve_parts(
                self._json_body(body),
                idempotency_key=headers.get("idempotency-key"),
            )
            extra = {"Idempotent-Replay": "true"} if replayed else {}
            return (200 if replayed else 201), reservation, extra
        if method == "GET" and parts == ["inventory"]:
            return 200, self.inventory_snapshot(), {}
        if method == "GET" and parts == ["report"]:
            return 200, self.report(now=query.get("now")), {}
        if method == "GET" and parts == ["compliance"]:
            return 200, self.compliance(now=query.get("now")), {}
        if method == "GET" and parts == ["alerts"]:
            return 200, self.alerts(now=query.get("now")), {}
        if method == "POST" and parts == ["route"]:
            return 200, self.route(self._json_body(body)), {}
        if method == "POST" and parts == ["import", "buoys"]:
            text = body.decode("utf-8")
            return 200, self.import_buoys_csv(text), {}
        if method == "POST" and parts == ["telemetry"]:
            return 201, self.ingest_telemetry(self._json_body(body)), {}
        if method == "GET" and len(parts) == 2 and parts[0] == "risk":
            return 200, self.risk_for(parts[1], now=query.get("now")), {}
        if method == "GET" and len(parts) == 2 and parts[0] == "telemetry":
            return 200, self.telemetry_for(parts[1]), {}
        raise NotFoundError(f"route {method} {path} was not found")


def service_probe() -> dict:
    return {"version": VERSION, "application": BuoyOpsApplication.__name__}
