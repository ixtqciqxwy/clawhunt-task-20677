"""Pagination and stable ordering helpers."""

from __future__ import annotations

import math
from typing import Any

from .errors import ValidationError, field_error


def parse_page(value: object, default: int = 1) -> int:
    try:
        page = int(str(value)) if value not in (None, "") else default
    except ValueError as exc:
        raise ValidationError([field_error("page", "must be an integer")]) from exc
    if page < 1:
        raise ValidationError([field_error("page", "must be at least 1")])
    return page


def parse_page_size(value: object, default: int = 20) -> int:
    try:
        size = int(str(value)) if value not in (None, "") else default
    except ValueError as exc:
        raise ValidationError([field_error("page_size", "must be an integer")]) from exc
    if size < 1 or size > 100:
        raise ValidationError([field_error("page_size", "must be between 1 and 100")])
    return size


def stable_sort(rows: list[dict], sort: str = "name") -> list[dict]:
    if sort == "battery":
        key = lambda row: (int(row.get("battery_pct", 0)), str(row.get("id", "")))
    elif sort == "region":
        key = lambda row: (str(row.get("region", "")), str(row.get("name", "")), str(row.get("id", "")))
    elif sort == "id":
        key = lambda row: str(row.get("id", ""))
    else:
        key = lambda row: (str(row.get("name", "")).lower(), str(row.get("id", "")))
    return sorted(rows, key=key)


def paginate(rows: list[dict], page: int, page_size: int) -> dict[str, Any]:
    start = (page - 1) * page_size
    items = rows[start : start + page_size]
    total = len(items)
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def page_window(total: int, page: int, page_size: int) -> dict:
    total_pages = math.ceil(total / page_size) if total else 0
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_previous": page > 1,
        "has_next": page < total_pages,
    }


def pagination_probe() -> dict:
    rows = [{"id": str(index), "name": f"Buoy {index:02d}"} for index in range(1, 6)]
    return paginate(stable_sort(rows), 1, 2)
