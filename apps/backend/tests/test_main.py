"""
Tests for Application Factory, Lifecycle & OpenAPI Schema Generation.
"""

import warnings
from unittest.mock import AsyncMock, patch

import pytest
from pydantic.json_schema import PydanticJsonSchemaWarning
from starlette.testclient import TestClient

from app.core.config import settings
from app.main import app, lifespan


def test_openapi_schema(client: TestClient):
    """Verifies that OpenAPI documentation generates valid JSON specification without warnings."""
    app.openapi_schema = None
    with warnings.catch_warnings():
        warnings.simplefilter("error", PydanticJsonSchemaWarning)
        response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert "openapi" in data
    assert data["info"]["title"] == settings.APP_NAME
    assert "/health" in data["paths"]
    assert "/health/live" in data["paths"]
    assert "/health/ready" in data["paths"]
    assert "/api/v1/health" in data["paths"]
    assert "/api/v1/jobs/sample" in data["paths"]


def test_docs_endpoints(client: TestClient):
    """Verifies that Swagger UI and ReDoc endpoints load successfully."""
    swagger_res = client.get("/docs")
    assert swagger_res.status_code == 200
    assert "swagger-ui" in swagger_res.text.lower()

    redoc_res = client.get("/redoc")
    assert redoc_res.status_code == 200
    assert "redoc" in redoc_res.text.lower()


@pytest.mark.asyncio
async def test_application_lifespan():
    """Verifies that lifespan context manager initializes and performs clean shutdown."""
    with (
        patch("app.main.close_redis_pool", new_callable=AsyncMock) as mock_close_redis,
        patch(
            "app.main.assert_application_database_role", new_callable=AsyncMock
        ) as mock_role_check,
    ):
        async with lifespan(app):
            pass
        mock_close_redis.assert_awaited_once()
        mock_role_check.assert_awaited_once()


def test_cors_options_preflight(client: TestClient):
    """Verifies CORS pre-flight OPTIONS request returns correct headers."""
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
