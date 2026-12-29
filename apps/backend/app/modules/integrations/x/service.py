"""
X (Twitter) API v2 Domain Service Layer.
Coordinates RBAC, Branch/Agency Isolation, Prompt 15 Entitlements, Encrypted Token Vault + BYOK,
GET /2/users/me Discovery, Native v2 Media Uploads, Single/Media/Reply/Quote/Thread Publishing,
Mentions Sync, Manual Reply/Like/Repost Engagement, 7-Day Search Monitors, 30-Day Analytics,
Adaptive 30-Min Polling, and X CRC + HMAC Webhook Ingestion.
"""

from __future__ import annotations

import os
import re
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
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.storage import build_presigned_media_url
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
    SubscriptionPlan,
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
    WebhookRoutingIndex,
)
from app.modules.integrations.resilience import (
    check_and_consume_rate_limit,
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService
from app.modules.integrations.x.adapter import XAdapter
from app.modules.integrations.x.client import (
    XProviderException,
    compute_x_crc_response_token,
)
from app.modules.integrations.x.models import (
    XAccount,
    XAnalyticsScope,
    XAnalyticsSnapshot,
    XApiTier,
    XBusinessMapping,
    XMediaAsset,
    XMediaProcessingState,
    XMentionAndReply,
    XMentionItemType,
    XMentionModerationStatus,
    XPost,
    XPostThread,
    XPostType,
    XPostWorkflowStatus,
    XSearchMonitor,
    XSyncLog,
    XThreadSegmentStatus,
)
from app.modules.integrations.x.schemas import (
    XAccountSyncPolicyRequestDTO,
    XByokConfigRequestDTO,
    XMappingCreateRequestDTO,
    XMediaPresignRequestDTO,
    XMediaRegisterRequestDTO,
    XPostCreateRequestDTO,
    XPostUpdateRequestDTO,
    XRecentSearchRequestDTO,
    XSearchMonitorCreateRequestDTO,
    XSyncRequestDTO,
)
from app.modules.integrations.x.validators import (
    X_NON_PUBLIC_METRICS_WINDOW_DAYS,
    compute_weighted_x_text_length,
    reject_unsupported_x_operation,
    validate_post_media_combination,
    validate_recent_search_window,
    validate_safe_external_url,
    validate_sync_interval_policy,
    validate_x_media_descriptor,
    validate_x_post_payload,
    validate_x_post_text,
)

logger = get_logger("socionai.integrations.x.service")
SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def _json_safe(value: Any) -> Any:
    """Recursively normalizes datetime/UUID fields for safe PostgreSQL JSON storage."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _get_x_adapter() -> XAdapter:
    settings = get_settings()
    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    return XAdapter(sandbox_mode=is_sandbox)


async def _enforce_optional_x_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    reserve: bool = False,
) -> None:
    """Evaluates Prompt 15 feature caps when configured on the tenant's active plan."""
    decision = await check_entitlement(
        db=db,
        organization_id=organization_id,
        feature_key=feature_key,
        requested_units=units,
    )
    if not decision.is_allowed:
        if decision.code == "FEATURE_NOT_INCLUDED_IN_PLAN":
            return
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
                    metadata_payload={"event": "x_operation"},
                )
            )
            await db.flush()


async def _enforce_starter_byok_if_required(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    has_byok_credentials: bool,
) -> None:
    """
    FinOps Rule X-QUOTA-001: If a tenant has an active plan that requires BYOK (Starter tier or
    explicit `integration.x.platform_credentials` denied), require BYOK client credentials.
    """
    if has_byok_credentials:
        return
    decision = await check_entitlement(
        db=db,
        organization_id=organization_id,
        feature_key="integration.x.platform_credentials",
        requested_units=1,
    )
    if not decision.is_allowed and decision.code != "FEATURE_NOT_INCLUDED_IN_PLAN":
        raise EntitlementDeniedException(
            code="X_BYOK_REQUIRED",
            message=(
                "Your current Starter plan requires Bring-Your-Own-Key (BYOK) X Developer App "
                "credentials to protect platform X API quota budgets."
            ),
            feature_key="integration.x.platform_credentials",
        )


