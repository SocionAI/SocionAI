"""
Google Ads API v26 Domain Service Layer.
Coordinates RBAC, Multi-Tenant & Business/Branch Isolation, AES-256-GCM Token Vault + Refresh,
MCC Manager Hierarchy (login-customer-id), Channel/Bidding/RSA/Keyword Compatibility,
Spend-Affecting Confirmation & Approval Workflows, Micros Budget Ceilings, Read-Only Conversion
Action Discovery, Single-Currency GAQL Reporting, SocionAI Cross-Channel Integration & Audit Logs.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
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
    ValidationException,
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
from app.modules.integrations.google_ads.adapter import GoogleAdsAdapter
from app.modules.integrations.google_ads.client import GoogleAdsProviderException
from app.modules.integrations.google_ads.models import (
    GoogleAdsAccount,
    GoogleAdsAd,
    GoogleAdsAdGroup,
    GoogleAdsApprovalStatus,
    GoogleAdsBudget,
    GoogleAdsBusinessMapping,
    GoogleAdsCampaign,
    GoogleAdsConversionAction,
    GoogleAdsEntityStatus,
    GoogleAdsKeyword,
    GoogleAdsPerformanceRecord,
    GoogleAdsSyncCheckpoint,
)
from app.modules.integrations.google_ads.schemas import (
    GoogleAdsAdCreateRequestDTO,
    GoogleAdsAdGroupCreateRequestDTO,
    GoogleAdsAdGroupUpdateRequestDTO,
    GoogleAdsBudgetCreateRequestDTO,
    GoogleAdsBudgetResponseDTO,
    GoogleAdsBudgetUpdateRequestDTO,
    GoogleAdsCampaignCreateRequestDTO,
    GoogleAdsCampaignResponseDTO,
    GoogleAdsCampaignUpdateRequestDTO,
    GoogleAdsKeywordCreateRequestDTO,
    GoogleAdsKeywordUpdateRequestDTO,
    GoogleAdsMappingCreateRequestDTO,
    GoogleAdsPerformanceRecordResponseDTO,
    GoogleAdsReportQueryRequestDTO,
    GoogleAdsSpendConfirmationDTO,
)
from app.modules.integrations.google_ads.validators import (
    GOOGLE_ADS_DEFAULT_SCOPES,
    GOOGLE_ADS_SCOPE_ADWORDS,
    get_optional_developer_token_from_env,
    micros_to_decimal_str,
    normalize_customer_id,
    validate_ad_group_for_campaign,
    validate_ad_payload,
    validate_campaign_configuration,
    validate_keyword_operation,
    validate_report_query,
    validate_spend_confirmation,
    validate_targeting_payload,
)
from app.modules.integrations.models import (
    BusinessIntegrationMapping,
    ConnectionLifecycleStatus,
    ExternalAccount,
    IntegrationConnection,
    ProviderKey,
)
from app.modules.integrations.resilience import (
    check_and_consume_rate_limit,
    classify_provider_error,
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService

logger = get_logger("socionai.integrations.google_ads.service")


def _get_google_ads_adapter(*, force_sandbox: bool = False) -> GoogleAdsAdapter:
    settings = get_settings()
    is_sandbox = (
        force_sandbox
        or settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )
    return GoogleAdsAdapter(sandbox_mode=is_sandbox)


async def _enforce_optional_google_ads_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    active_count: int | None = None,
) -> None:
    """Enforces Prompt 15 SaaS quota only when active subscription enables the feature."""
    now = datetime.now(timezone.utc)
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
        return
    pf = (
        await db.execute(
            select(PlanFeature).where(
                PlanFeature.plan_id == sub.plan_id,
                PlanFeature.feature_key == feature_key,
            )
        )
    ).scalar_one_or_none()
    if pf is None:
        return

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
                f"Active Google Ads quota exceeded for '{feature_key}' ({active_count}/{decision.allowance}).",
                feature_key=feature_key,
                allowance=decision.allowance,
                consumed=active_count,
            )
    elif units > 0 and active_count is None:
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
                metadata_payload={"event": "google_ads_operation"},
            )
        )
        await db.flush()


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
            message="Active Google Ads OAuth connection required.",
            code="GOOGLE_ADS_CONNECTION_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    vault = TokenVaultService()
    bundle = await vault.retrieve_credentials(
        db, connection_id=conn.id, organization_id=organization_id
    )
    if bundle is None:
        raise BasePlatformException(
            message="Google Ads credentials not found in encrypted vault.",
            code="GOOGLE_ADS_CREDENTIALS_MISSING",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    now = datetime.now(timezone.utc)
    needs_refresh = conn.token_expires_at is not None and conn.token_expires_at <= now + timedelta(
        minutes=5
    )
    if needs_refresh and bundle.refresh_token:
        oauth_cfg = await int_services._resolve_oauth_config(db, conn.provider_id)
        client_id, client_secret = int_services._resolve_oauth_client_secrets(oauth_cfg)
        try:
            refreshed = await _get_google_ads_adapter().refresh_token(
                provider_key=ProviderKey.GOOGLE_ADS.value,
                token_url=oauth_cfg.token_url,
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
        except GoogleAdsProviderException as exc:
            conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            conn.reauthorization_required_at = now
            conn.sanitized_last_error = exc.message[:500]
            await db.commit()
            raise
    return conn, bundle.access_token


async def _get_account(
    db: AsyncSession, *, organization_id: uuid.UUID, account_db_id: uuid.UUID
) -> GoogleAdsAccount:
    acct = (
        await db.execute(
            select(GoogleAdsAccount).where(
                GoogleAdsAccount.id == account_db_id,
                GoogleAdsAccount.organization_id == organization_id,
                GoogleAdsAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if acct is None:
        raise ResourceNotFoundException("GoogleAdsAccount", str(account_db_id))
    return acct


async def _effective_budget_ceiling_micros(
    db: AsyncSession, *, organization_id: uuid.UUID, account_db_id: uuid.UUID
) -> int:
    settings = get_settings()
    global_cap = settings.GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS
    mapping_caps = list(
        (
            await db.execute(
                select(GoogleAdsBusinessMapping.max_daily_budget_micros).where(
                    GoogleAdsBusinessMapping.organization_id == organization_id,
                    GoogleAdsBusinessMapping.google_ads_account_db_id == account_db_id,
                    GoogleAdsBusinessMapping.is_active.is_(True),
                    GoogleAdsBusinessMapping.max_daily_budget_micros.is_not(None),
                )
            )
        )
        .scalars()
        .all()
    )
    caps = [int(c) for c in mapping_caps if c is not None]
    if not caps:
        return global_cap
    return min(global_cap, *caps)


def serialize_budget_dto(b: GoogleAdsBudget) -> GoogleAdsBudgetResponseDTO:
    dto = GoogleAdsBudgetResponseDTO.model_validate(b)
    dto.amount_formatted = micros_to_decimal_str(b.amount_micros)
    return dto


def serialize_campaign_dto(c: GoogleAdsCampaign) -> GoogleAdsCampaignResponseDTO:
    dto = GoogleAdsCampaignResponseDTO.model_validate(c)
    dto.daily_budget_formatted = micros_to_decimal_str(c.daily_budget_micros)
    return dto


def serialize_perf_dto(r: GoogleAdsPerformanceRecord) -> GoogleAdsPerformanceRecordResponseDTO:
    dto = GoogleAdsPerformanceRecordResponseDTO.model_validate(r)
    dto.cost_formatted = micros_to_decimal_str(r.cost_micros)
    return dto


# ── Account Discovery, Mapping, Health & Disconnect ───────────────────────────


async def discover_accounts(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
    login_customer_id: str | None = None,
) -> list[GoogleAdsAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    org_id = tenant_context.organization.id
    conn, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=connection_id
    )
    scopes = list(conn.metadata_json.get("granted_scopes") or []) or list(GOOGLE_ADS_DEFAULT_SCOPES)
    if scopes and GOOGLE_ADS_SCOPE_ADWORDS not in scopes:
        raise PermissionDeniedException(GOOGLE_ADS_SCOPE_ADWORDS)

    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=conn.provider_id,
        provider_key=ProviderKey.GOOGLE_ADS.value,
        connection_id=conn.id,
        max_requests_per_window=60,
        window_seconds=60,
    )
    adapter = _get_google_ads_adapter()
    try:
        items = await adapter.discover_hierarchy(
            access_token=access_token, login_customer_id=login_customer_id
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
    except GoogleAdsProviderException as exc:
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
    settings = get_settings()
    out: list[GoogleAdsAccount] = []
    for item in items:
        cid = normalize_customer_id(item["customer_id"])
        ext_acc = (
            await db.execute(
                select(ExternalAccount).where(
                    ExternalAccount.connection_id == conn.id,
                    ExternalAccount.provider_account_id == cid,
                )
            )
        ).scalar_one_or_none()
        if ext_acc is None:
            ext_acc = ExternalAccount(
                id=uuid.uuid4(),
                organization_id=org_id,
                connection_id=conn.id,
                provider_account_id=cid,
                account_name=item["resource_name"],
                display_name=item["descriptive_name"],
                account_type="GOOGLE_ADS_MCC" if item["is_manager"] else "GOOGLE_ADS_CUSTOMER",
                status=item["account_status"],
                granted_scopes=scopes,
                provider_metadata=item,
                last_discovered_at=now,
            )
            db.add(ext_acc)
            await db.flush()
        else:
            ext_acc.display_name = item["descriptive_name"]
            ext_acc.status = item["account_status"]
            ext_acc.provider_metadata = item
            ext_acc.last_discovered_at = now

        acct = (
            await db.execute(
                select(GoogleAdsAccount).where(
                    GoogleAdsAccount.organization_id == org_id,
                    GoogleAdsAccount.customer_id == cid,
                )
            )
        ).scalar_one_or_none()
        if acct is None:
            current_cnt = (
                await db.execute(
                    select(func.count())
                    .select_from(GoogleAdsAccount)
                    .where(
                        GoogleAdsAccount.organization_id == org_id,
                        GoogleAdsAccount.is_deleted.is_(False),
                    )
                )
            ).scalar() or 0
            await _enforce_optional_google_ads_entitlement(
                db,
                organization_id=org_id,
                feature_key="google_ads.accounts.max",
                units=1,
                active_count=current_cnt,
            )
            acct = GoogleAdsAccount(
                id=uuid.uuid4(),
                organization_id=org_id,
                connection_id=conn.id,
                external_account_id=ext_acc.id,
                customer_id=cid,
                resource_name=item["resource_name"],
                descriptive_name=item["descriptive_name"],
                is_manager=bool(item["is_manager"]),
                manager_customer_id=item.get("manager_customer_id"),
                login_customer_id=item.get("login_customer_id"),
                hierarchy_level=int(item.get("hierarchy_level") or 0),
                currency_code=item["currency_code"],
                time_zone=item["time_zone"],
                account_status=item["account_status"],
                is_test_account=bool(item.get("is_test_account", True)),
                billing_configured=bool(item.get("billing_configured", False)),
                project_access_level=settings.GOOGLE_ADS_PROJECT_ACCESS_LEVEL,
                sync_interval_seconds=settings.GOOGLE_ADS_DEFAULT_SYNC_INTERVAL_SECONDS,
                last_synced_at=now,
                next_sync_at=now
                + timedelta(seconds=settings.GOOGLE_ADS_DEFAULT_SYNC_INTERVAL_SECONDS),
                granted_scopes_json=scopes,
                raw_metadata=item,
            )
            db.add(acct)
        else:
            acct.connection_id = conn.id
            acct.external_account_id = ext_acc.id
            acct.descriptive_name = item["descriptive_name"]
            acct.is_manager = bool(item["is_manager"])
            acct.manager_customer_id = item.get("manager_customer_id")
            acct.login_customer_id = login_customer_id or item.get("login_customer_id")
            acct.currency_code = item["currency_code"]
            acct.time_zone = item["time_zone"]
            acct.account_status = item["account_status"]
            acct.is_test_account = bool(item.get("is_test_account", True))
            acct.billing_configured = bool(item.get("billing_configured", False))
            acct.project_access_level = settings.GOOGLE_ADS_PROJECT_ACCESS_LEVEL
            acct.is_deleted = False
            acct.deleted_at = None
            acct.last_synced_at = now
            acct.raw_metadata = item
        await db.flush()
        out.append(acct)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:accounts_discovered",
        resource_type="google_ads_account",
        resource_id=str(conn.id),
        payload={
            "discovered_count": len(out),
            "access_tier": settings.GOOGLE_ADS_PROJECT_ACCESS_LEVEL,
        },
    )
    await db.commit()
    for a in out:
        await db.refresh(a)
    return out


async def complete_google_ads_oauth_callback(
    db: AsyncSession,
    *,
    state: str,
    code: str | None,
    error: str | None,
    error_description: str | None,
    login_customer_id: str | None,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.GOOGLE_ADS.value,
        state=state,
        code=code,
        error=error,
        error_description=error_description,
        tenant_context=tenant_context,
    )
    conn = res.get("connection")
    accounts: list[GoogleAdsAccount] = []
    if conn is not None:
        accounts = await discover_accounts(
            db,
            connection_id=conn.id,
            tenant_context=tenant_context,
            login_customer_id=login_customer_id,
        )
    return {"oauth": res, "accounts": accounts}


async def check_account_health(
    db: AsyncSession, *, account_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    org_id = tenant_context.organization.id
    acct = await _get_account(db, organization_id=org_id, account_db_id=account_db_id)
    conn, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    health = await _get_google_ads_adapter().validate_connection(
        provider_key=ProviderKey.GOOGLE_ADS.value,
        access_token=access_token,
        token_expires_at=conn.token_expires_at,
    )
    return {
        "account_id": str(acct.id),
        "customer_id": acct.customer_id,
        "account_status": acct.account_status,
        "healthy": health.healthy and acct.account_status == "ENABLED",
        "status": health.status,
        "token_valid": health.token_valid,
        "message": health.sanitized_message,
        "project_access_level": acct.project_access_level,
        "checked_at": health.checked_at,
    }


async def disconnect_account(
    db: AsyncSession, *, account_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    acct = await _get_account(db, organization_id=org_id, account_db_id=account_db_id)
    acct.is_deleted = True
    acct.deleted_at = datetime.now(timezone.utc)
    acct.account_status = "CANCELED"

    mappings = list(
        (
            await db.execute(
                select(GoogleAdsBusinessMapping).where(
                    GoogleAdsBusinessMapping.organization_id == org_id,
                    GoogleAdsBusinessMapping.google_ads_account_db_id == acct.id,
                )
            )
        )
        .scalars()
        .all()
    )
    for m in mappings:
        m.is_active = False

    await int_services.disconnect_connection(db, acct.connection_id, tenant_context)
    return {"disconnected": True, "account_id": str(acct.id), "customer_id": acct.customer_id}


async def create_mapping(
    db: AsyncSession,
    dto: GoogleAdsMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsBusinessMapping:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=dto.google_ads_account_db_id
    )
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
        location_id=dto.location_id,
    )
    settings = get_settings()
    if (
        dto.max_daily_budget_micros is not None
        and dto.max_daily_budget_micros > settings.GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS
    ):
        raise ValidationException(
            f"Per-business daily budget cap cannot exceed platform guardrail ({micros_to_decimal_str(settings.GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS)})."
        )

    int_map = None
    if acct.external_account_id is not None:
        int_map = BusinessIntegrationMapping(
            id=uuid.uuid4(),
            organization_id=org_id,
            connection_id=acct.connection_id,
            external_account_id=acct.external_account_id,
            business_id=dto.business_id,
            location_id=dto.location_id,
            mapped_by_user_id=tenant_context.user.id,
            is_active=True,
        )
        db.add(int_map)
        await db.flush()

    mapping = GoogleAdsBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        google_ads_account_db_id=acct.id,
        integration_mapping_id=int_map.id if int_map else None,
        max_daily_budget_micros=dto.max_daily_budget_micros,
        is_active=True,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(mapping)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:account_mapped",
        resource_type="google_ads_business_mapping",
        resource_id=str(mapping.id),
        payload={
            "customer_id": acct.customer_id,
            "location_id": str(dto.location_id) if dto.location_id else None,
        },
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


# ── Budgets & Spend Safeguards ────────────────────────────────────────────────


async def create_budget(
    db: AsyncSession,
    dto: GoogleAdsBudgetCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsBudget:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value)
    org_id = tenant_context.organization.id
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=dto.google_ads_account_db_id
    )
    if acct.is_manager:
        raise ValidationException(
            "Budgets belong to Client Customer accounts, not MCC Manager accounts."
        )
    max_cap = await _effective_budget_ceiling_micros(
        db, organization_id=org_id, account_db_id=acct.id
    )
    validate_spend_confirmation(
        is_spend_affecting=True,
        confirm_spend_action=dto.confirm_spend_action,
        amount_micros=dto.amount_micros,
        max_ceiling_micros=max_cap,
        action_label="creating a Google Ads daily campaign budget",
    )
    conn, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=conn.provider_id,
        provider_key=ProviderKey.GOOGLE_ADS.value,
        connection_id=conn.id,
    )
    try:
        remote = await _get_google_ads_adapter().upsert_budget_remote(
            customer_id=acct.customer_id,
            login_customer_id=acct.login_customer_id,
            access_token=access_token,
            name=dto.name,
            amount_micros=dto.amount_micros,
            delivery_method=dto.delivery_method,
            explicitly_shared=dto.explicitly_shared,
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
    except GoogleAdsProviderException as exc:
        await record_rate_limit_outcome(
            db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
        )
        raise

    now = datetime.now(timezone.utc)
    budget = GoogleAdsBudget(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_ads_account_db_id=acct.id,
        external_budget_id=remote["external_budget_id"],
        budget_resource_name=remote["resource_name"],
        name=dto.name,
        amount_micros=dto.amount_micros,
        currency_code=acct.currency_code,
        delivery_method=dto.delivery_method,
        explicitly_shared=dto.explicitly_shared,
        last_confirmed_by_user_id=tenant_context.user.id,
        last_confirmed_at=now,
    )
    db.add(budget)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:budget_created",
        resource_type="google_ads_budget",
        resource_id=str(budget.id),
        payload={"amount_micros": dto.amount_micros, "currency": acct.currency_code},
    )
    await db.commit()
    await db.refresh(budget)
    return budget


async def update_budget(
    db: AsyncSession,
    *,
    budget_db_id: uuid.UUID,
    dto: GoogleAdsBudgetUpdateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsBudget:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value)
    org_id = tenant_context.organization.id
    budget = (
        await db.execute(
            select(GoogleAdsBudget).where(
                GoogleAdsBudget.id == budget_db_id,
                GoogleAdsBudget.organization_id == org_id,
                GoogleAdsBudget.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if budget is None:
        raise ResourceNotFoundException("GoogleAdsBudget", str(budget_db_id))
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=budget.google_ads_account_db_id
    )

    new_micros = dto.amount_micros if dto.amount_micros is not None else budget.amount_micros
    is_increase = new_micros > budget.amount_micros
    max_cap = await _effective_budget_ceiling_micros(
        db, organization_id=org_id, account_db_id=acct.id
    )
    validate_spend_confirmation(
        is_spend_affecting=is_increase,
        confirm_spend_action=dto.confirm_spend_action,
        amount_micros=new_micros,
        max_ceiling_micros=max_cap,
        action_label="increasing a Google Ads daily campaign budget",
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    await _get_google_ads_adapter().upsert_budget_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        name=dto.name or budget.name,
        amount_micros=new_micros,
        delivery_method=budget.delivery_method,
        explicitly_shared=budget.explicitly_shared,
        existing_resource_name=budget.budget_resource_name,
    )
    if dto.name:
        budget.name = dto.name
    budget.amount_micros = new_micros
    budget.last_confirmed_by_user_id = tenant_context.user.id
    budget.last_confirmed_at = datetime.now(timezone.utc)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:budget_updated",
        resource_type="google_ads_budget",
        resource_id=str(budget.id),
        payload={"amount_micros": new_micros, "currency": budget.currency_code},
    )
    await db.commit()
    await db.refresh(budget)
    return budget


# ── Campaign Lifecycle & Spend Safety ─────────────────────────────────────────


async def create_campaign(
    db: AsyncSession,
    dto: GoogleAdsCampaignCreateRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> GoogleAdsCampaign:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    if idempotency_key:
        existing = (
            await db.execute(
                select(GoogleAdsCampaign).where(
                    GoogleAdsCampaign.organization_id == org_id,
                    GoogleAdsCampaign.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    acct = await _get_account(
        db, organization_id=org_id, account_db_id=dto.google_ads_account_db_id
    )
    if acct.is_manager:
        raise ValidationException(
            "Google Ads MCC Manager accounts cannot serve ads directly. Select a child customer account."
        )
    if acct.account_status != "ENABLED":
        raise ValidationException(
            f"Google Ads account '{acct.customer_id}' is {acct.account_status}."
        )

    if dto.business_id:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value,
            location_id=dto.location_id,
        )

    validate_campaign_configuration(
        channel_type=dto.advertising_channel_type,
        bidding_strategy_type=dto.bidding_strategy_type,
        contains_eu_political_advertising=dto.contains_eu_political_advertising,
        target_cpa_micros=dto.target_cpa_micros,
        target_roas=dto.target_roas,
        network_settings=dto.network_settings,
        start_date=dto.start_date,
        end_date=dto.end_date,
    )
    clean_targeting = validate_targeting_payload(
        channel_type=dto.advertising_channel_type, targeting=dto.targeting
    )
    max_cap = await _effective_budget_ceiling_micros(
        db, organization_id=org_id, account_db_id=acct.id
    )
    # Activating immediately requires BOTH budget approval permission AND explicit confirmation
    if dto.activate_immediately:
        if not tenant_context.has_permission(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value):
            raise PermissionDeniedException(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value)
    validate_spend_confirmation(
        is_spend_affecting=dto.activate_immediately,
        confirm_spend_action=dto.confirm_spend_action,
        amount_micros=dto.daily_budget_micros,
        max_ceiling_micros=max_cap,
        action_label="activating a live Google Ads campaign immediately",
    )

    active_camp_cnt = (
        await db.execute(
            select(func.count())
            .select_from(GoogleAdsCampaign)
            .where(
                GoogleAdsCampaign.organization_id == org_id,
                GoogleAdsCampaign.is_deleted.is_(False),
            )
        )
    ).scalar() or 0
    await _enforce_optional_google_ads_entitlement(
        db,
        organization_id=org_id,
        feature_key="google_ads.campaigns.max",
        units=1,
        active_count=active_camp_cnt,
    )

    conn, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    adapter = _get_google_ads_adapter()
    now = datetime.now(timezone.utc)

    budget_row: GoogleAdsBudget | None = None
    if dto.budget_db_id is not None:
        budget_row = (
            await db.execute(
                select(GoogleAdsBudget).where(
                    GoogleAdsBudget.id == dto.budget_db_id,
                    GoogleAdsBudget.organization_id == org_id,
                    GoogleAdsBudget.google_ads_account_db_id == acct.id,
                    GoogleAdsBudget.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if budget_row is None:
            raise ResourceNotFoundException("GoogleAdsBudget", str(dto.budget_db_id))
    else:
        b_res = await adapter.upsert_budget_remote(
            customer_id=acct.customer_id,
            login_customer_id=acct.login_customer_id,
            access_token=access_token,
            name=f"{dto.name} Daily Budget",
            amount_micros=dto.daily_budget_micros,
            delivery_method="STANDARD",
            explicitly_shared=False,
        )
        budget_row = GoogleAdsBudget(
            id=uuid.uuid4(),
            organization_id=org_id,
            google_ads_account_db_id=acct.id,
            external_budget_id=b_res["external_budget_id"],
            budget_resource_name=b_res["resource_name"],
            name=f"{dto.name} Daily Budget",
            amount_micros=dto.daily_budget_micros,
            currency_code=acct.currency_code,
            delivery_method="STANDARD",
            explicitly_shared=False,
            last_confirmed_by_user_id=tenant_context.user.id if dto.confirm_spend_action else None,
            last_confirmed_at=now if dto.confirm_spend_action else None,
        )
        db.add(budget_row)
        await db.flush()

    target_status = (
        GoogleAdsEntityStatus.ENABLED.value
        if dto.activate_immediately
        else GoogleAdsEntityStatus.PAUSED.value
    )
    remote_payload: dict[str, Any] = {
        "name": dto.name,
        "status": target_status,
        "advertisingChannelType": dto.advertising_channel_type,
        "campaignBudget": budget_row.budget_resource_name,
        "containsEuPoliticalAdvertising": dto.contains_eu_political_advertising,
        "biddingStrategyType": dto.bidding_strategy_type,
    }
    if dto.advertising_channel_sub_type:
        remote_payload["advertisingChannelSubType"] = dto.advertising_channel_sub_type
    if dto.start_date:
        remote_payload["startDate"] = dto.start_date
    if dto.end_date:
        remote_payload["endDate"] = dto.end_date

    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=conn.provider_id,
        provider_key=ProviderKey.GOOGLE_ADS.value,
        connection_id=conn.id,
    )
    try:
        c_res = await adapter.mutate_campaign_remote(
            customer_id=acct.customer_id,
            login_customer_id=acct.login_customer_id,
            access_token=access_token,
            payload=remote_payload,
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
    except GoogleAdsProviderException as exc:
        await record_rate_limit_outcome(
            db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
        )
        raise

    camp = GoogleAdsCampaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_ads_account_db_id=acct.id,
        budget_db_id=budget_row.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        socionai_campaign_ref=dto.socionai_campaign_ref,
        external_campaign_id=c_res["external_campaign_id"],
        resource_name=c_res["resource_name"],
        name=dto.name,
        advertising_channel_type=dto.advertising_channel_type,
        advertising_channel_sub_type=dto.advertising_channel_sub_type,
        campaign_status=target_status,
        serving_status=c_res.get("serving_status") or "NONE",
        approval_state=(
            GoogleAdsApprovalStatus.APPROVED.value
            if dto.activate_immediately
            else GoogleAdsApprovalStatus.PENDING_APPROVAL.value
        ),
        approved_by_user_id=tenant_context.user.id if dto.activate_immediately else None,
        approved_at=now if dto.activate_immediately else None,
        spend_confirmed_by_user_id=tenant_context.user.id if dto.confirm_spend_action else None,
        spend_confirmed_at=now if dto.confirm_spend_action else None,
        contains_eu_political_advertising=dto.contains_eu_political_advertising,
        bidding_strategy_type=dto.bidding_strategy_type,
        target_cpa_micros=dto.target_cpa_micros,
        target_roas=dto.target_roas,
        daily_budget_micros=budget_row.amount_micros,
        currency_code=acct.currency_code,
        start_date=dto.start_date,
        end_date=dto.end_date,
        network_settings_json=dto.network_settings,
        targeting_json=clean_targeting,
        idempotency_key=idempotency_key,
        last_synced_at=now,
    )
    db.add(camp)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:campaign_created",
        resource_type="google_ads_campaign",
        resource_id=str(camp.id),
        payload={
            "channel_type": dto.advertising_channel_type,
            "campaign_status": target_status,
            "daily_budget_micros": budget_row.amount_micros,
            "currency": acct.currency_code,
        },
    )
    await db.commit()
    await db.refresh(camp)
    return camp


async def _get_campaign(
    db: AsyncSession, *, organization_id: uuid.UUID, campaign_db_id: uuid.UUID
) -> GoogleAdsCampaign:
    camp = (
        await db.execute(
            select(GoogleAdsCampaign).where(
                GoogleAdsCampaign.id == campaign_db_id,
                GoogleAdsCampaign.organization_id == organization_id,
                GoogleAdsCampaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("GoogleAdsCampaign", str(campaign_db_id))
    return camp


async def update_campaign(
    db: AsyncSession,
    *,
    campaign_db_id: uuid.UUID,
    dto: GoogleAdsCampaignUpdateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsCampaign:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    camp = await _get_campaign(db, organization_id=org_id, campaign_db_id=campaign_db_id)
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=camp.google_ads_account_db_id
    )

    new_bid = dto.bidding_strategy_type or camp.bidding_strategy_type
    validate_campaign_configuration(
        channel_type=camp.advertising_channel_type,
        bidding_strategy_type=new_bid,
        contains_eu_political_advertising=camp.contains_eu_political_advertising,
        target_cpa_micros=dto.target_cpa_micros
        if dto.target_cpa_micros is not None
        else camp.target_cpa_micros,
        target_roas=dto.target_roas if dto.target_roas is not None else camp.target_roas,
        network_settings=dto.network_settings
        if dto.network_settings is not None
        else camp.network_settings_json,
        start_date=dto.start_date or camp.start_date,
        end_date=dto.end_date or camp.end_date,
    )

    budget_increased = (
        dto.daily_budget_micros is not None and dto.daily_budget_micros > camp.daily_budget_micros
    )
    bidding_changed = (
        dto.bidding_strategy_type is not None
        or dto.target_cpa_micros is not None
        or dto.target_roas is not None
    )
    if budget_increased and not tenant_context.has_permission(
        Permission.GOOGLE_ADS_BUDGETS_APPROVE.value
    ):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value)

    max_cap = await _effective_budget_ceiling_micros(
        db, organization_id=org_id, account_db_id=acct.id
    )
    validate_spend_confirmation(
        is_spend_affecting=budget_increased or bidding_changed,
        confirm_spend_action=dto.confirm_spend_action,
        amount_micros=dto.daily_budget_micros or camp.daily_budget_micros,
        max_ceiling_micros=max_cap,
        action_label="modifying campaign budget or bidding strategy",
    )

    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    adapter = _get_google_ads_adapter()
    if dto.daily_budget_micros is not None and camp.budget_db_id is not None:
        budget = (
            await db.execute(select(GoogleAdsBudget).where(GoogleAdsBudget.id == camp.budget_db_id))
        ).scalar_one_or_none()
        if budget is not None:
            await adapter.upsert_budget_remote(
                customer_id=acct.customer_id,
                login_customer_id=acct.login_customer_id,
                access_token=access_token,
                name=budget.name,
                amount_micros=dto.daily_budget_micros,
                delivery_method=budget.delivery_method,
                explicitly_shared=budget.explicitly_shared,
                existing_resource_name=budget.budget_resource_name,
            )
            budget.amount_micros = dto.daily_budget_micros
            camp.daily_budget_micros = dto.daily_budget_micros

    await adapter.mutate_campaign_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        payload={"name": dto.name or camp.name, "status": camp.campaign_status},
        existing_resource_name=camp.resource_name,
        update_fields=["name"],
    )
    if dto.name:
        camp.name = dto.name
    if dto.socionai_campaign_ref is not None:
        camp.socionai_campaign_ref = dto.socionai_campaign_ref
    if dto.bidding_strategy_type:
        camp.bidding_strategy_type = dto.bidding_strategy_type
    if dto.target_cpa_micros is not None:
        camp.target_cpa_micros = dto.target_cpa_micros
    if dto.target_roas is not None:
        camp.target_roas = dto.target_roas
    if dto.start_date is not None:
        camp.start_date = dto.start_date
    if dto.end_date is not None:
        camp.end_date = dto.end_date
    if dto.network_settings is not None:
        camp.network_settings_json = dto.network_settings
    if dto.targeting is not None:
        camp.targeting_json = validate_targeting_payload(
            channel_type=camp.advertising_channel_type, targeting=dto.targeting
        )
    if dto.confirm_spend_action:
        camp.spend_confirmed_by_user_id = tenant_context.user.id
        camp.spend_confirmed_at = datetime.now(timezone.utc)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        business_id=camp.business_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:campaign_updated",
        resource_type="google_ads_campaign",
        resource_id=str(camp.id),
        payload={
            "daily_budget_micros": camp.daily_budget_micros,
            "bidding": camp.bidding_strategy_type,
        },
    )
    await db.commit()
    await db.refresh(camp)
    return camp


async def approve_campaign(
    db: AsyncSession, *, campaign_db_id: uuid.UUID, tenant_context: TenantContext
) -> GoogleAdsCampaign:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value)
    org_id = tenant_context.organization.id
    camp = await _get_campaign(db, organization_id=org_id, campaign_db_id=campaign_db_id)
    now = datetime.now(timezone.utc)
    camp.approval_state = GoogleAdsApprovalStatus.APPROVED.value
    camp.approved_by_user_id = tenant_context.user.id
    camp.approved_at = now
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:campaign_approved",
        resource_type="google_ads_campaign",
        resource_id=str(camp.id),
        payload={"approval_state": camp.approval_state},
    )
    await db.commit()
    await db.refresh(camp)
    return camp


async def activate_campaign(
    db: AsyncSession,
    *,
    campaign_db_id: uuid.UUID,
    dto: GoogleAdsSpendConfirmationDTO,
    tenant_context: TenantContext,
) -> GoogleAdsCampaign:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_BUDGETS_APPROVE.value)
    org_id = tenant_context.organization.id
    camp = await _get_campaign(db, organization_id=org_id, campaign_db_id=campaign_db_id)
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=camp.google_ads_account_db_id
    )
    max_cap = await _effective_budget_ceiling_micros(
        db, organization_id=org_id, account_db_id=acct.id
    )
    validate_spend_confirmation(
        is_spend_affecting=True,
        confirm_spend_action=dto.confirm_spend_action,
        amount_micros=camp.daily_budget_micros,
        max_ceiling_micros=max_cap,
        action_label="activating a spend-generating Google Ads campaign",
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    remote = await _get_google_ads_adapter().mutate_campaign_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        payload={"status": GoogleAdsEntityStatus.ENABLED.value},
        existing_resource_name=camp.resource_name,
        update_fields=["status"],
    )
    now = datetime.now(timezone.utc)
    camp.campaign_status = GoogleAdsEntityStatus.ENABLED.value
    camp.serving_status = remote.get("serving_status") or "SERVING"
    camp.approval_state = GoogleAdsApprovalStatus.APPROVED.value
    camp.approved_by_user_id = camp.approved_by_user_id or tenant_context.user.id
    camp.approved_at = camp.approved_at or now
    camp.spend_confirmed_by_user_id = tenant_context.user.id
    camp.spend_confirmed_at = now
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:campaign_activated",
        resource_type="google_ads_campaign",
        resource_id=str(camp.id),
        payload={"note": dto.confirmation_note, "daily_budget_micros": camp.daily_budget_micros},
    )
    await db.commit()
    await db.refresh(camp)
    return camp


async def pause_campaign(
    db: AsyncSession, *, campaign_db_id: uuid.UUID, tenant_context: TenantContext
) -> GoogleAdsCampaign:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    camp = await _get_campaign(db, organization_id=org_id, campaign_db_id=campaign_db_id)
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=camp.google_ads_account_db_id
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    await _get_google_ads_adapter().mutate_campaign_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        payload={"status": GoogleAdsEntityStatus.PAUSED.value},
        existing_resource_name=camp.resource_name,
        update_fields=["status"],
    )
    camp.campaign_status = GoogleAdsEntityStatus.PAUSED.value
    camp.serving_status = "NONE"
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        actor_user_id=tenant_context.user.id,
        action="google_ads:campaign_paused",
        resource_type="google_ads_campaign",
        resource_id=str(camp.id),
    )
    await db.commit()
    await db.refresh(camp)
    return camp


# ── Ad Groups, Ads & Keywords ─────────────────────────────────────────────────


async def create_ad_group(
    db: AsyncSession,
    dto: GoogleAdsAdGroupCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsAdGroup:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    camp = await _get_campaign(
        db, organization_id=org_id, campaign_db_id=dto.google_ads_campaign_db_id
    )
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=camp.google_ads_account_db_id
    )
    validated_type = validate_ad_group_for_campaign(
        channel_type=camp.advertising_channel_type,
        ad_group_type=dto.ad_group_type,
        is_asset_group=dto.is_asset_group,
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    remote = await _get_google_ads_adapter().create_ad_group_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        campaign_resource_name=camp.resource_name,
        name=dto.name,
        ad_group_type=validated_type,
        cpc_bid_micros=dto.cpc_bid_micros,
        is_asset_group=dto.is_asset_group,
    )
    ag = GoogleAdsAdGroup(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_ads_account_db_id=acct.id,
        google_ads_campaign_db_id=camp.id,
        external_ad_group_id=remote["external_ad_group_id"],
        resource_name=remote["resource_name"],
        name=dto.name,
        ad_group_type=validated_type,
        status=GoogleAdsEntityStatus.ENABLED.value,
        cpc_bid_micros=dto.cpc_bid_micros,
        is_asset_group=dto.is_asset_group,
    )
    db.add(ag)
    await db.commit()
    await db.refresh(ag)
    return ag


async def update_ad_group(
    db: AsyncSession,
    *,
    ad_group_db_id: uuid.UUID,
    dto: GoogleAdsAdGroupUpdateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsAdGroup:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    ag = (
        await db.execute(
            select(GoogleAdsAdGroup).where(
                GoogleAdsAdGroup.id == ad_group_db_id,
                GoogleAdsAdGroup.organization_id == org_id,
                GoogleAdsAdGroup.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ag is None:
        raise ResourceNotFoundException("GoogleAdsAdGroup", str(ad_group_db_id))
    if dto.name:
        ag.name = dto.name
    if dto.status:
        ag.status = dto.status
    if dto.cpc_bid_micros is not None:
        ag.cpc_bid_micros = dto.cpc_bid_micros
    await db.commit()
    await db.refresh(ag)
    return ag


async def create_ad(
    db: AsyncSession,
    dto: GoogleAdsAdCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsAd:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_ADS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_ADS_MANAGE.value)
    org_id = tenant_context.organization.id
    ag = (
        await db.execute(
            select(GoogleAdsAdGroup).where(
                GoogleAdsAdGroup.id == dto.google_ads_ad_group_db_id,
                GoogleAdsAdGroup.organization_id == org_id,
                GoogleAdsAdGroup.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ag is None:
        raise ResourceNotFoundException("GoogleAdsAdGroup", str(dto.google_ads_ad_group_db_id))
    camp = await _get_campaign(
        db, organization_id=org_id, campaign_db_id=ag.google_ads_campaign_db_id
    )
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=camp.google_ads_account_db_id
    )

    headlines_raw = [h.model_dump() for h in dto.headlines]
    descriptions_raw = [d.model_dump() for d in dto.descriptions]
    await validate_ad_payload(
        channel_type=camp.advertising_channel_type,
        ad_type=dto.ad_type,
        headlines=headlines_raw,
        descriptions=descriptions_raw,
        final_urls=dto.final_urls,
        path1=dto.path1,
        path2=dto.path2,
        business_name=dto.business_name,
    )
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    ad_payload = {
        "finalUrls": dto.final_urls,
        "responsiveSearchAd": {
            "headlines": headlines_raw,
            "descriptions": descriptions_raw,
            **({"path1": dto.path1} if dto.path1 else {}),
            **({"path2": dto.path2} if dto.path2 else {}),
        },
    }
    remote = await _get_google_ads_adapter().create_ad_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        ad_group_resource_name=ag.resource_name,
        ad_payload=ad_payload,
    )
    ad = GoogleAdsAd(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_ads_account_db_id=acct.id,
        google_ads_campaign_db_id=camp.id,
        google_ads_ad_group_db_id=ag.id,
        external_ad_id=remote["external_ad_id"],
        resource_name=remote["resource_name"],
        ad_type=dto.ad_type,
        status=GoogleAdsEntityStatus.ENABLED.value,
        policy_approval_status=remote.get("policy_approval_status") or "PENDING_REVIEW",
        policy_review_status=remote.get("policy_review_status") or "REVIEW_IN_PROGRESS",
        headlines_json=headlines_raw,
        descriptions_json=descriptions_raw,
        final_urls_json=dto.final_urls,
        path1=dto.path1,
        path2=dto.path2,
        business_name=dto.business_name,
        call_to_action_text=dto.call_to_action_text,
        media_assets_json=dto.media_assets,
    )
    db.add(ad)
    await db.commit()
    await db.refresh(ad)
    return ad


async def create_keyword(
    db: AsyncSession,
    dto: GoogleAdsKeywordCreateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsKeyword:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    camp = await _get_campaign(
        db, organization_id=org_id, campaign_db_id=dto.google_ads_campaign_db_id
    )
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=camp.google_ads_account_db_id
    )
    clean_text, mt = validate_keyword_operation(
        channel_type=camp.advertising_channel_type,
        text=dto.text,
        match_type=dto.match_type,
        is_negative=dto.is_negative,
    )
    ag_res_name: str | None = None
    if dto.google_ads_ad_group_db_id is not None:
        ag = (
            await db.execute(
                select(GoogleAdsAdGroup).where(
                    GoogleAdsAdGroup.id == dto.google_ads_ad_group_db_id,
                    GoogleAdsAdGroup.organization_id == org_id,
                    GoogleAdsAdGroup.google_ads_campaign_db_id == camp.id,
                    GoogleAdsAdGroup.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if ag is None:
            raise ResourceNotFoundException("GoogleAdsAdGroup", str(dto.google_ads_ad_group_db_id))
        ag_res_name = ag.resource_name
    elif not dto.is_negative:
        raise ValidationException(
            "Positive Search keywords must target a valid google_ads_ad_group_db_id."
        )

    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    remote = await _get_google_ads_adapter().mutate_keyword_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
        campaign_resource_name=camp.resource_name,
        ad_group_resource_name=ag_res_name,
        text=clean_text,
        match_type=mt,
        is_negative=dto.is_negative,
        cpc_bid_micros=dto.cpc_bid_micros,
    )
    kw = GoogleAdsKeyword(
        id=uuid.uuid4(),
        organization_id=org_id,
        google_ads_account_db_id=acct.id,
        google_ads_campaign_db_id=camp.id,
        google_ads_ad_group_db_id=dto.google_ads_ad_group_db_id,
        external_criterion_id=remote["external_criterion_id"],
        resource_name=remote["resource_name"],
        text=clean_text,
        match_type=mt,
        is_negative=dto.is_negative,
        status=GoogleAdsEntityStatus.ENABLED.value,
        cpc_bid_micros=dto.cpc_bid_micros,
    )
    db.add(kw)
    await db.commit()
    await db.refresh(kw)
    return kw


async def update_keyword(
    db: AsyncSession,
    *,
    keyword_db_id: uuid.UUID,
    dto: GoogleAdsKeywordUpdateRequestDTO,
    tenant_context: TenantContext,
) -> GoogleAdsKeyword:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    kw = (
        await db.execute(
            select(GoogleAdsKeyword).where(
                GoogleAdsKeyword.id == keyword_db_id,
                GoogleAdsKeyword.organization_id == org_id,
                GoogleAdsKeyword.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if kw is None:
        raise ResourceNotFoundException("GoogleAdsKeyword", str(keyword_db_id))
    if dto.status:
        kw.status = dto.status
        if dto.status == "REMOVED":
            kw.is_deleted = True
            kw.deleted_at = datetime.now(timezone.utc)
    if dto.match_type:
        kw.match_type = dto.match_type
    if dto.cpc_bid_micros is not None:
        kw.cpc_bid_micros = dto.cpc_bid_micros
    await db.commit()
    await db.refresh(kw)
    return kw


# ── Read-Only Conversion Actions & Single-Currency GAQL Reporting ─────────────


async def sync_conversion_actions(
    db: AsyncSession,
    *,
    account_db_id: uuid.UUID,
    tenant_context: TenantContext,
) -> list[GoogleAdsConversionAction]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_REPORTS_READ.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_REPORTS_READ.value)
    org_id = tenant_context.organization.id
    acct = await _get_account(db, organization_id=org_id, account_db_id=account_db_id)
    _, access_token = await _get_connection_and_valid_token(
        db, organization_id=org_id, connection_id=acct.connection_id
    )
    items = await _get_google_ads_adapter().query_conversion_actions_remote(
        customer_id=acct.customer_id,
        login_customer_id=acct.login_customer_id,
        access_token=access_token,
    )
    now = datetime.now(timezone.utc)
    out: list[GoogleAdsConversionAction] = []
    for item in items:
        row = (
            await db.execute(
                select(GoogleAdsConversionAction).where(
                    GoogleAdsConversionAction.organization_id == org_id,
                    GoogleAdsConversionAction.google_ads_account_db_id == acct.id,
                    GoogleAdsConversionAction.external_conversion_action_id
                    == item["external_conversion_action_id"],
                )
            )
        ).scalar_one_or_none()
        if row is None:
            row = GoogleAdsConversionAction(
                id=uuid.uuid4(),
                organization_id=org_id,
                google_ads_account_db_id=acct.id,
                external_conversion_action_id=item["external_conversion_action_id"],
                resource_name=item["resource_name"],
                name=item["name"],
                category=item["category"],
                action_type=item["action_type"],
                status=item["status"],
                counting_type=item["counting_type"],
                attribution_model=item["attribution_model"],
                primary_for_goal=bool(item.get("primary_for_goal", True)),
                all_conversions=float(item.get("all_conversions") or 0.0),
                all_conversions_value=float(item.get("all_conversions_value") or 0.0),
                last_synced_at=now,
            )
            db.add(row)
        else:
            row.name = item["name"]
            row.status = item["status"]
            row.all_conversions = float(item.get("all_conversions") or 0.0)
            row.all_conversions_value = float(item.get("all_conversions_value") or 0.0)
            row.last_synced_at = now
        await db.flush()
        out.append(row)
    await db.commit()
    for r in out:
        await db.refresh(r)
    return out


async def query_performance_report(
    db: AsyncSession,
    dto: GoogleAdsReportQueryRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_REPORTS_READ.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_REPORTS_READ.value)
    validate_report_query(
        entity_level=dto.entity_level,
        segment_by=dto.segment_by,
        metrics=dto.metrics,
        start_date=dto.start_date,
        end_date=dto.end_date,
    )
    org_id = tenant_context.organization.id
    acct = await _get_account(
        db, organization_id=org_id, account_db_id=dto.google_ads_account_db_id
    )

    await _enforce_optional_google_ads_entitlement(
        db, organization_id=org_id, feature_key="google_ads.reports.daily", units=1
    )

    campaigns = list(
        (
            await db.execute(
                select(GoogleAdsCampaign).where(
                    GoogleAdsCampaign.organization_id == org_id,
                    GoogleAdsCampaign.google_ads_account_db_id == acct.id,
                    GoogleAdsCampaign.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    camp_id_map = {c.external_campaign_id: c.id for c in campaigns}

    ops_consumed = 0
    if dto.refresh_remote:
        conn, access_token = await _get_connection_and_valid_token(
            db, organization_id=org_id, connection_id=acct.connection_id
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=conn.provider_id,
            provider_key=ProviderKey.GOOGLE_ADS.value,
            connection_id=conn.id,
        )
        entity_hints = (
            [{"id": c.external_campaign_id, "name": c.name} for c in campaigns]
            if dto.entity_level == "CAMPAIGN"
            else [{"id": acct.customer_id, "name": acct.descriptive_name}]
        )
        try:
            rows_data, ops_consumed = await _get_google_ads_adapter().query_gaql_report_remote(
                customer_id=acct.customer_id,
                login_customer_id=acct.login_customer_id,
                access_token=access_token,
                currency_code=acct.currency_code,
                entity_level=dto.entity_level,
                start_date=dto.start_date,
                end_date=dto.end_date,
                segment_by=dto.segment_by,
                entities=entity_hints,
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except GoogleAdsProviderException as exc:
            await record_rate_limit_outcome(
                db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
            )
            raise

        for item in rows_data:
            rec = (
                await db.execute(
                    select(GoogleAdsPerformanceRecord).where(
                        GoogleAdsPerformanceRecord.organization_id == org_id,
                        GoogleAdsPerformanceRecord.google_ads_account_db_id == acct.id,
                        GoogleAdsPerformanceRecord.entity_level == item["entity_level"],
                        GoogleAdsPerformanceRecord.external_entity_id == item["external_entity_id"],
                        GoogleAdsPerformanceRecord.date_key == item["date_key"],
                        GoogleAdsPerformanceRecord.segment_key == item["segment_key"],
                    )
                )
            ).scalar_one_or_none()
            linked_camp_id = (
                camp_id_map.get(item["external_entity_id"])
                if dto.entity_level == "CAMPAIGN"
                else None
            )
            if rec is None:
                rec = GoogleAdsPerformanceRecord(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    google_ads_account_db_id=acct.id,
                    google_ads_campaign_db_id=linked_camp_id,
                    entity_level=item["entity_level"],
                    external_entity_id=item["external_entity_id"],
                    entity_name=item["entity_name"],
                    date_key=item["date_key"],
                    segment_key=item["segment_key"],
                    currency_code=acct.currency_code,
                    impressions=item["impressions"],
                    clicks=item["clicks"],
                    cost_micros=item["cost_micros"],
                    average_cpc_micros=item["average_cpc_micros"],
                    ctr=item["ctr"],
                    conversions=item["conversions"],
                    conversions_value=item["conversions_value"],
                    conversion_rate=item["conversion_rate"],
                    cost_per_conversion_micros=item["cost_per_conversion_micros"],
                    roas=item["roas"],
                )
                db.add(rec)
            else:
                rec.impressions = item["impressions"]
                rec.clicks = item["clicks"]
                rec.cost_micros = item["cost_micros"]
                rec.average_cpc_micros = item["average_cpc_micros"]
                rec.ctr = item["ctr"]
                rec.conversions = item["conversions"]
                rec.conversions_value = item["conversions_value"]
                rec.conversion_rate = item["conversion_rate"]
                rec.cost_per_conversion_micros = item["cost_per_conversion_micros"]
                rec.roas = item["roas"]

        ckpt = (
            await db.execute(
                select(GoogleAdsSyncCheckpoint).where(
                    GoogleAdsSyncCheckpoint.organization_id == org_id,
                    GoogleAdsSyncCheckpoint.google_ads_account_db_id == acct.id,
                    GoogleAdsSyncCheckpoint.sync_scope == f"REPORT:{dto.entity_level}",
                )
            )
        ).scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if ckpt is None:
            db.add(
                GoogleAdsSyncCheckpoint(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    google_ads_account_db_id=acct.id,
                    sync_scope=f"REPORT:{dto.entity_level}",
                    last_synced_date=dto.end_date,
                    status="SUCCEEDED",
                    items_processed=len(rows_data),
                    operations_consumed=ops_consumed,
                    last_run_at=now,
                )
            )
        else:
            ckpt.last_synced_date = dto.end_date
            ckpt.status = "SUCCEEDED"
            ckpt.items_processed = len(rows_data)
            ckpt.operations_consumed += ops_consumed
            ckpt.last_run_at = now
        await db.commit()

    records = list(
        (
            await db.execute(
                select(GoogleAdsPerformanceRecord)
                .where(
                    GoogleAdsPerformanceRecord.organization_id == org_id,
                    GoogleAdsPerformanceRecord.google_ads_account_db_id == acct.id,
                    GoogleAdsPerformanceRecord.entity_level == dto.entity_level,
                    GoogleAdsPerformanceRecord.date_key >= dto.start_date,
                    GoogleAdsPerformanceRecord.date_key <= dto.end_date,
                )
                .order_by(GoogleAdsPerformanceRecord.date_key.desc())
            )
        )
        .scalars()
        .all()
    )

    total_impr = sum(r.impressions for r in records)
    total_clicks = sum(r.clicks for r in records)
    total_cost = sum(r.cost_micros for r in records)
    total_convs = round(sum(r.conversions for r in records), 2)
    total_val = round(sum(r.conversions_value for r in records), 2)

    prev_comp: dict[str, Any] | None = None
    if dto.compare_start_date and dto.compare_end_date:
        prev_recs = list(
            (
                await db.execute(
                    select(GoogleAdsPerformanceRecord).where(
                        GoogleAdsPerformanceRecord.organization_id == org_id,
                        GoogleAdsPerformanceRecord.google_ads_account_db_id == acct.id,
                        GoogleAdsPerformanceRecord.entity_level == dto.entity_level,
                        GoogleAdsPerformanceRecord.date_key >= dto.compare_start_date,
                        GoogleAdsPerformanceRecord.date_key <= dto.compare_end_date,
                    )
                )
            )
            .scalars()
            .all()
        )
        prev_cost = sum(r.cost_micros for r in prev_recs)
        prev_clicks = sum(r.clicks for r in prev_recs)
        prev_comp = {
            "currency_code": acct.currency_code,
            "previous_clicks": prev_clicks,
            "clicks_delta": total_clicks - prev_clicks,
            "previous_cost_micros": prev_cost,
            "cost_delta_micros": total_cost - prev_cost,
        }

    return {
        "currency_code": acct.currency_code,
        "entity_level": dto.entity_level,
        "operations_consumed": ops_consumed,
        "total_impressions": total_impr,
        "total_clicks": total_clicks,
        "total_cost_micros": total_cost,
        "total_cost_formatted": micros_to_decimal_str(total_cost),
        "total_conversions": total_convs,
        "total_conversions_value": total_val,
        "blended_ctr": round(total_clicks / max(1, total_impr), 4) if total_impr > 0 else 0.0,
        "blended_roas": round(total_val / (total_cost / 1_000_000), 4) if total_cost > 0 else None,
        "previous_period_comparison": prev_comp,
        "records": [serialize_perf_dto(r) for r in records],
    }


async def get_multi_currency_safe_summary(
    db: AsyncSession, tenant_context: TenantContext
) -> dict[str, Any]:
    """
    Aggregates spend & conversions strictly grouped by currency_code — never blindly summing USD + EUR.
    Links into SocionAI shared cross-channel reporting.
    """
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_REPORTS_READ.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_REPORTS_READ.value)
    org_id = tenant_context.organization.id
    rows = list(
        (
            await db.execute(
                select(GoogleAdsPerformanceRecord).where(
                    GoogleAdsPerformanceRecord.organization_id == org_id
                )
            )
        )
        .scalars()
        .all()
    )
    by_currency: dict[str, dict[str, Any]] = {}
    for r in rows:
        bucket = by_currency.setdefault(
            r.currency_code,
            {
                "currency_code": r.currency_code,
                "impressions": 0,
                "clicks": 0,
                "cost_micros": 0,
                "cost_formatted": "0.00",
                "conversions": 0.0,
                "conversions_value": 0.0,
            },
        )
        bucket["impressions"] += r.impressions
        bucket["clicks"] += r.clicks
        bucket["cost_micros"] += r.cost_micros
        bucket["conversions"] += r.conversions
        bucket["conversions_value"] += r.conversions_value
    for bucket in by_currency.values():
        bucket["cost_formatted"] = micros_to_decimal_str(bucket["cost_micros"])
        bucket["conversions"] = round(bucket["conversions"], 2)
        bucket["conversions_value"] = round(bucket["conversions_value"], 2)
    return {
        "currency_isolation_enforced": True,
        "note": "Google Ads metrics are strictly grouped by account currency_code without silent cross-currency mixing.",
        "currencies": list(by_currency.values()),
    }


# ── Status, Read Listings & Celery Worker Sweep ──────────────────────────────


async def get_google_ads_status(db: AsyncSession, tenant_context: TenantContext) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    settings = get_settings()
    org_id = tenant_context.organization.id
    accounts = await list_accounts(db, tenant_context)
    campaigns = await list_campaigns(db, tenant_context)
    conv_cnt = (
        await db.execute(
            select(func.count())
            .select_from(GoogleAdsConversionAction)
            .where(GoogleAdsConversionAction.organization_id == org_id)
        )
    ).scalar() or 0
    provider = await int_services.resolve_provider(db, ProviderKey.GOOGLE_ADS.value)
    latest_conn = (
        await db.execute(
            select(IntegrationConnection)
            .where(
                IntegrationConnection.organization_id == org_id,
                IntegrationConnection.provider_id == provider.id,
                IntegrationConnection.is_deleted.is_(False),
            )
            .order_by(IntegrationConnection.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return {
        "provider_key": ProviderKey.GOOGLE_ADS.value,
        "api_version": settings.GOOGLE_ADS_API_VERSION,
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
        "sandbox_scenario": settings.GOOGLE_ADS_SANDBOX_SCENARIO,
        "project_access_level": settings.GOOGLE_ADS_PROJECT_ACCESS_LEVEL,
        "developer_token_configured": bool(get_optional_developer_token_from_env()),
        "developer_token_sunset_note": (
            "Google Ads API Developer Tokens were sunset Sep 9, 2026. Access tiers (Test/Explorer/Basic/Standard) "
            "and daily quotas are governed at the Google Cloud Project level."
        ),
        "spend_disclaimer": (
            "Configured campaign daily budgets represent Google Ads target caps (micros) rather than guaranteed "
            "billing limits; actual ad spend occurs in Google Ads billing accounts."
        ),
        "connected_accounts_count": len(accounts),
        "manager_accounts_count": sum(1 for a in accounts if a.is_manager),
        "campaigns_count": len(campaigns),
        "active_campaigns_count": sum(1 for c in campaigns if c.campaign_status == "ENABLED"),
        "pending_approval_campaigns_count": sum(
            1
            for c in campaigns
            if c.approval_state == GoogleAdsApprovalStatus.PENDING_APPROVAL.value
        ),
        "conversion_actions_count": conv_cnt,
        "latest_connection_id": latest_conn.id if latest_conn else None,
        "latest_connection_status": latest_conn.status if latest_conn else None,
    }


async def list_accounts(db: AsyncSession, tenant_context: TenantContext) -> list[GoogleAdsAccount]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    return list(
        (
            await db.execute(
                select(GoogleAdsAccount)
                .where(
                    GoogleAdsAccount.organization_id == tenant_context.organization.id,
                    GoogleAdsAccount.is_deleted.is_(False),
                )
                .order_by(
                    GoogleAdsAccount.hierarchy_level.asc(), GoogleAdsAccount.created_at.desc()
                )
            )
        )
        .scalars()
        .all()
    )


async def list_mappings(
    db: AsyncSession, tenant_context: TenantContext
) -> list[GoogleAdsBusinessMapping]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    return list(
        (
            await db.execute(
                select(GoogleAdsBusinessMapping)
                .where(
                    GoogleAdsBusinessMapping.organization_id == tenant_context.organization.id,
                    GoogleAdsBusinessMapping.is_active.is_(True),
                )
                .order_by(GoogleAdsBusinessMapping.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def list_budgets(
    db: AsyncSession, tenant_context: TenantContext, *, account_db_id: uuid.UUID | None = None
) -> list[GoogleAdsBudget]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    stmt = select(GoogleAdsBudget).where(
        GoogleAdsBudget.organization_id == tenant_context.organization.id,
        GoogleAdsBudget.is_deleted.is_(False),
    )
    if account_db_id is not None:
        stmt = stmt.where(GoogleAdsBudget.google_ads_account_db_id == account_db_id)
    return list(
        (await db.execute(stmt.order_by(GoogleAdsBudget.created_at.desc()))).scalars().all()
    )


async def list_campaigns(
    db: AsyncSession, tenant_context: TenantContext, *, account_db_id: uuid.UUID | None = None
) -> list[GoogleAdsCampaign]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    stmt = select(GoogleAdsCampaign).where(
        GoogleAdsCampaign.organization_id == tenant_context.organization.id,
        GoogleAdsCampaign.is_deleted.is_(False),
    )
    if account_db_id is not None:
        stmt = stmt.where(GoogleAdsCampaign.google_ads_account_db_id == account_db_id)
    return list(
        (await db.execute(stmt.order_by(GoogleAdsCampaign.created_at.desc()))).scalars().all()
    )


async def list_ad_groups(
    db: AsyncSession, tenant_context: TenantContext, *, campaign_db_id: uuid.UUID | None = None
) -> list[GoogleAdsAdGroup]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    stmt = select(GoogleAdsAdGroup).where(
        GoogleAdsAdGroup.organization_id == tenant_context.organization.id,
        GoogleAdsAdGroup.is_deleted.is_(False),
    )
    if campaign_db_id is not None:
        stmt = stmt.where(GoogleAdsAdGroup.google_ads_campaign_db_id == campaign_db_id)
    return list(
        (await db.execute(stmt.order_by(GoogleAdsAdGroup.created_at.desc()))).scalars().all()
    )


async def list_ads(
    db: AsyncSession, tenant_context: TenantContext, *, campaign_db_id: uuid.UUID | None = None
) -> list[GoogleAdsAd]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    stmt = select(GoogleAdsAd).where(
        GoogleAdsAd.organization_id == tenant_context.organization.id,
        GoogleAdsAd.is_deleted.is_(False),
    )
    if campaign_db_id is not None:
        stmt = stmt.where(GoogleAdsAd.google_ads_campaign_db_id == campaign_db_id)
    return list((await db.execute(stmt.order_by(GoogleAdsAd.created_at.desc()))).scalars().all())


async def list_keywords(
    db: AsyncSession, tenant_context: TenantContext, *, campaign_db_id: uuid.UUID | None = None
) -> list[GoogleAdsKeyword]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    stmt = select(GoogleAdsKeyword).where(
        GoogleAdsKeyword.organization_id == tenant_context.organization.id,
        GoogleAdsKeyword.is_deleted.is_(False),
    )
    if campaign_db_id is not None:
        stmt = stmt.where(GoogleAdsKeyword.google_ads_campaign_db_id == campaign_db_id)
    return list(
        (await db.execute(stmt.order_by(GoogleAdsKeyword.created_at.desc()))).scalars().all()
    )


async def list_conversion_actions(
    db: AsyncSession, tenant_context: TenantContext, *, account_db_id: uuid.UUID | None = None
) -> list[GoogleAdsConversionAction]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_REPORTS_READ.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_REPORTS_READ.value)
    stmt = select(GoogleAdsConversionAction).where(
        GoogleAdsConversionAction.organization_id == tenant_context.organization.id
    )
    if account_db_id is not None:
        stmt = stmt.where(GoogleAdsConversionAction.google_ads_account_db_id == account_db_id)
    return list(
        (await db.execute(stmt.order_by(GoogleAdsConversionAction.created_at.desc())))
        .scalars()
        .all()
    )


async def list_checkpoints(
    db: AsyncSession, tenant_context: TenantContext
) -> list[GoogleAdsSyncCheckpoint]:
    if not tenant_context.has_permission(Permission.GOOGLE_ADS_VIEW.value):
        raise PermissionDeniedException(Permission.GOOGLE_ADS_VIEW.value)
    return list(
        (
            await db.execute(
                select(GoogleAdsSyncCheckpoint)
                .where(GoogleAdsSyncCheckpoint.organization_id == tenant_context.organization.id)
                .order_by(GoogleAdsSyncCheckpoint.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )


async def sync_due_google_ads_accounts_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    """Hourly background incremental sync of health, conversions & GAQL metrics."""
    from app.modules.integrations.whatsapp.service import _build_system_tenant_context

    tctx = await _build_system_tenant_context(db, organization_id=organization_id)
    if tctx is None:
        return {"organization_id": str(organization_id), "synced_accounts": 0}
    now = datetime.now(timezone.utc)
    accounts = list(
        (
            await db.execute(
                select(GoogleAdsAccount).where(
                    GoogleAdsAccount.organization_id == organization_id,
                    GoogleAdsAccount.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    synced = 0
    for acct in accounts:
        if acct.next_sync_at and acct.next_sync_at > now:
            continue
        try:
            await check_account_health(db, account_db_id=acct.id, tenant_context=tctx)
            if not acct.is_manager:
                await sync_conversion_actions(db, account_db_id=acct.id, tenant_context=tctx)
            acct.last_synced_at = now
            acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds or 3600)
            synced += 1
        except Exception as exc:
            logger.warning(
                f"Google Ads background sync partial failure acct={acct.id}: {type(exc).__name__}"
            )
            acct.next_sync_at = now + timedelta(minutes=15)
    await db.commit()
    return {"organization_id": str(organization_id), "synced_accounts": synced}
