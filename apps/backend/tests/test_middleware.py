"""
Tests for Correlation ID & Request Timing Middleware.
"""

import uuid

from starlette.testclient import TestClient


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
