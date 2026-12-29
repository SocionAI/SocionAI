"""
Pinterest API v5 Domain Service Layer.
Coordinates RBAC, Tenant/Branch Isolation, Prompt 15 Entitlements, Encrypted Token Vault
with continuous rotating refresh tokens, /v5/user_account discovery, Boards CRUD,
S3 staging + 3-step /v5/media video uploads, 8-state Pin lifecycle & SocionAI scheduling,
Business Account & Pin Analytics (90-day window + derived board rollup),
and checkpointed 600s polling synchronization.
"""

from __future__ import annotations

import base64
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import ConflictException, ResourceNotFoundException, ValidationException
from app.core.logging import get_logger
from app.core.storage import build_presigned_media_url, get_object_range, head_object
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
from app.modules.integrations.models import (
    BusinessIntegrationMapping,
    ConnectionLifecycleStatus,
    ExternalAccount,
    GrantedScope,
    IntegrationConnection,
    IntegrationProvider,
    ProviderKey,
)
from app.modules.integrations.pinterest.adapter import PinterestAdapter
from app.modules.integrations.pinterest.client import PinterestApiError
from app.modules.integrations.pinterest.models import (
    PinterestAccount,
    PinterestAnalyticsRecord,
    PinterestAnalyticsScope,
    PinterestBoard,
    PinterestBoardPrivacy,
    PinterestBusinessMapping,
    PinterestMediaSourceType,
    PinterestMediaState,
    PinterestMediaUpload,
    PinterestPin,
    PinterestPinLifecycleStatus,
    PinterestSyncCheckpoint,
    PinterestSyncLog,
)
from app.modules.integrations.pinterest.schemas import (
    PinterestAnalyticsQueryRequestDTO,
    PinterestBoardCreateRequestDTO,
    PinterestBoardUpdateRequestDTO,
    PinterestMappingCreateRequestDTO,
    PinterestMediaPresignRequestDTO,
    PinterestPinCreateRequestDTO,
    PinterestPinScheduleRequestDTO,
    PinterestPinUpdateRequestDTO,
    PinterestSyncRequestDTO,
)
from app.modules.integrations.pinterest.validators import (
    PINTEREST_SCOPE_BOARDS_READ,
    PINTEREST_SCOPE_BOARDS_WRITE,
    PINTEREST_SCOPE_PINS_WRITE,
    has_required_scopes,
    validate_analytics_query,
    validate_board_payload,
    validate_pin_payload,
    validate_pin_schedule_timestamp,
    validate_pinterest_media_presign,
)
from app.modules.integrations.resilience import (
    ProviderErrorCategory,
    check_and_consume_rate_limit,
    classify_provider_error,
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService

logger = get_logger("socionai.integrations.pinterest.service")


def _get_pinterest_adapter(*, force_mock: bool = False) -> PinterestAdapter:
    settings = get_settings()
    is_sandbox = (
        force_mock
        or settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )
    return PinterestAdapter(sandbox_mode=is_sandbox)


async def _enforce_pinterest_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    reserve: bool = False,
) -> int | None:
    """Enforces Prompt 15 SaaS plan entitlements and records metered usage aggregates."""
    decision = await check_entitlement(db, organization_id, feature_key, requested_units=units)
    if not decision.is_allowed:
        if decision.code == "FEATURE_NOT_INCLUDED_IN_PLAN":
            return None
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code,
            message=decision.message,
            feature_key=feature_key,
        )

    if reserve and not decision.is_unlimited and decision.allowance is not None:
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
        if sub is not None:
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
                agg.units_consumed = (agg.units_consumed or 0) + units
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
                    metadata_payload={"event": "pinterest_operation"},
                )
            )
            await db.flush()
    return decision.allowance


async def _get_analytics_history_allowance(
    db: AsyncSession, organization_id: uuid.UUID
) -> int | None:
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
    if not sub:
        return None
    pf = (
        await db.execute(
            select(PlanFeature).where(
                PlanFeature.plan_id == sub.plan_id,
                PlanFeature.feature_key == "pinterest.analytics.history_days",
                PlanFeature.is_enabled.is_(True),
            )
        )
    ).scalar_one_or_none()
    if pf and not pf.is_unlimited and pf.allowance is not None:
        return int(pf.allowance)
    return None


def _record_sync_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    account_db_id: uuid.UUID | None,
    sync_type: str,
    rate_limit_category: str = "org_read",
    status: str = "SUCCEEDED",
    items_processed: int = 0,
    api_calls_made: int = 1,
    rate_limit_remaining: int | None = None,
    cursor_value: str | None = None,
    sanitized_error: str | None = None,
    details: dict[str, Any] | None = None,
) -> PinterestSyncLog:
    now = datetime.now(timezone.utc)
    entry = PinterestSyncLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        pinterest_account_db_id=account_db_id,
        sync_type=sync_type,
        rate_limit_category=rate_limit_category,
        status=status,
        items_processed=items_processed,
        api_calls_made=api_calls_made,
        rate_limit_remaining=rate_limit_remaining,
        cursor_value=cursor_value,
        started_at=now,
        completed_at=now,
        sanitized_error=sanitized_error[:490] if sanitized_error else None,
        details_json=details or {},
    )
    db.add(entry)
    return entry


async def _get_pinterest_connections(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None = None,
) -> list[tuple[IntegrationConnection, IntegrationProvider]]:
    stmt = (
        select(IntegrationConnection, IntegrationProvider)
        .join(IntegrationProvider, IntegrationConnection.provider_id == IntegrationProvider.id)
        .where(
            IntegrationConnection.organization_id == organization_id,
            IntegrationConnection.is_deleted.is_(False),
            IntegrationConnection.status == ConnectionLifecycleStatus.CONNECTED.value,
            IntegrationProvider.provider_key == ProviderKey.PINTEREST.value,
        )
        .order_by(IntegrationConnection.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(IntegrationConnection.id == connection_id)
    return list((await db.execute(stmt)).all())


async def _get_valid_access_token(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    adapter: PinterestAdapter,
) -> str:
    """
    Retrieves decrypted Pinterest OAuth token and handles continuous rotating refresh tokens.
    CRITICAL: Pinterest v5 rotates refresh tokens upon every refresh when continuous_refresh=true,
    so the newly returned refresh_token MUST be persisted immediately in TokenVaultService.
    """
    vault = TokenVaultService()
    bundle = await vault.retrieve_credentials(
        db, organization_id=organization_id, connection_id=connection.id
    )
    now = datetime.now(timezone.utc)
    if bundle.token_expires_at is None or bundle.token_expires_at > now + timedelta(seconds=60):
        return bundle.access_token

    if not bundle.refresh_token:
        connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        connection.reauthorization_required_at = now
        connection.sanitized_last_error = "Pinterest access token expired without refresh token."
        await db.commit()
        raise ValidationException(
            "Pinterest OAuth token expired and no refresh token is available. Please reauthorize."
        )

    oauth_cfg = await int_services._resolve_oauth_config(db, connection.provider_id)
    client_id, client_secret = int_services._resolve_oauth_client_pair(oauth_cfg)
    try:
        refreshed = await adapter.refresh_token(
            provider_key=ProviderKey.PINTEREST.value,
            token_url=oauth_cfg.token_url,
            refresh_token=bundle.refresh_token,
            client_id=client_id,
            client_secret=client_secret,
        )
    except PinterestApiError as exc:
        connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        connection.reauthorization_required_at = now
        connection.sanitized_last_error = exc.message[:400]
        await db.commit()
        raise ValidationException(f"Pinterest OAuth refresh failed: {exc.message}") from exc

    # Persist rotated refresh token alongside new access token
    await vault.store_credentials(
        db,
        organization_id=organization_id,
        connection=connection,
        access_token=refreshed.access_token,
        refresh_token=refreshed.refresh_token or bundle.refresh_token,
        id_token=refreshed.id_token,
        token_type=refreshed.token_type,
        expires_in_seconds=refreshed.expires_in_seconds,
    )
    connection.status = ConnectionLifecycleStatus.CONNECTED.value
    connection.last_refresh_at = now
    await db.flush()
    return refreshed.access_token


async def _load_account_with_connection(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    account_db_id: uuid.UUID,
) -> tuple[PinterestAccount, IntegrationConnection, IntegrationProvider]:
    acct = (
        await db.execute(
            select(PinterestAccount).where(
                PinterestAccount.id == account_db_id,
                PinterestAccount.organization_id == organization_id,
                PinterestAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not acct:
        raise ResourceNotFoundException("PinterestAccount", str(account_db_id))

    row = (
        await db.execute(
            select(IntegrationConnection, IntegrationProvider)
            .join(IntegrationProvider, IntegrationConnection.provider_id == IntegrationProvider.id)
            .where(
                IntegrationConnection.id == acct.connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).first()
    if not row:
        raise ResourceNotFoundException("IntegrationConnection", str(acct.connection_id))
    conn, provider = row
    if conn.status != ConnectionLifecycleStatus.CONNECTED.value:
        raise ValidationException(
            f"Pinterest connection is currently '{conn.status}'. Please reconnect or reauthorize."
        )
    return acct, conn, provider


# ── Status & Capability Summary ───────────────────────────────────────────────


async def get_pinterest_status(db: AsyncSession, tenant_context: TenantContext) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    settings = get_settings()

    conns = await _get_pinterest_connections(db, organization_id=org_id)
    accts_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestAccount)
            .where(
                PinterestAccount.organization_id == org_id, PinterestAccount.is_deleted.is_(False)
            )
        )
    ).scalar() or 0
    maps_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestBusinessMapping)
            .where(
                PinterestBusinessMapping.organization_id == org_id,
                PinterestBusinessMapping.is_active.is_(True),
            )
        )
    ).scalar() or 0
    boards_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestBoard)
            .where(PinterestBoard.organization_id == org_id, PinterestBoard.is_deleted.is_(False))
        )
    ).scalar() or 0
    pins_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestPin)
            .where(PinterestPin.organization_id == org_id, PinterestPin.is_deleted.is_(False))
        )
    ).scalar() or 0
    pub_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestPin)
            .where(
                PinterestPin.organization_id == org_id,
                PinterestPin.is_deleted.is_(False),
                PinterestPin.lifecycle_status == PinterestPinLifecycleStatus.PUBLISHED.value,
            )
        )
    ).scalar() or 0
    sched_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestPin)
            .where(
                PinterestPin.organization_id == org_id,
                PinterestPin.is_deleted.is_(False),
                PinterestPin.lifecycle_status == PinterestPinLifecycleStatus.SCHEDULED.value,
            )
        )
    ).scalar() or 0
    fail_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestPin)
            .where(
                PinterestPin.organization_id == org_id,
                PinterestPin.is_deleted.is_(False),
                PinterestPin.lifecycle_status == PinterestPinLifecycleStatus.FAILED.value,
            )
        )
    ).scalar() or 0
    analytics_cnt = (
        await db.execute(
            select(func.count())
            .select_from(PinterestAnalyticsRecord)
            .where(PinterestAnalyticsRecord.organization_id == org_id)
        )
    ).scalar() or 0

    return {
        "connected": len(conns) > 0,
        "connections_count": len(conns),
        "accounts_count": int(accts_cnt),
        "active_mappings_count": int(maps_cnt),
        "boards_count": int(boards_cnt),
        "pins_count": int(pins_cnt),
        "published_pins_count": int(pub_cnt),
        "scheduled_pins_count": int(sched_cnt),
        "failed_pins_count": int(fail_cnt),
        "analytics_records_count": int(analytics_cnt),
        "access_tier": (settings.PINTEREST_ACCESS_TIER or "TRIAL").strip().upper(),
        "continuous_refresh": bool(settings.PINTEREST_CONTINUOUS_REFRESH),
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
    }


