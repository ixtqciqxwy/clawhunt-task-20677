"""CSV import parsing for buoy records and telemetry batches."""

from __future__ import annotations

import csv
import io

from .errors import ValidationError, field_error
from .validation import validate_buoy_payload

BUOY_CSV_FIELDS = [
    "id",
    "name",
    "region",
    "status",
    "latitude",
    "longitude",
    "depth_m",
    "battery_pct",
    "last_seen_at",
    "inspected_at",
    "lamp_intensity_cd",
    "mooring_type",
]


def parse_buoy_csv(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValidationError([field_error("file", "must contain CSV text")])
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValidationError([field_error("file", "must contain a header row")])
    headers = [str(name).strip() for name in reader.fieldnames]
    missing = [name for name in BUOY_CSV_FIELDS[:10] if name not in headers]
    if missing:
        raise ValidationError([field_error("file", "missing columns: " + ", ".join(missing))])
    imported: list[dict] = []
    rejected: list[dict] = []
    seen: set[str] = set()
    for offset, raw in enumerate(reader):
        row_number = offset + 1
        payload = {key: (value.strip() if isinstance(value, str) else value) for key, value in raw.items() if key}
        try:
            cleaned = validate_buoy_payload(payload)
        except ValidationError as exc:
            rejected.append({"row": row_number, "field_errors": exc.field_errors})
            continue
        seen.add(cleaned["id"])
        imported.append(cleaned)
    return {"imported": imported, "rejected": rejected}


def parse_telemetry_csv(text: str) -> dict:
    reader = csv.DictReader(io.StringIO(text))
    required = ["buoy_id", "recorded_at", "battery_pct", "lamp_current_ma", "tilt_degrees", "signal_dbm"]
    if reader.fieldnames is None or any(name not in reader.fieldnames for name in required):
        raise ValidationError([field_error("file", "missing telemetry columns")])
    rows = []
    rejected = []
    for offset, raw in enumerate(reader):
        try:
            rows.append(
                {
                    "buoy_id": str(raw["buoy_id"]).strip().upper(),
                    "recorded_at": str(raw["recorded_at"]).strip(),
                    "battery_pct": int(raw["battery_pct"]),
                    "lamp_current_ma": int(raw["lamp_current_ma"]),
                    "tilt_degrees": float(raw["tilt_degrees"]),
                    "signal_dbm": int(raw["signal_dbm"]),
                }
            )
        except (TypeError, ValueError) as exc:
            rejected.append({"row": offset + 2, "message": str(exc)})
    return {"readings": rows, "rejected": rejected}


def buoy_csv_template() -> str:
    return ",".join(BUOY_CSV_FIELDS) + "\n"


def importers_probe() -> dict:
    text = buoy_csv_template() + (
        "BY-PROBE,Probe Buoy,north,active,31.0,121.0,12.500,90,"
        "2026-01-01T00:00:00Z,2025-12-01T00:00:00Z,1200,chain\n"
    )
    parsed = parse_buoy_csv(text)
    return {"imported": len(parsed["imported"]), "rejected": len(parsed["rejected"])}
