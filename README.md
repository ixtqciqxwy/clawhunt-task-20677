# clawhunt-task-20677 BuoyOps service

Version 3.0.0. Category B4. Primary language Python.

BuoyOps is a maritime buoy maintenance service with deterministic seed data,
real PostgreSQL persistence through pg8000, real Redis caching through the
redis client, and a ThreadingHTTPServer HTTP interface. The starting source
lives in `buoyops/`. Fixtures live in `fixtures/`. The single database schema
and seed file lives in `db/init/001_buoyops.sql`.

## Layout

- `buoyops/` contains the starting business source and composition root.
- `fixtures/` contains buoy, inventory, and crew seed records.
- `db/init/` contains the only SQL file.
- `tests/` contains offline contract, HTTP, anti-cheat, and live integration
  checks.
- `solution/reference.patch` and `solution/alt_impl.patch` contain two
  independent valid implementations.
- `milestones/` and `checkpoints/` contain the milestone graph and reliable
  checkpoint scripts.
- `audit/` contains measured outcomes, mutation evidence, compliance output,
  SPDX inventory, and SHA256SUMS.
- `Dockerfile` packages requirements.lock, buoyops, db/init, fixtures, and
  instruction.md.
- `docker-compose.yml` defines db, cache, api, solve, and verify services on
  an internal bridge network.

## Run locally

Install the locked drivers with `pip install -r requirements.lock`, then run
`python3 -B -m buoyops.main workflow` for the deterministic workflow summary.
Run `python3 -B -m buoyops.main serve --host 127.0.0.1 --port 8080` for the
HTTP service. Without PGHOST and REDIS_HOST, memory fallbacks keep local
checks deterministic.

## Run the live stack

Build and start the stack with `docker compose up -d --build db cache api`.
After health checks pass, run `docker compose run --rm verify`. The verify
service uses PostgreSQL 16.4, Redis 7.2, and the API at http://api:8080 on
the internal network.

## Measured outcomes

Audit files record the broken baseline, reference implementation, alternate
implementation, mutation score, source size, orphan module count, duplicate
file count, and patch similarity. The receipt for host review is written
outside the repository after the local commit.
