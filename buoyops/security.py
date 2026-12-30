"""Hashing, redaction and canonical fingerprint helpers."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

SENSITIVE_KEYS = {"password", "token", "secret", "api_key", "authorization", "cookie"}


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def fingerprint(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def etag_for(value: Any) -> str:
    return '"' + fingerprint(value)[:32] + '"'


def hash_token(token: str, salt: str = "buoyops") -> str:
    return hashlib.sha256(f"{salt}:{token}".encode("utf-8")).hexdigest()


def tokens_match(left: str, right: str) -> bool:
    return hmac.compare_digest(str(left), str(right))


def redact_mapping(value: Any) -> Any:
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if str(key).lower() in SENSITIVE_KEYS:
                result[key] = "[redacted]"
            else:
                result[key] = redact_mapping(item)
        return result
    if isinstance(value, list):
        return [redact_mapping(item) for item in value]
    return value


def signed_summary(value: dict, secret: str) -> dict:
    body = redact_mapping(value)
    signature = hmac.new(secret.encode("utf-8"), canonical_json(body).encode("utf-8"), hashlib.sha256)
    return {"body": body, "signature": signature.hexdigest()}


def security_probe() -> dict:
    sample = {"buoy_id": "BY-1", "token": "sample-value"}
    return {
        "fingerprint": fingerprint(sample)[:16],
        "etag": etag_for(sample),
        "redacted": redact_mapping(sample),
        "tokens_match": tokens_match("alpha", "alpha"),
    }
