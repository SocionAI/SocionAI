"""
Comprehensive Tests for Platform Operations Control Center, Environment Governance,
Change Impact Analyzer, Feature Flags, Monitoring Telemetry & Support Tickets (Prompt 31).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.authorization import PlatformAdminRole
from app.main import app
from app.modules.platform_ops import router as ops_router
from app.modules.platform_ops.analyzer import analyze_release_impact
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_analyzer_docs_frontend_and_worker_paths() -> None:
    docs_only = analyze_release_impact(changed_files=["docs/testing/TESTING_STRATEGY.md"])
    assert docs_only["risk_level"] == "LOW"
    assert docs_only["requires_migration"] is False
    assert docs_only["deployment_strategy"] == "ROLLING_ZERO_DOWNTIME"

    web_only = analyze_release_impact(
        changed_files=["apps/web-customer/src/components/campaigns/CampaignWizardModal.tsx"]
    )
    assert "web-customer" in web_only["impacted_apps"]
    assert "frontend_unit" in web_only["required_test_suites"]
    assert "playwright_e2e" in web_only["required_test_suites"]

    worker_only = analyze_release_impact(
        changed_files=["apps/backend/app/modules/campaigns/tasks.py"]
    )
    assert "worker" in worker_only["impacted_apps"]
    assert worker_only["deployment_strategy"] == "DRAIN_WORKERS_THEN_ROLLING_RESTART"


@pytest.mark.asyncio
async def test_platform_ops_and_support_routers_rbac_and_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    monkeypatch.setattr(
        ops_router.service,
        "get_public_environment_banner",
        AsyncMock(
            return_value={
                "environment": "development",
                "environment_tier": "DEV",
                "app_name": "SocionAI Enterprise Platform",
                "app_version": "1.32.0",
                "commit_sha": "abc1234",
                "release_id": None,
                "release_channel": "dev",
                "sandbox_mode": True,
                "debug_mode": True,
                "feature_flags": {"campaigns": True},
            }
        ),
    )

    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        # Public banner works unauthenticated
        pub = await anon.get("/api/v1/platform/environment")
        assert pub.status_code == 200
        assert pub.json()["data"]["environment_tier"] == "DEV"

        for protected in [
            "/api/v1/platform/dashboard/customer",
            "/api/v1/platform/dashboard/agency",
            "/api/v1/platform/admin/overview",
            "/api/v1/platform/environments",
            "/api/v1/platform/releases",
            "/api/v1/platform/promotions",
            "/api/v1/platform/deployments",
            "/api/v1/platform/backups",
            "/api/v1/platform/tests",
            "/api/v1/platform/monitoring",
            "/api/v1/platform/feature-flags",
            "/api/v1/platform/audit-logs",
            "/api/v1/platform/admin/support-tickets",
            "/api/v1/support/tickets",
        ]:
            assert (await anon.get(protected)).status_code == 401

    customer = create_mock_user(email="cust.ops@socionai.com", full_name="Customer")
    customer.is_platform_admin = False
    customer.platform_role = None
    org = create_mock_organization()
    db = create_mock_db_session()

    monkeypatch.setattr(
        ops_router.service,
        "get_customer_dashboard_summary",
        AsyncMock(return_value={"environment_key": "DEV", "connected_channels": 3}),
    )
    monkeypatch.setattr(
        ops_router.service,
        "get_agency_dashboard_summary",
        AsyncMock(return_value={"environment_key": "DEV", "managed_clients": 2}),
    )
    monkeypatch.setattr(
        ops_router.service, "list_tenant_support_tickets", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(
        ops_router.service,
        "create_support_ticket",
        AsyncMock(
            return_value={
                "id": uuid.uuid4(),
                "organization_id": org.id,
                "ticket_number": "TKT-1001",
                "environment_key": "DEV",
                "subject": "OAuth Sync Question",
                "category": "TECHNICAL",
                "priority": "NORMAL",
                "status": "OPEN",
                "description": "Checking local Mailpit sandbox delivery trace.",
                "diagnostics_snapshot_json": {},
                "created_by_user_id": customer.id,
                "assigned_admin_user_id": None,
                "resolution_notes": None,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }
        ),
    )

    with fastapi_dependency_overrides(app, user=customer, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            assert (await client.get("/api/v1/platform/dashboard/customer")).status_code == 200
            assert (await client.get("/api/v1/platform/dashboard/agency")).status_code == 200
            assert (await client.get("/api/v1/support/tickets")).status_code == 200
            created_tkt = await client.post(
                "/api/v1/support/tickets",
                json={
                    "subject": "OAuth Sync Question",
                    "description": "Checking local Mailpit sandbox delivery trace.",
                },
            )
            assert created_tkt.status_code == 201
            assert created_tkt.json()["data"]["ticket_number"] == "TKT-1001"

            # Non-admin strictly denied on platform control center endpoints
            for admin_ep in [
                "/api/v1/platform/admin/overview",
                "/api/v1/platform/environments",
                "/api/v1/platform/releases",
                "/api/v1/platform/monitoring",
                "/api/v1/platform/feature-flags",
                "/api/v1/platform/admin/support-tickets",
            ]:
                assert (await client.get(admin_ep)).status_code == 403

    super_admin = create_mock_user(email="root.admin@socionai.com", full_name="Super Admin")
    super_admin.is_platform_admin = True
    super_admin.platform_role = PlatformAdminRole.SUPER_ADMIN.value

    monkeypatch.setattr(
        ops_router.service,
        "get_admin_platform_overview",
        AsyncMock(return_value={"environments": [], "releases_count": 2}),
    )
    monkeypatch.setattr(ops_router.service, "list_environments", AsyncMock(return_value=[]))
    monkeypatch.setattr(ops_router.service, "list_releases", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        ops_router.service,
        "get_monitoring_telemetry",
        AsyncMock(return_value={"environment_key": "DEV", "open_alerts": 0, "alerts": []}),
    )
    monkeypatch.setattr(ops_router.service, "list_feature_flags", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        ops_router.service, "admin_list_support_tickets", AsyncMock(return_value=[])
    )

    with fastapi_dependency_overrides(app, user=super_admin, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as admin_client:
            for admin_ep in [
                "/api/v1/platform/admin/overview",
                "/api/v1/platform/environments",
                "/api/v1/platform/releases",
                "/api/v1/platform/monitoring",
                "/api/v1/platform/feature-flags",
                "/api/v1/platform/admin/support-tickets",
            ]:
                assert (await admin_client.get(admin_ep)).status_code == 200

            impact_resp = await admin_client.post(
                "/api/v1/platform/releases/analyze-impact",
                json={"changed_files": ["apps/backend/app/modules/campaigns/service.py"]},
            )
            assert impact_resp.status_code == 200
            assert "campaigns" in impact_resp.json()["data"]["impacted_modules"]
