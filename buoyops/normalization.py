"""Text, decimal and timestamp normalization for incoming records."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal, InvalidOperation

from .errors import ValidationError, field_error

_WHITESPACE = re.compile(r"\s+")
_CODE = re.compile(r"[^A-Z0-9_-]+")


def clean_text(value: object) -> str:
    return _WHITESPACE.sub(" ", str(value or "")).strip()


def normalize_code(value: object) -> str:
    return _CODE.sub("-", clean_text(value).upper()).strip("-")


def normalize_status(value: object) -> str:
    return clean_text(value).lower().replace(" ", "_").replace("-", "_")


def normalize_region(value: object) -> str:
    return clean_text(value).lower()


def normalize_sku(value: object) -> str:
    return normalize_code(value)


def parse_decimal(value: object, field_name: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError([field_error(field_name, "must be a number")]) from exc


def quantize_depth(value: object) -> Decimal:
    amount = parse_decimal(value, "depth_m")
    return amount.quantize(Decimal("0.001"), rounding=ROUND_DOWN)


def format_depth(value: object) -> str:
    return format(quantize_depth(value), ".3f")


def parse_timestamp(value: object, field_name: str = "timestamp") -> datetime:
    text = clean_text(value)
    if not text:
        raise ValidationError([field_error(field_name, "is required")])
    candidate = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise ValidationError([field_error(field_name, "must be ISO 8601")]) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def format_timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


def normalize_timestamp(value: object, field_name: str = "timestamp") -> str:
    return format_timestamp(parse_timestamp(value, field_name))


def canonical_key(parts: list[object]) -> str:
    return ":".join(clean_text(part).lower() for part in parts)


def title_case_name(value: object) -> str:
    text = clean_text(value)
    return text[:1].upper() + text[1:] if text else text


def normalization_probe() -> dict:
    return {
        "status": normalize_status(" Maintenance "),
        "region": normalize_region(" North "),
        "sku": normalize_sku(" lamp led 01 "),
        "depth": format_depth("12.3400"),
    }
