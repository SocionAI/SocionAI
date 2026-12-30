"""
Test Suite: Meta Data Deletion Callback (/api/v1/integrations/meta/data-deletion).
"""

import base64
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_meta_data_deletion_callback_and_status(client: TestClient) -> None:
    payload = (
        base64.urlsafe_b64encode(json.dumps({"user_id": "meta-user-42"}).encode("utf-8"))
        .decode("ascii")
        .rstrip("=")
    )
    sig = base64.urlsafe_b64encode(b"sandbox-sig").decode("ascii").rstrip("=")

    res = client.post(
        "/api/v1/integrations/meta/data-deletion",
        data={"signed_request": f"{sig}.{payload}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["confirmation_code"].startswith("del_")
    assert "/data-deletion?code=" in body["url"]

    status_res = client.get(f"/api/v1/integrations/meta/data-deletion/{body['confirmation_code']}")
    assert status_res.status_code == 200
    assert status_res.json()["data"]["status"] == "COMPLETED"
