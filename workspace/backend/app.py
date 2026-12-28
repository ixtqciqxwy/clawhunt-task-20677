# SPDX-License-Identifier: MIT
"""FastAPI backend for the lighthouse-buoy maintenance console.

Initial workspace state. The React client was built against the contract in
instruction.md, but this service still speaks the older dialect:

- snake_case JSON with 0-based offset/limit pagination
- cell_volts as a string, serviced_at without a timezone designator, and
  HTTP 400 when a client sends a naive local timestamp
- CORS that omits If-Match / Idempotency-Key and hides ETag; no optimistic
  locking and no idempotency deduplication, so double-clicks duplicate swaps
- beacon logs accepted as JSON rows instead of multipart/form-data, and
  validation failures without a field_errors array
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from schemas import BeaconRowsIn, BuoyOut, BuoyPage, SwapIn
from seed_buoys import SECTORS, build_seed, seed_digest

CENT = Decimal("0.001")


class Store:
    def __init__(self) -> None:
        buoys, logs = build_seed()
        self.buoys = {b["id"]: dict(b) for b in buoys}
        self.logs = list(logs)
        self.next_swap_id = max(entry["swap_id"] for entry in logs) + 1
        self.lock = threading.Lock()

    def buoy_out(self, buoy: dict) -> BuoyOut:
        return BuoyOut(
            id=buoy["id"],
            code=buoy["code"],
            sector=buoy["sector"],
            buoy_state=buoy["buoy_state"],
            cell_volts=str(buoy["cell_volts"].quantize(CENT, rounding=ROUND_HALF_UP)),
            serviced_at=buoy["serviced_at"].strftime("%Y-%m-%dT%H:%M:%S"),
            version=buoy["version"],
        )


store = Store()
app = FastAPI(title="Buoy Maintenance Console", version="0.9.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "sectors": len(SECTORS),
        "buoys": len(store.buoys),
        "battery_logs": len(store.logs),
        "seed_digest": seed_digest(),
    }


@app.get("/api/buoys", response_model=BuoyPage)
def list_buoys(offset: int = 0, limit: int = 20, sector: str | None = None) -> BuoyPage:
    rows = sorted(store.buoys.values(), key=lambda b: b["id"])
    if sector:
        rows = [b for b in rows if b["sector"] == sector]
    items = [store.buoy_out(b) for b in rows[offset:offset + limit]]
    return BuoyPage(items=items, offset=offset, limit=limit, total_count=len(rows))


@app.get("/api/buoys/{buoy_id}", response_model=BuoyOut)
def get_buoy(buoy_id: int) -> JSONResponse:
    buoy = store.buoys.get(buoy_id)
    if buoy is None:
        return JSONResponse(status_code=404, content={"detail": "buoy not found"})
    return JSONResponse(content=store.buoy_out(buoy).model_dump(mode="json"))


@app.post("/api/buoys/{buoy_id}/battery-swaps", status_code=201)
def create_swap(buoy_id: int, payload: SwapIn) -> JSONResponse:
    buoy = store.buoys.get(buoy_id)
    if buoy is None:
        return JSONResponse(status_code=404, content={"detail": "buoy not found"})
    text = payload.serviced_at.strip()
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return JSONResponse(status_code=400, content={"detail": "bad serviced_at"})
    if moment.tzinfo is None:
        return JSONResponse(
            status_code=400,
            content={"detail": "serviced_at must include a timezone offset"},
        )
    if payload.cell_volts < 2.0 or payload.cell_volts > 15.0:
        return JSONResponse(status_code=400, content={"detail": "cell_volts out of range"})
    with store.lock:
        buoy["cell_volts"] = Decimal(str(payload.cell_volts)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        buoy["serviced_at"] = moment.astimezone(timezone.utc)
        buoy["version"] += 1
        swap_id = store.next_swap_id
        store.next_swap_id += 1
        store.logs.append(
            {"swap_id": swap_id, "buoy_id": buoy_id,
             "cell_volts": buoy["cell_volts"], "serviced_at": buoy["serviced_at"]}
        )
    return JSONResponse(
        status_code=201,
        content={
            "swap_id": swap_id,
            "buoy_id": buoy_id,
            "cell_volts": str(buoy["cell_volts"]),
            "serviced_at": buoy["serviced_at"].strftime("%Y-%m-%dT%H:%M:%S"),
            "version": buoy["version"],
        },
    )


@app.post("/api/beacon-logs")
def upload_beacon_logs(payload: BeaconRowsIn) -> dict:
    return {"accepted": len(payload.rows), "rejected": 0, "errors": []}


# Serve the built React SPA when present (Docker image copies dist here).
# API routes above take precedence; local API-only runs skip the mount.
def _mount_frontend() -> None:
    import pathlib

    from fastapi.staticfiles import StaticFiles

    dist = pathlib.Path(
        os.environ.get(
            "FRONTEND_DIST",
            pathlib.Path(__file__).resolve().parent.parent / "frontend" / "dist",
        )
    )
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")


try:
    import os  # noqa: F811  (broken variant has no top-level os import)
except ImportError:  # pragma: no cover
    os = None  # type: ignore[assignment]
_mount_frontend()
