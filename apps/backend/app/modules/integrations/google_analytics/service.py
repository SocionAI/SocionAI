"""
Google Analytics 4 (GA4) Domain Service Layer.
Coordinates RBAC, Multi-Tenant & Business/Branch/Website Isolation, AES-256-GCM Token Vault
retrieval/refresh, Subscription Entitlements (`ga4.*`), Admin API v1beta discovery,
Data API v1beta Standard/Realtime/Acquisition/Engagement/Conversions/Ecommerce/Custom reports,
compatibility checks, CSV export with formula neutralization, Google Ads attribution comparison
without double counting, and Cross-Platform SocionAI analytics normalization.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    BasePlatformException,
    ResourceNotFoundException,
)
from app.core.logging import get_logger
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
    PlanFeature,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.business.services import authorize_business_access
from app.modules.integrations import services as int_services
from app.modules.integrations.google_analytics.adapter import GoogleAnalyticsAdapter
from app.modules.integrations.google_analytics.client import GoogleAnalyticsProviderException
from app.modules.integrations.google_analytics.models import (
    GA4PropertyAccessStatus,
    GA4ReportCategory,
    GA4ReportExecutionStatus,
    GoogleAnalyticsAccount,
    GoogleAnalyticsBusinessMapping,
    GoogleAnalyticsDataStream,
    GoogleAnalyticsMetricRecord,
    GoogleAnalyticsProperty,
    GoogleAnalyticsReportDefinition,
    GoogleAnalyticsReportExecution,
    GoogleAnalyticsSyncCheckpoint,
)
from app.modules.integrations.google_analytics.schemas import (
    CrossPlatformAnalyticsSeriesItemDTO,
    GA4AdminConfigMutateRequestDTO,
    GA4CustomReportValidateRequestDTO,
    GA4RealtimeReportRequestDTO,
    GA4ReportDefinitionCreateRequestDTO,
    GoogleAnalyticsMappingCreateRequestDTO,
)
from app.modules.integrations.google_analytics.validators import (
    GA4_DEFAULT_SCOPES,
    GA4_MONETARY_METRICS,
    GA4_SCOPE_READONLY,
    compute_dimension_fingerprint,
    normalize_account_id,
    normalize_property_id,
    parse_ga4_date_range,
    parse_metric_decimal,
    validate_admin_mutation_guard,
    validate_custom_report_fields,
    validate_dimension_filter,
    validate_mapping_website_url,
    validate_order_bys,
)
from app.modules.integrations.models import (
    BusinessIntegrationMapping,
    ConnectionLifecycleStatus,
    ExternalAccount,
    IntegrationConnection,
    ProviderKey,
    ProviderOAuthConfig,
)
from app.modules.integrations.resilience import (
    check_and_consume_rate_limit,
    classify_provider_error,
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService

logger = get_logger("socionai.integrations.google_analytics.service")


def _get_ga4_adapter(*, force_sandbox: bool = False) -> GoogleAnalyticsAdapter:
    settings = get_settings()
    is_sandbox = (
        force_sandbox
        or settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )
    return GoogleAnalyticsAdapter(sandbox_mode=is_sandbox)


def _extract_scope_names(
    conn: IntegrationConnection | None, *, default: list[str] | None = None
) -> list[str]:
    if conn is None or not conn.granted_scopes:
        return list(default if default is not None else GA4_DEFAULT_SCOPES)
    return [s.scope_name if hasattr(s, "scope_name") else str(s) for s in conn.granted_scopes]


async def _enforce_optional_ga4_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    active_count: int | None = None,
) -> int | None:
    """
    Enforces Prompt 15 SaaS subscription quotas when active plan defines the feature key.
    Returns allowance when defined so callers can inspect bounds (e.g. ga4.history_days).
    """
    sub = (
        await db.execute(
            select(CustomerSubscription)
            .where(
                CustomerSubscription.organization_id == organization_id,
                CustomerSubscription.is_deleted.is_(False),
                CustomerSubscription.status.in_(
                    [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value]
                ),
            )
            .order_by(CustomerSubscription.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if sub is None:
        return None
    pf = (
        await db.execute(
            select(PlanFeature).where(
                PlanFeature.plan_id == sub.plan_id,
                PlanFeature.feature_key == feature_key,
            )
        )
    ).scalar_one_or_none()
    if pf is None:
        return None

    if feature_key == "ga4.history_days":
        return None if pf.is_unlimited else pf.allowance

    now = datetime.now(timezone.utc)
    decision = await check_entitlement(db, organization_id, feature_key, requested_units=units)
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(decision.code, decision.message, feature_key=feature_key)

    if active_count is not None and not decision.is_unlimited and decision.allowance is not None:
        if active_count + units > decision.allowance:
            raise QuotaExhaustedException(
                f"Active count limit reached for '{feature_key}' ({active_count}/{decision.allowance}).",
                feature_key=feature_key,
                allowance=decision.allowance,
                consumed=active_count,
            )

    if active_count is None and units > 0:
        agg = (
            await db.execute(
                select(UsageAggregate).where(
                    UsageAggregate.subscription_id == sub.id,
                    UsageAggregate.feature_key == feature_key,
                    UsageAggregate.billing_period_start <= now,
                    UsageAggregate.billing_period_end >= now,
                )
            )
        ).scalar_one_or_none()
        if agg is not None:
            agg.units_consumed += units
        else:
            db.add(
                UsageAggregate(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    subscription_id=sub.id,
                    feature_key=feature_key,
                    billing_period_start=sub.current_period_start,
                    billing_period_end=sub.current_period_end,
                    units_consumed=units,
                    units_reserved=0,
                )
            )
        db.add(
            UsageRecord(
                id=uuid.uuid4(),
                organization_id=organization_id,
                subscription_id=sub.id,
                feature_key=feature_key,
                units_consumed=units,
                idempotency_key=f"ga4:{organization_id}:{feature_key}:{uuid.uuid4()}",
                metadata_payload={"source": "google_analytics_service"},
            )
        )
        await db.flush()
    return pf.allowance


def _require_permission(tenant_context: TenantContext, permission: str) -> None:
    if not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)


async def _get_connection_and_valid_token(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
) -> tuple[IntegrationConnection, str]:
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conn is None or conn.status in (
        ConnectionLifecycleStatus.DISCONNECTED.value,
        ConnectionLifecycleStatus.SUSPENDED.value,
        ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value,
    ):
        raise BasePlatformException(
            message="Active Google Analytics OAuth connection required.",
            code="GA4_CONNECTION_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    vault = TokenVaultService()
    bundle = await vault.retrieve_credentials(
        db, connection_id=conn.id, organization_id=organization_id
    )
    if bundle is None:
        raise BasePlatformException(
            message="Google Analytics credentials missing in encrypted vault.",
            code="GA4_CREDENTIALS_MISSING",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    now = datetime.now(timezone.utc)
    needs_refresh = conn.token_expires_at is not None and conn.token_expires_at <= now + timedelta(
        minutes=5
    )
    if needs_refresh and bundle.refresh_token:
        oauth_cfg = (
            await db.execute(
                select(ProviderOAuthConfig).where(
                    ProviderOAuthConfig.provider_id == conn.provider_id
                )
            )
        ).scalar_one_or_none()
        token_url = oauth_cfg.token_url if oauth_cfg else "https://oauth2.googleapis.com/token"
        if oauth_cfg is not None:
            client_id, client_secret, _ = int_services.resolve_connection_oauth_client_pair(
                oauth_cfg, connection=conn
            )
        else:
            settings = get_settings()
            client_id = settings.GOOGLE_CLIENT_ID or "mock_google_client_id"
            client_secret = ""
        try:
            refreshed = await _get_ga4_adapter().refresh_token(
                provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
                token_url=token_url,
                refresh_token=bundle.refresh_token,
                client_id=client_id,
                client_secret=client_secret,
            )
            await vault.store_credentials(
                db,
                connection=conn,
                organization_id=organization_id,
                access_token=refreshed.access_token,
                refresh_token=refreshed.refresh_token,
                expires_in_seconds=refreshed.expires_in_seconds,
            )
            conn.token_expires_at = now + timedelta(seconds=refreshed.expires_in_seconds or 3600)
            await db.flush()
            return conn, refreshed.access_token
        except GoogleAnalyticsProviderException as exc:
            conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            conn.reauthorization_required_at = now
            conn.sanitized_last_error = exc.message[:500]
            await db.commit()
            raise
    return conn, bundle.access_token


async def _get_property(
    db: AsyncSession, *, organization_id: uuid.UUID, property_db_id: uuid.UUID
) -> GoogleAnalyticsProperty:
    prop = (
        await db.execute(
            select(GoogleAnalyticsProperty).where(
                GoogleAnalyticsProperty.id == property_db_id,
                GoogleAnalyticsProperty.organization_id == organization_id,
                GoogleAnalyticsProperty.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if prop is None:
        raise ResourceNotFoundException("GoogleAnalyticsProperty", str(property_db_id))
    return prop


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


# ── Status, OAuth & Discovery ─────────────────────────────────────────────────


async def get_ga4_status(db: AsyncSession, *, tenant_context: TenantContext) -> dict[str, Any]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    settings = get_settings()

    accounts_cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsAccount.id)).where(
                GoogleAnalyticsAccount.organization_id == org_id,
                GoogleAnalyticsAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one()
    props_cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsProperty.id)).where(
                GoogleAnalyticsProperty.organization_id == org_id,
                GoogleAnalyticsProperty.is_deleted.is_(False),
            )
        )
    ).scalar_one()
    maps_cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsBusinessMapping.id)).where(
                GoogleAnalyticsBusinessMapping.organization_id == org_id,
                GoogleAnalyticsBusinessMapping.is_active.is_(True),
            )
        )
    ).scalar_one()
    defs_cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsReportDefinition.id)).where(
                GoogleAnalyticsReportDefinition.organization_id == org_id,
                GoogleAnalyticsReportDefinition.is_deleted.is_(False),
            )
        )
    ).scalar_one()
    insuf_cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsProperty.id)).where(
                GoogleAnalyticsProperty.organization_id == org_id,
                GoogleAnalyticsProperty.is_deleted.is_(False),
                GoogleAnalyticsProperty.has_insufficient_permissions.is_(True),
            )
        )
    ).scalar_one()
    last_sync = (
        await db.execute(
            select(func.max(GoogleAnalyticsProperty.last_synced_at)).where(
                GoogleAnalyticsProperty.organization_id == org_id,
                GoogleAnalyticsProperty.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()

    return {
        "provider_key": ProviderKey.GOOGLE_ANALYTICS.value,
        "data_api_version": settings.GOOGLE_ANALYTICS_DATA_API_VERSION,
        "admin_api_version": settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION,
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
        "sandbox_scenario": settings.GOOGLE_ANALYTICS_SANDBOX_SCENARIO,
        "required_scope": GA4_SCOPE_READONLY,
        "freshness_notice": (
            "Standard historical GA4 Data API reports carry up to 24-48h processing latency and "
            "may encounter Google Signals thresholding; Realtime API reflects only the trailing 30m."
        ),
        "quota_policy": {
            "core_tokens_per_property_per_day": settings.GOOGLE_ANALYTICS_DAILY_CORE_TOKENS,
            "core_tokens_per_property_per_hour": settings.GOOGLE_ANALYTICS_HOURLY_CORE_TOKENS,
            "max_report_rows": settings.GOOGLE_ANALYTICS_MAX_REPORT_ROWS,
            "concurrent_requests_per_property": 10,
        },
        "connected_accounts_count": int(accounts_cnt or 0),
        "connected_properties_count": int(props_cnt or 0),
        "mapped_properties_count": int(maps_cnt or 0),
        "saved_report_definitions_count": int(defs_cnt or 0),
        "insufficient_permission_properties_count": int(insuf_cnt or 0),
        "last_synced_at": last_sync,
    }


async def discover_accounts_and_properties(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    _require_permission(tenant_context, Permission.INTEGRATIONS_CONNECT.value)
    org_id = tenant_context.organization.id
    conn, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=connection_id
    )
    adapter = _get_ga4_adapter()
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=conn.provider_id,
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        connection_id=conn.id,
    )

    try:
        summaries = await adapter.list_account_summaries(access_token=access_token)
        await record_rate_limit_outcome(db, rl_state, success=True)
    except GoogleAnalyticsProviderException as exc:
        _, should_retry = classify_provider_error(
            status_code=exc.status_code, error_code=exc.code, message=exc.message
        )
        await record_rate_limit_outcome(
            db,
            rl_state,
            success=False,
            retry_after_seconds=exc.retry_after_seconds if should_retry else None,
        )
        raise

    now = datetime.now(timezone.utc)
    saved_accounts: list[GoogleAnalyticsAccount] = []
    saved_properties: list[GoogleAnalyticsProperty] = []
    settings = get_settings()

    existing_props_cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsProperty.id)).where(
                GoogleAnalyticsProperty.organization_id == org_id,
                GoogleAnalyticsProperty.is_deleted.is_(False),
            )
        )
    ).scalar_one()

    total_new_props = 0
    for acct_sum in summaries:
        aid = normalize_account_id(str(acct_sum.get("account", "")))
        acct = (
            await db.execute(
                select(GoogleAnalyticsAccount).where(
                    GoogleAnalyticsAccount.organization_id == org_id,
                    GoogleAnalyticsAccount.account_id == aid,
                )
            )
        ).scalar_one_or_none()
        if acct is None:
            scope_names = _extract_scope_names(conn)
            ext = (
                await db.execute(
                    select(ExternalAccount).where(
                        ExternalAccount.connection_id == conn.id,
                        ExternalAccount.provider_account_id == aid,
                    )
                )
            ).scalar_one_or_none()
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=conn.provider_id,
                    provider_account_id=aid,
                    account_name=f"accounts/{aid}",
                    display_name=str(acct_sum.get("displayName", f"GA4 Account {aid}")),
                    account_type="GA4_ACCOUNT",
                    granted_scopes=scope_names,
                    available_capabilities=[
                        "ga4.accounts.read",
                        "ga4.properties.metadata",
                        "ga4.reports.standard",
                    ],
                    provider_metadata=acct_sum,
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
            else:
                ext.display_name = str(acct_sum.get("displayName", ext.display_name))
                ext.provider_metadata = acct_sum
                ext.last_discovered_at = now
            acct = GoogleAnalyticsAccount(
                id=uuid.uuid4(),
                organization_id=org_id,
                connection_id=conn.id,
                external_account_id=ext.id,
                account_id=aid,
                resource_name=f"accounts/{aid}",
                display_name=str(acct_sum.get("displayName", f"GA4 Account {aid}")),
                sync_interval_seconds=settings.GOOGLE_ANALYTICS_DEFAULT_SYNC_INTERVAL_SECONDS,
                last_synced_at=now,
                next_sync_at=now
                + timedelta(seconds=settings.GOOGLE_ANALYTICS_DEFAULT_SYNC_INTERVAL_SECONDS),
                granted_scopes_json=scope_names,
                raw_metadata=acct_sum,
            )
            db.add(acct)
            await db.flush()
        else:
            acct.is_deleted = False
            acct.deleted_at = None
            acct.connection_id = conn.id
            acct.display_name = str(acct_sum.get("displayName", acct.display_name))
            acct.last_synced_at = now
        saved_accounts.append(acct)

        for prop_sum in acct_sum.get("propertySummaries", []):
            pid = normalize_property_id(str(prop_sum.get("property", "")))
            prop = (
                await db.execute(
                    select(GoogleAnalyticsProperty).where(
                        GoogleAnalyticsProperty.organization_id == org_id,
                        GoogleAnalyticsProperty.property_id == pid,
                    )
                )
            ).scalar_one_or_none()
            if prop is None:
                total_new_props += 1
                await _enforce_optional_ga4_entitlement(
                    db,
                    organization_id=org_id,
                    feature_key="ga4.properties.max",
                    units=1,
                    active_count=int(existing_props_cnt or 0) + total_new_props - 1,
                )

            insufficient = False
            admin_meta: dict[str, Any] = {}
            try:
                admin_meta = await adapter.fetch_property_admin_metadata(
                    access_token=access_token, property_id=pid, seed_summary=prop_sum
                )
            except GoogleAnalyticsProviderException as exc:
                if exc.status_code == status.HTTP_403_FORBIDDEN:
                    insufficient = True
                else:
                    raise

            p_info = admin_meta.get("property", {})
            ret_info = admin_meta.get("dataRetentionSettings", {})
            if prop is None:
                prop = GoogleAnalyticsProperty(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    google_analytics_account_db_id=acct.id,
                    connection_id=conn.id,
                    property_id=pid,
                    resource_name=f"properties/{pid}",
                    parent_account_id=aid,
                    display_name=str(
                        p_info.get("displayName")
                        or prop_sum.get("displayName")
                        or f"Property {pid}"
                    ),
                    property_type=str(
                        p_info.get("propertyType")
                        or prop_sum.get("propertyType")
                        or "PROPERTY_TYPE_ORDINARY"
                    ),
                    service_level=str(p_info.get("serviceLevel") or "GOOGLE_ANALYTICS_STANDARD"),
                    time_zone=str(p_info.get("timeZone") or prop_sum.get("timeZone") or "UTC"),
                    currency_code=str(
                        p_info.get("currencyCode") or prop_sum.get("currencyCode") or "USD"
                    ),
                    industry_category=p_info.get("industryCategory"),
                    property_create_time=_parse_iso_dt(p_info.get("createTime")),
                    ecommerce_enabled=bool(admin_meta.get("ecommerceEnabled", False)),
                    google_signals_active=bool(admin_meta.get("googleSignalsActive", False)),
                    has_insufficient_permissions=insufficient,
                    access_status=(
                        GA4PropertyAccessStatus.INSUFFICIENT_PERMISSIONS.value
                        if insufficient
                        else GA4PropertyAccessStatus.ACTIVE.value
                    ),
                    data_retention_event_ttl=ret_info.get("eventDataRetention"),
                    sync_interval_seconds=settings.GOOGLE_ANALYTICS_DEFAULT_SYNC_INTERVAL_SECONDS,
                    last_synced_at=now,
                    next_sync_at=now
                    + timedelta(seconds=settings.GOOGLE_ANALYTICS_DEFAULT_SYNC_INTERVAL_SECONDS),
                    last_data_freshness_at=now - timedelta(hours=24),
                    freshness_lag_hours=24,
                    custom_dimensions_json=admin_meta.get("customDimensions", []),
                    custom_metrics_json=admin_meta.get("customMetrics", []),
                    key_events_json=admin_meta.get("keyEvents", []),
                    google_ads_links_json=admin_meta.get("googleAdsLinks", []),
                    raw_metadata=prop_sum,
                )
                db.add(prop)
                await db.flush()
            else:
                prop.is_deleted = False
                prop.deleted_at = None
                prop.google_analytics_account_db_id = acct.id
                prop.connection_id = conn.id
                prop.display_name = str(
                    p_info.get("displayName") or prop_sum.get("displayName") or prop.display_name
                )
                prop.time_zone = str(p_info.get("timeZone") or prop.time_zone)
                prop.currency_code = str(p_info.get("currencyCode") or prop.currency_code)
                prop.industry_category = p_info.get("industryCategory") or prop.industry_category
                prop.ecommerce_enabled = bool(
                    admin_meta.get("ecommerceEnabled", prop.ecommerce_enabled)
                )
                prop.google_signals_active = bool(
                    admin_meta.get("googleSignalsActive", prop.google_signals_active)
                )
                prop.has_insufficient_permissions = insufficient
                prop.access_status = (
                    GA4PropertyAccessStatus.INSUFFICIENT_PERMISSIONS.value
                    if insufficient
                    else GA4PropertyAccessStatus.ACTIVE.value
                )
                prop.custom_dimensions_json = admin_meta.get("customDimensions", [])
                prop.custom_metrics_json = admin_meta.get("customMetrics", [])
                prop.key_events_json = admin_meta.get("keyEvents", [])
                prop.google_ads_links_json = admin_meta.get("googleAdsLinks", [])
                prop.data_retention_event_ttl = ret_info.get(
                    "eventDataRetention", prop.data_retention_event_ttl
                )
                prop.last_synced_at = now
                prop.last_data_freshness_at = now - timedelta(hours=24)

            # Upsert data streams
            for ds in admin_meta.get("dataStreams", []):
                sid = str(ds.get("streamId") or str(ds.get("name", "")).split("/")[-1])
                web_data = ds.get("webStreamData", {}) or {}
                ios_data = ds.get("iosAppStreamData", {}) or {}
                android_data = ds.get("androidAppStreamData", {}) or {}
                stream = (
                    await db.execute(
                        select(GoogleAnalyticsDataStream).where(
                            GoogleAnalyticsDataStream.organization_id == org_id,
                            GoogleAnalyticsDataStream.google_analytics_property_db_id == prop.id,
                            GoogleAnalyticsDataStream.stream_id == sid,
                        )
                    )
                ).scalar_one_or_none()
                if stream is None:
                    db.add(
                        GoogleAnalyticsDataStream(
                            id=uuid.uuid4(),
                            organization_id=org_id,
                            google_analytics_property_db_id=prop.id,
                            stream_id=sid,
                            resource_name=str(
                                ds.get("name") or f"properties/{pid}/dataStreams/{sid}"
                            ),
                            stream_type=str(ds.get("type", "WEB_DATA_STREAM")),
                            display_name=str(ds.get("displayName", f"Stream {sid}")),
                            measurement_id=web_data.get("measurementId"),
                            firebase_app_id=ios_data.get("firebaseAppId")
                            or android_data.get("firebaseAppId"),
                            default_uri=web_data.get("defaultUri"),
                            enhanced_measurement_enabled=bool(
                                ds.get("enhancedMeasurementEnabled", True)
                            ),
                            stream_create_time=_parse_iso_dt(ds.get("createTime")),
                            raw_metadata=ds,
                        )
                    )
                else:
                    stream.is_deleted = False
                    stream.display_name = str(ds.get("displayName", stream.display_name))
                    stream.measurement_id = web_data.get("measurementId", stream.measurement_id)
                    stream.default_uri = web_data.get("defaultUri", stream.default_uri)

            saved_properties.append(prop)

    await db.commit()
    return {"accounts": saved_accounts, "properties": saved_properties}


async def complete_google_analytics_oauth_callback(
    db: AsyncSession,
    *,
    state: str,
    code: str | None,
    error: str | None,
    error_description: str | None,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.GOOGLE_ANALYTICS.value,
        state=state,
        code=code,
        error=error,
        error_description=error_description,
        tenant_context=tenant_context,
    )
    conn = res.get("connection")
    discovered: dict[str, Any] = {"accounts": [], "properties": []}
    if conn is not None:
        discovered = await discover_accounts_and_properties(
            db, connection_id=conn.id, tenant_context=tenant_context
        )
    return {"oauth": res, **discovered}


async def list_accounts(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[GoogleAnalyticsAccount]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    stmt = (
        select(GoogleAnalyticsAccount)
        .where(
            GoogleAnalyticsAccount.organization_id == tenant_context.organization.id,
            GoogleAnalyticsAccount.is_deleted.is_(False),
        )
        .order_by(GoogleAnalyticsAccount.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_properties(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[GoogleAnalyticsProperty]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    stmt = (
        select(GoogleAnalyticsProperty)
        .where(
            GoogleAnalyticsProperty.organization_id == tenant_context.organization.id,
            GoogleAnalyticsProperty.is_deleted.is_(False),
        )
        .order_by(GoogleAnalyticsProperty.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def get_property_detail(
    db: AsyncSession, *, property_db_id: uuid.UUID, tenant_context: TenantContext
) -> tuple[GoogleAnalyticsProperty, list[GoogleAnalyticsDataStream]]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    prop = await _get_property(
        db, organization_id=tenant_context.organization.id, property_db_id=property_db_id
    )
    streams = list(
        (
            await db.execute(
                select(GoogleAnalyticsDataStream).where(
                    GoogleAnalyticsDataStream.organization_id == tenant_context.organization.id,
                    GoogleAnalyticsDataStream.google_analytics_property_db_id == prop.id,
                    GoogleAnalyticsDataStream.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    return prop, streams


async def disconnect_property(
    db: AsyncSession, *, property_db_id: uuid.UUID, tenant_context: TenantContext
) -> GoogleAnalyticsProperty:
    _require_permission(tenant_context, Permission.INTEGRATIONS_MANAGE.value)
    prop = await _get_property(
        db, organization_id=tenant_context.organization.id, property_db_id=property_db_id
    )
    prop.access_status = GA4PropertyAccessStatus.DISCONNECTED.value
    prop.is_deleted = True
    prop.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    return prop


# ── Business / Branch / Website Mapping ──────────────────────────────────────


async def create_property_mapping(
    db: AsyncSession,
    dto: GoogleAnalyticsMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAnalyticsBusinessMapping:
    _require_permission(tenant_context, Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(
        db, organization_id=org_id, property_db_id=dto.google_analytics_property_db_id
    )
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
        location_id=dto.location_id,
    )
    website_clean = await validate_mapping_website_url(dto.website_url)

    ext_acct = (
        await db.execute(
            select(ExternalAccount)
            .where(
                ExternalAccount.organization_id == org_id,
                ExternalAccount.connection_id == prop.connection_id,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    shared_map_id: uuid.UUID | None = None
    if ext_acct is not None:
        loc_filter = (
            BusinessIntegrationMapping.location_id.is_(None)
            if dto.location_id is None
            else BusinessIntegrationMapping.location_id == dto.location_id
        )
        existing_shared = (
            await db.execute(
                select(BusinessIntegrationMapping)
                .where(
                    BusinessIntegrationMapping.organization_id == org_id,
                    BusinessIntegrationMapping.external_account_id == ext_acct.id,
                    BusinessIntegrationMapping.business_id == dto.business_id,
                    loc_filter,
                    BusinessIntegrationMapping.is_active.is_(True),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing_shared is not None:
            shared_map_id = existing_shared.id
        else:
            shared_map = BusinessIntegrationMapping(
                id=uuid.uuid4(),
                organization_id=org_id,
                connection_id=prop.connection_id,
                external_account_id=ext_acct.id,
                business_id=dto.business_id,
                location_id=dto.location_id,
                mapped_by_user_id=tenant_context.user.id,
                is_active=True,
            )
            db.add(shared_map)
            await db.flush()
            shared_map_id = shared_map.id

    ga_loc_filter = (
        GoogleAnalyticsBusinessMapping.location_id.is_(None)
        if dto.location_id is None
        else GoogleAnalyticsBusinessMapping.location_id == dto.location_id
    )
    existing_ga_map = (
        await db.execute(
            select(GoogleAnalyticsBusinessMapping)
            .where(
                GoogleAnalyticsBusinessMapping.organization_id == org_id,
                GoogleAnalyticsBusinessMapping.google_analytics_property_db_id == prop.id,
                GoogleAnalyticsBusinessMapping.business_id == dto.business_id,
                ga_loc_filter,
                GoogleAnalyticsBusinessMapping.is_active.is_(True),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing_ga_map is not None:
        existing_ga_map.integration_mapping_id = shared_map_id
        existing_ga_map.website_url = website_clean
        existing_ga_map.app_identifier = dto.app_identifier
        existing_ga_map.mapping_label = dto.mapping_label or f"{prop.display_name}"
        existing_ga_map.is_primary = dto.is_primary
        await db.commit()
        return existing_ga_map

    mapping = GoogleAnalyticsBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        google_analytics_property_db_id=prop.id,
        integration_mapping_id=shared_map_id,
        website_url=website_clean,
        app_identifier=dto.app_identifier,
        mapping_label=dto.mapping_label or f"{prop.display_name}",
        is_primary=dto.is_primary,
        is_active=True,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(mapping)
    await db.commit()
    return mapping


async def list_property_mappings(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> list[GoogleAnalyticsBusinessMapping]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    stmt = select(GoogleAnalyticsBusinessMapping).where(
        GoogleAnalyticsBusinessMapping.organization_id == tenant_context.organization.id,
        GoogleAnalyticsBusinessMapping.is_active.is_(True),
    )
    if business_id is not None:
        stmt = stmt.where(GoogleAnalyticsBusinessMapping.business_id == business_id)
    stmt = stmt.order_by(GoogleAnalyticsBusinessMapping.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


# ── Reporting, Compatibility & Persistence ───────────────────────────────────


async def _persist_report_metrics(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    prop: GoogleAnalyticsProperty,
    execution_id: uuid.UUID,
    category: str,
    rows: list[dict[str, Any]],
    period_start: datetime,
    period_end: datetime,
    is_realtime: bool,
    freshness_note: str,
    is_thresholded: bool,
) -> None:
    now = datetime.now(timezone.utc)
    biz_map = (
        await db.execute(
            select(GoogleAnalyticsBusinessMapping)
            .where(
                GoogleAnalyticsBusinessMapping.organization_id == organization_id,
                GoogleAnalyticsBusinessMapping.google_analytics_property_db_id == prop.id,
                GoogleAnalyticsBusinessMapping.is_active.is_(True),
            )
            .order_by(GoogleAnalyticsBusinessMapping.is_primary.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    biz_id = biz_map.business_id if biz_map else None
    loc_id = biz_map.location_id if biz_map else None

    for row in rows:
        dims = row.get("dimensions", {})
        mets = row.get("metrics", {})
        fp = compute_dimension_fingerprint(dims)
        for m_name, m_raw in mets.items():
            val = parse_metric_decimal(m_raw)
            curr = prop.currency_code if m_name in GA4_MONETARY_METRICS else None
            existing = (
                await db.execute(
                    select(GoogleAnalyticsMetricRecord).where(
                        GoogleAnalyticsMetricRecord.organization_id == organization_id,
                        GoogleAnalyticsMetricRecord.google_analytics_property_db_id == prop.id,
                        GoogleAnalyticsMetricRecord.report_category == category,
                        GoogleAnalyticsMetricRecord.metric_name == m_name,
                        GoogleAnalyticsMetricRecord.reporting_period_start == period_start,
                        GoogleAnalyticsMetricRecord.reporting_period_end == period_end,
                        GoogleAnalyticsMetricRecord.dimension_fingerprint == fp,
                        GoogleAnalyticsMetricRecord.is_realtime.is_(is_realtime),
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(
                    GoogleAnalyticsMetricRecord(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        google_analytics_property_db_id=prop.id,
                        business_id=biz_id,
                        location_id=loc_id,
                        execution_id=execution_id,
                        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
                        property_id=prop.property_id,
                        report_category=category,
                        metric_name=m_name,
                        metric_value=val,
                        dimensions_json=dims,
                        dimension_fingerprint=fp,
                        reporting_period_start=period_start,
                        reporting_period_end=period_end,
                        is_realtime=is_realtime,
                        currency_code=curr,
                        data_source="GA4_DATA_API_V1BETA",
                        retrieved_at=now,
                        freshness_note=freshness_note[:255],
                        is_thresholded=is_thresholded,
                    )
                )
            else:
                existing.metric_value = val
                existing.execution_id = execution_id
                existing.retrieved_at = now
                existing.is_thresholded = is_thresholded


async def execute_historical_report(
    db: AsyncSession,
    *,
    property_db_id: uuid.UUID,
    category: str,
    dimensions: list[str],
    metrics: list[str],
    start_date: str,
    end_date: str,
    tenant_context: TenantContext,
    dimension_filter: dict[str, Any] | None = None,
    order_bys: list[dict[str, Any]] | None = None,
    row_limit: int = 100,
    offset: int = 0,
    persist_records: bool = True,
    report_definition_db_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(db, organization_id=org_id, property_db_id=property_db_id)

    if prop.has_insufficient_permissions:
        raise BasePlatformException(
            message=f"Insufficient permissions on GA4 property '{prop.display_name}'.",
            code="GA4_INSUFFICIENT_PERMISSIONS",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    lookback_cap = await _enforce_optional_ga4_entitlement(
        db, organization_id=org_id, feature_key="ga4.history_days"
    )
    start_d, end_d = parse_ga4_date_range(start_date, end_date, max_lookback_days=lookback_cap)
    await _enforce_optional_ga4_entitlement(
        db, organization_id=org_id, feature_key="ga4.reports.daily", units=1
    )

    warnings = validate_custom_report_fields(
        dimensions=dimensions,
        metrics=metrics,
        custom_dimensions=prop.custom_dimensions_json,
        custom_metrics=prop.custom_metrics_json,
        row_limit=row_limit,
        is_realtime=False,
    )
    validate_dimension_filter(dimension_filter)
    validate_order_bys(order_bys, selected_dimensions=dimensions, selected_metrics=metrics)

    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=prop.connection_id
    )
    conn = (
        await db.execute(
            select(IntegrationConnection).where(IntegrationConnection.id == prop.connection_id)
        )
    ).scalar_one()
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=conn.provider_id,
        provider_key=ProviderKey.GOOGLE_ANALYTICS.value,
        connection_id=conn.id,
    )

    adapter = _get_ga4_adapter()
    try:
        res = await adapter.run_report(
            access_token=access_token,
            property_id=prop.property_id,
            dimensions=dimensions,
            metrics=metrics,
            start_date=start_date,
            end_date=end_date,
            dimension_filter=dimension_filter,
            order_bys=order_bys,
            row_limit=row_limit,
            offset=offset,
            property_currency=prop.currency_code,
            property_timezone=prop.time_zone,
            ecommerce_enabled=prop.ecommerce_enabled,
            google_signals_active=prop.google_signals_active,
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
    except GoogleAnalyticsProviderException as exc:
        _, should_retry = classify_provider_error(
            status_code=exc.status_code, error_code=exc.code, message=exc.message
        )
        await record_rate_limit_outcome(
            db,
            rl_state,
            success=False,
            retry_after_seconds=exc.retry_after_seconds if should_retry else None,
        )
        if exc.status_code == status.HTTP_403_FORBIDDEN:
            prop.has_insufficient_permissions = True
            prop.access_status = GA4PropertyAccessStatus.INSUFFICIENT_PERMISSIONS.value
        db.add(
            GoogleAnalyticsReportExecution(
                id=uuid.uuid4(),
                organization_id=org_id,
                google_analytics_property_db_id=prop.id,
                report_definition_db_id=report_definition_db_id,
                execution_mode=category,
                status=(
                    GA4ReportExecutionStatus.QUOTA_LIMITED.value
                    if exc.status_code == 429
                    else (
                        GA4ReportExecutionStatus.PERMISSION_DENIED.value
                        if exc.status_code == 403
                        else GA4ReportExecutionStatus.FAILED.value
                    )
                ),
                date_range_start=start_date,
                date_range_end=end_date,
                dimensions_json=dimensions,
                metrics_json=metrics,
                property_timezone=prop.time_zone,
                property_currency=prop.currency_code,
                executed_by_user_id=tenant_context.user.id,
                error_code=exc.code,
                sanitized_error=exc.message[:500],
            )
        )
        await db.commit()
        raise

    meta = res.get("metadata", {})
    quota = res.get("quota", {})
    rows = res.get("rows", [])
    thresholded = bool(meta.get("subjectToThresholding", False))
    sampled = bool(meta.get("samplingMetadatas"))
    data_loss = bool(meta.get("dataLossFromOtherRow", False))
    freshness_note = "GA4 standard historical reports carry 24-48h processing latency."
    if thresholded:
        freshness_note += " Google Signals thresholding may suppress low-volume rows."

    exec_row = GoogleAnalyticsReportExecution(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_analytics_property_db_id=prop.id,
        report_definition_db_id=report_definition_db_id,
        execution_mode=category,
        status=GA4ReportExecutionStatus.COMPLETED.value,
        date_range_start=start_date,
        date_range_end=end_date,
        dimensions_json=dimensions,
        metrics_json=metrics,
        row_count=len(rows),
        core_tokens_consumed=int(quota.get("core_tokens_consumed", 1)),
        core_tokens_remaining=quota.get("core_tokens_remaining"),
        subject_to_thresholding=thresholded,
        is_sampled=sampled,
        data_loss_from_other_row=data_loss,
        data_freshness_note=freshness_note[:255],
        property_timezone=prop.time_zone,
        property_currency=prop.currency_code,
        executed_by_user_id=tenant_context.user.id,
    )
    db.add(exec_row)
    await db.flush()

    if persist_records and rows:
        period_start = datetime(start_d.year, start_d.month, start_d.day, tzinfo=timezone.utc)
        period_end = datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=timezone.utc)
        await _persist_report_metrics(
            db,
            organization_id=org_id,
            prop=prop,
            execution_id=exec_row.id,
            category=category,
            rows=rows,
            period_start=period_start,
            period_end=period_end,
            is_realtime=False,
            freshness_note=freshness_note,
            is_thresholded=thresholded,
        )

    await db.commit()
    return {
        "execution_id": str(exec_row.id),
        "property_id": prop.property_id,
        "property_name": prop.display_name,
        "category": category,
        "currency_code": prop.currency_code,
        "time_zone": prop.time_zone,
        "ecommerce_enabled": prop.ecommerce_enabled,
        "date_range": {"start_date": start_date, "end_date": end_date},
        "dimensions": dimensions,
        "metrics": metrics,
        "rows": rows,
        "row_count": len(rows),
        "pagination": {"offset": offset, "limit": row_limit},
        "metadata": meta,
        "quota": quota,
        "freshness_notice": freshness_note,
        "warnings": warnings,
    }


async def execute_realtime_report(
    db: AsyncSession,
    dto: GA4RealtimeReportRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(
        db, organization_id=org_id, property_db_id=dto.google_analytics_property_db_id
    )
    await _enforce_optional_ga4_entitlement(
        db, organization_id=org_id, feature_key="ga4.realtime.requests", units=1
    )
    warnings = validate_custom_report_fields(
        dimensions=dto.dimensions,
        metrics=dto.metrics,
        row_limit=dto.row_limit,
        is_realtime=True,
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=prop.connection_id
    )
    res = await _get_ga4_adapter().run_realtime_report(
        access_token=access_token,
        property_id=prop.property_id,
        dimensions=dto.dimensions,
        metrics=dto.metrics,
        row_limit=dto.row_limit,
    )
    quota = res.get("quota", {})
    rows = res.get("rows", [])
    freshness = "Realtime GA4 Data API v1beta (trailing 30m only; NOT complete historical data)."
    exec_row = GoogleAnalyticsReportExecution(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_analytics_property_db_id=prop.id,
        execution_mode=GA4ReportCategory.REALTIME.value,
        status=GA4ReportExecutionStatus.COMPLETED.value,
        dimensions_json=dto.dimensions,
        metrics_json=dto.metrics,
        row_count=len(rows),
        realtime_tokens_consumed=int(quota.get("realtime_tokens_consumed", 1)),
        realtime_tokens_remaining=quota.get("realtime_tokens_remaining"),
        data_freshness_note=freshness,
        property_timezone=prop.time_zone,
        property_currency=prop.currency_code,
        executed_by_user_id=tenant_context.user.id,
    )
    db.add(exec_row)
    await db.commit()
    return {
        "execution_id": str(exec_row.id),
        "property_id": prop.property_id,
        "property_name": prop.display_name,
        "is_realtime": True,
        "window_minutes": 60 if prop.service_level == "GOOGLE_ANALYTICS_360" else 30,
        "dimensions": dto.dimensions,
        "metrics": dto.metrics,
        "rows": rows,
        "row_count": len(rows),
        "quota": quota,
        "freshness_notice": freshness,
        "warnings": warnings,
    }


async def validate_custom_report_query(
    db: AsyncSession,
    dto: GA4CustomReportValidateRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(
        db, organization_id=org_id, property_db_id=dto.google_analytics_property_db_id
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=prop.connection_id
    )
    if dto.dimension_filter:
        validate_dimension_filter(dto.dimension_filter.model_dump())
    validate_order_bys(
        [o.model_dump() for o in dto.order_bys],
        selected_dimensions=dto.dimensions,
        selected_metrics=dto.metrics,
    )
    return await _get_ga4_adapter().check_report_compatibility(
        access_token=access_token,
        property_id=prop.property_id,
        dimensions=dto.dimensions,
        metrics=dto.metrics,
        custom_dimensions=prop.custom_dimensions_json,
        custom_metrics=prop.custom_metrics_json,
    )


async def create_report_definition(
    db: AsyncSession,
    dto: GA4ReportDefinitionCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAnalyticsReportDefinition:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_CUSTOM_REPORTS_MANAGE.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(
        db, organization_id=org_id, property_db_id=dto.google_analytics_property_db_id
    )
    cnt = (
        await db.execute(
            select(func.count(GoogleAnalyticsReportDefinition.id)).where(
                GoogleAnalyticsReportDefinition.organization_id == org_id,
                GoogleAnalyticsReportDefinition.is_deleted.is_(False),
            )
        )
    ).scalar_one()
    await _enforce_optional_ga4_entitlement(
        db,
        organization_id=org_id,
        feature_key="ga4.custom_reports.max",
        units=1,
        active_count=int(cnt or 0),
    )
    parse_ga4_date_range(dto.date_range_start, dto.date_range_end)
    warnings = validate_custom_report_fields(
        dimensions=dto.dimensions,
        metrics=dto.metrics,
        custom_dimensions=prop.custom_dimensions_json,
        custom_metrics=prop.custom_metrics_json,
        row_limit=dto.row_limit,
    )
    if dto.dimension_filter:
        validate_dimension_filter(dto.dimension_filter.model_dump())
    validate_order_bys(
        [o.model_dump() for o in dto.order_bys],
        selected_dimensions=dto.dimensions,
        selected_metrics=dto.metrics,
    )

    rep_def = GoogleAnalyticsReportDefinition(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_analytics_property_db_id=prop.id,
        name=dto.name,
        description=dto.description,
        report_category=dto.report_category.upper(),
        dimensions_json=dto.dimensions,
        metrics_json=dto.metrics,
        date_range_start=dto.date_range_start,
        date_range_end=dto.date_range_end,
        dimension_filter_json=(dto.dimension_filter.model_dump() if dto.dimension_filter else None),
        order_bys_json=[o.model_dump() for o in dto.order_bys],
        row_limit=dto.row_limit,
        compatibility_verified=True,
        compatibility_warnings_json=warnings,
        is_scheduled=dto.is_scheduled,
        schedule_frequency=dto.schedule_frequency.upper(),
        created_by_user_id=tenant_context.user.id,
    )
    db.add(rep_def)
    await db.commit()
    return rep_def


async def list_report_definitions(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    property_db_id: uuid.UUID | None = None,
) -> list[GoogleAnalyticsReportDefinition]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    stmt = select(GoogleAnalyticsReportDefinition).where(
        GoogleAnalyticsReportDefinition.organization_id == tenant_context.organization.id,
        GoogleAnalyticsReportDefinition.is_deleted.is_(False),
    )
    if property_db_id is not None:
        stmt = stmt.where(
            GoogleAnalyticsReportDefinition.google_analytics_property_db_id == property_db_id
        )
    stmt = stmt.order_by(GoogleAnalyticsReportDefinition.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


async def list_metric_records(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    property_db_id: uuid.UUID | None = None,
    category: str | None = None,
    limit: int = 100,
) -> list[GoogleAnalyticsMetricRecord]:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_VIEW.value)
    stmt = select(GoogleAnalyticsMetricRecord).where(
        GoogleAnalyticsMetricRecord.organization_id == tenant_context.organization.id
    )
    if property_db_id is not None:
        stmt = stmt.where(
            GoogleAnalyticsMetricRecord.google_analytics_property_db_id == property_db_id
        )
    if category is not None:
        stmt = stmt.where(GoogleAnalyticsMetricRecord.report_category == category.upper())
    stmt = stmt.order_by(GoogleAnalyticsMetricRecord.created_at.desc()).limit(limit)
    return list((await db.execute(stmt)).scalars().all())


def _csv_safe(val: Any) -> str:
    s = str(val if val is not None else "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


async def export_metrics_csv(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    property_db_id: uuid.UUID | None = None,
) -> str:
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_EXPORTS_READ.value)
    await _enforce_optional_ga4_entitlement(
        db,
        organization_id=tenant_context.organization.id,
        feature_key="ga4.exports.monthly",
        units=1,
    )
    rows = await list_metric_records(
        db, tenant_context=tenant_context, property_db_id=property_db_id, limit=500
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "provider_key",
            "property_id",
            "report_category",
            "metric_name",
            "metric_value",
            "currency_code",
            "period_start",
            "period_end",
            "dimensions",
            "freshness_note",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                _csv_safe(r.provider_key),
                _csv_safe(r.property_id),
                _csv_safe(r.report_category),
                _csv_safe(r.metric_name),
                _csv_safe(str(r.metric_value)),
                _csv_safe(r.currency_code or ""),
                _csv_safe(r.reporting_period_start.isoformat()),
                _csv_safe(r.reporting_period_end.isoformat()),
                _csv_safe(r.dimensions_json),
                _csv_safe(r.freshness_note),
            ]
        )
    await db.commit()
    return buf.getvalue()


# ── Google Ads Relationship & Cross-Platform SocionAI Summary ───────────────────


async def get_google_ads_attribution_comparison(
    db: AsyncSession,
    *,
    property_db_id: uuid.UUID,
    start_date: str,
    end_date: str,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """
    Combines GA4 session/landing-page attribution metrics with linked SocionAI Google Ads
    campaigns when Admin API googleAdsLinks verification matches connected Google Ads IDs.
    Strictly labels source provenance and refuses to double-count conversions.
    """
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_REPORTS_RUN.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(db, organization_id=org_id, property_db_id=property_db_id)

    ga4_report = await execute_historical_report(
        db,
        property_db_id=prop.id,
        category=GA4ReportCategory.GOOGLE_ADS_ATTRIBUTION.value,
        dimensions=[
            "sessionGoogleAdsCampaignName",
            "sessionGoogleAdsCampaignId",
            "landingPage",
        ],
        metrics=[
            "sessions",
            "engagedSessions",
            "engagementRate",
            "keyEvents",
            "advertiserAdClicks",
            "advertiserAdCost",
        ],
        start_date=start_date,
        end_date=end_date,
        tenant_context=tenant_context,
        row_limit=50,
        persist_records=False,
    )

    from app.modules.integrations.google_ads.models import GoogleAdsAccount, GoogleAdsCampaign

    linked_cids = {
        str(link.get("customerId", "")).replace("-", "")
        for link in (prop.google_ads_links_json or [])
        if link.get("customerId")
    }
    gads_accounts = list(
        (
            await db.execute(
                select(GoogleAdsAccount).where(
                    GoogleAdsAccount.organization_id == org_id,
                    GoogleAdsAccount.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    matched_account_ids = [a.id for a in gads_accounts if a.customer_id in linked_cids]
    gads_campaigns: list[dict[str, Any]] = []
    if matched_account_ids:
        camps = list(
            (
                await db.execute(
                    select(GoogleAdsCampaign).where(
                        GoogleAdsCampaign.organization_id == org_id,
                        GoogleAdsCampaign.google_ads_account_db_id.in_(matched_account_ids),
                        GoogleAdsCampaign.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        for c in camps:
            gads_campaigns.append(
                {
                    "campaign_db_id": str(c.id),
                    "external_campaign_id": c.external_campaign_id,
                    "name": c.name,
                    "channel_type": c.advertising_channel_type,
                    "status": c.campaign_status,
                    "currency_code": c.currency_code,
                    "source": "Google Ads API v26 (SocionAI GoogleAdsCampaign)",
                }
            )

    return {
        "property_id": prop.property_id,
        "property_name": prop.display_name,
        "property_currency": prop.currency_code,
        "linked_google_ads_customer_ids": sorted(linked_cids),
        "is_google_ads_linked": bool(linked_cids),
        "matched_socionai_google_ads_accounts": len(matched_account_ids),
        "socionai_google_ads_campaigns": gads_campaigns,
        "ga4_paid_traffic_rows": ga4_report["rows"],
        "attribution_disclaimer": (
            "Metric provenance is kept separate: Google Ads uses ad-click attribution while GA4 "
            "uses data-driven cross-channel web session attribution. GA4 keyEvents and Google Ads "
            "conversions are never summed into a combined double-counted figure."
        ),
        "quota": ga4_report["quota"],
    }


async def get_cross_platform_summary(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    limit_per_provider: int = 10,
) -> dict[str, Any]:
    """
    Provides normalized source-preserving analytics contracts across all 10 SocionAI providers
    without combining incompatible metric semantics or currencies into false totals.
    """
    _require_permission(tenant_context, Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    now = datetime.now(timezone.utc)
    items: list[dict[str, Any]] = []

    # 1. Google Analytics 4
    ga_stmt = select(GoogleAnalyticsMetricRecord).where(
        GoogleAnalyticsMetricRecord.organization_id == org_id,
        GoogleAnalyticsMetricRecord.is_realtime.is_(False),
    )
    if business_id:
        ga_stmt = ga_stmt.where(GoogleAnalyticsMetricRecord.business_id == business_id)
    ga_rows = list(
        (
            await db.execute(
                ga_stmt.order_by(GoogleAnalyticsMetricRecord.created_at.desc()).limit(
                    limit_per_provider
                )
            )
        )
        .scalars()
        .all()
    )
    for r in ga_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="google_analytics",
                account_or_property_id=r.property_id,
                business_id=r.business_id,
                location_id=r.location_id,
                metric_name=r.metric_name,
                metric_value=str(r.metric_value),
                dimensions=r.dimensions_json,
                reporting_period_start=r.reporting_period_start,
                reporting_period_end=r.reporting_period_end,
                currency_code=r.currency_code,
                retrieved_at=r.retrieved_at,
                freshness_note=r.freshness_note,
                data_source=r.data_source,
            ).model_dump(mode="json")
        )

    # 2. Google Ads
    from app.modules.integrations.google_ads.models import GoogleAdsPerformanceRecord

    gads_rows = list(
        (
            await db.execute(
                select(GoogleAdsPerformanceRecord)
                .where(GoogleAdsPerformanceRecord.organization_id == org_id)
                .order_by(GoogleAdsPerformanceRecord.created_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for gr in gads_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="google_ads",
                account_or_property_id=gr.external_entity_id,
                metric_name="cost_units",
                metric_value=f"{Decimal(gr.cost_micros) / Decimal('1000000'):.6f}",
                dimensions={
                    "entity_level": gr.entity_level,
                    "entity_name": gr.entity_name,
                    "clicks": gr.clicks,
                    "impressions": gr.impressions,
                },
                currency_code=gr.currency_code,
                retrieved_at=gr.updated_at or now,
                freshness_note="Google Ads API v26 GAQL hourly snapshot (currency-isolated).",
                data_source="GOOGLE_ADS_V26_GAQL",
            ).model_dump(mode="json")
        )

    # 3. Google Business Profile
    from app.modules.integrations.gbp.models import GoogleBusinessReview

    gbp_count = (
        await db.execute(
            select(func.count(GoogleBusinessReview.id)).where(
                GoogleBusinessReview.organization_id == org_id
            )
        )
    ).scalar_one()
    items.append(
        CrossPlatformAnalyticsSeriesItemDTO(
            provider_key="google_business_profile",
            account_or_property_id="org_gbp_locations",
            metric_name="reviews_total",
            metric_value=str(int(gbp_count or 0)),
            dimensions={},
            retrieved_at=now,
            freshness_note="GBP Pub/Sub & 300s location review sync.",
            data_source="GBP_API_V1_V4",
        ).model_dump(mode="json")
    )

    # 4 & 5. Meta (Facebook & Instagram)
    from app.modules.integrations.meta.models import MetaInsightSnapshot

    meta_rows = list(
        (
            await db.execute(
                select(MetaInsightSnapshot)
                .where(MetaInsightSnapshot.organization_id == org_id)
                .order_by(MetaInsightSnapshot.captured_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for mr in meta_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key=mr.platform,
                account_or_property_id=mr.external_subject_id,
                business_id=mr.business_id,
                metric_name=mr.metric_name,
                metric_value=str(mr.metric_value),
                dimensions={"subject_type": mr.subject_type, "date": mr.snapshot_date_key},
                retrieved_at=mr.captured_at,
                freshness_note="Meta Graph API v27.0 insights snapshot.",
                data_source="META_GRAPH_V27",
            ).model_dump(mode="json")
        )

    # 6. LinkedIn
    from app.modules.integrations.linkedin.models import LinkedInAnalyticsSnapshot

    li_rows = list(
        (
            await db.execute(
                select(LinkedInAnalyticsSnapshot)
                .where(LinkedInAnalyticsSnapshot.organization_id == org_id)
                .order_by(LinkedInAnalyticsSnapshot.captured_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for lr in li_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="linkedin",
                account_or_property_id=lr.target_urn,
                metric_name="impressions",
                metric_value=str(lr.impressions),
                dimensions={"clicks": lr.clicks, "engagement_rate": lr.engagement_rate},
                reporting_period_start=lr.period_start,
                reporting_period_end=lr.period_end,
                retrieved_at=lr.captured_at,
                freshness_note="LinkedIn Community Management REST 202611 metrics.",
                data_source="LINKEDIN_REST_202611",
            ).model_dump(mode="json")
        )

    # 7. X (Twitter)
    from app.modules.integrations.x.models import XAnalyticsSnapshot

    x_rows = list(
        (
            await db.execute(
                select(XAnalyticsSnapshot)
                .where(XAnalyticsSnapshot.organization_id == org_id)
                .order_by(XAnalyticsSnapshot.created_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for xr in x_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="x",
                account_or_property_id=str(xr.external_tweet_id or xr.x_account_db_id),
                metric_name="impressions",
                metric_value=str(xr.impressions),
                dimensions={"likes": xr.likes, "reposts": xr.reposts},
                reporting_period_start=xr.period_start,
                reporting_period_end=xr.period_end,
                retrieved_at=xr.updated_at or now,
                freshness_note="X API v2 non-public metric snapshot (captured within 30d window).",
                data_source="X_API_V2",
            ).model_dump(mode="json")
        )

    # 8. YouTube
    from app.modules.integrations.youtube.models import YouTubeAnalyticsRecord

    yt_rows = list(
        (
            await db.execute(
                select(YouTubeAnalyticsRecord)
                .where(YouTubeAnalyticsRecord.organization_id == org_id)
                .order_by(YouTubeAnalyticsRecord.created_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for yr in yt_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="youtube",
                account_or_property_id=str(yr.youtube_video_id or yr.channel_db_id),
                metric_name="views",
                metric_value=str(yr.views),
                dimensions={"estimated_minutes_watched": yr.estimated_minutes_watched},
                reporting_period_start=yr.period_start,
                reporting_period_end=yr.period_end,
                retrieved_at=yr.updated_at or now,
                freshness_note="YouTube Analytics API v2 (48-72h lag possible).",
                data_source="YOUTUBE_ANALYTICS_V2",
            ).model_dump(mode="json")
        )

    # 9. Pinterest
    from app.modules.integrations.pinterest.models import PinterestAnalyticsRecord

    pin_rows = list(
        (
            await db.execute(
                select(PinterestAnalyticsRecord)
                .where(PinterestAnalyticsRecord.organization_id == org_id)
                .order_by(PinterestAnalyticsRecord.created_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for pr in pin_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="pinterest",
                account_or_property_id=str(pr.pinterest_pin_id or pr.pinterest_account_db_id),
                metric_name="impressions",
                metric_value=str(pr.impressions),
                dimensions={"outbound_clicks": pr.outbound_clicks, "saves": pr.saves},
                reporting_period_start=pr.period_start,
                reporting_period_end=pr.period_end,
                retrieved_at=pr.updated_at or now,
                freshness_note="Pinterest API v5 polling snapshot.",
                data_source="PINTEREST_API_V5",
            ).model_dump(mode="json")
        )

    # 10. WhatsApp Business
    from app.modules.integrations.whatsapp.models import WhatsAppAnalyticsRecord

    wa_rows = list(
        (
            await db.execute(
                select(WhatsAppAnalyticsRecord)
                .where(WhatsAppAnalyticsRecord.organization_id == org_id)
                .order_by(WhatsAppAnalyticsRecord.created_at.desc())
                .limit(limit_per_provider)
            )
        )
        .scalars()
        .all()
    )
    for wr in wa_rows:
        items.append(
            CrossPlatformAnalyticsSeriesItemDTO(
                provider_key="whatsapp_business",
                account_or_property_id=str(wr.whatsapp_account_db_id),
                metric_name="delivered_messages",
                metric_value=str(wr.delivered_count),
                dimensions={"pricing_category": wr.pricing_category, "volume": wr.volume},
                reporting_period_start=wr.period_start,
                reporting_period_end=wr.period_end,
                currency_code="USD",
                retrieved_at=wr.updated_at or now,
                freshness_note="Meta WhatsApp Cloud API v25.0 pricing_analytics.",
                data_source="WHATSAPP_CLOUD_V25_PRICING",
            ).model_dump(mode="json")
        )

    return {
        "providers_covered": [
            "google_analytics",
            "google_ads",
            "google_business_profile",
            "facebook",
            "instagram",
            "linkedin",
            "x",
            "youtube",
            "pinterest",
            "whatsapp_business",
        ],
        "records": items,
        "aggregation_policy": (
            "Cross-provider metrics preserve native definitions, windows, and currencies; SocionAI "
            "never adds distinct provider concepts into misleading universal totals."
        ),
    }


# ── Synchronization & Explicit Admin Configuration Guard ─────────────────────


async def sync_property(
    db: AsyncSession, *, property_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    _require_permission(tenant_context, Permission.INTEGRATIONS_SYNC.value)
    org_id = tenant_context.organization.id
    prop = await _get_property(db, organization_id=org_id, property_db_id=property_db_id)
    now = datetime.now(timezone.utc)
    end_d = now.date()
    start_d = end_d - timedelta(days=7)
    res = await execute_historical_report(
        db,
        property_db_id=prop.id,
        category=GA4ReportCategory.STANDARD.value,
        dimensions=["date", "sessionDefaultChannelGroup"],
        metrics=["activeUsers", "newUsers", "sessions", "screenPageViews", "keyEvents"],
        start_date=start_d.isoformat(),
        end_date=end_d.isoformat(),
        tenant_context=tenant_context,
        row_limit=100,
        persist_records=True,
    )
    prop.last_synced_at = now
    prop.next_sync_at = now + timedelta(seconds=prop.sync_interval_seconds)
    ckpt = (
        await db.execute(
            select(GoogleAnalyticsSyncCheckpoint).where(
                GoogleAnalyticsSyncCheckpoint.organization_id == org_id,
                GoogleAnalyticsSyncCheckpoint.google_analytics_property_db_id == prop.id,
                GoogleAnalyticsSyncCheckpoint.sync_scope == "HISTORICAL",
            )
        )
    ).scalar_one_or_none()
    if ckpt is None:
        ckpt = GoogleAnalyticsSyncCheckpoint(
            id=uuid.uuid4(),
            organization_id=org_id,
            google_analytics_property_db_id=prop.id,
            sync_scope="HISTORICAL",
            status="READY",
            last_synced_date=end_d.isoformat(),
            last_synced_at=now,
            next_sync_at=prop.next_sync_at,
            core_tokens_used_today=int(res["quota"].get("core_tokens_consumed", 1)),
        )
        db.add(ckpt)
    else:
        ckpt.status = "READY"
        ckpt.last_synced_date = end_d.isoformat()
        ckpt.last_synced_at = now
        ckpt.next_sync_at = prop.next_sync_at
        ckpt.core_tokens_used_today += int(res["quota"].get("core_tokens_consumed", 1))
    await db.commit()
    return {
        "property_id": prop.property_id,
        "synced_rows": res["row_count"],
        "last_synced_at": now.isoformat(),
        "freshness_notice": res["freshness_notice"],
    }


async def sync_due_ga4_properties_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    props = list(
        (
            await db.execute(
                select(GoogleAnalyticsProperty).where(
                    GoogleAnalyticsProperty.organization_id == organization_id,
                    GoogleAnalyticsProperty.is_deleted.is_(False),
                    GoogleAnalyticsProperty.has_insufficient_permissions.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    synced = 0
    errors = 0
    adapter = _get_ga4_adapter()
    end_d = now.date()
    start_d = end_d - timedelta(days=2)
    for prop in props:
        if prop.next_sync_at and prop.next_sync_at > now:
            continue
        try:
            _, token = await _get_connection_and_valid_token(
                db, organization_id=organization_id, connection_id=prop.connection_id
            )
            rep = await adapter.run_report(
                access_token=token,
                property_id=prop.property_id,
                dimensions=["date", "sessionDefaultChannelGroup"],
                metrics=["activeUsers", "sessions", "screenPageViews", "keyEvents"],
                start_date=start_d.isoformat(),
                end_date=end_d.isoformat(),
                row_limit=50,
            )
            prop.last_synced_at = now
            prop.next_sync_at = now + timedelta(seconds=prop.sync_interval_seconds)
            if rep.get("rows"):
                exec_row = GoogleAnalyticsReportExecution(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    google_analytics_property_db_id=prop.id,
                    execution_mode=GA4ReportCategory.STANDARD.value,
                    status=GA4ReportExecutionStatus.COMPLETED.value,
                    date_range_start=start_d.isoformat(),
                    date_range_end=end_d.isoformat(),
                    dimensions_json=["date", "sessionDefaultChannelGroup"],
                    metrics_json=["activeUsers", "sessions", "screenPageViews", "keyEvents"],
                    row_count=len(rep["rows"]),
                    property_timezone=prop.time_zone,
                    property_currency=prop.currency_code,
                )
                db.add(exec_row)
                await db.flush()
                await _persist_report_metrics(
                    db,
                    organization_id=organization_id,
                    prop=prop,
                    execution_id=exec_row.id,
                    category=GA4ReportCategory.STANDARD.value,
                    rows=rep["rows"],
                    period_start=datetime(
                        start_d.year, start_d.month, start_d.day, tzinfo=timezone.utc
                    ),
                    period_end=datetime(
                        end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=timezone.utc
                    ),
                    is_realtime=False,
                    freshness_note="Scheduled Celery GA4 sync snapshot.",
                    is_thresholded=False,
                )
            synced += 1
        except Exception as exc:
            errors += 1
            logger.warning(f"GA4 sync failed prop={prop.property_id}: {type(exc).__name__}")
    await db.commit()
    return {"organization_id": str(organization_id), "synced_properties": synced, "errors": errors}


async def guard_admin_mutation_request(
    db: AsyncSession,
    *,
    property_db_id: uuid.UUID,
    dto: GA4AdminConfigMutateRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """Explicit safety gate rejecting automatic or unconfirmed GA4 property config changes."""
    _require_permission(tenant_context, Permission.GOOGLE_ANALYTICS_ADMIN_READ.value)
    prop = await _get_property(
        db, organization_id=tenant_context.organization.id, property_db_id=property_db_id
    )
    conn = (
        await db.execute(
            select(IntegrationConnection).where(IntegrationConnection.id == prop.connection_id)
        )
    ).scalar_one_or_none()
    scopes = _extract_scope_names(conn, default=[GA4_SCOPE_READONLY])
    validate_admin_mutation_guard(
        granted_scopes=scopes, confirm_admin_change=dto.confirm_admin_change
    )
    return {
        "property_id": prop.property_id,
        "action": dto.action,
        "status": "AUTHORIZED_REQUIRES_ADMIN_CONSOLE_EXECUTION",
    }
