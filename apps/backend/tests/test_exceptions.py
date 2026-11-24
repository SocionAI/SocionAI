"""
Tests for Centralized RFC 7807 Exception Handlers.
"""

from fastapi import APIRouter
from starlette.testclient import TestClient

from app.core.exceptions import (
    BasePlatformException,
    ResourceNotFoundException,
    ValidationException,
)
from app.main import app


def test_404_not_found_envelope(client: TestClient):
    """Verifies that 404 responses conform to the standard error envelope."""
    response = client.get("/non_existent_route")
    assert response.status_code == 404
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "HTTP_ERROR"
    assert "request_id" in data["error"]


def test_validation_error_envelope(client: TestClient):
    """Verifies that Pydantic input validation failures return 422 with RFC details."""
    response = client.post("/api/v1/jobs/sample", json={"job_name": ""})
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "REQUEST_VALIDATION_ERROR"
    assert "validation_errors" in data["error"]["details"]


def test_custom_platform_exceptions(client: TestClient):
    """Verifies custom platform domain exceptions return properly formatted envelopes."""
    test_router = APIRouter(prefix="/test/exceptions")

    @test_router.get("/not-found")
    async def raise_not_found():
        raise ResourceNotFoundException("Test post not found", details={"post_id": "123"})

    @test_router.get("/validation")
    async def raise_validation():
        raise ValidationException("Invalid business hours", details={"field": "hours"})

    @test_router.get("/platform")
    async def raise_platform():
        raise BasePlatformException(
            message="Channel API throttled",
            code="CHANNEL_THROTTLED",
            status_code=429,
            details={"retry_after": 60},
        )

    app.include_router(test_router)

    # Test ResourceNotFoundException
    r1 = client.get("/test/exceptions/not-found")
    assert r1.status_code == 404
    d1 = r1.json()
    assert d1["success"] is False
    assert d1["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert d1["error"]["message"] == "Test post not found"
    assert d1["error"]["details"]["post_id"] == "123"

    # Test ValidationException
    r2 = client.get("/test/exceptions/validation")
    assert r2.status_code == 422
    d2 = r2.json()
    assert d2["success"] is False
    assert d2["error"]["code"] == "VALIDATION_ERROR"
    assert d2["error"]["details"]["field"] == "hours"

    # Test BasePlatformException
    r3 = client.get("/test/exceptions/platform")
    assert r3.status_code == 429
    d3 = r3.json()
    assert d3["success"] is False
    assert d3["error"]["code"] == "CHANNEL_THROTTLED"
    assert d3["error"]["details"]["retry_after"] == 60
