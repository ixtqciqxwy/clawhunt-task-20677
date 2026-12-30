import json
import threading
import unittest
import urllib.error
import urllib.request

from buoyops.main import create_application, create_http_server
from tests.test_contract import buoy_payload


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application(isolated=True)
        cls.server = create_http_server(cls.app, "127.0.0.1", 0)
        cls.port = int(cls.server.server_address[1])
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def request(self, method, path, payload=None, headers=None, raw=None):
        data = raw
        request_headers = dict(headers or {})
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers=request_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as response:
                body = response.read()
                return response.status, dict(response.headers), json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            body = exc.read()
            return exc.code, dict(exc.headers), json.loads(body) if body else {}

    def test_health_and_filtered_list(self):
        status, _headers, health = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["database"]["mode"], "memory")
        self.assertEqual(health["cache"]["mode"], "memory")
        status, _headers, listing = self.request("GET", "/buoys?region=NORTH&status=ACTIVE&page=1&page_size=2")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(listing["total"], 4)
        self.assertEqual(len(listing["items"]), 2)
        self.assertTrue(all(row["region"] == "north" and row["status"] == "active" for row in listing["items"]))

    def test_etag_optimistic_locking(self):
        payload = buoy_payload(id="BY-HTTP-001")
        status, headers, created = self.request("POST", "/buoys", payload)
        self.assertEqual(status, 201)
        etag = headers.get("ETag") or headers.get("Etag")
        self.assertTrue(etag.startswith('"') and etag.endswith('"'))
        self.assertFalse(etag.startswith("W/"))
        status, _headers, _body = self.request("PUT", "/buoys/BY-HTTP-001", {**payload, "battery_pct": 44})
        self.assertEqual(status, 428)
        status, _headers, _body = self.request(
            "PUT", "/buoys/BY-HTTP-001", {**payload, "battery_pct": 44}, {"If-Match": '"stale"'}
        )
        self.assertEqual(status, 412)
        status, headers, updated = self.request(
            "PUT", "/buoys/BY-HTTP-001", {**payload, "battery_pct": 44}, {"If-Match": etag}
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["battery_pct"], 44)
        self.assertEqual(updated["version"], created["version"] + 1)
        self.assertNotEqual(headers.get("ETag") or headers.get("Etag"), etag)

    def test_validation_status_and_cors_headers(self):
        status, headers, body = self.request("POST", "/buoys", buoy_payload(id="BY-HTTP-BAD", latitude=99))
        self.assertEqual(status, 422)
        self.assertIn("field_errors", body)
        self.assertIn("If-Match", headers.get("Access-Control-Allow-Headers", ""))
        self.assertIn("Idempotency-Key", headers.get("Access-Control-Allow-Headers", ""))
        self.assertIn("ETag", headers.get("Access-Control-Expose-Headers", ""))
        self.assertIn("Idempotent-Replay", headers.get("Access-Control-Expose-Headers", ""))
        status, headers, _body = self.request("OPTIONS", "/buoys")
        self.assertEqual(status, 204)
        self.assertIn("PUT", headers.get("Access-Control-Allow-Methods", ""))

    def test_reservation_idempotency_over_http(self):
        payload = {"order_id": "WO-SEED-001", "items": [{"sku": "SEAL-KIT-06", "quantity": 1}]}
        status, _headers, first = self.request(
            "POST", "/reservations", payload, {"Idempotency-Key": "http-reservation-key"}
        )
        self.assertEqual(status, 201)
        status, headers, replay = self.request(
            "POST", "/reservations", payload, {"Idempotency-Key": "http-reservation-key"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(replay["id"], first["id"])
        self.assertEqual(headers.get("Idempotent-Replay"), "true")

    def test_csv_import_over_http(self):
        text = (
            "id,name,region,status,latitude,longitude,depth_m,battery_pct,last_seen_at,inspected_at,lamp_intensity_cd,mooring_type\n"
            "BY-HTTP-CSV,HTTP CSV Buoy,west,active,31.4,121.6,10.000,91,2026-01-10T00:00:00Z,2025-12-01T00:00:00Z,1400,chain\n"
        )
        status, _headers, body = self.request(
            "POST", "/import/buoys", raw=text.encode("utf-8"), headers={"Content-Type": "text/csv"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["imported"], 1)
        self.assertEqual(body["rejected"], 0)


if __name__ == "__main__":
    unittest.main()
