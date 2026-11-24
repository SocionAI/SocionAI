"""
Tests for Application Factory & OpenAPI Schema Generation.
"""

from starlette.testclient import TestClient

from app.core.config import settings


def test_openapi_schema(client: TestClient):
    """Verifies that OpenAPI documentation generates valid JSON specification."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert "openapi" in data
    assert data["info"]["title"] == settings.APP_NAME
    assert "/health" in data["paths"]
    assert "/health/live" in data["paths"]
    assert "/health/ready" in data["paths"]
    assert "/api/v1/health" in data["paths"]


def test_docs_endpoints(client: TestClient):
    """Verifies that Swagger UI and ReDoc endpoints load successfully."""
    swagger_res = client.get("/docs")
    assert swagger_res.status_code == 200
    assert "swagger-ui" in swagger_res.text.lower()

    redoc_res = client.get("/redoc")
    assert redoc_res.status_code == 200
    assert "redoc" in redoc_res.text.lower()
