"""Payload validation that returns field level errors for clients."""

from __future__ import annotations

from typing import Any

from .errors import ValidationError, field_error
from .models import BUOY_STATUSES, ORDER_STATUSES, PRIORITIES, REGIONS
from .normalization import (
    clean_text,
    format_depth,
    normalize_code,
    normalize_region,
    normalize_sku,
    normalize_status,
    normalize_timestamp,
    parse_timestamp,
)


def _require_mapping(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError([field_error("body", "must be a JSON object")])
    return payload


def _number(payload: dict, name: str, errors: list[dict]) -> float | None:
    value = payload.get(name)
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        errors.append(field_error(name, "must be a number"))
        return None


def _integer(payload: dict, name: str, errors: list[dict]) -> int | None:
    value = payload.get(name)
    if isinstance(value, bool):
        errors.append(field_error(name, "must be an integer"))
        return None
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        errors.append(field_error(name, "must be an integer"))
        return None
    if str(value).strip() not in {str(number), f"+{number}"} and not isinstance(value, int):
        try:
            if float(value) != number:  # type: ignore[arg-type]
                errors.append(field_error(name, "must be an integer"))
                return None
        except (TypeError, ValueError):
            pass
    return number


def validate_buoy_payload(payload: object, *, path_id: str | None = None) -> dict[str, Any]:
    data = _require_mapping(payload)
    errors: list[dict] = []
    buoy_id = normalize_code(path_id or data.get("id"))
    if not buoy_id:
        errors.append(field_error("id", "is required"))
    name = clean_text(data.get("name"))
    if not name:
        errors.append(field_error("name", "is required"))
    region = normalize_region(data.get("region"))
    if region not in REGIONS:
        errors.append(field_error("region", "must be a known region"))
    status = normalize_status(data.get("status", "active"))
    if status not in BUOY_STATUSES:
        errors.append(field_error("status", "must be a known buoy status"))
    latitude = _number(data, "latitude", errors)
    longitude = _number(data, "longitude", errors)
    if latitude is not None and not -90 <= latitude <= 90:
        errors.append(field_error("latitude", "must be between -90 and 90"))
    if longitude is not None and not -180 <= longitude <= 180:
        errors.append(field_error("longitude", "must be between -180 and 180"))
    battery = _integer(data, "battery_pct", errors)
    if battery is not None and not 0 <= battery <= 100:
        errors.append(field_error("battery_pct", "must be between 0 and 100"))
    lamp = _integer(data, "lamp_intensity_cd", errors) if "lamp_intensity_cd" in data else 1200
    if lamp is not None and lamp < 0:
        errors.append(field_error("lamp_intensity_cd", "must not be negative"))
    depth = None
    try:
        depth = format_depth(data.get("depth_m"))
        if float(depth) < 0:
            errors.append(field_error("depth_m", "must not be negative"))
    except ValidationError as exc:
        errors.extend(exc.field_errors)
    last_seen = inspected = None
    for name_ in ("last_seen_at", "inspected_at"):
        try:
            value = normalize_timestamp(data.get(name_), name_)
            if name_ == "last_seen_at":
                last_seen = value
            else:
                inspected = value
        except ValidationError as exc:
            errors.extend(exc.field_errors)
    if errors:
        raise ValidationError(errors)
    return {
        "id": buoy_id,
        "name": name,
        "region": region,
        "status": status,
        "latitude": latitude,
        "longitude": longitude,
        "depth_m": depth,
        "battery_pct": battery,
        "last_seen_at": last_seen,
        "inspected_at": inspected,
        "lamp_intensity_cd": lamp,
        "mooring_type": clean_text(data.get("mooring_type", "chain")) or "chain",
        "version": int(data.get("version", 1) or 1),
    }


def validate_work_order_payload(payload: object) -> dict[str, Any]:
    data = _require_mapping(payload)
    errors: list[dict] = []
    order_id = normalize_code(data.get("id"))
    buoy_id = normalize_code(data.get("buoy_id"))
    crew_id = normalize_code(data.get("crew_id"))
    title = clean_text(data.get("title"))
    priority = normalize_status(data.get("priority", "normal"))
    status = normalize_status(data.get("status", "scheduled"))
    if not order_id:
        errors.append(field_error("id", "is required"))
    if not buoy_id:
        errors.append(field_error("buoy_id", "is required"))
    if not crew_id:
        errors.append(field_error("crew_id", "is required"))
    if not title:
        errors.append(field_error("title", "is required"))
    if priority not in PRIORITIES:
        errors.append(field_error("priority", "must be a known priority"))
    if status not in ORDER_STATUSES:
        errors.append(field_error("status", "must be a known order status"))
    start = end = None
    try:
        start_dt = parse_timestamp(data.get("scheduled_start"), "scheduled_start")
        end_dt = parse_timestamp(data.get("scheduled_end"), "scheduled_end")
        start = normalize_timestamp(data.get("scheduled_start"), "scheduled_start")
        end = normalize_timestamp(data.get("scheduled_end"), "scheduled_end")
        if end_dt <= start_dt:
            errors.append(field_error("scheduled_end", "must be after scheduled_start"))
    except ValidationError as exc:
        errors.extend(exc.field_errors)
    if errors:
        raise ValidationError(errors)
    return {
        "id": order_id,
        "buoy_id": buoy_id,
        "title": title,
        "priority": priority,
        "status": status,
        "crew_id": crew_id,
        "scheduled_start": start,
        "scheduled_end": end,
        "notes": clean_text(data.get("notes", "")),
        "version": int(data.get("version", 1) or 1),
    }


def validate_reservation_payload(payload: object) -> dict[str, Any]:
    data = _require_mapping(payload)
    errors: list[dict] = []
    order_id = normalize_code(data.get("order_id"))
    if not order_id:
        errors.append(field_error("order_id", "is required"))
    raw_items = data.get("items")
    items: list[dict] = []
    if not isinstance(raw_items, list) or not raw_items:
        errors.append(field_error("items", "must be a non-empty list"))
    else:
        seen: set[str] = set()
        for index, raw in enumerate(raw_items):
            if not isinstance(raw, dict):
                errors.append(field_error(f"items[{index}]", "must be an object"))
                continue
            sku = normalize_sku(raw.get("sku"))
            quantity = raw.get("quantity")
            if not sku:
                errors.append(field_error(f"items[{index}].sku", "is required"))
            if sku in seen:
                errors.append(field_error(f"items[{index}].sku", "must not repeat a sku"))
            seen.add(sku)
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
                errors.append(field_error(f"items[{index}].quantity", "must be a positive integer"))
            else:
                items.append({"sku": sku, "quantity": quantity})
    if errors:
        raise ValidationError(errors)
    return {
        "order_id": order_id,
        "items": sorted(items, key=lambda item: item["sku"]),
        "idempotency_key": clean_text(data.get("idempotency_key", "")),
    }


def validate_telemetry_payload(payload: object) -> list[dict]:
    data = _require_mapping(payload)
    raw_rows = data.get("readings")
    if not isinstance(raw_rows, list) or not raw_rows:
        raise ValidationError([field_error("readings", "must be a non-empty list")])
    errors: list[dict] = []
    rows: list[dict] = []
    for index, raw in enumerate(raw_rows):
        if not isinstance(raw, dict):
            errors.append(field_error(f"readings[{index}]", "must be an object"))
            continue
        buoy_id = normalize_code(raw.get("buoy_id"))
        if not buoy_id:
            errors.append(field_error(f"readings[{index}].buoy_id", "is required"))
        try:
            recorded = normalize_timestamp(raw.get("recorded_at"), f"readings[{index}].recorded_at")
        except ValidationError as exc:
            errors.extend(exc.field_errors)
            recorded = ""
        battery = raw.get("battery_pct")
        if isinstance(battery, bool) or not isinstance(battery, int) or not 0 <= battery <= 100:
            errors.append(field_error(f"readings[{index}].battery_pct", "must be between 0 and 100"))
            battery = 0
        rows.append(
            {
                "buoy_id": buoy_id,
                "recorded_at": recorded,
                "battery_pct": battery,
                "lamp_current_ma": int(raw.get("lamp_current_ma", 0) or 0),
                "tilt_degrees": float(raw.get("tilt_degrees", 0) or 0),
                "signal_dbm": int(raw.get("signal_dbm", -90) or -90),
            }
        )
    if errors:
        raise ValidationError(errors)
    return rows


def validation_probe() -> dict:
    cleaned = validate_reservation_payload(
        {"order_id": "wo-1", "items": [{"sku": "lamp-led-01", "quantity": 1}]}
    )
    return {"order_id": cleaned["order_id"], "items": len(cleaned["items"])}
