"""
Tests for Sample Background Jobs & Celery Integration.
"""

from unittest.mock import MagicMock, patch

from starlette.testclient import TestClient

from app.modules.sample_jobs.tasks import execute_sample_job


def test_execute_sample_job_direct():
    """Direct execution of the Celery task function."""
    result = execute_sample_job("test-job-id", "test_job", {"key": "value"})
    assert result["job_id"] == "test-job-id"
    assert result["status"] == "COMPLETED"
    assert "key" in result["processed_keys"]


@patch("app.modules.sample_jobs.tasks.execute_sample_job.apply_async")
def test_submit_sample_job_api(mock_apply, client: TestClient):
    """Verifies job submission via API endpoint."""
    mock_apply.return_value = MagicMock(id="mock-task-id")
    response = client.post(
        "/api/v1/jobs/sample",
        json={"job_name": "test_verification", "payload_data": {"test": 123}},
    )
    assert response.status_code == 202
    data = response.json()
    assert data["success"] is True
    assert data["data"]["status"] == "PENDING"
    assert "job_id" in data["data"]
    assert mock_apply.called