# ── Account Discovery, Profile & Health ───────────────────────────────────────


async def discover_pinterest_accounts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
    include_health_check: bool = True,
) -> list[PinterestAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)

    org_id = tenant_context.organization.id
    conn_pairs = await _get_pinterest_connections(
        db, organization_id=org_id, connection_id=connection_id
    )
    if not conn_pairs:
        raise ResourceNotFoundException(
            "PinterestIntegrationConnection", str(connection_id or "active")
        )

    adapter = _get_pinterest_adapter()
    settings = get_settings()
    now = datetime.now(timezone.utc)
    discovered_rows: list[PinterestAccount] = []

    for conn, provider in conn_pairs:
        scope_rows = list(
            (
                await db.execute(
                    select(GrantedScope.scope_name).where(GrantedScope.connection_id == conn.id)
                )
            )
            .scalars()
            .all()
        )
        access_token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.PINTEREST.value,
            connection_id=conn.id,
        )
        try:
            accounts = await adapter.discover_accounts(
                provider_key=ProviderKey.PINTEREST.value,
                access_token=access_token,
                scopes=scope_rows,
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except PinterestApiError as exc:
            await record_rate_limit_outcome(
                db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
            )
            raise ValidationException(f"Pinterest discovery failed: {exc.message}") from exc

        if include_health_check:
            health = await adapter.validate_connection(
                provider_key=ProviderKey.PINTEREST.value,
                access_token=access_token,
                token_expires_at=conn.token_expires_at,
            )
            conn.sanitized_last_error = None if health.healthy else health.sanitized_message

        if not accounts:
            _record_sync_log(
                db,
                organization_id=org_id,
                account_db_id=None,
                sync_type="ACCOUNT_DISCOVERY",
                rate_limit_category="org_read",
                status="NO_ELIGIBLE_ACCOUNT",
                items_processed=0,
                details={"message": "Authenticated Pinterest user has no accessible profile."},
            )
            continue

        existing_ext = {
            ea.provider_account_id: ea
            for ea in (
                await db.execute(
                    select(ExternalAccount).where(ExternalAccount.connection_id == conn.id)
                )
            )
            .scalars()
            .all()
        }

        for item in accounts:
            uid = item.provider_account_id
            meta = dict(item.provider_metadata or {})
            ext = existing_ext.get(uid)
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=uid,
                    account_name=item.account_name,
                    display_name=item.display_name,
                    account_type=item.account_type,
                    provider_user_id=uid,
                    profile_image_url=item.profile_image_url,
                    granted_scopes=scope_rows,
                    available_capabilities=item.available_capabilities,
                    provider_metadata=meta,
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
                existing_ext[uid] = ext

            acct = (
                await db.execute(
                    select(PinterestAccount).where(
                        PinterestAccount.organization_id == org_id,
                        PinterestAccount.connection_id == conn.id,
                        PinterestAccount.pinterest_user_id == uid,
                    )
                )
            ).scalar_one_or_none()
            if acct is None:
                active_acct_count = (
                    await db.execute(
                        select(func.count())
                        .select_from(PinterestAccount)
                        .where(
                            PinterestAccount.organization_id == org_id,
                            PinterestAccount.is_deleted.is_(False),
                        )
                    )
                ).scalar() or 0
                max_accounts = await _enforce_pinterest_entitlement(
                    db, organization_id=org_id, feature_key="pinterest.accounts.max"
                )
                if max_accounts is not None and active_acct_count >= max_accounts:
                    raise QuotaExhaustedException(
                        message=(
                            f"Plan limit reached for Pinterest connected accounts "
                            f"({active_acct_count}/{max_accounts})."
                        ),
                        feature_key="pinterest.accounts.max",
                        allowance=max_accounts,
                        consumed=int(active_acct_count),
                    )
                acct = PinterestAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    pinterest_user_id=uid,
                    username=str(meta.get("username") or item.account_name),
                )
                db.add(acct)

            acct.is_deleted = False
            acct.deleted_at = None
            acct.external_account_id = ext.id
            acct.username = str(meta.get("username") or item.account_name)
            acct.display_name = item.display_name
            acct.business_name = meta.get("business_name")
            acct.account_type = str(item.account_type or "PINNER").upper()
            acct.profile_url = meta.get("profile_url")
            acct.profile_image_url = item.profile_image_url
            acct.website_url = meta.get("website_url")
            acct.about = meta.get("about")
            acct.access_tier = str(
                meta.get("access_tier") or settings.PINTEREST_ACCESS_TIER or "TRIAL"
            ).upper()
            acct.follower_count = int(meta.get("follower_count") or 0)
            acct.following_count = int(meta.get("following_count") or 0)
            acct.board_count = int(meta.get("board_count") or 0)
            acct.pin_count = int(meta.get("pin_count") or 0)
            acct.monthly_views = int(meta.get("monthly_views") or 0)
            acct.granted_scopes_json = scope_rows
            acct.sync_interval_seconds = settings.PINTEREST_DEFAULT_SYNC_INTERVAL_SECONDS
            acct.last_discovered_at = now
            acct.last_synced_at = now
            acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds or 600)
            acct.raw_metadata = meta
            await db.flush()
            discovered_rows.append(acct)

            _record_sync_log(
                db,
                organization_id=org_id,
                account_db_id=acct.id,
                sync_type="ACCOUNT_DISCOVERY",
                rate_limit_category="org_read",
                status="SUCCEEDED",
                items_processed=1,
                details={
                    "pinterest_user_id": uid,
                    "username": acct.username,
                    "account_type": acct.account_type,
                },
            )

        int_services._record_integration_audit(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            actor_user_id=tenant_context.user.id,
            action="pinterest:account_discovered",
            resource_type="integration_connection",
            resource_id=str(conn.id),
            payload={"accounts_discovered": len(discovered_rows)},
        )

    await db.commit()
    for row in discovered_rows:
        await db.refresh(row)
    return discovered_rows


