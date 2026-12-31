"""Verify CORS preflight bypasses rate limiting and 429 responses retain CORS headers."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.core.middleware import RateLimitMiddleware


def test_options_preflight_is_exempt_and_429_includes_cors_header() -> None:
    app = FastAPI()

    @app.post("/api/v1/auth/refresh")
    async def refresh() -> dict[str, bool]:
        return {"ok": True}

    # Match production LIFO order: RateLimit inside CORSMiddleware (CORS outermost)
    app.add_middleware(RateLimitMiddleware, auth_limit_per_minute=1, api_limit_per_minute=1)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3002"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    client = TestClient(app)
    for _ in range(4):
        opt = client.options(
            "/api/v1/auth/refresh",
            headers={
                "Origin": "http://localhost:3002",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert opt.status_code == 200
        assert opt.headers.get("access-control-allow-origin") == "http://localhost:3002"

    statuses = []
    for _ in range(3):
        resp = client.post("/api/v1/auth/refresh", headers={"Origin": "http://localhost:3002"})
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:3002"
        statuses.append(resp.status_code)
    assert 429 in statuses

    # Preflight must still succeed with 200 + CORS headers even while POST is rate-limited
    opt_after = client.options(
        "/api/v1/auth/refresh",
        headers={
            "Origin": "http://localhost:3002",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert opt_after.status_code == 200
    assert opt_after.headers.get("access-control-allow-origin") == "http://localhost:3002"
