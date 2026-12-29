"""Verification tests for Phase 2 security & auth hardening (ARCH-P1-001, 002, 004, P2-002)."""

from __future__ import annotations

import uuid
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from app.core.middleware import RateLimitMiddleware
from app.core.security import _create_jwt
from app.modules.identity.router import get_session_check_endpoint

REPO_ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.asyncio
async def test_p1_001_session_check_rejects_revoked_token_version() -> None:
    user_id = uuid.uuid4()
    stale_token = _create_jwt(
        user_id,
        timedelta(minutes=15),
        "access",
        extra_claims={"tv": 1},
    )
    user = SimpleNamespace(id=user_id, is_active=True, token_version=2)

    db = AsyncMock()
    res = MagicMock()
    res.scalar_one_or_none.return_value = user
    db.execute.return_value = res

    response = Response()
    out = await get_session_check_endpoint(
        response=response,
        db=db,
        access_token_cookie=stale_token,
        refresh_token_cookie=None,
    )
    assert out.data.authenticated is False


def test_p1_002_rate_limit_middleware_blocks_over_limit() -> None:
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, auth_limit_per_minute=2, api_limit_per_minute=3)

    @app.post("/api/v1/auth/login")
    async def _login() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/api/v1/health/live")
    async def _health() -> dict[str, bool]:
        return {"ok": True}

    counters: dict[str, int] = {}

    class FakeRedis:
        async def incr(self, key: str) -> int:
            counters[key] = counters.get(key, 0) + 1
            return counters[key]

        async def expire(self, key: str, ttl: int) -> bool:
            return True

    with patch("app.core.redis.get_redis_client", return_value=FakeRedis()):
        client = TestClient(app)
        assert client.post("/api/v1/auth/login").status_code == 200
        assert client.post("/api/v1/auth/login").status_code == 200
        r3 = client.post("/api/v1/auth/login")
        assert r3.status_code == 429
        assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in r3.headers
        # Health endpoints bypass rate limiter
        for _ in range(5):
            assert client.get("/api/v1/health/live").status_code == 200


def test_p1_002_rate_limit_middleware_falls_back_when_redis_unavailable() -> None:
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, auth_limit_per_minute=2, api_limit_per_minute=3)

    @app.post("/api/v1/auth/login")
    async def _login() -> dict[str, bool]:
        return {"ok": True}

    def _broken_redis():
        raise ConnectionError("Redis offline")

    with patch("app.core.redis.get_redis_client", side_effect=_broken_redis):
        client = TestClient(app)
        assert client.post("/api/v1/auth/login").status_code == 200
        assert client.post("/api/v1/auth/login").status_code == 200
        r3 = client.post("/api/v1/auth/login")
        assert r3.status_code == 429
        assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in r3.headers


def test_p1_004_nextjs_middleware_present_in_all_three_portals() -> None:
    for portal in ("admin-portal", "customer-portal", "partner-portal"):
        mw_path = REPO_ROOT / "apps" / portal / "src" / "middleware.ts"
        assert mw_path.is_file(), f"Missing {mw_path}"
        content = mw_path.read_text(encoding="utf-8")
        assert "access_token" in content
        assert "NextResponse.redirect" in content
