"""Repository gateway backed by PostgreSQL when configured."""

from __future__ import annotations

import copy
import json
import os
from typing import Any

from .errors import InfrastructureError
from .seed_data import load_seed_state

TABLES = {
    "buoys": "buoys",
    "work_orders": "work_orders",
    "reservations": "reservations",
    "inventory": "inventory_items",
    "telemetry": "telemetry_readings",
    "audit_events": "audit_events",
}
PRIMARY_KEYS = {
    "buoys": "id",
    "work_orders": "id",
    "reservations": "id",
    "inventory": "sku",
    "telemetry": "id",
    "audit_events": "id",
}


class MemoryRepository:
    mode = "memory"

    def __init__(self, state: dict | None = None):
        self.state = copy.deepcopy(state or load_seed_state())

    def health(self) -> dict:
        return {"mode": self.mode, "ok": True}

    def load_state(self) -> dict:
        return copy.deepcopy(self.state)

    def save_record(self, collection: str, record: dict) -> None:
        key = PRIMARY_KEYS[collection]
        rows = self.state.setdefault(collection, [])
        for index, row in enumerate(rows):
            if str(row.get(key)) == str(record.get(key)):
                rows[index] = copy.deepcopy(record)
                return
        rows.append(copy.deepcopy(record))

    def save_many(self, collection: str, records: list[dict]) -> None:
        for record in records:
            self.save_record(collection, record)


class PostgresRepository:
    mode = "postgres"

    def __init__(
        self,
        host: str,
        port: int = 5432,
        database: str = "buoyops",
        user: str = "buoyops",
        password: str = "buoyops",
    ):
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password

    def _connect(self):
        try:
            import pg8000.dbapi
        except ImportError as exc:
            raise InfrastructureError("pg8000 client package is unavailable") from exc
        try:
            return pg8000.dbapi.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                timeout=5,
            )
        except Exception as exc:
            raise InfrastructureError("postgres connection failed") from exc

    def health(self) -> dict:
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
            return {"mode": self.mode, "ok": bool(row and int(row[0]) == 1)}
        except Exception as exc:
            raise InfrastructureError("postgres health query failed") from exc
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def _ensure_seed(self, cursor, seed: dict) -> None:
        for collection in ("buoys", "inventory", "work_orders"):
            table = TABLES[collection]
            for record in seed.get(collection, []):
                cursor.execute(
                    f"INSERT INTO {table} (id, payload) VALUES (%s, %s::jsonb) "
                    "ON CONFLICT (id) DO NOTHING",
                    (str(record[PRIMARY_KEYS[collection]]), json.dumps(record, sort_keys=True)),
                )

    def load_state(self) -> dict:
        seed = load_seed_state()
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            self._ensure_seed(cursor, seed)
            connection.commit()
            state: dict[str, Any] = {
                "crews": copy.deepcopy(seed["crews"]),
                "buoys": [],
                "work_orders": [],
                "reservations": [],
                "inventory": [],
                "telemetry": [],
                "audit_events": [],
            }
            for collection, table in TABLES.items():
                cursor.execute(f"SELECT payload FROM {table} ORDER BY id")
                rows = []
                for (payload,) in cursor.fetchall():
                    rows.append(json.loads(payload) if isinstance(payload, str) else dict(payload))
                state[collection] = rows
            if not state["work_orders"]:
                state["work_orders"] = copy.deepcopy(seed["work_orders"])
            return state
        except InfrastructureError:
            raise
        except Exception as exc:
            connection.rollback()
            raise InfrastructureError("postgres load failed") from exc
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def save_record(self, collection: str, record: dict) -> None:
        table = TABLES[collection]
        key = PRIMARY_KEYS[collection]
        record_id = str(record.get(key) or record.get("id") or "")
        if collection == "telemetry" and not record_id:
            record = {**record, "id": f"{record['buoy_id']}:{record['recorded_at']}"}
            record_id = record["id"]
        if collection == "audit_events" and not record_id:
            record = {**record, "id": str(record.get("sequence", ""))}
            record_id = record["id"]
        connection = self._connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                f"INSERT INTO {table} (id, payload) VALUES (%s, %s::jsonb) "
                "ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload, updated_at = now()",
                (record_id, json.dumps(record, sort_keys=True)),
            )
            connection.commit()
        except Exception as exc:
            connection.rollback()
            raise InfrastructureError("postgres save failed") from exc
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def save_many(self, collection: str, records: list[dict]) -> None:
        for record in records:
            self.save_record(collection, record)


def repository_from_env() -> MemoryRepository | PostgresRepository:
    host = os.environ.get("PGHOST", "").strip()
    if not host:
        return MemoryRepository()
    return PostgresRepository(
        host=host,
        port=int(os.environ.get("PGPORT", "5432")),
        database=os.environ.get("PGDATABASE", "buoyops"),
        user=os.environ.get("PGUSER", "buoyops"),
        password=os.environ.get("PGPASSWORD", "buoyops"),
    )


class RepositoryGateway:
    def __init__(self, backend: MemoryRepository | PostgresRepository | None = None):
        self.backend = backend or repository_from_env()

    @property
    def mode(self) -> str:
        return self.backend.mode

    def health(self) -> dict:
        return self.backend.health()

    def load_state(self) -> dict:
        return self.backend.load_state()

    def save_record(self, collection: str, record: dict) -> None:
        self.backend.save_record(collection, record)

    def save_many(self, collection: str, records: list[dict]) -> None:
        self.backend.save_many(collection, records)


def repository_probe() -> dict:
    gateway = RepositoryGateway(MemoryRepository())
    state = gateway.load_state()
    return {"mode": gateway.mode, "buoys": len(state["buoys"]), "healthy": gateway.health()["ok"]}
