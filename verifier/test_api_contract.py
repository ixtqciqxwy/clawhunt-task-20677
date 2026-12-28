# SPDX-License-Identifier: MIT
"""Behavior-only contract verifier for the buoy console integration task.

Runs the FastAPI app from ../workspace/backend (override with BUOY_BACKEND_DIR)
through Starlette TestClient. No assertion depends on implementation details,
so the reference implementation and the alt implementation both pass, while
the initial broken workspace, a UI-only change, and partial fixes that skip
ETag locking or idempotency deduplication fail named tests below.
"""

from __future__ import annotations

import importlib
import os
import statistics
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(os.environ.get("BUOY_BACKEND_DIR", REPO_ROOT / "workspace" / "backend"))
FRONTEND_SRC = Path(
    os.environ.get("BUOY_FRONTEND_SRC", REPO_ROOT / "workspace" / "frontend" / "src")
)
sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture(scope="module")
def client() -> TestClient:
    for name in ("app", "schemas", "seed_buoys"):
        sys.modules.pop(name, None)
    app_module = importlib.import_module("app")
    return TestClient(app_module.app)


def first_buoy(client: TestClient) -> dict:
    resp = client.get("/api/buoys", params={"page": 1, "pageSize": 5})
    assert resp.status_code == 200
    return resp.json()["items"][0]


def test_health_counts_and_seed_digest(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["sectors"] == 6
    assert body["buoys"] == 96
    assert body["batteryLogs"] >= 200
    assert len(body["seedDigest"]) == 64


def test_page1_camel_case_and_numeric_volts(client: TestClient) -> None:
    resp = client.get("/api/buoys", params={"page": 1, "pageSize": 20})
    assert resp.status_code == 200
    body = resp.json()
    assert body["page"] == 1
    assert body["pageSize"] == 20
    assert body["totalCount"] == 96
    assert body["totalPages"] == 5
    item = body["items"][0]
    assert set(item) == {
        "id", "code", "sector", "buoyState", "cellVolts", "servicedAt", "version",
    }
    assert isinstance(item["cellVolts"], (int, float))
    assert not isinstance(item["cellVolts"], str)


def test_page2_is_disjoint_from_page1(client: TestClient) -> None:
    page1 = client.get("/api/buoys", params={"page": 1, "pageSize": 20}).json()
    page2 = client.get("/api/buoys", params={"page": 2, "pageSize": 20}).json()
    ids1 = {item["id"] for item in page1["items"]}
    ids2 = {item["id"] for item in page2["items"]}
    assert ids1.isdisjoint(ids2)
    assert min(ids2) == 21


def test_last_page_and_sector_filter(client: TestClient) -> None:
    last = client.get("/api/buoys", params={"page": 5, "pageSize": 20}).json()
    assert len(last["items"]) == 16
    sector = client.get(
        "/api/buoys", params={"page": 1, "pageSize": 50, "sector": "east-reef"}
    ).json()
    assert sector["totalCount"] == 16
    assert all(item["sector"] == "east-reef" for item in sector["items"])


def test_serviced_at_is_utc_with_z(client: TestClient) -> None:
    item = first_buoy(client)
    assert item["servicedAt"].endswith("Z")
    assert "T" in item["servicedAt"]


def test_detail_exposes_etag(client: TestClient) -> None:
    buoy = first_buoy(client)
    resp = client.get(f"/api/buoys/{buoy['id']}")
    assert resp.status_code == 200
    assert resp.headers.get("etag") == f'"v{buoy["version"]}"'


def test_swap_success_exact_drain_delta(client: TestClient) -> None:
    buoy = first_buoy(client)
    target = round(buoy["cellVolts"] - 0.125, 3)
    resp = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps",
        json={"cellVolts": target, "servicedAt": "2026-12-20T08:30:00Z"},
        headers={"Idempotency-Key": "verifier-delta-1"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["previousCellVolts"] == buoy["cellVolts"]
    assert body["cellVolts"] == target
    assert body["drainDelta"] == -0.125
    assert body["version"] == buoy["version"] + 1
    assert resp.headers.get("etag") == f'"v{buoy["version"] + 1}"'


def test_stale_if_match_returns_412(client: TestClient) -> None:
    buoy = first_buoy(client)
    before = client.get(f"/api/buoys/{buoy['id']}").json()
    resp = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps",
        json={"cellVolts": 12.5, "servicedAt": "2026-12-20T09:00:00Z"},
        headers={"If-Match": '"v999"', "Idempotency-Key": "verifier-stale-1"},
    )
    assert resp.status_code == 412
    after = client.get(f"/api/buoys/{buoy['id']}").json()
    assert after["version"] == before["version"]


def test_idempotency_key_replays_without_duplicate(client: TestClient) -> None:
    buoy = first_buoy(client)
    payload = {"cellVolts": 12.75, "servicedAt": "2026-12-20T10:00:00Z"}
    headers = {"Idempotency-Key": "verifier-replay-1"}
    first = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps", json=payload, headers=headers
    )
    second = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps", json=payload, headers=headers
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["swapId"] == first.json()["swapId"]
    assert second.headers.get("idempotency-replayed") == "true"
    current = client.get(f"/api/buoys/{buoy['id']}").json()
    assert current["version"] == first.json()["version"]


