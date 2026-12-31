"""Mutation test runner for the reference implementation.

The runner copies the repository to a temporary directory, applies the
reference patch there, then applies one textual mutant at a time and runs
the offline contract, HTTP, and anti-cheat suites. The working tree is not
modified except for the selected report output directory.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

MUTANTS = [
    ("depth-quantum", "normalization.py", 'Decimal("0.001")', 'Decimal("0.01")'),
    ("timestamp-offset", "normalization.py", "return format_timestamp(parse_timestamp(value, field_name))", "return str(value)"),
    ("pagination-total", "pagination.py", "total = len(rows)", "total = len(items)"),
    ("risk-offline", "risk.py", '"offline": 35', '"offline": 5'),
    ("risk-battery", "risk.py", "    return 35\n\n\ndef staleness_points", "    return 0\n\n\ndef staleness_points"),
    ("risk-staleness", "risk.py", "    return 20\n\n\ndef inspection_points", "    return 0\n\n\ndef inspection_points"),
    ("risk-inspection", "risk.py", "    return 15\n\n\ndef risk_band", "    return 0\n\n\ndef risk_band"),
    ("risk-band", "risk.py", "if score >= 50:", "if score >= 90:"),
    ("schedule-half-open", "scheduling.py", "return start_a < end_b and start_b < end_a", "return start_a <= end_b and start_b <= end_a"),
    ("schedule-buoy", "scheduling.py", 'if order.get("buoy_id") == candidate.get("buoy_id"):', "if False:"),
    ("inventory-quantity", "inventory.py", 'prepared.append((sku, int(item["quantity"])))', 'prepared.append((sku, int(item["quantity"]) + 1))'),
    ("inventory-fingerprint", "inventory.py", 'if record.get("fingerprint") != fingerprint:', 'if record.get("fingerprint") == fingerprint:'),
    ("route-order", "routing.py", "ordered = two_opt(origin, nearest_order(origin, stops))", "ordered = nearest_order(origin, stops)[::-1]"),
    ("report-fleet", "reporting.py", "visible = list(buoys)", "visible = buoys[:20]"),
    ("report-average", "reporting.py", "return round(sum(int(row.get(\"battery_pct\", 0)) for row in rows) / len(rows), 2)", "return round(sum(int(row.get(\"battery_pct\", 0)) for row in rows) / (len(rows) + 1), 2)"),
    ("import-row-number", "importers.py", "row_number = offset + 2", "row_number = offset + 1"),
    ("import-duplicate", "importers.py", 'if cleaned["id"] in seen:', "if False:"),
    ("telemetry-key", "telemetry.py", 'key = (row["buoy_id"], row["recorded_at"])', 'key = (row["buoy_id"], row["buoy_id"])'),
    ("telemetry-stale", "telemetry.py", "if age_hours > threshold_hours:", "if age_hours > threshold_hours * 2:"),
    ("compliance-interval", "compliance.py", "INSPECTION_INTERVAL_DAYS = 180", "INSPECTION_INTERVAL_DAYS = 365"),
    (
        "cache-single-write",
        "cache.py",
        "self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=60)\n        for region in sorted(report.get(\"by_region\", {})):",
        "self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=60)\n        self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=60)\n        for region in sorted(report.get(\"by_region\", {})):",
    ),
    ("filter-region-case", "service.py", "wanted_region = normalize_region(region)", "wanted_region = region"),
    ("filter-status-case", "service.py", "wanted_status = normalize_status(status)", "wanted_status = status"),
    ("etag-strong", "service.py", "return etag_for(self.get_buoy(buoy_id))", 'return "W/" + etag_for(self.get_buoy(buoy_id))'),
    ("etag-precondition", "service.py", "if not _etag_matches(if_match, etag_for(public_buoy(existing))):", "if False:"),
    ("cache-invalidate", "service.py", "self.cache.invalidate_report()", "return None"),
    (
        "cors-allow-headers",
        "service.py",
        '"Access-Control-Allow-Headers": "Content-Type, If-Match, Idempotency-Key"',
        '"Access-Control-Allow-Headers": "Content-Type"',
    ),
    (
        "cors-expose-headers",
        "service.py",
        '"Access-Control-Expose-Headers": "ETag, Idempotent-Replay"',
        '"Access-Control-Expose-Headers": "Content-Type"',
    ),
    ("validation-latitude", "validation.py", "not -90 <= latitude <= 90", "not -90 <= latitude <= 999"),
    ("validation-battery", "validation.py", "not 0 <= battery <= 100", "not 0 <= battery <= 1000"),
    (
        "cache-report-ttl",
        "cache.py",
        "self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=60)",
        "self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=0)",
    ),
    (
        "route-total-distance",
        "routing.py",
        '"total_distance_km": round(route_distance_km(origin, ordered), 3),',
        '"total_distance_km": round(route_distance_km(origin, ordered) * 2, 3),',
    ),
    ("http-threading-server", "http_api.py", "class BuoyHTTPServer(ThreadingHTTPServer):", "class BuoyHTTPServer(object):"),
    ("security-etag-quote", "security.py", "return '\"' + fingerprint(value)[:32] + '\"'", "return fingerprint(value)[:32]"),
    ("audit-chain", "audit_trail.py", "            previous = str(event[\"event_hash\"])\n        return True", "            previous = str(event[\"event_hash\"])\n        return False"),
    ("model-depth-number", "models.py", 'result["depth_m"] = float(Decimal(buoy.depth_m))', 'result["depth_m"] = int(Decimal(buoy.depth_m))'),
    ("geo-radius", "geo.py", "EARTH_RADIUS_KM = 6371.0088", "EARTH_RADIUS_KM = 637.10088"),
    ("schedule-capacity", "service.py", "crew_capacity_exceeded(cleaned, list(self.orders.values()), limit=3)", "crew_capacity_exceeded(cleaned, list(self.orders.values()), limit=99)"),
]


def copy_repo(destination: pathlib.Path) -> None:
    shutil.copytree(
        ROOT,
        destination,
        ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache"),
    )


def run_suite(work: pathlib.Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PGHOST", None)
    env.pop("REQUIRE_LIVE_INFRA", None)
    env["ALT"] = "0"
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "tests.test_contract",
            "tests.test_http",
            "tests.test_anti_cheat",
        ],
        cwd=work,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=60,
        check=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default=str(ROOT / "audit"))
    args = parser.parse_args(argv)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="buoyops-mutation-") as tmp:
        work = pathlib.Path(tmp) / "repo"
        copy_repo(work)
        applied = subprocess.run(
            ["git", "apply", "solution/reference.patch"],
            cwd=work,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        if applied.returncode != 0:
            print(applied.stdout)
            return 2
        baseline = run_suite(work)
        if baseline.returncode != 0:
            print("reference suite failed before mutation")
            print("\n".join(baseline.stdout.splitlines()[-40:]))
            return 2
        originals = {
            name: (work / "buoyops" / name).read_text(encoding="utf-8")
            for _mutant_id, name, _old, _new in MUTANTS
        }
        results = []
        for mutant_id, filename, old, new in MUTANTS:
            path = work / "buoyops" / filename
            original = originals[filename]
            if old not in original:
                results.append({"id": mutant_id, "file": filename, "status": "missing_target"})
                continue
            path.write_text(original.replace(old, new, 1), encoding="utf-8")
            try:
                outcome = run_suite(work)
                status = "killed" if outcome.returncode != 0 else "survived"
            finally:
                path.write_text(original, encoding="utf-8")
            results.append({"id": mutant_id, "file": filename, "status": status})
            print(f"{mutant_id}: {status}")

    killed = sum(1 for row in results if row["status"] == "killed")
    total = len(results)
    kill_rate = killed / total if total else 0.0
    report = {
        "version": "3.0.0",
        "mutants_total": total,
        "mutants_killed": killed,
        "kill_rate": round(kill_rate, 6),
        "results": results,
        "status": "PASS" if total >= 30 and kill_rate >= 0.95 else "FAIL",
    }
    (out_dir / "mutation_result.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"status={report['status']}",
        f"mutants_total={total}",
        f"mutants_killed={killed}",
        f"kill_rate={kill_rate:.6f}",
    ]
    (out_dir / "mutation_result.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
