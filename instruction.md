# BuoyOps maintenance service repair

Version 3.0.0. Category B4. Primary language Python.

You are given the starting source in `buoyops/`, deterministic records in
`fixtures/`, and one PostgreSQL schema and seed file in `db/init/`. Repair the
service so the contract below holds in local memory mode and in the live
Docker Compose stack. Preserve the public module entry points in
`buoyops.main`, including `create_application`, `create_http_server`, and
`run_workflow`.

## Runtime and infrastructure contract

- Python 3.12 runs the service.
- `requirements.lock` pins the real PostgreSQL driver `pg8000==1.31.2` and
  the real Redis client `redis==5.2.1`, plus their transitive dependencies.
- When `PGHOST` is set, database code connects with `pg8000.dbapi` to
  PostgreSQL 16.4, executes SQL in transactions, commits successful writes,
  rolls back failed writes, and closes cursors and connections in `finally`
  blocks.
- When `REDIS_HOST` is set, cache code connects with `redis.Redis` over TCP
  and executes ping, setex, get, delete, and sadd operations. Clients close
  in `finally` blocks. Memory fallbacks apply only when the corresponding
  environment variable is absent.
- HTTP uses `ThreadingHTTPServer` on a real TCP port. The handler receives an
  injected dispatch callback from `buoyops.main`, so the application object
  selected by the composition root controls every HTTP response.
- `GET /health` executes PostgreSQL `SELECT 1` and Redis `PING` when live
  environment variables are present. It returns version, database mode and
  status, cache mode and status, buoy count, and work order count.
- Docker Compose defines an internal bridge network, PostgreSQL
  `postgres:16.4-alpine` with `pg_isready`, Redis `redis:7.2-alpine` with
  `redis-cli ping`, the API service with a `/health` probe, a solve service
  that mounts only the starting source, and a verify service that waits for
  healthy database, cache, and API services.
- The verify environment sets `PGHOST=db`, `REDIS_HOST=cache`,
  `API_BASE_URL=http://api:8080`, and `REQUIRE_LIVE_INFRA=1`.

## Record contract

- Seed data contains 24 buoys, 8 inventory items, 4 crews, and 2 work orders.
- Buoy fields are id, name, region, status, latitude, longitude, depth_m,
  battery_pct, last_seen_at, inspected_at, lamp_intensity_cd, mooring_type,
  and version.
- Regions are north, east, south, west, and central. Buoy statuses are
  active, maintenance, offline, and decommissioned.
- Latitude must be between -90 and 90. Longitude must be between -180 and
  180. Battery must be an integer between 0 and 100.
- `depth_m` is a JSON number quantized to three decimal places with half up
  rounding. For example, 12.3456 becomes 12.346.
- Timestamps accept ISO 8601 offsets and naive values. Naive values mean UTC.
  Stored and returned timestamps use UTC with a trailing Z. For example,
  2026-01-01T16:00:00+08:00 becomes 2026-01-01T08:00:00Z.
- Validation failures return HTTP 422, an error object, and `field_errors`
  entries with field and message keys.

## Query and reporting contract

- `GET /buoys` accepts region, status, page, page_size, and sort. Region and
  status filters are case insensitive. Page numbering starts at 1. Page size
  must be between 1 and 100.
- List responses contain items, page, page_size, total, and total_pages.
  Total counts every filtered record before slicing. Pages at one page size
  are disjoint and ordering is stable.
- `GET /report` counts the entire fleet, not one page. It returns total
  buoys, counts by status and region, average battery, battery bands, risk
  levels, open orders, overdue orders, low stock SKUs, region summaries, and
  generation time.
- A report without an explicit time may be cached in Redis under
  `buoyops:report:v3` with a positive TTL. Region names are stored in the
  `buoyops:regions:v3` set. One report generation writes the report key once.
  Every mutation invalidates the cached report before the next report read.

## Risk, route, schedule, and compliance contract

