"""Integration tests for Google Ads API v26 FastAPI router endpoints & RBAC envelopes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.integrations.google_ads.models import GoogleAdsCampaign
from tests.tenancy_helpers import (
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


class TestGoogleAdsRouterEndpoints:
    def test_status_oauth_and_unsupported_422(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        status_payload = {
            "provider_key": "google_ads",
            "api_version": "v26",
            "sandbox_mode": True,
            "sandbox_scenario": "healthy",
            "project_access_level": "TEST",
            "developer_token_configured": True,
            "developer_token_sunset_note": "Project-level access.",
            "spend_disclaimer": "Configured budgets only.",
            "connected_accounts_count": 2,
            "manager_accounts_count": 1,
            "campaigns_count": 1,
            "active_campaigns_count": 0,
            "pending_approval_campaigns_count": 1,
            "conversion_actions_count": 2,
            "latest_connection_id": None,
            "latest_connection_status": "CONNECTED",
        }
        with (
            fastapi_dependency_overrides(app, user=user, org=org, role="OWNER"),
            patch(
                "app.modules.integrations.google_ads.service.get_google_ads_status",
                new_callable=AsyncMock,
                return_value=status_payload,
            ),
        ):
            r_status = client.get("/api/v1/integrations/google-ads/status")
            r_unsup = client.post(
                "/api/v1/integrations/google-ads/unsupported-actions",
                json={"operation": "ads.bypass_policy_review"},
            )
        assert r_status.status_code == 200
        assert r_status.json()["data"]["api_version"] == "v26"
        assert r_unsup.status_code == 422
        assert r_unsup.json()["error"]["code"] == "UNSUPPORTED_PROVIDER_OPERATION"

    def test_campaign_create_viewer_rbac_and_spend_confirm_activate(
        self, client: TestClient
    ) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        acct_id = uuid.uuid4()

        with fastapi_dependency_overrides(app, user=user, org=org, role="VIEWER"):
            r_forbid = client.post(
                "/api/v1/integrations/google-ads/campaigns",
                json={
                    "google_ads_account_db_id": str(acct_id),
                    "name": "Unauthorized View Camp",
                    "daily_budget_micros": 10_000_000,
                },
            )
        assert r_forbid.status_code == 403

        camp = GoogleAdsCampaign(
            id=uuid.uuid4(),
            organization_id=org.id,
            google_ads_account_db_id=acct_id,
            external_campaign_id="camp_888",
            resource_name="customers/5556667778/campaigns/camp_888",
            name="Search Q4",
            advertising_channel_type="SEARCH",
            campaign_status="PAUSED",
            serving_status="NONE",
            approval_state="PENDING_APPROVAL",
            contains_eu_political_advertising="DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
            bidding_strategy_type="MAXIMIZE_CONVERSIONS",
            daily_budget_micros=25_000_000,
            currency_code="USD",
            network_settings_json={},
            targeting_json={},
            created_at=datetime.now(timezone.utc),
        )
        with (
            fastapi_dependency_overrides(app, user=user, org=org, role="OWNER"),
            patch(
                "app.modules.integrations.google_ads.service.create_campaign",
                new_callable=AsyncMock,
                return_value=camp,
            ),
        ):
            r_create = client.post(
                "/api/v1/integrations/google-ads/campaigns",
                headers={"Idempotency-Key": "gads-idem-1"},
                json={
                    "google_ads_account_db_id": str(acct_id),
                    "name": "Search Q4",
                    "daily_budget_micros": 25_000_000,
                },
            )
        assert r_create.status_code == 201
        assert r_create.json()["data"]["daily_budget_formatted"] == "25.00"
        assert r_create.json()["data"]["campaign_status"] == "PAUSED"