async def list_pinterest_accounts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[PinterestAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(PinterestAccount)
        .where(
            PinterestAccount.organization_id == tenant_context.organization.id,
            PinterestAccount.is_deleted.is_(False),
        )
        .order_by(PinterestAccount.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(PinterestAccount.connection_id == connection_id)
    return list((await db.execute(stmt)).scalars().all())


async def get_pinterest_account(
    db: AsyncSession, account_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestAccount:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    acct = (
        await db.execute(
            select(PinterestAccount).where(
                PinterestAccount.id == account_db_id,
                PinterestAccount.organization_id == tenant_context.organization.id,
                PinterestAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not acct:
        raise ResourceNotFoundException("PinterestAccount", str(account_db_id))
    return acct


async def check_pinterest_account_health(
    db: AsyncSession, account_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    acct, conn, _ = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=account_db_id
    )
    adapter = _get_pinterest_adapter()
    access_token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    health = await adapter.validate_connection(
        provider_key=ProviderKey.PINTEREST.value,
        access_token=access_token,
        token_expires_at=conn.token_expires_at,
    )
    return {
        "account_db_id": str(acct.id),
        "username": acct.username,
        "account_type": acct.account_type,
        "access_tier": acct.access_tier,
        "healthy": health.healthy,
        "status": health.status,
        "token_valid": health.token_valid,
        "sanitized_message": health.sanitized_message,
        "checked_at": health.checked_at.isoformat(),
        "details": health.details,
    }


async def disconnect_pinterest_account(
    db: AsyncSession,
    account_db_id: uuid.UUID,
    tenant_context: TenantContext,
    *,
    confirm: bool = True,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    if not confirm:
        raise ValidationException(
            "Disconnecting a Pinterest account requires explicit confirmation (confirm=true)."
        )
    org_id = tenant_context.organization.id
    acct = await get_pinterest_account(db, account_db_id, tenant_context)
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == acct.connection_id,
                IntegrationConnection.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    provider = (
        await db.execute(
            select(IntegrationProvider).where(
                IntegrationProvider.provider_key == ProviderKey.PINTEREST.value
            )
        )
    ).scalar_one_or_none()

    revoked_upstream = False
    if conn is not None and provider is not None:
        oauth_cfg = await int_services._resolve_oauth_config(db, provider.id)
        client_id, client_secret = int_services._resolve_oauth_client_pair(oauth_cfg)
        vault = TokenVaultService()
        revoked_upstream = await vault.revoke_credentials(
            db,
            organization_id=org_id,
            connection=conn,
            provider=provider,
            revoke_url=oauth_cfg.revoke_url,
            client_id=client_id,
            client_secret=client_secret,
            actor_user_id=tenant_context.user.id,
        )
        conn.status = ConnectionLifecycleStatus.DISCONNECTED.value
        conn.disconnected_at = datetime.now(timezone.utc)

    # Deactivate mappings while preserving historical audit logs & published analytics snapshots
    maps = list(
        (
            await db.execute(
                select(PinterestBusinessMapping).where(
                    PinterestBusinessMapping.organization_id == org_id,
                    PinterestBusinessMapping.pinterest_account_db_id == acct.id,
                )
            )
        )
        .scalars()
        .all()
    )
    for mp in maps:
        mp.is_active = False
        if mp.integration_mapping_id is not None:
            ext_map = (
                await db.execute(
                    select(BusinessIntegrationMapping).where(
                        BusinessIntegrationMapping.id == mp.integration_mapping_id,
                        BusinessIntegrationMapping.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if ext_map:
                ext_map.is_active = False

    acct.is_deleted = True
    acct.deleted_at = datetime.now(timezone.utc)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=acct.connection_id,
        actor_user_id=tenant_context.user.id,
        action="pinterest:account_disconnected",
        resource_type="pinterest_account",
        resource_id=str(acct.id),
        payload={"revoked_upstream": revoked_upstream, "username": acct.username},
    )
    await db.commit()
    return {
        "account_db_id": str(acct.id),
        "disconnected": True,
        "revoked_upstream": revoked_upstream,
    }


# ── Business & Branch Mappings ────────────────────────────────────────────────


async def create_pinterest_mapping(
    db: AsyncSession,
    dto: PinterestMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> PinterestBusinessMapping:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    acct, conn, _ = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=dto.pinterest_account_db_id
    )

    if dto.is_default_for_publishing:
        existing_defaults = list(
            (
                await db.execute(
                    select(PinterestBusinessMapping).where(
                        PinterestBusinessMapping.organization_id == org_id,
                        PinterestBusinessMapping.business_id == dto.business_id,
                        PinterestBusinessMapping.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for existing in existing_defaults:
            existing.is_default_for_publishing = False

    ext_map = BusinessIntegrationMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        connection_id=conn.id,
        external_account_id=acct.external_account_id,
        is_active=True,
    )
    db.add(ext_map)
    await db.flush()

    mapping = PinterestBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        pinterest_account_db_id=acct.id,
        integration_mapping_id=ext_map.id,
        is_active=True,
        is_default_for_publishing=dto.is_default_for_publishing,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(mapping)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="pinterest:account_mapped",
        resource_type="pinterest_business_mapping",
        resource_id=str(mapping.id),
        payload={"pinterest_user_id": acct.pinterest_user_id, "username": acct.username},
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


async def list_pinterest_mappings(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
    pinterest_account_db_id: uuid.UUID | None = None,
) -> list[PinterestBusinessMapping]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            permission=Permission.INTEGRATIONS_VIEW.value,
        )
    stmt = (
        select(PinterestBusinessMapping)
        .where(
            PinterestBusinessMapping.organization_id == tenant_context.organization.id,
            PinterestBusinessMapping.is_active.is_(True),
        )
        .order_by(PinterestBusinessMapping.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(PinterestBusinessMapping.business_id == business_id)
    if pinterest_account_db_id is not None:
        stmt = stmt.where(
            PinterestBusinessMapping.pinterest_account_db_id == pinterest_account_db_id
        )
    return list((await db.execute(stmt)).scalars().all())


async def delete_pinterest_mapping(
    db: AsyncSession, mapping_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    mapping = (
        await db.execute(
            select(PinterestBusinessMapping).where(
                PinterestBusinessMapping.id == mapping_id,
                PinterestBusinessMapping.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not mapping:
        raise ResourceNotFoundException("PinterestBusinessMapping", str(mapping_id))

    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=mapping.business_id,
        location_id=mapping.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    mapping.is_active = False
    if mapping.integration_mapping_id is not None:
        ext_map = (
            await db.execute(
                select(BusinessIntegrationMapping).where(
                    BusinessIntegrationMapping.id == mapping.integration_mapping_id,
                    BusinessIntegrationMapping.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if ext_map:
            ext_map.is_active = False
    await db.commit()
    return {"id": str(mapping.id), "is_active": False}


# ── Boards Management ─────────────────────────────────────────────────────────


def _parse_optional_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


async def _upsert_boards_for_account(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    acct: PinterestAccount,
    conn: IntegrationConnection,
    provider: IntegrationProvider,
    adapter: PinterestAdapter,
) -> tuple[list[PinterestBoard], int]:
    access_token = await _get_valid_access_token(
        db, organization_id=organization_id, connection=conn, adapter=adapter
    )
    checkpoint = (
        await db.execute(
            select(PinterestSyncCheckpoint).where(
                PinterestSyncCheckpoint.organization_id == organization_id,
                PinterestSyncCheckpoint.pinterest_account_db_id == acct.id,
                PinterestSyncCheckpoint.resource_type == "boards",
            )
        )
    ).scalar_one_or_none()

    cursor: str | None = checkpoint.bookmark_token if checkpoint else None
    upserted: list[PinterestBoard] = []
    api_calls = 0
    now = datetime.now(timezone.utc)

    for _ in range(5):
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=ProviderKey.PINTEREST.value,
            connection_id=conn.id,
        )
        try:
            res = await adapter.list_boards(
                access_token=access_token, bookmark=cursor, page_size=25
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except PinterestApiError as exc:
            await record_rate_limit_outcome(
                db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
            )
            raise ValidationException(f"Pinterest board sync failed: {exc.message}") from exc

        api_calls += 1
        items = res.get("items") or []
        for raw_board in items:
            bid = str(raw_board.get("id") or "")
            if not bid:
                continue
            board = (
                await db.execute(
                    select(PinterestBoard).where(
                        PinterestBoard.organization_id == organization_id,
                        PinterestBoard.pinterest_account_db_id == acct.id,
                        PinterestBoard.board_id == bid,
                    )
                )
            ).scalar_one_or_none()
            if board is None:
                board = PinterestBoard(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    pinterest_account_db_id=acct.id,
                    board_id=bid,
                    name=str(raw_board.get("name") or f"Board {bid}")[:180],
                )
                db.add(board)

            board.is_deleted = False
            board.name = str(raw_board.get("name") or board.name)[:180]
            board.description = raw_board.get("description")
            board.privacy = str(
                raw_board.get("privacy") or PinterestBoardPrivacy.PUBLIC.value
            ).upper()
            owner = raw_board.get("owner") or {}
            if isinstance(owner, dict):
                board.owner_username = owner.get("username") or acct.username
            media = raw_board.get("media") or {}
            if isinstance(media, dict):
                board.cover_image_url = media.get("image_cover_url") or board.cover_image_url
            board.pin_count = int(raw_board.get("pin_count") or 0)
            board.follower_count = int(raw_board.get("follower_count") or 0)
            board.board_pins_modified_at = _parse_optional_dt(
                raw_board.get("board_pins_modified_at")
            )
            board.last_synced_at = now
            board.raw_metadata = {k: v for k, v in raw_board.items() if k != "_rate_limit"}
            upserted.append(board)

        cursor = res.get("bookmark")
        if not cursor:
            break

    if checkpoint is None:
        checkpoint = PinterestSyncCheckpoint(
            id=uuid.uuid4(),
            organization_id=organization_id,
            pinterest_account_db_id=acct.id,
            resource_type="boards",
        )
        db.add(checkpoint)
    checkpoint.bookmark_token = cursor
    checkpoint.last_synced_at = now
    checkpoint.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds or 600)

    _record_sync_log(
        db,
        organization_id=organization_id,
        account_db_id=acct.id,
        sync_type="BOARD_SYNC",
        rate_limit_category="org_read",
        status="SUCCEEDED",
        items_processed=len(upserted),
        api_calls_made=api_calls,
        cursor_value=cursor,
    )
    await db.flush()
    return upserted, api_calls


async def sync_pinterest_boards(
    db: AsyncSession,
    account_db_id: uuid.UUID,
    tenant_context: TenantContext,
) -> list[PinterestBoard]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    org_id = tenant_context.organization.id
    acct, conn, provider = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=account_db_id
    )
    if not has_required_scopes(acct.granted_scopes_json, (PINTEREST_SCOPE_BOARDS_READ,)):
        raise ValidationException(
            "Pinterest account lacks required 'boards:read' OAuth scope. Please reauthorize."
        )
    adapter = _get_pinterest_adapter()
    rows, _ = await _upsert_boards_for_account(
        db,
        organization_id=org_id,
        acct=acct,
        conn=conn,
        provider=provider,
        adapter=adapter,
    )
    await db.commit()
    for row in rows:
        await db.refresh(row)
    return rows


async def list_pinterest_boards(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    pinterest_account_db_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    privacy: str | None = None,
) -> list[PinterestBoard]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            permission=Permission.POSTS_VIEW.value,
        )
    stmt = (
        select(PinterestBoard)
        .where(
            PinterestBoard.organization_id == tenant_context.organization.id,
            PinterestBoard.is_deleted.is_(False),
        )
        .order_by(PinterestBoard.created_at.desc())
    )
    if pinterest_account_db_id is not None:
        stmt = stmt.where(PinterestBoard.pinterest_account_db_id == pinterest_account_db_id)
    if business_id is not None:
        stmt = stmt.where(PinterestBoard.business_id == business_id)
    if privacy:
        stmt = stmt.where(PinterestBoard.privacy == privacy.strip().upper())
    return list((await db.execute(stmt)).scalars().all())


async def get_pinterest_board(
    db: AsyncSession, board_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestBoard:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    board = (
        await db.execute(
            select(PinterestBoard).where(
                PinterestBoard.id == board_db_id,
                PinterestBoard.organization_id == tenant_context.organization.id,
                PinterestBoard.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not board:
        raise ResourceNotFoundException("PinterestBoard", str(board_db_id))
    return board


async def create_pinterest_board(
    db: AsyncSession,
    dto: PinterestBoardCreateRequestDTO,
    tenant_context: TenantContext,
) -> PinterestBoard:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    if dto.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context=tenant_context,
            business_id=dto.business_id,
            permission=Permission.POSTS_PUBLISH.value,
        )

    acct, conn, provider = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=dto.pinterest_account_db_id
    )
    if not has_required_scopes(acct.granted_scopes_json, (PINTEREST_SCOPE_BOARDS_WRITE,)):
        raise ValidationException(
            "Creating Pinterest boards requires the 'boards:write' OAuth scope. Please reauthorize."
        )

    name, desc, privacy = validate_board_payload(
        name=dto.name,
        description=dto.description,
        privacy=dto.privacy,
        granted_scopes=acct.granted_scopes_json,
        require_name=True,
    )
    adapter = _get_pinterest_adapter()
    access_token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=provider.id,
        provider_key=ProviderKey.PINTEREST.value,
        connection_id=conn.id,
    )
    try:
        raw = await adapter.create_board(
            access_token=access_token,
            name=str(name),
            description=desc,
            privacy=str(privacy or "PUBLIC"),
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
    except PinterestApiError as exc:
        await record_rate_limit_outcome(
            db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
        )
        raise ValidationException(f"Pinterest create board failed: {exc.message}") from exc

    now = datetime.now(timezone.utc)
    board = PinterestBoard(
        id=uuid.uuid4(),
        organization_id=org_id,
        pinterest_account_db_id=acct.id,
        business_id=dto.business_id,
        board_id=str(raw.get("id") or ""),
        name=str(raw.get("name") or name),
        description=raw.get("description") or desc,
        privacy=str(raw.get("privacy") or privacy or "PUBLIC").upper(),
        owner_username=acct.username,
        pin_count=int(raw.get("pin_count") or 0),
        follower_count=int(raw.get("follower_count") or 0),
        last_synced_at=now,
        raw_metadata={k: v for k, v in raw.items() if k != "_rate_limit"},
    )
    db.add(board)
    acct.board_count = (acct.board_count or 0) + 1

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="pinterest:board_created",
        resource_type="pinterest_board",
        resource_id=str(board.id),
        payload={"board_id": board.board_id, "privacy": board.privacy},
    )
    await db.commit()
    await db.refresh(board)
    return board


async def update_pinterest_board(
    db: AsyncSession,
    board_db_id: uuid.UUID,
    dto: PinterestBoardUpdateRequestDTO,
    tenant_context: TenantContext,
) -> PinterestBoard:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    board = await get_pinterest_board(db, board_db_id, tenant_context)
    acct, conn, provider = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=board.pinterest_account_db_id
    )
    if dto.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context=tenant_context,
            business_id=dto.business_id,
            permission=Permission.POSTS_PUBLISH.value,
        )

    if not has_required_scopes(acct.granted_scopes_json, (PINTEREST_SCOPE_BOARDS_WRITE,)):
        raise ValidationException(
            "Updating Pinterest boards requires the 'boards:write' OAuth scope."
        )

    name, desc, privacy = validate_board_payload(
        name=dto.name,
        description=dto.description,
        privacy=dto.privacy,
        granted_scopes=acct.granted_scopes_json,
        require_name=False,
    )
    patch_body: dict[str, Any] = {}
    if name is not None:
        patch_body["name"] = name
    if desc is not None:
        patch_body["description"] = desc
    if privacy is not None:
        patch_body["privacy"] = privacy

    if patch_body:
        adapter = _get_pinterest_adapter()
        access_token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.PINTEREST.value,
            connection_id=conn.id,
        )
        try:
            await adapter.update_board(
                access_token=access_token, board_id=board.board_id, payload=patch_body
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except PinterestApiError as exc:
            await record_rate_limit_outcome(
                db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
            )
            raise ValidationException(f"Pinterest update board failed: {exc.message}") from exc

    if name is not None:
        board.name = name
    if desc is not None:
        board.description = desc
    if privacy is not None:
        board.privacy = privacy
    if dto.business_id is not None:
        board.business_id = dto.business_id
    board.last_synced_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(board)
    return board


async def list_board_pins(
    db: AsyncSession, board_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    org_id = tenant_context.organization.id
    board = await get_pinterest_board(db, board_db_id, tenant_context)
    acct, conn, _ = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=board.pinterest_account_db_id
    )
    adapter = _get_pinterest_adapter()
    access_token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    remote = await adapter.list_board_pins(
        access_token=access_token, board_id=board.board_id, page_size=25
    )
    local_pins = list(
        (
            await db.execute(
                select(PinterestPin)
                .where(
                    PinterestPin.organization_id == org_id,
                    PinterestPin.board_db_id == board.id,
                    PinterestPin.is_deleted.is_(False),
                )
                .order_by(PinterestPin.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "board_id": board.board_id,
        "board_name": board.name,
        "privacy": board.privacy,
        "remote_items": remote.get("items") or [],
        "local_pins_count": len(local_pins),
        "bookmark": remote.get("bookmark"),
    }


# ── S3 Media Staging & 3-Step /v5/media Video Upload ──────────────────────────


async def presign_pinterest_media_upload(
    db: AsyncSession,
    dto: PinterestMediaPresignRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    acct, _, _ = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=dto.pinterest_account_db_id
    )
    kind, safe_filename, canonical_mime = validate_pinterest_media_presign(
        media_kind=dto.media_kind,
        filename=dto.filename,
        mime_type=dto.mime_type,
        file_size_bytes=dto.file_size_bytes,
    )
    size_mb = max(1, (dto.file_size_bytes + 1048575) // 1048576)
    await _enforce_pinterest_entitlement(
        db, organization_id=org_id, feature_key="pinterest.storage.mb", units=size_mb, reserve=True
    )

    upload_id = uuid.uuid4()
    media_ref_token = f"pinm_{secrets.token_urlsafe(18)}"
    clean_name = "".join(
        c if (c.isalnum() or c in {".", "-", "_"}) else "_" for c in safe_filename
    )[:120]
    s3_key = f"tenants/{org_id}/pinterest/{acct.id}/{upload_id}/{clean_name}"
    presigned_url = build_presigned_media_url(s3_key, expires_in_seconds=900, method="PUT")

    media_row = PinterestMediaUpload(
        id=upload_id,
        organization_id=org_id,
        pinterest_account_db_id=acct.id,
        media_ref_token=media_ref_token,
        media_kind=kind,
        s3_key=s3_key,
        original_filename=safe_filename,
        mime_type=canonical_mime,
        file_size_bytes=dto.file_size_bytes,
        upload_state=PinterestMediaState.PRESIGNED.value,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    db.add(media_row)
    await db.commit()

    return {
        "media_upload_id": media_row.id,
        "media_ref_token": media_ref_token,
        "media_kind": kind,
        "presigned_upload_url": presigned_url,
        "expires_in_seconds": 900,
        "upload_state": media_row.upload_state,
    }


async def complete_pinterest_media_upload(
    db: AsyncSession,
    media_upload_id: uuid.UUID,
    tenant_context: TenantContext,
    *,
    register_with_pinterest: bool = True,
) -> PinterestMediaUpload:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    media_row = (
        await db.execute(
            select(PinterestMediaUpload).where(
                PinterestMediaUpload.id == media_upload_id,
                PinterestMediaUpload.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not media_row:
        raise ResourceNotFoundException("PinterestMediaUpload", str(media_upload_id))

    acct, conn, _ = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=media_row.pinterest_account_db_id
    )
    adapter = _get_pinterest_adapter()

    if not adapter.sandbox_mode and media_row.s3_key:
        exists, remote_size, _ = await head_object(media_row.s3_key)
        if not exists or (remote_size or 0) <= 0:
            raise ValidationException("Staged media object is not yet present in S3 storage.")
        media_row.file_size_bytes = int(remote_size or media_row.file_size_bytes)

    media_row.upload_state = PinterestMediaState.MEDIA_READY.value

    if media_row.media_kind == "VIDEO" and register_with_pinterest:
        if not has_required_scopes(acct.granted_scopes_json, (PINTEREST_SCOPE_PINS_WRITE,)):
            raise ValidationException(
                "Registering Pinterest video media requires the 'pins:write' OAuth scope."
            )
        access_token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        file_bytes = b"sandbox-mp4-video-stream"
        if not adapter.sandbox_mode and media_row.s3_key:
            end_byte = max(0, media_row.file_size_bytes - 1)
            status_code, fetched_bytes = await get_object_range(
                media_row.s3_key, start_byte=0, end_byte=end_byte
            )
            if status_code not in (200, 206):
                raise ValidationException("Unable to read staged video bytes from S3 storage.")
            file_bytes = fetched_bytes
        try:
            reg = await adapter.register_and_upload_video(
                access_token=access_token,
                file_bytes=file_bytes,
                filename=media_row.original_filename,
                mime_type=media_row.mime_type,
            )
        except PinterestApiError as exc:
            media_row.upload_state = PinterestMediaState.FAILED.value
            media_row.last_error = exc.message[:490]
            await db.commit()
            raise ValidationException(f"Pinterest /v5/media upload failed: {exc.message}") from exc

        media_row.pinterest_media_id = str(reg.get("media_id") or "")
        upstream_status = str(reg.get("status") or "processing").lower()
        if upstream_status == "succeeded":
            media_row.upload_state = PinterestMediaState.SUCCEEDED.value
            media_row.completed_at = datetime.now(timezone.utc)
        elif upstream_status == "failed":
            media_row.upload_state = PinterestMediaState.FAILED.value
        else:
            media_row.upload_state = PinterestMediaState.PROCESSING.value
        media_row.processing_details_json = dict(reg)
    else:
        media_row.upload_state = PinterestMediaState.SUCCEEDED.value
        media_row.completed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(media_row)
    return media_row


async def stage_media_upload_from_s3(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    pinterest_account_db_id: uuid.UUID,
    media_kind: str,
    s3_key: str,
    filename: str,
    mime_type: str,
    byte_length: int,
    register_with_pinterest: bool = True,
) -> PinterestMediaUpload:
    """Create a staged PinterestMediaUpload from an existing tenant S3 media object."""
    acct, conn, _ = await _load_account_with_connection(
        db, organization_id=organization_id, account_db_id=pinterest_account_db_id
    )
    kind_upper = media_kind.upper()
    media_row = PinterestMediaUpload(
        id=uuid.uuid4(),
        organization_id=organization_id,
        pinterest_account_db_id=acct.id,
        media_ref_token=f"pinm_{secrets.token_urlsafe(18)}",
        media_kind=kind_upper,
        s3_key=s3_key,
        original_filename=filename[:255],
        mime_type=mime_type[:120],
        file_size_bytes=max(1, int(byte_length)),
        upload_state=PinterestMediaState.MEDIA_READY.value,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(media_row)
    await db.flush()

    adapter = _get_pinterest_adapter()
    if kind_upper == "VIDEO" and register_with_pinterest and not adapter.sandbox_mode:
        if not has_required_scopes(acct.granted_scopes_json, (PINTEREST_SCOPE_PINS_WRITE,)):
            raise ValidationException(
                "Registering Pinterest video media requires the 'pins:write' OAuth scope."
            )
        access_token = await _get_valid_access_token(
            db, organization_id=organization_id, connection=conn, adapter=adapter
        )
        end_byte = max(0, media_row.file_size_bytes - 1)
        status_code, fetched_bytes = await get_object_range(s3_key, start_byte=0, end_byte=end_byte)
        if status_code not in (200, 206):
            raise ValidationException("Unable to read staged video bytes from S3 storage.")
        try:
            reg = await adapter.register_and_upload_video(
                access_token=access_token,
                file_bytes=fetched_bytes,
                filename=media_row.original_filename,
                mime_type=media_row.mime_type,
            )
        except PinterestApiError as exc:
            media_row.upload_state = PinterestMediaState.FAILED.value
            media_row.last_error = exc.message[:490]
            await db.flush()
            raise ValidationException(f"Pinterest /v5/media upload failed: {exc.message}") from exc

        media_row.pinterest_media_id = str(reg.get("media_id") or "")
        upstream_status = str(reg.get("status") or "processing").lower()
        if upstream_status == "succeeded":
            media_row.upload_state = PinterestMediaState.SUCCEEDED.value
            media_row.completed_at = datetime.now(timezone.utc)
        elif upstream_status == "failed":
            media_row.upload_state = PinterestMediaState.FAILED.value
        else:
            media_row.upload_state = PinterestMediaState.PROCESSING.value
        media_row.processing_details_json = dict(reg)
    else:
        media_row.upload_state = PinterestMediaState.SUCCEEDED.value
        media_row.completed_at = datetime.now(timezone.utc)

    await db.flush()
    return media_row


async def list_pinterest_media_uploads(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    pinterest_account_db_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[PinterestMediaUpload]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    stmt = (
        select(PinterestMediaUpload)
        .where(PinterestMediaUpload.organization_id == tenant_context.organization.id)
        .order_by(PinterestMediaUpload.created_at.desc())
        .limit(max(1, min(200, limit)))
    )
    if pinterest_account_db_id is not None:
        stmt = stmt.where(PinterestMediaUpload.pinterest_account_db_id == pinterest_account_db_id)
    return list((await db.execute(stmt)).scalars().all())


async def get_pinterest_media_status(
    db: AsyncSession, media_upload_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestMediaUpload:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    org_id = tenant_context.organization.id
    media_row = (
        await db.execute(
            select(PinterestMediaUpload).where(
                PinterestMediaUpload.id == media_upload_id,
                PinterestMediaUpload.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not media_row:
        raise ResourceNotFoundException("PinterestMediaUpload", str(media_upload_id))

    if media_row.pinterest_media_id and media_row.upload_state in {
        PinterestMediaState.REGISTERED.value,
        PinterestMediaState.PROCESSING.value,
    }:
        _, conn, _ = await _load_account_with_connection(
            db, organization_id=org_id, account_db_id=media_row.pinterest_account_db_id
        )
        adapter = _get_pinterest_adapter()
        access_token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        status_res = await adapter.poll_media_status(
            access_token=access_token, media_id=media_row.pinterest_media_id
        )
        upstream = str(status_res.get("status") or "processing").lower()
        if upstream == "succeeded":
            media_row.upload_state = PinterestMediaState.SUCCEEDED.value
            media_row.completed_at = datetime.now(timezone.utc)
        elif upstream == "failed":
            media_row.upload_state = PinterestMediaState.FAILED.value
        media_row.processing_details_json = {
            k: v for k, v in status_res.items() if k != "_rate_limit"
        }
        await db.commit()
        await db.refresh(media_row)
    return media_row


# ── Pins Publishing, Approval, Scheduling & Lifecycle ─────────────────────────


async def _load_pin_for_tenant(
    db: AsyncSession, organization_id: uuid.UUID, pin_db_id: uuid.UUID
) -> PinterestPin:
    pin = (
        await db.execute(
            select(PinterestPin).where(
                PinterestPin.id == pin_db_id,
                PinterestPin.organization_id == organization_id,
                PinterestPin.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not pin:
        raise ResourceNotFoundException("PinterestPin", str(pin_db_id))
    return pin


async def _build_pinterest_pin_payload(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    pin: PinterestPin,
    adapter: PinterestAdapter,
    access_token: str,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"board_id": pin.remote_board_id}
    if pin.board_section_id:
        payload["board_section_id"] = pin.board_section_id
    if pin.title:
        payload["title"] = pin.title
    if pin.description:
        payload["description"] = pin.description
    if pin.link_url:
        payload["link"] = pin.link_url
    if pin.alt_text:
        payload["alt_text"] = pin.alt_text
    if pin.dominant_color:
        payload["dominant_color"] = pin.dominant_color

    src = pin.media_source_type
    if src == PinterestMediaSourceType.IMAGE_URL.value:
        payload["media_source"] = {"source_type": "image_url", "url": pin.media_url}
    elif src == PinterestMediaSourceType.IMAGE_BASE64.value:
        if not pin.media_upload_id:
            raise ValidationException("Staged image upload is missing for image_base64 Pin.")
        media = (
            await db.execute(
                select(PinterestMediaUpload).where(
                    PinterestMediaUpload.id == pin.media_upload_id,
                    PinterestMediaUpload.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not media:
            raise ResourceNotFoundException("PinterestMediaUpload", str(pin.media_upload_id))
        if adapter.sandbox_mode:
            raw_bytes = b"sandbox-pinterest-image-bytes"
        else:
            if not media.s3_key:
                raise ValidationException("S3 object key missing for image_base64 upload.")
            status_code, raw_bytes = await get_object_range(
                media.s3_key, start_byte=0, end_byte=max(0, media.file_size_bytes - 1)
            )
            if status_code not in (200, 206):
                raise ValidationException("Failed to fetch staged image bytes from S3 storage.")
        payload["media_source"] = {
            "source_type": "image_base64",
            "content_type": media.mime_type,
            "data": base64.b64encode(raw_bytes).decode("ascii"),
        }
    elif src == PinterestMediaSourceType.MULTIPLE_IMAGE_URLS.value:
        payload["media_source"] = {
            "source_type": "multiple_image_urls",
            "items": pin.carousel_items_json,
        }
    elif src == PinterestMediaSourceType.VIDEO_ID.value:
        if not pin.media_upload_id:
            raise ValidationException("Staged video upload is missing for video_id Pin.")
        media = (
            await db.execute(
                select(PinterestMediaUpload).where(
                    PinterestMediaUpload.id == pin.media_upload_id,
                    PinterestMediaUpload.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not media:
            raise ResourceNotFoundException("PinterestMediaUpload", str(pin.media_upload_id))
        if not media.pinterest_media_id:
            # Ensure video registration occurred
            raw_bytes = b"sandbox-pinterest-video-bytes"
            if not adapter.sandbox_mode and media.s3_key:
                _, raw_bytes = await get_object_range(
                    media.s3_key, start_byte=0, end_byte=max(0, media.file_size_bytes - 1)
                )
            reg = await adapter.register_and_upload_video(
                access_token=access_token,
                file_bytes=raw_bytes,
                filename=media.original_filename,
                mime_type=media.mime_type,
            )
            media.pinterest_media_id = str(reg.get("media_id") or "")
            media.upload_state = (
                PinterestMediaState.SUCCEEDED.value
                if str(reg.get("status") or "").lower() == "succeeded"
                else PinterestMediaState.PROCESSING.value
            )
        if media.upload_state != PinterestMediaState.SUCCEEDED.value and media.pinterest_media_id:
            polled = await adapter.poll_media_status(
                access_token=access_token, media_id=media.pinterest_media_id
            )
            if str(polled.get("status") or "").lower() == "succeeded":
                media.upload_state = PinterestMediaState.SUCCEEDED.value
                media.completed_at = datetime.now(timezone.utc)
            elif str(polled.get("status") or "").lower() == "failed":
                media.upload_state = PinterestMediaState.FAILED.value
                raise ValidationException("Pinterest video processing failed upstream.")
            else:
                raise ValidationException(
                    "Pinterest video upload is still processing upstream; retry shortly."
                )

        video_source: dict[str, Any] = {
            "source_type": "video_id",
            "media_id": media.pinterest_media_id,
        }
        if pin.cover_image_url:
            video_source["cover_image_url"] = pin.cover_image_url
        else:
            video_source["cover_image_key_frame_time_ms"] = (
                pin.cover_image_key_frame_time_ms
                if pin.cover_image_key_frame_time_ms is not None
                else 0
            )
        payload["media_source"] = video_source

    return payload


async def _dispatch_pin_publish(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    pin: PinterestPin,
    actor_user_id: uuid.UUID | None = None,
) -> PinterestPin:
    acct, conn, provider = await _load_account_with_connection(
        db, organization_id=organization_id, account_db_id=pin.pinterest_account_db_id
    )
    if not has_required_scopes(acct.granted_scopes_json, (PINTEREST_SCOPE_PINS_WRITE,)):
        pin.lifecycle_status = PinterestPinLifecycleStatus.FAILED.value
        pin.sanitized_error = "Pinterest account lacks 'pins:write' OAuth scope."
        await db.flush()
        raise ValidationException(pin.sanitized_error)

    adapter = _get_pinterest_adapter()
    now = datetime.now(timezone.utc)
    pin.lifecycle_status = PinterestPinLifecycleStatus.PUBLISHING.value
    pin.last_attempt_at = now
    pin.retry_count = (pin.retry_count or 0) + 1
    await db.flush()

    access_token = await _get_valid_access_token(
        db, organization_id=organization_id, connection=conn, adapter=adapter
    )
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=organization_id,
        provider_id=provider.id,
        provider_key=ProviderKey.PINTEREST.value,
        connection_id=conn.id,
    )

    try:
        payload = await _build_pinterest_pin_payload(
            db,
            organization_id=organization_id,
            pin=pin,
            adapter=adapter,
            access_token=access_token,
        )
        remote = await adapter.create_pin(access_token=access_token, payload=payload)
        await record_rate_limit_outcome(db, rl_state, success=True)
    except PinterestApiError as exc:
        await record_rate_limit_outcome(
            db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
        )
        category, _ = classify_provider_error(
            status_code=exc.status_code, error_code=exc.code, message=exc.message
        )
        if category == ProviderErrorCategory.PERMANENT_AUTH:
            conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            conn.reauthorization_required_at = now
            conn.sanitized_last_error = exc.message[:400]
        pin.lifecycle_status = PinterestPinLifecycleStatus.FAILED.value
        pin.sanitized_error = exc.message[:490]
        _record_sync_log(
            db,
            organization_id=organization_id,
            account_db_id=acct.id,
            sync_type="PIN_PUBLISH",
            rate_limit_category="org_write",
            status="FAILED",
            rate_limit_remaining=exc.rate_limit_remaining,
            sanitized_error=exc.message,
            details={"pin_db_id": str(pin.id), "error_category": category.value},
        )
        await db.flush()
        return pin
    except ValidationException as exc:
        pin.lifecycle_status = PinterestPinLifecycleStatus.FAILED.value
        pin.sanitized_error = exc.message[:490]
        await db.flush()
        raise

    pin.pinterest_pin_id = str(remote.get("id") or "")
    pin.pin_url = str(
        remote.get("pin_url") or f"https://www.pinterest.com/pin/{pin.pinterest_pin_id}/"
    )
    pin.lifecycle_status = PinterestPinLifecycleStatus.PUBLISHED.value
    pin.is_trial_restricted = acct.access_tier != "STANDARD"
    pin.published_at = now
    pin.sanitized_error = None
    pin.provider_response = {k: v for k, v in remote.items() if k != "_rate_limit"}

    _record_sync_log(
        db,
        organization_id=organization_id,
        account_db_id=acct.id,
        sync_type="PIN_PUBLISH",
        rate_limit_category="org_write",
        status="SUCCEEDED",
        items_processed=1,
        details={
            "pin_db_id": str(pin.id),
            "pinterest_pin_id": pin.pinterest_pin_id,
            "is_trial_restricted": pin.is_trial_restricted,
        },
    )
    int_services._record_integration_audit(
        db,
        organization_id=organization_id,
        business_id=pin.business_id,
        actor_user_id=actor_user_id,
        action="pinterest:pin_published",
        resource_type="pinterest_pin",
        resource_id=str(pin.id),
        payload={"pinterest_pin_id": pin.pinterest_pin_id, "board_id": pin.remote_board_id},
    )
    await db.flush()
    return pin


async def create_pinterest_pin(
    db: AsyncSession,
    dto: PinterestPinCreateRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id

    if idempotency_key:
        existing = (
            await db.execute(
                select(PinterestPin).where(
                    PinterestPin.organization_id == org_id,
                    PinterestPin.idempotency_key == idempotency_key,
                    PinterestPin.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing

    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    acct, _, _ = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=dto.pinterest_account_db_id
    )
    board = await get_pinterest_board(db, dto.board_db_id, tenant_context)
    if board.pinterest_account_db_id != acct.id:
        raise ValidationException(
            "Selected Pinterest board does not belong to this Pinterest account."
        )

    await _enforce_pinterest_entitlement(
        db, organization_id=org_id, feature_key="pinterest.pins.monthly", units=1, reserve=True
    )

    cleaned = validate_pin_payload(
        title=dto.title,
        description=dto.description,
        link_url=dto.link_url,
        alt_text=dto.alt_text,
        dominant_color=dto.dominant_color,
        media_source_type=dto.media_source_type,
        media_url=dto.media_url,
        media_ref_token=dto.media_ref_token,
        carousel_items=[item.model_dump() for item in dto.carousel_items]
        if dto.carousel_items
        else None,
        cover_image_url=dto.cover_image_url,
        cover_image_key_frame_time_ms=dto.cover_image_key_frame_time_ms,
        require_media_source=True,
    )

    media_row: PinterestMediaUpload | None = None
    if dto.media_ref_token:
        media_row = (
            await db.execute(
                select(PinterestMediaUpload).where(
                    PinterestMediaUpload.organization_id == org_id,
                    PinterestMediaUpload.media_ref_token == dto.media_ref_token,
                )
            )
        ).scalar_one_or_none()
        if not media_row:
            raise ResourceNotFoundException("PinterestMediaUpload", dto.media_ref_token)

    aware_sched: datetime | None = None
    if dto.scheduled_at is not None:
        aware_sched = validate_pin_schedule_timestamp(dto.scheduled_at)

    if dto.require_approval:
        initial_status = PinterestPinLifecycleStatus.PENDING_APPROVAL.value
    elif aware_sched is not None:
        initial_status = PinterestPinLifecycleStatus.SCHEDULED.value
    elif dto.publish_immediately:
        initial_status = PinterestPinLifecycleStatus.APPROVED.value
    else:
        initial_status = PinterestPinLifecycleStatus.DRAFT.value

    pin = PinterestPin(
        id=uuid.uuid4(),
        organization_id=org_id,
        pinterest_account_db_id=acct.id,
        board_db_id=board.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        media_upload_id=media_row.id if media_row else None,
        remote_board_id=board.board_id,
        board_section_id=dto.board_section_id,
        title=cleaned["title"],
        description=cleaned["description"],
        link_url=cleaned["link_url"],
        alt_text=cleaned["alt_text"],
        dominant_color=cleaned["dominant_color"],
        media_source_type=str(cleaned["media_source_type"]),
        media_url=cleaned["media_url"],
        carousel_items_json=list(cleaned["carousel_items"]),
        cover_image_url=cleaned["cover_image_url"],
        cover_image_key_frame_time_ms=cleaned["cover_image_key_frame_time_ms"],
        lifecycle_status=initial_status,
        is_trial_restricted=acct.access_tier != "STANDARD",
        scheduled_at=aware_sched,
        idempotency_key=idempotency_key,
        created_by_user_id=tenant_context.user.id,
    )
    if initial_status in {
        PinterestPinLifecycleStatus.APPROVED.value,
        PinterestPinLifecycleStatus.SCHEDULED.value,
    }:
        pin.approved_by_user_id = tenant_context.user.id
        pin.approved_at = datetime.now(timezone.utc)

    db.add(pin)
    await db.flush()

    if dto.publish_immediately and not dto.require_approval:
        await _dispatch_pin_publish(
            db, organization_id=org_id, pin=pin, actor_user_id=tenant_context.user.id
        )

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="pinterest:pin_created",
        resource_type="pinterest_pin",
        resource_id=str(pin.id),
        payload={
            "lifecycle_status": pin.lifecycle_status,
            "media_source_type": pin.media_source_type,
        },
    )
    await db.commit()
    await db.refresh(pin)
    return pin


async def list_pinterest_pins(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    pinterest_account_db_id: uuid.UUID | None = None,
    board_db_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    lifecycle_status: str | None = None,
    limit: int = 100,
) -> list[PinterestPin]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            permission=Permission.POSTS_VIEW.value,
        )
    stmt = (
        select(PinterestPin)
        .where(
            PinterestPin.organization_id == tenant_context.organization.id,
            PinterestPin.is_deleted.is_(False),
        )
        .order_by(PinterestPin.created_at.desc())
        .limit(max(1, min(250, limit)))
    )
    if pinterest_account_db_id is not None:
        stmt = stmt.where(PinterestPin.pinterest_account_db_id == pinterest_account_db_id)
    if board_db_id is not None:
        stmt = stmt.where(PinterestPin.board_db_id == board_db_id)
    if business_id is not None:
        stmt = stmt.where(PinterestPin.business_id == business_id)
    if lifecycle_status:
        stmt = stmt.where(PinterestPin.lifecycle_status == lifecycle_status.strip().upper())
    return list((await db.execute(stmt)).scalars().all())


async def get_pinterest_pin(
    db: AsyncSession, pin_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    return await _load_pin_for_tenant(db, tenant_context.organization.id, pin_db_id)


async def submit_pin_for_approval(
    db: AsyncSession, pin_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    pin = await _load_pin_for_tenant(db, tenant_context.organization.id, pin_db_id)
    if pin.lifecycle_status not in {
        PinterestPinLifecycleStatus.DRAFT.value,
        PinterestPinLifecycleStatus.FAILED.value,
    }:
        raise ValidationException(
            f"Cannot submit Pin in '{pin.lifecycle_status}' status for approval."
        )
    pin.lifecycle_status = PinterestPinLifecycleStatus.PENDING_APPROVAL.value
    await db.commit()
    await db.refresh(pin)
    return pin


async def approve_pinterest_pin(
    db: AsyncSession, pin_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    pin = await _load_pin_for_tenant(db, tenant_context.organization.id, pin_db_id)
    if pin.lifecycle_status not in {
        PinterestPinLifecycleStatus.DRAFT.value,
        PinterestPinLifecycleStatus.PENDING_APPROVAL.value,
    }:
        raise ValidationException(f"Cannot approve Pin in '{pin.lifecycle_status}' status.")
    from app.modules.approvals.gatekeeper import enforce_legacy_channel_approve_gate

    await enforce_legacy_channel_approve_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=pin.business_id,
        location_id=pin.location_id,
        provider_key="pinterest",
        entity_id=pin.id,
    )
    pin.approved_by_user_id = tenant_context.user.id
    pin.approved_at = datetime.now(timezone.utc)
    pin.lifecycle_status = (
        PinterestPinLifecycleStatus.SCHEDULED.value
        if pin.scheduled_at is not None
        else PinterestPinLifecycleStatus.APPROVED.value
    )
    await db.commit()
    await db.refresh(pin)
    return pin


async def schedule_pinterest_pin(
    db: AsyncSession,
    pin_db_id: uuid.UUID,
    dto: PinterestPinScheduleRequestDTO,
    tenant_context: TenantContext,
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    pin = await _load_pin_for_tenant(db, tenant_context.organization.id, pin_db_id)
    if pin.lifecycle_status in {
        PinterestPinLifecycleStatus.PUBLISHED.value,
        PinterestPinLifecycleStatus.PUBLISHING.value,
    }:
        raise ValidationException("Published Pinterest Pins cannot be rescheduled.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=pin.business_id,
        location_id=pin.location_id,
        provider_key="pinterest",
        entity_id=pin.id,
        explicit_status=pin.lifecycle_status,
        actor_user_id=tenant_context.user.id,
        operation_name="pinterest_schedule_pin",
    )
    aware_sched = validate_pin_schedule_timestamp(dto.scheduled_at)
    pin.scheduled_at = aware_sched
    pin.lifecycle_status = PinterestPinLifecycleStatus.SCHEDULED.value
    if pin.approved_at is None:
        pin.approved_by_user_id = tenant_context.user.id
        pin.approved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(pin)
    return pin


async def publish_pinterest_pin_now(
    db: AsyncSession, pin_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    pin = await _load_pin_for_tenant(db, org_id, pin_db_id)
    if pin.lifecycle_status == PinterestPinLifecycleStatus.PUBLISHED.value:
        raise ConflictException("Pinterest Pin has already been published.")
    if pin.lifecycle_status == PinterestPinLifecycleStatus.PENDING_APPROVAL.value:
        raise ValidationException("Pinterest Pin must be approved prior to publishing.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=pin.business_id,
        location_id=pin.location_id,
        provider_key="pinterest",
        entity_id=pin.id,
        explicit_status=pin.lifecycle_status,
        actor_user_id=tenant_context.user.id,
        operation_name="pinterest_publish_pin_now",
    )
    await _dispatch_pin_publish(
        db, organization_id=org_id, pin=pin, actor_user_id=tenant_context.user.id
    )
    await db.commit()
    await db.refresh(pin)
    return pin


async def retry_pinterest_pin(
    db: AsyncSession, pin_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    pin = await _load_pin_for_tenant(db, org_id, pin_db_id)
    if pin.lifecycle_status != PinterestPinLifecycleStatus.FAILED.value:
        raise ValidationException("Only FAILED Pinterest Pins can be retried.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=pin.business_id,
        location_id=pin.location_id,
        provider_key="pinterest",
        entity_id=pin.id,
        explicit_status=pin.lifecycle_status,
        actor_user_id=tenant_context.user.id,
        operation_name="pinterest_retry_pin",
    )
    await _dispatch_pin_publish(
        db, organization_id=org_id, pin=pin, actor_user_id=tenant_context.user.id
    )
    await db.commit()
    await db.refresh(pin)
    return pin


async def cancel_pinterest_pin(
    db: AsyncSession, pin_db_id: uuid.UUID, tenant_context: TenantContext
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    pin = await _load_pin_for_tenant(db, tenant_context.organization.id, pin_db_id)
    if pin.lifecycle_status == PinterestPinLifecycleStatus.PUBLISHED.value:
        raise ValidationException("Published Pinterest Pins cannot be cancelled; use delete.")
    pin.lifecycle_status = PinterestPinLifecycleStatus.CANCELLED.value
    await db.commit()
    await db.refresh(pin)
    return pin


async def update_pinterest_pin(
    db: AsyncSession,
    pin_db_id: uuid.UUID,
    dto: PinterestPinUpdateRequestDTO,
    tenant_context: TenantContext,
) -> PinterestPin:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    pin = await _load_pin_for_tenant(db, org_id, pin_db_id)
    cleaned = validate_pin_payload(
        title=dto.title,
        description=dto.description,
        link_url=dto.link_url,
        alt_text=dto.alt_text,
        dominant_color=dto.dominant_color,
        require_media_source=False,
    )

    patch_body: dict[str, Any] = {}
    if dto.board_db_id is not None:
        board = await get_pinterest_board(db, dto.board_db_id, tenant_context)
        if board.pinterest_account_db_id != pin.pinterest_account_db_id:
            raise ValidationException("Target board belongs to a different Pinterest account.")
        pin.board_db_id = board.id
        pin.remote_board_id = board.board_id
        patch_body["board_id"] = board.board_id
    if dto.board_section_id is not None:
        pin.board_section_id = dto.board_section_id
        patch_body["board_section_id"] = dto.board_section_id
    if cleaned["title"] is not None:
        pin.title = cleaned["title"]
        patch_body["title"] = cleaned["title"]
    if cleaned["description"] is not None:
        pin.description = cleaned["description"]
        patch_body["description"] = cleaned["description"]
    if cleaned["link_url"] is not None:
        pin.link_url = cleaned["link_url"]
        patch_body["link"] = cleaned["link_url"]
    if cleaned["alt_text"] is not None:
        pin.alt_text = cleaned["alt_text"]
        patch_body["alt_text"] = cleaned["alt_text"]
    if cleaned["dominant_color"] is not None:
        pin.dominant_color = cleaned["dominant_color"]
        patch_body["dominant_color"] = cleaned["dominant_color"]

    if (
        pin.lifecycle_status == PinterestPinLifecycleStatus.PUBLISHED.value
        and pin.pinterest_pin_id
        and patch_body
    ):
        _, conn, provider = await _load_account_with_connection(
            db, organization_id=org_id, account_db_id=pin.pinterest_account_db_id
        )
        adapter = _get_pinterest_adapter()
        access_token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.PINTEREST.value,
            connection_id=conn.id,
        )
        try:
            await adapter.update_pin(
                access_token=access_token, pin_id=pin.pinterest_pin_id, payload=patch_body
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except PinterestApiError as exc:
            await record_rate_limit_outcome(
                db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
            )
            raise ValidationException(f"Pinterest update Pin failed: {exc.message}") from exc

    await db.commit()
    await db.refresh(pin)
    return pin


async def delete_pinterest_pin(
    db: AsyncSession,
    pin_db_id: uuid.UUID,
    tenant_context: TenantContext,
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    pin = await _load_pin_for_tenant(db, org_id, pin_db_id)

    deleted_upstream = False
    if pin.lifecycle_status == PinterestPinLifecycleStatus.PUBLISHED.value and pin.pinterest_pin_id:
        if not confirm:
            raise ValidationException(
                "Deleting a published Pinterest Pin requires explicit operator confirmation (confirm=true)."
            )
        _, conn, _ = await _load_account_with_connection(
            db, organization_id=org_id, account_db_id=pin.pinterest_account_db_id
        )
        adapter = _get_pinterest_adapter()
        access_token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        deleted_upstream = await adapter.delete_pin(
            access_token=access_token, pin_id=pin.pinterest_pin_id
        )

    pin.is_deleted = True
    pin.deleted_at = datetime.now(timezone.utc)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=pin.business_id,
        actor_user_id=tenant_context.user.id,
        action="pinterest:pin_deleted",
        resource_type="pinterest_pin",
        resource_id=str(pin.id),
        payload={"pinterest_pin_id": pin.pinterest_pin_id, "deleted_upstream": deleted_upstream},
    )
    await db.commit()
    return {
        "id": str(pin.id),
        "pinterest_pin_id": pin.pinterest_pin_id,
        "deleted": True,
        "deleted_upstream": deleted_upstream,
    }


# ── Business Analytics & Derived Board Rollup ─────────────────────────────────


def _extract_daily_and_summary(
    raw_payload: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    # Pinterest API v5 returns {"all": {"daily_metrics": [...], "summary_metrics": {...}}}
    # or keyed by ad_account/app_type
    for value in raw_payload.values():
        if isinstance(value, dict) and ("daily_metrics" in value or "summary_metrics" in value):
            return list(value.get("daily_metrics") or []), dict(value.get("summary_metrics") or {})
    return [], {}


def _build_analytics_record(
    *,
    organization_id: uuid.UUID,
    account_db_id: uuid.UUID,
    scope: str,
    date_key: str,
    metrics: dict[str, Any],
    unavailable: dict[str, str],
    pin_db_id: uuid.UUID | None = None,
    pinterest_pin_id: str | None = None,
    board_db_id: uuid.UUID | None = None,
) -> PinterestAnalyticsRecord:
    day_dt = datetime.fromisoformat(f"{date_key}T00:00:00+00:00")
    return PinterestAnalyticsRecord(
        id=uuid.uuid4(),
        organization_id=organization_id,
        pinterest_account_db_id=account_db_id,
        board_db_id=board_db_id,
        pin_db_id=pin_db_id,
        pinterest_pin_id=pinterest_pin_id,
        report_scope=scope,
        date_key=date_key,
        period_start=day_dt,
        period_end=day_dt + timedelta(days=1) - timedelta(seconds=1),
        impressions=int(metrics.get("IMPRESSION") or 0),
        pin_clicks=int(metrics.get("PIN_CLICK") or 0),
        outbound_clicks=int(metrics.get("OUTBOUND_CLICK") or 0),
        saves=int(metrics.get("SAVE") or 0),
        engagement=int(metrics.get("ENGAGEMENT") or 0),
        engagement_rate=(
            float(metrics["ENGAGEMENT_RATE"])
            if metrics.get("ENGAGEMENT_RATE") is not None
            else None
        ),
        save_rate=(float(metrics["SAVE_RATE"]) if metrics.get("SAVE_RATE") is not None else None),
        pin_click_rate=(
            float(metrics["PIN_CLICK_RATE"]) if metrics.get("PIN_CLICK_RATE") is not None else None
        ),
        outbound_click_rate=(
            float(metrics["OUTBOUND_CLICK_RATE"])
            if metrics.get("OUTBOUND_CLICK_RATE") is not None
            else None
        ),
        video_mrc_views=int(metrics.get("VIDEO_MRC_VIEW") or 0),
        video_avg_watch_time=float(metrics.get("VIDEO_AVG_WATCH_TIME") or 0.0),
        video_v50_watch_time=int(metrics.get("VIDEO_V50_WATCH_TIME") or 0),
        quartile_95_percent_view=int(metrics.get("QUARTILE_95_PERCENT_VIEW") or 0),
        unavailable_metrics_json=unavailable,
        metrics_json=metrics,
    )


async def query_pinterest_analytics(
    db: AsyncSession,
    dto: PinterestAnalyticsQueryRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id

    await _enforce_pinterest_entitlement(
        db, organization_id=org_id, feature_key="pinterest.analytics.read"
    )
    plan_history_days = await _get_analytics_history_allowance(db, org_id)
    if plan_history_days is not None:
        today_utc = datetime.now(timezone.utc).date()
        if (today_utc - dto.start_date).days > plan_history_days:
            raise EntitlementDeniedException(
                code="PLAN_HISTORY_WINDOW_EXCEEDED",
                message=(
                    f"Current plan limits Pinterest analytics history to {plan_history_days} days."
                ),
                feature_key="pinterest.analytics.history_days",
            )

    acct, conn, provider = await _load_account_with_connection(
        db, organization_id=org_id, account_db_id=dto.pinterest_account_db_id
    )
    queryable, cleaned_app, unavailable = validate_analytics_query(
        account_type=acct.account_type,
        start_date=dto.start_date,
        end_date=dto.end_date,
        metric_types=dto.metric_types,
        app_type=dto.app_types,
    )

    adapter = _get_pinterest_adapter()
    access_token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )

    created_records: list[PinterestAnalyticsRecord] = []
    derived_rollup = False
    summary_metrics: dict[str, Any] = {}
    scope = PinterestAnalyticsScope.ACCOUNT.value

    if dto.pin_db_id is not None:
        pin = await _load_pin_for_tenant(db, org_id, dto.pin_db_id)
        if not pin.pinterest_pin_id:
            raise ValidationException(
                "Pin must be published upstream before fetching Pin analytics."
            )
        scope = PinterestAnalyticsScope.PIN.value
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.PINTEREST.value,
            connection_id=conn.id,
        )
        raw = await adapter.get_pin_analytics(
            access_token=access_token,
            pin_id=pin.pinterest_pin_id,
            start_date=dto.start_date,
            end_date=dto.end_date,
            metric_types=queryable,
            app_types=cleaned_app,
            ad_account_id=dto.ad_account_id,
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
        daily_rows, summary_metrics = _extract_daily_and_summary(raw)
        for day_row in daily_rows:
            dkey = str(day_row.get("date") or dto.start_date.isoformat())
            rec = _build_analytics_record(
                organization_id=org_id,
                account_db_id=acct.id,
                scope=scope,
                date_key=dkey,
                metrics=dict(day_row.get("metrics") or {}),
                unavailable=unavailable,
                pin_db_id=pin.id,
                pinterest_pin_id=pin.pinterest_pin_id,
                board_db_id=pin.board_db_id,
            )
            db.add(rec)
            created_records.append(rec)

    elif dto.board_db_id is not None:
        # Derived rollup across published Pins in the selected board (Pinterest v5 has no /boards/{id}/analytics route)
        board = await get_pinterest_board(db, dto.board_db_id, tenant_context)
        scope = PinterestAnalyticsScope.BOARD_ROLLUP.value
        derived_rollup = True
        board_pins = list(
            (
                await db.execute(
                    select(PinterestPin).where(
                        PinterestPin.organization_id == org_id,
                        PinterestPin.board_db_id == board.id,
                        PinterestPin.is_deleted.is_(False),
                        PinterestPin.pinterest_pin_id.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        totals: dict[str, int] = {
            "IMPRESSION": 0,
            "PIN_CLICK": 0,
            "OUTBOUND_CLICK": 0,
            "SAVE": 0,
            "ENGAGEMENT": 0,
            "VIDEO_MRC_VIEW": 0,
        }
        day_buckets: dict[str, dict[str, int]] = {}
        for bp in board_pins[:20]:
            raw = await adapter.get_pin_analytics(
                access_token=access_token,
                pin_id=str(bp.pinterest_pin_id),
                start_date=dto.start_date,
                end_date=dto.end_date,
                metric_types=queryable,
                app_types=cleaned_app,
                ad_account_id=dto.ad_account_id,
            )
            daily_rows, _ = _extract_daily_and_summary(raw)
            for day_row in daily_rows:
                dkey = str(day_row.get("date") or dto.start_date.isoformat())
                m = dict(day_row.get("metrics") or {})
                bucket = day_buckets.setdefault(
                    dkey,
                    {
                        "IMPRESSION": 0,
                        "PIN_CLICK": 0,
                        "OUTBOUND_CLICK": 0,
                        "SAVE": 0,
                        "ENGAGEMENT": 0,
                        "VIDEO_MRC_VIEW": 0,
                    },
                )
                for key in bucket:
                    val = int(m.get(key) or 0)
                    bucket[key] += val
                    totals[key] += val

        for dkey in sorted(day_buckets.keys()):
            b = day_buckets[dkey]
            impr = max(1, b["IMPRESSION"])
            enriched = {
                **b,
                "ENGAGEMENT_RATE": round(b["ENGAGEMENT"] / impr, 4),
                "SAVE_RATE": round(b["SAVE"] / impr, 4),
                "PIN_CLICK_RATE": round(b["PIN_CLICK"] / impr, 4),
                "OUTBOUND_CLICK_RATE": round(b["OUTBOUND_CLICK"] / impr, 4),
            }
            rec = _build_analytics_record(
                organization_id=org_id,
                account_db_id=acct.id,
                scope=scope,
                date_key=dkey,
                metrics=enriched,
                unavailable=unavailable,
                board_db_id=board.id,
            )
            db.add(rec)
            created_records.append(rec)
        impr_total = max(1, totals["IMPRESSION"])
        summary_metrics = {
            **totals,
            "ENGAGEMENT_RATE": round(totals["ENGAGEMENT"] / impr_total, 4),
            "SAVE_RATE": round(totals["SAVE"] / impr_total, 4),
            "PIN_CLICK_RATE": round(totals["PIN_CLICK"] / impr_total, 4),
            "OUTBOUND_CLICK_RATE": round(totals["OUTBOUND_CLICK"] / impr_total, 4),
            "pins_aggregated": len(board_pins[:20]),
        }

    else:
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.PINTEREST.value,
            connection_id=conn.id,
        )
        raw = await adapter.get_user_account_analytics(
            access_token=access_token,
            start_date=dto.start_date,
            end_date=dto.end_date,
            metric_types=queryable,
            app_types=cleaned_app,
            ad_account_id=dto.ad_account_id,
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
        daily_rows, summary_metrics = _extract_daily_and_summary(raw)
        for day_row in daily_rows:
            dkey = str(day_row.get("date") or dto.start_date.isoformat())
            rec = _build_analytics_record(
                organization_id=org_id,
                account_db_id=acct.id,
                scope=scope,
                date_key=dkey,
                metrics=dict(day_row.get("metrics") or {}),
                unavailable=unavailable,
            )
            db.add(rec)
            created_records.append(rec)

    _record_sync_log(
        db,
        organization_id=org_id,
        account_db_id=acct.id,
        sync_type="ANALYTICS_QUERY",
        rate_limit_category="org_analytics",
        status="SUCCEEDED",
        items_processed=len(created_records),
        details={
            "scope": scope,
            "derived_rollup": derived_rollup,
            "start_date": dto.start_date.isoformat(),
            "end_date": dto.end_date.isoformat(),
        },
    )
    await db.commit()
    for r in created_records:
        await db.refresh(r)

    return {
        "account_db_id": acct.id,
        "account_type": acct.account_type,
        "scope": scope,
        "start_date": dto.start_date,
        "end_date": dto.end_date,
        "derived_rollup": derived_rollup,
        "summary_metrics": summary_metrics,
        "unavailable_metrics": unavailable,
        "records": created_records,
    }


async def list_pinterest_analytics_records(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    pinterest_account_db_id: uuid.UUID | None = None,
    report_scope: str | None = None,
    limit: int = 90,
) -> list[PinterestAnalyticsRecord]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    stmt = (
        select(PinterestAnalyticsRecord)
        .where(PinterestAnalyticsRecord.organization_id == tenant_context.organization.id)
        .order_by(PinterestAnalyticsRecord.period_start.desc())
        .limit(max(1, min(365, limit)))
    )
    if pinterest_account_db_id is not None:
        stmt = stmt.where(
            PinterestAnalyticsRecord.pinterest_account_db_id == pinterest_account_db_id
        )
    if report_scope:
        stmt = stmt.where(PinterestAnalyticsRecord.report_scope == report_scope.strip().upper())
    return list((await db.execute(stmt)).scalars().all())


# ── Synchronization & Background Sweeps ───────────────────────────────────────


async def _sync_single_account(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    acct: PinterestAccount,
    conn: IntegrationConnection,
    provider: IntegrationProvider,
    sync_boards: bool = True,
    sync_pins: bool = True,
    sync_analytics: bool = True,
) -> int:
    adapter = _get_pinterest_adapter()
    now = datetime.now(timezone.utc)
    total_items = 0

    if sync_boards:
        boards, _ = await _upsert_boards_for_account(
            db,
            organization_id=organization_id,
            acct=acct,
            conn=conn,
            provider=provider,
            adapter=adapter,
        )
        total_items += len(boards)

    if sync_pins:
        access_token = await _get_valid_access_token(
            db, organization_id=organization_id, connection=conn, adapter=adapter
        )
        checkpoint = (
            await db.execute(
                select(PinterestSyncCheckpoint).where(
                    PinterestSyncCheckpoint.organization_id == organization_id,
                    PinterestSyncCheckpoint.pinterest_account_db_id == acct.id,
                    PinterestSyncCheckpoint.resource_type == "pins",
                )
            )
        ).scalar_one_or_none()
        cursor = checkpoint.bookmark_token if checkpoint else None
        pin_res = await adapter.list_pins(access_token=access_token, bookmark=cursor, page_size=25)
        items = pin_res.get("items") or []
        for raw_pin in items:
            pid = str(raw_pin.get("id") or "")
            if not pid:
                continue
            pin = (
                await db.execute(
                    select(PinterestPin).where(
                        PinterestPin.organization_id == organization_id,
                        PinterestPin.pinterest_account_db_id == acct.id,
                        PinterestPin.pinterest_pin_id == pid,
                    )
                )
            ).scalar_one_or_none()
            if pin is not None:
                if raw_pin.get("pin_metrics"):
                    pin.pin_metrics_json = dict(raw_pin["pin_metrics"])
                pin.last_synced_at = now
                total_items += 1
        if checkpoint is None:
            checkpoint = PinterestSyncCheckpoint(
                id=uuid.uuid4(),
                organization_id=organization_id,
                pinterest_account_db_id=acct.id,
                resource_type="pins",
            )
            db.add(checkpoint)
        checkpoint.bookmark_token = pin_res.get("bookmark")
        checkpoint.last_synced_at = now
        checkpoint.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds or 600)
        _record_sync_log(
            db,
            organization_id=organization_id,
            account_db_id=acct.id,
            sync_type="PIN_SYNC",
            rate_limit_category="org_read",
            status="SUCCEEDED",
            items_processed=len(items),
            cursor_value=checkpoint.bookmark_token,
        )

    if sync_analytics and acct.account_type.upper() == "BUSINESS":
        end_d = now.date()
        start_d = end_d - timedelta(days=7)
        access_token = await _get_valid_access_token(
            db, organization_id=organization_id, connection=conn, adapter=adapter
        )
        raw_an = await adapter.get_user_account_analytics(
            access_token=access_token,
            start_date=start_d,
            end_date=end_d,
            metric_types=["IMPRESSION", "PIN_CLICK", "OUTBOUND_CLICK", "SAVE", "ENGAGEMENT"],
        )
        daily_rows, _ = _extract_daily_and_summary(raw_an)
        total_items += len(daily_rows)
        _record_sync_log(
            db,
            organization_id=organization_id,
            account_db_id=acct.id,
            sync_type="ANALYTICS_SYNC",
            rate_limit_category="org_analytics",
            status="SUCCEEDED",
            items_processed=len(daily_rows),
        )

    acct.last_synced_at = now
    acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds or 600)
    await db.flush()
    return total_items


async def sync_pinterest_data(
    db: AsyncSession,
    dto: PinterestSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[PinterestSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    org_id = tenant_context.organization.id

    stmt = select(PinterestAccount).where(
        PinterestAccount.organization_id == org_id,
        PinterestAccount.is_deleted.is_(False),
    )
    if dto.pinterest_account_db_id is not None:
        stmt = stmt.where(PinterestAccount.id == dto.pinterest_account_db_id)
    accounts = list((await db.execute(stmt)).scalars().all())
    if not accounts:
        raise ResourceNotFoundException(
            "PinterestAccount", str(dto.pinterest_account_db_id or "all")
        )

    for acct in accounts:
        _, conn, provider = await _load_account_with_connection(
            db, organization_id=org_id, account_db_id=acct.id
        )
        await _sync_single_account(
            db,
            organization_id=org_id,
            acct=acct,
            conn=conn,
            provider=provider,
            sync_boards=dto.sync_boards,
            sync_pins=dto.sync_pins,
            sync_analytics=dto.sync_analytics,
        )

    await db.commit()
    logs = list(
        (
            await db.execute(
                select(PinterestSyncLog)
                .where(PinterestSyncLog.organization_id == org_id)
                .order_by(PinterestSyncLog.started_at.desc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    return logs


async def list_pinterest_sync_logs(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    pinterest_account_db_id: uuid.UUID | None = None,
    limit: int = 30,
) -> list[PinterestSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(PinterestSyncLog)
        .where(PinterestSyncLog.organization_id == tenant_context.organization.id)
        .order_by(PinterestSyncLog.started_at.desc())
        .limit(max(1, min(100, limit)))
    )
    if pinterest_account_db_id is not None:
        stmt = stmt.where(PinterestSyncLog.pinterest_account_db_id == pinterest_account_db_id)
    return list((await db.execute(stmt)).scalars().all())


# ── Worker Helpers (Called via Celery under Tenant RLS) ───────────────────────


async def dispatch_due_scheduled_pins_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    due_pins = list(
        (
            await db.execute(
                select(PinterestPin).where(
                    PinterestPin.organization_id == organization_id,
                    PinterestPin.is_deleted.is_(False),
                    PinterestPin.lifecycle_status == PinterestPinLifecycleStatus.SCHEDULED.value,
                    PinterestPin.scheduled_at.is_not(None),
                    PinterestPin.scheduled_at <= now,
                )
            )
        )
        .scalars()
        .all()
    )
    published = 0
    failed = 0
    for pin in due_pins:
        from app.core.exceptions import ConflictException
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        try:
            await enforce_channel_publish_gate(
                db,
                organization_id=organization_id,
                business_id=pin.business_id,
                location_id=pin.location_id,
                provider_key="pinterest",
                entity_id=pin.id,
                explicit_status=pin.lifecycle_status,
                operation_name="pinterest_scheduled_worker_dispatch",
            )
            updated = await _dispatch_pin_publish(
                db, organization_id=organization_id, pin=pin, actor_user_id=None
            )
            if updated.lifecycle_status == PinterestPinLifecycleStatus.PUBLISHED.value:
                published += 1
            else:
                failed += 1
        except ConflictException as exc:
            pin.lifecycle_status = PinterestPinLifecycleStatus.PENDING_APPROVAL.value
            pin.sanitized_error = exc.message[:490]
            failed += 1
        except Exception as exc:
            pin.lifecycle_status = PinterestPinLifecycleStatus.FAILED.value
            pin.sanitized_error = str(exc)[:490]
            failed += 1
    await db.commit()
    return {
        "organization_id": str(organization_id),
        "dispatched": len(due_pins),
        "published": published,
        "failed": failed,
    }


async def sync_due_pinterest_accounts_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    accts = list(
        (
            await db.execute(
                select(PinterestAccount).where(
                    PinterestAccount.organization_id == organization_id,
                    PinterestAccount.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    synced = 0
    for acct in accts:
        if acct.next_sync_at is not None and acct.next_sync_at > now:
            continue
        row = (
            await db.execute(
                select(IntegrationConnection, IntegrationProvider)
                .join(
                    IntegrationProvider, IntegrationConnection.provider_id == IntegrationProvider.id
                )
                .where(
                    IntegrationConnection.id == acct.connection_id,
                    IntegrationConnection.organization_id == organization_id,
                    IntegrationConnection.status == ConnectionLifecycleStatus.CONNECTED.value,
                )
            )
        ).first()
        if not row:
            continue
        conn, provider = row
        await _sync_single_account(
            db,
            organization_id=organization_id,
            acct=acct,
            conn=conn,
            provider=provider,
            sync_boards=True,
            sync_pins=True,
            sync_analytics=False,
        )
        synced += 1
    await db.commit()
    return {"organization_id": str(organization_id), "accounts_synced": synced}
