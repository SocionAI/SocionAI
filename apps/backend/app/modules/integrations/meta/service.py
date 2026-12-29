"""
Meta (Facebook & Instagram) Domain Service Layer.
Coordinates RBAC, Agency/Branch Isolation, Prompt 15 Entitlements, Encrypted Token Vault
(long-lived user token + AES-256-GCM vaulted Page Access Tokens), Page/IG Discovery & Eligibility,
Social Publishing (single & cross-platform, 3-step IG containers, idempotency & retries),
Manual Comment Moderation (zero auto-reply), Insights (v22+/v27 'views'), and Audit Logging.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.business.services import authorize_business_access
from app.modules.integrations import services as int_services
from app.modules.integrations.meta.adapter import MetaChannelAdapter
from app.modules.integrations.meta.client import MetaProviderException
from app.modules.integrations.meta.models import (
    MetaAuthFlowType,
    MetaBusinessMapping,
    MetaCommentReplyStatus,
    MetaContainerStatus,
    MetaFacebookPage,
    MetaInsightSnapshot,
    MetaInstagramAccount,
    MetaPostWorkflowStatus,
    MetaSocialComment,
    MetaSocialPost,
    MetaSocialPostTarget,
    MetaSyncLog,
    MetaSyncType,
    MetaTargetPlatform,
)
from app.modules.integrations.meta.schemas import (
    MetaCommentReplyRequestDTO,
    MetaCommentsSyncRequestDTO,
    MetaInsightsSyncRequestDTO,
    MetaMappingCreateRequestDTO,
    MetaSocialPostCreateRequestDTO,
    MetaSocialPostUpdateRequestDTO,
)
from app.modules.integrations.meta.validators import (
    ensure_ig_caption_edit_allowed,
    validate_destination_constraints,
    validate_instagram_account_eligibility,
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
    classify_provider_error,
    compute_backoff_seconds,
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService

logger = get_logger("socionai.integrations.meta.service")

META_CANONICAL_KEYS = (ProviderKey.FACEBOOK.value, ProviderKey.INSTAGRAM.value)


# ── Internal Helpers: Entitlements, Vault & Adapter Resolution ────────────────


async def _enforce_optional_meta_entitlement(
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
                    metadata_payload={"event": "meta_social_operation"},
                )
            )
            await db.flush()


def _get_meta_adapter() -> MetaChannelAdapter:
    settings = get_settings()
    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    return MetaChannelAdapter(sandbox_mode=is_sandbox)


async def _get_valid_connection_token(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    provider_key: str,
) -> str:
    """Retrieves encrypted user token and proactively extends ~60d Meta tokens near expiry."""
    vault = TokenVaultService()
    bundle = await vault.retrieve_credentials(
        db, organization_id=organization_id, connection_id=connection.id
    )
    now = datetime.now(timezone.utc)
    if (
        bundle.token_expires_at is not None
        and bundle.token_expires_at <= now + timedelta(days=5)
        and (bundle.refresh_token or bundle.access_token)
    ):
        try:
            adapter = _get_meta_adapter()
            provider = await int_services.resolve_provider(db, provider_key)
            oauth_cfg = await int_services._resolve_oauth_config(db, provider.id)
            cid, csec = int_services._resolve_oauth_client_pair(oauth_cfg)
            refreshed = await adapter.refresh_token(
                provider_key=provider.provider_key,
                token_url=oauth_cfg.token_url,
                refresh_token=bundle.refresh_token or bundle.access_token,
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
            return refreshed.access_token
        except Exception as exc:
            logger.warning(f"Meta proactive token extension skipped: {type(exc).__name__}")
    return bundle.access_token


def _encrypt_page_token(
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    page_id: str,
    plain_token: str,
) -> tuple[str, str]:
    vault = TokenVaultService()
    aad = f"org:{organization_id}|conn:{connection_id}|page:{page_id}".encode("utf-8")
    return vault.encrypt_secret(plain_token, aad=aad)


def _decrypt_page_token(page: MetaFacebookPage) -> str | None:
    if not page.page_access_token_encrypted:
        return None
    vault = TokenVaultService()
    aad = f"org:{page.organization_id}|conn:{page.connection_id}|page:{page.page_id}".encode(
        "utf-8"
    )
    plain, _ = vault.decrypt_secret(page.page_access_token_encrypted, aad=aad)
    return plain


def _record_sync_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None,
    sync_type: str,
    sync_status: str,
    items_processed: int,
    details: dict[str, Any] | None = None,
    sanitized_error: str | None = None,
) -> MetaSyncLog:
    row = MetaSyncLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        sync_type=sync_type,
        status=sync_status,
        items_processed=items_processed,
        details_json=details or {},
        sanitized_error=sanitized_error,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(row)
    return row


async def _get_meta_connections(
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
            IntegrationProvider.provider_key.in_(META_CANONICAL_KEYS),
        )
        .order_by(IntegrationConnection.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(IntegrationConnection.id == connection_id)
    return list((await db.execute(stmt)).all())


# ── Status & Capability Summary ───────────────────────────────────────────────


async def get_meta_status(
    db: AsyncSession,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    settings = get_settings()

    conns = await _get_meta_connections(db, organization_id=org_id)
    pages_cnt = (
        await db.execute(
            select(func.count())
            .select_from(MetaFacebookPage)
            .where(MetaFacebookPage.organization_id == org_id)
        )
    ).scalar() or 0
    ig_cnt = (
        await db.execute(
            select(func.count())
            .select_from(MetaInstagramAccount)
            .where(MetaInstagramAccount.organization_id == org_id)
        )
    ).scalar() or 0
    maps_cnt = (
        await db.execute(
            select(func.count())
            .select_from(MetaBusinessMapping)
            .where(
                MetaBusinessMapping.organization_id == org_id,
                MetaBusinessMapping.is_active.is_(True),
            )
        )
    ).scalar() or 0
    posts_cnt = (
        await db.execute(
            select(func.count())
            .select_from(MetaSocialPost)
            .where(MetaSocialPost.organization_id == org_id)
        )
    ).scalar() or 0
    comments_cnt = (
        await db.execute(
            select(func.count())
            .select_from(MetaSocialComment)
            .where(MetaSocialComment.organization_id == org_id)
        )
    ).scalar() or 0
    ins_cnt = (
        await db.execute(
            select(func.count())
            .select_from(MetaInsightSnapshot)
            .where(MetaInsightSnapshot.organization_id == org_id)
        )
    ).scalar() or 0

    return {
        "connected": len(conns) > 0,
        "connections_count": len(conns),
        "facebook_pages_count": pages_cnt,
        "instagram_accounts_count": ig_cnt,
        "active_mappings_count": maps_cnt,
        "posts_count": posts_cnt,
        "comments_count": comments_cnt,
        "insight_snapshots_count": ins_cnt,
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
        "graph_api_version": settings.META_GRAPH_API_VERSION,
        "app_review_notice": (
            "Live multi-tenant SaaS operations require Meta App Review, Business Verification, "
            "and Advanced Access for pages_manage_posts, pages_read_engagement, "
            "instagram_content_publish, instagram_manage_comments, and instagram_manage_insights."
        ),
    }


# ── Discovery: Facebook Pages & Instagram Professional Accounts ───────────────


async def discover_meta_assets_for_org(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)

    org_id = tenant_context.organization.id
    conn_pairs = await _get_meta_connections(
        db, organization_id=org_id, connection_id=connection_id
    )
    if not conn_pairs:
        raise ResourceNotFoundException("MetaIntegrationConnection", str(connection_id or "active"))

    adapter = _get_meta_adapter()
    now = datetime.now(timezone.utc)
    pages_upserted: list[MetaFacebookPage] = []
    ig_upserted: list[MetaInstagramAccount] = []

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
        user_token = await _get_valid_connection_token(
            db,
            organization_id=org_id,
            connection=conn,
            provider_key=provider.provider_key,
        )
        raw_pages, raw_igs = await adapter.discover_meta_assets(
            provider_key=provider.provider_key,
            access_token=user_token,
            scopes=scope_rows,
        )

        # Upsert ExternalAccounts via redacted records & map Meta domain entities cleanly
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
        page_db_by_pid: dict[str, MetaFacebookPage] = {}

        for p in raw_pages:
            pid = p["page_id"]
            ext = existing_ext.get(pid)
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=pid,
                    account_name=p["page_name"],
                    display_name=p["page_name"],
                    account_type="FACEBOOK_PAGE",
                    profile_image_url=p.get("profile_image_url"),
                    granted_scopes=scope_rows,
                    available_capabilities=["posts.create", "comments.moderate", "analytics.read"],
                    provider_metadata={
                        "category": p.get("category"),
                        "tasks": p.get("tasks", []),
                        "has_linked_instagram": p.get("has_linked_instagram", False),
                    },
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
                existing_ext[pid] = ext

            page_row = (
                await db.execute(
                    select(MetaFacebookPage).where(
                        MetaFacebookPage.connection_id == conn.id,
                        MetaFacebookPage.page_id == pid,
                    )
                )
            ).scalar_one_or_none()
            if page_row is None:
                page_row = MetaFacebookPage(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    page_id=pid,
                    page_name=p["page_name"],
                )
                db.add(page_row)

            tasks_list = list(p.get("tasks") or [])
            page_row.external_account_id = ext.id
            page_row.page_name = p["page_name"]
            page_row.category = p.get("category")
            page_row.about = p.get("about")
            page_row.website = p.get("website")
            page_row.tasks_json = tasks_list
            page_row.has_create_content_task = (
                "CREATE_CONTENT" in tasks_list or "MANAGE" in tasks_list
            )
            page_row.has_manage_task = "MANAGE" in tasks_list
            page_row.has_moderate_task = "MODERATE" in tasks_list or "MANAGE" in tasks_list
            page_row.has_linked_instagram = bool(p.get("has_linked_instagram"))
            page_row.linked_ig_user_id = p.get("linked_ig_user_id")
            page_row.profile_image_url = p.get("profile_image_url")
            page_row.followers_count = p.get("followers_count")
            page_row.last_discovered_at = now

            plain_page_token = p.get("page_access_token")
            if plain_page_token:
                enc_pt, pt_ver = _encrypt_page_token(
                    organization_id=org_id,
                    connection_id=conn.id,
                    page_id=pid,
                    plain_token=str(plain_page_token),
                )
                page_row.page_access_token_encrypted = enc_pt
                page_row.token_key_version = pt_ver

            await db.flush()
            page_db_by_pid[pid] = page_row
            pages_upserted.append(page_row)

            # Ensure WebhookRoutingIndex route for Page ID
            route = (
                await db.execute(
                    select(WebhookRoutingIndex).where(
                        WebhookRoutingIndex.provider_key == provider.provider_key,
                        WebhookRoutingIndex.route_key == pid,
                    )
                )
            ).scalar_one_or_none()
            if route is None:
                db.add(
                    WebhookRoutingIndex(
                        id=uuid.uuid4(),
                        provider_key=provider.provider_key,
                        route_key=pid,
                        organization_id=org_id,
                        connection_id=conn.id,
                    )
                )

        for ig in raw_igs:
            validate_instagram_account_eligibility(ig["account_type"])
            ig_uid = ig["ig_user_id"]
            ext = existing_ext.get(ig_uid)
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=ig_uid,
                    account_name=ig["username"],
                    display_name=ig.get("name") or ig["username"],
                    account_type=f"INSTAGRAM_{ig['account_type']}",
                    profile_image_url=ig.get("profile_image_url"),
                    granted_scopes=scope_rows,
                    available_capabilities=["posts.create", "comments.moderate", "analytics.read"],
                    provider_metadata={
                        "username": ig["username"],
                        "account_type": ig["account_type"],
                        "auth_flow_type": ig["auth_flow_type"],
                    },
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
                existing_ext[ig_uid] = ext

            ig_row = (
                await db.execute(
                    select(MetaInstagramAccount).where(
                        MetaInstagramAccount.connection_id == conn.id,
                        MetaInstagramAccount.ig_user_id == ig_uid,
                    )
                )
            ).scalar_one_or_none()
            if ig_row is None:
                ig_row = MetaInstagramAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    ig_user_id=ig_uid,
                    username=ig["username"],
                )
                db.add(ig_row)

            linked_pid = ig.get("linked_facebook_page_id")
            linked_page_db = page_db_by_pid.get(linked_pid) if linked_pid else None
            ig_row.external_account_id = ext.id
            ig_row.linked_facebook_page_db_id = linked_page_db.id if linked_page_db else None
            ig_row.username = ig["username"]
            ig_row.name = ig.get("name")
            ig_row.account_type = ig["account_type"]
            ig_row.auth_flow_type = ig.get("auth_flow_type", MetaAuthFlowType.FACEBOOK_LOGIN.value)
            ig_row.linked_facebook_page_id = linked_pid
            ig_row.profile_image_url = ig.get("profile_image_url")
            ig_row.biography = ig.get("biography")
            ig_row.followers_count = int(ig.get("followers_count") or 0)
            ig_row.follows_count = int(ig.get("follows_count") or 0)
            ig_row.media_count = int(ig.get("media_count") or 0)
            ig_row.daily_publish_quota_total = int(ig.get("daily_publish_quota_total") or 50)
            ig_row.daily_publish_quota_used = int(ig.get("daily_publish_quota_used") or 0)
            ig_row.last_discovered_at = now
            await db.flush()
            ig_upserted.append(ig_row)

            # Ensure WebhookRoutingIndex route for IG user ID
            ig_route = (
                await db.execute(
                    select(WebhookRoutingIndex).where(
                        WebhookRoutingIndex.provider_key == provider.provider_key,
                        WebhookRoutingIndex.route_key == ig_uid,
                    )
                )
            ).scalar_one_or_none()
            if ig_route is None:
                db.add(
                    WebhookRoutingIndex(
                        id=uuid.uuid4(),
                        provider_key=provider.provider_key,
                        route_key=ig_uid,
                        organization_id=org_id,
                        connection_id=conn.id,
                    )
                )

        _record_sync_log(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            sync_type=MetaSyncType.PAGES_DISCOVERY.value,
            sync_status="SUCCEEDED",
            items_processed=len(raw_pages) + len(raw_igs),
            details={"pages": len(raw_pages), "instagram_accounts": len(raw_igs)},
        )

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="meta:assets_discovered",
        resource_type="meta_discovery",
        payload={"pages_count": len(pages_upserted), "instagram_count": len(ig_upserted)},
    )
    await db.commit()
    return {
        "facebook_pages": pages_upserted,
        "instagram_accounts": ig_upserted,
    }


async def list_facebook_pages(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[MetaFacebookPage]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(MetaFacebookPage)
        .where(MetaFacebookPage.organization_id == tenant_context.organization.id)
        .order_by(MetaFacebookPage.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(MetaFacebookPage.connection_id == connection_id)
    return list((await db.execute(stmt)).scalars().all())


async def list_instagram_accounts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[MetaInstagramAccount]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(MetaInstagramAccount)
        .where(MetaInstagramAccount.organization_id == tenant_context.organization.id)
        .order_by(MetaInstagramAccount.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(MetaInstagramAccount.connection_id == connection_id)
    return list((await db.execute(stmt)).scalars().all())


# ── Business & Branch Mappings ────────────────────────────────────────────────


async def create_meta_mapping(
    db: AsyncSession,
    dto: MetaMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> MetaBusinessMapping:
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )

    page_row: MetaFacebookPage | None = None
    ig_row: MetaInstagramAccount | None = None
    ext_id: uuid.UUID | None = None
    target_key: str

    if dto.platform == MetaTargetPlatform.FACEBOOK_PAGE.value:
        if not dto.facebook_page_db_id:
            raise ValidationException("facebook_page_db_id is required for FACEBOOK_PAGE mapping.")
        page_row = (
            await db.execute(
                select(MetaFacebookPage).where(
                    MetaFacebookPage.id == dto.facebook_page_db_id,
                    MetaFacebookPage.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not page_row:
            raise ResourceNotFoundException("MetaFacebookPage", str(dto.facebook_page_db_id))
        ext_id = page_row.external_account_id
        target_key = f"fb:{page_row.id}"
    else:
        if not dto.instagram_account_db_id:
            raise ValidationException("instagram_account_db_id is required for INSTAGRAM mapping.")
        ig_row = (
            await db.execute(
                select(MetaInstagramAccount).where(
                    MetaInstagramAccount.id == dto.instagram_account_db_id,
                    MetaInstagramAccount.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not ig_row:
            raise ResourceNotFoundException(
                "MetaInstagramAccount", str(dto.instagram_account_db_id)
            )
        validate_instagram_account_eligibility(ig_row.account_type)
        ext_id = ig_row.external_account_id
        target_key = f"ig:{ig_row.id}"

    fingerprint = f"{target_key}:biz:{dto.business_id}:loc:{dto.location_id or 'root'}"
    existing = (
        await db.execute(
            select(MetaBusinessMapping).where(
                MetaBusinessMapping.organization_id == org_id,
                MetaBusinessMapping.mapping_fingerprint == fingerprint,
            )
        )
    ).scalar_one_or_none()
    if existing and existing.is_active:
        raise ConflictException(
            "This Meta account is already mapped to the specified Business/Branch."
        )

    # Mirror into Prompt 17 BusinessIntegrationMapping if ExternalAccount exists
    integration_map_id: uuid.UUID | None = None
    if ext_id is not None:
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
            ext_acc = (
                await db.execute(
                    select(ExternalAccount).where(
                        ExternalAccount.id == ext_id, ExternalAccount.organization_id == org_id
                    )
                )
            ).scalar_one_or_none()
            if ext_acc is not None:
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
        if ext_map is not None:
            integration_map_id = ext_map.id

    if existing is not None:
        existing.is_active = True
        existing.integration_mapping_id = integration_map_id
        mapping = existing
    else:
        mapping = MetaBusinessMapping(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=dto.business_id,
            location_id=dto.location_id,
            platform=dto.platform,
            facebook_page_db_id=page_row.id if page_row else None,
            instagram_account_db_id=ig_row.id if ig_row else None,
            external_account_id=ext_id,
            integration_mapping_id=integration_map_id,
            mapping_fingerprint=fingerprint,
            is_active=True,
            created_by_user_id=tenant_context.user.id,
        )
        db.add(mapping)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="meta:mapping_created",
        resource_type="meta_business_mapping",
        resource_id=str(mapping.id),
        payload={
            "platform": dto.platform,
            "location_id": str(dto.location_id) if dto.location_id else None,
        },
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


async def list_meta_mappings(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
) -> list[MetaBusinessMapping]:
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
        select(MetaBusinessMapping)
        .where(
            MetaBusinessMapping.organization_id == tenant_context.organization.id,
            MetaBusinessMapping.is_active.is_(True),
        )
        .order_by(MetaBusinessMapping.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(MetaBusinessMapping.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


async def delete_meta_mapping(
    db: AsyncSession,
    mapping_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    mapping = (
        await db.execute(
            select(MetaBusinessMapping).where(
                MetaBusinessMapping.id == mapping_id,
                MetaBusinessMapping.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not mapping:
        raise ResourceNotFoundException("MetaBusinessMapping", str(mapping_id))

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
        if ext_map:
            ext_map.is_active = False

    int_services._record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        business_id=mapping.business_id,
        actor_user_id=tenant_context.user.id,
        action="meta:mapping_deleted",
        resource_type="meta_business_mapping",
        resource_id=str(mapping.id),
    )
    await db.commit()
    return {"id": str(mapping.id), "is_active": False}


# ── Social Publishing Engine (Single & Cross-Platform) ────────────────────────


async def _load_post_with_targets(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    post_id: uuid.UUID,
) -> MetaSocialPost:
    post = (
        await db.execute(
            select(MetaSocialPost)
            .options(selectinload(MetaSocialPost.targets))
            .where(
                MetaSocialPost.id == post_id,
                MetaSocialPost.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if not post:
        raise ResourceNotFoundException("MetaSocialPost", str(post_id))
    return post


async def _execute_post_target(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    post: MetaSocialPost,
    target: MetaSocialPostTarget,
) -> None:
    """Publishes a single target destination via MetaChannelAdapter and updates status cleanly."""
    if target.workflow_status == MetaPostWorkflowStatus.PUBLISHED.value:
        return

    adapter = _get_meta_adapter()
    now = datetime.now(timezone.utc)
    target.workflow_status = MetaPostWorkflowStatus.PUBLISHING.value

    if target.target_platform == MetaTargetPlatform.FACEBOOK_PAGE.value:
        page = (
            await db.execute(
                select(MetaFacebookPage).where(
                    MetaFacebookPage.id == target.facebook_page_db_id,
                    MetaFacebookPage.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not page:
            raise ResourceNotFoundException("MetaFacebookPage", str(target.facebook_page_db_id))
        if not page.has_create_content_task:
            raise ValidationException(
                f"Facebook Page '{page.page_name}' lacks CREATE_CONTENT or MANAGE task permission."
            )

        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == page.connection_id,
                    IntegrationConnection.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not conn or conn.status != ConnectionLifecycleStatus.CONNECTED.value:
            raise ValidationException("Connected Meta account is not active for publishing.")

        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=organization_id,
            provider_id=conn.provider_id,
            provider_key="facebook",
            connection_id=conn.id,
        )
        page_token = _decrypt_page_token(page) or await _get_valid_connection_token(
            db, organization_id=organization_id, connection=conn, provider_key="facebook"
        )
        try:
            res = await adapter.publish_facebook_post(
                page_id=page.page_id,
                page_token=page_token,
                media_type=target.destination_media_type,
                caption=post.caption,
                link_url=post.link_url,
                media_items=list(post.media_items_json or []),
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
            target.workflow_status = MetaPostWorkflowStatus.PUBLISHED.value
            target.external_post_id = str(res.get("id") or f"{page.page_id}_{target.id}")
            target.permalink = res.get("permalink_url")
            target.published_at = now
            target.sanitized_error = None
            target.error_code = None
            target.raw_response = res
        except Exception as exc:
            _, should_retry = classify_provider_error(
                status_code=getattr(exc, "status_code", 500),
                error_code=getattr(exc, "code", None),
                message=str(exc),
            )
            await record_rate_limit_outcome(
                db,
                rl_state,
                success=False,
                retry_after_seconds=getattr(exc, "retry_after_seconds", None),
            )
            target.workflow_status = MetaPostWorkflowStatus.FAILED.value
            target.retry_count += 1
            target.error_code = getattr(exc, "code", type(exc).__name__)
            target.sanitized_error = str(getattr(exc, "message", str(exc)))[:400]
            if should_retry:
                target.next_retry_at = now + timedelta(
                    seconds=compute_backoff_seconds(
                        target.retry_count,
                        retry_after_seconds=getattr(exc, "retry_after_seconds", None),
                    )
                )
            if isinstance(exc, MetaProviderException) and exc.code == "META_TOKEN_EXPIRED":
                conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value

    else:
        ig = (
            await db.execute(
                select(MetaInstagramAccount).where(
                    MetaInstagramAccount.id == target.instagram_account_db_id,
                    MetaInstagramAccount.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not ig:
            raise ResourceNotFoundException(
                "MetaInstagramAccount", str(target.instagram_account_db_id)
            )
        validate_instagram_account_eligibility(ig.account_type)

        if ig.daily_publish_quota_used >= ig.daily_publish_quota_total:
            target.workflow_status = MetaPostWorkflowStatus.FAILED.value
            target.error_code = "IG_PUBLISHING_QUOTA_EXCEEDED"
            target.sanitized_error = (
                f"Instagram account @{ig.username} reached daily API limit "
                f"({ig.daily_publish_quota_used}/{ig.daily_publish_quota_total})."
            )
            return

        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == ig.connection_id,
                    IntegrationConnection.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if not conn or conn.status != ConnectionLifecycleStatus.CONNECTED.value:
            raise ValidationException("Connected Meta Instagram account is not active.")

        rl_state = await check_and_consume_rate_limit(
            db,
            organization_id=organization_id,
            provider_id=conn.provider_id,
            provider_key="instagram",
            connection_id=conn.id,
        )
        access_token = await _get_valid_connection_token(
            db, organization_id=organization_id, connection=conn, provider_key="instagram"
        )
        try:
            res = await adapter.publish_instagram_post(
                ig_user_id=ig.ig_user_id,
                access_token=access_token,
                media_type=target.destination_media_type,
                caption=post.caption,
                media_items=list(post.media_items_json or []),
            )
            await record_rate_limit_outcome(db, rl_state, success=True)
            target.ig_container_id = res.get("ig_container_id")
            target.ig_child_container_ids_json = list(res.get("ig_child_container_ids") or [])
            target.ig_container_status = str(
                res.get("ig_container_status") or MetaContainerStatus.FINISHED.value
            )
            target.raw_response = res
            if res.get("pending_publish"):
                target.workflow_status = MetaPostWorkflowStatus.PUBLISHING.value
                target.next_retry_at = now + timedelta(seconds=30)
            else:
                target.workflow_status = MetaPostWorkflowStatus.PUBLISHED.value
                target.external_post_id = str(res.get("id") or f"{ig.ig_user_id}_{target.id}")
                target.permalink = res.get("permalink")
                target.published_at = now
                target.sanitized_error = None
                target.error_code = None
                ig.daily_publish_quota_used += 1
        except Exception as exc:
            _, _ = classify_provider_error(
                status_code=getattr(exc, "status_code", 500),
                error_code=getattr(exc, "code", None),
                message=str(exc),
            )
            await record_rate_limit_outcome(
                db,
                rl_state,
                success=False,
                retry_after_seconds=getattr(exc, "retry_after_seconds", None),
            )
            target.workflow_status = MetaPostWorkflowStatus.FAILED.value
            target.retry_count += 1
            target.error_code = getattr(exc, "code", type(exc).__name__)
            target.sanitized_error = str(getattr(exc, "message", str(exc)))[:400]


def _sync_parent_post_status(post: MetaSocialPost) -> None:
    """Recomputes post aggregate status cleanly from per-destination outcomes."""
    statuses = [t.workflow_status for t in post.targets]
    if not statuses:
        return
    if all(s == MetaPostWorkflowStatus.PUBLISHED.value for s in statuses):
        post.workflow_status = MetaPostWorkflowStatus.PUBLISHED.value
        post.published_at = post.published_at or datetime.now(timezone.utc)
        post.sanitized_error = None
    elif any(s == MetaPostWorkflowStatus.PUBLISHING.value for s in statuses):
        post.workflow_status = MetaPostWorkflowStatus.PUBLISHING.value
    elif any(s == MetaPostWorkflowStatus.FAILED.value for s in statuses):
        post.workflow_status = MetaPostWorkflowStatus.FAILED.value
        failed_msgs = [t.sanitized_error for t in post.targets if t.sanitized_error]
        post.sanitized_error = "; ".join(failed_msgs)[:500] if failed_msgs else "Target failure"


async def create_social_post(
    db: AsyncSession,
    dto: MetaSocialPostCreateRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> MetaSocialPost:
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )

    if idempotency_key:
        existing_idem = (
            await db.execute(
                select(MetaSocialPost)
                .options(selectinload(MetaSocialPost.targets))
                .where(
                    MetaSocialPost.organization_id == org_id,
                    MetaSocialPost.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing_idem is not None:
            return existing_idem

    # Validate each destination policy + tenant/business ownership
    seen_targets: set[str] = set()
    platforms_list: list[str] = []
    for dest in dto.destinations:
        validate_destination_constraints(dto=dto, destination=dest)
        target_sig = f"{dest.platform}:{dest.facebook_page_db_id or dest.instagram_account_db_id}"
        if target_sig in seen_targets:
            raise ValidationException("Duplicate target account in destinations list.")
        seen_targets.add(target_sig)
        if dest.platform not in platforms_list:
            platforms_list.append(dest.platform)

        if dest.platform == MetaTargetPlatform.FACEBOOK_PAGE.value:
            await _enforce_optional_meta_entitlement(
                db, organization_id=org_id, feature_key="social.facebook.publish"
            )
            page = (
                await db.execute(
                    select(MetaFacebookPage).where(
                        MetaFacebookPage.id == dest.facebook_page_db_id,
                        MetaFacebookPage.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if not page:
                raise ResourceNotFoundException("MetaFacebookPage", str(dest.facebook_page_db_id))
            if not page.has_create_content_task:
                raise ValidationException(
                    f"Facebook Page '{page.page_name}' lacks CREATE_CONTENT task permission."
                )
        else:
            await _enforce_optional_meta_entitlement(
                db, organization_id=org_id, feature_key="social.instagram.publish"
            )
            ig = (
                await db.execute(
                    select(MetaInstagramAccount).where(
                        MetaInstagramAccount.id == dest.instagram_account_db_id,
                        MetaInstagramAccount.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if not ig:
                raise ResourceNotFoundException(
                    "MetaInstagramAccount", str(dest.instagram_account_db_id)
                )
            validate_instagram_account_eligibility(ig.account_type)

    await _enforce_optional_meta_entitlement(
        db,
        organization_id=org_id,
        feature_key="social.post.monthly",
        units=len(dto.destinations),
        reserve=dto.publish_now,
    )

    initial_status = MetaPostWorkflowStatus.DRAFT.value
    if dto.scheduled_for is not None and not dto.publish_now:
        initial_status = MetaPostWorkflowStatus.SCHEDULED.value
    elif dto.submit_for_approval:
        initial_status = MetaPostWorkflowStatus.PENDING_APPROVAL.value

    post = MetaSocialPost(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        campaign_label=dto.campaign_label,
        title=dto.title,
        caption=dto.caption,
        link_url=dto.link_url,
        media_items_json=[item.model_dump() for item in dto.media_items],
        targeting_platforms_json=platforms_list,
        workflow_status=initial_status,
        scheduled_for=dto.scheduled_for,
        idempotency_key=idempotency_key,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(post)
    await db.flush()

    targets: list[MetaSocialPostTarget] = []
    for dest in dto.destinations:
        tgt = MetaSocialPostTarget(
            id=uuid.uuid4(),
            organization_id=org_id,
            social_post_id=post.id,
            target_platform=dest.platform,
            facebook_page_db_id=dest.facebook_page_db_id,
            instagram_account_db_id=dest.instagram_account_db_id,
            destination_media_type=dest.media_type,
            workflow_status=initial_status,
        )
        db.add(tgt)
        targets.append(tgt)
    await db.flush()
    post = await _load_post_with_targets(db, organization_id=org_id, post_id=post.id)

    if dto.publish_now:
        for tgt in post.targets:
            await _execute_post_target(db, organization_id=org_id, post=post, target=tgt)
        _sync_parent_post_status(post)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="meta:social_post_created",
        resource_type="meta_social_post",
        resource_id=str(post.id),
        payload={
            "platforms": platforms_list,
            "workflow_status": post.workflow_status,
            "targets_count": len(targets),
        },
    )
    await db.commit()
    return await _load_post_with_targets(db, organization_id=org_id, post_id=post.id)


async def list_social_posts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
    workflow_status: str | None = None,
    limit: int = 50,
) -> list[MetaSocialPost]:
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
        select(MetaSocialPost)
        .options(selectinload(MetaSocialPost.targets))
        .where(MetaSocialPost.organization_id == tenant_context.organization.id)
        .order_by(MetaSocialPost.created_at.desc())
        .limit(limit)
    )
    if business_id is not None:
        stmt = stmt.where(MetaSocialPost.business_id == business_id)
    if workflow_status is not None:
        stmt = stmt.where(MetaSocialPost.workflow_status == workflow_status)
    return list((await db.execute(stmt)).scalars().all())


async def get_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    post = await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post_id
    )
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_VIEW.value,
    )
    return post


async def update_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    dto: MetaSocialPostUpdateRequestDTO,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    post = await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post_id
    )
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    ensure_ig_caption_edit_allowed(post.targets, dto.caption)

    if post.workflow_status == MetaPostWorkflowStatus.CANCELLED.value:
        raise ValidationException("Cannot edit a cancelled social post.")

    if dto.title is not None:
        post.title = dto.title
    if dto.caption is not None:
        post.caption = dto.caption.strip()
    if dto.link_url is not None:
        post.link_url = dto.link_url
    if dto.media_items is not None:
        post.media_items_json = [item.model_dump() for item in dto.media_items]
    if dto.scheduled_for is not None:
        post.scheduled_for = dto.scheduled_for

    await db.commit()
    return await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post.id
    )


async def approve_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    post = await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post_id
    )
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status not in (
        MetaPostWorkflowStatus.DRAFT.value,
        MetaPostWorkflowStatus.PENDING_APPROVAL.value,
    ):
        raise ValidationException(
            f"Cannot approve post currently in '{post.workflow_status}' state."
        )
    from app.modules.approvals.gatekeeper import enforce_legacy_channel_approve_gate

    await enforce_legacy_channel_approve_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="meta",
        entity_id=post.id,
    )
    now = datetime.now(timezone.utc)
    post.workflow_status = MetaPostWorkflowStatus.APPROVED.value
    post.approved_by_user_id = tenant_context.user.id
    post.approved_at = now
    for tgt in post.targets:
        tgt.workflow_status = MetaPostWorkflowStatus.APPROVED.value

    int_services._record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        business_id=post.business_id,
        actor_user_id=tenant_context.user.id,
        action="meta:social_post_approved",
        resource_type="meta_social_post",
        resource_id=str(post.id),
    )
    await db.commit()
    return await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post.id
    )


async def schedule_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    scheduled_for: datetime,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    post = await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post_id
    )
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status in (
        MetaPostWorkflowStatus.PUBLISHED.value,
        MetaPostWorkflowStatus.CANCELLED.value,
    ):
        raise ValidationException(f"Cannot schedule post in '{post.workflow_status}' status.")

    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="meta",
        entity_id=post.id,
        explicit_status=post.workflow_status,
        actor_user_id=tenant_context.user.id,
        operation_name="meta_schedule_social_post",
    )

    sched_utc = (
        scheduled_for.replace(tzinfo=timezone.utc)
        if scheduled_for.tzinfo is None
        else scheduled_for.astimezone(timezone.utc)
    )
    post.scheduled_for = sched_utc
    post.workflow_status = MetaPostWorkflowStatus.SCHEDULED.value
    for tgt in post.targets:
        if tgt.workflow_status != MetaPostWorkflowStatus.PUBLISHED.value:
            tgt.workflow_status = MetaPostWorkflowStatus.SCHEDULED.value

    await db.commit()
    return await _load_post_with_targets(
        db, organization_id=tenant_context.organization.id, post_id=post.id
    )


async def publish_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    org_id = tenant_context.organization.id
    post = await _load_post_with_targets(db, organization_id=org_id, post_id=post_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status == MetaPostWorkflowStatus.CANCELLED.value:
        raise ValidationException("Cannot publish a cancelled social post.")

    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="meta",
        entity_id=post.id,
        explicit_status=post.workflow_status,
        actor_user_id=tenant_context.user.id,
        operation_name="meta_publish_social_post",
    )

    for tgt in post.targets:
        await _execute_post_target(db, organization_id=org_id, post=post, target=tgt)
    _sync_parent_post_status(post)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=post.business_id,
        actor_user_id=tenant_context.user.id,
        action="meta:social_post_published",
        resource_type="meta_social_post",
        resource_id=str(post.id),
        payload={"workflow_status": post.workflow_status},
    )
    await db.commit()
    return await _load_post_with_targets(db, organization_id=org_id, post_id=post.id)


async def cancel_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    org_id = tenant_context.organization.id
    post = await _load_post_with_targets(db, organization_id=org_id, post_id=post_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if post.workflow_status == MetaPostWorkflowStatus.PUBLISHED.value:
        raise ValidationException("Published social posts cannot be cancelled.")

    post.workflow_status = MetaPostWorkflowStatus.CANCELLED.value
    for tgt in post.targets:
        if tgt.workflow_status != MetaPostWorkflowStatus.PUBLISHED.value:
            tgt.workflow_status = MetaPostWorkflowStatus.CANCELLED.value

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=post.business_id,
        actor_user_id=tenant_context.user.id,
        action="meta:social_post_cancelled",
        resource_type="meta_social_post",
        resource_id=str(post.id),
    )
    await db.commit()
    return await _load_post_with_targets(db, organization_id=org_id, post_id=post.id)


async def retry_social_post(
    db: AsyncSession,
    post_id: uuid.UUID,
    tenant_context: TenantContext,
) -> MetaSocialPost:
    org_id = tenant_context.organization.id
    post = await _load_post_with_targets(db, organization_id=org_id, post_id=post_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=post.business_id,
        location_id=post.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=post.business_id,
        location_id=post.location_id,
        provider_key="meta",
        entity_id=post.id,
        explicit_status=post.workflow_status,
        actor_user_id=tenant_context.user.id,
        operation_name="meta_retry_social_post",
    )
    for tgt in post.targets:
        if tgt.workflow_status in (
            MetaPostWorkflowStatus.FAILED.value,
            MetaPostWorkflowStatus.PUBLISHING.value,
        ):
            await _execute_post_target(db, organization_id=org_id, post=post, target=tgt)
    _sync_parent_post_status(post)
    await db.commit()
    return await _load_post_with_targets(db, organization_id=org_id, post_id=post.id)


async def dispatch_due_scheduled_posts(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
) -> dict[str, Any]:
    """Celery worker execution helper publishing all due SCHEDULED Meta posts for one org."""
    now = datetime.now(timezone.utc)
    posts = list(
        (
            await db.execute(
                select(MetaSocialPost)
                .options(selectinload(MetaSocialPost.targets))
                .where(
                    MetaSocialPost.organization_id == organization_id,
                    MetaSocialPost.workflow_status == MetaPostWorkflowStatus.SCHEDULED.value,
                    MetaSocialPost.scheduled_for.is_not(None),
                    MetaSocialPost.scheduled_for <= now,
                )
            )
        )
        .scalars()
        .all()
    )
    published = 0
    failed = 0
    for post in posts:
        from app.core.exceptions import ConflictException
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        try:
            await enforce_channel_publish_gate(
                db,
                organization_id=organization_id,
                business_id=post.business_id,
                location_id=post.location_id,
                provider_key="meta",
                entity_id=post.id,
                explicit_status=post.workflow_status,
                operation_name="meta_scheduled_worker_dispatch",
            )
        except ConflictException:
            post.workflow_status = MetaPostWorkflowStatus.PENDING_APPROVAL.value
            for tgt in post.targets:
                if tgt.workflow_status != MetaPostWorkflowStatus.PUBLISHED.value:
                    tgt.workflow_status = MetaPostWorkflowStatus.PENDING_APPROVAL.value
            continue
        for tgt in post.targets:
            await _execute_post_target(db, organization_id=organization_id, post=post, target=tgt)
        _sync_parent_post_status(post)
        if post.workflow_status == MetaPostWorkflowStatus.PUBLISHED.value:
            published += 1
        elif post.workflow_status == MetaPostWorkflowStatus.FAILED.value:
            failed += 1
    await db.flush()
    return {"processed": len(posts), "published": published, "failed": failed}


# ── Comments & Manual Moderation (Zero Auto-Reply) ────────────────────────────


async def sync_meta_comments(
    db: AsyncSession,
    dto: MetaCommentsSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[MetaSocialComment]:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)

    org_id = tenant_context.organization.id
    adapter = _get_meta_adapter()
    now = datetime.now(timezone.utc)
    synced: list[MetaSocialComment] = []

    pages: list[MetaFacebookPage] = []
    igs: list[MetaInstagramAccount] = []
    if dto.facebook_page_db_id:
        p = (
            await db.execute(
                select(MetaFacebookPage).where(
                    MetaFacebookPage.id == dto.facebook_page_db_id,
                    MetaFacebookPage.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not p:
            raise ResourceNotFoundException("MetaFacebookPage", str(dto.facebook_page_db_id))
        pages = [p]
    elif dto.instagram_account_db_id:
        ig = (
            await db.execute(
                select(MetaInstagramAccount).where(
                    MetaInstagramAccount.id == dto.instagram_account_db_id,
                    MetaInstagramAccount.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if not ig:
            raise ResourceNotFoundException(
                "MetaInstagramAccount", str(dto.instagram_account_db_id)
            )
        igs = [ig]
    else:
        pages = await list_facebook_pages(db, tenant_context)
        igs = await list_instagram_accounts(db, tenant_context)

    for page in pages:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(IntegrationConnection.id == page.connection_id)
            )
        ).scalar_one_or_none()
        if not conn:
            continue
        token = _decrypt_page_token(page) or await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn, provider_key="facebook"
        )
        obj_id = dto.external_post_id or f"{page.page_id}_feed"
        raw_comments = await adapter.fetch_comments(
            object_id=obj_id, access_token=token, is_instagram=False
        )
        for item in raw_comments:
            cid = str(item["id"])
            row = (
                await db.execute(
                    select(MetaSocialComment).where(
                        MetaSocialComment.organization_id == org_id,
                        MetaSocialComment.platform == MetaTargetPlatform.FACEBOOK_PAGE.value,
                        MetaSocialComment.external_comment_id == cid,
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                row = MetaSocialComment(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    platform=MetaTargetPlatform.FACEBOOK_PAGE.value,
                    facebook_page_db_id=page.id,
                    external_comment_id=cid,
                    external_post_id=str(item.get("post_id") or obj_id),
                )
                db.add(row)
            row.author_id = item.get("author_id")
            row.author_name = item.get("author_name")
            row.author_username = item.get("author_username")
            row.message = str(item.get("message") or "")
            row.is_hidden = bool(item.get("is_hidden", False))
            row.commented_at = item.get("created_time")
            page.last_synced_at = now
            synced.append(row)

    for ig in igs:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(IntegrationConnection.id == ig.connection_id)
            )
        ).scalar_one_or_none()
        if not conn:
            continue
        token = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn, provider_key="instagram"
        )
        obj_id = dto.external_post_id or f"ig_media_{ig.ig_user_id}"
        raw_comments = await adapter.fetch_comments(
            object_id=obj_id, access_token=token, is_instagram=True
        )
        for item in raw_comments:
            cid = str(item["id"])
            row = (
                await db.execute(
                    select(MetaSocialComment).where(
                        MetaSocialComment.organization_id == org_id,
                        MetaSocialComment.platform == MetaTargetPlatform.INSTAGRAM.value,
                        MetaSocialComment.external_comment_id == cid,
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                row = MetaSocialComment(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    platform=MetaTargetPlatform.INSTAGRAM.value,
                    instagram_account_db_id=ig.id,
                    external_comment_id=cid,
                    external_post_id=str(item.get("post_id") or obj_id),
                )
                db.add(row)
            row.author_id = item.get("author_id")
            row.author_name = item.get("author_name")
            row.author_username = item.get("author_username")
            row.message = str(item.get("message") or "")
            row.is_hidden = bool(item.get("is_hidden", False))
            row.commented_at = item.get("created_time")
            ig.last_synced_at = now
            synced.append(row)

    await db.flush()
    from app.modules.inbox.normalizer import project_meta_comment

    for s_cmt in synced:
        await project_meta_comment(db, comment=s_cmt)

    _record_sync_log(
        db,
        organization_id=org_id,
        connection_id=None,
        sync_type=MetaSyncType.COMMENTS.value,
        sync_status="SUCCEEDED",
        items_processed=len(synced),
    )
    await db.commit()
    return synced


async def list_comments(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    platform: str | None = None,
    facebook_page_db_id: uuid.UUID | None = None,
    instagram_account_db_id: uuid.UUID | None = None,
) -> list[MetaSocialComment]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    stmt = (
        select(MetaSocialComment)
        .where(
            MetaSocialComment.organization_id == tenant_context.organization.id,
            MetaSocialComment.is_deleted_remote.is_(False),
        )
        .order_by(MetaSocialComment.created_at.desc())
    )
    if platform is not None:
        stmt = stmt.where(MetaSocialComment.platform == platform)
    if facebook_page_db_id is not None:
        stmt = stmt.where(MetaSocialComment.facebook_page_db_id == facebook_page_db_id)
    if instagram_account_db_id is not None:
        stmt = stmt.where(MetaSocialComment.instagram_account_db_id == instagram_account_db_id)
    return list((await db.execute(stmt)).scalars().all())


async def _resolve_comment_token(db: AsyncSession, comment: MetaSocialComment) -> tuple[str, bool]:
    if comment.platform == MetaTargetPlatform.FACEBOOK_PAGE.value:
        page = (
            await db.execute(
                select(MetaFacebookPage).where(
                    MetaFacebookPage.id == comment.facebook_page_db_id,
                    MetaFacebookPage.organization_id == comment.organization_id,
                )
            )
        ).scalar_one_or_none()
        if not page:
            raise ResourceNotFoundException("MetaFacebookPage", str(comment.facebook_page_db_id))
        conn = (
            await db.execute(
                select(IntegrationConnection).where(IntegrationConnection.id == page.connection_id)
            )
        ).scalar_one()
        tok = _decrypt_page_token(page) or await _get_valid_connection_token(
            db, organization_id=comment.organization_id, connection=conn, provider_key="facebook"
        )
        return tok, False

    ig = (
        await db.execute(
            select(MetaInstagramAccount).where(
                MetaInstagramAccount.id == comment.instagram_account_db_id,
                MetaInstagramAccount.organization_id == comment.organization_id,
            )
        )
    ).scalar_one_or_none()
    if not ig:
        raise ResourceNotFoundException(
            "MetaInstagramAccount", str(comment.instagram_account_db_id)
        )
    conn = (
        await db.execute(
            select(IntegrationConnection).where(IntegrationConnection.id == ig.connection_id)
        )
    ).scalar_one()
    tok = await _get_valid_connection_token(
        db, organization_id=comment.organization_id, connection=conn, provider_key="instagram"
    )
    return tok, True


async def reply_to_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    dto: MetaCommentReplyRequestDTO,
    tenant_context: TenantContext,
) -> MetaSocialComment:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)

    org_id = tenant_context.organization.id
    comment = (
        await db.execute(
            select(MetaSocialComment).where(
                MetaSocialComment.id == comment_id, MetaSocialComment.organization_id == org_id
            )
        )
    ).scalar_one_or_none()
    if not comment:
        raise ResourceNotFoundException("MetaSocialComment", str(comment_id))

    token, is_ig = await _resolve_comment_token(db, comment)
    res = await _get_meta_adapter().reply_comment(
        comment_id=comment.external_comment_id,
        message=dto.message,
        access_token=token,
        is_instagram=is_ig,
    )
    now = datetime.now(timezone.utc)
    comment.reply_status = MetaCommentReplyStatus.REPLIED.value
    comment.replied_message = dto.message
    comment.external_reply_id = str(res.get("id") or "")
    comment.replied_by_user_id = tenant_context.user.id
    comment.replied_at = now

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="meta:comment_replied",
        resource_type="meta_social_comment",
        resource_id=str(comment.id),
        payload={"platform": comment.platform, "external_comment_id": comment.external_comment_id},
    )
    await db.commit()
    await db.refresh(comment)
    return comment


async def hide_or_unhide_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    *,
    hidden: bool,
    tenant_context: TenantContext,
) -> MetaSocialComment:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)

    org_id = tenant_context.organization.id
    comment = (
        await db.execute(
            select(MetaSocialComment).where(
                MetaSocialComment.id == comment_id, MetaSocialComment.organization_id == org_id
            )
        )
    ).scalar_one_or_none()
    if not comment:
        raise ResourceNotFoundException("MetaSocialComment", str(comment_id))

    token, is_ig = await _resolve_comment_token(db, comment)
    await _get_meta_adapter().set_comment_hidden(
        comment_id=comment.external_comment_id,
        hidden=hidden,
        access_token=token,
        is_instagram=is_ig,
    )
    comment.is_hidden = hidden
    comment.moderated_by_user_id = tenant_context.user.id
    comment.moderated_at = datetime.now(timezone.utc)
    if hidden:
        comment.reply_status = MetaCommentReplyStatus.HIDDEN.value
    elif comment.reply_status == MetaCommentReplyStatus.HIDDEN.value:
        comment.reply_status = MetaCommentReplyStatus.UNREPLIED.value

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="meta:comment_hidden" if hidden else "meta:comment_unhidden",
        resource_type="meta_social_comment",
        resource_id=str(comment.id),
    )
    await db.commit()
    await db.refresh(comment)
    return comment


async def delete_comment(
    db: AsyncSession,
    comment_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)

    org_id = tenant_context.organization.id
    comment = (
        await db.execute(
            select(MetaSocialComment).where(
                MetaSocialComment.id == comment_id, MetaSocialComment.organization_id == org_id
            )
        )
    ).scalar_one_or_none()
    if not comment:
        raise ResourceNotFoundException("MetaSocialComment", str(comment_id))

    token, _ = await _resolve_comment_token(db, comment)
    await _get_meta_adapter().delete_comment(
        comment_id=comment.external_comment_id, access_token=token
    )
    comment.is_deleted_remote = True
    comment.reply_status = MetaCommentReplyStatus.DELETED.value
    comment.moderated_by_user_id = tenant_context.user.id
    comment.moderated_at = datetime.now(timezone.utc)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="meta:comment_deleted",
        resource_type="meta_social_comment",
        resource_id=str(comment.id),
    )
    await db.commit()
    return {"id": str(comment.id), "deleted": True}


# ── Verified Insights Sync & Retrieval ────────────────────────────────────────


async def sync_meta_insights(
    db: AsyncSession,
    dto: MetaInsightsSyncRequestDTO,
    tenant_context: TenantContext,
) -> list[MetaInsightSnapshot]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)

    org_id = tenant_context.organization.id
    await _enforce_optional_meta_entitlement(
        db, organization_id=org_id, feature_key="social.analytics.read"
    )
    adapter = _get_meta_adapter()
    now = datetime.now(timezone.utc)
    snapshots: list[MetaInsightSnapshot] = []

    pages = await list_facebook_pages(db, tenant_context)
    igs = await list_instagram_accounts(db, tenant_context)
    if dto.facebook_page_db_id:
        pages = [p for p in pages if p.id == dto.facebook_page_db_id]
    if dto.instagram_account_db_id:
        igs = [i for i in igs if i.id == dto.instagram_account_db_id]

    for page in pages:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(IntegrationConnection.id == page.connection_id)
            )
        ).scalar_one_or_none()
        if not conn:
            continue
        token = _decrypt_page_token(page) or await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn, provider_key="facebook"
        )
        metrics = await adapter.fetch_insights(
            subject_id=page.page_id, access_token=token, is_instagram=False, period=dto.period
        )
        for m in metrics:
            snap = (
                await db.execute(
                    select(MetaInsightSnapshot).where(
                        MetaInsightSnapshot.organization_id == org_id,
                        MetaInsightSnapshot.platform == MetaTargetPlatform.FACEBOOK_PAGE.value,
                        MetaInsightSnapshot.external_subject_id == page.page_id,
                        MetaInsightSnapshot.metric_name == m["metric_name"],
                        MetaInsightSnapshot.metric_period == m["metric_period"],
                        MetaInsightSnapshot.snapshot_date_key == m["snapshot_date_key"],
                    )
                )
            ).scalar_one_or_none()
            if snap is None:
                snap = MetaInsightSnapshot(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    platform=MetaTargetPlatform.FACEBOOK_PAGE.value,
                    facebook_page_db_id=page.id,
                    subject_type="PAGE",
                    external_subject_id=page.page_id,
                    metric_name=m["metric_name"],
                    metric_period=m["metric_period"],
                    snapshot_date_key=m["snapshot_date_key"],
                )
                db.add(snap)
            snap.metric_value = float(m["metric_value"])
            snap.api_availability_note = m.get("note")
            snap.captured_at = now
            snapshots.append(snap)

    for ig in igs:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(IntegrationConnection.id == ig.connection_id)
            )
        ).scalar_one_or_none()
        if not conn:
            continue
        token = await _get_valid_connection_token(
            db, organization_id=org_id, connection=conn, provider_key="instagram"
        )
        metrics = await adapter.fetch_insights(
            subject_id=ig.ig_user_id, access_token=token, is_instagram=True, period=dto.period
        )
        for m in metrics:
            snap = (
                await db.execute(
                    select(MetaInsightSnapshot).where(
                        MetaInsightSnapshot.organization_id == org_id,
                        MetaInsightSnapshot.platform == MetaTargetPlatform.INSTAGRAM.value,
                        MetaInsightSnapshot.external_subject_id == ig.ig_user_id,
                        MetaInsightSnapshot.metric_name == m["metric_name"],
                        MetaInsightSnapshot.metric_period == m["metric_period"],
                        MetaInsightSnapshot.snapshot_date_key == m["snapshot_date_key"],
                    )
                )
            ).scalar_one_or_none()
            if snap is None:
                snap = MetaInsightSnapshot(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    platform=MetaTargetPlatform.INSTAGRAM.value,
                    instagram_account_db_id=ig.id,
                    subject_type="IG_ACCOUNT",
                    external_subject_id=ig.ig_user_id,
                    metric_name=m["metric_name"],
                    metric_period=m["metric_period"],
                    snapshot_date_key=m["snapshot_date_key"],
                )
                db.add(snap)
            snap.metric_value = float(m["metric_value"])
            snap.api_availability_note = m.get("note")
            snap.captured_at = now
            snapshots.append(snap)

    _record_sync_log(
        db,
        organization_id=org_id,
        connection_id=None,
        sync_type=MetaSyncType.INSIGHTS.value,
        sync_status="SUCCEEDED",
        items_processed=len(snapshots),
    )
    await db.commit()
    return snapshots


async def list_insights(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    platform: str | None = None,
    limit: int = 100,
) -> list[MetaInsightSnapshot]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    stmt = (
        select(MetaInsightSnapshot)
        .where(MetaInsightSnapshot.organization_id == tenant_context.organization.id)
        .order_by(MetaInsightSnapshot.captured_at.desc())
        .limit(limit)
    )
    if platform is not None:
        stmt = stmt.where(MetaInsightSnapshot.platform == platform)
    return list((await db.execute(stmt)).scalars().all())


async def list_meta_sync_logs(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    limit: int = 50,
) -> list[MetaSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(MetaSyncLog)
        .where(MetaSyncLog.organization_id == tenant_context.organization.id)
        .order_by(MetaSyncLog.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())


# ── Inbound Meta Webhook Handler (Zero WhatsApp, Zero Auto-Reply) ──────────────


async def handle_meta_webhook_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    """Persists verified Meta Page/IG webhook updates cleanly without automatic comment replies."""
    entries = payload.get("entry") if isinstance(payload.get("entry"), list) else []
    processed = 0
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        entry_id = str(entry.get("id") or "")
        changes = entry.get("changes") if isinstance(entry.get("changes"), list) else []
        for change in changes:
            if not isinstance(change, dict):
                continue
            field_name = str(change.get("field") or "")
            val = change.get("value") if isinstance(change.get("value"), dict) else {}
            if field_name in ("comments", "feed") and val.get("comment_id"):
                cid = str(val["comment_id"])
                plat = (
                    MetaTargetPlatform.INSTAGRAM.value
                    if str(payload.get("object")).lower() == "instagram"
                    else MetaTargetPlatform.FACEBOOK_PAGE.value
                )
                existing = (
                    await db.execute(
                        select(MetaSocialComment).where(
                            MetaSocialComment.organization_id == organization_id,
                            MetaSocialComment.platform == plat,
                            MetaSocialComment.external_comment_id == cid,
                        )
                    )
                ).scalar_one_or_none()
                if existing is None:
                    existing = MetaSocialComment(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        platform=plat,
                        external_comment_id=cid,
                        external_post_id=str(val.get("post_id") or entry_id),
                        author_id=(val.get("from") or {}).get("id"),
                        author_name=(val.get("from") or {}).get("name"),
                        message=str(val.get("message") or val.get("text") or ""),
                        commented_at=datetime.now(timezone.utc),
                        raw_payload=val,
                    )
                    db.add(existing)
                    await db.flush()
                from app.modules.inbox.normalizer import project_meta_comment

                await project_meta_comment(db, comment=existing)
                processed += 1

        # Also handle Messenger / Instagram DM webhook events (never triggers auto-reply)
        messaging_events = (
            entry.get("messaging") if isinstance(entry.get("messaging"), list) else []
        )
        is_ig_obj = str(payload.get("object")).lower() == "instagram"
        dm_plat = "instagram" if is_ig_obj else "facebook"
        for msg_ev in messaging_events:
            if not isinstance(msg_ev, dict) or not isinstance(msg_ev.get("message"), dict):
                continue
            m_obj = msg_ev["message"]
            if m_obj.get("is_echo"):
                continue
            sender_id = str((msg_ev.get("sender") or {}).get("id") or "")
            recipient_id = str((msg_ev.get("recipient") or {}).get("id") or entry_id)
            mid = str(m_obj.get("mid") or f"meta_dm_{uuid.uuid4().hex[:12]}")
            ts_ms = msg_ev.get("timestamp")
            occ_dt = (
                datetime.fromtimestamp(float(ts_ms) / 1000.0, tz=timezone.utc)
                if isinstance(ts_ms, (int, float))
                else datetime.now(timezone.utc)
            )
            from app.modules.inbox.normalizer import project_meta_dm_event

            await project_meta_dm_event(
                db,
                organization_id=organization_id,
                platform=dm_plat,
                connection_id=connection_id,
                business_id=None,
                location_id=None,
                sender_object_id=recipient_id or entry_id,
                external_conversation_id=f"{dm_plat}:{entry_id}:{sender_id}",
                external_message_id=mid,
                customer_external_id=sender_id or "meta_user",
                customer_display_name=str(
                    (msg_ev.get("sender") or {}).get("name") or f"{dm_plat.title()} User"
                ),
                customer_handle=(msg_ev.get("sender") or {}).get("username"),
                message_text=str(m_obj.get("text") or ""),
                occurred_at=occ_dt,
                attachments=list(m_obj.get("attachments") or []),
                raw_payload=msg_ev,
            )
            processed += 1

    _record_sync_log(
        db,
        organization_id=organization_id,
        connection_id=connection_id,
        sync_type=MetaSyncType.WEBHOOK.value,
        sync_status="SUCCEEDED",
        items_processed=processed,
        details={"event_type": event_type},
    )
    await db.flush()
