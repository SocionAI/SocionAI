"""
Opaque Server-Side Auth Challenge Store for Mandatory Login & Registration OTP.

Security Guarantees:
- Opaque CSPRNG challenge_token (32 bytes); only its SHA-256 hash is used as Redis key.
- Zero JWT access_token or refresh_token cookie is issued until ALL required OTP channels succeed.
- Single-use consumption prevents replay attacks and OTP bypass via direct API or deep links.
- Production/QA/staging strictly require Redis; local TTL fallback exists only for dev/testing/sandbox.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import time
import uuid
from typing import Any

from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.core.redis import get_redis_client

_LOCAL_AUTH_CHALLENGES: dict[str, tuple[float, dict[str, Any]]] = {}

REGISTER_CHALLENGE_TTL_SECONDS = 600
LOGIN_CHALLENGE_TTL_SECONDS = 300


def _is_non_prod() -> bool:
    return get_settings().ENVIRONMENT in ("development", "testing", "sandbox")


def _challenge_key(raw_token: str) -> str:
    digest = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
    return f"auth:challenge:{digest}"


def _prune_local(now: float) -> None:
    expired = [k for k, (exp, _) in _LOCAL_AUTH_CHALLENGES.items() if exp <= now]
    for k in expired:
        _LOCAL_AUTH_CHALLENGES.pop(k, None)


async def _store_set(key: str, data: dict[str, Any], ttl: int) -> None:
    raw = json.dumps(data)
    try:
        redis = get_redis_client()
        await redis.set(key, raw, ex=ttl)
        return
    except Exception:
        if not _is_non_prod():
            raise BasePlatformException(
                message="Authentication challenge store unavailable.",
                code="AUTH_CHALLENGE_UNAVAILABLE",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from None
    now = time.time()
    _prune_local(now)
    _LOCAL_AUTH_CHALLENGES[key] = (now + ttl, dict(data))


async def _store_get(key: str) -> dict[str, Any] | None:
    try:
        redis = get_redis_client()
        raw = await redis.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception:
        if not _is_non_prod():
            raise BasePlatformException(
                message="Authentication challenge store unavailable.",
                code="AUTH_CHALLENGE_UNAVAILABLE",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from None
    now = time.time()
    _prune_local(now)
    item = _LOCAL_AUTH_CHALLENGES.get(key)
    if not item:
        return None
    exp, data = item
    if exp <= now:
        _LOCAL_AUTH_CHALLENGES.pop(key, None)
        return None
    return dict(data)


async def _store_delete(key: str) -> None:
    try:
        redis = get_redis_client()
        await redis.delete(key)
    except Exception:
        if not _is_non_prod():
            raise BasePlatformException(
                message="Authentication challenge store unavailable.",
                code="AUTH_CHALLENGE_UNAVAILABLE",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from None
    _LOCAL_AUTH_CHALLENGES.pop(key, None)


async def create_auth_challenge(
    *,
    user_id: uuid.UUID,
    purpose: str,
    required_channels: list[str],
    email_verified: bool = False,
    mobile_verified: bool = False,
    ttl_seconds: int | None = None,
) -> tuple[str, dict[str, Any]]:
    ttl = ttl_seconds or (
        REGISTER_CHALLENGE_TTL_SECONDS if purpose == "REGISTER" else LOGIN_CHALLENGE_TTL_SECONDS
    )
    raw_token = secrets.token_urlsafe(32)
    exp = int(time.time()) + ttl
    state: dict[str, Any] = {
        "user_id": str(user_id),
        "purpose": purpose,
        "required_channels": list(required_channels),
        "email_verified": bool(email_verified),
        "mobile_verified": bool(mobile_verified),
        "exp": exp,
        "created_at": int(time.time()),
    }
    await _store_set(_challenge_key(raw_token), state, ttl=ttl)
    return raw_token, state


async def get_auth_challenge(raw_token: str) -> dict[str, Any]:
    if not raw_token or len(raw_token.strip()) < 16:
        raise BasePlatformException(
            message="Invalid or missing authentication challenge.",
            code="AUTH_CHALLENGE_INVALID",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    key = _challenge_key(raw_token)
    state = await _store_get(key)
    if not state:
        raise BasePlatformException(
            message="Authentication session expired or already completed. Please sign in again.",
            code="AUTH_CHALLENGE_EXPIRED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if int(state.get("exp") or 0) < int(time.time()):
        await _store_delete(key)
        raise BasePlatformException(
            message="Authentication session expired. Please sign in again.",
            code="AUTH_CHALLENGE_EXPIRED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return state


async def update_auth_challenge(raw_token: str, state: dict[str, Any]) -> None:
    remaining = max(1, int(state.get("exp") or 0) - int(time.time()))
    await _store_set(_challenge_key(raw_token), state, ttl=remaining)


async def consume_auth_challenge(raw_token: str) -> None:
    await _store_delete(_challenge_key(raw_token))


def is_challenge_complete(state: dict[str, Any]) -> bool:
    required = list(state.get("required_channels") or [])
    if not required:
        return False
    for ch in required:
        if ch == "email" and not state.get("email_verified"):
            return False
        if ch == "mobile" and not state.get("mobile_verified"):
            return False
    return True