- Risk factors use these points. Status gives active 0, maintenance 15,
  offline 35, and decommissioned 5. Battery gives 0 at 60 or above, 10 from
  40 to 59, 22 from 20 to 39, and 35 below 20. Staleness gives 0 up to 3
  days, 10 up to 14 days, and 20 after 14 days. Inspection age gives 0 up to
  90 days, 7 up to 180 days, and 15 after 180 days. Score is capped at 100.
- Risk levels are low below 25, medium from 25, high from 50, and critical
  from 75.
- Route planning starts at the supplied origin and repeatedly selects the
  nearest remaining buoy by haversine distance, with buoy id as the tie
  breaker. The response contains ordered stops, leg distances and bearings,
  and total distance.
- Work order windows are half open intervals. A window ending at 10:00 does
  not conflict with a window starting at 10:00. Active orders conflict when
  the same crew overlaps or the same buoy overlaps.
- One crew may hold at most 3 active orders starting on one UTC day.
- Inspection is due 180 days after `inspected_at`. Compliance reports
  inspection_overdue, battery_critical below 20 percent, telemetry_stale
  after 72 hours, and lamp_intensity_low for an active buoy below 500 candela.
- Stale telemetry alerts begin after 72 hours for buoys that are not
  decommissioned.

## Inventory and idempotency contract

- Reservation items must be non-empty, use distinct SKUs, and request positive
  integer quantities. The work order must exist.
- A reservation is all or nothing. If any item is missing or stock is
  insufficient, no reserved quantity changes.
- An idempotency key is required. A failed reservation does not consume the
  key, so the same key may be reused for a corrected payload.
- Repeating a successful reservation with the same key and same payload
  returns the original reservation, reserves stock once, and marks the HTTP
  replay with `Idempotent-Replay: true` and HTTP 200. First success is 201.
- Reusing a successful key with a different payload returns HTTP 409.

## Import and telemetry contract

- `POST /import/buoys` accepts CSV text with the buoy columns shown in the
  fixture records. Valid rows import. Invalid rows are rejected with source
  row numbers where the header is row 1.
- A repeated buoy id inside one CSV file is rejected after the first valid
  occurrence. The first valid row remains stored.
- Telemetry readings deduplicate by buoy id plus recorded timestamp. Two
  readings for one buoy at different timestamps both count as accepted.
- Ingested telemetry updates the buoy last seen time and battery when the
  reading is not older than the stored record.

## HTTP contract

- `GET /health`, `GET /catalog`, `GET /buoys`, `POST /buoys`,
  `GET /buoys/{id}`, `PUT /buoys/{id}`, and `DELETE /buoys/{id}` are public.
- `GET /work-orders`, `POST /work-orders`, `POST /reservations`,
  `GET /inventory`, `GET /report`, `GET /compliance`, `GET /alerts`,
  `POST /route`, `POST /import/buoys`, `POST /telemetry`,
  `GET /risk/{id}`, and `GET /telemetry/{id}` are public.
- Buoy create and read responses carry a strong quoted ETag. Update requires
  `If-Match`. A missing header returns HTTP 428. A stale value returns HTTP
  412 and changes nothing. A matching value updates once and increments
  version by one.
- Missing records and routes return HTTP 404. Conflicts return HTTP 409.
  Validation returns HTTP 422. Infrastructure failure returns HTTP 503.
- CORS allows any origin for this local task, allows Content-Type, If-Match,
  and Idempotency-Key headers, allows GET, POST, PUT, DELETE, and OPTIONS,
  and exposes ETag and Idempotent-Replay.
- JSON error bodies contain an error object with code and message. Validation
  bodies also contain field_errors.

## Local checks

Run the offline suite with `python3 -B -m unittest discover -s tests -v`.
Live integration checks activate when `REQUIRE_LIVE_INFRA=1` or `PGHOST` is
set. In Docker Compose, run `docker compose run --rm verify` after the stack
services are healthy.
