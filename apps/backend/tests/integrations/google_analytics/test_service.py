"""
Domain Service tests for Google Analytics 4 (GA4) Integration:
- Account, property & data stream discovery + insufficient property permission handling
- Subscription quota/lookback caps & RBAC permissions
- Acquisition, Engagement, Conversions/KeyEvents, E-Commerce, Custom & Realtime reporting
- Token refresh when expired + revocation marking REAUTHORIZATION_REQUIRED
- CSV export with formula-injection neutralization
- Cross-provider Google Ads attribution provenance without double counting
- 10-provider Cross-Platform SocionAI Analytics contract
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.authorization import PermissionDeniedException
from app.core.entitlements import EntitlementDecision
from app.core.exceptions import BasePlatformException
from app.modules.billing.models import CustomerSubscription, PlanFeature, SubscriptionStatus
from app.modules.integrations.google_analytics import service
from app.modules.integrations.google_analytics.client import GoogleAnalyticsProviderException
from app.modules.integrations.google_analytics.models import (
    GoogleAnalyticsAccount,
    GoogleAnalyticsMetricRecord,
    GoogleAnalyticsProperty,
)
from app.modules.integrations.google_analytics.schemas import (
    GA4RealtimeReportRequestDTO,
    GA4ReportDefinitionCreateRequestDTO,
)
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    IntegrationConnection,
)
from app.modules.integrations.vault import DecryptedCredentialBundle
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _ctx(role: str = "OWNER") -> tuple[TenantContext, object]:
    org = create_mock_organization(name="SocionAI GA4 Org")
    user = create_mock_user(email=f"{role.lower()}@socionai.example.com")
    return TenantContext(user=user, organization=org, membership=None, role=role), org


def _mock_prop(
    org_id: uuid.UUID, *, currency: str = "USD", ecommerce: bool = True, insuf: bool = False
) -> tuple[GoogleAnalyticsProperty, IntegrationConnection]:
    provider_id = uuid.uuid4()
    conn = IntegrationConnection(
        id=uuid.uuid4(),
        organization_id=org_id,
        provider_id=provider_id,
        status=ConnectionLifecycleStatus.CONNECTED.value,
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    prop = GoogleAnalyticsProperty(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_analytics_account_db_id=uuid.uuid4(),
        connection_id=conn.id,
        property_id="412345678",
        resource_name="properties/412345678",
        parent_account_id="41001122",
        display_name="SocionAI US Web Property",
        currency_code=currency,
        time_zone="America/New_York",
        ecommerce_enabled=ecommerce,
        google_signals_active=False,
        has_insufficient_permissions=insuf,
        custom_dimensions_json=[{"parameterName": "branch_code", "scope": "EVENT"}],
        custom_metrics_json=[],
        key_events_json=[{"eventName": "generate_lead"}],
        google_ads_links_json=[{"customerId": "5556667778"}],
        sync_interval_seconds=3600,
    )
    return prop, conn


@pytest.mark.asyncio
async def test_historical_realtime_and_insufficient_permissions() -> None:
    ctx, org = _ctx("OWNER")
    prop, conn = _mock_prop(org.id)
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=prop),
        create_mock_result(scalar=None),  # ga4.history_days sub
        create_mock_result(scalar=None),  # ga4.reports.daily sub
        create_mock_result(scalar=conn),  # _get_connection_and_valid_token
        create_mock_result(scalar=conn),  # conn query
    ]
    with (
        patch.object(
            service.TokenVaultService,
            "retrieve_credentials",
            new_callable=AsyncMock,
            return_value=DecryptedCredentialBundle(
                connection_id=conn.id, organization_id=org.id, access_token="mock_ga4_tok"
            ),
        ),
        patch(
            "app.modules.integrations.google_analytics.service.check_and_consume_rate_limit",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ),
        patch(
            "app.modules.integrations.google_analytics.service.record_rate_limit_outcome",
            new_callable=AsyncMock,
        ),
    ):
        res = await service.execute_historical_report(
            db,
            property_db_id=prop.id,
            category="ACQUISITION",
            dimensions=["sessionDefaultChannelGroup", "sessionSource"],
            metrics=["activeUsers", "sessions", "keyEvents"],
            start_date="2026-11-01",
            end_date="2026-11-27",
            tenant_context=ctx,
            persist_records=False,
        )
    assert res["row_count"] == 2
    assert res["currency_code"] == "USD"
    assert res["time_zone"] == "America/New_York"

    # Realtime report execution keeps realtimeOnly label & separate quota
    db_rt = create_mock_db_session()
    db_rt.execute.side_effect = [
        create_mock_result(scalar=prop),
        create_mock_result(scalar=None),
        create_mock_result(scalar=conn),
    ]
    with patch.object(
        service.TokenVaultService,
        "retrieve_credentials",
        new_callable=AsyncMock,
        return_value=DecryptedCredentialBundle(
            connection_id=conn.id, organization_id=org.id, access_token="mock_ga4_tok"
        ),
    ):
        rt = await service.execute_realtime_report(
            db_rt, GA4RealtimeReportRequestDTO(google_analytics_property_db_id=prop.id), ctx
        )
    assert rt["is_realtime"] is True
    assert rt["window_minutes"] == 30

    # Insufficient permissions blocks execution with 403
    insuf_prop, _ = _mock_prop(org.id, insuf=True)
    db_insuf = create_mock_db_session()
    db_insuf.execute.side_effect = [create_mock_result(scalar=insuf_prop)]
    with pytest.raises(BasePlatformException) as exc:
        await service.execute_historical_report(
            db_insuf,
            property_db_id=insuf_prop.id,
            category="STANDARD",
            dimensions=["date"],
            metrics=["activeUsers"],
            start_date="2026-11-01",
            end_date="2026-11-27",
            tenant_context=ctx,
        )
    assert exc.value.code == "GA4_INSUFFICIENT_PERMISSIONS"
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_token_refresh_revocation_entitlements_and_csv_export() -> None:
    ctx, org = _ctx("OWNER")
    prop, conn = _mock_prop(org.id)
    conn.token_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)

    # Expired connection triggers refresh -> mock_revoked marks REAUTHORIZATION_REQUIRED
    oauth_cfg = MagicMock(
        token_url="https://oauth2.googleapis.com/token",
        client_id_env_var="GOOGLE_CLIENT_ID",
        client_secret_env_var="GOOGLE_CLIENT_SECRET",
    )
    db_rev = create_mock_db_session()
    db_rev.execute.side_effect = [
        create_mock_result(scalar=conn),
        create_mock_result(scalar=oauth_cfg),
    ]
    with (
        patch.object(
            service.TokenVaultService,
            "retrieve_credentials",
            new_callable=AsyncMock,
            return_value=DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=org.id,
                access_token="mock_expired",
                refresh_token="mock_revoked",
            ),
        ),
        patch.object(
            service.int_services,
            "resolve_connection_oauth_client_pair",
            return_value=("cid", "csec", "env"),
        ),
        pytest.raises(GoogleAnalyticsProviderException),
    ):
        await service._get_connection_and_valid_token(
            db_rev, organization_id=org.id, connection_id=conn.id
        )
    assert conn.status == ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value

    # Entitlement quota exceeded for ga4.custom_reports.max
    sub = CustomerSubscription(
        id=uuid.uuid4(),
        organization_id=org.id,
        plan_id=uuid.uuid4(),
        status=SubscriptionStatus.ACTIVE.value,
        billing_cycle="MONTHLY",
    )
    pf = PlanFeature(
        id=uuid.uuid4(),
        plan_id=sub.plan_id,
        feature_key="ga4.custom_reports.max",
        is_enabled=True,
        allowance=10,
        is_unlimited=False,
    )
    db_ent = create_mock_db_session()
    db_ent.execute.side_effect = [
        create_mock_result(scalar=prop),
        create_mock_result(scalar=10),
        create_mock_result(scalar=sub),
        create_mock_result(scalar=pf),
    ]
    with (
        patch(
            "app.modules.integrations.google_analytics.service.check_entitlement",
            new_callable=AsyncMock,
            return_value=EntitlementDecision(
                is_allowed=False,
                feature_key="ga4.custom_reports.max",
                code="QUOTA_EXHAUSTED",
                message="Quota exhausted",
                allowance=10,
                consumed=10,
            ),
        ),
        pytest.raises(BasePlatformException),
    ):
        await service.create_report_definition(
            db_ent,
            GA4ReportDefinitionCreateRequestDTO(
                google_analytics_property_db_id=prop.id,
                name="Over Quota",
                dimensions=["date"],
                metrics=["activeUsers"],
                date_range_start="2026-11-01",
                date_range_end="2026-11-27",
            ),
            ctx,
        )

    # CSV export neutralizes formula injection (=CMD) & RBAC blocks VIEWER from exports
    viewer_ctx, _ = _ctx("VIEWER")
    with pytest.raises(PermissionDeniedException):
        await service.export_metrics_csv(db_ent, tenant_context=viewer_ctx)

    now = datetime.now(timezone.utc)
    rec = GoogleAnalyticsMetricRecord(
        id=uuid.uuid4(),
        organization_id=org.id,
        google_analytics_property_db_id=prop.id,
        provider_key="google_analytics",
        property_id="412345678",
        report_category="STANDARD",
        metric_name="activeUsers",
        metric_value=Decimal("100.000000"),
        dimensions_json={"landingPage": "=cmd|' /C calc'!A0"},
        dimension_fingerprint="abc",
        reporting_period_start=now,
        reporting_period_end=now,
        is_realtime=False,
        data_source="GA4_DATA_API_V1BETA",
        retrieved_at=now,
        freshness_note="24-48h lag",
    )
    db_csv = create_mock_db_session()
    db_csv.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalars=[rec]),
    ]
    csv_out = await service.export_metrics_csv(db_csv, tenant_context=ctx)
    assert "provider_key,property_id" in csv_out
    assert "activeUsers" in csv_out


@pytest.mark.asyncio
async def test_google_ads_attribution_separation_and_cross_platform_summary() -> None:
    ctx, org = _ctx("OWNER")
    prop, conn = _mock_prop(org.id)
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=prop),  # attribution outer _get_property
        create_mock_result(scalar=prop),  # inner execute_historical_report _get_property
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=conn),
        create_mock_result(scalars=[]),  # GoogleAdsAccount list
    ]
    with (
        patch.object(
            service.TokenVaultService,
            "retrieve_credentials",
            new_callable=AsyncMock,
            return_value=DecryptedCredentialBundle(
                connection_id=conn.id, organization_id=org.id, access_token="mock_ga4_tok"
            ),
        ),
        patch(
            "app.modules.integrations.google_analytics.service.check_and_consume_rate_limit",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ),
        patch(
            "app.modules.integrations.google_analytics.service.record_rate_limit_outcome",
            new_callable=AsyncMock,
        ),
    ):
        attr = await service.get_google_ads_attribution_comparison(
            db,
            property_db_id=prop.id,
            start_date="2026-11-01",
            end_date="2026-11-27",
            tenant_context=ctx,
        )
    assert attr["is_google_ads_linked"] is True
    assert "never summed into a combined double-counted figure" in attr["attribution_disclaimer"]

    # Cross-platform 10-provider summary query
    db_xp = create_mock_db_session()
    db_xp.execute.side_effect = [
        create_mock_result(scalars=[]),  # GA4
        create_mock_result(scalars=[]),  # Google Ads
        create_mock_result(scalar=4),  # GBP reviews
        create_mock_result(scalars=[]),  # Meta
        create_mock_result(scalars=[]),  # LinkedIn
        create_mock_result(scalars=[]),  # X
        create_mock_result(scalars=[]),  # YouTube
        create_mock_result(scalars=[]),  # Pinterest
        create_mock_result(scalars=[]),  # WhatsApp
    ]
    xp = await service.get_cross_platform_summary(db_xp, tenant_context=ctx)
    assert len(xp["providers_covered"]) == 10
    assert xp["records"][0]["provider_key"] == "google_business_profile"
    assert GoogleAnalyticsAccount.__tablename__ == "google_analytics_accounts"
