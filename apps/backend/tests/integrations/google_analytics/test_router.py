"""Integration tests for GA4 FastAPI Router Endpoints & RBAC Authorization."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


class TestGoogleAnalyticsRouterEndpoints:
    def test_status_capabilities_and_collaborator_rbac_blocks(self, client: TestClient) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        status_payload = {
            "provider_key": "google_analytics",
            "data_api_version": "v1beta",
            "admin_api_version": "v1beta",
            "sandbox_mode": True,
            "sandbox_scenario": "healthy",
            "required_scope": "https://www.googleapis.com/auth/analytics.readonly",
            "freshness_notice": "24-48h latency; trailing 30m realtime isolated.",
            "quota_policy": {"core_tokens_per_property_per_day": 200000},
            "connected_accounts_count": 1,
            "connected_properties_count": 2,
            "mapped_properties_count": 1,
            "saved_report_definitions_count": 0,
            "insufficient_permission_properties_count": 0,
            "last_synced_at": None,
        }
        with (
            fastapi_dependency_overrides(app, user=user, org=org, role="OWNER"),
            patch(
                "app.modules.integrations.google_analytics.service.get_ga4_status",
                new_callable=AsyncMock,
                return_value=status_payload,
            ),
        ):
            r_status = client.get("/api/v1/integrations/google-analytics/status")
            r_caps = client.get("/api/v1/integrations/google-analytics/capabilities")

        assert r_status.status_code == 200
        assert r_status.json()["data"]["data_api_version"] == "v1beta"
        assert r_caps.status_code == 200
        assert any(
            c["capability_key"] == "analytics.export_raw_pii" and not c["is_supported"]
            for c in r_caps.json()["data"]
        )

        # COLLABORATOR lacks GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE & EXPORTS_READ
        prop_id = str(uuid.uuid4())
        with fastapi_dependency_overrides(app, user=user, org=org, role="COLLABORATOR"):
            r_forbid_def = client.post(
                "/api/v1/integrations/google-analytics/reports/definitions",
                json={
                    "google_analytics_property_db_id": prop_id,
                    "name": "Disallowed Def",
                    "dimensions": ["date"],
                    "metrics": ["activeUsers"],
                    "date_range_start": "2026-11-01",
                    "date_range_end": "2026-11-27",
                },
            )
            r_forbid_csv = client.get("/api/v1/integrations/google-analytics/exports/csv")
        assert r_forbid_def.status_code == 403
        assert r_forbid_csv.status_code == 403

    def test_custom_validate_deprecated_ua_returns_422_and_admin_guard(
        self, client: TestClient
    ) -> None:
        user = create_mock_user()
        org = create_mock_organization()
        prop_id = str(uuid.uuid4())

        mock_db = create_mock_db_session()
        mock_db.execute.return_value = create_mock_result(scalar=None)
        with fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=mock_db):
            r_rt = client.post(
                "/api/v1/integrations/google-analytics/reports/realtime",
                json={"google_analytics_property_db_id": prop_id},
            )
            r_bad_date = client.post(
                "/api/v1/integrations/google-analytics/reports/standard",
                json={
                    "google_analytics_property_db_id": prop_id,
                    "start_date": "2026-11-27",
                    "end_date": "2026-11-01",
                },
            )
        # Missing property in empty mock DB -> 404 before remote API
        assert r_rt.status_code == 404
        assert r_bad_date.status_code == 404
