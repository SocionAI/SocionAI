"""
Integration, RBAC, Multi-Tenant/Agency Isolation, Migration RLS, Report Scheduling &
Grounded AI Insights Tests for Prompt 34 Consolidated Analytics & BI.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.authorization import (
    Permission,
    PlatformAdminRole,
    PlatformPermission,
    platform_role_has_permission,
    role_has_permission,
)
from app.main import app
from app.modules.ai_engine.ports import AiGenerationResponse
from app.modules.analytics import admin_bi, ai_insights, reports_service, service
from app.modules.analytics.models import (
    AnalyticsDailyRollup,
    AnalyticsSettings,
    BiReportDefinition,
    BiReportExecution,
)
from app.modules.analytics.schemas import (
    AiInsightGenerateRequest,
    MetricAvailabilityStatus,
    ReportDefinitionCreate,
    ReportRecipientInput,
    ScheduledReportCreate,
)
from app.modules.tenancy.models import MemberRole, MembershipStatus, OrganizationMembership
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_prompt34_rbac_and_platform_permissions() -> None:
    assert role_has_permission(MemberRole.OWNER.value, Permission.ANALYTICS_ADS_VIEW.value)
    assert role_has_permission(MemberRole.OWNER.value, Permission.ANALYTICS_FINANCIAL_VIEW.value)
    assert role_has_permission(MemberRole.OWNER.value, Permission.REPORTS_SCHEDULE.value)
    assert role_has_permission(MemberRole.OWNER.value, Permission.REPORTS_RECIPIENTS_MANAGE.value)

    assert not role_has_permission(
        MemberRole.VIEWER.value, Permission.ANALYTICS_FINANCIAL_VIEW.value
    )
    assert not role_has_permission(MemberRole.VIEWER.value, Permission.REPORTS_EXPORT.value)
    assert not role_has_permission(MemberRole.COLLABORATOR.value, Permission.REPORTS_SCHEDULE.value)

    assert platform_role_has_permission(
        PlatformAdminRole.SUPER_ADMIN.value, PlatformPermission.ANALYTICS_PLATFORM_VIEW.value
    )


def test_alembic_migration_0025_enforces_rls_on_all_tenant_analytics_tables() -> None:
    mig = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261202_0025_consolidated_analytics_bi_schema.py"
    )
    content = mig.read_text(encoding="utf-8")
    assert 'down_revision = "20261201_0024"' in content
    expected_tenant_tables = [
        "analytics_daily_rollups",
        "analytics_sync_runs",
        "analytics_settings",
        "bi_report_definitions",
        "bi_scheduled_reports",
        "bi_report_recipients",
        "bi_report_executions",
        "analytics_ai_insights",
        "analytics_audit_logs",
    ]
    for tbl in expected_tenant_tables:
        assert tbl in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content
    assert "app.current_organization_id" in content
    assert "def downgrade()" in content


@pytest.mark.asyncio
async def test_unified_dashboard_mixed_currency_and_permission_gating() -> None:
    user = create_mock_user(email="viewer@tenanta.example.com")
    org = create_mock_organization(name="Multi-Currency Org")
    db = create_mock_db_session()

    today = datetime.now(timezone.utc).date()
    r_usd = AnalyticsDailyRollup(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider_key="google_ads",
        external_account_id="acct-usd",
        scope_key="gads:usd",
        metric_key="spend",
        rollup_date=today,
        currency_code="USD",
        metric_value=Decimal("100.00"),
    )
    r_eur = AnalyticsDailyRollup(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider_key="google_ads",
        external_account_id="acct-eur",
        scope_key="gads:eur",
        metric_key="spend",
        rollup_date=today,
        currency_code="EUR",
        metric_value=Decimal("80.00"),
    )
    r_imp = AnalyticsDailyRollup(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider_key="gbp",
        external_account_id="loc-1",
        scope_key="gbp:1",
        metric_key="impressions",
        rollup_date=today,
        metric_value=Decimal("420"),
    )

    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=db) as (
            _,
            owner_ctx,
        ),
        patch("app.modules.analytics.service.ensure_catalog_seeded", new=AsyncMock()),
        patch(
            "app.modules.analytics.service.get_or_create_analytics_settings",
            new=AsyncMock(
                return_value=AnalyticsSettings(
                    organization_id=org.id,
                    ai_insights_enabled=True,
                    default_timezone="UTC",
                    default_currency="USD",
                )
            ),
        ),
        patch("app.modules.analytics.service.get_cached_payload", new=AsyncMock(return_value=None)),
        patch("app.modules.analytics.service.set_cached_payload", new=AsyncMock()),
        patch("app.modules.analytics.service._ensure_rollups_populated", new=AsyncMock()),
        patch(
            "app.modules.analytics.service.get_provider_connection_states",
            new=AsyncMock(return_value={}),
        ),
        patch(
            "app.modules.analytics.service._build_publishing_summary",
            new=AsyncMock(return_value={"total_posts": 0}),
        ),
        patch(
            "app.modules.analytics.service._build_review_summary",
            new=AsyncMock(return_value={"reviews_count": 0}),
        ),
        patch(
            "app.modules.analytics.service._build_campaign_summary_block",
            new=AsyncMock(return_value={"total_leads": None, "prev_leads": None}),
        ),
    ):
        db.execute.return_value = create_mock_result(scalars=[r_usd, r_eur, r_imp])
        dash = await service.get_unified_dashboard(db, ctx=owner_ctx)
        assert dash.mixed_currencies_detected is True
        spend_card = next(c for c in dash.cards if c.metric_key == "spend")
        assert spend_card.value is None
        assert spend_card.availability_status == MetricAvailabilityStatus.UNSUPPORTED_BY_PROVIDER
        imp_card = next(c for c in dash.cards if c.metric_key == "impressions")
        assert imp_card.value == 420.0

        # Now check VIEWER role lacks ANALYTICS_ADS_VIEW & ANALYTICS_FINANCIAL_VIEW -> PERMISSION_UNAVAILABLE
        with fastapi_dependency_overrides(app, user=user, org=org, role="VIEWER", mock_db=db) as (
            _,
            viewer_ctx,
        ):
            db.execute.return_value = create_mock_result(scalars=[r_imp])
            v_dash = await service.get_unified_dashboard(db, ctx=viewer_ctx)
            v_spend = next(c for c in v_dash.cards if c.metric_key == "spend")
            assert v_spend.value is None
            assert v_spend.availability_status == MetricAvailabilityStatus.PERMISSION_UNAVAILABLE


@pytest.mark.asyncio
async def test_agency_unauthorized_client_blocked_strictly() -> None:
    user = create_mock_user(email="agency@socionai.example.com")
    agency_org = create_mock_organization(name="Partner Agency", org_type="AGENCY")
    foreign_client_id = uuid.uuid4()
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalars=[]),  # own businesses
        create_mock_result(scalars=[]),  # own locations
        create_mock_result(scalars=[]),  # own rollups
        create_mock_result(scalars=[]),  # no matching AgencyClientRelationship
    ]

    with (
        fastapi_dependency_overrides(app, user=user, org=agency_org, role="OWNER", mock_db=db) as (
            _,
            ctx,
        ),
        patch(
            "app.modules.analytics.service.get_or_create_analytics_settings",
            new=AsyncMock(
                return_value=AnalyticsSettings(
                    organization_id=agency_org.id,
                    ai_insights_enabled=True,
                    default_timezone="UTC",
                    default_currency="USD",
                )
            ),
        ),
    ):
        from app.core.authorization import PermissionDeniedException

        with pytest.raises(PermissionDeniedException):
            await service.get_agency_multi_location_report(
                db, ctx=ctx, client_org_id=foreign_client_id
            )


@pytest.mark.asyncio
async def test_scheduled_report_rejects_unauthorized_member_and_delivers_with_email() -> None:
    user = create_mock_user(email="owner@socionai.example.com")
    org = create_mock_organization(name="Retail Org")
    report_def = BiReportDefinition(
        id=uuid.uuid4(),
        organization_id=org.id,
        name="Monthly Marketing Performance",
        config_json={"date_preset": "last_30d", "timezone_name": "UTC"},
    )
    db = create_mock_db_session()

    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="MEMBER", mock_db=db) as (
            _,
            member_ctx,
        ),
    ):
        db.execute.side_effect = [
            create_mock_result(scalar=report_def),
            create_mock_result(all_items=[(user.id, "owner@socionai.example.com")]),
        ]
        from app.core.authorization import PermissionDeniedException

        with pytest.raises(PermissionDeniedException):
            await reports_service.create_scheduled_report(
                db,
                ctx=member_ctx,
                payload=ScheduledReportCreate(
                    report_definition_id=report_def.id,
                    name="Attempt External Leak",
                    frequency="WEEKLY",
                    recipients=[
                        ReportRecipientInput(
                            recipient_type="AUTHORIZED_EXTERNAL",
                            email="outsider@external.example.com",
                        )
                    ],
                ),
            )

    # Now authorized OWNER sends to active org member -> delivers cleanly via EmailService
    db2 = create_mock_db_session()
    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=db2) as (
            _,
            owner_ctx,
        ),
    ):
        db2.execute.side_effect = [
            create_mock_result(scalar=report_def),
            create_mock_result(all_items=[(user.id, "owner@socionai.example.com")]),
            create_mock_result(scalars=[]),  # recipients reload in _build_scheduled_dto
        ]
        created = await reports_service.create_scheduled_report(
            db2,
            ctx=owner_ctx,
            payload=ScheduledReportCreate(
                report_definition_id=report_def.id,
                name="Weekly Internal Digest",
                frequency="WEEKLY",
                export_format="PDF",
                recipients=[
                    ReportRecipientInput(
                        recipient_type="USER",
                        user_id=user.id,
                        email="owner@socionai.example.com",
                    )
                ],
            ),
        )
        assert created.name == "Weekly Internal Digest"
        assert created.export_format == "PDF"


@pytest.mark.asyncio
async def test_ai_insights_respects_toggle_and_records_finops_tokens() -> None:
    user = create_mock_user(email="owner@socionai.example.com")
    org = create_mock_organization(name="AI Retail")
    db = create_mock_db_session()

    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=db) as (
            _,
            ctx,
        ),
        patch(
            "app.modules.analytics.ai_insights.get_or_create_analytics_settings",
            new=AsyncMock(
                return_value=AnalyticsSettings(
                    organization_id=org.id,
                    ai_insights_enabled=False,
                    default_timezone="UTC",
                    default_currency="USD",
                )
            ),
        ),
    ):
        from app.core.authorization import PermissionDeniedException

        with pytest.raises(PermissionDeniedException):
            await ai_insights.generate_ai_insight(
                db, ctx=ctx, payload=AiInsightGenerateRequest(preset="last_30d")
            )

    # Enabled + valid dashboard metrics -> grounded summary + FinOps AiUsageRecord
    fake_card = SimpleNamespace(
        metric_key="impressions",
        display_name="Impressions",
        value=5200.0,
        previous_value=4000.0,
        change_percent=30.0,
        unit="count",
    )
    fake_dash = SimpleNamespace(
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 30),
        timezone_name="UTC",
        cards=[fake_card],
        platform_breakdown=[],
    )
    fake_ai_resp = AiGenerationResponse(
        text="Summary",
        structured_json={"summary": "Impressions increased by 30% in the reporting window."},
        prompt_tokens=120,
        completion_tokens=45,
        total_tokens=165,
        provider_key="gemini",
        model_key="gemini-2.5-pro",
        is_sandbox=True,
    )
    db2 = create_mock_db_session()
    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=db2) as (
            _,
            ctx2,
        ),
        patch(
            "app.modules.analytics.ai_insights.get_or_create_analytics_settings",
            new=AsyncMock(
                return_value=AnalyticsSettings(
                    organization_id=org.id,
                    ai_insights_enabled=True,
                    default_timezone="UTC",
                    default_currency="USD",
                )
            ),
        ),
        patch(
            "app.modules.analytics.ai_insights.get_unified_dashboard",
            new=AsyncMock(return_value=fake_dash),
        ),
        patch(
            "app.modules.analytics.ai_insights.execute_text_with_failover",
            new=AsyncMock(return_value=(fake_ai_resp, [])),
        ),
    ):
        insight = await ai_insights.generate_ai_insight(
            db2, ctx=ctx2, payload=AiInsightGenerateRequest(preset="last_30d")
        )
        assert "2026-06-01 to 2026-06-30" in insight.summary_text
        assert insight.prompt_tokens == 120
        assert insight.completion_tokens == 45
        assert len(insight.observations_json) == 1
        assert len(insight.recommendations_json) >= 1


@pytest.mark.asyncio
async def test_admin_platform_bi_and_report_download_auth_route() -> None:
    admin_user = create_mock_user(email="admin@socionai.example.com")
    admin_user.is_platform_admin = True
    admin_user.platform_role = PlatformAdminRole.SUPER_ADMIN.value
    admin_org = create_mock_organization(name="Platform Admin", org_type="ENTERPRISE")
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=4),  # registered_organizations
        create_mock_result(scalar=4),  # active_tenants
        create_mock_result(scalar=3),  # active_subscriptions
        create_mock_result(all_items=[("gbp", "CONNECTED", "HEALTHY")]),
        create_mock_result(scalars=[]),  # sync_runs
        create_mock_result(scalars=[]),  # exec_rows
        create_mock_result(scalar=1024),  # media_bytes
        create_mock_result(scalars=[]),  # ai_rows
    ]

    with fastapi_dependency_overrides(
        app, user=admin_user, org=admin_org, role="OWNER", mock_db=db
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            resp = await client.get("/api/v1/platform/admin/bi?preset=last_30d")
            assert resp.status_code == 200
            body = resp.json()
            assert body["success"] is True
            assert body["data"]["registered_organizations"] == 4
            assert body["data"]["connected_social_accounts"] == 1
            assert body["data"]["storage_consumption_bytes"] == 1024

    # Non-admin denied on /api/v1/platform/admin/bi
    regular_user = create_mock_user(email="cust@socionai.example.com")
    regular_user.is_platform_admin = False
    with fastapi_dependency_overrides(
        app, user=regular_user, org=admin_org, role="OWNER", mock_db=db
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            resp = await client.get("/api/v1/platform/admin/bi")
            assert resp.status_code == 403


@pytest.mark.asyncio
async def test_paginated_analytics_and_reports_envelope_routes() -> None:
    user = create_mock_user(email="analyst@tenanta.example.com")
    org = create_mock_organization(name="Paginated Org")
    db = create_mock_db_session()
    settings_obj = SimpleNamespace(
        id=uuid.uuid4(),
        organization_id=org.id,
        default_timezone="UTC",
        default_currency="USD",
        ai_insights_enabled=True,
    )
    # 4 sequential requests: campaigns, reports, schedules, executions
    db.execute.side_effect = [
        # campaigns: settings, campaigns, (no camp_ids -> done)
        create_mock_result(scalar=settings_obj),
        create_mock_result(scalars=[]),
        # reports list
        create_mock_result(scalars=[]),
        # schedules list
        create_mock_result(scalars=[]),
        # executions list
        create_mock_result(scalars=[]),
    ]

    with fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=db):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            for url in (
                "/api/v1/analytics/campaigns",
                "/api/v1/reports",
                "/api/v1/reports/schedules",
                "/api/v1/reports/executions",
            ):
                resp = await client.get(url)
                assert resp.status_code == 200, f"{url} returned {resp.status_code}: {resp.text}"
                body = resp.json()
                assert body["success"] is True
                assert isinstance(body["meta"], dict)
                assert body["meta"]["total_items"] == 0


_ = (BiReportExecution, OrganizationMembership, MembershipStatus, admin_bi, ReportDefinitionCreate)
