"""
Tests for Correlation ID, Request Timing & Security Middleware.
"""

import uuid

from fastapi import FastAPI
from starlette.testclient import TestClient

from app.core.middleware import RequestSizeLimitMiddleware


def test_correlation_id_generation(client: TestClient):
    """Verifies that requests without X-Request-ID receive a generated UUID."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert "X-Response-Time-MS" in response.headers
    # Validate UUID format
    req_id = response.headers["X-Request-ID"]
    assert uuid.UUID(req_id)


def test_correlation_id_propagation(client: TestClient):
    """Verifies that an incoming X-Request-ID header is preserved."""
    custom_id = "test-custom-request-id-12345"
    response = client.get("/health/live", headers={"X-Request-ID": custom_id})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == custom_id


def test_request_size_limit_under_threshold():
    """Verifies that normal-sized requests pass through without 413."""
    test_app = FastAPI()
    test_app.add_middleware(RequestSizeLimitMiddleware, max_bytes=100)

    @test_app.post("/test-size")
    async def handle_post(body: dict):
        return {"success": True}

    client = TestClient(test_app)
    response = client.post("/test-size", json={"key": "small"})
    assert response.status_code == 200
    assert response.json() == {"success": True}


def test_request_size_limit_exceeded_returns_413():
    """Verifies that payloads exceeding MAX_REQUEST_SIZE_BYTES return HTTP 413 in RFC 7807 envelope."""
    test_app = FastAPI()
    test_app.add_middleware(RequestSizeLimitMiddleware, max_bytes=50)

    @test_app.post("/test-limit")
    async def handle_post(body: dict):
        return {"success": True}

    client = TestClient(test_app)
    # 100 bytes payload exceeds 50 bytes limit
    payload = {"data": "x" * 100}
    response = client.post("/test-limit", json=payload)
    assert response.status_code == 413
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "PAYLOAD_TOO_LARGE"
    assert "maximum allowed size" in data["error"]["message"]
    assert data["error"]["details"]["max_bytes"] == 50
