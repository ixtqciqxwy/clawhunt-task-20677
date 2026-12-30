"""Composition root and command line entry point for BuoyOps."""

from __future__ import annotations

import argparse
import json
import os
import threading
import urllib.request
from datetime import datetime, timezone

from . import (
    audit_trail,
    cache,
    compliance,
    errors,
    geo,
    http_api,
    importers,
    inventory,
    models,
    normalization,
    pagination,
    reporting,
    repository,
    risk,
    routing,
    scheduling,
    security,
    seed_data,
    service,
    telemetry,
    validation,
)
from .cache import CacheGateway, MemoryCache
from .http_api import create_server
from .repository import MemoryRepository, RepositoryGateway
from .service import BuoyOpsApplication

MODULES = (
    audit_trail,
    cache,
    compliance,
    errors,
    geo,
    http_api,
    importers,
    inventory,
    models,
    normalization,
    pagination,
    reporting,
    repository,
    risk,
    routing,
    scheduling,
    security,
    seed_data,
    service,
    telemetry,
    validation,
)


def create_application(
    *,
    isolated: bool = False,
    repository_gateway: RepositoryGateway | None = None,
    cache_gateway: CacheGateway | None = None,
    state: dict | None = None,
) -> BuoyOpsApplication:
    if isolated:
        repo = repository_gateway or RepositoryGateway(MemoryRepository(state))
        cache_gateway = cache_gateway or CacheGateway(MemoryCache())
        return BuoyOpsApplication(repository=repo, cache=cache_gateway, state=state)
    return BuoyOpsApplication(
        repository=repository_gateway or RepositoryGateway(),
        cache=cache_gateway or CacheGateway(),
        state=state,
    )


def create_http_server(application: BuoyOpsApplication, host: str, port: int):
    def dispatch(method: str, path: str, query: dict, headers: dict, body: bytes):
        return application.dispatch_http(method, path, query, headers, body)

    return create_server(host, port, dispatch)


def module_probe() -> dict:
    return {
        "audit_trail": audit_trail.audit_probe(),
        "cache": cache.cache_probe(),
        "compliance": compliance.compliance_probe(),
        "errors": errors.describe_errors(),
        "geo": geo.geo_probe(),
        "importers": importers.importers_probe(),
        "inventory": inventory.inventory_probe(),
        "models": models.model_catalog(),
        "normalization": normalization.normalization_probe(),
        "pagination": pagination.pagination_probe(),
        "reporting": reporting.reporting_probe(),
        "repository": repository.repository_probe(),
        "risk": risk.risk_probe(),
        "routing": routing.routing_probe(),
        "scheduling": scheduling.scheduling_probe(),
        "security": security.security_probe(),
        "seed_data": seed_data.seed_summary(),
        "service": service.service_probe(),
        "telemetry": telemetry.telemetry_probe(),
        "validation": validation.validation_probe(),
    }


