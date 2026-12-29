"""
LinkedIn Professional & Organization Domain Service Layer.
Coordinates RBAC, Agency/Branch Isolation, Prompt 15 Entitlements, Encrypted Token Vault,
OIDC Member + Organization ACL Discovery, Multi-Format Publishing (/rest/posts),
Manual Comment Moderation (zero auto-reply), Analytics Sync, and Celery Scheduling.
"""

from __future__ import annotations

import os
import re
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
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.business.services import authorize_business_access
from app.modules.integrations import services as int_services
from app.modules.integrations.linkedin.adapter import LinkedInAdapter
from app.modules.integrations.linkedin.client import (
    LinkedInProviderException,
    compute_linkedin_webhook_challenge_response,
)
from app.modules.integrations.linkedin.models import (
    LinkedInAnalyticsSnapshot,
    LinkedInBusinessMapping,
    LinkedInComment,
    LinkedInCommentModerationStatus,
    LinkedInMemberProfile,
    LinkedInOrganization,
    LinkedInPost,
    LinkedInPostWorkflowStatus,
    LinkedInSyncLog,
    LinkedInTargetType,
)
from app.modules.integrations.linkedin.schemas import (
    LinkedInAnalyticsSyncRequestDTO,
    LinkedInCommentsSyncRequestDTO,
    LinkedInMappingCreateRequestDTO,
    LinkedInMediaPresignRequestDTO,
    LinkedInPostCreateRequestDTO,
    LinkedInPostUpdateRequestDTO,
    LinkedInSyncRequestDTO,
)
from app.modules.integrations.linkedin.validators import (
    validate_linkedin_post_payload,
    validate_media_item_specs,
    validate_member_analytics_eligibility,
    validate_organization_publish_eligibility,
)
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

logger = get_logger("socionai.integrations.linkedin.service")

SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def _json_safe(value: Any) -> Any:
    """Recursively converts datetime/UUID values to JSON-serializable primitives."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


# ── Internal Helpers: Entitlements, Vault & Adapter Resolution ────────────────


async def _enforce_optional_linkedin_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    reserve: bool = False,
) -> None:
    """Evaluates Prompt 15 feature flags & usage caps gracefully when configured on plan."""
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
                    metadata_payload={"event": "linkedin_operation"},
                )
            )
            await db.flush()


def _get_linkedin_adapter() -> LinkedInAdapter:
    settings = get_settings()
    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    return LinkedInAdapter(sandbox_mode=is_sandbox)


async def _get_linkedin_connections(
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
            IntegrationProvider.provider_key == ProviderKey.LINKEDIN.value,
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
    Uses LinkedIn partner refresh_token when available and nearing expiry;
    flags REAUTHORIZATION_REQUIRED if expired without a refresh grant.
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
    if bundle.token_expires_at is not None and bundle.token_expires_at <= now + timedelta(days=5):
        if bundle.refresh_token:
            try:
                adapter = _get_linkedin_adapter()
                provider = await int_services.resolve_provider(db, ProviderKey.LINKEDIN.value)
                oauth_cfg = await int_services._resolve_oauth_config(db, provider.id)
                cid, csec = int_services._resolve_oauth_client_pair(oauth_cfg)
                refreshed = await adapter.refresh_token(
                    provider_key=provider.provider_key,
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
                    refresh_token=refreshed.refresh_token,
                    token_type=refreshed.token_type,
                    expires_in_seconds=refreshed.expires_in_seconds,
                    refresh_expires_in_seconds=refreshed.refresh_expires_in_seconds,
                )
                return refreshed.access_token, scopes
            except Exception as exc:
                if bundle.token_expires_at <= now:
                    connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
                    await db.flush()
                    raise LinkedInProviderException(
                        f"LinkedIn token refresh failed and access token expired: {exc}",
                        code="LINKEDIN_REAUTH_REQUIRED",
                        status_code=401,
                    ) from exc
        elif bundle.token_expires_at <= now:
            connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            await db.flush()
            raise LinkedInProviderException(
                "LinkedIn 60-day access token expired and no partner refresh token was granted; member reauthorization required.",
                code="LINKEDIN_REAUTH_REQUIRED",
                status_code=401,
            )
    return bundle.access_token, scopes


def _record_sync_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    sync_type: str,
    sync_status: str,
    items_processed: int,
    rate_limit_remaining: int | None = None,
    details: dict[str, Any] | None = None,
    sanitized_error: str | None = None,
) -> LinkedInSyncLog:
    row = LinkedInSyncLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        sync_type=sync_type,
        status=sync_status,
        items_processed=items_processed,
        rate_limit_remaining=rate_limit_remaining,
        details_json=details or {},
        sanitized_error=sanitized_error,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(row)
    return row


# ── Status Summary ────────────────────────────────────────────────────────────


async def get_linkedin_status(
    db: AsyncSession,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    settings = get_settings()

    conns = await _get_linkedin_connections(db, organization_id=org_id)
    members_cnt = (
        await db.execute(
            select(func.count())
            .select_from(LinkedInMemberProfile)
            .where(LinkedInMemberProfile.organization_id == org_id)
        )
    ).scalar() or 0
    orgs_cnt = (
        await db.execute(
            select(func.count())
            .select_from(LinkedInOrganization)
            .where(LinkedInOrganization.organization_id == org_id)
        )
    ).scalar() or 0
    maps_cnt = (
        await db.execute(
            select(func.count())
            .select_from(LinkedInBusinessMapping)
            .where(
                LinkedInBusinessMapping.organization_id == org_id,
                LinkedInBusinessMapping.is_active.is_(True),
            )
        )
    ).scalar() or 0
    posts_cnt = (
        await db.execute(
            select(func.count())
            .select_from(LinkedInPost)
            .where(LinkedInPost.organization_id == org_id)
        )
    ).scalar() or 0
    comments_cnt = (
        await db.execute(
            select(func.count())
            .select_from(LinkedInComment)
            .where(LinkedInComment.organization_id == org_id)
        )
    ).scalar() or 0
    analytics_cnt = (
        await db.execute(
            select(func.count())
            .select_from(LinkedInAnalyticsSnapshot)
            .where(LinkedInAnalyticsSnapshot.organization_id == org_id)
        )
    ).scalar() or 0

    return {
        "connected": len(conns) > 0,
        "connections_count": len(conns),
        "member_profiles_count": members_cnt,
        "organizations_count": orgs_cnt,
        "active_mappings_count": maps_cnt,
        "posts_count": posts_cnt,
        "comments_count": comments_cnt,
        "analytics_snapshots_count": analytics_cnt,
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
        "api_version": settings.LINKEDIN_API_VERSION,
        "default_sync_interval_seconds": 900,
        "app_review_notice": (
            "Company Page management, moderation, and analytics require LinkedIn Community "
            "Management API approval (Development -> Standard Tier). Member OIDC & Share on LinkedIn "
            "are self-serve; native API post scheduling & InMail remain unsupported."
        ),
    }


# ── Discovery: Member Profiles & Organization Pages ───────────────────────────


async def discover_linkedin_assets_for_org(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)

    org_id = tenant_context.organization.id
    conn_pairs = await _get_linkedin_connections(
        db, organization_id=org_id, connection_id=connection_id
    )
    if not conn_pairs:
        raise ResourceNotFoundException(
            "LinkedInIntegrationConnection", str(connection_id or "active")
        )

    adapter = _get_linkedin_adapter()
    now = datetime.now(timezone.utc)
    members_upserted: list[LinkedInMemberProfile] = []
    orgs_upserted: list[LinkedInOrganization] = []

    for conn, provider in conn_pairs:
        access_token, scopes = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn
        )
        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=org_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            connection_id=conn.id,
            max_requests_per_window=60,
            window_seconds=60,
        )
        try:
            raw_members, raw_orgs = await adapter.discover_linkedin_assets(
                access_token=access_token, scopes=scopes
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
        except LinkedInProviderException as exc:
            await record_rate_limit_outcome(
                db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
            )
            _record_sync_log(
                db,
                organization_id=org_id,
                connection_id=conn.id,
                sync_type="ASSETS_DISCOVERY",
                sync_status="FAILED",
                items_processed=0,
                sanitized_error=exc.message,
            )
            await db.commit()
            raise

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

        for m in raw_members:
            p_urn = m["person_urn"]
            ext = existing_ext.get(p_urn)
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=p_urn,
                    provider_user_id=p_urn,
                    account_name=m["full_name"],
                    display_name=m["full_name"],
                    account_type="LINKEDIN_MEMBER",
                    profile_image_url=m.get("profile_image_url"),
                    granted_scopes=scopes,
                    available_capabilities=["profile.openid_read", "posts.create"],
                    provider_metadata={"sub": m["member_sub"]},
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
                existing_ext[p_urn] = ext

            member_row = (
                await db.execute(
                    select(LinkedInMemberProfile).where(
                        LinkedInMemberProfile.connection_id == conn.id,
                        LinkedInMemberProfile.person_urn == p_urn,
                    )
                )
            ).scalar_one_or_none()
            if member_row is None:
                member_row = LinkedInMemberProfile(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    person_urn=p_urn,
                    member_sub=m["member_sub"],
                    full_name=m["full_name"],
                )
                db.add(member_row)

            member_row.external_account_id = ext.id
            member_row.full_name = m["full_name"]
            member_row.headline = m.get("headline")
            member_row.vanity_name = m.get("vanity_name")
            member_row.email = m.get("email")
            member_row.profile_image_url = m.get("profile_image_url")
            member_row.granted_scopes_json = list(m.get("granted_scopes") or scopes)
            member_row.can_publish_member_posts = bool(m.get("can_publish_member_posts"))
            member_row.can_read_member_analytics = bool(m.get("can_read_member_analytics"))
            member_row.last_discovered_at = now
            member_row.raw_metadata = m
            await db.flush()
            members_upserted.append(member_row)

        for o in raw_orgs:
            org_urn = o["organization_urn"]
            ext = existing_ext.get(org_urn)
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=org_urn,
                    account_name=o["localized_name"],
                    display_name=o["localized_name"],
                    account_type="LINKEDIN_ORGANIZATION",
                    profile_image_url=o.get("logo_url"),
                    granted_scopes=scopes,
                    available_capabilities=[
                        "locations.read",
                        "posts.create",
                        "engagement.comments.read",
                        "engagement.comments.moderate",
                        "analytics.read",
                    ],
                    provider_metadata={"acl_roles": o.get("acl_roles", [])},
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
                existing_ext[org_urn] = ext

            org_row = (
                await db.execute(
                    select(LinkedInOrganization).where(
                        LinkedInOrganization.connection_id == conn.id,
                        LinkedInOrganization.organization_urn == org_urn,
                    )
                )
            ).scalar_one_or_none()
            if org_row is None:
                org_row = LinkedInOrganization(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    organization_urn=org_urn,
                    linkedin_org_id=o["linkedin_org_id"],
                    localized_name=o["localized_name"],
                )
                db.add(org_row)

            org_row.external_account_id = ext.id
            org_row.localized_name = o["localized_name"]
            org_row.vanity_name = o.get("vanity_name")
            org_row.website_url = o.get("website_url")
            org_row.logo_url = o.get("logo_url")
            org_row.acl_roles_json = list(o.get("acl_roles") or [])
            org_row.acl_state = str(o.get("acl_state") or "APPROVED")
            org_row.can_publish_org_posts = bool(o.get("can_publish_org_posts"))
            org_row.can_moderate_org_comments = bool(o.get("can_moderate_org_comments"))
            org_row.can_read_org_analytics = bool(o.get("can_read_org_analytics"))
            org_row.followers_count = o.get("followers_count")
            org_row.api_tier = str(o.get("api_tier") or "DEVELOPMENT")
            org_row.last_discovered_at = now
            org_row.raw_metadata = o
            await db.flush()
            orgs_upserted.append(org_row)

            # Register WebhookRoutingIndex for Organization Social Action Notifications
            route = (
                await db.execute(
                    select(WebhookRoutingIndex).where(
                        WebhookRoutingIndex.provider_key == ProviderKey.LINKEDIN.value,
                        WebhookRoutingIndex.route_key == org_urn,
                    )
                )
            ).scalar_one_or_none()
            if route is None:
                db.add(
                    WebhookRoutingIndex(
                        id=uuid.uuid4(),
                        provider_key=ProviderKey.LINKEDIN.value,
                        route_key=org_urn,
                        organization_id=org_id,
                        connection_id=conn.id,
                    )
                )

        _record_sync_log(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            sync_type="ASSETS_DISCOVERY",
            sync_status="SUCCEEDED",
            items_processed=len(raw_members) + len(raw_orgs),
            details={"members": len(raw_members), "organizations": len(raw_orgs)},
        )

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="linkedin:assets_discovered",
        resource_type="linkedin_discovery",
        payload={
            "member_profiles_count": len(members_upserted),
            "organizations_count": len(orgs_upserted),
        },
    )
    await db.commit()
    return {"member_profiles": members_upserted, "organizations": orgs_upserted}


async def list_member_profiles(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[LinkedInMemberProfile]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(LinkedInMemberProfile)
        .where(LinkedInMemberProfile.organization_id == tenant_context.organization.id)
        .order_by(LinkedInMemberProfile.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(LinkedInMemberProfile.connection_id == connection_id)
    return list((await db.execute(stmt)).scalars().all())


async def list_linkedin_organizations(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[LinkedInOrganization]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(LinkedInOrganization)
        .where(LinkedInOrganization.organization_id == tenant_context.organization.id)
        .order_by(LinkedInOrganization.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(LinkedInOrganization.connection_id == connection_id)
    return list((await db.execute(stmt)).scalars().all())


# ── Business & Branch Mappings ────────────────────────────────────────────────


async def create_linkedin_mapping(
    db: AsyncSession,
    dto: LinkedInMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> LinkedInBusinessMapping:
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )

    org_row: LinkedInOrganization | None = None
    member_row: LinkedInMemberProfile | None = None
    ext_id: uuid.UUID | None = None

    if dto.target_type == LinkedInTargetType.ORGANIZATION.value:
        if not dto.linkedin_organization_db_id:
            raise ValidationException(
                "linkedin_organization_db_id is required for ORGANIZATION mapping."
            )
        org_row = (
            await db.execute(
                select(LinkedInOrganization).where(
                    LinkedInOrganization.id == dto.linkedin_organization_db_id,
                    LinkedInOrganization.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not org_row:
            raise ResourceNotFoundException(
                "LinkedInOrganization", str(dto.linkedin_organization_db_id)
            )
        ext_id = org_row.external_account_id
    else:
        if not dto.linkedin_member_profile_db_id:
            raise ValidationException(
                "linkedin_member_profile_db_id is required for MEMBER mapping."
            )
        member_row = (
            await db.execute(
                select(LinkedInMemberProfile).where(
                    LinkedInMemberProfile.id == dto.linkedin_member_profile_db_id,
                    LinkedInMemberProfile.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not member_row:
            raise ResourceNotFoundException(
                "LinkedInMemberProfile", str(dto.linkedin_member_profile_db_id)
            )
        ext_id = member_row.external_account_id

    dup_stmt = select(LinkedInBusinessMapping).where(
        LinkedInBusinessMapping.organization_id == org_id,
        LinkedInBusinessMapping.business_id == dto.business_id,
        LinkedInBusinessMapping.location_id == dto.location_id,
        LinkedInBusinessMapping.target_type == dto.target_type,
        LinkedInBusinessMapping.is_active.is_(True),
    )
    if org_row is not None:
        dup_stmt = dup_stmt.where(LinkedInBusinessMapping.linkedin_organization_db_id == org_row.id)
    else:
        dup_stmt = dup_stmt.where(
            LinkedInBusinessMapping.linkedin_member_profile_db_id == member_row.id
        )
    if (await db.execute(dup_stmt)).scalar_one_or_none() is not None:
        raise ConflictException(
            "This LinkedIn entity is already actively mapped to the target Business/Branch."
        )

    integration_map_id: uuid.UUID | None = None
    if ext_id is not None:
        ext_acc = (
            await db.execute(
                select(ExternalAccount).where(
                    ExternalAccount.id == ext_id, ExternalAccount.organization_id == org_id
                )
            )
        ).scalar_one_or_none()
        if ext_acc is not None:
            ext_map = (
                await db.execute(
                    select(BusinessIntegrationMapping).where(
                        BusinessIntegrationMapping.organization_id == org_id,
                        BusinessIntegrationMapping.external_account_id == ext_id,
                        BusinessIntegrationMapping.business_id == dto.business_id,
                        BusinessIntegrationMapping.location_id == dto.location_id,
                        BusinessIntegrationMapping.is_active.is_(True),
                    )
                )
            ).scalar_one_or_none()
            if ext_map is None:
                ext_map = BusinessIntegrationMapping(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    business_id=dto.business_id,
                    location_id=dto.location_id,
                    connection_id=ext_acc.connection_id,
                    external_account_id=ext_acc.id,
                    is_active=True,
                )
                db.add(ext_map)
                await db.flush()
            integration_map_id = ext_map.id

    mapping = LinkedInBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        target_type=dto.target_type,
        linkedin_organization_db_id=org_row.id if org_row else None,
        linkedin_member_profile_db_id=member_row.id if member_row else None,
        integration_mapping_id=integration_map_id,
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
        action="linkedin:mapping_created",
        resource_type="linkedin_business_mapping",
        resource_id=str(mapping.id),
        payload={"target_type": dto.target_type},
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


async def list_linkedin_mappings(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
) -> list[LinkedInBusinessMapping]:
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
        select(LinkedInBusinessMapping)
        .where(
            LinkedInBusinessMapping.organization_id == tenant_context.organization.id,
            LinkedInBusinessMapping.is_active.is_(True),
        )
        .order_by(LinkedInBusinessMapping.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(LinkedInBusinessMapping.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


async def delete_linkedin_mapping(
    db: AsyncSession,
    mapping_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    mapping = (
        await db.execute(
            select(LinkedInBusinessMapping).where(
                LinkedInBusinessMapping.id == mapping_id,
                LinkedInBusinessMapping.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not mapping:
        raise ResourceNotFoundException("LinkedInBusinessMapping", str(mapping_id))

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
                    BusinessIntegrationMapping.organization_id == tenant_context.organization.id,
                )
            )
        ).scalar_one_or_none()
        if ext_map is not None:
            ext_map.is_active = False
    await db.commit()
    return {"mapping_id": str(mapping.id), "is_active": False}


# ── Presigned Media Staging (S3 Direct Upload) ────────────────────────────────


def presign_linkedin_media_upload(
    dto: LinkedInMediaPresignRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    validate_media_item_specs(
        {
            "mime_type": dto.mime_type,
            "file_size_bytes": dto.file_size_bytes,
            "media_kind": dto.media_kind,
        },
        expected_kind=dto.media_kind,
    )
    safe_name = SAFE_FILENAME_RE.sub("_", dto.filename).strip("._") or "asset"
    object_key = f"orgs/{tenant_context.organization.id}/linkedin/media/{uuid.uuid4()}-{safe_name}"
    return {
        "object_key": object_key,
        "upload_url": build_presigned_media_url(object_key, expires_in_seconds=900, method="PUT"),
        "public_url": build_presigned_media_url(object_key, expires_in_seconds=3600, method="GET"),
        "expires_in_seconds": 900,
    }


# ── Post Authoring, Celery Scheduling & /rest/posts Publishing ────────────────


async def _resolve_post_target(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    target_type: str,
    li_org_id: uuid.UUID | None,
    li_member_id: uuid.UUID | None,
) -> tuple[
    str,
    uuid.UUID | None,
    uuid.UUID | None,
    LinkedInOrganization | None,
    LinkedInMemberProfile | None,
]:
    if target_type == LinkedInTargetType.ORGANIZATION.value:
        if not li_org_id:
            raise ValidationException(
                "linkedin_organization_db_id is required for ORGANIZATION posts."
            )
        li_org = (
            await db.execute(
                select(LinkedInOrganization).where(
                    LinkedInOrganization.id == li_org_id,
                    LinkedInOrganization.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not li_org:
            raise ResourceNotFoundException("LinkedInOrganization", str(li_org_id))
        validate_organization_publish_eligibility(
            acl_roles=li_org.acl_roles_json,
            acl_state=li_org.acl_state,
            can_publish_flag=li_org.can_publish_org_posts,
        )
        return li_org.organization_urn, li_org.id, None, li_org, None

    if not li_member_id:
        raise ValidationException("linkedin_member_profile_db_id is required for MEMBER posts.")
    member = (
        await db.execute(
            select(LinkedInMemberProfile).where(
                LinkedInMemberProfile.id == li_member_id,
                LinkedInMemberProfile.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not member:
        raise ResourceNotFoundException("LinkedInMemberProfile", str(li_member_id))
    if not member.can_publish_member_posts:
        raise ValidationException(
            "LinkedIn Member Profile lacks 'w_member_social' sharing permission."
        )
    return member.person_urn, None, member.id, None, member


async def _execute_post_publish(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    post: LinkedInPost,
) -> LinkedInPost:
    conn_id: uuid.UUID | None = None
    acl_roles: list[str] = []
    acl_state = "APPROVED"
    can_publish_org = True

    if post.linkedin_organization_db_id:
        li_org = (
            await db.execute(
                select(LinkedInOrganization).where(
                    LinkedInOrganization.id == post.linkedin_organization_db_id,
                    LinkedInOrganization.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not li_org:
            raise ResourceNotFoundException(
                "LinkedInOrganization", str(post.linkedin_organization_db_id)
            )
        conn_id = li_org.connection_id
        acl_roles = list(li_org.acl_roles_json or [])
        acl_state = li_org.acl_state
        can_publish_org = li_org.can_publish_org_posts
    elif post.linkedin_member_profile_db_id:
        member = (
            await db.execute(
                select(LinkedInMemberProfile).where(
                    LinkedInMemberProfile.id == post.linkedin_member_profile_db_id,
                    LinkedInMemberProfile.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not member:
            raise ResourceNotFoundException(
                "LinkedInMemberProfile", str(post.linkedin_member_profile_db_id)
            )
        conn_id = member.connection_id

    conn_pairs = await _get_linkedin_connections(
        db, organization_id=organization_id, connection_id=conn_id
    )
    if not conn_pairs:
        post.workflow_status = LinkedInPostWorkflowStatus.FAILED.value
        post.error_code = "CONNECTION_UNAVAILABLE"
        post.sanitized_error = "No active LinkedIn connection available for publishing."
        return post

    conn, provider = conn_pairs[0]
    access_token, _ = await _get_valid_connection_token(
        db, organization_id=organization_id, connection=conn
    )
    adapter = _get_linkedin_adapter()

    post.workflow_status = LinkedInPostWorkflowStatus.PUBLISHING.value
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=organization_id,
        provider_id=provider.id,
        provider_key=provider.provider_key,
        connection_id=conn.id,
        max_requests_per_window=40,
        window_seconds=60,
    )
    try:
        res = await adapter.publish_post(
            access_token=access_token,
            target_type=post.target_type,
            author_urn=post.author_urn,
            content_format=post.content_format,
            commentary=post.commentary,
            visibility=post.visibility,
            article_url=post.article_url,
            article_title=post.article_title,
            article_description=post.article_description,
            media_items=list(post.media_items_json or []),
            poll_options=dict(post.poll_options_json or {}),
            acl_roles=acl_roles,
            acl_state=acl_state,
            can_publish_org=can_publish_org,
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
        post.external_post_urn = res.get("post_urn")
        post.permalink = res.get("permalink")
        post.uploaded_asset_urns_json = list(res.get("uploaded_asset_urns") or [])
        post.workflow_status = LinkedInPostWorkflowStatus.PUBLISHED.value
        post.published_at = datetime.now(timezone.utc)
        post.error_code = None
        post.sanitized_error = None
    except LinkedInProviderException as exc:
        await record_rate_limit_outcome(
            db, rl_state, success=False, retry_after_seconds=exc.retry_after_seconds
        )
        post.retry_count += 1
        post.error_code = exc.code
        post.sanitized_error = exc.message
        post.workflow_status = LinkedInPostWorkflowStatus.FAILED.value
    return post


async def create_linkedin_post(
    db: AsyncSession,
    dto: LinkedInPostCreateRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> LinkedInPost:
    org_id = tenant_context.organization.id
    req_perm = Permission.POSTS_PUBLISH.value if dto.publish_now else Permission.POSTS_PUBLISH.value
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=req_perm,
    )

    if idempotency_key:
        existing_idem = (
            await db.execute(
                select(LinkedInPost).where(
                    LinkedInPost.organization_id == org_id,
                    LinkedInPost.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing_idem is not None:
            return existing_idem

    media_dicts = [m.model_dump() for m in dto.media_items]
    poll_dict = dto.poll_options.model_dump() if dto.poll_options else {}
    validate_linkedin_post_payload(
        target_type=dto.target_type,
        content_format=dto.content_format,
        commentary=dto.commentary,
        visibility=dto.visibility,
        article_url=dto.article_url,
        media_items=media_dicts,
        poll_options=poll_dict,
        use_native_scheduling=dto.use_native_linkedin_scheduling,
    )

    author_urn, li_org_db_id, li_member_db_id, _, _ = await _resolve_post_target(
        db,
        org_id=org_id,
        target_type=dto.target_type,
        li_org_id=dto.linkedin_organization_db_id,
        li_member_id=dto.linkedin_member_profile_db_id,
    )

    await _enforce_optional_linkedin_entitlement(
        db, organization_id=org_id, feature_key="social.linkedin.publish"
    )
    await _enforce_optional_linkedin_entitlement(
        db,
        organization_id=org_id,
        feature_key="social.post.monthly",
        units=1,
        reserve=dto.publish_now,
    )

    initial_status = LinkedInPostWorkflowStatus.DRAFT.value
    if dto.scheduled_for is not None and not dto.publish_now:
        initial_status = LinkedInPostWorkflowStatus.SCHEDULED.value
    elif dto.submit_for_approval:
        initial_status = LinkedInPostWorkflowStatus.PENDING_APPROVAL.value

    post = LinkedInPost(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        target_type=dto.target_type,
        author_urn=author_urn,
        linkedin_organization_db_id=li_org_db_id,
        linkedin_member_profile_db_id=li_member_db_id,
        content_format=dto.content_format,
        commentary=dto.commentary,
        visibility=dto.visibility,
        article_url=dto.article_url,
        article_title=dto.article_title,
        article_description=dto.article_description,
        media_items_json=media_dicts,
        poll_options_json=poll_dict,
        workflow_status=initial_status,
        scheduled_for=dto.scheduled_for,
        idempotency_key=idempotency_key,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(post)
    await db.flush()

    if dto.publish_now:
        await _execute_post_publish(db, organization_id=org_id, post=post)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="linkedin:post_created",
        resource_type="linkedin_post",
        resource_id=str(post.id),
        payload={
            "target_type": dto.target_type,
            "content_format": dto.content_format,
            "workflow_status": post.workflow_status,
        },
    )
    await db.commit()
    await db.refresh(post)
    return post


async def list_linkedin_posts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
    workflow_status: str | None = None,
    limit: int = 50,
) -> list[LinkedInPost]:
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
        select(LinkedInPost)
        .where(LinkedInPost.organization_id == tenant_context.organization.id)
        .order_by(LinkedInPost.created_at.desc())
        .limit(limit)
    )
    if business_id is not None:
        stmt = stmt.where(LinkedInPost.business_id == business_id)
    if workflow_status:
        stmt = stmt.where(LinkedInPost.workflow_status == workflow_status)
    return list((await db.execute(stmt)).scalars().all())


async def update_linkedin_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    dto: LinkedInPostUpdateRequestDTO,
    tenant_context: TenantContext,
) -> LinkedInPost:
    post = (
        await db.execute(
            select(LinkedInPost).where(
                LinkedInPost.id == post_id,
                LinkedInPost.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not post:
        raise ResourceNotFoundException("LinkedInPost", str(post_id))
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status == LinkedInPostWorkflowStatus.PUBLISHED.value:
        raise ValidationException("Published LinkedIn posts cannot be mutated through draft edit.")

    if dto.commentary is not None:
        post.commentary = dto.commentary
    if dto.article_url is not None:
        post.article_url = dto.article_url
    if dto.article_title is not None:
        post.article_title = dto.article_title
    if dto.article_description is not None:
        post.article_description = dto.article_description
    if dto.media_items is not None:
        post.media_items_json = [m.model_dump() for m in dto.media_items]
    if dto.poll_options is not None:
        post.poll_options_json = dto.poll_options.model_dump()
    if dto.scheduled_for is not None:
        post.scheduled_for = dto.scheduled_for
        post.workflow_status = LinkedInPostWorkflowStatus.SCHEDULED.value

    validate_linkedin_post_payload(
        target_type=post.target_type,
        content_format=post.content_format,
        commentary=post.commentary,
        visibility=post.visibility,
        article_url=post.article_url,
        media_items=list(post.media_items_json or []),
        poll_options=dict(post.poll_options_json or {}),
    )
    await db.commit()
    await db.refresh(post)
    return post


async def schedule_linkedin_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    scheduled_for: datetime,
    tenant_context: TenantContext,
) -> LinkedInPost:
    post = (
        await db.execute(
            select(LinkedInPost).where(
                LinkedInPost.id == post_id,
                LinkedInPost.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not post:
        raise ResourceNotFoundException("LinkedInPost", str(post_id))
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status == LinkedInPostWorkflowStatus.PUBLISHED.value:
        raise ValidationException("Published LinkedIn post cannot be rescheduled.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="linkedin",
        entity_id=post.id,
        explicit_status=post.workflow_status,
        actor_user_id=tenant_context.user.id,
        operation_name="linkedin_schedule_post",
    )
    post.scheduled_for = scheduled_for
    post.workflow_status = LinkedInPostWorkflowStatus.SCHEDULED.value
    post.approved_by_user_id = tenant_context.user.id
    post.approved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(post)
    return post


async def publish_linkedin_post_now(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> LinkedInPost:
    post = (
        await db.execute(
            select(LinkedInPost).where(
                LinkedInPost.id == post_id,
                LinkedInPost.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not post:
        raise ResourceNotFoundException("LinkedInPost", str(post_id))
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status == LinkedInPostWorkflowStatus.PUBLISHED.value:
        return post
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="linkedin",
        entity_id=post.id,
        explicit_status=post.workflow_status,
        actor_user_id=tenant_context.user.id,
        operation_name="linkedin_publish_post_now",
    )
    await _enforce_optional_linkedin_entitlement(
        db,
        organization_id=tenant_context.organization.id,
        feature_key="social.post.monthly",
        units=1,
        reserve=True,
    )
    post.approved_by_user_id = tenant_context.user.id
    post.approved_at = datetime.now(timezone.utc)
    await _execute_post_publish(db, organization_id=tenant_context.organization.id, post=post)
    await db.commit()
    await db.refresh(post)
    return post


async def delete_linkedin_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    post = (
        await db.execute(
            select(LinkedInPost).where(
                LinkedInPost.id == post_id,
                LinkedInPost.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not post:
        raise ResourceNotFoundException("LinkedInPost", str(post_id))
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.external_post_urn:
        conn_id = None
        if post.linkedin_organization_db_id:
            li_org = (
                await db.execute(
                    select(LinkedInOrganization).where(
                        LinkedInOrganization.id == post.linkedin_organization_db_id,
                        LinkedInOrganization.organization_id == tenant_context.organization.id,
                    )
                )
            ).scalar_one_or_none()
            conn_id = li_org.connection_id if li_org else None
        conns = await _get_linkedin_connections(
            db, organization_id=tenant_context.organization.id, connection_id=conn_id
        )
        if conns:
            token, _ = await _get_valid_connection_token(
                db, organization_id=tenant_context.organization.id, connection=conns[0][0]
            )
            await _get_linkedin_adapter().delete_post(
                access_token=token, post_urn=post.external_post_urn
            )

    post.workflow_status = LinkedInPostWorkflowStatus.CANCELLED.value
    await db.commit()
    return {"post_id": str(post.id), "workflow_status": post.workflow_status}


async def dispatch_due_scheduled_posts(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    posts = list(
        (
            await db.execute(
                select(LinkedInPost).where(
                    LinkedInPost.organization_id == organization_id,
                    LinkedInPost.workflow_status == LinkedInPostWorkflowStatus.SCHEDULED.value,
                    LinkedInPost.scheduled_for.is_not(None),
                    LinkedInPost.scheduled_for <= now,
                )
            )
        )
        .scalars()
        .all()
    )
    published_count = 0
    failed_count = 0
    for post in posts:
        from app.core.exceptions import ConflictException
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        try:
            await enforce_channel_publish_gate(
                db,
                organization_id=organization_id,
                business_id=post.business_id,
                location_id=post.location_id,
                provider_key="linkedin",
                entity_id=post.id,
                explicit_status=post.workflow_status,
                operation_name="linkedin_scheduled_worker_dispatch",
            )
        except ConflictException:
            post.workflow_status = LinkedInPostWorkflowStatus.PENDING_APPROVAL.value
            continue
        await _execute_post_publish(db, organization_id=organization_id, post=post)
        if post.workflow_status == LinkedInPostWorkflowStatus.PUBLISHED.value:
            published_count += 1
        else:
            failed_count += 1
    await db.commit()
    return {
        "dispatched": len(posts),
        "published": published_count,
        "failed": failed_count,
    }


# ── Comments & Manual Moderation ──────────────────────────────────────────────


async def sync_linkedin_comments(
    db: AsyncSession,
    dto: LinkedInCommentsSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[LinkedInComment]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    org_id = tenant_context.organization.id
    adapter = _get_linkedin_adapter()

    org_stmt = select(LinkedInOrganization).where(LinkedInOrganization.organization_id == org_id)
    if dto.linkedin_organization_db_id is not None:
        org_stmt = org_stmt.where(LinkedInOrganization.id == dto.linkedin_organization_db_id)
    orgs = list((await db.execute(org_stmt)).scalars().all())
    if not orgs:
        return []

    synced_rows: list[LinkedInComment] = []
    for li_org in orgs:
        conns = await _get_linkedin_connections(
            db, organization_id=org_id, connection_id=li_org.connection_id
        )
        if not conns:
            continue
        token, _ = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conns[0][0]
        )
        posts_stmt = select(LinkedInPost).where(
            LinkedInPost.organization_id == org_id,
            LinkedInPost.linkedin_organization_db_id == li_org.id,
            LinkedInPost.external_post_urn.is_not(None),
        )
        if dto.target_post_urn:
            posts_stmt = posts_stmt.where(LinkedInPost.external_post_urn == dto.target_post_urn)
        org_posts = list((await db.execute(posts_stmt)).scalars().all())
        target_urns: list[tuple[str, uuid.UUID | None]] = [
            (str(p.external_post_urn), p.id) for p in org_posts if p.external_post_urn
        ]
        if dto.target_post_urn and not target_urns:
            target_urns = [(dto.target_post_urn, None)]

        for post_urn, post_db_id in target_urns:
            res = await adapter.fetch_comments_and_reactions(
                access_token=token, target_post_urn=post_urn
            )
            reactions = res.get("reactions_summary") or {}
            for item in res.get("comments") or []:
                ext_urn = item["external_comment_urn"]
                existing = (
                    await db.execute(
                        select(LinkedInComment).where(
                            LinkedInComment.organization_id == org_id,
                            LinkedInComment.external_comment_urn == ext_urn,
                        )
                    )
                ).scalar_one_or_none()
                if existing is None:
                    existing = LinkedInComment(
                        id=uuid.uuid4(),
                        organization_id=org_id,
                        linkedin_organization_db_id=li_org.id,
                        linkedin_post_db_id=post_db_id,
                        target_post_urn=post_urn,
                        external_comment_urn=ext_urn,
                        author_name=item["author_name"],
                    )
                    db.add(existing)
                existing.parent_comment_urn = item.get("parent_comment_urn")
                existing.actor_urn = item.get("actor_urn")
                existing.author_name = item["author_name"]
                existing.message_text = item["message_text"]
                existing.likes_count = int(item.get("likes_count") or 0)
                existing.reactions_summary_json = reactions
                existing.comment_created_at = item.get("comment_created_at") or datetime.now(
                    timezone.utc
                )
                existing.raw_payload = _json_safe(item.get("raw_payload") or item)
                synced_rows.append(existing)

        _record_sync_log(
            db,
            organization_id=org_id,
            connection_id=conns[0][0].id,
            sync_type="COMMENTS_SYNC",
            sync_status="SUCCEEDED",
            items_processed=len(synced_rows),
            details={"organization_urn": li_org.organization_urn},
        )
    await db.flush()
    from app.modules.inbox.normalizer import project_linkedin_comment

    for li_cmt in synced_rows:
        await project_linkedin_comment(db, comment=li_cmt)
    await db.commit()
    for row in synced_rows:
        await db.refresh(row)
    return synced_rows


async def list_linkedin_comments(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    linkedin_organization_db_id: uuid.UUID | None = None,
    limit: int = 100,
) -> list[LinkedInComment]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    stmt = (
        select(LinkedInComment)
        .where(
            LinkedInComment.organization_id == tenant_context.organization.id,
            LinkedInComment.moderation_status != LinkedInCommentModerationStatus.DELETED.value,
        )
        .order_by(LinkedInComment.comment_created_at.desc())
        .limit(limit)
    )
    if linkedin_organization_db_id is not None:
        stmt = stmt.where(
            LinkedInComment.linkedin_organization_db_id == linkedin_organization_db_id
        )
    return list((await db.execute(stmt)).scalars().all())


async def reply_to_linkedin_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    reply_text: str,
    tenant_context: TenantContext,
) -> LinkedInComment:
    """Executes explicit human operator comment reply (never automated AI auto-replies)."""
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)
    org_id = tenant_context.organization.id
    comment = (
        await db.execute(
            select(LinkedInComment).where(
                LinkedInComment.id == comment_id,
                LinkedInComment.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not comment:
        raise ResourceNotFoundException("LinkedInComment", str(comment_id))

    li_org = (
        await db.execute(
            select(LinkedInOrganization).where(
                LinkedInOrganization.id == comment.linkedin_organization_db_id,
                LinkedInOrganization.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not li_org:
        raise ResourceNotFoundException(
            "LinkedInOrganization", str(comment.linkedin_organization_db_id)
        )
    if not li_org.can_moderate_org_comments:
        raise ValidationException(
            f"Organization '{li_org.localized_name}' lacks ADMINISTRATOR/CONTENT_ADMIN moderation rights."
        )

    conns = await _get_linkedin_connections(
        db, organization_id=org_id, connection_id=li_org.connection_id
    )
    if not conns:
        raise ResourceNotFoundException("LinkedInIntegrationConnection", str(li_org.connection_id))
    token, _ = await _get_valid_connection_token(db, organization_id=org_id, connection=conns[0][0])

    await _get_linkedin_adapter().reply_to_comment(
        access_token=token,
        target_urn=comment.target_post_urn,
        actor_urn=li_org.organization_urn,
        reply_text=reply_text,
    )
    comment.moderation_status = LinkedInCommentModerationStatus.REPLIED.value
    comment.replied_text = reply_text
    comment.replied_at = datetime.now(timezone.utc)
    comment.replied_by_user_id = tenant_context.user.id
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="linkedin:comment_replied",
        resource_type="linkedin_comment",
        resource_id=str(comment.id),
        payload={"organization_urn": li_org.organization_urn},
    )
    await db.commit()
    await db.refresh(comment)
    return comment


async def delete_linkedin_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)
    org_id = tenant_context.organization.id
    comment = (
        await db.execute(
            select(LinkedInComment).where(
                LinkedInComment.id == comment_id,
                LinkedInComment.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not comment:
        raise ResourceNotFoundException("LinkedInComment", str(comment_id))

    li_org = (
        await db.execute(
            select(LinkedInOrganization).where(
                LinkedInOrganization.id == comment.linkedin_organization_db_id,
                LinkedInOrganization.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if li_org:
        conns = await _get_linkedin_connections(
            db, organization_id=org_id, connection_id=li_org.connection_id
        )
        if conns:
            token, _ = await _get_valid_connection_token(
                db, organization_id=org_id, connection=conns[0][0]
            )
            comment_id_part = comment.external_comment_urn.rsplit(",", 1)[-1].rstrip(")")
            await _get_linkedin_adapter().delete_comment(
                access_token=token,
                target_post_urn=comment.target_post_urn,
                comment_id=comment_id_part,
                actor_urn=li_org.organization_urn,
            )

    comment.moderation_status = LinkedInCommentModerationStatus.DELETED.value
    await db.commit()
    return {"comment_id": str(comment.id), "moderation_status": comment.moderation_status}


# ── Organization & Scoped Member Analytics ────────────────────────────────────


async def sync_linkedin_analytics(
    db: AsyncSession,
    dto: LinkedInAnalyticsSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[LinkedInAnalyticsSnapshot]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    await _enforce_optional_linkedin_entitlement(
        db, organization_id=org_id, feature_key="social.analytics.read"
    )
    adapter = _get_linkedin_adapter()
    snapshots: list[LinkedInAnalyticsSnapshot] = []

    if dto.include_member_post_analytics or dto.linkedin_member_profile_db_id:
        m_stmt = select(LinkedInMemberProfile).where(
            LinkedInMemberProfile.organization_id == org_id
        )
        if dto.linkedin_member_profile_db_id:
            m_stmt = m_stmt.where(LinkedInMemberProfile.id == dto.linkedin_member_profile_db_id)
        members = list((await db.execute(m_stmt)).scalars().all())
        for m in members:
            validate_member_analytics_eligibility(m.granted_scopes_json)
            conns = await _get_linkedin_connections(
                db, organization_id=org_id, connection_id=m.connection_id
            )
            if not conns:
                continue
            token, _ = await _get_valid_connection_token(
                db, organization_id=org_id, connection=conns[0][0]
            )
            metric = await adapter.fetch_member_post_analytics(
                access_token=token,
                person_urn=m.person_urn,
                granted_scopes=m.granted_scopes_json,
            )
            snap = LinkedInAnalyticsSnapshot(
                id=uuid.uuid4(),
                organization_id=org_id,
                target_type=LinkedInTargetType.MEMBER.value,
                linkedin_member_profile_db_id=m.id,
                target_urn=m.person_urn,
                metric_scope=metric["metric_scope"],
                period_type=metric["period_type"],
                period_start=metric["period_start"],
                period_end=metric["period_end"],
                impressions=metric["impressions"],
                unique_impressions=metric["unique_impressions"],
                clicks=metric["clicks"],
                likes=metric["likes"],
                comments_count=metric["comments_count"],
                shares=metric["shares"],
                engagement_rate=metric["engagement_rate"],
                demographics_json=_json_safe(metric.get("demographics") or {}),
                raw_metrics=_json_safe(metric),
            )
            db.add(snap)
            snapshots.append(snap)

    org_stmt = select(LinkedInOrganization).where(LinkedInOrganization.organization_id == org_id)
    if dto.linkedin_organization_db_id:
        org_stmt = org_stmt.where(LinkedInOrganization.id == dto.linkedin_organization_db_id)
    orgs = list((await db.execute(org_stmt)).scalars().all())

    for li_org in orgs:
        if not li_org.can_read_org_analytics:
            continue
        conns = await _get_linkedin_connections(
            db, organization_id=org_id, connection_id=li_org.connection_id
        )
        if not conns:
            continue
        token, _ = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conns[0][0]
        )
        rows = await adapter.fetch_organization_analytics(
            access_token=token, organization_urn=li_org.organization_urn
        )
        for item in rows:
            snap = LinkedInAnalyticsSnapshot(
                id=uuid.uuid4(),
                organization_id=org_id,
                target_type=LinkedInTargetType.ORGANIZATION.value,
                linkedin_organization_db_id=li_org.id,
                target_urn=li_org.organization_urn,
                metric_scope=item["metric_scope"],
                period_type=item["period_type"],
                period_start=item["period_start"],
                period_end=item["period_end"],
                impressions=item["impressions"],
                unique_impressions=item["unique_impressions"],
                clicks=item["clicks"],
                likes=item["likes"],
                comments_count=item["comments_count"],
                shares=item["shares"],
                engagement_rate=item["engagement_rate"],
                followers_total=item["followers_total"],
                followers_gained=item["followers_gained"],
                page_views=item["page_views"],
                unique_visitors=item["unique_visitors"],
                demographics_json=_json_safe(item.get("demographics") or {}),
                raw_metrics=_json_safe(item.get("raw_metrics") or item),
            )
            db.add(snap)
            snapshots.append(snap)
        li_org.last_synced_at = datetime.now(timezone.utc)

        _record_sync_log(
            db,
            organization_id=org_id,
            connection_id=conns[0][0].id,
            sync_type="ANALYTICS_SYNC",
            sync_status="SUCCEEDED",
            items_processed=len(rows),
            details={"organization_urn": li_org.organization_urn},
        )

    await db.commit()
    for snap in snapshots:
        await db.refresh(snap)
    return snapshots


async def list_analytics_snapshots(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    target_urn: str | None = None,
    metric_scope: str | None = None,
    limit: int = 100,
) -> list[LinkedInAnalyticsSnapshot]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    stmt = (
        select(LinkedInAnalyticsSnapshot)
        .where(LinkedInAnalyticsSnapshot.organization_id == tenant_context.organization.id)
        .order_by(LinkedInAnalyticsSnapshot.captured_at.desc())
        .limit(limit)
    )
    if target_urn:
        stmt = stmt.where(LinkedInAnalyticsSnapshot.target_urn == target_urn)
    if metric_scope:
        stmt = stmt.where(LinkedInAnalyticsSnapshot.metric_scope == metric_scope)
    return list((await db.execute(stmt)).scalars().all())


async def run_linkedin_sync(
    db: AsyncSession,
    dto: LinkedInSyncRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    assets = await discover_linkedin_assets_for_org(
        db, tenant_context, connection_id=dto.connection_id
    )
    comments: list[LinkedInComment] = []
    snapshots: list[LinkedInAnalyticsSnapshot] = []
    if dto.include_comments and tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        comments = await sync_linkedin_comments(
            db, LinkedInCommentsSyncRequestDTO(), tenant_context
        )
    if dto.include_analytics and tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        snapshots = await sync_linkedin_analytics(
            db, LinkedInAnalyticsSyncRequestDTO(), tenant_context
        )
    return {
        "member_profiles": len(assets["member_profiles"]),
        "organizations": len(assets["organizations"]),
        "comments_synced": len(comments),
        "analytics_synced": len(snapshots),
    }


async def list_linkedin_sync_logs(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    limit: int = 50,
) -> list[LinkedInSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(LinkedInSyncLog)
        .where(LinkedInSyncLog.organization_id == tenant_context.organization.id)
        .order_by(LinkedInSyncLog.started_at.desc())
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())


# ── Webhook Challenge Validation (challengeCode + X-LI-Signature) ─────────────


def resolve_linkedin_webhook_challenge(challenge_code: str) -> dict[str, str]:
    settings = get_settings()
    secret = os.environ.get("LINKEDIN_WEBHOOK_SECRET") or os.environ.get("LINKEDIN_CLIENT_SECRET")
    if not secret and settings.ENABLE_SANDBOX_MODE:
        secret = "mock_webhook_signing_secret"
    if not challenge_code or not secret:
        raise BasePlatformException(
            message="LinkedIn webhook validation challengeCode or signing secret missing.",
            code="LINKEDIN_WEBHOOK_CHALLENGE_INVALID",
            status_code=403,
        )
    return {
        "challengeCode": challenge_code,
        "challengeResponse": compute_linkedin_webhook_challenge_response(challenge_code, secret),
    }
