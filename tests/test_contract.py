import unittest
from datetime import datetime, timezone

from buoyops.errors import ConflictError, NotFoundError, ValidationError
from buoyops.cache import CacheGateway, MemoryCache
from buoyops.main import create_application, run_workflow


def buoy_payload(**overrides):
    payload = {
        "id": "BY-TEST-001",
        "name": "Test Channel Buoy",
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
    payload.update(overrides)
    return payload


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.app = create_application(isolated=True)

    def test_list_filters_are_case_insensitive_and_total_is_filtered(self):
        result = self.app.list_buoys(region="NORTH", status="ACTIVE", page=1, page_size=2)
        self.assertEqual(result["total"], 4)
        self.assertEqual(result["total_pages"], 2)
        self.assertEqual(len(result["items"]), 2)
        self.assertTrue(all(row["region"] == "north" for row in result["items"]))
        self.assertTrue(all(row["status"] == "active" for row in result["items"]))

    def test_pagination_pages_are_disjoint_with_full_total(self):
        page_one = self.app.list_buoys(page=1, page_size=10)
        page_two = self.app.list_buoys(page=2, page_size=10)
        self.assertEqual(page_one["total"], 24)
        self.assertEqual(page_two["total"], 24)
        self.assertEqual(page_one["total_pages"], 3)
        self.assertFalse({row["id"] for row in page_one["items"]} & {row["id"] for row in page_two["items"]})

    def test_upsert_normalizes_depth_and_timestamp_to_utc(self):
        created = self.app.upsert_buoy(buoy_payload())
        self.assertEqual(created["depth_m"], 12.346)
        self.assertEqual(created["last_seen_at"], "2026-01-01T08:00:00Z")
        self.assertEqual(created["version"], 1)

    def test_validation_reports_field_errors(self):
        with self.assertRaises(ValidationError) as caught:
            self.app.upsert_buoy(buoy_payload(latitude=99, battery_pct=101))
        fields = {row["field"] for row in caught.exception.field_errors}
        self.assertEqual(fields, {"latitude", "battery_pct"})
        self.assertEqual(caught.exception.status, 422)

    def test_risk_score_uses_contract_factors(self):
        self.app.upsert_buoy(buoy_payload())
        risk = self.app.risk_for("BY-TEST-001", now="2026-01-20T00:00:00Z")
        self.assertEqual(risk["factors"], {"status": 0, "battery": 35, "staleness": 20, "inspection": 15})
        self.assertEqual(risk["score"], 70)
        self.assertEqual(risk["level"], "high")

    def test_route_uses_nearest_neighbour_order(self):
        self.app.upsert_buoy(buoy_payload())
        route = self.app.route(
            {
                "origin": {"latitude": 31.2, "longitude": 121.4},
                "buoy_ids": ["BY-003", "BY-TEST-001", "BY-001"],
            }
        )
        self.assertEqual(route["stops"], ["BY-TEST-001", "BY-003", "BY-001"])
        self.assertAlmostEqual(route["total_distance_km"], 60.636, delta=0.01)

    def test_schedule_allows_adjacent_and_rejects_buoy_overlap(self):
        adjacent = self.app.schedule_order(
            {
                "id": "WO-ADJACENT",
                "buoy_id": "BY-006",
                "title": "Adjacent crew window",
                "priority": "normal",
                "status": "scheduled",
                "crew_id": "CREW-A",
                "scheduled_start": "2026-01-12T10:00:00Z",
                "scheduled_end": "2026-01-12T12:00:00Z",
            }
        )
        self.assertEqual(adjacent["id"], "WO-ADJACENT")
        with self.assertRaises(ConflictError):
            self.app.schedule_order(
                {
                    "id": "WO-BUOY-OVERLAP",
                    "buoy_id": "BY-004",
                    "title": "Same buoy overlap",
                    "priority": "normal",
                    "status": "scheduled",
                    "crew_id": "CREW-B",
                    "scheduled_start": "2026-01-12T09:00:00Z",
                    "scheduled_end": "2026-01-12T11:00:00Z",
                }
            )

    def test_crew_daily_capacity_is_enforced(self):
        for index in range(3):
            self.app.schedule_order(
                {
                    "id": f"WO-CAP-{index}",
                    "buoy_id": f"BY-00{index + 1}",
                    "title": "Capacity check",
                    "priority": "normal",
                    "status": "scheduled",
                    "crew_id": "CREW-C",
                    "scheduled_start": f"2026-02-02T{8 + index * 2:02d}:00:00Z",
                    "scheduled_end": f"2026-02-02T{9 + index * 2:02d}:00:00Z",
                }
            )
        with self.assertRaises(ConflictError):
            self.app.schedule_order(
                {
                    "id": "WO-CAP-3",
                    "buoy_id": "BY-004",
                    "title": "Capacity check",
                    "priority": "normal",
                    "status": "scheduled",
                    "crew_id": "CREW-C",
                    "scheduled_start": "2026-02-02T16:00:00Z",
                    "scheduled_end": "2026-02-02T17:00:00Z",
                }
            )

    def test_reservation_failure_is_atomic_and_does_not_burn_key(self):
        before = {row["sku"]: row["reserved"] for row in self.app.inventory_snapshot()["items"]}
        with self.assertRaises(ConflictError):
            self.app.reserve_parts(
                {
                    "order_id": "WO-SEED-001",
                    "items": [
                        {"sku": "LAMP-LED-01", "quantity": 1},
                        {"sku": "BAT-LIPO-02", "quantity": 999},
                    ],
                },
                idempotency_key="atomic-key",
            )
        after_failure = {row["sku"]: row["reserved"] for row in self.app.inventory_snapshot()["items"]}
        self.assertEqual(after_failure, before)
        reservation, replayed = self.app.reserve_parts(
            {"order_id": "WO-SEED-001", "items": [{"sku": "LAMP-LED-01", "quantity": 1}]},
            idempotency_key="atomic-key",
        )
        self.assertFalse(replayed)
        replay, replayed_again = self.app.reserve_parts(
            {"order_id": "WO-SEED-001", "items": [{"sku": "LAMP-LED-01", "quantity": 1}]},
            idempotency_key="atomic-key",
        )
        self.assertTrue(replayed_again)
        self.assertEqual(replay["id"], reservation["id"])
        final = {row["sku"]: row["reserved"] for row in self.app.inventory_snapshot()["items"]}
        self.assertEqual(final["LAMP-LED-01"], before["LAMP-LED-01"] + 1)

    def test_reservation_key_rejects_different_payload(self):
        self.app.reserve_parts(
            {"order_id": "WO-SEED-001", "items": [{"sku": "LAMP-LED-01", "quantity": 1}]},
            idempotency_key="payload-key",
        )
        with self.assertRaises(ConflictError):
            self.app.reserve_parts(
                {"order_id": "WO-SEED-001", "items": [{"sku": "LAMP-LED-01", "quantity": 2}]},
                idempotency_key="payload-key",
            )

    def test_csv_import_rejects_duplicates_with_source_row_numbers(self):
        text = (
            "id,name,region,status,latitude,longitude,depth_m,battery_pct,last_seen_at,inspected_at,lamp_intensity_cd,mooring_type\n"
            "BY-CSV-001,CSV Buoy,east,active,31.3,121.5,9.125,88,2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1300,elastic\n"
            "BY-CSV-001,Duplicate Buoy,east,active,31.31,121.51,9.250,87,2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1300,elastic\n"
            "BY-CSV-BAD,Bad Buoy,east,active,99.0,121.5,9.125,88,2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1300,elastic\n"
        )
        result = self.app.import_buoys_csv(text)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["rejected"], 2)
        self.assertEqual([row["row"] for row in result["errors"]], [3, 4])
        self.assertEqual(self.app.get_buoy("BY-CSV-001")["name"], "CSV Buoy")

    def test_telemetry_deduplicates_by_buoy_and_timestamp(self):
        payload = {
            "readings": [
                {"buoy_id": "BY-001", "recorded_at": "2026-01-11T00:00:00Z", "battery_pct": 80,
                 "lamp_current_ma": 400, "tilt_degrees": 1.0, "signal_dbm": -70},
                {"buoy_id": "BY-001", "recorded_at": "2026-01-12T00:00:00Z", "battery_pct": 79,
                 "lamp_current_ma": 398, "tilt_degrees": 1.1, "signal_dbm": -71},
            ]
        }
        result = self.app.ingest_telemetry(payload)
        self.assertEqual(result, {"accepted": 2, "duplicates": 0, "total": 2})
        again = self.app.ingest_telemetry({"readings": [payload["readings"][0]]})
        self.assertEqual(again, {"accepted": 0, "duplicates": 1, "total": 2})

    def test_stale_and_compliance_thresholds(self):
        self.app.upsert_buoy(buoy_payload())
        alerts = self.app.alerts(now="2026-01-05T09:00:00Z")
        self.assertIn("BY-TEST-001", {row["buoy_id"] for row in alerts["stale"]})
        compliance = self.app.compliance(now="2026-01-20T00:00:00Z")
        item = next(row for row in compliance["items"] if row["buoy_id"] == "BY-TEST-001")
        self.assertIn("inspection_overdue", item["issues"])
        self.assertEqual(item["inspection_due_at"], "2025-11-28T00:00:00Z")

    def test_report_counts_entire_fleet(self):
        report = self.app.report(now="2026-01-20T00:00:00Z", use_cache=False)
        self.assertEqual(report["total_buoys"], 24)
        self.assertEqual(report["by_status"], {"active": 16, "maintenance": 4, "offline": 4})
        self.assertEqual(report["by_region"], {"east": 6, "north": 6, "south": 6, "west": 6})
        self.assertEqual(sum(row["total"] for row in report["regions"]), 24)
        self.assertEqual(report["average_battery_pct"], 68.33)
        self.assertEqual(report["battery_bands"], {"critical": 0, "low": 4, "healthy": 20})
        self.assertEqual(report["risk_levels"], {"high": 4, "low": 2, "medium": 18})

    def test_report_cache_writes_once_and_invalidates_on_mutation(self):
        class CountingCache(MemoryCache):
            def __init__(self):
                super().__init__()
                self.report_writes = 0

            def set_json(self, key, value, ttl_seconds=60):
                self.report_writes += 1
                return super().set_json(key, value, ttl_seconds=ttl_seconds)

        backend = CountingCache()
        app = create_application(isolated=True, cache_gateway=CacheGateway(backend))
        first = app.report()
        self.assertEqual(first["cache"], "miss")
        self.assertEqual(backend.report_writes, 1)
        second = app.report()
        self.assertEqual(second["cache"], "hit")
        self.assertEqual(backend.report_writes, 1)
        app.upsert_buoy(buoy_payload())
        third = app.report()
        self.assertEqual(third["cache"], "miss")
        self.assertEqual(third["total_buoys"], 25)

    def test_unknown_buoy_is_not_found(self):
        with self.assertRaises(NotFoundError):
            self.app.get_buoy("BY-MISSING")

    def test_workflow_summary_matches_contract(self):
        result = run_workflow()
        self.assertEqual(result["first_page_total"], 4)
        self.assertEqual(result["created"]["depth_m"], 12.346)
        self.assertEqual(result["created"]["last_seen_at"], "2026-01-01T08:00:00Z")
        self.assertEqual(result["risk"]["score"], 70)
        self.assertEqual(result["route"]["stops"], ["BY-WORKFLOW", "BY-003", "BY-001"])
        self.assertEqual(result["imported"]["imported"], 1)
        self.assertEqual(result["imported"]["rejected"], 2)
        self.assertEqual(result["telemetry"]["accepted"], 2)
        self.assertEqual(result["report"]["total_buoys"], 26)
        self.assertEqual(result["http_status"], 200)
        self.assertTrue(result["audit"]["chain_valid"])


if __name__ == "__main__":
    unittest.main()
