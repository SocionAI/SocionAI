"""
Test Suite: OAuth 2.0 + PKCE Flows, State/CSRF/Replay Defenses, Callback Exchange,
Refresh Rotation, Revocation, Health Monitoring & Connection Lifecycle.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.entitlements import EntitlementDecision
from app.main import app
from app.modules.integrations.models import ConnectionLifecycleStatus, OAuthSessionStatus
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_credential,
    create_mock_external_account,
    create_mock_oauth_config,
    create_mock_oauth_session,
    create_mock_provider,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_oauth_authorize_initiation_and_invalid_redirect_uri(client: TestClient) -> None:
    """Verifies PKCE S256 initiation succeeds on allow-listed URIs and blocks arbitrary redirects."""
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("google_business_profile")
    oauth_cfg = create_mock_oauth_config(provider.id, "google_business_profile")

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalars=[oauth_cfg]),  # _resolve_oauth_config
        create_mock_result(scalar=org),  # SELECT Organization FOR UPDATE
        create_mock_result(scalar=0),  # active connection count
        create_mock_result(scalar=0),  # active category count
        create_mock_result(scalar=provider),  # 2nd request invalid redirect_uri
    ]

    with (
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="OWNER",
            delegated_permissions=[Permission.INTEGRATIONS_CONNECT.value],
            mock_db=mock_db,
        ),
    ):
        from unittest.mock import AsyncMock, patch

        allowed_dec = EntitlementDecision(
            is_allowed=True,
            code="ALLOWED_WITHIN_QUOTA",
            message="Allowed",
            feature_key="integration.connections.max",
            allowance=10,
            consumed=0,
            remaining=9,
        )
        with patch(
            "app.modules.integrations.services.check_entitlement",
            new=AsyncMock(return_value=allowed_dec),
        ):
            ok_resp = client.post(
                "/api/v1/integrations/providers/google_business_profile/authorize",
                json={"redirect_uri": "http://localhost:3001/integrations/callback"},
            )
            assert ok_resp.status_code == 201
            data = ok_resp.json()["data"]
            assert data["pkce_enabled"] is True
            assert data["state"]
            parsed = urlparse(data["authorization_url"])
            qs = parse_qs(parsed.query)
            assert qs["code_challenge_method"] == ["S256"]
            assert qs["state"] == [data["state"]]
            assert "nonce" in qs

            # Arbitrary untrusted callback URL must be rejected
            bad_resp = client.post(
                "/api/v1/integrations/providers/google_business_profile/authorize",
                json={"redirect_uri": "https://evil-phishing.example.com/steal"},
            )
            assert bad_resp.status_code == 400
            assert bad_resp.json()["error"]["code"] == "INVALID_REDIRECT_URI"


def test_oauth_callback_invalid_replayed_expired_and_cancelled_states(
    client: TestClient,
) -> None:
    """Verifies CSRF invalid state, replay rejection, expired state, and user cancellation."""
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("facebook")

    replayed_sess = create_mock_oauth_session(
        organization_id=org.id,
        provider_id=provider.id,
        user_id=user.id,
        raw_state="replayed_state_value_123456",
        status=OAuthSessionStatus.CONSUMED.value,
    )
    expired_sess = create_mock_oauth_session(
        organization_id=org.id,
        provider_id=provider.id,
        user_id=user.id,
        raw_state="expired_state_value_123456",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
    )
    cancel_sess = create_mock_oauth_session(
        organization_id=org.id,
        provider_id=provider.id,
        user_id=user.id,
        raw_state="cancel_state_value_123456",
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=provider),  # 1. unknown state
        create_mock_result(scalar=None),
        create_mock_result(scalar=provider),  # 2. replayed state
        create_mock_result(scalar=replayed_sess),
        create_mock_result(scalar=provider),  # 3. expired state
        create_mock_result(scalar=expired_sess),
        create_mock_result(scalar=provider),  # 4. user cancelled
        create_mock_result(scalar=cancel_sess),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.INTEGRATIONS_CONNECT.value],
        mock_db=mock_db,
    ):
        r1 = client.get(
            "/api/v1/integrations/oauth/callback/facebook",
            params={"state": "unknown_nonexistent_state", "code": "abc"},
        )
        assert r1.status_code == 400
        assert r1.json()["error"]["code"] == "INVALID_OAUTH_STATE"

        r2 = client.get(
            "/api/v1/integrations/oauth/callback/facebook",
            params={"state": "replayed_state_value_123456", "code": "abc"},
        )
        assert r2.status_code == 400
        assert r2.json()["error"]["code"] == "REPLAYED_OAUTH_STATE"

        r3 = client.get(
            "/api/v1/integrations/oauth/callback/facebook",
            params={"state": "expired_state_value_123456", "code": "abc"},
        )
        assert r3.status_code == 400
        assert r3.json()["error"]["code"] == "EXPIRED_OAUTH_STATE"
        assert expired_sess.status == OAuthSessionStatus.EXPIRED.value

        r4 = client.get(
            "/api/v1/integrations/oauth/callback/facebook",
            params={"state": "cancel_state_value_123456", "error": "access_denied"},
        )
        assert r4.status_code == 400
        assert r4.json()["error"]["code"] == "OAUTH_AUTHORIZATION_CANCELLED"
        assert cancel_sess.status == OAuthSessionStatus.CANCELLED.value


def test_oauth_callback_exchange_success_and_failure_never_exposes_tokens(
    client: TestClient,
) -> None:
    """Verifies callback token exchange creates encrypted connection without leaking tokens."""
    from unittest.mock import AsyncMock, patch

    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("facebook")
    oauth_cfg = create_mock_oauth_config(provider.id, "facebook")

    ok_sess = create_mock_oauth_session(
        organization_id=org.id,
        provider_id=provider.id,
        user_id=user.id,
        raw_state="valid_state_token_value_123",
        code_verifier="pkce_verifier_secret_value_abc",
    )
    fail_sess = create_mock_oauth_session(
        organization_id=org.id,
        provider_id=provider.id,
        user_id=user.id,
        raw_state="failing_exchange_state_1234",
    )
    created_conn = create_mock_connection(organization_id=org.id, provider=provider)
    mock_acct = create_mock_external_account(
        organization_id=org.id, connection_id=created_conn.id, provider_id=provider.id
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # Failed token exchange
        create_mock_result(scalar=provider),
        create_mock_result(scalar=fail_sess),
        create_mock_result(scalars=[oauth_cfg]),
        # Successful token exchange
        create_mock_result(scalar=provider),
        create_mock_result(scalar=ok_sess),
        create_mock_result(scalars=[oauth_cfg]),
        create_mock_result(scalar=org),  # SELECT Organization FOR UPDATE
        create_mock_result(scalar=0),  # active connection count
        create_mock_result(scalar=None),  # store_credentials check existing
        create_mock_result(scalars=[]),  # existing granted scopes
        create_mock_result(scalars=[]),  # existing discovered accounts
        create_mock_result(scalar=None),  # webhook routing index lookup
        create_mock_result(scalar=created_conn),  # final get_connection
        # get_connection_accounts after commit check
        create_mock_result(scalar=created_conn),
        create_mock_result(scalars=[mock_acct]),
    ]

    allowed_dec = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Allowed",
        feature_key="integration.connections.max",
        allowance=10,
        consumed=0,
        remaining=9,
    )

    with (
        patch(
            "app.modules.integrations.services.check_entitlement",
            new=AsyncMock(return_value=allowed_dec),
        ),
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="OWNER",
            delegated_permissions=[
                Permission.INTEGRATIONS_CONNECT.value,
                Permission.INTEGRATIONS_VIEW.value,
            ],
            mock_db=mock_db,
        ),
    ):
        fail_resp = client.get(
            "/api/v1/integrations/oauth/callback/facebook",
            params={"state": "failing_exchange_state_1234", "code": "trigger_exchange_error"},
        )
        assert fail_resp.status_code == 400
        assert fail_resp.json()["error"]["code"] == "OAUTH_TOKEN_EXCHANGE_FAILED"
        assert fail_sess.status == OAuthSessionStatus.FAILED.value

        ok_resp = client.get(
            "/api/v1/integrations/oauth/callback/facebook",
            params={"state": "valid_state_token_value_123", "code": "good_auth_code_999"},
        )
        assert ok_resp.status_code == 200
        raw_text = ok_resp.text
        assert "mock_access_" not in raw_text
        assert "mock_refresh_" not in raw_text
        payload = ok_resp.json()["data"]
        assert payload["status"] == "connected"
        assert payload["provider_key"] == "facebook"
        assert payload["discovered_accounts_count"] == 1
        assert ok_sess.status == OAuthSessionStatus.CONSUMED.value


def test_connection_refresh_rotation_failure_disconnect_and_health_check(
    client: TestClient,
) -> None:
    """
    Tests token refresh rotation, refresh failure -> REAUTHORIZATION_REQUIRED,
    failed health check keeping connection intact, and clean disconnect + revocation.
    """
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("facebook")
    oauth_cfg = create_mock_oauth_config(provider.id, "facebook")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    cred_valid = create_mock_credential(
        organization_id=org.id,
        connection_id=conn.id,
        access_token="expired_access_token",
        refresh_token="valid_refresh_token_123",
        token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    cred_broken_refresh = create_mock_credential(
        organization_id=org.id,
        connection_id=conn.id,
        access_token="revoked_access_token",
        refresh_token="trigger_refresh_error_revoked",
        token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=10),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # 1. Health check triggers automatic refresh on expired token
        create_mock_result(scalar=conn),  # get_connection
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalar=cred_valid),  # retrieve_credentials
        create_mock_result(scalars=[oauth_cfg]),  # _resolve_oauth_config
        create_mock_result(scalar=cred_valid),  # refresh retrieve
        create_mock_result(scalar=cred_valid),  # store_credentials
        create_mock_result(scalar=cred_valid),  # re-retrieve post-refresh
        # 2. Failed refresh marks REAUTHORIZATION_REQUIRED and does NOT delete connection
        create_mock_result(scalar=conn),  # get_connection
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalar=cred_broken_refresh),  # retrieve
        create_mock_result(scalars=[oauth_cfg]),  # oauth_cfg
        create_mock_result(scalar=cred_broken_refresh),  # refresh retrieve
        # 3. Disconnect revokes token & preserves record
        create_mock_result(scalar=conn),  # disconnect get_connection
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalars=[oauth_cfg]),  # oauth_cfg
        create_mock_result(scalar=cred_valid),  # revoke lookup
        create_mock_result(scalars=[]),  # active mappings
        create_mock_result(scalars=[]),  # active webhook subs
        create_mock_result(scalar=conn),  # final get_connection
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[
            Permission.INTEGRATIONS_VIEW.value,
            Permission.INTEGRATIONS_CONNECT.value,
            Permission.INTEGRATIONS_MANAGE.value,
        ],
        mock_db=mock_db,
    ):
        hc_ok = client.post(f"/api/v1/integrations/connections/{conn.id}/health-check")
        assert hc_ok.status_code == 200
        assert hc_ok.json()["data"]["healthy"] is True
        assert hc_ok.json()["data"]["auto_refreshed"] is True
        assert "mock_rotated_access" not in hc_ok.text

        # Second check with broken refresh token
        conn.token_expires_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        hc_fail = client.post(f"/api/v1/integrations/connections/{conn.id}/health-check")
        assert hc_fail.status_code == 200
        assert hc_fail.json()["data"]["healthy"] is False
        assert (
            hc_fail.json()["data"]["status"]
            == ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        )
        assert conn.is_deleted is False  # Failed request MUST NEVER delete connection

        disc = client.post(
            f"/api/v1/integrations/connections/{conn.id}/disconnect",
            json={"revoke_upstream_token": True, "reason": "Switching page"},
        )
        assert disc.status_code == 200
        assert disc.json()["data"]["status"] == ConnectionLifecycleStatus.DISCONNECTED.value
        assert conn.disconnected_at is not None
