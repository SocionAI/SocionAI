"""
Tests for Health, Liveness, and Readiness Endpoints.
"""

from unittest.mock import AsyncMock, patch

from starlette.testclient import TestClient


def test_liveness_probe(client: TestClient):
    """Liveness probe must return status: live with 200 OK."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "live"}


@patch("app.modules.health.services.check_database_health", new_callable=AsyncMock)
@patch("app.modules.health.services.check_redis_health", new_callable=AsyncMock)
def test_readiness_probe_all_healthy(mock_redis, mock_db, client: TestClient):
    """Readiness probe returns 200 when both DB and Redis are responsive."""
    mock_db.return_value = (True, "PostgreSQL 16 connection responsive")
    mock_redis.return_value = (True, "Redis 7.2 responsive")

    response = client.get("/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["dependencies"]["database"]["healthy"] is True
    assert data["dependencies"]["redis"]["healthy"] is True


@patch("app.modules.health.services.check_database_health", new_callable=AsyncMock)
@patch("app.modules.health.services.check_redis_health", new_callable=AsyncMock)
def test_readiness_probe_db_unhealthy(mock_redis, mock_db, client: TestClient):
    """Readiness probe returns 503 when database is unresponsive."""
    mock_db.return_value = (False, "Connection refused")
    mock_redis.return_value = (True, "Redis 7.2 responsive")

    response = client.get("/health/ready")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "not_ready"
    assert data["dependencies"]["database"]["healthy"] is False


def test_versioned_health_endpoint(client: TestClient):
    """Versioned endpoint /api/v1/health returns aggregate health."""
    response = client.get("/api/v1/health")
    # Response code is 200 or 503 depending on whether actual DB is up
    assert response.status_code in [200, 503]
    assert "dependencies" in response.json()
