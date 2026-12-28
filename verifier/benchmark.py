# SPDX-License-Identifier: MIT
"""Measure before/after contract metrics for one backend variant.

Usage: BUOY_BACKEND_DIR=<dir> python verifier/benchmark.py <label>
Prints one JSON object: page overlap, duplicate swaps on a double submit,
cellVolts JSON type, naive timestamp status, page payload bytes, and
p50/p95 latency of GET /api/buoys over 50 TestClient requests.
"""

from __future__ import annotations

import importlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(os.environ["BUOY_BACKEND_DIR"])
sys.path.insert(0, str(BACKEND_DIR))
app_module = importlib.import_module("app")
client = TestClient(app_module.app)


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "variant"
    page1 = client.get("/api/buoys", params={"page": 1, "pageSize": 20})
    page2 = client.get("/api/buoys", params={"page": 2, "pageSize": 20})
    ids1 = {item["id"] for item in page1.json()["items"]}
    ids2 = {item["id"] for item in page2.json()["items"]}
    first = page1.json()["items"][0]
    volts = first.get("cellVolts", first.get("cell_volts"))
    payload = {"cellVolts": 12.5, "servicedAt": "2026-12-20T08:30:00Z",
               "cell_volts": 12.5, "serviced_at": "2026-12-20T08:30:00Z"}
    headers = {"Idempotency-Key": "benchmark-double-submit"}
    r1 = client.post("/api/buoys/1/battery-swaps", json=payload, headers=headers)
    r2 = client.post("/api/buoys/1/battery-swaps", json=payload, headers=headers)
    swap_ids = {
        r.json().get("swapId", r.json().get("swap_id"))
        for r in (r1, r2) if r.status_code == 201
    }
    naive = client.post(
        "/api/buoys/2/battery-swaps",
        json={"cellVolts": 12.5, "servicedAt": "2026-12-20T08:30:00",
              "cell_volts": 12.5, "serviced_at": "2026-12-20T08:30:00"},
        headers={"Idempotency-Key": "benchmark-naive"},
    )
    samples = []
    for page in range(1, 6):
        for _ in range(10):
            start = time.perf_counter()
            client.get("/api/buoys", params={"page": page, "pageSize": 20})
            samples.append((time.perf_counter() - start) * 1000)
    samples.sort()
    result = {
        "label": label,
        "page1_page2_overlap_ids": len(ids1 & ids2),
        "double_submit_distinct_swap_ids": len(swap_ids),
        "cell_volts_json_type": type(volts).__name__,
        "naive_timestamp_http": naive.status_code,
        "page1_payload_bytes": len(page1.content),
        "list_p50_ms": round(statistics.median(samples), 2),
        "list_p95_ms": round(samples[int(0.95 * len(samples)) - 1], 2),
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