async def _get_x_connections(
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
            IntegrationProvider.provider_key == ProviderKey.X.value,
        )
        .order_by(IntegrationConnection.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(IntegrationConnection.id == connection_id)
    return list((await db.execute(stmt)).all())


async def _get_valid_connection_token(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
) -> tuple[str, list[str]]:
    """
    Retrieves decrypted access token & granted scopes.
    X OAuth 2.0 tokens expire in 2 hours (7200s); auto-refreshes within 10 minutes of expiry
    using tenant BYOK credentials when configured, else platform OAuth credentials.
    """
    vault = TokenVaultService()
    bundle = await vault.retrieve_credentials(
        db, organization_id=organization_id, connection_id=connection.id
    )
    scopes = list(
        (
            await db.execute(
                select(GrantedScope.scope_name).where(GrantedScope.connection_id == connection.id)
            )
        )
        .scalars()
        .all()
    )
    now = datetime.now(timezone.utc)
    if bundle.token_expires_at is not None and bundle.token_expires_at <= now + timedelta(
        minutes=10
    ):
        if bundle.refresh_token:
            try:
                adapter = _get_x_adapter()
                provider = await int_services.resolve_provider(db, ProviderKey.X.value)
                oauth_cfg = await int_services._resolve_oauth_config(db, provider.id)
                cid, csec, _ = int_services.resolve_connection_oauth_client_pair(
                    oauth_cfg, connection=connection
                )
                refreshed = await adapter.refresh_token(
                    provider_key=ProviderKey.X.value,
                    token_url=oauth_cfg.token_url,
                    refresh_token=bundle.refresh_token,
                    client_id=cid,
                    client_secret=csec,
                )
                await vault.store_credentials(
                    db,
                    organization_id=organization_id,
                    connection=connection,
                    access_token=refreshed.access_token,
                    refresh_token=refreshed.refresh_token or bundle.refresh_token,
                    token_type=refreshed.token_type,
                    expires_in_seconds=refreshed.expires_in_seconds or 7200,
                    refresh_expires_in_seconds=refreshed.refresh_expires_in_seconds,
                    actor_user_id=None,
                )
                bundle.access_token = refreshed.access_token
                if refreshed.granted_scopes:
                    scopes = refreshed.granted_scopes
            except Exception as exc:
                connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
                connection.reauthorization_required_at = now
                connection.sanitized_last_error = f"X token refresh failed: {type(exc).__name__}"
                await db.commit()
                raise BasePlatformException(
                    message="X OAuth token expired and refresh failed; reauthorization required.",
                    code="X_REAUTHORIZATION_REQUIRED",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                ) from exc
        else:
            connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            connection.reauthorization_required_at = now
            connection.sanitized_last_error = (
                "X access token expired after 2h without 'offline.access' refresh token."
            )
            await db.commit()
            raise BasePlatformException(
                message="X OAuth token expired without offline.access grant; reconnect required.",
                code="X_REAUTHORIZATION_REQUIRED",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    return bundle.access_token, scopes


async def _get_x_account_for_org(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    x_account_db_id: uuid.UUID,
) -> tuple[XAccount, IntegrationConnection]:
    acct = (
        await db.execute(
            select(XAccount).where(
                XAccount.id == x_account_db_id,
                XAccount.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if acct is None:
        raise ResourceNotFoundException("XAccount", str(x_account_db_id))

    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == acct.connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conn is None or conn.status != ConnectionLifecycleStatus.CONNECTED.value:
        raise BasePlatformException(
            message="X connection is inactive or disconnected; reconnect required.",
            code="X_CONNECTION_INACTIVE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return acct, conn


async def _authorize_x_account_access(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    x_account_db_id: uuid.UUID,
    permission: str,
) -> list[XBusinessMapping]:
    if not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)
    maps = list(
        (
            await db.execute(
                select(XBusinessMapping).where(
                    XBusinessMapping.organization_id == tenant_context.organization.id,
                    XBusinessMapping.x_account_db_id == x_account_db_id,
                    XBusinessMapping.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_maps = [m for m in maps if tenant_context.allows_business(m.business_id)]
        if not allowed_maps:
            raise PermissionDeniedException(permission)
        maps = allowed_maps
    for m in maps:
        await authorize_business_access(
            db=db,
            tenant_context=tenant_context,
            business_id=m.business_id,
            permission=permission,
            location_id=m.location_id,
        )
    return maps


async def _detect_plan_tier_label(db: AsyncSession, organization_id: uuid.UUID) -> str:
    row = (
        await db.execute(
            select(SubscriptionPlan.code)
            .join(CustomerSubscription, CustomerSubscription.plan_id == SubscriptionPlan.id)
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
    return str(row or "").lower()


# ── Status & BYOK Credential Management ───────────────────────────────────────


async def get_x_status(db: AsyncSession, tenant_context: TenantContext) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)

    settings = get_settings()
    org_id = tenant_context.organization.id
    conns = await _get_x_connections(db, organization_id=org_id)
    byok_count = sum(1 for c, _ in conns if getattr(c, "credential_source", "PLATFORM") == "BYOK")

    acct_cnt = (
        await db.execute(
            select(func.count()).select_from(XAccount).where(XAccount.organization_id == org_id)
        )
    ).scalar() or 0
    map_cnt = (
        await db.execute(
            select(func.count())
            .select_from(XBusinessMapping)
            .where(XBusinessMapping.organization_id == org_id, XBusinessMapping.is_active.is_(True))
        )
    ).scalar() or 0
    post_cnt = (
        await db.execute(
            select(func.count())
            .select_from(XPost)
            .where(XPost.organization_id == org_id, XPost.is_deleted.is_(False))
        )
    ).scalar() or 0
    mention_cnt = (
        await db.execute(
            select(func.count())
            .select_from(XMentionAndReply)
            .where(XMentionAndReply.organization_id == org_id)
        )
    ).scalar() or 0
    monitor_cnt = (
        await db.execute(
            select(func.count())
            .select_from(XSearchMonitor)
            .where(XSearchMonitor.organization_id == org_id, XSearchMonitor.is_active.is_(True))
        )
    ).scalar() or 0
    snap_cnt = (
        await db.execute(
            select(func.count())
            .select_from(XAnalyticsSnapshot)
            .where(XAnalyticsSnapshot.organization_id == org_id)
        )
    ).scalar() or 0

    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    return {
        "connected": len(conns) > 0,
        "connections_count": len(conns),
        "accounts_count": acct_cnt,
        "byok_connections_count": byok_count,
        "active_mappings_count": map_cnt,
        "posts_count": post_cnt,
        "mentions_count": mention_cnt,
        "search_monitors_count": monitor_cnt,
        "analytics_snapshots_count": snap_cnt,
        "sandbox_mode": is_sandbox,
        "api_base_url": settings.X_API_BASE_URL,
        "default_sync_interval_seconds": settings.X_DEFAULT_SYNC_INTERVAL_SECONDS,
        "webhooks_enabled": settings.X_WEBHOOKS_ENABLED,
        "tier_policy_notice": (
            "X API v2 uses OAuth 2.0 PKCE + tenant BYOK credentials (`media.write` required for "
            "v2 media upload; 30-min adaptive sync protects Pay-Per-Use credits)."
        ),
    }


async def configure_x_connection_byok(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    dto: XByokConfigRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """Configures or rotates AES-256-GCM encrypted tenant BYOK X app credentials on a connection."""
    conn = await int_services.get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_MANAGE.value
    )
    provider = await int_services.resolve_provider(db, ProviderKey.X.value)
    if conn.provider_id != provider.id:
        raise ValidationException("Connection is not an X integration connection.")

    org_id = tenant_context.organization.id
    vault = TokenVaultService()
    has_secret = False
    if dto.use_byok:
        cid = (dto.byok_client_id or "").strip()
        if not cid:
            raise ValidationException("byok_client_id is required when enabling BYOK credentials.")
        conn.credential_source = "BYOK"
        conn.byok_client_id = cid
        if dto.byok_client_secret:
            aad = f"org:{org_id}|conn:{conn.id}|byok".encode("utf-8")
            conn.byok_client_secret_encrypted, _ = vault.encrypt_secret(
                dto.byok_client_secret.strip(), aad=aad
            )
        has_secret = bool(conn.byok_client_secret_encrypted)
    else:
        await _enforce_starter_byok_if_required(
            db, organization_id=org_id, has_byok_credentials=False
        )
        conn.credential_source = "PLATFORM"
        conn.byok_client_id = None
        conn.byok_client_secret_encrypted = None

    tier_val = (
        dto.api_tier.upper().strip()
        if dto.api_tier
        else (XApiTier.PAY_PER_USE.value if dto.use_byok else XApiTier.FREE.value)
    )
    if tier_val not in {e.value for e in XApiTier}:
        raise ValidationException(f"Unsupported X API tier '{tier_val}'.")

    accts = list(
        (
            await db.execute(
                select(XAccount).where(
                    XAccount.organization_id == org_id, XAccount.connection_id == conn.id
                )
            )
        )
        .scalars()
        .all()
    )
    for acct in accts:
        acct.uses_byok = dto.use_byok
        acct.api_tier = tier_val

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="x:byok_configured" if dto.use_byok else "x:byok_cleared",
        resource_type="integration_connection",
        resource_id=str(conn.id),
        payload={"use_byok": dto.use_byok, "has_secret": has_secret, "api_tier": tier_val},
    )
    await db.commit()
    return {
        "connection_id": conn.id,
        "credential_source": conn.credential_source,
        "uses_byok": dto.use_byok,
        "byok_client_id": conn.byok_client_id,
        "has_byok_client_secret": has_secret,
        "api_tier": tier_val,
    }


# ── Account Discovery, Sync Policy & Business Mapping ─────────────────────────


async def discover_x_accounts(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID | None,
    tenant_context: TenantContext,
) -> list[XAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_CONNECT.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_CONNECT.value)

    settings = get_settings()
    org_id = tenant_context.organization.id
    conns = await _get_x_connections(db, organization_id=org_id, connection_id=connection_id)
    if not conns:
        raise ResourceNotFoundException(
            "XConnection",
            str(connection_id) if connection_id else "active",
        )

    adapter = _get_x_adapter()
    now = datetime.now(timezone.utc)
    discovered: list[XAccount] = []
    plan_code = await _detect_plan_tier_label(db, org_id)

    for conn, provider in conns:
        uses_byok = getattr(conn, "credential_source", "PLATFORM") == "BYOK"
        await _enforce_starter_byok_if_required(
            db, organization_id=org_id, has_byok_credentials=uses_byok
        )
        access_token, scopes = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.X.value,
            connection_id=conn.id,
        )
        try:
            accounts = await adapter.discover_accounts(
                provider_key=ProviderKey.X.value,
                access_token=access_token,
                scopes=scopes,
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except Exception as exc:
            await record_rate_limit_outcome(db, rl_state, success=False)
            db.add(
                XSyncLog(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    sync_type="ACCOUNT_DISCOVERY",
                    status="FAILED",
                    api_calls_made=1,
                    started_at=now,
                    completed_at=datetime.now(timezone.utc),
                    sanitized_error=str(exc)[:480],
                )
            )
            await db.commit()
            raise

        for item in accounts:
            meta = dict(item.provider_metadata or {})
            metrics = dict(meta.get("public_metrics") or {})

            ext = (
                await db.execute(
                    select(ExternalAccount).where(
                        ExternalAccount.organization_id == org_id,
                        ExternalAccount.connection_id == conn.id,
                        ExternalAccount.provider_account_id == item.provider_account_id,
                    )
                )
            ).scalar_one_or_none()
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=item.provider_account_id,
                    provider_user_id=item.provider_user_id,
                    account_name=item.account_name,
                    display_name=item.display_name,
                    account_type=item.account_type,
                    profile_image_url=item.profile_image_url,
                    granted_scopes=list(item.granted_scopes),
                    available_capabilities=list(item.available_capabilities),
                    provider_metadata=_json_safe(meta),
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
            else:
                ext.account_name = item.account_name
                ext.display_name = item.display_name
                ext.account_type = item.account_type
                ext.profile_image_url = item.profile_image_url
                ext.provider_metadata = _json_safe(meta)
                ext.last_discovered_at = now

            acct = (
                await db.execute(
                    select(XAccount).where(
                        XAccount.organization_id == org_id,
                        XAccount.connection_id == conn.id,
                        XAccount.x_user_id == item.provider_account_id,
                    )
                )
            ).scalar_one_or_none()

            default_tier = (
                XApiTier.ENTERPRISE.value
                if "enterprise" in plan_code
                else XApiTier.PAY_PER_USE.value
            )
            interval_sec = settings.X_DEFAULT_SYNC_INTERVAL_SECONDS

            if acct is None:
                acct = XAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    x_user_id=item.provider_account_id,
                    username=item.account_name,
                    name=str(meta.get("name") or item.display_name),
                    description=meta.get("description"),
                    profile_image_url=item.profile_image_url,
                    verified=bool(meta.get("verified", False)),
                    verified_type=str(meta.get("verified_type") or "none"),
                    is_premium=bool(meta.get("is_premium", False)),
                    api_tier=default_tier,
                    uses_byok=uses_byok,
                    sync_interval_seconds=interval_sec,
                    webhooks_enabled=settings.X_WEBHOOKS_ENABLED,
                    followers_count=int(metrics.get("followers_count", 0)),
                    following_count=int(metrics.get("following_count", 0)),
                    tweet_count=int(metrics.get("tweet_count", 0)),
                    listed_count=int(metrics.get("listed_count", 0)),
                    granted_scopes_json=list(scopes),
                    last_synced_at=now,
                    next_sync_at=now + timedelta(seconds=interval_sec),
                    last_discovered_at=now,
                    raw_metadata=_json_safe(meta),
                )
                db.add(acct)
                await db.flush()
            else:
                acct.external_account_id = ext.id
                acct.username = item.account_name or acct.username
                acct.name = str(meta.get("name") or item.display_name)
                acct.description = meta.get("description")
                acct.profile_image_url = item.profile_image_url
                acct.verified = bool(meta.get("verified", False))
                acct.verified_type = str(meta.get("verified_type") or "none")
                acct.is_premium = bool(meta.get("is_premium", False))
                acct.uses_byok = uses_byok
                acct.followers_count = int(metrics.get("followers_count", 0))
                acct.following_count = int(metrics.get("following_count", 0))
                acct.tweet_count = int(metrics.get("tweet_count", 0))
                acct.listed_count = int(metrics.get("listed_count", 0))
                acct.granted_scopes_json = list(scopes)
                acct.last_synced_at = now
                acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds)
                acct.last_discovered_at = now
                acct.raw_metadata = _json_safe(meta)

            # Register WebhookRoutingIndex entry for for_user_id routing
            route = (
                await db.execute(
                    select(WebhookRoutingIndex).where(
                        WebhookRoutingIndex.provider_key == ProviderKey.X.value,
                        WebhookRoutingIndex.route_key == item.provider_account_id,
                    )
                )
            ).scalar_one_or_none()
            if route is None:
                db.add(
                    WebhookRoutingIndex(
                        id=uuid.uuid4(),
                        provider_key=ProviderKey.X.value,
                        route_key=item.provider_account_id,
                        organization_id=org_id,
                        connection_id=conn.id,
                    )
                )

            discovered.append(acct)

        db.add(
            XSyncLog(
                id=uuid.uuid4(),
                organization_id=org_id,
                sync_type="ACCOUNT_DISCOVERY",
                status="SUCCESS",
                items_processed=len(accounts),
                api_calls_made=1,
                estimated_read_units=1,
                started_at=now,
                completed_at=datetime.now(timezone.utc),
            )
        )

    await db.commit()
    return discovered


async def list_x_accounts(db: AsyncSession, tenant_context: TenantContext) -> list[XAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(XAccount)
        .where(XAccount.organization_id == tenant_context.organization.id)
        .order_by(XAccount.created_at.desc())
    )
    accounts = list((await db.execute(stmt)).scalars().all())
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        maps = list(
            (
                await db.execute(
                    select(XBusinessMapping).where(
                        XBusinessMapping.organization_id == tenant_context.organization.id,
                        XBusinessMapping.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        allowed_acct_ids = {
            m.x_account_db_id for m in maps if tenant_context.allows_business(m.business_id)
        }
        accounts = [a for a in accounts if a.id in allowed_acct_ids]
    return accounts


async def update_x_account_sync_policy(
    db: AsyncSession,
    *,
    x_account_db_id: uuid.UUID,
    dto: XAccountSyncPolicyRequestDTO,
    tenant_context: TenantContext,
) -> XAccount:
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=x_account_db_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=x_account_db_id
    )
    tier_val = dto.api_tier.upper().strip() if dto.api_tier else acct.api_tier
    if tier_val not in {e.value for e in XApiTier}:
        raise ValidationException(f"Invalid X API tier '{tier_val}'.")

    validated_sec = validate_sync_interval_policy(
        requested_seconds=dto.sync_interval_seconds,
        api_tier=tier_val,
        uses_byok=acct.uses_byok,
    )
    acct.api_tier = tier_val
    acct.sync_interval_seconds = validated_sec
    if dto.webhooks_enabled is not None:
        acct.webhooks_enabled = dto.webhooks_enabled
    acct.next_sync_at = datetime.now(timezone.utc) + timedelta(seconds=validated_sec)
    conn.sync_interval_seconds = validated_sec
    conn.next_sync_at = acct.next_sync_at

    await db.commit()
    return acct


async def create_x_mapping(
    db: AsyncSession,
    *,
    dto: XMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> XBusinessMapping:
    org_id = tenant_context.organization.id
    await int_services._validate_optional_business_and_branch(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
    )

    if dto.is_default_for_publishing:
        existing_defaults = (
            (
                await db.execute(
                    select(XBusinessMapping).where(
                        XBusinessMapping.organization_id == org_id,
                        XBusinessMapping.business_id == dto.business_id,
                        XBusinessMapping.is_default_for_publishing.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for m in existing_defaults:
            m.is_default_for_publishing = False

    bim_id: uuid.UUID | None = None
    if acct.external_account_id is not None:
        bim = BusinessIntegrationMapping(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=dto.business_id,
            location_id=dto.location_id,
            connection_id=conn.id,
            external_account_id=acct.external_account_id,
            is_active=True,
            mapped_by_user_id=tenant_context.user.id,
        )
        db.add(bim)
        await db.flush()
        bim_id = bim.id

    mapping = XBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        x_account_db_id=acct.id,
        integration_mapping_id=bim_id,
        is_active=True,
        is_default_for_publishing=dto.is_default_for_publishing,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(mapping)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="x:business_mapped",
        resource_type="x_business_mapping",
        resource_id=str(mapping.id),
        payload={"x_user_id": acct.x_user_id, "username": acct.username},
    )
    await db.commit()
    return mapping


async def list_x_mappings(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
) -> list[XBusinessMapping]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(XBusinessMapping)
        .where(
            XBusinessMapping.organization_id == tenant_context.organization.id,
            XBusinessMapping.is_active.is_(True),
        )
        .order_by(XBusinessMapping.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(XBusinessMapping.business_id == business_id)
    maps = list((await db.execute(stmt)).scalars().all())
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        maps = [m for m in maps if tenant_context.allows_business(m.business_id)]
    return maps


async def delete_x_mapping(
    db: AsyncSession, *, mapping_id: uuid.UUID, tenant_context: TenantContext
) -> None:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    m = (
        await db.execute(
            select(XBusinessMapping).where(
                XBusinessMapping.id == mapping_id,
                XBusinessMapping.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if m is None:
        raise ResourceNotFoundException("XBusinessMapping", str(mapping_id))
    await authorize_business_access(
        db=db,
        tenant_context=tenant_context,
        business_id=m.business_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
        location_id=m.location_id,
    )
    m.is_active = False
    if m.integration_mapping_id:
        bim = (
            await db.execute(
                select(BusinessIntegrationMapping).where(
                    BusinessIntegrationMapping.id == m.integration_mapping_id
                )
            )
        ).scalar_one_or_none()
        if bim is not None:
            bim.is_active = False
            bim.unmapped_at = datetime.now(timezone.utc)
    await db.commit()


# ── Media Presign & v2 Upload Lifecycle ───────────────────────────────────────


async def presign_x_media_upload(
    db: AsyncSession, *, dto: XMediaPresignRequestDTO, tenant_context: TenantContext
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=dto.x_account_db_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    acct, _ = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
    )
    validate_x_media_descriptor(
        media_category=dto.media_category,
        mime_type=dto.mime_type,
        size_bytes=dto.size_bytes,
        is_premium=acct.is_premium,
    )
    safe_name = SAFE_FILENAME_RE.sub("_", dto.filename)
    s3_key = f"x-media/{org_id}/{acct.id}/{uuid.uuid4()}-{safe_name}"
    presigned = build_presigned_media_url(
        key=s3_key, content_type=dto.mime_type, expires_seconds=900
    )
    asset = XMediaAsset(
        id=uuid.uuid4(),
        organization_id=org_id,
        x_account_db_id=acct.id,
        media_category=dto.media_category,
        mime_type=dto.mime_type,
        size_bytes=dto.size_bytes,
        s3_key=s3_key,
        alt_text=dto.alt_text,
        processing_state=XMediaProcessingState.PENDING.value,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(asset)
    await db.commit()
    return {
        "media_asset_id": asset.id,
        "upload_url": presigned["url"],
        "upload_method": "PUT",
        "s3_key": s3_key,
        "headers": presigned["headers"],
        "expires_in_seconds": 900,
        "media_category": dto.media_category,
        "v2_upload_flow": "POST /2/media/upload/{initialize,append,finalize}",
    }


async def register_x_media_asset(
    db: AsyncSession, *, dto: XMediaRegisterRequestDTO, tenant_context: TenantContext
) -> XMediaAsset:
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=dto.x_account_db_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
    )
    validate_x_media_descriptor(
        media_category=dto.media_category,
        mime_type=dto.mime_type,
        size_bytes=dto.size_bytes,
        is_premium=acct.is_premium,
    )
    if dto.source_url:
        validate_safe_external_url(dto.source_url, field_name="source_url")
    if not dto.s3_key and not dto.source_url:
        raise ValidationException("Either s3_key or HTTPS source_url is required.")

    asset = XMediaAsset(
        id=uuid.uuid4(),
        organization_id=org_id,
        x_account_db_id=acct.id,
        media_category=dto.media_category,
        mime_type=dto.mime_type,
        size_bytes=dto.size_bytes,
        s3_key=dto.s3_key,
        source_url=dto.source_url,
        alt_text=dto.alt_text,
        processing_state=XMediaProcessingState.PENDING.value,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(asset)
    await db.flush()

    if dto.upload_immediately:
        access_token, scopes = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn
        )
        adapter = _get_x_adapter()
        if not adapter.sandbox_mode and "media.write" not in set(scopes):
            raise PermissionDeniedException("media.write")
        resp = await adapter.upload_media_v2(
            access_token=access_token,
            media_category=dto.media_category,
            mime_type=dto.mime_type,
            size_bytes=dto.size_bytes,
        )
        data = resp.get("data") if isinstance(resp.get("data"), dict) else resp
        asset.external_media_id = str(data.get("id") or data.get("media_id_string") or "")
        asset.media_key = str(data.get("media_key") or "")
        proc = data.get("processing_info") or {}
        state_str = str(proc.get("state") or "succeeded").upper()
        asset.processing_state = (
            XMediaProcessingState.SUCCEEDED.value
            if state_str in ("SUCCEEDED", "DONE")
            else XMediaProcessingState.IN_PROGRESS.value
        )
        asset.raw_response = _json_safe(resp)

    await db.commit()
    return asset


# ── Post & Thread Publishing Engine ───────────────────────────────────────────


async def _resolve_media_assets_for_account(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    x_account_db_id: uuid.UUID,
    media_asset_ids: list[uuid.UUID],
) -> list[XMediaAsset]:
    if not media_asset_ids:
        return []
    rows = list(
        (
            await db.execute(
                select(XMediaAsset).where(
                    XMediaAsset.organization_id == organization_id,
                    XMediaAsset.x_account_db_id == x_account_db_id,
                    XMediaAsset.id.in_(media_asset_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    if len(rows) != len(set(media_asset_ids)):
        raise ResourceNotFoundException("XMediaAsset", "one or more media_asset_ids missing")
    return rows


async def _ensure_media_uploaded(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    asset: XMediaAsset,
) -> str:
    if asset.external_media_id and asset.processing_state == XMediaProcessingState.SUCCEEDED.value:
        return asset.external_media_id
    access_token, scopes = await _get_valid_connection_token(
        db, organization_id=organization_id, connection=connection
    )
    adapter = _get_x_adapter()
    if not adapter.sandbox_mode and "media.write" not in set(scopes):
        raise PermissionDeniedException("media.write")
    resp = await adapter.upload_media_v2(
        access_token=access_token,
        media_category=asset.media_category,
        mime_type=asset.mime_type,
        size_bytes=asset.size_bytes,
    )
    data = resp.get("data") if isinstance(resp.get("data"), dict) else resp
    ext_id = str(data.get("id") or data.get("media_id_string") or "")
    asset.external_media_id = ext_id
    asset.media_key = str(data.get("media_key") or "")
    asset.processing_state = XMediaProcessingState.SUCCEEDED.value
    asset.raw_response = _json_safe(resp)
    await db.flush()
    return ext_id


async def create_x_post(
    db: AsyncSession,
    *,
    dto: XPostCreateRequestDTO,
    tenant_context: TenantContext,
    idempotency_key: str | None = None,
) -> XPost:
    org_id = tenant_context.organization.id
    await int_services._validate_optional_business_and_branch(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )

    if idempotency_key:
        existing = (
            await db.execute(
                select(XPost).where(
                    XPost.organization_id == org_id,
                    XPost.idempotency_key == idempotency_key,
                    XPost.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    acct, _ = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
    )
    root_assets = await _resolve_media_assets_for_account(
        db,
        organization_id=org_id,
        x_account_db_id=acct.id,
        media_asset_ids=dto.media_asset_ids,
    )

    segment_dicts: list[dict[str, Any]] | None = None
    if dto.thread_segments:
        segment_dicts = []
        for seg in dto.thread_segments:
            seg_assets = await _resolve_media_assets_for_account(
                db,
                organization_id=org_id,
                x_account_db_id=acct.id,
                media_asset_ids=seg.media_asset_ids,
            )
            segment_dicts.append(
                {
                    "text": seg.text,
                    "media_asset_ids": [str(a.id) for a in seg_assets],
                    "media_categories": [a.media_category for a in seg_assets],
                }
            )

    validate_x_post_payload(
        post_type=dto.post_type,
        text=dto.text,
        media_categories=[a.media_category for a in root_assets],
        in_reply_to_tweet_id=dto.in_reply_to_tweet_id,
        quote_tweet_id=dto.quote_tweet_id,
        thread_segments=segment_dicts,
        reply_settings=dto.reply_settings,
        is_premium=acct.is_premium,
    )

    units = len(segment_dicts) if segment_dicts else 1
    await _enforce_optional_x_entitlement(
        db, organization_id=org_id, feature_key="social.posts.monthly", units=units, reserve=True
    )

    now = datetime.now(timezone.utc)
    if dto.scheduled_at is not None:
        sched = (
            dto.scheduled_at
            if dto.scheduled_at.tzinfo
            else dto.scheduled_at.replace(tzinfo=timezone.utc)
        )
        if sched <= now:
            raise ValidationException("scheduled_at must be strictly in the future.")
        from app.modules.approvals.gatekeeper import select_applicable_workflow

        if await select_applicable_workflow(
            db,
            organization_id=org_id,
            business_id=acct.business_id,
            location_id=acct.location_id,
            content_type="SOCIAL_POST",
            platforms=["x"],
        ):
            raise ConflictException(
                "Active approval workflow requires approval before scheduling an X post; create as draft or submit for approval first.",
                details={"code": "APPROVAL_REQUIRED"},
            )
        initial_status = XPostWorkflowStatus.SCHEDULED.value
    elif dto.require_approval:
        sched = None
        initial_status = XPostWorkflowStatus.PENDING_APPROVAL.value
    else:
        sched = None
        initial_status = XPostWorkflowStatus.DRAFT.value

    root_text = (
        (dto.text or "").strip()
        if dto.post_type != XPostType.THREAD.value
        else (str(segment_dicts[0]["text"]).strip() if segment_dicts else "")
    )
    post = XPost(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        x_account_db_id=acct.id,
        post_type=dto.post_type,
        text=root_text,
        char_count=compute_weighted_x_text_length(root_text),
        reply_settings=dto.reply_settings,
        in_reply_to_tweet_id=dto.in_reply_to_tweet_id,
        quote_tweet_id=dto.quote_tweet_id,
        media_ids_json=[str(a.id) for a in root_assets],
        status=initial_status,
        scheduled_at=sched,
        idempotency_key=idempotency_key,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(post)
    await db.flush()

    if dto.post_type == XPostType.THREAD.value and segment_dicts:
        for idx, seg_d in enumerate(segment_dicts):
            seg_text = str(seg_d.get("text") or "").strip()
            db.add(
                XPostThread(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    x_post_id=post.id,
                    segment_index=idx,
                    text=seg_text,
                    char_count=compute_weighted_x_text_length(seg_text),
                    media_ids_json=list(seg_d["media_asset_ids"]),
                    in_reply_to_tweet_id=dto.in_reply_to_tweet_id if idx == 0 else None,
                    status=XThreadSegmentStatus.PENDING.value,
                )
            )
    await db.flush()

    if dto.publish_now and dto.scheduled_at is None and not dto.require_approval:
        post = await _dispatch_x_post_internal(db, post=post, actor_user_id=tenant_context.user.id)

    await db.commit()
    await db.refresh(post)
    return post


async def list_x_posts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
    status_filter: str | None = None,
) -> list[XPost]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(XPost)
        .where(
            XPost.organization_id == tenant_context.organization.id,
            XPost.is_deleted.is_(False),
        )
        .order_by(XPost.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(XPost.business_id == business_id)
    if status_filter:
        stmt = stmt.where(XPost.status == status_filter.upper().strip())
    posts = list((await db.execute(stmt)).scalars().all())
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        posts = [p for p in posts if tenant_context.allows_business(p.business_id)]
    return posts


async def update_x_post(
    db: AsyncSession,
    *,
    post_id: uuid.UUID,
    dto: XPostUpdateRequestDTO,
    tenant_context: TenantContext,
) -> XPost:
    org_id = tenant_context.organization.id
    post = (
        await db.execute(
            select(XPost).where(
                XPost.id == post_id,
                XPost.organization_id == org_id,
                XPost.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if post is None:
        raise ResourceNotFoundException("XPost", str(post_id))
    await authorize_business_access(
        db=db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        permission=Permission.POSTS_PUBLISH.value,
        location_id=post.location_id,
    )
    if post.status in (XPostWorkflowStatus.PUBLISHED.value, XPostWorkflowStatus.DELETED.value):
        reject_unsupported_x_operation(
            "posts.edit",
            "Standard X API v2 does not support editing published posts. Delete and republish instead.",
        )

    acct, _ = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=post.x_account_db_id
    )
    if dto.text is not None:
        weighted = validate_x_post_text(dto.text, is_premium=acct.is_premium)
        post.text = dto.text.strip()
        post.char_count = weighted
    if dto.reply_settings is not None:
        post.reply_settings = dto.reply_settings
    if dto.media_asset_ids is not None:
        assets = await _resolve_media_assets_for_account(
            db,
            organization_id=org_id,
            x_account_db_id=acct.id,
            media_asset_ids=dto.media_asset_ids,
        )
        validate_post_media_combination([a.media_category for a in assets])
        post.media_ids_json = [str(a.id) for a in assets]
    if dto.scheduled_at is not None:
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        await enforce_channel_publish_gate(
            db,
            organization_id=org_id,
            business_id=post.business_id,
            location_id=post.location_id,
            provider_key="x",
            entity_id=post.id,
            explicit_status=post.status,
            actor_user_id=tenant_context.user.id,
            operation_name="x_schedule_post",
        )
        sched = (
            dto.scheduled_at
            if dto.scheduled_at.tzinfo
            else dto.scheduled_at.replace(tzinfo=timezone.utc)
        )
        if sched <= datetime.now(timezone.utc):
            raise ValidationException("scheduled_at must be in the future.")
        post.scheduled_at = sched
        post.status = XPostWorkflowStatus.SCHEDULED.value
    await db.commit()
    return post


async def schedule_x_post(
    db: AsyncSession,
    *,
    post_id: uuid.UUID,
    scheduled_at: datetime,
    tenant_context: TenantContext,
) -> XPost:
    return await update_x_post(
        db,
        post_id=post_id,
        dto=XPostUpdateRequestDTO(scheduled_at=scheduled_at),
        tenant_context=tenant_context,
    )


async def _dispatch_x_post_internal(
    db: AsyncSession,
    *,
    post: XPost,
    actor_user_id: uuid.UUID | None,
) -> XPost:
    org_id = post.organization_id
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=post.x_account_db_id
    )
    provider = await int_services.resolve_provider(db, ProviderKey.X.value)
    access_token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conn)
    adapter = _get_x_adapter()
    now = datetime.now(timezone.utc)
    post.status = XPostWorkflowStatus.PUBLISHING.value
    post.attempt_count += 1
    post.last_attempt_at = now
    await db.flush()

    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=provider.id,
        provider_key=ProviderKey.X.value,
        connection_id=conn.id,
        max_requests_per_window=50,
        window_seconds=900,
    )

    try:
        if post.post_type == XPostType.THREAD.value:
            segments = list(
                (
                    await db.execute(
                        select(XPostThread)
                        .where(XPostThread.x_post_id == post.id)
                        .order_by(XPostThread.segment_index.asc())
                    )
                )
                .scalars()
                .all()
            )
            prev_tweet_id = post.in_reply_to_tweet_id
            for seg in segments:
                if seg.status == XThreadSegmentStatus.PUBLISHED.value and seg.external_tweet_id:
                    prev_tweet_id = seg.external_tweet_id
                    continue
                seg.status = XThreadSegmentStatus.PUBLISHING.value
                seg.in_reply_to_tweet_id = prev_tweet_id
                await db.flush()

                ext_media_ids: list[str] = []
                if seg.media_ids_json:
                    asset_uuids = [uuid.UUID(str(mid)) for mid in seg.media_ids_json]
                    assets = await _resolve_media_assets_for_account(
                        db,
                        organization_id=org_id,
                        x_account_db_id=acct.id,
                        media_asset_ids=asset_uuids,
                    )
                    for a in assets:
                        ext_media_ids.append(
                            await _ensure_media_uploaded(
                                db, organization_id=org_id, connection=conn, asset=a
                            )
                        )
                try:
                    res = await adapter.publish_tweet(
                        access_token=access_token,
                        text=seg.text,
                        media_ids=ext_media_ids or None,
                        in_reply_to_tweet_id=prev_tweet_id,
                        reply_settings=post.reply_settings,
                        segment_index=seg.segment_index,
                    )
                    tdata = res.get("data") or {}
                    seg.external_tweet_id = str(tdata.get("id") or "")
                    seg.status = XThreadSegmentStatus.PUBLISHED.value
                    seg.published_at = datetime.now(timezone.utc)
                    seg.sanitized_error = None
                    seg.provider_response = _json_safe(res)
                    prev_tweet_id = seg.external_tweet_id
                    if seg.segment_index == 0:
                        post.external_tweet_id = seg.external_tweet_id
                        post.conversation_id = str(
                            tdata.get("conversation_id") or seg.external_tweet_id
                        )
                except Exception as seg_exc:
                    seg.status = XThreadSegmentStatus.FAILED.value
                    seg.sanitized_error = str(seg_exc)[:480]
                    published_any = any(
                        s.status == XThreadSegmentStatus.PUBLISHED.value for s in segments
                    )
                    post.status = (
                        XPostWorkflowStatus.PARTIALLY_FAILED.value
                        if published_any
                        else XPostWorkflowStatus.FAILED.value
                    )
                    post.sanitized_error = (
                        f"Thread failed at segment {seg.segment_index + 1}: {seg.sanitized_error}"
                    )
                    await record_rate_limit_outcome(db, rl_state, success=False)
                    await db.flush()
                    raise

            post.status = XPostWorkflowStatus.PUBLISHED.value
            post.published_at = datetime.now(timezone.utc)
            post.sanitized_error = None
            await record_rate_limit_outcome(db, rl_state, success=True)
        else:
            ext_media_ids = []
            if post.media_ids_json:
                asset_uuids = [uuid.UUID(str(mid)) for mid in post.media_ids_json]
                assets = await _resolve_media_assets_for_account(
                    db,
                    organization_id=org_id,
                    x_account_db_id=acct.id,
                    media_asset_ids=asset_uuids,
                )
                for a in assets:
                    ext_media_ids.append(
                        await _ensure_media_uploaded(
                            db, organization_id=org_id, connection=conn, asset=a
                        )
                    )
            res = await adapter.publish_tweet(
                access_token=access_token,
                text=post.text,
                media_ids=ext_media_ids or None,
                in_reply_to_tweet_id=post.in_reply_to_tweet_id,
                quote_tweet_id=post.quote_tweet_id,
                reply_settings=post.reply_settings,
            )
            tdata = res.get("data") or {}
            post.external_tweet_id = str(tdata.get("id") or "")
            post.conversation_id = str(tdata.get("conversation_id") or post.external_tweet_id)
            post.status = XPostWorkflowStatus.PUBLISHED.value
            post.published_at = datetime.now(timezone.utc)
            post.sanitized_error = None
            post.provider_response = _json_safe(res)
            await record_rate_limit_outcome(db, rl_state, success=True)

        int_services._record_integration_audit(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            business_id=post.business_id,
            actor_user_id=actor_user_id,
            action="x:post_published",
            resource_type="x_post",
            resource_id=str(post.id),
            payload={
                "post_type": post.post_type,
                "external_tweet_id": post.external_tweet_id,
            },
        )
        return post
    except XProviderException as exc:
        if post.status == XPostWorkflowStatus.PUBLISHING.value:
            post.status = XPostWorkflowStatus.FAILED.value
            post.sanitized_error = exc.message[:480]
        await record_rate_limit_outcome(
            db,
            rl_state,
            success=False,
            retry_after_seconds=exc.retry_after_seconds,
        )
        raise


async def publish_x_post_now(
    db: AsyncSession, *, post_id: uuid.UUID, tenant_context: TenantContext
) -> XPost:
    org_id = tenant_context.organization.id
    post = (
        await db.execute(
            select(XPost).where(
                XPost.id == post_id,
                XPost.organization_id == org_id,
                XPost.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if post is None:
        raise ResourceNotFoundException("XPost", str(post_id))
    await authorize_business_access(
        db=db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        permission=Permission.POSTS_PUBLISH.value,
        location_id=post.location_id,
    )
    if post.status == XPostWorkflowStatus.PUBLISHED.value:
        raise ConflictException("XPost is already published.")

    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="x",
        entity_id=post.id,
        explicit_status=post.status,
        actor_user_id=tenant_context.user.id,
        operation_name="x_publish_post_now",
    )

    try:
        updated = await _dispatch_x_post_internal(
            db, post=post, actor_user_id=tenant_context.user.id
        )
        await db.commit()
        await db.refresh(updated)
        return updated
    except Exception:
        await db.commit()
        raise


async def delete_x_post(
    db: AsyncSession, *, post_id: uuid.UUID, tenant_context: TenantContext
) -> XPost:
    org_id = tenant_context.organization.id
    post = (
        await db.execute(
            select(XPost).where(
                XPost.id == post_id,
                XPost.organization_id == org_id,
                XPost.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if post is None:
        raise ResourceNotFoundException("XPost", str(post_id))
    await authorize_business_access(
        db=db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        permission=Permission.POSTS_PUBLISH.value,
        location_id=post.location_id,
    )

    now = datetime.now(timezone.utc)
    if post.status in (
        XPostWorkflowStatus.PUBLISHED.value,
        XPostWorkflowStatus.PARTIALLY_FAILED.value,
    ):
        _, conn = await _get_x_account_for_org(
            db, organization_id=org_id, x_account_db_id=post.x_account_db_id
        )
        access_token, _ = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn
        )
        adapter = _get_x_adapter()
        if post.post_type == XPostType.THREAD.value:
            segments = list(
                (
                    await db.execute(
                        select(XPostThread)
                        .where(XPostThread.x_post_id == post.id)
                        .order_by(XPostThread.segment_index.desc())
                    )
                )
                .scalars()
                .all()
            )
            for seg in segments:
                if seg.external_tweet_id and seg.status == XThreadSegmentStatus.PUBLISHED.value:
                    await adapter.delete_tweet(
                        access_token=access_token, tweet_id=seg.external_tweet_id
                    )
                    seg.status = XThreadSegmentStatus.DELETED.value
        elif post.external_tweet_id:
            await adapter.delete_tweet(access_token=access_token, tweet_id=post.external_tweet_id)
        post.status = XPostWorkflowStatus.DELETED.value
        post.deleted_upstream_at = now
    else:
        post.status = XPostWorkflowStatus.CANCELLED.value
    await db.commit()
    return post


# ── Mentions, Replies, Conversation Threads & Manual Engagement ───────────────


async def sync_x_mentions(
    db: AsyncSession,
    *,
    dto: XSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[XMentionAndReply]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    org_id = tenant_context.organization.id
    if dto.x_account_db_id is not None:
        await _authorize_x_account_access(
            db,
            tenant_context=tenant_context,
            x_account_db_id=dto.x_account_db_id,
            permission=Permission.COMMENTS_VIEW.value,
        )
        acct, _ = await _get_x_account_for_org(
            db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
        )
        accts = [acct]
    else:
        accts = await list_x_accounts(db, tenant_context)
    if not accts:
        raise ResourceNotFoundException("XAccount", "active")

    adapter = _get_x_adapter()
    provider = await int_services.resolve_provider(db, ProviderKey.X.value)
    synced: list[XMentionAndReply] = []
    now = datetime.now(timezone.utc)

    for acct in accts:
        _, conn = await _get_x_account_for_org(db, organization_id=org_id, x_account_db_id=acct.id)
        access_token, _ = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=ProviderKey.X.value,
            connection_id=conn.id,
        )
        try:
            res = await adapter.sync_mentions(
                access_token=access_token,
                x_user_id=acct.x_user_id,
                since_id=acct.mentions_since_id,
                max_results=dto.max_results,
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except Exception as exc:
            await record_rate_limit_outcome(db, rl_state, success=False)
            db.add(
                XSyncLog(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    x_account_db_id=acct.id,
                    sync_type="MENTIONS_SYNC",
                    status="FAILED",
                    api_calls_made=1,
                    started_at=now,
                    completed_at=datetime.now(timezone.utc),
                    sanitized_error=str(exc)[:480],
                )
            )
            await db.commit()
            raise

        users_by_id = {
            str(u.get("id")): u for u in ((res.get("includes") or {}).get("users") or [])
        }
        data_rows = res.get("data") or []
        for row in data_rows:
            tid = str(row.get("id") or "")
            if not tid:
                continue
            author_id = str(row.get("author_id") or "")
            author_info = users_by_id.get(author_id) or {}
            created_raw = row.get("created_at")
            tweet_dt = (
                datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
                if created_raw
                else now
            )

            existing = (
                await db.execute(
                    select(XMentionAndReply).where(
                        XMentionAndReply.organization_id == org_id,
                        XMentionAndReply.x_account_db_id == acct.id,
                        XMentionAndReply.external_tweet_id == tid,
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                existing = XMentionAndReply(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    x_account_db_id=acct.id,
                    external_tweet_id=tid,
                    conversation_id=row.get("conversation_id"),
                    in_reply_to_tweet_id=row.get("in_reply_to_user_id"),
                    item_type=XMentionItemType.MENTION.value,
                    author_x_user_id=author_id or "unknown",
                    author_username=str(author_info.get("username") or "unknown"),
                    author_name=author_info.get("name"),
                    text=str(row.get("text") or ""),
                    tweet_created_at=tweet_dt,
                    moderation_status=XMentionModerationStatus.OPEN.value,
                    public_metrics_json=_json_safe(row.get("public_metrics") or {}),
                    raw_payload=_json_safe(row),
                )
                db.add(existing)
            else:
                existing.text = str(row.get("text") or existing.text)
                existing.public_metrics_json = _json_safe(row.get("public_metrics") or {})
                existing.raw_payload = _json_safe(row)
            synced.append(existing)

        await db.flush()
        from app.modules.inbox.normalizer import project_x_mention

        for xm in synced:
            if xm.x_account_db_id == acct.id:
                await project_x_mention(db, mention=xm, connection_id=conn.id)

        newest_id = (res.get("meta") or {}).get("newest_id")
        if newest_id:
            acct.mentions_since_id = str(newest_id)
        acct.last_synced_at = now
        acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds)

        db.add(
            XSyncLog(
                id=uuid.uuid4(),
                organization_id=org_id,
                x_account_db_id=acct.id,
                sync_type="MENTIONS_SYNC",
                status="SUCCESS",
                items_processed=len(data_rows),
                api_calls_made=1,
                estimated_read_units=len(data_rows) + 1,
                cursor_value=str(newest_id) if newest_id else None,
                started_at=now,
                completed_at=datetime.now(timezone.utc),
            )
        )

    await db.commit()
    return synced


async def list_x_mentions(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    x_account_db_id: uuid.UUID | None = None,
    moderation_status: str | None = None,
) -> list[XMentionAndReply]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    stmt = (
        select(XMentionAndReply)
        .where(XMentionAndReply.organization_id == tenant_context.organization.id)
        .order_by(XMentionAndReply.created_at.desc())
    )
    if x_account_db_id is not None:
        await _authorize_x_account_access(
            db,
            tenant_context=tenant_context,
            x_account_db_id=x_account_db_id,
            permission=Permission.COMMENTS_VIEW.value,
        )
        stmt = stmt.where(XMentionAndReply.x_account_db_id == x_account_db_id)
    if moderation_status:
        stmt = stmt.where(XMentionAndReply.moderation_status == moderation_status.upper().strip())
    return list((await db.execute(stmt)).scalars().all())


async def get_x_conversation_thread(
    db: AsyncSession,
    *,
    conversation_id: str,
    x_account_db_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=x_account_db_id,
        permission=Permission.COMMENTS_VIEW.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=x_account_db_id
    )
    access_token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conn)
    adapter = _get_x_adapter()
    remote = await adapter.search_recent(
        access_token=access_token,
        query=f"conversation_id:{conversation_id}",
        max_results=20,
    )
    local_mentions = list(
        (
            await db.execute(
                select(XMentionAndReply)
                .where(
                    XMentionAndReply.organization_id == org_id,
                    XMentionAndReply.x_account_db_id == acct.id,
                    XMentionAndReply.conversation_id == conversation_id,
                )
                .order_by(XMentionAndReply.tweet_created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "conversation_id": conversation_id,
        "x_account_db_id": str(acct.id),
        "local_items": [
            {
                "id": str(m.id),
                "external_tweet_id": m.external_tweet_id,
                "author_username": m.author_username,
                "text": m.text,
                "moderation_status": m.moderation_status,
            }
            for m in local_mentions
        ],
        "recent_upstream_items": remote.get("data") or [],
    }


async def reply_to_mention(
    db: AsyncSession,
    *,
    mention_id: uuid.UUID,
    reply_text: str,
    tenant_context: TenantContext,
) -> XMentionAndReply:
    """Manual human-triggered operator reply to a mention (zero automatic reply bots)."""
    org_id = tenant_context.organization.id
    mention = (
        await db.execute(
            select(XMentionAndReply).where(
                XMentionAndReply.id == mention_id,
                XMentionAndReply.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if mention is None:
        raise ResourceNotFoundException("XMentionAndReply", str(mention_id))

    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=mention.x_account_db_id,
        permission=Permission.COMMENTS_MODERATE.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=mention.x_account_db_id
    )
    clean_text = reply_text.strip()
    validate_x_post_text(clean_text, is_premium=acct.is_premium)
    access_token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conn)
    adapter = _get_x_adapter()
    res = await adapter.publish_tweet(
        access_token=access_token,
        text=clean_text,
        in_reply_to_tweet_id=mention.external_tweet_id,
    )
    tdata = res.get("data") or {}
    now = datetime.now(timezone.utc)
    mention.reply_external_tweet_id = str(tdata.get("id") or "")
    mention.reply_text = clean_text
    mention.replied_at = now
    mention.replied_by_user_id = tenant_context.user.id
    mention.moderation_status = XMentionModerationStatus.REPLIED.value

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        actor_user_id=tenant_context.user.id,
        action="x:manual_mention_replied",
        resource_type="x_mention",
        resource_id=str(mention.id),
        payload={"reply_tweet_id": mention.reply_external_tweet_id},
    )
    await db.commit()
    return mention


async def toggle_manual_engagement(
    db: AsyncSession,
    *,
    tweet_id: str,
    x_account_db_id: uuid.UUID,
    action: str,  # "like" | "unlike" | "repost" | "unrepost"
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """Explicit manual operator engagement action (automated likes/reposts are prohibited)."""
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=x_account_db_id,
        permission=Permission.COMMENTS_MODERATE.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=x_account_db_id
    )
    access_token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conn)
    adapter = _get_x_adapter()

    if action == "like":
        res = await adapter.like_tweet(
            access_token=access_token, x_user_id=acct.x_user_id, tweet_id=tweet_id
        )
        new_val = True
    elif action == "unlike":
        res = await adapter.unlike_tweet(
            access_token=access_token, x_user_id=acct.x_user_id, tweet_id=tweet_id
        )
        new_val = False
    elif action == "repost":
        res = await adapter.repost_tweet(
            access_token=access_token, x_user_id=acct.x_user_id, tweet_id=tweet_id
        )
        new_val = True
    elif action == "unrepost":
        res = await adapter.unrepost_tweet(
            access_token=access_token, x_user_id=acct.x_user_id, tweet_id=tweet_id
        )
        new_val = False
    else:
        raise ValidationException(f"Unsupported engagement action '{action}'.")

    mention = (
        await db.execute(
            select(XMentionAndReply).where(
                XMentionAndReply.organization_id == org_id,
                XMentionAndReply.x_account_db_id == acct.id,
                XMentionAndReply.external_tweet_id == tweet_id,
            )
        )
    ).scalar_one_or_none()
    if mention is not None:
        if action in ("like", "unlike"):
            mention.liked_by_account = new_val
        else:
            mention.reposted_by_account = new_val

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        actor_user_id=tenant_context.user.id,
        action=f"x:manual_{action}",
        resource_type="x_tweet",
        resource_id=tweet_id,
        payload={"x_user_id": acct.x_user_id},
    )
    await db.commit()
    return {"tweet_id": tweet_id, "action": action, "result": res.get("data") or {}}


# ── Scoped 7-Day Recent Search & Monitors ─────────────────────────────────────


async def execute_recent_search(
    db: AsyncSession, *, dto: XRecentSearchRequestDTO, tenant_context: TenantContext
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=dto.x_account_db_id,
        permission=Permission.INTEGRATIONS_VIEW.value,
    )
    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
    )
    validate_recent_search_window(
        query_string=dto.query_string,
        start_time=dto.start_time,
        api_tier=acct.api_tier,
    )
    await _enforce_optional_x_entitlement(
        db,
        organization_id=org_id,
        feature_key="integration.x.read_units",
        units=dto.max_results,
        reserve=True,
    )
    access_token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conn)
    adapter = _get_x_adapter()
    res = await adapter.search_recent(
        access_token=access_token,
        query=dto.query_string.strip(),
        max_results=dto.max_results,
    )
    items = res.get("data") or []
    db.add(
        XSyncLog(
            id=uuid.uuid4(),
            organization_id=org_id,
            x_account_db_id=acct.id,
            sync_type="SEARCH_RECENT_7D",
            status="SUCCESS",
            items_processed=len(items),
            api_calls_made=1,
            estimated_read_units=len(items) + 1,
            completed_at=datetime.now(timezone.utc),
            details_json={"query": dto.query_string},
        )
    )
    await db.commit()
    return res


async def create_search_monitor(
    db: AsyncSession,
    *,
    dto: XSearchMonitorCreateRequestDTO,
    tenant_context: TenantContext,
) -> XSearchMonitor:
    org_id = tenant_context.organization.id
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=dto.x_account_db_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    if dto.business_id is not None:
        await authorize_business_access(
            db=db,
            tenant_context=tenant_context,
            business_id=dto.business_id,
            permission=Permission.INTEGRATIONS_MANAGE.value,
        )
    acct, _ = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
    )
    validate_recent_search_window(
        query_string=dto.query_string, start_time=None, api_tier=acct.api_tier
    )
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    monitor = XSearchMonitor(
        id=uuid.uuid4(),
        organization_id=org_id,
        x_account_db_id=acct.id,
        business_id=dto.business_id,
        label=dto.label.strip(),
        query_string=dto.query_string.strip(),
        max_results_per_run=dto.max_results_per_run,
        daily_read_budget=dto.daily_read_budget,
        budget_reset_date=today_str,
    )
    db.add(monitor)
    await db.commit()
    return monitor


async def list_search_monitors(
    db: AsyncSession, tenant_context: TenantContext
) -> list[XSearchMonitor]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    return list(
        (
            await db.execute(
                select(XSearchMonitor)
                .where(
                    XSearchMonitor.organization_id == tenant_context.organization.id,
                    XSearchMonitor.is_active.is_(True),
                )
                .order_by(XSearchMonitor.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def run_search_monitor(
    db: AsyncSession, *, monitor_id: uuid.UUID, tenant_context: TenantContext
) -> XSearchMonitor:
    org_id = tenant_context.organization.id
    monitor = (
        await db.execute(
            select(XSearchMonitor).where(
                XSearchMonitor.id == monitor_id,
                XSearchMonitor.organization_id == org_id,
                XSearchMonitor.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if monitor is None:
        raise ResourceNotFoundException("XSearchMonitor", str(monitor_id))
    await _authorize_x_account_access(
        db,
        tenant_context=tenant_context,
        x_account_db_id=monitor.x_account_db_id,
        permission=Permission.INTEGRATIONS_VIEW.value,
    )
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if monitor.budget_reset_date != today_str:
        monitor.reads_consumed_today = 0
        monitor.budget_reset_date = today_str
    if monitor.reads_consumed_today >= monitor.daily_read_budget:
        raise QuotaExhaustedException(
            message="X Search Monitor daily read budget exhausted; wait until tomorrow or raise daily_read_budget.",
            feature_key="integration.x.monitor_daily_reads",
            allowance=monitor.daily_read_budget,
            consumed=monitor.reads_consumed_today,
        )

    acct, conn = await _get_x_account_for_org(
        db, organization_id=org_id, x_account_db_id=monitor.x_account_db_id
    )
    access_token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conn)
    adapter = _get_x_adapter()
    res = await adapter.search_recent(
        access_token=access_token,
        query=monitor.query_string,
        since_id=monitor.since_id,
        max_results=monitor.max_results_per_run,
    )
    items = res.get("data") or []
    monitor.reads_consumed_today += len(items) + 1
    monitor.last_executed_at = datetime.now(timezone.utc)
    monitor.last_results_count = len(items)
    newest_id = (res.get("meta") or {}).get("newest_id")
    if newest_id:
        monitor.since_id = str(newest_id)
    monitor.recent_results_json = _json_safe(items[:20])
    await db.commit()
    return monitor


async def delete_search_monitor(
    db: AsyncSession, *, monitor_id: uuid.UUID, tenant_context: TenantContext
) -> None:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    monitor = (
        await db.execute(
            select(XSearchMonitor).where(
                XSearchMonitor.id == monitor_id,
                XSearchMonitor.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if monitor is None:
        raise ResourceNotFoundException("XSearchMonitor", str(monitor_id))
    monitor.is_active = False
    await db.commit()


# ── Analytics & Sync Logs ─────────────────────────────────────────────────────


async def sync_x_analytics(
    db: AsyncSession,
    *,
    dto: XSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[XAnalyticsSnapshot]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    if dto.x_account_db_id is not None:
        await _authorize_x_account_access(
            db,
            tenant_context=tenant_context,
            x_account_db_id=dto.x_account_db_id,
            permission=Permission.ANALYTICS_VIEW.value,
        )
        acct, _ = await _get_x_account_for_org(
            db, organization_id=org_id, x_account_db_id=dto.x_account_db_id
        )
        accts = [acct]
    else:
        accts = await list_x_accounts(db, tenant_context)
    if not accts:
        raise ResourceNotFoundException("XAccount", "active")

    adapter = _get_x_adapter()
    snapshots: list[XAnalyticsSnapshot] = []
    now = datetime.now(timezone.utc)
    period_start = now - timedelta(days=30)

    for acct in accts:
        _, conn = await _get_x_account_for_org(db, organization_id=org_id, x_account_db_id=acct.id)
        access_token, _ = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn
        )
        user_info = await adapter.get_connected_account(
            provider_key=ProviderKey.X.value,
            access_token=access_token,
            scopes=acct.granted_scopes_json,
        )
        u_metrics = (user_info.provider_metadata or {}).get("public_metrics") or {}
        acct.followers_count = int(u_metrics.get("followers_count", acct.followers_count))
        acct.following_count = int(u_metrics.get("following_count", acct.following_count))
        acct.tweet_count = int(u_metrics.get("tweet_count", acct.tweet_count))
        acct.listed_count = int(u_metrics.get("listed_count", acct.listed_count))

        tweets_res = await adapter.sync_user_tweets(
            access_token=access_token,
            x_user_id=acct.x_user_id,
            max_results=dto.max_results,
        )
        tweets = tweets_res.get("data") or []

        total_impressions = 0
        total_likes = 0
        total_replies = 0
        total_reposts = 0
        total_quotes = 0
        total_bookmarks = 0
        total_url_clicks = 0
        total_profile_clicks = 0

        local_posts_by_tid = {
            p.external_tweet_id: p
            for p in (
                await db.execute(
                    select(XPost).where(
                        XPost.organization_id == org_id,
                        XPost.x_account_db_id == acct.id,
                        XPost.external_tweet_id.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        }

        for tw in tweets:
            tid = str(tw.get("id") or "")
            pub = tw.get("public_metrics") or {}
            non_pub = tw.get("non_public_metrics") or tw.get("organic_metrics") or {}
            created_raw = tw.get("created_at")
            tw_dt = (
                datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
                if created_raw
                else now
            )
            expired_non_pub = (
                now - tw_dt > timedelta(days=X_NON_PUBLIC_METRICS_WINDOW_DAYS)
            ) or not bool(non_pub)

            impressions = int(non_pub.get("impression_count", pub.get("impression_count", 0)))
            likes = int(pub.get("like_count", 0))
            replies = int(pub.get("reply_count", 0))
            reposts = int(pub.get("retweet_count", 0))
            quotes = int(pub.get("quote_count", 0))
            bookmarks = int(pub.get("bookmark_count", 0))
            url_clicks = int(non_pub.get("url_link_clicks", 0))
            profile_clicks = int(non_pub.get("user_profile_clicks", 0))

            total_impressions += impressions
            total_likes += likes
            total_replies += replies
            total_reposts += reposts
            total_quotes += quotes
            total_bookmarks += bookmarks
            total_url_clicks += url_clicks
            total_profile_clicks += profile_clicks

            matched_post = local_posts_by_tid.get(tid)
            post_snap = XAnalyticsSnapshot(
                id=uuid.uuid4(),
                organization_id=org_id,
                x_account_db_id=acct.id,
                x_post_db_id=matched_post.id if matched_post else None,
                snapshot_scope=XAnalyticsScope.POST.value,
                external_tweet_id=tid,
                period_start=tw_dt,
                period_end=now,
                followers_count=acct.followers_count,
                following_count=acct.following_count,
                tweet_count=acct.tweet_count,
                listed_count=acct.listed_count,
                impressions=impressions,
                likes=likes,
                replies=replies,
                reposts=reposts,
                quotes=quotes,
                bookmarks=bookmarks,
                url_link_clicks=url_clicks,
                user_profile_clicks=profile_clicks,
                includes_non_public_metrics=bool(non_pub),
                non_public_window_expired=expired_non_pub,
                metrics_json=_json_safe({"public": pub, "non_public": non_pub}),
            )
            db.add(post_snap)
            snapshots.append(post_snap)

        acct_snap = XAnalyticsSnapshot(
            id=uuid.uuid4(),
            organization_id=org_id,
            x_account_db_id=acct.id,
            snapshot_scope=XAnalyticsScope.ACCOUNT.value,
            period_start=period_start,
            period_end=now,
            followers_count=acct.followers_count,
            following_count=acct.following_count,
            tweet_count=acct.tweet_count,
            listed_count=acct.listed_count,
            impressions=total_impressions,
            likes=total_likes,
            replies=total_replies,
            reposts=total_reposts,
            quotes=total_quotes,
            bookmarks=total_bookmarks,
            url_link_clicks=total_url_clicks,
            user_profile_clicks=total_profile_clicks,
            includes_non_public_metrics=total_impressions > 0,
            non_public_window_expired=False,
            metrics_json=_json_safe({"account_public": u_metrics, "tweets_sampled": len(tweets)}),
        )
        db.add(acct_snap)
        snapshots.insert(0, acct_snap)

        newest_id = (tweets_res.get("meta") or {}).get("newest_id")
        if newest_id:
            acct.tweets_since_id = str(newest_id)
        acct.last_synced_at = now
        acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds)

        db.add(
            XSyncLog(
                id=uuid.uuid4(),
                organization_id=org_id,
                x_account_db_id=acct.id,
                sync_type="ANALYTICS_SYNC",
                status="SUCCESS",
                items_processed=len(tweets),
                api_calls_made=2,
                estimated_read_units=len(tweets) + 2,
                cursor_value=str(newest_id) if newest_id else None,
                started_at=now,
                completed_at=datetime.now(timezone.utc),
            )
        )

    await db.commit()
    return snapshots


async def list_x_analytics(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    x_account_db_id: uuid.UUID | None = None,
    scope: str | None = None,
) -> list[XAnalyticsSnapshot]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    stmt = (
        select(XAnalyticsSnapshot)
        .where(XAnalyticsSnapshot.organization_id == tenant_context.organization.id)
        .order_by(XAnalyticsSnapshot.created_at.desc())
    )
    if x_account_db_id is not None:
        await _authorize_x_account_access(
            db,
            tenant_context=tenant_context,
            x_account_db_id=x_account_db_id,
            permission=Permission.ANALYTICS_VIEW.value,
        )
        stmt = stmt.where(XAnalyticsSnapshot.x_account_db_id == x_account_db_id)
    if scope:
        stmt = stmt.where(XAnalyticsSnapshot.snapshot_scope == scope.upper().strip())
    return list((await db.execute(stmt)).scalars().all())


async def list_x_sync_logs(db: AsyncSession, tenant_context: TenantContext) -> list[XSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    return list(
        (
            await db.execute(
                select(XSyncLog)
                .where(XSyncLog.organization_id == tenant_context.organization.id)
                .order_by(XSyncLog.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )


# ── Webhooks (CRC Handshake & HMAC-SHA256 Event Ingestion) ────────────────────


def compute_x_webhook_crc_payload(crc_token: str) -> dict[str, str]:
    settings = get_settings()
    secret = (
        os.environ.get("X_API_SECRET")
        or os.environ.get("X_CLIENT_SECRET")
        or ("mock_x_client_secret" if settings.ENABLE_SANDBOX_MODE else "")
    )
    if not crc_token or not secret:
        raise ValidationException("Missing crc_token or X webhook signing secret.")
    return {"response_token": compute_x_crc_response_token(crc_token, secret)}


async def ingest_x_webhook(
    db: AsyncSession,
    *,
    payload_bytes: bytes,
    headers: dict[str, str],
    dispatch_async: bool = True,
) -> dict[str, Any]:
    """
    Delegates X Activity webhook signature verification (`X-Twitter-Webhooks-Signature` +
    tenant BYOK/subscription secret), 5-min replay check, Redis dedup & WebhookEvent queueing
    directly to the Prompt 17 Webhook Framework.
    """
    return await int_services.ingest_provider_webhook(
        db,
        provider_id_or_key=ProviderKey.X.value,
        payload_bytes=payload_bytes,
        headers=headers,
        dispatch_async=dispatch_async,
    )


# ── Worker Sweeps ─────────────────────────────────────────────────────────────


async def run_due_x_scheduled_posts(db: AsyncSession) -> int:
    """Dispatches due SCHEDULED X posts and threads under worker execution."""
    now = datetime.now(timezone.utc)
    due = list(
        (
            await db.execute(
                select(XPost)
                .where(
                    XPost.status == XPostWorkflowStatus.SCHEDULED.value,
                    XPost.is_deleted.is_(False),
                    XPost.scheduled_at <= now,
                )
                .limit(25)
            )
        )
        .scalars()
        .all()
    )
    dispatched = 0
    for post in due:
        from app.core.exceptions import ConflictException
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        try:
            await enforce_channel_publish_gate(
                db,
                organization_id=post.organization_id,
                business_id=post.business_id,
                location_id=post.location_id,
                provider_key="x",
                entity_id=post.id,
                explicit_status=post.status,
                operation_name="x_scheduled_worker_dispatch",
            )
            await _dispatch_x_post_internal(db, post=post, actor_user_id=post.created_by_user_id)
            dispatched += 1
        except ConflictException as exc:
            post.status = XPostWorkflowStatus.PENDING_APPROVAL.value
            post.sanitized_error = exc.message[:480]
        except Exception as exc:
            post.sanitized_error = str(exc)[:480]
    if due:
        await db.commit()
    return dispatched


async def run_adaptive_x_sync_sweep(db: AsyncSession) -> int:
    """
    Runs adaptive sync ONLY for XAccount rows whose next_sync_at <= now (defaulting to 1800s /
    30-minute intervals, never exhausting read quotas).
    """
    now = datetime.now(timezone.utc)
    due_accounts = list(
        (
            await db.execute(
                select(XAccount)
                .where(XAccount.next_sync_at.is_(None) | (XAccount.next_sync_at <= now))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    processed = 0
    adapter = _get_x_adapter()
    for acct in due_accounts:
        try:
            _, conn = await _get_x_account_for_org(
                db, organization_id=acct.organization_id, x_account_db_id=acct.id
            )
            access_token, _ = await _get_valid_connection_token(
                db, organization_id=acct.organization_id, connection=conn
            )
            await adapter.sync_mentions(
                access_token=access_token,
                x_user_id=acct.x_user_id,
                since_id=acct.mentions_since_id,
                max_results=10,
            )
            acct.last_synced_at = now
            acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds)
            db.add(
                XSyncLog(
                    id=uuid.uuid4(),
                    organization_id=acct.organization_id,
                    x_account_db_id=acct.id,
                    sync_type="ADAPTIVE_POLL_SWEEP",
                    status="SUCCESS",
                    items_processed=1,
                    api_calls_made=1,
                    estimated_read_units=1,
                    started_at=now,
                    completed_at=datetime.now(timezone.utc),
                )
            )
            processed += 1
        except Exception as exc:
            acct.next_sync_at = now + timedelta(seconds=acct.sync_interval_seconds)
            db.add(
                XSyncLog(
                    id=uuid.uuid4(),
                    organization_id=acct.organization_id,
                    x_account_db_id=acct.id,
                    sync_type="ADAPTIVE_POLL_SWEEP",
                    status="FAILED",
                    started_at=now,
                    completed_at=datetime.now(timezone.utc),
                    sanitized_error=str(exc)[:480],
                )
            )
    if due_accounts:
        await db.commit()
    return processed
