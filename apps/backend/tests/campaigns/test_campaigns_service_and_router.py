"""
Comprehensive Tests for Campaign Management & Marketing Campaign Orchestration (Prompt 32):
Objectives/Capabilities Registry, Budget 80%/100% Threshold Alerts & Deduplication,
UTM Sanitization & Builder, Pagination Contracts (10/20/50/100), CSV/JSON Export,
RBAC Permission Enforcement, and FastAPI Router Endpoints.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.common.pagination import PaginationMeta
from app.core.exceptions import ValidationException
from app.main import app
from app.modules.campaigns import service as camp_service
from app.modules.campaigns.models import Campaign, CampaignBudget, CampaignStatus
from app.modules.campaigns.schemas import (
    CampaignAnalyticsSummaryDTO,
    CampaignDashboardDTO,
    CampaignUtmCreateDTO,
)
from app.modules.tenancy.models import MemberRole
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_campaigns_objectives_capabilities_and_utm_builder() -> None:
    caps = camp_service.get_objectives_and_capabilities()
    assert len(caps["objectives"]) >= 4
    assert len(caps["channels"]) >= 5

    url = camp_service._build_validated_utm_url(
        CampaignUtmCreateDTO(
            label="LinkedIn Launch",
            base_url="https://socionai.example.com/pricing?tier=pro",
            utm_source="linkedin",
            utm_medium="paid_social",
            utm_campaign="q4_launch",
            utm_term="b2b_saas",
            utm_content="carousel_a",
        )
    )
    assert "utm_source=linkedin" in url
    assert "utm_medium=paid_social" in url
    assert "tier=pro" in url

    with pytest.raises(ValidationException):
        camp_service._build_validated_utm_url(
            CampaignUtmCreateDTO(
                label="XSS Trap",
                base_url="javascript:alert(1)",
                utm_source="x",
                utm_medium="social",
                utm_campaign="bad",
            )
        )


@pytest.mark.asyncio
async def test_campaign_budget_threshold_alerts_and_deduplication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    owner_id = uuid.uuid4()
    camp = Campaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=uuid.uuid4(),
        owner_user_id=owner_id,
        code="CMP-2026-ABCDEF",
        name="Holiday Promo",
        objective="CONVERSIONS",
        status=CampaignStatus.ACTIVE.value,
        priority="HIGH",
        timezone="UTC",
        approval_required=False,
        approval_status="NONE",
    )
    budget = CampaignBudget(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        currency="USD",
        planned_budget_cents=100_000,
        approved_budget_cents=100_000,
        committed_spend_cents=0,
        actual_spend_cents=85_000,
        alert_threshold_pct=80,
    )

    notify_mock = AsyncMock()
    monkeypatch.setattr("app.modules.campaigns.service.emit_publishing_notification", notify_mock)
    db.execute = AsyncMock(return_value=create_mock_result(scalar="owner@socionai.com"))

    emitted_80 = await camp_service._emit_budget_threshold_alerts(db, campaign=camp, budget=budget)
    assert emitted_80 is True
    assert budget.alert_80_triggered_at is not None
    assert budget.alert_100_triggered_at is None
    assert notify_mock.await_count == 1
    assert notify_mock.call_args.kwargs["notification_type"] == "CAMPAIGN_BUDGET_THRESHOLD"
    assert notify_mock.call_args.kwargs["recipient_email"] == "owner@socionai.com"

    # Re-running at 85% must NOT duplicate the 80% alert
    emitted_dup = await camp_service._emit_budget_threshold_alerts(db, campaign=camp, budget=budget)
    assert emitted_dup is False
    assert notify_mock.await_count == 1

    # Reaching 100% triggers exhaustion alert once
    budget.actual_spend_cents = 105_000
    emitted_100 = await camp_service._emit_budget_threshold_alerts(db, campaign=camp, budget=budget)
    assert emitted_100 is True
    assert budget.alert_100_triggered_at is not None
    assert notify_mock.await_count == 2
    assert notify_mock.call_args.kwargs["notification_type"] == "CAMPAIGN_BUDGET_EXHAUSTED"


@pytest.mark.asyncio
async def test_campaigns_router_auth_rbac_pagination_and_exports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        for path in [
            "/api/v1/campaigns",
            "/api/v1/campaigns/objectives",
            "/api/v1/campaigns/dashboard",
            "/api/v1/campaigns/audiences",
            "/api/v1/campaigns/calendar",
            "/api/v1/campaigns/analytics/summary",
            "/api/v1/campaigns/analytics/export",
        ]:
            assert (await anon.get(path)).status_code == 401

    viewer = create_mock_user(email="viewer.camp@socionai.com")
    viewer.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()
    camp_id = uuid.uuid4()

    with fastapi_dependency_overrides(
        app, user=viewer, org=org, role=MemberRole.VIEWER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as viewer_client:
            assert (await viewer_client.get("/api/v1/campaigns/objectives")).status_code == 200
            assert (
                await viewer_client.post(
                    "/api/v1/campaigns",
                    json={"business_id": str(uuid.uuid4()), "name": "Blocked Draft"},
                )
            ).status_code == 403
            assert (
                await viewer_client.post(f"/api/v1/campaigns/{camp_id}/clone")
            ).status_code == 403
            assert (await viewer_client.delete(f"/api/v1/campaigns/{camp_id}")).status_code == 403
            assert (
                await viewer_client.get("/api/v1/campaigns/analytics/export")
            ).status_code == 403

    owner = create_mock_user(email="owner.camp@socionai.com")
    owner.is_platform_admin = False
    monkeypatch.setattr(
        camp_service,
        "list_campaigns_paginated",
        AsyncMock(
            return_value=(
                [],
                PaginationMeta(
                    page=2,
                    page_size=20,
                    total_items=0,
                    total_pages=1,
                    has_next=False,
                    has_prev=True,
                ),
            )
        ),
    )
    monkeypatch.setattr(
        camp_service,
        "get_dashboard_overview",
        AsyncMock(
            return_value=CampaignDashboardDTO(
                total_campaigns=3,
                active_campaigns=1,
                scheduled_campaigns=1,
                pending_approval_campaigns=0,
                completed_campaigns=1,
                total_planned_budget_cents=500_000,
                total_actual_spend_cents=125_000,
                total_impressions=12000,
                total_clicks=450,
                total_leads=28,
                total_conversions=12,
                total_revenue_cents=900_000,
                budget_utilization_pct=25.0,
                roas=7.2,
            )
        ),
    )
    monkeypatch.setattr(
        camp_service,
        "get_analytics_summary",
        AsyncMock(
            return_value=CampaignAnalyticsSummaryDTO(
                total_impressions=12000,
                total_reach=8500,
                total_clicks=450,
                total_engagements=900,
                total_leads=28,
                total_conversions=12,
                total_spend_cents=125_000,
                total_revenue_cents=900_000,
                ctr_pct=3.75,
                cpc_cents=277,
                cpl_cents=4464,
                roas=7.2,
            )
        ),
    )
    monkeypatch.setattr(
        camp_service,
        "export_campaigns_report",
        AsyncMock(
            side_effect=[
                ("code,name,status\nCMP-1,Holiday,ACTIVE\n", "text/csv; charset=utf-8"),
                ('[{"code":"CMP-1","status":"ACTIVE"}]', "application/json"),
            ]
        ),
    )

    with fastapi_dependency_overrides(
        app, user=owner, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            listed = await client.get(
                "/api/v1/campaigns?page=2&page_size=20&sort_by=created_at&sort_dir=desc"
            )
            assert listed.status_code == 200
            assert listed.json()["meta"]["pagination"]["page_size"] == 20

            dash = await client.get("/api/v1/campaigns/dashboard")
            assert dash.status_code == 200
            assert dash.json()["data"]["total_campaigns"] == 3

            analytics = await client.get("/api/v1/campaigns/analytics/summary")
            assert analytics.status_code == 200
            assert analytics.json()["data"]["roas"] == 7.2

            csv_exp = await client.get("/api/v1/campaigns/analytics/export?export_format=csv")
            assert csv_exp.status_code == 200
            assert "socionai-campaigns-report.csv" in csv_exp.headers["content-disposition"]

            json_exp = await client.get("/api/v1/campaigns/analytics/export?export_format=json")
            assert json_exp.status_code == 200
            assert "socionai-campaigns-report.json" in json_exp.headers["content-disposition"]