def run_workflow(application: BuoyOpsApplication | None = None, run_id: str = "WORKFLOW") -> dict:
    app = application or create_application(isolated=True)
    suffix = normalization.normalize_code(run_id) or "WORKFLOW"
    probe = module_probe()
    first_page = app.list_buoys(region="NORTH", status="ACTIVE", page=1, page_size=2)
    created = app.upsert_buoy(
        {
            "id": f"BY-{suffix}",
            "name": f"Workflow Buoy {suffix}",
            "region": "north",
            "status": "active",
            "latitude": 31.25,
            "longitude": 121.45,
            "depth_m": "12.3456",
            "battery_pct": 18,
            "last_seen_at": "2026-01-01T16:00:00+08:00",
            "inspected_at": "2025-06-01T00:00:00Z",
            "lamp_intensity_cd": 1100,
            "mooring_type": "chain",
        }
    )
    risk_result = app.risk_for(created["id"], now="2026-01-20T00:00:00Z")
    route = app.route(
        {
            "origin": {"latitude": 31.2, "longitude": 121.4},
            "buoy_ids": ["BY-003", created["id"], "BY-001"],
        }
    )
    order = app.schedule_order(
        {
            "id": f"WO-{suffix}",
            "buoy_id": created["id"],
            "title": "Workflow inspection",
            "priority": "high",
            "status": "scheduled",
            "crew_id": "CREW-A",
            "scheduled_start": "2026-02-01T08:00:00Z",
            "scheduled_end": "2026-02-01T10:00:00Z",
        }
    )
    reservation, replayed_first = app.reserve_parts(
        {
            "order_id": order["id"],
            "items": [{"sku": "LAMP-LED-01", "quantity": 1}],
        },
        idempotency_key=f"workflow-{suffix.lower()}",
    )
    replay, replayed_second = app.reserve_parts(
        {
            "order_id": order["id"],
            "items": [{"sku": "LAMP-LED-01", "quantity": 1}],
        },
        idempotency_key=f"workflow-{suffix.lower()}",
    )
    csv_text = importers.buoy_csv_template() + (
        f"BY-{suffix}-CSV,Workflow CSV Buoy,east,active,31.3,121.5,9.125,88,"
        "2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1300,elastic\n"
        f"BY-{suffix}-CSV,Duplicate CSV Buoy,east,active,31.31,121.51,9.250,87,"
        "2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1300,elastic\n"
        "BY-BAD,Bad Coordinate Buoy,east,active,99.0,121.5,9.125,88,"
        "2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1300,elastic\n"
    )
    imported = app.import_buoys_csv(csv_text)
    telemetry_result = app.ingest_telemetry(
        {
            "readings": [
                {
                    "buoy_id": created["id"],
                    "recorded_at": "2026-01-11T00:00:00Z",
                    "battery_pct": 17,
                    "lamp_current_ma": 390,
                    "tilt_degrees": 2.0,
                    "signal_dbm": -80,
                },
                {
                    "buoy_id": created["id"],
                    "recorded_at": "2026-01-12T00:00:00Z",
                    "battery_pct": 16,
                    "lamp_current_ma": 385,
                    "tilt_degrees": 2.2,
                    "signal_dbm": -82,
                },
            ]
        }
    )
    report = app.report(now="2026-01-20T00:00:00Z", use_cache=False)
    cached_report = app.report()
    compliance_result = app.compliance(now="2026-01-20T00:00:00Z")
    alerts = app.alerts(now="2026-01-20T00:00:00Z")
    nearby = app.nearby_buoys(31.25, 121.45, 5.0)
    server = create_http_server(app, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = int(server.server_address[1])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as response:
            http_health = json.loads(response.read().decode("utf-8"))
            http_status = response.status
        http_probe = http_api.http_probe(app.dispatch_http)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    return {
        "version": service.VERSION,
        "module_probe": probe,
        "first_page_total": first_page["total"],
        "first_page_ids": [row["id"] for row in first_page["items"]],
        "created": created,
        "risk": risk_result,
        "route": route,
        "order": order,
        "reservation": reservation,
        "reservation_replay": replay,
        "reservation_replayed": [replayed_first, replayed_second],
        "imported": imported,
        "telemetry": telemetry_result,
        "report": report,
        "cached_report_cache": cached_report.get("cache"),
        "compliance": compliance_result,
        "alerts": alerts,
        "nearby_total": len(nearby["items"]),
        "http_status": http_status,
        "http_health": http_health,
        "http_probe": http_probe,
        "audit": app.audit_events(),
        "digest": app.state_digest(),
        "completed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def serve(host: str, port: int) -> None:
    application = create_application()
    server = create_http_server(application, host, port)
    try:
        server.serve_forever()
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="buoyops")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "workflow", "health"])
    parser.add_argument("--host", default=os.environ.get("API_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("API_PORT", "8080")))
    args = parser.parse_args(argv)
    if args.command == "workflow":
        print(json.dumps(run_workflow(), indent=2, sort_keys=True))
        return 0
    if args.command == "health":
        print(json.dumps(create_application().health(), indent=2, sort_keys=True))
        return 0
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
