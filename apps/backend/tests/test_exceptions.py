"""
Tests for Centralized RFC 7807 Exception Handlers.
"""

from starlette.testclient import TestClient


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
