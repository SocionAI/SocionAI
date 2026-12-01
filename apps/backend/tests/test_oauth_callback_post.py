"""Protected OAuth JSON callbacks retain authentication and strict request validation."""

from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_json_callback_requires_an_authenticated_session() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/integrations/oauth/callback/facebook",
        json={"state": "private_state_nonce_value", "code": "private_code"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 401


def test_json_callback_forwards_body_to_existing_authenticated_handler() -> None:
    user = create_mock_user()
    org = create_mock_organization()
    result = {
        "status": "connected",
        "connection": None,
        "provider_key": "facebook",
        "granted_scopes": [],
        "missing_recommended_scopes": [],
        "discovered_accounts_count": 0,
        "message": "Connected.",
    }
    with (
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="OWNER",
            delegated_permissions=[Permission.INTEGRATIONS_CONNECT.value],
            mock_db=create_mock_db_session(),
        ),
        patch(
            "app.modules.integrations.services.handle_oauth_callback",
            new=AsyncMock(return_value=result),
        ) as callback,
    ):
        client = TestClient(app)
        response = client.post(
            "/api/v1/integrations/oauth/callback/facebook",
            json={
                "state": "private_state_nonce_value",
                "code": "private_code",
                "redirect_uri": "http://localhost:3001/integrations/callback",
            },
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert response.status_code == 200
        assert response.request.url.query == b""
        assert "private_code" not in response.text
        callback.assert_awaited_once()
        assert callback.call_args.kwargs["state"] == "private_state_nonce_value"
        assert callback.call_args.kwargs["tenant_context"].user.id == user.id
        malformed = client.post(
            "/api/v1/integrations/oauth/callback/facebook",
            json={"state": 12345, "code": "private_code", "unexpected": "not-allowed"},
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert malformed.status_code == 422
        assert callback.await_count == 1
