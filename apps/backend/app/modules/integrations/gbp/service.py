"""
Google Business Profile (GBP) Integration Domain Service Layer.
Coordinates RBAC, Tenant/Agency Isolation, Prompt 15 Entitlements, Encrypted Token Vault
with automatic OAuth refresh on 401/expiry, Business/Location Diff & Sync,
Customer Reviews & Replies (no AI auto-reply, no customer review delete),
Local Posts & Celery Beat Scheduler, Media, Pub/Sub Config, and Audit Logging.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import status
from sqlalchemy import func, select, text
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
from app.core.ssrf import validate_external_url
from app.core.storage import ensure_bucket_exists, put_and_get_object
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.business.models import (
    Business,
    BusinessLocation,
    BusinessOperatingHours,
    BusinessSpecialHours,
)
from app.modules.integrations import services as int_services
from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter
from app.modules.integrations.gbp.client import (
    GOOGLE_PUBSUB_SERVICE_ACCOUNT,
    SUPPORTED_CTA_TYPES,
    SUPPORTED_POST_TOPICS,
    GBPProviderException,
)
from app.modules.integrations.gbp.models import (
    GBPMediaStatus,
    GBPPostStatus,
    GBPReviewReplyStatus,
    GBPSyncType,
    GBPVerificationStatus,
    GBPVoiceOfMerchantState,
    GoogleBusinessAccount,
    GoogleBusinessLocation,
    GoogleBusinessLocationMapping,
    GoogleBusinessMedia,
    GoogleBusinessPost,
    GoogleBusinessReview,
    GoogleBusinessSyncLog,
)
from app.modules.integrations.gbp.schemas import (
    GBPLocationMapRequestDTO,
    GBPLocationResponseDTO,
    GBPMediaCreateRequestDTO,
    GBPNotificationConfigRequestDTO,
    GBPPostCreateRequestDTO,
    GBPPostUpdateRequestDTO,
    GBPProfileSyncRequestDTO,
    GBPReviewReplyRequestDTO,
)
from app.modules.integrations.gbp.sync_engine import (
    apply_import_to_socionai,
    build_google_patch_payload,
    compute_location_diff,
    create_gbp_sync_log,
    upsert_gbp_account,
    upsert_gbp_location,
    upsert_gbp_review,
    upsert_remote_gbp_post,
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
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService

logger = get_logger("socionai.integrations.gbp.service")


async def _enforce_optional_gbp_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    reserve: bool = False,
) -> None:
    """Enforces Prompt 15 feature flags & usage limits cleanly when configured on tenant plan."""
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
                    metadata_payload={"event": "gbp_operation"},
                )
            )
            await db.flush()


async def _refresh_and_store_tokens(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    adapter: GoogleBusinessProfileAdapter,
    refresh_token: str,
) -> str:
    """Refreshes Google OAuth tokens and persists them via AES-256-GCM TokenVaultService."""
    oauth_cfg = await int_services._resolve_oauth_config(db, connection.provider_id)
    client_id, client_secret = int_services._resolve_oauth_client_pair(oauth_cfg)
    refreshed = await adapter.refresh_token(
        provider_key=ProviderKey.GOOGLE_BUSINESS_PROFILE.value,
        token_url=oauth_cfg.token_url,
        refresh_token=refresh_token,
        client_id=client_id,
        client_secret=client_secret,
    )
    now = datetime.now(timezone.utc)
    await TokenVaultService().store_credentials(
        db,
        organization_id=organization_id,
        connection=connection,
        access_token=refreshed.access_token,
        refresh_token=refreshed.refresh_token or refresh_token,
        id_token=refreshed.id_token,
        token_type=refreshed.token_type,
        expires_in_seconds=refreshed.expires_in_seconds,
        refresh_expires_in_seconds=refreshed.refresh_expires_in_seconds,
    )
    connection.status = ConnectionLifecycleStatus.CONNECTED.value
    connection.last_refresh_at = now
    await db.flush()
    return refreshed.access_token


async def _get_valid_access_token(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    adapter: GoogleBusinessProfileAdapter,
) -> str:
    """Decrypts access token via AES-256-GCM vault and refreshes proactively if expired."""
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
        connection.sanitized_last_error = "Google OAuth access token expired without refresh token."
        await db.commit()
        raise GBPProviderException(
            "Google OAuth access token expired and no refresh token is available.",
            code="OAUTH_REVOKED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        return await _refresh_and_store_tokens(
            db,
            organization_id=organization_id,
            connection=connection,
            adapter=adapter,
            refresh_token=bundle.refresh_token,
        )
    except Exception as exc:
        connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        connection.reauthorization_required_at = now
        connection.sanitized_last_error = int_services._sanitize_error_message(exc)
        await db.commit()
        raise GBPProviderException(
            "Google OAuth refresh failed; user reauthorization required.",
            code="OAUTH_REVOKED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc


async def _run_with_token_refresh_retry(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    adapter: GoogleBusinessProfileAdapter,
    fn,
) -> Any:
    """Executes an upstream GBP call with rate-limit ledger recording and single 401 refresh retry."""
    provider = await int_services.resolve_provider(db, str(connection.provider_id))
    rate_state = await check_and_consume_rate_limit(
        db,
        organization_id=organization_id,
        provider_id=provider.id,
        provider_key=provider.provider_key,
        connection_id=connection.id,
        max_requests_per_window=max(1, get_settings().GOOGLE_GBP_API_QPM),
    )
    token = await _get_valid_access_token(
        db, organization_id=organization_id, connection=connection, adapter=adapter
    )
    try:
        res = await fn(token)
        await record_rate_limit_outcome(db, rate_state, success=True)
        return res
    except GBPProviderException as exc:
        if exc.code == "OAUTH_REVOKED":
            # Force immediate refresh attempt once before marking REAUTHORIZATION_REQUIRED
            bundle = await TokenVaultService().retrieve_credentials(
                db, organization_id=organization_id, connection_id=connection.id
            )
            if bundle.refresh_token and "revoked" not in bundle.refresh_token:
                try:
                    fresh_token = await _refresh_and_store_tokens(
                        db,
                        organization_id=organization_id,
                        connection=connection,
                        adapter=adapter,
                        refresh_token=bundle.refresh_token,
                    )
                    res = await fn(fresh_token)
                    await record_rate_limit_outcome(db, rate_state, success=True)
                    return res
                except Exception:
                    pass
            connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            connection.reauthorization_required_at = datetime.now(timezone.utc)
            connection.sanitized_last_error = exc.message
            await record_rate_limit_outcome(db, rate_state, success=False)
            raise

        await record_rate_limit_outcome(
            db, rate_state, success=False, retry_after_seconds=exc.retry_after_seconds
        )
        raise


def _resolve_gbp_adapter(
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessProfileAdapter:
    if adapter is not None:
        return adapter
    resolved = int_services.get_integration_adapter(ProviderKey.GOOGLE_BUSINESS_PROFILE.value)
    if isinstance(resolved, GoogleBusinessProfileAdapter):
        return resolved
    return GoogleBusinessProfileAdapter()


async def _load_gbp_location_for_tenant(
    db: AsyncSession,
    *,
    gbp_location_id: uuid.UUID,
    tenant_context: TenantContext,
    permission: str = Permission.INTEGRATIONS_VIEW.value,
) -> tuple[GoogleBusinessLocation, IntegrationConnection, GoogleBusinessLocationMapping | None]:
    org_id = tenant_context.organization.id
    loc = (
        await db.execute(
            select(GoogleBusinessLocation).where(
                GoogleBusinessLocation.id == gbp_location_id,
                GoogleBusinessLocation.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if loc is None:
        raise ResourceNotFoundException("GoogleBusinessLocation", str(gbp_location_id))

    conn = await int_services.get_connection(
        db, loc.connection_id, tenant_context, permission=permission
    )
    active_map = (
        await db.execute(
            select(GoogleBusinessLocationMapping).where(
                GoogleBusinessLocationMapping.gbp_location_id == loc.id,
                GoogleBusinessLocationMapping.organization_id == org_id,
                GoogleBusinessLocationMapping.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if active_map is not None:
        await int_services._validate_optional_business_and_branch(
            db,
            tenant_context=tenant_context,
            business_id=active_map.business_id,
            location_id=active_map.location_id,
            permission=permission,
        )
    return loc, conn, active_map


async def _filter_accessible_location_ids(
    db: AsyncSession, tenant_context: TenantContext, locations: list[GoogleBusinessLocation]
) -> list[tuple[GoogleBusinessLocation, GoogleBusinessLocationMapping | None]]:
    if not locations:
        return []
    loc_ids = [loc.id for loc in locations]
    mappings = list(
        (
            await db.execute(
                select(GoogleBusinessLocationMapping).where(
                    GoogleBusinessLocationMapping.gbp_location_id.in_(loc_ids),
                    GoogleBusinessLocationMapping.organization_id == tenant_context.organization.id,
                    GoogleBusinessLocationMapping.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    map_by_loc = {m.gbp_location_id: m for m in mappings}

    visible: list[tuple[GoogleBusinessLocation, GoogleBusinessLocationMapping | None]] = []
    for loc in locations:
        active_map = map_by_loc.get(loc.id)
        if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
            if active_map is None or not tenant_context.allows_business(active_map.business_id):
                continue
        visible.append((loc, active_map))
    return visible


# ── Status & Capability Introspection ─────────────────────────────────────────


async def get_gbp_status(db: AsyncSession, tenant_context: TenantContext) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    settings = get_settings()
    org_id = tenant_context.organization.id

    conns = await int_services.list_connections(
        db, tenant_context, provider_key=ProviderKey.GOOGLE_BUSINESS_PROFILE.value
    )
    accounts_cnt = (
        await db.execute(
            select(func.count())
            .select_from(GoogleBusinessAccount)
            .where(GoogleBusinessAccount.organization_id == org_id)
        )
    ).scalar() or 0
    locs = list(
        (
            await db.execute(
                select(GoogleBusinessLocation).where(
                    GoogleBusinessLocation.organization_id == org_id
                )
            )
        )
        .scalars()
        .all()
    )
    visible_locs = await _filter_accessible_location_ids(db, tenant_context, locs)
    visible_ids = [item[0].id for item in visible_locs]

    mapped_cnt = sum(1 for _, m in visible_locs if m is not None)
    verified_cnt = sum(1 for loc, _ in visible_locs if loc.is_verified and not loc.is_suspended)

    unreplied_cnt = 0
    scheduled_cnt = 0
    if visible_ids:
        unreplied_cnt = (
            await db.execute(
                select(func.count())
                .select_from(GoogleBusinessReview)
                .where(
                    GoogleBusinessReview.organization_id == org_id,
                    GoogleBusinessReview.gbp_location_id.in_(visible_ids),
                    GoogleBusinessReview.has_reply.is_(False),
                )
            )
        ).scalar() or 0
        scheduled_cnt = (
            await db.execute(
                select(func.count())
                .select_from(GoogleBusinessPost)
                .where(
                    GoogleBusinessPost.organization_id == org_id,
                    GoogleBusinessPost.gbp_location_id.in_(visible_ids),
                    GoogleBusinessPost.status == GBPPostStatus.SCHEDULED.value,
                )
            )
        ).scalar() or 0

    return {
        "provider_key": ProviderKey.GOOGLE_BUSINESS_PROFILE.value,
        "sandbox_mode_active": settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox"),
        "approved_qpm_limit": settings.GOOGLE_GBP_API_QPM,
        "connected_accounts_count": accounts_cnt,
        "discovered_locations_count": len(visible_locs),
        "verified_locations_count": verified_cnt,
        "mapped_locations_count": mapped_cnt,
        "unreplied_reviews_count": unreplied_cnt,
        "scheduled_posts_count": scheduled_cnt,
        "connections": [
            {
                "id": str(c.id),
                "display_name": c.display_label or "Google Business Profile",
                "status": c.status,
                "business_id": str(c.business_id) if c.business_id else None,
                "last_sync_success_at": c.last_sync_success_at.isoformat()
                if c.last_sync_success_at
                else None,
            }
            for c in conns
        ],
        "api_limitations": [
            "Google My Business Q&A API and Q&A notifications were discontinued on November 3, 2025.",
            "Customer reviews cannot be deleted via the Google Business Profile API (reporting/appeals are UI-only).",
            "Local posts have no native Google scheduled_at parameter; SocionAI Celery scheduler dispatches scheduled posts.",
            "Unverified or suspended locations are read-only and cannot publish posts, update business info, or reply to reviews.",
            "New Google Cloud projects default to 0 QPM until Google approves Basic Business Profile API Access.",
        ],
    }


# ── Account & Location Discovery ──────────────────────────────────────────────


async def discover_accounts_and_locations(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> tuple[list[GoogleBusinessAccount], list[GoogleBusinessLocation]]:
    org_id = tenant_context.organization.id
    conn = await int_services.get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_SYNC.value
    )
    if conn.status != ConnectionLifecycleStatus.CONNECTED.value:
        raise ValidationException(
            "Connection must be CONNECTED to discover GBP accounts/locations."
        )

    await _enforce_optional_gbp_entitlement(
        db, organization_id=org_id, feature_key="gbp.sync", reserve=True
    )
    gbp_adapter = _resolve_gbp_adapter(adapter)

    try:
        raw_accounts = await _run_with_token_refresh_retry(
            db,
            organization_id=org_id,
            connection=conn,
            adapter=gbp_adapter,
            fn=lambda tok: gbp_adapter.fetch_gbp_accounts(access_token=tok),
        )
    except GBPProviderException as exc:
        create_gbp_sync_log(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            sync_type=GBPSyncType.DISCOVERY.value,
            status_val="FAILED",
            error_code=exc.code,
            sanitized_error=exc.message,
        )
        await db.commit()
        raise

    existing_ext = list(
        (
            await db.execute(
                select(ExternalAccount).where(
                    ExternalAccount.connection_id == conn.id,
                    ExternalAccount.organization_id == org_id,
                )
            )
        )
        .scalars()
        .all()
    )
    ext_by_pid = {ea.provider_account_id: ea for ea in existing_ext}

    persisted_accounts: list[GoogleBusinessAccount] = []
    persisted_locations: list[GoogleBusinessLocation] = []

    for raw_acct in raw_accounts:
        acct_row = await upsert_gbp_account(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            raw_account=raw_acct,
            external_account_id=getattr(ext_by_pid.get(str(raw_acct.get("name"))), "id", None),
        )
        persisted_accounts.append(acct_row)

        raw_locs = await _run_with_token_refresh_retry(
            db,
            organization_id=org_id,
            connection=conn,
            adapter=gbp_adapter,
            fn=lambda tok, acct_name=acct_row.google_account_name: gbp_adapter.fetch_gbp_locations(
                access_token=tok, account_name=acct_name
            ),
        )
        for raw_loc in raw_locs:
            loc_name = str(raw_loc.get("name") or "")
            ext_acct = ext_by_pid.get(loc_name)
            if ext_acct is None:
                ext_acct = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=conn.provider_id,
                    provider_account_id=loc_name,
                    provider_user_id=(conn.metadata_json or {}).get("provider_user_id"),
                    account_name=str(raw_loc.get("title") or loc_name),
                    display_name=str(raw_loc.get("title") or loc_name),
                    account_type="GBP_LOCATION",
                    granted_scopes=[gs.scope_name for gs in conn.granted_scopes],
                    available_capabilities=[
                        c.capability_key
                        for c in gbp_adapter.get_capabilities("google_business_profile")
                        if c.is_supported
                    ],
                    provider_metadata={
                        "google_account_name": acct_row.google_account_name,
                        "place_id": (raw_loc.get("metadata") or {}).get("placeId"),
                    },
                    connection_status="ACTIVE",
                )
                db.add(ext_acct)
                await db.flush()
                ext_by_pid[loc_name] = ext_acct

            loc_row = await upsert_gbp_location(
                db,
                organization_id=org_id,
                connection_id=conn.id,
                gbp_account=acct_row,
                raw_loc=raw_loc,
                external_account_id=ext_acct.id,
            )
            persisted_locations.append(loc_row)

    create_gbp_sync_log(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        sync_type=GBPSyncType.DISCOVERY.value,
        status_val="SUCCEEDED",
        items_discovered=len(persisted_locations),
        details={
            "accounts_count": len(persisted_accounts),
            "locations_count": len(persisted_locations),
        },
    )
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="gbp:locations_discovered",
        resource_type="google_business_location",
        payload={"accounts": len(persisted_accounts), "locations": len(persisted_locations)},
    )
    await db.commit()
    return persisted_accounts, persisted_locations


async def list_gbp_accounts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[GoogleBusinessAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = select(GoogleBusinessAccount).where(
        GoogleBusinessAccount.organization_id == tenant_context.organization.id
    )
    if connection_id is not None:
        await int_services.get_connection(
            db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_VIEW.value
        )
        stmt = stmt.where(GoogleBusinessAccount.connection_id == connection_id)
    stmt = stmt.order_by(GoogleBusinessAccount.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


async def list_gbp_locations(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    verified_only: bool | None = None,
) -> list[GBPLocationResponseDTO]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(GoogleBusinessLocation).where(GoogleBusinessLocation.organization_id == org_id)
    if connection_id is not None:
        await int_services.get_connection(
            db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_VIEW.value
        )
        stmt = stmt.where(GoogleBusinessLocation.connection_id == connection_id)
    if verified_only is True:
        stmt = stmt.where(GoogleBusinessLocation.is_verified.is_(True))
    stmt = stmt.order_by(GoogleBusinessLocation.title.asc())

    locs = list((await db.execute(stmt)).scalars().all())
    visible = await _filter_accessible_location_ids(db, tenant_context, locs)

    out: list[GBPLocationResponseDTO] = []
    for loc, active_map in visible:
        if business_id is not None and (
            active_map is None or active_map.business_id != business_id
        ):
            continue
        dto = GBPLocationResponseDTO.model_validate(loc)
        if active_map is not None:
            from app.modules.integrations.gbp.schemas import GBPLocationMappingResponseDTO

            dto.active_mapping = GBPLocationMappingResponseDTO.model_validate(active_map)
        out.append(dto)
    return out


# ── Business / Location Mapping ───────────────────────────────────────────────


async def map_gbp_location(
    db: AsyncSession,
    *,
    gbp_location_id: uuid.UUID,
    dto: GBPLocationMapRequestDTO,
    tenant_context: TenantContext,
) -> GoogleBusinessLocationMapping:
    org_id = tenant_context.organization.id
    loc, conn, existing_map = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    await int_services._validate_optional_business_and_branch(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    if existing_map is not None:
        raise ConflictException(
            "This Google Business location is already actively mapped. Unmap it first before remapping."
        )

    # Reuse Prompt 17 BusinessIntegrationMapping seamlessly (checking profile quota if needed)
    bim_id: uuid.UUID | None = None
    if loc.external_account_id is not None:
        bim_stmt = select(BusinessIntegrationMapping).where(
            BusinessIntegrationMapping.external_account_id == loc.external_account_id,
            BusinessIntegrationMapping.business_id == dto.business_id,
            BusinessIntegrationMapping.is_active.is_(True),
        )
        if dto.location_id is None:
            bim_stmt = bim_stmt.where(BusinessIntegrationMapping.location_id.is_(None))
        else:
            bim_stmt = bim_stmt.where(BusinessIntegrationMapping.location_id == dto.location_id)
        active_bim = (await db.execute(bim_stmt)).scalar_one_or_none()
        if active_bim is None:
            from app.modules.integrations.schemas import AccountMapRequestDTO

            created_bim = await int_services.map_external_account(
                db,
                connection_id=conn.id,
                account_id=loc.external_account_id,
                dto=AccountMapRequestDTO(business_id=dto.business_id, location_id=dto.location_id),
                tenant_context=tenant_context,
            )
            bim_id = created_bim.id
            await db.execute(
                text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                {"org_id": str(org_id)},
            )
        else:
            bim_id = active_bim.id

    gbp_map = GoogleBusinessLocationMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        gbp_location_id=loc.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        business_integration_mapping_id=bim_id,
        mapped_by_user_id=tenant_context.user.id,
        sync_direction=dto.sync_direction,
        conflict_policy=dto.conflict_policy,
        auto_sync_enabled=dto.auto_sync_enabled,
        is_active=True,
    )
    db.add(gbp_map)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="gbp:location_mapped",
        resource_type="google_business_location_mapping",
        resource_id=str(gbp_map.id),
        payload={
            "gbp_location_id": str(loc.id),
            "business_id": str(dto.business_id),
            "location_id": str(dto.location_id) if dto.location_id else None,
        },
    )
    await db.commit()
    await db.refresh(gbp_map)
    return gbp_map


async def unmap_gbp_location(
    db: AsyncSession,
    *,
    gbp_location_id: uuid.UUID,
    tenant_context: TenantContext,
) -> int:
    org_id = tenant_context.organization.id
    loc, conn, active_map = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    if active_map is None:
        raise ResourceNotFoundException("GoogleBusinessLocationMapping", str(gbp_location_id))

    now = datetime.now(timezone.utc)
    active_map.is_active = False
    active_map.unmapped_at = now
    if active_map.business_integration_mapping_id is not None:
        bim = (
            await db.execute(
                select(BusinessIntegrationMapping).where(
                    BusinessIntegrationMapping.id == active_map.business_integration_mapping_id,
                    BusinessIntegrationMapping.organization_id == org_id,
                    BusinessIntegrationMapping.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if bim is not None:
            bim.is_active = False
            bim.unmapped_at = now

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=active_map.business_id,
        actor_user_id=tenant_context.user.id,
        action="gbp:location_unmapped",
        resource_type="google_business_location_mapping",
        resource_id=str(active_map.id),
        payload={"gbp_location_id": str(loc.id)},
    )
    await db.commit()
    return 1


# ── Business Profile Comparison & Selective Bidirectional Sync ────────────────


async def _load_mapped_socionai_entities(
    db: AsyncSession, *, organization_id: uuid.UUID, mapping: GoogleBusinessLocationMapping
) -> tuple[
    Business, BusinessLocation | None, list[BusinessOperatingHours], list[BusinessSpecialHours]
]:
    business = (
        await db.execute(
            select(Business).where(
                Business.id == mapping.business_id,
                Business.organization_id == organization_id,
                Business.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if business is None:
        raise ResourceNotFoundException("Business", str(mapping.business_id))

    socionai_loc: BusinessLocation | None = None
    op_hours: list[BusinessOperatingHours] = []
    sp_hours: list[BusinessSpecialHours] = []
    if mapping.location_id is not None:
        socionai_loc = (
            await db.execute(
                select(BusinessLocation).where(
                    BusinessLocation.id == mapping.location_id,
                    BusinessLocation.business_id == business.id,
                    BusinessLocation.organization_id == organization_id,
                    BusinessLocation.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if socionai_loc is not None:
            op_hours = list(
                (
                    await db.execute(
                        select(BusinessOperatingHours).where(
                            BusinessOperatingHours.location_id == socionai_loc.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            sp_hours = list(
                (
                    await db.execute(
                        select(BusinessSpecialHours).where(
                            BusinessSpecialHours.location_id == socionai_loc.id
                        )
                    )
                )
                .scalars()
                .all()
            )
    return business, socionai_loc, op_hours, sp_hours


async def get_location_diff(
    db: AsyncSession,
    *,
    gbp_location_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    loc, _, mapping = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.INTEGRATIONS_VIEW.value,
    )
    if mapping is None:
        raise ValidationException(
            "GBP location must be mapped to a SocionAI Business/Branch before inspecting profile diffs."
        )
    business, socionai_loc, op_hours, sp_hours = await _load_mapped_socionai_entities(
        db, organization_id=tenant_context.organization.id, mapping=mapping
    )
    diffs, conflict_count = compute_location_diff(loc, business, socionai_loc, op_hours, sp_hours)
    return {
        "gbp_location_id": loc.id,
        "business_id": mapping.business_id,
        "location_id": mapping.location_id,
        "is_verified": loc.is_verified,
        "can_modify_info": loc.can_modify_info,
        "diffs": diffs,
        "conflict_count": conflict_count,
        "checked_at": datetime.now(timezone.utc),
    }


async def sync_location_profile(
    db: AsyncSession,
    *,
    gbp_location_id: uuid.UUID,
    dto: GBPProfileSyncRequestDTO,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> dict[str, Any]:
    required_perm = (
        Permission.BUSINESS_UPDATE.value
        if dto.mode in {"import_to_socionai"}
        else Permission.INTEGRATIONS_SYNC.value
    )
    loc, conn, mapping = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=gbp_location_id,
        tenant_context=tenant_context,
        permission=required_perm,
    )
    if mapping is None:
        raise ValidationException(
            "GBP location must be mapped to a SocionAI Business/Branch before syncing profile data."
        )
    org_id = tenant_context.organization.id
    await _enforce_optional_gbp_entitlement(
        db, organization_id=org_id, feature_key="gbp.sync", reserve=True
    )

    business, socionai_loc, op_hours, sp_hours = await _load_mapped_socionai_entities(
        db, organization_id=org_id, mapping=mapping
    )
    gbp_adapter = _resolve_gbp_adapter(adapter)

    if dto.mode in {"import_to_socionai"}:
        if dto.validate_only:
            diffs, conflicts = compute_location_diff(
                loc, business, socionai_loc, op_hours, sp_hours
            )
            return {
                "gbp_location_id": loc.id,
                "mode": dto.mode,
                "validate_only": True,
                "applied_fields": dto.fields or [d["field_key"] for d in diffs],
                "skipped_fields": [],
                "conflicts_remaining": conflicts,
                "has_pending_edits": loc.has_pending_edits,
                "message": "Dry-run import validation completed without modifying SocionAI profile.",
                "location": GBPLocationResponseDTO.model_validate(loc),
            }

        applied, skipped = await apply_import_to_socionai(
            db,
            requested_fields=dto.fields,
            gbp_loc=loc,
            business=business,
            socionai_loc=socionai_loc,
        )
        _, socionai_loc, op_hours, sp_hours = await _load_mapped_socionai_entities(
            db, organization_id=org_id, mapping=mapping
        )
        _, remaining = compute_location_diff(loc, business, socionai_loc, op_hours, sp_hours)
        create_gbp_sync_log(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            gbp_location_id=loc.id,
            sync_type=GBPSyncType.PROFILE_IMPORT.value,
            status_val="SUCCEEDED",
            items_updated=len(applied),
            conflicts_detected=remaining,
            details={"applied": applied, "skipped": skipped},
        )
        int_services._record_integration_audit(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            business_id=mapping.business_id,
            actor_user_id=tenant_context.user.id,
            action="gbp:profile_imported",
            resource_type="google_business_location",
            resource_id=str(loc.id),
            payload={"applied_fields": applied},
        )
        await db.commit()
        return {
            "gbp_location_id": loc.id,
            "mode": dto.mode,
            "validate_only": False,
            "applied_fields": applied,
            "skipped_fields": skipped,
            "conflicts_remaining": remaining,
            "has_pending_edits": loc.has_pending_edits,
            "message": f"Imported {len(applied)} GBP fields into SocionAI business profile.",
            "location": GBPLocationResponseDTO.model_validate(loc),
        }

    # Push SocionAI -> Google
    if not loc.is_verified or loc.is_suspended:
        raise GBPProviderException(
            "Cannot push updates to Google: GBP location is not verified or is suspended.",
            code="LOCATION_NOT_VERIFIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    payload, update_mask, skipped = build_google_patch_payload(
        requested_fields=dto.fields,
        gbp_loc=loc,
        business=business,
        socionai_loc=socionai_loc,
        op_hours=op_hours,
        sp_hours=sp_hours,
    )
    if not update_mask:
        raise ValidationException(
            "No non-empty writable SocionAI fields available to push to Google."
        )

    await _run_with_token_refresh_retry(
        db,
        organization_id=org_id,
        connection=conn,
        adapter=gbp_adapter,
        fn=lambda tok: gbp_adapter.patch_gbp_location(
            access_token=tok,
            location_name=loc.google_location_name,
            payload=payload,
            update_mask=update_mask,
            validate_only=dto.validate_only,
            is_verified=loc.is_verified and not loc.is_suspended,
        ),
    )

    if not dto.validate_only:
        if "title" in update_mask:
            loc.title = payload["title"]
        if "phoneNumbers" in update_mask:
            loc.primary_phone = payload["phoneNumbers"]["primaryPhone"]
        if "websiteUri" in update_mask:
            loc.website_uri = payload["websiteUri"]
        if "profile.description" in update_mask:
            loc.profile_description = payload["profile"]["description"]
        if "storefrontAddress" in update_mask:
            loc.address_payload = payload["storefrontAddress"]
        if "regularHours" in update_mask:
            loc.regular_hours_payload = payload["regularHours"]
        if "specialHours" in update_mask:
            loc.special_hours_payload = payload["specialHours"]
        loc.has_pending_edits = True
        loc.last_synced_at = datetime.now(timezone.utc)

        create_gbp_sync_log(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            gbp_location_id=loc.id,
            sync_type=GBPSyncType.PROFILE_PUSH.value,
            status_val="SUCCEEDED",
            items_updated=len(update_mask),
            details={"update_mask": update_mask, "skipped": skipped},
        )
        int_services._record_integration_audit(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            business_id=mapping.business_id,
            actor_user_id=tenant_context.user.id,
            action="gbp:profile_pushed",
            resource_type="google_business_location",
            resource_id=str(loc.id),
            payload={"update_mask": update_mask},
        )
        await db.commit()
        await db.refresh(loc)

    _, remaining = compute_location_diff(loc, business, socionai_loc, op_hours, sp_hours)
    return {
        "gbp_location_id": loc.id,
        "mode": dto.mode,
        "validate_only": dto.validate_only,
        "applied_fields": update_mask,
        "skipped_fields": skipped,
        "conflicts_remaining": remaining,
        "has_pending_edits": loc.has_pending_edits,
        "message": (
            f"Google validateOnly check passed for {len(update_mask)} fields."
            if dto.validate_only
            else f"Pushed {len(update_mask)} updated fields to Google Business Profile."
        ),
        "location": GBPLocationResponseDTO.model_validate(loc),
    }


# ── Customer Reviews & Reply Management ──────────────────────────────────────


async def sync_reviews(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    connection_id: uuid.UUID | None = None,
    gbp_location_id: uuid.UUID | None = None,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> list[GoogleBusinessReview]:
    org_id = tenant_context.organization.id
    gbp_adapter = _resolve_gbp_adapter(adapter)
    target_locs: list[GoogleBusinessLocation] = []

    if gbp_location_id is not None:
        loc, _, _ = await _load_gbp_location_for_tenant(
            db,
            gbp_location_id=gbp_location_id,
            tenant_context=tenant_context,
            permission=Permission.INTEGRATIONS_SYNC.value,
        )
        target_locs = [loc]
    elif connection_id is not None:
        conn = await int_services.get_connection(
            db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_SYNC.value
        )
        locs = list(
            (
                await db.execute(
                    select(GoogleBusinessLocation).where(
                        GoogleBusinessLocation.connection_id == conn.id,
                        GoogleBusinessLocation.organization_id == org_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        target_locs = [
            item[0] for item in await _filter_accessible_location_ids(db, tenant_context, locs)
        ]
    else:
        raise ValidationException(
            "Either gbp_location_id or connection_id is required to sync reviews."
        )

    await _enforce_optional_gbp_entitlement(
        db, organization_id=org_id, feature_key="gbp.sync", reserve=True
    )
    synced: list[GoogleBusinessReview] = []
    for loc in target_locs:
        conn = await int_services.get_connection(
            db, loc.connection_id, tenant_context, permission=Permission.INTEGRATIONS_SYNC.value
        )
        v4_path = loc.google_v4_location_path or loc.google_location_name
        raw_reviews = await _run_with_token_refresh_retry(
            db,
            organization_id=org_id,
            connection=conn,
            adapter=gbp_adapter,
            fn=lambda tok, p=v4_path: gbp_adapter.fetch_gbp_reviews(
                access_token=tok, v4_location_path=p
            ),
        )
        for rr in raw_reviews:
            rev_row = await upsert_gbp_review(
                db, organization_id=org_id, gbp_location=loc, raw_review=rr
            )
            synced.append(rev_row)
            from app.modules.inbox.normalizer import project_gbp_review

            await project_gbp_review(db, review=rev_row, location=loc)
        create_gbp_sync_log(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            gbp_location_id=loc.id,
            sync_type=GBPSyncType.REVIEWS.value,
            status_val="SUCCEEDED",
            items_discovered=len(raw_reviews),
            items_updated=len(raw_reviews),
        )

    await db.commit()
    return synced


async def list_reviews(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    gbp_location_id: uuid.UUID | None = None,
    star_rating: str | None = None,
    unreplied_only: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[GoogleBusinessReview]:
    if not tenant_context.has_permission(Permission.REVIEWS_VIEW.value):
        raise PermissionDeniedException(Permission.REVIEWS_VIEW.value)
    org_id = tenant_context.organization.id

    if gbp_location_id is not None:
        loc, _, _ = await _load_gbp_location_for_tenant(
            db,
            gbp_location_id=gbp_location_id,
            tenant_context=tenant_context,
            permission=Permission.REVIEWS_VIEW.value,
        )
        visible_ids = [loc.id]
    else:
        locs = list(
            (
                await db.execute(
                    select(GoogleBusinessLocation).where(
                        GoogleBusinessLocation.organization_id == org_id
                    )
                )
            )
            .scalars()
            .all()
        )
        visible_ids = [
            item[0].id for item in await _filter_accessible_location_ids(db, tenant_context, locs)
        ]
        if not visible_ids:
            return []

    stmt = select(GoogleBusinessReview).where(
        GoogleBusinessReview.organization_id == org_id,
        GoogleBusinessReview.gbp_location_id.in_(visible_ids),
    )
    if star_rating:
        stmt = stmt.where(GoogleBusinessReview.star_rating == star_rating.upper().strip())
    if unreplied_only is True:
        stmt = stmt.where(GoogleBusinessReview.has_reply.is_(False))
    stmt = (
        stmt.order_by(
            GoogleBusinessReview.review_created_at.desc().nullslast(),
            GoogleBusinessReview.created_at.desc(),
        )
        .limit(limit)
        .offset(offset)
    )
    return list((await db.execute(stmt)).scalars().all())


async def reply_to_review(
    db: AsyncSession,
    *,
    review_id: uuid.UUID,
    dto: GBPReviewReplyRequestDTO,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessReview:
    org_id = tenant_context.organization.id
    review = (
        await db.execute(
            select(GoogleBusinessReview).where(
                GoogleBusinessReview.id == review_id,
                GoogleBusinessReview.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if review is None:
        raise ResourceNotFoundException("GoogleBusinessReview", str(review_id))

    loc, conn, mapping = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=review.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.REVIEWS_REPLY.value,
    )
    await _enforce_optional_gbp_entitlement(
        db, organization_id=org_id, feature_key="gbp.reviews.reply", reserve=True
    )

    gbp_adapter = _resolve_gbp_adapter(adapter)
    reply_resp = await _run_with_token_refresh_retry(
        db,
        organization_id=org_id,
        connection=conn,
        adapter=gbp_adapter,
        fn=lambda tok: gbp_adapter.reply_to_review(
            access_token=tok,
            v4_review_name=review.google_review_name,
            comment=dto.comment,
            is_verified=loc.is_verified and not loc.is_suspended,
        ),
    )

    now = datetime.now(timezone.utc)
    review.reply_comment = str(reply_resp.get("comment") or dto.comment)
    review.reply_updated_at = now
    review.reply_author_user_id = tenant_context.user.id
    review.has_reply = True
    review.reply_status = GBPReviewReplyStatus.REPLIED.value

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=mapping.business_id if mapping else None,
        actor_user_id=tenant_context.user.id,
        action="gbp:review_replied",
        resource_type="google_business_review",
        resource_id=str(review.id),
        payload={"review_id": review.review_id, "reply_length": len(dto.comment)},
    )
    await db.commit()
    await db.refresh(review)
    return review


async def delete_review_reply(
    db: AsyncSession,
    *,
    review_id: uuid.UUID,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessReview:
    org_id = tenant_context.organization.id
    review = (
        await db.execute(
            select(GoogleBusinessReview).where(
                GoogleBusinessReview.id == review_id,
                GoogleBusinessReview.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if review is None:
        raise ResourceNotFoundException("GoogleBusinessReview", str(review_id))

    loc, conn, mapping = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=review.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.REVIEWS_REPLY.value,
    )
    if not review.has_reply:
        raise ValidationException("Review does not currently have an active reply to delete.")

    gbp_adapter = _resolve_gbp_adapter(adapter)
    await _run_with_token_refresh_retry(
        db,
        organization_id=org_id,
        connection=conn,
        adapter=gbp_adapter,
        fn=lambda tok: gbp_adapter.delete_review_reply(
            access_token=tok,
            v4_review_name=review.google_review_name,
            is_verified=loc.is_verified and not loc.is_suspended,
        ),
    )

    review.reply_comment = None
    review.reply_updated_at = datetime.now(timezone.utc)
    review.has_reply = False
    review.reply_status = GBPReviewReplyStatus.DELETED.value

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=mapping.business_id if mapping else None,
        actor_user_id=tenant_context.user.id,
        action="gbp:review_reply_deleted",
        resource_type="google_business_review",
        resource_id=str(review.id),
        payload={"review_id": review.review_id},
    )
    await db.commit()
    await db.refresh(review)
    return review


def reject_unsupported_review_deletion(review_id: uuid.UUID) -> None:
    """Explicitly rejects customer review deletion per Google Business Profile API contract."""
    raise GBPProviderException(
        "Google Business Profile API does not permit deleting customer reviews. "
        "Review replies can be edited/deleted, or reviews can be flagged inside Google Business Profile.",
        code="UNSUPPORTED_OPERATION",
        status_code=status.HTTP_400_BAD_REQUEST,
        details={"review_id": str(review_id), "capability": "reviews.delete"},
    )


# ── Local Posts & SocionAI Celery Scheduler ──────────────────────────────────────


async def _validate_post_payload(
    dto: GBPPostCreateRequestDTO | GBPPostUpdateRequestDTO, topic_type: str
) -> None:
    if topic_type not in SUPPORTED_POST_TOPICS:
        raise GBPProviderException(
            f"Unsupported Google Local Post topicType '{topic_type}'. "
            f"Allowed types: {', '.join(sorted(SUPPORTED_POST_TOPICS))} (Product posts are not supported via API).",
            code="UNSUPPORTED_OPERATION",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if topic_type == "EVENT" and isinstance(dto, GBPPostCreateRequestDTO) and not dto.event_payload:
        raise ValidationException("EVENT local posts require event_payload (title and schedule).")
    if topic_type == "OFFER" and isinstance(dto, GBPPostCreateRequestDTO) and not dto.offer_payload:
        raise ValidationException("OFFER local posts require offer_payload.")

    cta = dto.call_to_action
    if cta is not None:
        action_type = str(cta.get("actionType") or "").upper()
        if action_type not in SUPPORTED_CTA_TYPES:
            raise ValidationException(
                f"Unsupported GBP CTA actionType '{action_type}'. Allowed: {', '.join(sorted(SUPPORTED_CTA_TYPES))}."
            )
        if action_type != "CALL" and cta.get("url"):
            await validate_external_url(str(cta["url"]), require_https=True)

    for m in dto.media_items or []:
        if m.get("sourceUrl"):
            await validate_external_url(str(m["sourceUrl"]), require_https=True)


def _build_v4_local_post_payload(post: GoogleBusinessPost) -> dict[str, Any]:
    body: dict[str, Any] = {
        "languageCode": post.language_code,
        "topicType": post.topic_type,
        "summary": post.summary or "",
    }
    if post.call_to_action:
        body["callToAction"] = post.call_to_action
    if post.event_payload:
        body["event"] = post.event_payload
    if post.offer_payload:
        body["offer"] = post.offer_payload
    if post.media_items:
        body["media"] = post.media_items
    return body


async def _execute_publish_post(
    db: AsyncSession,
    *,
    post: GoogleBusinessPost,
    loc: GoogleBusinessLocation,
    conn: IntegrationConnection,
    gbp_adapter: GoogleBusinessProfileAdapter,
    actor_user_id: uuid.UUID | None = None,
) -> GoogleBusinessPost:
    post.status = GBPPostStatus.PUBLISHING.value
    await db.flush()
    v4_path = loc.google_v4_location_path or loc.google_location_name
    payload = _build_v4_local_post_payload(post)

    try:
        res = await _run_with_token_refresh_retry(
            db,
            organization_id=post.organization_id,
            connection=conn,
            adapter=gbp_adapter,
            fn=lambda tok: gbp_adapter.create_local_post(
                access_token=tok,
                v4_location_path=v4_path,
                payload=payload,
                is_verified=loc.is_verified and not loc.is_suspended,
            ),
        )
    except BasePlatformException as exc:
        post.status = GBPPostStatus.FAILED.value
        post.failure_code = exc.code
        post.failure_message = exc.message
        create_gbp_sync_log(
            db,
            organization_id=post.organization_id,
            connection_id=conn.id,
            gbp_location_id=loc.id,
            sync_type=GBPSyncType.POSTS.value,
            status_val="FAILED",
            error_code=exc.code,
            sanitized_error=exc.message,
        )
        raise

    post.local_post_name = res.get("name")
    post.remote_post_id = str(res["name"]).split("/")[-1] if res.get("name") else None
    post.search_url = res.get("searchUrl")
    post.state = res.get("state") or "LIVE"
    post.status = GBPPostStatus.PUBLISHED.value
    post.published_at = datetime.now(timezone.utc)
    post.failure_code = None
    post.failure_message = None
    post.raw_payload = res

    int_services._record_integration_audit(
        db,
        organization_id=post.organization_id,
        connection_id=conn.id,
        actor_user_id=actor_user_id,
        action="gbp:post_published",
        resource_type="google_business_post",
        resource_id=str(post.id),
        payload={"topic_type": post.topic_type, "local_post_name": post.local_post_name},
    )
    return post


async def sync_local_posts(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    gbp_location_id: uuid.UUID,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> list[GoogleBusinessPost]:
    loc, conn, _ = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.POSTS_VIEW.value,
    )
    gbp_adapter = _resolve_gbp_adapter(adapter)
    v4_path = loc.google_v4_location_path or loc.google_location_name
    raw_posts = await _run_with_token_refresh_retry(
        db,
        organization_id=tenant_context.organization.id,
        connection=conn,
        adapter=gbp_adapter,
        fn=lambda tok: gbp_adapter.fetch_gbp_local_posts(
            access_token=tok, v4_location_path=v4_path
        ),
    )
    rows: list[GoogleBusinessPost] = []
    for rp in raw_posts:
        rows.append(
            await upsert_remote_gbp_post(
                db, organization_id=tenant_context.organization.id, gbp_location=loc, raw_post=rp
            )
        )
    await db.commit()
    return rows


async def list_posts(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    gbp_location_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[GoogleBusinessPost]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    org_id = tenant_context.organization.id

    if gbp_location_id is not None:
        loc, _, _ = await _load_gbp_location_for_tenant(
            db,
            gbp_location_id=gbp_location_id,
            tenant_context=tenant_context,
            permission=Permission.POSTS_VIEW.value,
        )
        visible_ids = [loc.id]
    else:
        locs = list(
            (
                await db.execute(
                    select(GoogleBusinessLocation).where(
                        GoogleBusinessLocation.organization_id == org_id
                    )
                )
            )
            .scalars()
            .all()
        )
        visible_ids = [
            item[0].id for item in await _filter_accessible_location_ids(db, tenant_context, locs)
        ]
        if not visible_ids:
            return []

    stmt = select(GoogleBusinessPost).where(
        GoogleBusinessPost.organization_id == org_id,
        GoogleBusinessPost.gbp_location_id.in_(visible_ids),
    )
    if status_filter:
        stmt = stmt.where(GoogleBusinessPost.status == status_filter.upper().strip())
    stmt = stmt.order_by(GoogleBusinessPost.created_at.desc()).limit(limit).offset(offset)
    return list((await db.execute(stmt)).scalars().all())


async def create_post(
    db: AsyncSession,
    *,
    dto: GBPPostCreateRequestDTO,
    tenant_context: TenantContext,
    idempotency_key: str | None = None,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessPost:
    org_id = tenant_context.organization.id
    if idempotency_key:
        existing = (
            await db.execute(
                select(GoogleBusinessPost).where(
                    GoogleBusinessPost.organization_id == org_id,
                    GoogleBusinessPost.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    topic_type = dto.topic_type.upper().strip()
    await _validate_post_payload(dto, topic_type)

    loc, conn, _ = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=dto.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.POSTS_PUBLISH.value,
    )
    from app.modules.approvals.gatekeeper import select_applicable_workflow

    if dto.publish_immediately or dto.scheduled_for is not None:
        mapped_row = (
            await db.execute(
                select(
                    GoogleBusinessLocationMapping.business_id,
                    GoogleBusinessLocationMapping.location_id,
                ).where(
                    GoogleBusinessLocationMapping.gbp_location_id == loc.id,
                    GoogleBusinessLocationMapping.is_active.is_(True),
                )
            )
        ).first()
        mapped_biz_id = mapped_row[0] if mapped_row else None
        mapped_loc_id = mapped_row[1] if mapped_row else None
        if await select_applicable_workflow(
            db,
            organization_id=org_id,
            business_id=mapped_biz_id,
            location_id=mapped_loc_id,
            content_type="SOCIAL_POST",
            platforms=["google_business_profile"],
        ):
            raise ConflictException(
                "Active approval workflow requires submission and approval before scheduling or publishing a GBP post.",
                details={"code": "APPROVAL_REQUIRED"},
            )
    await _enforce_optional_gbp_entitlement(
        db,
        organization_id=org_id,
        feature_key="gbp.posts.publish",
        reserve=dto.publish_immediately,
    )

    initial_status = (
        GBPPostStatus.SCHEDULED.value
        if dto.scheduled_for and not dto.publish_immediately
        else GBPPostStatus.DRAFT.value
    )
    post = GoogleBusinessPost(
        id=uuid.uuid4(),
        organization_id=org_id,
        gbp_location_id=loc.id,
        topic_type=topic_type,
        summary=dto.summary,
        language_code=dto.language_code,
        call_to_action=dto.call_to_action,
        event_payload=dto.event_payload,
        offer_payload=dto.offer_payload,
        media_items=list(dto.media_items),
        scheduled_for=dto.scheduled_for,
        status=initial_status,
        idempotency_key=idempotency_key,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(post)
    await db.flush()

    if dto.publish_immediately:
        gbp_adapter = _resolve_gbp_adapter(adapter)
        await _execute_publish_post(
            db,
            post=post,
            loc=loc,
            conn=conn,
            gbp_adapter=gbp_adapter,
            actor_user_id=tenant_context.user.id,
        )

    await db.commit()
    await db.refresh(post)
    return post


async def update_post(
    db: AsyncSession,
    *,
    post_id: uuid.UUID,
    dto: GBPPostUpdateRequestDTO,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessPost:
    org_id = tenant_context.organization.id
    post = (
        await db.execute(
            select(GoogleBusinessPost).where(
                GoogleBusinessPost.id == post_id,
                GoogleBusinessPost.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if post is None:
        raise ResourceNotFoundException("GoogleBusinessPost", str(post_id))

    loc, conn, _ = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=post.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.POSTS_PUBLISH.value,
    )
    await _validate_post_payload(dto, post.topic_type)

    update_mask: list[str] = []
    patch_body: dict[str, Any] = {}
    if dto.summary is not None:
        post.summary = dto.summary
        patch_body["summary"] = dto.summary
        update_mask.append("summary")
    if dto.call_to_action is not None:
        post.call_to_action = dto.call_to_action
        patch_body["callToAction"] = dto.call_to_action
        update_mask.append("callToAction")
    if dto.event_payload is not None:
        post.event_payload = dto.event_payload
        patch_body["event"] = dto.event_payload
        update_mask.append("event")
    if dto.offer_payload is not None:
        post.offer_payload = dto.offer_payload
        patch_body["offer"] = dto.offer_payload
        update_mask.append("offer")
    if dto.media_items is not None:
        post.media_items = dto.media_items
        patch_body["media"] = dto.media_items
        update_mask.append("media")
    if dto.scheduled_for is not None and post.status in (
        GBPPostStatus.DRAFT.value,
        GBPPostStatus.SCHEDULED.value,
    ):
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        mapped_biz_id = (
            await db.execute(
                select(GoogleBusinessLocationMapping.business_id).where(
                    GoogleBusinessLocationMapping.gbp_location_id == loc.id,
                    GoogleBusinessLocationMapping.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        await enforce_channel_publish_gate(
            db,
            organization_id=org_id,
            business_id=mapped_biz_id,
            provider_key="google_business_profile",
            entity_id=post.id,
            explicit_status=post.status,
            actor_user_id=tenant_context.user.id,
            operation_name="gbp_schedule_post",
        )
        post.scheduled_for = dto.scheduled_for
        post.status = GBPPostStatus.SCHEDULED.value

    if post.status == GBPPostStatus.PUBLISHED.value and post.local_post_name and update_mask:
        gbp_adapter = _resolve_gbp_adapter(adapter)
        res = await _run_with_token_refresh_retry(
            db,
            organization_id=org_id,
            connection=conn,
            adapter=gbp_adapter,
            fn=lambda tok: gbp_adapter.patch_local_post(
                access_token=tok,
                v4_local_post_name=post.local_post_name or "",
                payload=patch_body,
                update_mask=update_mask,
            ),
        )
        post.raw_payload = res

    await db.commit()
    await db.refresh(post)
    return post


async def publish_post_now(
    db: AsyncSession,
    *,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessPost:
    org_id = tenant_context.organization.id
    post = (
        await db.execute(
            select(GoogleBusinessPost).where(
                GoogleBusinessPost.id == post_id,
                GoogleBusinessPost.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if post is None:
        raise ResourceNotFoundException("GoogleBusinessPost", str(post_id))
    if post.status == GBPPostStatus.PUBLISHED.value:
        return post

    loc, conn, _ = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=post.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.POSTS_PUBLISH.value,
    )
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    mapped_biz_id = (
        await db.execute(
            select(GoogleBusinessLocationMapping.business_id).where(
                GoogleBusinessLocationMapping.gbp_location_id == loc.id,
                GoogleBusinessLocationMapping.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=mapped_biz_id,
        provider_key="google_business_profile",
        entity_id=post.id,
        explicit_status=post.status,
        actor_user_id=tenant_context.user.id,
        operation_name="gbp_publish_post_now",
    )
    await _enforce_optional_gbp_entitlement(
        db, organization_id=org_id, feature_key="gbp.posts.publish", reserve=True
    )
    await _execute_publish_post(
        db,
        post=post,
        loc=loc,
        conn=conn,
        gbp_adapter=_resolve_gbp_adapter(adapter),
        actor_user_id=tenant_context.user.id,
    )
    await db.commit()
    await db.refresh(post)
    return post


async def delete_post(
    db: AsyncSession,
    *,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessPost:
    org_id = tenant_context.organization.id
    post = (
        await db.execute(
            select(GoogleBusinessPost).where(
                GoogleBusinessPost.id == post_id,
                GoogleBusinessPost.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if post is None:
        raise ResourceNotFoundException("GoogleBusinessPost", str(post_id))

    _, conn, _ = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=post.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.local_post_name and post.status == GBPPostStatus.PUBLISHED.value:
        gbp_adapter = _resolve_gbp_adapter(adapter)
        await _run_with_token_refresh_retry(
            db,
            organization_id=org_id,
            connection=conn,
            adapter=gbp_adapter,
            fn=lambda tok: gbp_adapter.delete_local_post(
                access_token=tok, v4_local_post_name=post.local_post_name or ""
            ),
        )
    post.status = GBPPostStatus.DELETED.value
    await db.commit()
    await db.refresh(post)
    return post


async def dispatch_due_scheduled_posts(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    limit: int = 25,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> dict[str, Any]:
    """Publishes due SCHEDULED GBP posts for an organization inside tenant RLS scope."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(GoogleBusinessPost)
        .where(
            GoogleBusinessPost.organization_id == organization_id,
            GoogleBusinessPost.status == GBPPostStatus.SCHEDULED.value,
            GoogleBusinessPost.scheduled_for.is_not(None),
            GoogleBusinessPost.scheduled_for <= now,
        )
        .order_by(GoogleBusinessPost.scheduled_for.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    due_posts = list((await db.execute(stmt)).scalars().all())
    gbp_adapter = _resolve_gbp_adapter(adapter)
    published_ids: list[str] = []
    failed_ids: list[str] = []

    for post in due_posts:
        from app.core.exceptions import ConflictException
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        mapped_biz_id = (
            await db.execute(
                select(GoogleBusinessLocationMapping.business_id).where(
                    GoogleBusinessLocationMapping.gbp_location_id == post.gbp_location_id,
                    GoogleBusinessLocationMapping.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        try:
            await enforce_channel_publish_gate(
                db,
                organization_id=organization_id,
                business_id=mapped_biz_id,
                provider_key="google_business_profile",
                entity_id=post.id,
                explicit_status=post.status,
                operation_name="gbp_scheduled_worker_dispatch",
            )
        except ConflictException as exc:
            post.failure_code = "APPROVAL_REQUIRED"
            post.failure_message = exc.message[:490]
            failed_ids.append(str(post.id))
            continue

        loc = (
            await db.execute(
                select(GoogleBusinessLocation).where(
                    GoogleBusinessLocation.id == post.gbp_location_id,
                    GoogleBusinessLocation.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if loc is None:
            post.status = GBPPostStatus.FAILED.value
            post.failure_code = "GBP_RESOURCE_NOT_FOUND"
            post.failure_message = "Associated GBP location no longer exists."
            failed_ids.append(str(post.id))
            continue

        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == loc.connection_id,
                    IntegrationConnection.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if conn is None or conn.status != ConnectionLifecycleStatus.CONNECTED.value:
            post.status = GBPPostStatus.FAILED.value
            post.failure_code = "CONNECTION_NOT_CONNECTED"
            post.failure_message = "Google Business connection is disconnected."
            failed_ids.append(str(post.id))
            continue

        try:
            await _execute_publish_post(db, post=post, loc=loc, conn=conn, gbp_adapter=gbp_adapter)
            published_ids.append(str(post.id))
        except Exception as exc:
            if post.status != GBPPostStatus.FAILED.value:
                post.status = GBPPostStatus.FAILED.value
                post.failure_code = getattr(exc, "code", "PUBLISH_FAILED")
                post.failure_message = str(exc)
            failed_ids.append(str(post.id))

    await db.flush()
    return {
        "organization_id": str(organization_id),
        "processed": len(due_posts),
        "published_ids": published_ids,
        "failed_ids": failed_ids,
    }


# ── Media, Pub/Sub Notifications & Webhook Processing ─────────────────────────


async def list_media(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    gbp_location_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[GoogleBusinessMedia]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(GoogleBusinessMedia).where(GoogleBusinessMedia.organization_id == org_id)
    if gbp_location_id is not None:
        await _load_gbp_location_for_tenant(
            db, gbp_location_id=gbp_location_id, tenant_context=tenant_context
        )
        stmt = stmt.where(GoogleBusinessMedia.gbp_location_id == gbp_location_id)
    stmt = stmt.order_by(GoogleBusinessMedia.created_at.desc()).limit(limit).offset(offset)
    return list((await db.execute(stmt)).scalars().all())


async def create_media(
    db: AsyncSession,
    *,
    dto: GBPMediaCreateRequestDTO,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> GoogleBusinessMedia:
    org_id = tenant_context.organization.id
    validated_source = await validate_external_url(dto.source_url, require_https=True)
    loc, conn, mapping = await _load_gbp_location_for_tenant(
        db,
        gbp_location_id=dto.gbp_location_id,
        tenant_context=tenant_context,
        permission=Permission.POSTS_PUBLISH.value,
    )

    silo_key: str | None = None
    if dto.stage_to_silo:
        try:
            await ensure_bucket_exists()
            silo_key = f"gbp/{org_id}/{loc.id}/{uuid.uuid4()}.meta.json"
            await put_and_get_object(
                silo_key,
                f'{{"sourceUrl": "{validated_source}"}}'.encode("utf-8"),
                content_type="application/json",
            )
        except Exception as exc:
            logger.debug(f"Optional Silo staging skipped: {type(exc).__name__}")

    gbp_adapter = _resolve_gbp_adapter(adapter)
    v4_path = loc.google_v4_location_path or loc.google_location_name
    payload = {
        "mediaFormat": dto.media_format,
        "locationAssociation": {"category": dto.category},
        "sourceUrl": validated_source,
    }
    res = await _run_with_token_refresh_retry(
        db,
        organization_id=org_id,
        connection=conn,
        adapter=gbp_adapter,
        fn=lambda tok: gbp_adapter.create_location_media(
            access_token=tok,
            v4_location_path=v4_path,
            payload=payload,
            is_verified=loc.is_verified and not loc.is_suspended,
        ),
    )

    media_row = GoogleBusinessMedia(
        id=uuid.uuid4(),
        organization_id=org_id,
        gbp_location_id=loc.id,
        google_media_name=res.get("name"),
        media_format=dto.media_format,
        category=dto.category,
        source_url=validated_source,
        silo_object_key=silo_key,
        google_url=res.get("googleUrl"),
        thumbnail_url=res.get("thumbnailUrl"),
        status=GBPMediaStatus.UPLOADED.value,
        created_by_user_id=tenant_context.user.id,
        raw_payload=res,
    )
    db.add(media_row)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=mapping.business_id if mapping else None,
        actor_user_id=tenant_context.user.id,
        action="gbp:media_uploaded",
        resource_type="google_business_media",
        resource_id=str(media_row.id),
        payload={"category": dto.category, "google_media_name": res.get("name")},
    )
    await db.commit()
    await db.refresh(media_row)
    return media_row


async def configure_pubsub_notifications(
    db: AsyncSession,
    *,
    dto: GBPNotificationConfigRequestDTO,
    tenant_context: TenantContext,
    adapter: GoogleBusinessProfileAdapter | None = None,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    conn = await int_services.get_connection(
        db, dto.connection_id, tenant_context, permission=Permission.WEBHOOKS_MANAGE.value
    )
    acct = (
        await db.execute(
            select(GoogleBusinessAccount)
            .where(
                GoogleBusinessAccount.connection_id == conn.id,
                GoogleBusinessAccount.organization_id == org_id,
            )
            .order_by(GoogleBusinessAccount.created_at.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if acct is None:
        raise ValidationException(
            "Discover Google Business Profile accounts before configuring Pub/Sub notifications."
        )

    gbp_adapter = _resolve_gbp_adapter(adapter)
    res = await _run_with_token_refresh_retry(
        db,
        organization_id=org_id,
        connection=conn,
        adapter=gbp_adapter,
        fn=lambda tok: gbp_adapter.configure_notifications(
            access_token=tok,
            account_name=acct.google_account_name,
            pubsub_topic=dto.pubsub_topic,
            notification_types=dto.notification_types,
        ),
    )

    from app.modules.integrations.models import WebhookRoutingIndex, WebhookSubscription

    provider = await int_services.resolve_provider(db, ProviderKey.GOOGLE_BUSINESS_PROFILE.value)
    sub_id = uuid.uuid4()
    push_endpoint = (
        os.environ.get("PUBLIC_WEBHOOK_BASE_URL", "https://api.example.com").rstrip("/")
        + "/api/v1/integrations/webhooks/google_business_profile"
    )
    sub = WebhookSubscription(
        id=sub_id,
        organization_id=org_id,
        provider_id=provider.id,
        connection_id=conn.id,
        external_subscription_id=dto.pubsub_topic,
        webhook_url=push_endpoint,
        signing_secret_encrypted=None,
        subscribed_events=list(dto.notification_types),
        status="ACTIVE",
    )
    db.add(sub)
    for route_key in (dto.pubsub_topic, acct.google_account_name):
        exists_idx = (
            await db.execute(
                select(WebhookRoutingIndex).where(
                    WebhookRoutingIndex.provider_key == provider.provider_key,
                    WebhookRoutingIndex.route_key == route_key,
                )
            )
        ).scalar_one_or_none()
        if exists_idx is None:
            db.add(
                WebhookRoutingIndex(
                    id=uuid.uuid4(),
                    provider_key=provider.provider_key,
                    route_key=route_key,
                    organization_id=org_id,
                    connection_id=conn.id,
                )
            )
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="gbp:notifications_configured",
        resource_type="webhook_subscription",
        resource_id=str(sub_id),
        payload={"pubsub_topic": dto.pubsub_topic, "events": dto.notification_types},
    )
    await db.commit()

    return {
        "connection_id": conn.id,
        "google_account_name": acct.google_account_name,
        "pubsub_topic": res.get("pubsubTopic", dto.pubsub_topic),
        "notification_types": res.get("notificationTypes", dto.notification_types),
        "pubsub_service_account_required": GOOGLE_PUBSUB_SERVICE_ACCOUNT,
        "configured_at": datetime.now(timezone.utc),
    }


async def handle_gbp_webhook_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    """Applies verified GBP Pub/Sub event side-effects inside tenant RLS session."""
    if connection_id is None:
        return
    decoded = payload.get("decoded") if isinstance(payload.get("decoded"), dict) else payload
    loc_ref = str(decoded.get("location") or "")
    loc: GoogleBusinessLocation | None = None
    if loc_ref:
        loc_short = "locations/" + loc_ref.split("/")[-1]
        loc = (
            await db.execute(
                select(GoogleBusinessLocation).where(
                    GoogleBusinessLocation.organization_id == organization_id,
                    GoogleBusinessLocation.connection_id == connection_id,
                    GoogleBusinessLocation.google_location_name == loc_short,
                )
            )
        ).scalar_one_or_none()

    norm_type = event_type.upper()
    if norm_type == "DUPLICATE_LOCATION" and loc is not None:
        loc.is_duplicate = True
        loc.verification_status = GBPVerificationStatus.DUPLICATE.value
        loc.voice_of_merchant_state = GBPVoiceOfMerchantState.DUPLICATE.value
    elif (
        norm_type in ("NEW_REVIEW", "UPDATED_REVIEW")
        and loc is not None
        and isinstance(decoded.get("review"), dict)
    ):
        rev_row = await upsert_gbp_review(
            db, organization_id=organization_id, gbp_location=loc, raw_review=decoded["review"]
        )
        from app.modules.inbox.normalizer import project_gbp_review

        await project_gbp_review(db, review=rev_row, location=loc)

    create_gbp_sync_log(
        db,
        organization_id=organization_id,
        connection_id=connection_id,
        gbp_location_id=loc.id if loc else None,
        sync_type=GBPSyncType.WEBHOOK_EVENT.value,
        status_val="SUCCEEDED",
        items_updated=1 if loc else 0,
        details={"event_type": norm_type, "location_ref": loc_ref},
    )
    await db.flush()


async def list_sync_logs(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    connection_id: uuid.UUID | None = None,
    gbp_location_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[GoogleBusinessSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    stmt = select(GoogleBusinessSyncLog).where(GoogleBusinessSyncLog.organization_id == org_id)
    if connection_id is not None:
        await int_services.get_connection(
            db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_VIEW.value
        )
        stmt = stmt.where(GoogleBusinessSyncLog.connection_id == connection_id)
    if gbp_location_id is not None:
        await _load_gbp_location_for_tenant(
            db, gbp_location_id=gbp_location_id, tenant_context=tenant_context
        )
        stmt = stmt.where(GoogleBusinessSyncLog.gbp_location_id == gbp_location_id)
    stmt = stmt.order_by(GoogleBusinessSyncLog.created_at.desc()).limit(limit)
    return list((await db.execute(stmt)).scalars().all())
