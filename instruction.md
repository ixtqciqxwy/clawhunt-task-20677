# Task: repair the buoy console API contract (FastAPI + React)

You are given a maritime lighthouse-buoy maintenance console. The React 18
frontend in `workspace/frontend` was built against the contract below, but
the FastAPI backend in `workspace/backend` still speaks an older dialect, and
parts of the frontend client drifted with it. Repair both sides so the four
user journeys work end to end. Preserve the seeded data: 6 sectors, 96 buoys
and 200 battery logs generated deterministically with seed 620677 by
`workspace/backend/seed_buoys.py`.

## Broken journeys

1. Service queue paging: page 2 of the buoy board shows page 1 rows again and
   most cells render blank. The backend emits snake_case fields
   (`buoy_state`, `cell_volts`, `total_count`) with 0-based `offset`/`limit`
   pagination, while the client reads camelCase and sends 1-based
   `page`/`pageSize`.
2. Voltage and time display: drain deltas render as NaN and recording a swap
   from the form fails with HTTP 400. The backend emits the NUMERIC(8,3)
   voltage as a JSON string and `serviced_at` without a timezone designator,
   and rejects naive local timestamps sent by the form.
3. Double-click duplicates: submitting a battery swap twice creates two
   records, and a stale form silently overwrites a newer reading. CORS omits
   `If-Match` and `Idempotency-Key` from allowed headers and hides `ETag`;
   the backend performs no optimistic locking and no deduplication.
4. Beacon log upload: uploading a CSV from the board never imports rows and
   validation feedback never appears inline. The client sends JSON instead
   of `multipart/form-data`, and error responses carry no `field_errors`
   array for the form to render.

## Contract to implement

- `GET /api/health` returns `status`, `sectors` (6), `buoys` (96),
  `batteryLogs` (at least 200) and `seedDigest` (SHA-256 of the seed).
- `GET /api/buoys?page=1&pageSize=20&sector=` uses 1-based pages and returns
  `items`, `page`, `pageSize`, `totalCount`, `totalPages`. Each item has
  `id`, `code`, `sector`, `buoyState`, `cellVolts`, `servicedAt`, `version`.
  Page 2 must be disjoint from page 1 at the same page size.
- `cellVolts` is a JSON number with NUMERIC(8,3) semantics: exactly three
  decimal places of precision, drain deltas computed exactly (for example a
  change from 13.502 to 13.377 is a delta of -0.125, not a float artifact).
- `servicedAt` is ISO 8601 UTC with a trailing `Z`. A naive timestamp sent by
  a client (no offset) is interpreted as UTC and echoed back with `Z`; it is
  not rejected.
- `GET /api/buoys/{id}` returns the item plus an `ETag` header of the form
  `"v{version}"`.
- `POST /api/buoys/{id}/battery-swaps` accepts `cellVolts` (2.000 to 15.000)
  and `servicedAt`. On success it returns HTTP 201 with `swapId`, `buoyId`,
  `cellVolts`, `previousCellVolts`, `drainDelta`, `servicedAt`, `version`
  and the new `ETag`. The buoy version increments by exactly one.
- Optimistic locking: when the client sends `If-Match` with a stale ETag the
  server returns HTTP 412 and changes nothing.
- Idempotency: when the client sends an `Idempotency-Key`, a repeat of the
  same request replays the original HTTP 201 body (same `swapId`), sets
  `Idempotency-Replayed: true`, and creates no second record or version bump.
- `POST /api/beacon-logs` accepts `multipart/form-data` with a `file` field
  containing CSV rows `buoy_code,cell_volts,serviced_at`. It returns
  `accepted`, `rejected` and per-row `errors` (`row`, `field`, `message`).
  A JSON body instead of multipart returns HTTP 422 with a `field_errors`
  entry for `file`.
- Validation failures return HTTP 422 with a `field_errors` array of
  `{field, message}` entries using camelCase field names (`cellVolts`,
  `servicedAt`, `file`), so the form can render messages inline.
- CORS allows origins `http://localhost:5173` and `http://localhost:8080`,
  allows request headers `Content-Type`, `If-Match`, `Idempotency-Key`, and
  exposes `ETag` and `Idempotency-Replayed` to browser JavaScript.
- The frontend client (`workspace/frontend/src/apiClient.ts`) must send the
  headers above, convert the form datetime to UTC ISO 8601, upload with
  `FormData`, and surface `field_errors`; `BuoyBoard.tsx` renders those
  errors inline and shows a stale-version notice on HTTP 412.

## Data integrity rules

- Seeded buoy codes `BY-001` to `BY-096`, sector assignment (16 buoys per
  sector) and the seed digest must not change.
- A battery swap never decreases the version and never creates a log entry
  for a rejected (412/422) or replayed request.
- CSV rows for unknown buoy codes or out-of-range voltages are rejected
  individually; valid rows in the same file still import.

## Running

Local API only (no Docker): install `workspace/backend/requirements.txt`,
then `uvicorn app:app --app-dir workspace/backend --port 8000`. The backend
runs on a deterministic in-memory seeded store when `DATABASE_URL` is unset;
when it is set, swaps are also mirrored into PostgreSQL 16 via asyncpg.

Full stack: `docker compose build && docker compose up -d --wait` serves the
built React SPA and API on http://localhost:8080 with PostgreSQL 16 alongside.

Verify with `bash verifier/run_verifier.sh`. The verifier is behavior-only:
any implementation that satisfies the contract above passes, including the
two reference implementations in `solution/`.
