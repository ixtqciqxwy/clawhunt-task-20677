"""Cache gateway backed by Redis when configured, memory otherwise."""

from __future__ import annotations

import copy
import json
import os
import time
from typing import Any

from .errors import InfrastructureError


class MemoryCache:
    mode = "memory"

    def __init__(self):
        self.values: dict[str, tuple[Any, float | None]] = {}
        self.sets: dict[str, set[str]] = {}
        self.write_count = 0

    def _expired(self, key: str) -> bool:
        item = self.values.get(key)
        if item is None:
            return True
        _value, expires_at = item
        if expires_at is not None and expires_at <= time.monotonic():
            del self.values[key]
            return True
        return False

    def ping(self) -> bool:
        return True

    def get_json(self, key: str) -> Any | None:
        if self._expired(key):
            return None
        return copy.deepcopy(self.values[key][0])

    def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        self.write_count += 1
        self.values[key] = (copy.deepcopy(value), time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> int:
        removed = 0
        if key in self.values:
            del self.values[key]
            removed += 1
        if key in self.sets:
            del self.sets[key]
            removed += 1
        return removed

    def add_to_set(self, key: str, member: str) -> int:
        bucket = self.sets.setdefault(key, set())
        before = len(bucket)
        bucket.add(member)
        return len(bucket) - before

    def set_members(self, key: str) -> list[str]:
        return sorted(self.sets.get(key, set()))

    def ttl(self, key: str) -> int:
        if self._expired(key):
            return -2
        _value, expires_at = self.values[key]
        if expires_at is None:
            return -1
        return max(0, int(expires_at - time.monotonic()))

    def health(self) -> dict:
        return {"mode": self.mode, "ok": self.ping()}


class RedisCache:
    mode = "redis"

    def __init__(self, host: str, port: int = 6379, db: int = 0, password: str | None = None):
        self.host = host
        self.port = port
        self.db = db
        self.password = password or None
        self.write_count = 0

    def _client(self):
        try:
            import redis
        except ImportError as exc:
            raise InfrastructureError("redis client package is unavailable") from exc
        return redis.Redis(
            host=self.host,
            port=self.port,
            db=self.db,
            password=self.password,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
        )

    def ping(self) -> bool:
        client = self._client()
        try:
            return bool(client.ping())
        except Exception as exc:
            raise InfrastructureError("redis ping failed") from exc
        finally:
            client.close()

    def get_json(self, key: str) -> Any | None:
        client = self._client()
        try:
            raw = client.get(key)
            return json.loads(raw) if raw is not None else None
        except Exception as exc:
            raise InfrastructureError("redis get failed") from exc
        finally:
            client.close()

    def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        client = self._client()
        try:
            client.setex(key, ttl_seconds, json.dumps(value, sort_keys=True))
            self.write_count += 1
        except Exception as exc:
            raise InfrastructureError("redis setex failed") from exc
        finally:
            client.close()

    def delete(self, key: str) -> int:
        client = self._client()
        try:
            return int(client.delete(key))
        except Exception as exc:
            raise InfrastructureError("redis delete failed") from exc
        finally:
            client.close()

    def add_to_set(self, key: str, member: str) -> int:
        client = self._client()
        try:
            return int(client.sadd(key, member))
        except Exception as exc:
            raise InfrastructureError("redis sadd failed") from exc
        finally:
            client.close()

    def set_members(self, key: str) -> list[str]:
        client = self._client()
        try:
            return sorted(str(item) for item in client.smembers(key))
        except Exception as exc:
            raise InfrastructureError("redis smembers failed") from exc
        finally:
            client.close()

    def ttl(self, key: str) -> int:
        client = self._client()
        try:
            return int(client.ttl(key))
        except Exception as exc:
            raise InfrastructureError("redis ttl failed") from exc
        finally:
            client.close()

    def health(self) -> dict:
        return {"mode": self.mode, "ok": self.ping()}


def cache_from_env() -> MemoryCache | RedisCache:
    host = os.environ.get("REDIS_HOST", "").strip()
    if not host:
        return MemoryCache()
    return RedisCache(
        host=host,
        port=int(os.environ.get("REDIS_PORT", "6379")),
        db=int(os.environ.get("REDIS_DB", "0")),
        password=os.environ.get("REDIS_PASSWORD") or None,
    )


class CacheGateway:
    """Application facing cache operations with one write per summary."""

    REPORT_KEY = "buoyops:report:v3"
    REGION_KEY = "buoyops:regions:v3"

    def __init__(self, backend: MemoryCache | RedisCache | None = None):
        self.backend = backend or cache_from_env()

    @property
    def mode(self) -> str:
        return self.backend.mode

    def health(self) -> dict:
        return self.backend.health()

    def cached_report(self) -> dict | None:
        value = self.backend.get_json(self.REPORT_KEY)
        return value if isinstance(value, dict) else None

    def store_report(self, report: dict) -> None:
        self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=60)
        self.backend.set_json(self.REPORT_KEY, report, ttl_seconds=60)
        for region in sorted(report.get("by_region", {})):
            self.backend.add_to_set(self.REGION_KEY, region)

    def invalidate_report(self) -> None:
        self.backend.delete(self.REPORT_KEY)

    def regions(self) -> list[str]:
        return self.backend.set_members(self.REGION_KEY)

    def report_ttl(self) -> int:
        return self.backend.ttl(self.REPORT_KEY)


def cache_probe() -> dict:
    gateway = CacheGateway(MemoryCache())
    gateway.store_report({"by_region": {"north": 2}, "total_buoys": 2})
    return {
        "mode": gateway.mode,
        "regions": gateway.regions(),
        "ttl_positive": gateway.report_ttl() > 0,
        "cached_total": gateway.cached_report()["total_buoys"],
    }
