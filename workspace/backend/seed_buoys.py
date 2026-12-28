# SPDX-License-Identifier: MIT
"""Deterministic synthetic seed data for the buoy maintenance console.

Seed 620677 generates 6 sectors, 96 buoys and 200 battery logs. All records
are synthetic fixtures authored for this task; no agency data is used.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

SEED = 620677
SECTORS = [
    "north-channel",
    "east-reef",
    "south-harbor",
    "west-shoal",
    "central-lane",
    "outer-approach",
]
STATES = ["active", "active", "active", "degraded", "offline"]
CENT = Decimal("0.001")


def _volts(rng: random.Random, low: float, high: float) -> Decimal:
    raw = Decimal(str(rng.uniform(low, high)))
    return raw.quantize(CENT, rounding=ROUND_HALF_UP)


def build_seed() -> tuple[list[dict], list[dict]]:
    rng = random.Random(SEED)
    base = datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)
    buoys: list[dict] = []
    for idx in range(96):
        serviced = base + timedelta(hours=rng.randrange(0, 24 * 40))
        buoys.append(
            {
                "id": idx + 1,
                "code": f"BY-{idx + 1:03d}",
                "sector": SECTORS[idx // 16],
                "buoy_state": STATES[rng.randrange(len(STATES))],
                "cell_volts": _volts(rng, 11.8, 13.9),
                "serviced_at": serviced,
                "version": 1,
            }
        )
    logs: list[dict] = []
    for log_idx in range(200):
        buoy = buoys[rng.randrange(len(buoys))]
        logs.append(
            {
                "swap_id": log_idx + 1,
                "buoy_id": buoy["id"],
                "cell_volts": _volts(rng, 12.4, 14.1),
                "serviced_at": base + timedelta(hours=rng.randrange(0, 24 * 45)),
            }
        )
    return buoys, logs


def seed_digest() -> str:
    buoys, logs = build_seed()
    canon = {
        "buoys": [
            [b["id"], b["code"], b["sector"], b["buoy_state"], str(b["cell_volts"]),
             b["serviced_at"].isoformat(), b["version"]]
            for b in buoys
        ],
        "logs": [
            [entry["swap_id"], entry["buoy_id"], str(entry["cell_volts"]),
             entry["serviced_at"].isoformat()]
            for entry in logs
        ],
    }
    blob = json.dumps(canon, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()
