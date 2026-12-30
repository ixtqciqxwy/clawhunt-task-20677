import json
import os
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

REQUIRED = os.environ.get("REQUIRE_LIVE_INFRA") == "1" or bool(os.environ.get("PGHOST"))
API_BASE_URL = os.environ.get("API_BASE_URL", "http://api:8080").rstrip("/")


def http_json(method, path, payload=None, headers=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request_headers = {"Content-Type": "application/json", **(headers or {})}
    request = urllib.request.Request(
        API_BASE_URL + path,
        data=data,
        headers=request_headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            body = response.read()
            return response.status, dict(response.headers), json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return exc.code, dict(exc.headers), json.loads(body) if body else {}


@unittest.skipUnless(REQUIRED, "live infrastructure is not required in this run")
class LiveIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pg8000.dbapi
        import redis

        cls.pg8000 = pg8000.dbapi
        cls.redis_module = redis
        cls.suffix = str(int(time.time() * 1000))[-10:]
        cls.buoy_id = f"BY-LIVE-{cls.suffix}"
        cls.order_id = f"WO-LIVE-{cls.suffix}"

    def pg_connection(self):
        return self.pg8000.connect(
            host=os.environ.get("PGHOST", "db"),
            port=int(os.environ.get("PGPORT", "5432")),
            database=os.environ.get("PGDATABASE", "buoyops"),
            user=os.environ.get("PGUSER", "buoyops"),
            password=os.environ.get("PGPASSWORD", "buoyops"),
            timeout=5,
        )

    def redis_client(self):
        return self.redis_module.Redis(
            host=os.environ.get("REDIS_HOST", "cache"),
            port=int(os.environ.get("REDIS_PORT", "6379")),
            db=int(os.environ.get("REDIS_DB", "0")),
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
        )

    def test_postgres_schema_and_seed_rows(self):
        connection = self.pg_connection()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT 1")
            self.assertEqual(int(cursor.fetchone()[0]), 1)
            cursor.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' ORDER BY table_name"
            )
            tables = {row[0] for row in cursor.fetchall()}
            self.assertTrue(
                {"buoys", "work_orders", "reservations", "inventory_items", "telemetry_readings", "audit_events"}
                <= tables
            )
            cursor.execute(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'buoys' AND column_name = 'payload'"
            )
            self.assertEqual(cursor.fetchone()[0], "jsonb")
            cursor.execute("SELECT count(*) FROM buoys")
            self.assertGreaterEqual(int(cursor.fetchone()[0]), 24)
            cursor.execute("SELECT count(*) FROM inventory_items")
            self.assertGreaterEqual(int(cursor.fetchone()[0]), 8)
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def test_redis_commands_ttl_and_stats_growth(self):
        client = self.redis_client()
        key = f"buoyops:live-test:{self.suffix}"
        set_key = key + ":regions"
        try:
            self.assertTrue(client.ping())
            before = int(client.info("stats")["total_commands_processed"])
            self.assertTrue(client.setex(key, 60, "live-value"))
            self.assertEqual(client.get(key), "live-value")
            ttl = int(client.ttl(key))
            self.assertGreater(ttl, 0)
            self.assertLessEqual(ttl, 60)
            self.assertEqual(int(client.sadd(set_key, "north")), 1)
            self.assertEqual(client.smembers(set_key), {"north"})
            after = int(client.info("stats")["total_commands_processed"])
            self.assertGreater(after, before)
            self.assertEqual(int(client.delete(key, set_key)), 2)
        finally:
            client.close()

    def test_http_health_uses_live_postgres_and_redis(self):
        status, _headers, health = http_json("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["database"], {"mode": "postgres", "ok": True})
        self.assertEqual(health["cache"], {"mode": "redis", "ok": True})

    def test_http_write_lands_in_postgres_and_report_uses_redis(self):
        status, _headers, before_report = http_json("GET", "/report")
        self.assertEqual(status, 200)
        payload = {
            "id": self.buoy_id,
            "name": "Live Integration Buoy",
            "region": "north",
            "status": "active",
            "latitude": 31.26,
            "longitude": 121.46,
            "depth_m": "12.3456",
            "battery_pct": 73,
            "last_seen_at": "2026-01-01T16:00:00+08:00",
            "inspected_at": "2025-12-01T00:00:00Z",
            "lamp_intensity_cd": 1250,
            "mooring_type": "chain",
        }
        status, headers, created = http_json("POST", "/buoys", payload)
        self.assertEqual(status, 201)
        self.assertEqual(created["depth_m"], 12.346)
        self.assertEqual(created["last_seen_at"], "2026-01-01T08:00:00Z")
        self.assertTrue((headers.get("ETag") or headers.get("Etag") or "").startswith('"'))
        status, _headers, listing = http_json("GET", "/buoys?region=NORTH&status=ACTIVE&page=1&page_size=100")
        self.assertEqual(status, 200)
        self.assertIn(self.buoy_id, {row["id"] for row in listing["items"]})
        self.assertGreaterEqual(listing["total"], len(listing["items"]))

        connection = self.pg_connection()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT payload FROM buoys WHERE id = %s", (self.buoy_id,))
            row = cursor.fetchone()
            self.assertIsNotNone(row)
            stored = json.loads(row[0]) if isinstance(row[0], str) else dict(row[0])
            self.assertEqual(stored["depth_m"], "12.346")
            self.assertEqual(stored["last_seen_at"], "2026-01-01T08:00:00Z")
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

        status, _headers, after_report = http_json("GET", "/report")
        self.assertEqual(status, 200)
        self.assertEqual(after_report["total_buoys"], before_report["total_buoys"] + 1)
        client = self.redis_client()
        try:
            self.assertGreater(int(client.ttl("buoyops:report:v3")), 0)
            self.assertIn("north", client.smembers("buoyops:regions:v3"))
            cached = json.loads(client.get("buoyops:report:v3"))
            self.assertEqual(cached["total_buoys"], after_report["total_buoys"])
        finally:
            client.close()

    def test_http_order_and_reservation_land_in_postgres(self):
        start = datetime.now(timezone.utc) + timedelta(days=3650, minutes=int(self.suffix[-4:]))
        end = start + timedelta(hours=2)
        order = {
            "id": self.order_id,
            "buoy_id": "BY-001",
            "title": "Live integration inspection",
            "priority": "normal",
            "status": "scheduled",
            "crew_id": "CREW-D",
            "scheduled_start": start.isoformat().replace("+00:00", "Z"),
            "scheduled_end": end.isoformat().replace("+00:00", "Z"),
        }
        status, _headers, created = http_json("POST", "/work-orders", order)
        self.assertEqual(status, 201)
        self.assertEqual(created["id"], self.order_id)
        reservation_payload = {
            "order_id": self.order_id,
            "items": [{"sku": "SHACKLE-08", "quantity": 1}],
        }
        key = f"live-reservation-{self.suffix}"
        status, _headers, reservation = http_json(
            "POST", "/reservations", reservation_payload, {"Idempotency-Key": key}
        )
        self.assertEqual(status, 201)
        status, headers, replay = http_json(
            "POST", "/reservations", reservation_payload, {"Idempotency-Key": key}
        )
        self.assertEqual(status, 200)
        self.assertEqual(replay["id"], reservation["id"])
        self.assertEqual(headers.get("Idempotent-Replay"), "true")

        connection = self.pg_connection()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT count(*) FROM work_orders WHERE id = %s", (self.order_id,))
            self.assertEqual(int(cursor.fetchone()[0]), 1)
            cursor.execute("SELECT count(*) FROM reservations WHERE id = %s", (reservation["id"],))
            self.assertEqual(int(cursor.fetchone()[0]), 1)
            cursor.execute("SELECT payload FROM inventory_items WHERE id = %s", ("SHACKLE-08",))
            row = cursor.fetchone()
            stored = json.loads(row[0]) if isinstance(row[0], str) else dict(row[0])
            self.assertGreaterEqual(int(stored["reserved"]), 7)
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


if __name__ == "__main__":
    unittest.main()
