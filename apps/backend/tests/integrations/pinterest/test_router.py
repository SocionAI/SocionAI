"""
Integration tests for Pinterest FastAPI router endpoints.
Uses fastapi_dependency_overrides to test HTTP status codes, envelopes, Idempotency-Key handling,
confirmed deletion guard, and explicit 422 unsupported operation endpoints.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import ValidationException
from app.main import app
from app.modules.integrations.pinterest.models import (
    PinterestBoard,
    PinterestPin,
    PinterestPinLifecycleStatus,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


class TestPinterestRouterEndpoints:
    def test_status_returns_200_envelope(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        payload = {
            "connected": True,
            "connections_count": 1,
            "accounts_count": 1,
            "active_mappings_count": 1,
            "boards_count": 2,
            "pins_count": 3,
            "published_pins_count": 2,
            "scheduled_pins_count": 1,
            "failed_pins_count": 0,
            "analytics_records_count": 5,
            "access_tier": "TRIAL",
            "continuous_refresh": True,
            "sandbox_mode": True,
        }
        with (
            fastapi_dependency_overrides(app, user=user, org=org),
            patch(
                "app.modules.integrations.pinterest.service.get_pinterest_status",
                new_callable=AsyncMock,
                return_value=payload,
            ),
        ):
            resp = client.get("/api/v1/integrations/pinterest/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["access_tier"] == "TRIAL"

    def test_oauth_authorize_returns_comma_separated_url(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        mock_auth = {
            "provider_key": "pinterest",
            "state": "state_pin_123",
            "authorization_url": "https://www.pinterest.com/oauth/?response_type=code&scope=boards%3Aread%2Cpins%3Awrite&state=state_pin_123",
            "flow_type": "OAUTH2_PKCE",
            "pkce_enabled": True,
            "expires_at": datetime.now(timezone.utc),
            "redirect_uri": "https://app.example.com/callback",
            "requested_scopes": ["boards:read", "pins:write"],
        }
        with (
            fastapi_dependency_overrides(app, user=user, org=org),
            patch(
                "app.modules.integrations.services.initiate_oauth_authorization",
                new_callable=AsyncMock,
                return_value=mock_auth,
            ),
        ):
            resp = client.post(
                "/api/v1/integrations/pinterest/oauth/authorize",
                json={"redirect_uri": "https://app.example.com/callback"},
            )
        assert resp.status_code == 200
        assert "state_pin_123" in resp.json()["data"]["authorization_url"]
        assert resp.json()["data"]["pkce_enabled"] is True

    def test_create_board_returns_201_with_idempotency_meta(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        board = PinterestBoard(
            id=uuid.uuid4(),
            organization_id=org.id,
            pinterest_account_db_id=uuid.uuid4(),
            board_id="pin_brd_99",
            name="Launch Board",
            privacy="PUBLIC",
            pin_count=0,
            follower_count=0,
            created_at=datetime.now(timezone.utc),
        )
        idem = str(uuid.uuid4())
        with (
            fastapi_dependency_overrides(app, user=user, org=org),
            patch(
                "app.modules.integrations.pinterest.service.create_pinterest_board",
                new_callable=AsyncMock,
                return_value=board,
            ),
        ):
            resp = client.post(
                "/api/v1/integrations/pinterest/boards",
                json={
                    "pinterest_account_db_id": str(board.pinterest_account_db_id),
                    "name": "Launch Board",
                    "privacy": "PUBLIC",
                },
                headers={"Idempotency-Key": idem},
            )
        assert resp.status_code == 201
        assert resp.json()["data"]["board_id"] == "pin_brd_99"
        assert resp.json()["meta"]["idempotency_key"] == idem

    def test_create_pin_returns_201_and_approve_transitions(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        now = datetime.now(timezone.utc)
        pin = PinterestPin(
            id=uuid.uuid4(),
            organization_id=org.id,
            pinterest_account_db_id=uuid.uuid4(),
            board_db_id=uuid.uuid4(),
            business_id=uuid.uuid4(),
            remote_board_id="pin_brd_1",
            title="Router Test Pin",
            media_source_type="image_url",
            media_url="https://example.com/a.jpg",
            carousel_items_json=[],
            lifecycle_status=PinterestPinLifecycleStatus.PENDING_APPROVAL.value,
            is_trial_restricted=True,
            pin_metrics_json={},
            retry_count=0,
            created_at=now,
            updated_at=now,
        )
        with (
            fastapi_dependency_overrides(app, user=user, org=org),
            patch(
                "app.modules.integrations.pinterest.service.create_pinterest_pin",
                new_callable=AsyncMock,
                return_value=pin,
            ),
        ):
            create_resp = client.post(
                "/api/v1/integrations/pinterest/pins",
                json={
                    "pinterest_account_db_id": str(pin.pinterest_account_db_id),
                    "board_db_id": str(pin.board_db_id),
                    "business_id": str(pin.business_id),
                    "media_source_type": "image_url",
                    "media_url": "https://example.com/a.jpg",
                    "title": "Router Test Pin",
                    "require_approval": True,
                },
                headers={"Idempotency-Key": "pin-idem-1"},
            )
        assert create_resp.status_code == 201
        assert create_resp.json()["data"]["lifecycle_status"] == "PENDING_APPROVAL"

        pin.lifecycle_status = PinterestPinLifecycleStatus.APPROVED.value
        with (
            fastapi_dependency_overrides(app, user=user, org=org),
            patch(
                "app.modules.integrations.pinterest.service.approve_pinterest_pin",
                new_callable=AsyncMock,
                return_value=pin,
            ),
        ):
            app_resp = client.post(f"/api/v1/integrations/pinterest/pins/{pin.id}/approve")
        assert app_resp.status_code == 200
        assert app_resp.json()["data"]["lifecycle_status"] == "APPROVED"

    def test_delete_published_pin_without_confirm_returns_422(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        pin_id = uuid.uuid4()
        with (
            fastapi_dependency_overrides(app, user=user, org=org, mock_db=create_mock_db_session()),
            patch(
                "app.modules.integrations.pinterest.service.delete_pinterest_pin",
                new_callable=AsyncMock,
                side_effect=ValidationException(
                    "Deleting a published Pinterest Pin requires explicit operator confirmation (confirm=true)."
                ),
            ),
        ):
            resp = client.delete(f"/api/v1/integrations/pinterest/pins/{pin_id}?confirm=false")
        assert resp.status_code == 422

    @pytest.mark.parametrize(
        "operation",
        [
            "comments",
            "messaging",
            "organic_webhooks",
            "native_scheduling",
            "native_board_analytics",
        ],
    )
    def test_unsupported_operations_return_422(self, client: TestClient, operation: str) -> None:
        resp = client.post(f"/api/v1/integrations/pinterest/unsupported/{operation}")
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "UNSUPPORTED_PROVIDER_OPERATION"