def test_naive_timestamp_interpreted_as_utc(client: TestClient) -> None:
    buoy = first_buoy(client)
    resp = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps",
        json={"cellVolts": 12.6, "servicedAt": "2026-12-20T11:15:00"},
        headers={"Idempotency-Key": "verifier-naive-1"},
    )
    assert resp.status_code == 201
    assert resp.json()["servicedAt"] == "2026-12-20T11:15:00Z"


def test_voltage_out_of_range_422_field_errors(client: TestClient) -> None:
    buoy = first_buoy(client)
    resp = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps",
        json={"cellVolts": 99.0, "servicedAt": "2026-12-20T12:00:00Z"},
    )
    assert resp.status_code == 422
    fields = {err["field"] for err in resp.json()["field_errors"]}
    assert "cellVolts" in fields


def test_bad_timestamp_422_field_errors(client: TestClient) -> None:
    buoy = first_buoy(client)
    resp = client.post(
        f"/api/buoys/{buoy['id']}/battery-swaps",
        json={"cellVolts": 12.5, "servicedAt": "not-a-timestamp"},
    )
    assert resp.status_code == 422
    fields = {err["field"] for err in resp.json()["field_errors"]}
    assert "servicedAt" in fields


def test_multipart_csv_upload(client: TestClient) -> None:
    csv_body = (
        "buoy_code,cell_volts,serviced_at\n"
        "BY-002,12.900,2026-12-20T13:00:00Z\n"
        "BY-003,99.000,2026-12-20T13:05:00Z\n"
        "BY-999,12.500,2026-12-20T13:10:00Z\n"
    )
    resp = client.post(
        "/api/beacon-logs",
        files={"file": ("beacon.csv", csv_body, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["accepted"] == 1
    assert body["rejected"] == 2
    assert {err["field"] for err in body["errors"]} == {"cell_volts", "buoy_code"}


def test_json_upload_rejected_with_field_errors(client: TestClient) -> None:
    resp = client.post("/api/beacon-logs", json={"rows": []})
    assert resp.status_code == 422
    fields = {err["field"] for err in resp.json()["field_errors"]}
    assert "file" in fields


def test_cors_preflight_and_exposed_etag(client: TestClient) -> None:
    preflight = client.options(
        "/api/buoys/1/battery-swaps",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "if-match,idempotency-key,content-type",
        },
    )
    assert preflight.status_code == 200
    allowed = preflight.headers.get("access-control-allow-headers", "").lower()
    assert "if-match" in allowed
    assert "idempotency-key" in allowed
    actual = client.get("/api/buoys/1", headers={"Origin": "http://localhost:5173"})
    exposed = actual.headers.get("access-control-expose-headers", "").lower()
    assert "etag" in exposed


def test_frontend_client_uses_contract() -> None:
    client_ts = (FRONTEND_SRC / "apiClient.ts").read_text()
    board_tsx = (FRONTEND_SRC / "BuoyBoard.tsx").read_text()
    assert "FormData" in client_ts
    assert "Idempotency-Key" in client_ts
    assert "If-Match" in client_ts
    assert "field_errors" in client_ts
    assert "fieldErrors" in board_tsx
    assert "toISOString" in client_ts


def test_list_latency_p95_under_160ms(client: TestClient) -> None:
    samples = []
    for page in range(1, 6):
        for _ in range(10):
            start = time.perf_counter()
            resp = client.get("/api/buoys", params={"page": page, "pageSize": 20})
            samples.append((time.perf_counter() - start) * 1000)
            assert resp.status_code == 200
            # Latency only counts on contract-correct responses: camelCase
            # page envelope with numeric cellVolts on every sampled page.
            body = resp.json()
            assert body["totalCount"] == 96
            assert body["page"] == page
            assert isinstance(body["items"][0]["cellVolts"], (int, float))
    p95 = statistics.quantiles(samples, n=20)[18]
    assert p95 < 160


def test_concurrent_double_submit_creates_one_swap() -> None:
    import concurrent.futures

    for name in ("app", "schemas", "seed_buoys"):
        sys.modules.pop(name, None)
    app_module = importlib.import_module("app")
    payload = {"cellVolts": 12.4, "servicedAt": "2026-12-20T14:00:00Z"}
    headers = {"Idempotency-Key": "verifier-concurrent-1"}

    def submit() -> tuple[int, int]:
        with TestClient(app_module.app) as thread_client:
            resp = thread_client.post(
                "/api/buoys/5/battery-swaps", json=payload, headers=headers
            )
            return resp.status_code, resp.json()["swapId"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: submit(), range(8)))
    assert all(status == 201 for status, _ in results)
    assert len({swap_id for _, swap_id in results}) == 1


def test_openapi_contract_surface(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    for route in (
        "/api/health",
        "/api/buoys",
        "/api/buoys/{buoy_id}",
        "/api/buoys/{buoy_id}/battery-swaps",
        "/api/beacon-logs",
    ):
        assert route in paths
    swap_params = {
        param["name"]
        for param in paths["/api/buoys/{buoy_id}/battery-swaps"]["post"].get(
            "parameters", []
        )
    }
    assert {"If-Match", "Idempotency-Key"} <= swap_params
