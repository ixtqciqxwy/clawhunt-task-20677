# clawhunt-task-20677: buoy console API contract repair

B5 full-stack interface integration task (difficulty medium): repair four
coupled contract mismatches between a FastAPI backend and a React 18 frontend
in a maritime lighthouse-buoy maintenance console, preserving seeded data
(6 sectors, 96 buoys, 200 battery logs, seed 620677).

## Layout

- `task.yaml`, `task.toml`, `instruction.md`: task metadata and contract spec
- `workspace/backend`: FastAPI app (`app.py`, `schemas.py`, `seed_buoys.py`)
- `workspace/frontend`: React 18 + TypeScript SPA (`src/apiClient.ts`,
  `src/BuoyBoard.tsx`)
- `solution/solve.sh`, `solution/reference.patch`: reference fix
- `solution/alt_impl.patch`: second, structurally distinct valid fix
  (explicit wire mappers, per-buoy locks, fingerprint idempotency)
- `verifier/test_api_contract.py`: 19 behavior-only contract tests
- `verifier/test_e2e_playwright.py`: browser checks for the Compose stack
- `verifier/benchmark.py`: before/after metric measurement
- `Dockerfile`, `docker-compose.yml`: offline two-container stack
  (FastAPI + built SPA, postgres:16-alpine) with healthchecks
- `audit/`: measured verifier outcomes, metrics, license scan, SHA256SUMS

## The four mismatches

1. snake_case + 0-based offset pagination vs camelCase + 1-based pages.
2. NUMERIC(8,3) voltage as JSON strings and timezone-less `serviced_at`
   causing NaN drain deltas and HTTP 400 on naive local timestamps.
3. CORS omitting `If-Match`/`Idempotency-Key` and hiding `ETag`, with no
   optimistic locking (HTTP 412) or idempotency deduplication.
4. JSON instead of multipart/form-data CSV upload, and 422 responses
   without a `field_errors` array for inline form feedback.

## Measured before / after (audit/metrics.json)

Measured locally with `verifier/benchmark.py` through Starlette TestClient,
50 list requests per variant:

| Metric | Broken | Reference | Alt impl |
| --- | --- | --- | --- |
| Page 1 / page 2 overlapping buoy ids | 20 | 0 | 0 |
| Distinct swap ids from a double submit | 2 | 1 | 1 |
| cellVolts JSON type | str | float | float |
| Naive timestamp POST status | 400 | 201 | 201 |
| Page 1 payload bytes | 2899 | 2833 | 2833 |
| GET /api/buoys p50 ms | 1.61 | 1.63 | 1.42 |
| GET /api/buoys p95 ms | 1.94 | 2.15 | 1.65 |

Verifier outcomes (19 contract tests, audit/*.txt): initial broken
workspace 19 failed / 0 passed; reference implementation 19 passed; alt
implementation 19 passed; fixed-frontend-only control 18 failed / 1 passed (only the frontend static contract test);
reference minus idempotency replay 2 failed
(`test_idempotency_key_replays_without_duplicate`,
`test_concurrent_double_submit_creates_one_swap`); reference minus
If-Match check 1 failed (`test_stale_if_match_returns_412`).

## Run it

Local API only:

```bash
pip install -r workspace/backend/requirements.txt
uvicorn app:app --app-dir workspace/backend --port 8000
bash solution/solve.sh          # apply the reference fix
bash verifier/run_verifier.sh   # 19 contract tests + Playwright checks
```

Full stack (Docker): `docker compose build && docker compose up -d --wait`,
then open http://localhost:8080. The backend uses a deterministic in-memory
seeded store when `DATABASE_URL` is unset; with it set, battery swaps are
also mirrored into PostgreSQL 16 through asyncpg (Apache-2.0), keeping the
dependency set free of weak-copyleft licenses.

## Honest execution boundary

The authoring sandbox had no Docker daemon, so the Compose stack and the
Playwright browser tests were not executed there; they are complete and
runnable via the commands above, and the Playwright module skips with an
explicit reason when the stack is unreachable. Everything else was executed
locally: pytest contract suite per variant, ruff, `tsc --noEmit`, Vite
production build, `git apply --check` for both patches, license/secret/PII
scan, and the SHA-256 manifest. See `audit/quality_gates.txt`.
