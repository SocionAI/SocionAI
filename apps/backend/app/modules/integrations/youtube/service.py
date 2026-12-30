"""
YouTube Data API v3 & YouTube Analytics API v2 Domain Service Layer.
Coordinates RBAC, Agency/Business/Branch Isolation, Prompt 15 Entitlements,
AES-256-GCM Token Vault, S3 Media Pre-signing, Resumable Upload & 9-State Video Lifecycle,
publishAt vs SocionAI Scheduling, Comments (manual reply/moderation only), Playlists,
Analytics Reporting, WebSub Subscriptions, and Quota Accounting.
"""

from __future__ import annotations

import base64
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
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
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.storage import build_presigned_media_url, get_object_range, head_object
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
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
from app.modules.integrations.vault import TokenVaultService
from app.modules.integrations.youtube.adapter import YouTubeAdapter
from app.modules.integrations.youtube.client import YOUTUBE_QUOTA_COSTS, YouTubeApiError
from app.modules.integrations.youtube.models import (
    YouTubeAnalyticsRecord,
    YouTubeAnalyticsScope,
    YouTubeBusinessMapping,
    YouTubeChannel,
    YouTubeComment,
    YouTubePlaylist,
    YouTubePlaylistItem,
    YouTubePrivacyStatus,
    YouTubeProcessingStatus,
    YouTubeSyncCheckpoint,
    YouTubeSyncLog,
    YouTubeUploadSession,
    YouTubeUploadState,
    YouTubeVideo,
    YouTubeVideoLifecycleStatus,
)
from app.modules.integrations.youtube.schemas import (
    YouTubeAnalyticsQueryRequestDTO,
    YouTubeCaptionUploadRequestDTO,
    YouTubeCommentModerationRequestDTO,
    YouTubeCommentReplyRequestDTO,
    YouTubeCommentSyncRequestDTO,
    YouTubeMappingCreateRequestDTO,
    YouTubeMediaPresignRequestDTO,
    YouTubePlaylistCreateRequestDTO,
    YouTubePlaylistItemAddRequestDTO,
    YouTubePlaylistUpdateRequestDTO,
    YouTubeSyncRequestDTO,
    YouTubeThumbnailUploadRequestDTO,
    YouTubeVideoCreateRequestDTO,
    YouTubeVideoScheduleRequestDTO,
    YouTubeVideoUpdateRequestDTO,
)
from app.modules.integrations.youtube.validators import (
    YOUTUBE_SCOPE_ANALYTICS_READONLY,
    YOUTUBE_SCOPE_FORCE_SSL,
    YOUTUBE_SCOPE_READONLY,
    YOUTUBE_SCOPE_UPLOAD,
    classify_short_candidate,
    has_required_scopes,
    validate_analytics_query,
    validate_caption_spec,
    validate_comment_moderation,
    validate_comment_reply,
    validate_playlist_payload,
    validate_publish_schedule,
    validate_thumbnail_spec,
    validate_video_media_spec,
    validate_video_metadata,
)

logger = get_logger("socionai.integrations.youtube.service")


# ── Internal Infrastructure: Adapter, Vault, Quota & Entitlements ─────────────


def _get_youtube_adapter() -> YouTubeAdapter:
    settings = get_settings()
    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    return YouTubeAdapter(sandbox_mode=is_sandbox)


async def _enforce_youtube_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    reserve: bool = False,
) -> None:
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
                    metadata_payload={"event": "youtube_operation"},
                )
            )
            await db.flush()


def _encrypt_resumable_uri(*, organization_id: uuid.UUID, session_id: uuid.UUID, uri: str) -> str:
    vault = TokenVaultService()
    aad = f"org:{organization_id}|yt_upload:{session_id}".encode("utf-8")
    envelope, _ = vault.encrypt_secret(uri, aad=aad)
    return envelope


def _decrypt_resumable_uri(
    *, organization_id: uuid.UUID, session_id: uuid.UUID, envelope: str
) -> str:
    vault = TokenVaultService()
    aad = f"org:{organization_id}|yt_upload:{session_id}".encode("utf-8")
    plain, _ = vault.decrypt_secret(envelope, aad=aad)
    return plain


async def _get_youtube_connections(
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
            IntegrationProvider.provider_key.in_(
                (ProviderKey.YOUTUBE.value, ProviderKey.YOUTUBE_ANALYTICS.value)
            ),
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
    adapter: YouTubeAdapter,
) -> str:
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
        raise ValidationException(
            "YouTube OAuth token expired and no refresh token is available. Please reauthorize."
        )

    oauth_cfg = await int_services._resolve_oauth_config(db, connection.provider_id)
    client_id, client_secret = int_services._resolve_oauth_client_pair(oauth_cfg)
    try:
        refreshed = await adapter.refresh_token(
            provider_key=ProviderKey.YOUTUBE.value,
            token_url=oauth_cfg.token_url,
            refresh_token=bundle.refresh_token,
            client_id=client_id,
            client_secret=client_secret,
        )
    except YouTubeApiError as exc:
        connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        connection.reauthorization_required_at = now
        connection.sanitized_last_error = exc.message[:400]
        await db.commit()
        raise ValidationException(f"YouTube OAuth refresh failed: {exc.message}") from exc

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


async def _get_daily_quota_usage(db: AsyncSession, organization_id: uuid.UUID) -> tuple[int, int]:
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(YouTubeSyncLog.quota_units_consumed), 0),
                func.coalesce(func.sum(YouTubeSyncLog.upload_calls_consumed), 0),
            ).where(
                YouTubeSyncLog.organization_id == organization_id,
                YouTubeSyncLog.started_at >= start_of_day,
            )
        )
    ).one()
    return int(row[0] or 0), int(row[1] or 0)


async def _check_daily_quota_budget(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    operation_name: str,
    is_upload: bool = False,
) -> int:
    settings = get_settings()
    cost = YOUTUBE_QUOTA_COSTS.get(operation_name, 1)
    used_units, used_uploads = await _get_daily_quota_usage(db, organization_id)
    if used_units + cost > settings.YOUTUBE_DAILY_QUOTA_UNITS:
        raise ValidationException(
            f"Daily YouTube Data API quota limit reached ({used_units}/{settings.YOUTUBE_DAILY_QUOTA_UNITS} units)."
        )
    if is_upload and used_uploads + 1 > settings.YOUTUBE_DAILY_UPLOAD_CALLS:
        raise ValidationException(
            f"Daily YouTube upload call limit reached ({used_uploads}/{settings.YOUTUBE_DAILY_UPLOAD_CALLS} calls/day)."
        )
    return cost


def _record_sync_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    channel_db_id: uuid.UUID | None,
    sync_type: str,
    status: str = "SUCCEEDED",
    items_processed: int = 0,
    quota_units_consumed: int = 0,
    upload_calls_consumed: int = 0,
    api_calls_made: int = 1,
    cursor_value: str | None = None,
    sanitized_error: str | None = None,
    details: dict[str, Any] | None = None,
) -> YouTubeSyncLog:
    row = YouTubeSyncLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        channel_db_id=channel_db_id,
        sync_type=sync_type,
        status=status,
        items_processed=items_processed,
        quota_units_consumed=quota_units_consumed,
        upload_calls_consumed=upload_calls_consumed,
        api_calls_made=api_calls_made,
        cursor_value=cursor_value,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        sanitized_error=sanitized_error,
        details_json=details or {},
    )
    db.add(row)
    return row


async def _load_channel_with_connection(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    channel_db_id: uuid.UUID,
) -> tuple[YouTubeChannel, IntegrationConnection, list[str]]:
    channel = (
        await db.execute(
            select(YouTubeChannel).where(
                YouTubeChannel.id == channel_db_id,
                YouTubeChannel.organization_id == organization_id,
                YouTubeChannel.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not channel:
        raise ResourceNotFoundException("YouTubeChannel", str(channel_db_id))

    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == channel.connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not conn:
        raise ResourceNotFoundException("IntegrationConnection", str(channel.connection_id))

    scopes = list(
        (
            await db.execute(
                select(GrantedScope.scope_name).where(GrantedScope.connection_id == conn.id)
            )
        )
        .scalars()
        .all()
    )
    if not scopes:
        scopes = list(channel.granted_scopes_json or [])
    return channel, conn, scopes


def _enforce_channel_scopes(
    channel: YouTubeChannel,
    scopes: list[str],
    required_scopes: tuple[str, ...],
    adapter: YouTubeAdapter,
) -> None:
    if adapter.sandbox_mode and not scopes:
        return
    effective_scopes = scopes or list(channel.granted_scopes_json or [])
    if not has_required_scopes(effective_scopes, required_scopes):
        raise ValidationException(
            "YouTube OAuth connection lacks required scope(s) for this operation; please reauthorize.",
            details={"required_scopes": list(required_scopes), "granted_scopes": effective_scopes},
        )


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        cleaned = raw.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(cleaned)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except Exception:
        return None


# ── Status & Channel Discovery / Health / Disconnection ──────────────────────


async def get_youtube_status(db: AsyncSession, tenant_context: TenantContext) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    settings = get_settings()

    conns = await _get_youtube_connections(db, organization_id=org_id)
    channels_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeChannel)
            .where(
                YouTubeChannel.organization_id == org_id,
                YouTubeChannel.is_deleted.is_(False),
            )
        )
    ).scalar() or 0
    maps_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeBusinessMapping)
            .where(
                YouTubeBusinessMapping.organization_id == org_id,
                YouTubeBusinessMapping.is_active.is_(True),
            )
        )
    ).scalar() or 0
    videos_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeVideo)
            .where(
                YouTubeVideo.organization_id == org_id,
                YouTubeVideo.is_deleted.is_(False),
            )
        )
    ).scalar() or 0
    pub_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeVideo)
            .where(
                YouTubeVideo.organization_id == org_id,
                YouTubeVideo.is_deleted.is_(False),
                YouTubeVideo.lifecycle_status == YouTubeVideoLifecycleStatus.PUBLISHED.value,
            )
        )
    ).scalar() or 0
    sched_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeVideo)
            .where(
                YouTubeVideo.organization_id == org_id,
                YouTubeVideo.is_deleted.is_(False),
                YouTubeVideo.lifecycle_status == YouTubeVideoLifecycleStatus.SCHEDULED.value,
            )
        )
    ).scalar() or 0
    comments_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeComment)
            .where(
                YouTubeComment.organization_id == org_id,
                YouTubeComment.is_deleted.is_(False),
            )
        )
    ).scalar() or 0
    playlists_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubePlaylist)
            .where(
                YouTubePlaylist.organization_id == org_id,
                YouTubePlaylist.is_deleted.is_(False),
            )
        )
    ).scalar() or 0
    analytics_cnt = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeAnalyticsRecord)
            .where(YouTubeAnalyticsRecord.organization_id == org_id)
        )
    ).scalar() or 0
    quota_used, uploads_used = await _get_daily_quota_usage(db, org_id)

    return {
        "connected": len(conns) > 0,
        "connections_count": len(conns),
        "channels_count": int(channels_cnt),
        "active_mappings_count": int(maps_cnt),
        "videos_count": int(videos_cnt),
        "published_videos_count": int(pub_cnt),
        "scheduled_videos_count": int(sched_cnt),
        "comments_count": int(comments_cnt),
        "playlists_count": int(playlists_cnt),
        "analytics_records_count": int(analytics_cnt),
        "quota_units_used_today": quota_used,
        "quota_daily_limit": settings.YOUTUBE_DAILY_QUOTA_UNITS,
        "upload_calls_used_today": uploads_used,
        "upload_daily_limit": settings.YOUTUBE_DAILY_UPLOAD_CALLS,
        "app_verified": settings.YOUTUBE_APP_VERIFIED,
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
    }


async def discover_youtube_channels(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
    include_health_check: bool = True,
) -> list[YouTubeChannel]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)

    org_id = tenant_context.organization.id
    conn_pairs = await _get_youtube_connections(
        db, organization_id=org_id, connection_id=connection_id
    )
    if not conn_pairs:
        raise ResourceNotFoundException(
            "YouTubeIntegrationConnection", str(connection_id or "active")
        )

    adapter = _get_youtube_adapter()
    now = datetime.now(timezone.utc)
    discovered_rows: list[YouTubeChannel] = []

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
        cost = await _check_daily_quota_budget(
            db, organization_id=org_id, operation_name="channels.list"
        )
        google_id, channels = await adapter.discover_channels(
            access_token=access_token, scopes=scope_rows
        )

        # Persist separated Google OIDC identity in connection metadata without tokens
        meta = dict(conn.metadata_json or {})
        meta["google_account"] = {
            "sub": google_id.get("sub"),
            "email": google_id.get("email"),
            "name": google_id.get("name"),
        }
        conn.metadata_json = meta

        if not channels:
            _record_sync_log(
                db,
                organization_id=org_id,
                channel_db_id=None,
                sync_type="CHANNEL_DISCOVERY",
                status="NO_ELIGIBLE_CHANNEL",
                items_processed=0,
                quota_units_consumed=cost,
                details={
                    "google_account_sub": google_id.get("sub"),
                    "message": "Authenticated Google account has no active YouTube channel.",
                },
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

        for ch in channels:
            cid = ch["channel_id"]
            stats = ch.get("statistics") or {}
            thumb_url = ((ch.get("thumbnails") or {}).get("default") or {}).get("url")
            ext = existing_ext.get(cid)
            if ext is None:
                ext = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    provider_id=provider.id,
                    provider_account_id=cid,
                    account_name=ch["title"],
                    display_name=f"{ch['title']} ({ch.get('custom_url') or cid})",
                    account_type="YOUTUBE_CHANNEL",
                    provider_user_id=google_id.get("sub"),
                    profile_image_url=thumb_url,
                    granted_scopes=scope_rows,
                    available_capabilities=[
                        "channels.read",
                        "videos.upload",
                        "videos.manage",
                        "comments.manage",
                        "playlists.manage",
                        "analytics.read",
                    ],
                    provider_metadata={
                        "custom_url": ch.get("custom_url"),
                        "country": ch.get("country"),
                        "google_sub": google_id.get("sub"),
                    },
                    connection_status="ACTIVE",
                    last_discovered_at=now,
                )
                db.add(ext)
                await db.flush()
                existing_ext[cid] = ext

            row = (
                await db.execute(
                    select(YouTubeChannel).where(
                        YouTubeChannel.organization_id == org_id,
                        YouTubeChannel.connection_id == conn.id,
                        YouTubeChannel.channel_id == cid,
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                row = YouTubeChannel(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    external_account_id=ext.id,
                    channel_id=cid,
                    title=ch["title"],
                )
                db.add(row)

            row.is_deleted = False
            row.external_account_id = ext.id
            row.google_account_sub = google_id.get("sub")
            row.google_email = google_id.get("email")
            row.google_name = google_id.get("name")
            row.title = ch["title"]
            row.description = ch.get("description")
            row.custom_url = ch.get("custom_url")
            row.thumbnails_json = dict(ch.get("thumbnails") or {})
            row.country = ch.get("country")
            row.default_language = ch.get("default_language")
            row.published_at = _parse_iso_dt(ch.get("published_at"))
            row.uploads_playlist_id = ch.get("uploads_playlist_id")
            row.privacy_status = ch.get("privacy_status")
            row.is_linked_brand_account = bool(ch.get("is_linked_brand_account", False))
            row.is_verified_for_custom_thumbnails = bool(
                ch.get("is_verified_for_custom_thumbnails", True)
            )
            row.subscriber_count = int(stats.get("subscriberCount") or 0)
            row.video_count = int(stats.get("videoCount") or 0)
            row.view_count = int(stats.get("viewCount") or 0)
            row.hidden_subscriber_count = bool(stats.get("hiddenSubscriberCount", False))
            row.statistics_json = dict(stats)
            row.granted_scopes_json = scope_rows
            row.last_discovered_at = now
            row.last_synced_at = now
            row.next_sync_at = now + timedelta(seconds=row.sync_interval_seconds or 900)
            row.raw_metadata = dict(ch.get("raw") or {})
            await db.flush()
            discovered_rows.append(row)

            route = (
                await db.execute(
                    select(WebhookRoutingIndex).where(
                        WebhookRoutingIndex.provider_key == ProviderKey.YOUTUBE.value,
                        WebhookRoutingIndex.route_key == cid,
                    )
                )
            ).scalar_one_or_none()
            if route is None:
                db.add(
                    WebhookRoutingIndex(
                        id=uuid.uuid4(),
                        provider_key=ProviderKey.YOUTUBE.value,
                        route_key=cid,
                        organization_id=org_id,
                        connection_id=conn.id,
                    )
                )

            _record_sync_log(
                db,
                organization_id=org_id,
                channel_db_id=row.id,
                sync_type="CHANNEL_DISCOVERY",
                items_processed=1,
                quota_units_consumed=cost,
                details={"channel_id": cid, "health_checked": include_health_check},
            )

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="youtube:channels_discovered",
        resource_type="youtube_channel",
        payload={"channels_count": len(discovered_rows)},
    )
    await db.commit()
    for row in discovered_rows:
        await db.refresh(row)
    return discovered_rows


async def list_youtube_channels(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID | None = None,
) -> list[YouTubeChannel]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    stmt = (
        select(YouTubeChannel)
        .where(
            YouTubeChannel.organization_id == tenant_context.organization.id,
            YouTubeChannel.is_deleted.is_(False),
        )
        .order_by(YouTubeChannel.created_at.desc())
    )
    if connection_id is not None:
        stmt = stmt.where(YouTubeChannel.connection_id == connection_id)
    return list((await db.execute(stmt)).scalars().all())


async def get_youtube_channel_detail(
    db: AsyncSession, channel_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeChannel:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    channel, _, _ = await _load_channel_with_connection(
        db, organization_id=tenant_context.organization.id, channel_db_id=channel_db_id
    )
    return channel


async def sync_youtube_channel_metadata(
    db: AsyncSession, channel_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeChannel:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    channel, conn, _ = await _load_channel_with_connection(
        db, organization_id=tenant_context.organization.id, channel_db_id=channel_db_id
    )
    rows = await discover_youtube_channels(
        db, tenant_context, connection_id=conn.id, include_health_check=True
    )
    for row in rows:
        if row.id == channel.id:
            return row
    return channel


async def check_youtube_channel_health(
    db: AsyncSession, channel_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    org_id = tenant_context.organization.id
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=channel_db_id
    )
    adapter = _get_youtube_adapter()
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    res = await adapter.validate_connection(
        provider_key=ProviderKey.YOUTUBE.value,
        access_token=token,
        token_expires_at=conn.token_expires_at,
    )
    return {
        "channel_db_id": str(channel.id),
        "channel_id": channel.channel_id,
        "healthy": res.healthy,
        "status": res.status,
        "token_valid": res.token_valid,
        "message": res.sanitized_message,
        "has_analytics_scope": has_required_scopes(scopes, (YOUTUBE_SCOPE_ANALYTICS_READONLY,)),
        "has_upload_scope": has_required_scopes(scopes, (YOUTUBE_SCOPE_UPLOAD,)),
        "checked_at": res.checked_at.isoformat(),
    }


async def disconnect_youtube_channel(
    db: AsyncSession, channel_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    channel, conn, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=channel_db_id
    )
    now = datetime.now(timezone.utc)
    channel.is_deleted = True
    channel.deleted_at = now
    channel.websub_subscribed = False

    mappings = list(
        (
            await db.execute(
                select(YouTubeBusinessMapping).where(
                    YouTubeBusinessMapping.organization_id == org_id,
                    YouTubeBusinessMapping.channel_db_id == channel.id,
                    YouTubeBusinessMapping.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    for m in mappings:
        m.is_active = False
        if m.integration_mapping_id is not None:
            ext_map = (
                await db.execute(
                    select(BusinessIntegrationMapping).where(
                        BusinessIntegrationMapping.id == m.integration_mapping_id,
                        BusinessIntegrationMapping.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if ext_map is not None:
                ext_map.is_active = False

    remaining = (
        await db.execute(
            select(func.count())
            .select_from(YouTubeChannel)
            .where(
                YouTubeChannel.organization_id == org_id,
                YouTubeChannel.connection_id == conn.id,
                YouTubeChannel.is_deleted.is_(False),
                YouTubeChannel.id != channel.id,
            )
        )
    ).scalar() or 0

    token_revoked = False
    if remaining == 0:
        conn.status = ConnectionLifecycleStatus.DISCONNECTED.value
        conn.disconnected_at = now
        try:
            vault = TokenVaultService()
            bundle = await vault.retrieve_credentials(
                db, organization_id=org_id, connection_id=conn.id
            )
            oauth_cfg = await int_services._resolve_oauth_config(db, conn.provider_id)
            cid, csec = int_services._resolve_oauth_client_pair(oauth_cfg)
            token_revoked = await _get_youtube_adapter().revoke_token(
                provider_key=ProviderKey.YOUTUBE.value,
                revoke_url=oauth_cfg.revoke_url,
                token=bundle.refresh_token or bundle.access_token,
                client_id=cid,
                client_secret=csec,
            )
        except Exception:
            token_revoked = False

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="youtube:channel_disconnected",
        resource_type="youtube_channel",
        resource_id=str(channel.id),
        payload={"channel_id": channel.channel_id, "connection_revoked": token_revoked},
    )
    await db.commit()
    return {
        "channel_db_id": str(channel.id),
        "channel_id": channel.channel_id,
        "disconnected": True,
        "connection_revoked": token_revoked,
    }


# ── Business & Branch Mapping ─────────────────────────────────────────────────


async def create_youtube_mapping(
    db: AsyncSession, dto: YouTubeMappingCreateRequestDTO, tenant_context: TenantContext
) -> YouTubeBusinessMapping:
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )
    channel, conn, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=dto.channel_db_id
    )
    if channel.external_account_id is None:
        raise ValidationException(
            "Channel is missing an ExternalAccount link; run discovery first."
        )

    await _enforce_youtube_entitlement(
        db, organization_id=org_id, feature_key="youtube.channels.max", units=1, reserve=True
    )

    if dto.is_default_for_publishing:
        existing_defaults = list(
            (
                await db.execute(
                    select(YouTubeBusinessMapping).where(
                        YouTubeBusinessMapping.organization_id == org_id,
                        YouTubeBusinessMapping.business_id == dto.business_id,
                        YouTubeBusinessMapping.is_default_for_publishing.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for d in existing_defaults:
            d.is_default_for_publishing = False

    ext_map = (
        await db.execute(
            select(BusinessIntegrationMapping).where(
                BusinessIntegrationMapping.organization_id == org_id,
                BusinessIntegrationMapping.external_account_id == channel.external_account_id,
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
            connection_id=conn.id,
            external_account_id=channel.external_account_id,
            is_active=True,
        )
        db.add(ext_map)
        await db.flush()

    mapping = YouTubeBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        channel_db_id=channel.id,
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
        action="youtube:channel_mapped",
        resource_type="youtube_business_mapping",
        resource_id=str(mapping.id),
        payload={"channel_id": channel.channel_id},
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


async def list_youtube_mappings(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
) -> list[YouTubeBusinessMapping]:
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
        select(YouTubeBusinessMapping)
        .where(
            YouTubeBusinessMapping.organization_id == tenant_context.organization.id,
            YouTubeBusinessMapping.is_active.is_(True),
        )
        .order_by(YouTubeBusinessMapping.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(YouTubeBusinessMapping.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


async def delete_youtube_mapping(
    db: AsyncSession, mapping_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    mapping = (
        await db.execute(
            select(YouTubeBusinessMapping).where(
                YouTubeBusinessMapping.id == mapping_id,
                YouTubeBusinessMapping.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not mapping:
        raise ResourceNotFoundException("YouTubeBusinessMapping", str(mapping_id))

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


# ── S3 Media Pre-signing & Resumable Upload Sessions ──────────────────────────


async def presign_youtube_media_upload(
    db: AsyncSession, dto: YouTubeMediaPresignRequestDTO, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    channel, _, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=dto.channel_db_id
    )
    mime_type, size_bytes, chunk_bytes = validate_video_media_spec(
        mime_type=dto.mime_type,
        file_size_bytes=dto.file_size_bytes,
        chunk_size_bytes=dto.chunk_size_bytes,
    )
    size_mb = max(1, (size_bytes + 1048575) // 1048576)
    await _enforce_youtube_entitlement(
        db, organization_id=org_id, feature_key="youtube.storage.mb", units=size_mb, reserve=True
    )

    session_id = uuid.uuid4()
    media_ref_token = f"ytm_{secrets.token_urlsafe(18)}"
    safe_name = "".join(
        c if (c.isalnum() or c in {".", "-", "_"}) else "_" for c in dto.original_filename
    )[:120]
    s3_key = f"tenants/{org_id}/youtube/{channel.id}/{session_id}/{safe_name}"
    presigned_url = build_presigned_media_url(s3_key, expires_in_seconds=900, method="PUT")

    session_row = YouTubeUploadSession(
        id=session_id,
        organization_id=org_id,
        channel_db_id=channel.id,
        media_ref_token=media_ref_token,
        s3_key=s3_key,
        original_filename=dto.original_filename,
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        total_bytes=size_bytes,
        chunk_size_bytes=chunk_bytes,
        upload_state=YouTubeUploadState.PRESIGNED.value,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    db.add(session_row)
    await db.commit()

    return {
        "upload_session_id": session_row.id,
        "media_ref_token": media_ref_token,
        "presigned_upload_url": presigned_url,
        "upload_state": session_row.upload_state,
        "chunk_size_bytes": chunk_bytes,
        "expires_in_seconds": 900,
    }


async def complete_media_upload_registration(
    db: AsyncSession, upload_session_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeUploadSession:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    session_row = (
        await db.execute(
            select(YouTubeUploadSession).where(
                YouTubeUploadSession.id == upload_session_id,
                YouTubeUploadSession.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not session_row:
        raise ResourceNotFoundException("YouTubeUploadSession", str(upload_session_id))

    adapter = _get_youtube_adapter()
    if not adapter.sandbox_mode and session_row.s3_key:
        exists, remote_size, _ = await head_object(session_row.s3_key)
        if not exists or (remote_size or 0) <= 0:
            raise ValidationException("Uploaded media object not yet visible in object storage.")
        session_row.file_size_bytes = int(remote_size or session_row.file_size_bytes)
        session_row.total_bytes = session_row.file_size_bytes

    session_row.upload_state = YouTubeUploadState.MEDIA_READY.value
    await db.commit()
    await db.refresh(session_row)
    return session_row


async def stage_upload_session_from_s3(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    channel_db_id: uuid.UUID,
    s3_key: str,
    filename: str,
    mime_type: str,
    byte_length: int,
) -> YouTubeUploadSession:
    """Create a MEDIA_READY YouTubeUploadSession referencing a staged S3 asset for publishing."""
    channel = (
        await db.execute(
            select(YouTubeChannel).where(
                YouTubeChannel.id == channel_db_id,
                YouTubeChannel.organization_id == organization_id,
                YouTubeChannel.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if channel is None:
        raise ResourceNotFoundException("YouTubeChannel", str(channel_db_id))

    size_bytes = max(1, int(byte_length))
    session_row = YouTubeUploadSession(
        id=uuid.uuid4(),
        organization_id=organization_id,
        channel_db_id=channel.id,
        media_ref_token=f"ytm_{secrets.token_urlsafe(18)}",
        s3_key=s3_key,
        original_filename=filename[:255],
        mime_type=mime_type[:120],
        file_size_bytes=size_bytes,
        total_bytes=size_bytes,
        chunk_size_bytes=262144,
        upload_state=YouTubeUploadState.MEDIA_READY.value,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        completed_at=datetime.now(timezone.utc),
    )
    db.add(session_row)
    await db.flush()
    return session_row


async def list_upload_sessions(
    db: AsyncSession, tenant_context: TenantContext
) -> list[YouTubeUploadSession]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    rows = (
        (
            await db.execute(
                select(YouTubeUploadSession)
                .where(YouTubeUploadSession.organization_id == tenant_context.organization.id)
                .order_by(YouTubeUploadSession.created_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


# ── Video Creation, Resumable Upload Execution & 9-State Lifecycle ────────────


async def _execute_resumable_upload_for_video(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    video: YouTubeVideo,
) -> YouTubeVideo:
    if video.lifecycle_status in {
        YouTubeVideoLifecycleStatus.PUBLISHED.value,
        YouTubeVideoLifecycleStatus.CANCELLED.value,
    }:
        return video

    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=organization_id, channel_db_id=video.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_UPLOAD,), adapter)
    access_token = await _get_valid_access_token(
        db, organization_id=organization_id, connection=conn, adapter=adapter
    )
    if video.upload_session_id is None:
        raise ValidationException("Video requires an upload_session_id before YouTube upload.")
    session_row = (
        await db.execute(
            select(YouTubeUploadSession).where(
                YouTubeUploadSession.id == video.upload_session_id,
                YouTubeUploadSession.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if not session_row:
        raise ResourceNotFoundException("YouTubeUploadSession", str(video.upload_session_id))

    now = datetime.now(timezone.utc)
    video.last_attempt_at = now
    video.lifecycle_status = YouTubeVideoLifecycleStatus.UPLOADING.value
    await db.flush()

    upload_privacy = (
        YouTubePrivacyStatus.PRIVATE.value
        if (video.use_native_publish_at and video.scheduled_at is not None)
        else video.requested_privacy_status
    )
    publish_at_iso = (
        video.scheduled_at.astimezone(timezone.utc).isoformat()
        if (video.use_native_publish_at and video.scheduled_at is not None)
        else None
    )

    try:
        if session_row.resumable_session_uri_encrypted:
            session_uri = _decrypt_resumable_uri(
                organization_id=organization_id,
                session_id=session_row.id,
                envelope=session_row.resumable_session_uri_encrypted,
            )
        else:
            cost = await _check_daily_quota_budget(
                db,
                organization_id=organization_id,
                operation_name="videos.insert",
                is_upload=True,
            )
            session_uri = await adapter.initiate_video_upload(
                access_token=access_token,
                title=video.title,
                description=video.description,
                tags=list(video.tags_json or []),
                category_id=video.category_id,
                default_language=video.default_language,
                privacy_status=upload_privacy,
                publish_at_iso=publish_at_iso,
                made_for_kids=video.made_for_kids,
                file_size_bytes=session_row.total_bytes,
                mime_type=session_row.mime_type,
            )
            session_row.resumable_session_uri_encrypted = _encrypt_resumable_uri(
                organization_id=organization_id,
                session_id=session_row.id,
                uri=session_uri,
            )
            session_row.upload_state = YouTubeUploadState.INITIALIZED.value
            _record_sync_log(
                db,
                organization_id=organization_id,
                channel_db_id=channel.id,
                sync_type="VIDEO_UPLOAD_INIT",
                items_processed=1,
                quota_units_consumed=cost,
                upload_calls_consumed=1,
                details={"video_db_id": str(video.id)},
            )
            await db.flush()

        session_row.upload_state = YouTubeUploadState.UPLOADING.value
        session_row.attempt_count = (session_row.attempt_count or 0) + 1
        offset = max(0, int(session_row.bytes_uploaded or 0))
        total_bytes = max(1, int(session_row.total_bytes or 1))
        chunk_size = max(262144, int(session_row.chunk_size_bytes or 262144))
        last_result_payload: dict[str, Any] | None = None

        while offset < total_bytes:
            end_byte = min(offset + chunk_size - 1, total_bytes - 1)
            if adapter.sandbox_mode:
                chunk_bytes = b"0" * (end_byte - offset + 1)
            else:
                if not session_row.s3_key:
                    raise ValidationException("Upload session is missing object storage key.")
                _, chunk_bytes = await get_object_range(
                    session_row.s3_key, start_byte=offset, end_byte=end_byte
                )

            chunk_res = await adapter.upload_video_chunk(
                session_uri=session_uri,
                chunk_bytes=chunk_bytes,
                start_byte=offset,
                total_bytes=total_bytes,
                requested_privacy=upload_privacy,
                title=video.title,
            )
            offset = chunk_res.next_byte_offset
            session_row.bytes_uploaded = min(offset, total_bytes)
            video.upload_progress_pct = min(
                100, int((session_row.bytes_uploaded * 100) / total_bytes)
            )
            await db.flush()
            if chunk_res.completed:
                last_result_payload = chunk_res.video_payload or {}
                break

        session_row.upload_state = YouTubeUploadState.COMPLETED.value
        session_row.completed_at = datetime.now(timezone.utc)
        yt_vid_id = str((last_result_payload or {}).get("id") or "")
        if not yt_vid_id:
            raise YouTubeApiError(
                status_code=502,
                message="YouTube did not return a video ID upon upload completion.",
                reason="missing_video_id",
                retryable=True,
            )

        video.youtube_video_id = yt_vid_id
        video.watch_url = f"https://www.youtube.com/watch?v={yt_vid_id}"
        video.upload_progress_pct = 100
        # Never mark PUBLISHED merely because upload succeeded; transition to PROCESSING first!
        video.lifecycle_status = YouTubeVideoLifecycleStatus.PROCESSING.value
        video.processing_status = YouTubeProcessingStatus.PROCESSING.value
        video.privacy_status = str(
            ((last_result_payload or {}).get("status") or {}).get("privacyStatus") or upload_privacy
        )
        video.provider_response = dict(last_result_payload or {})
        await db.flush()

        # Verify actual processing & publication state immediately when possible
        await _sync_video_processing_internal(
            db,
            organization_id=organization_id,
            video=video,
            channel=channel,
            access_token=access_token,
            adapter=adapter,
        )
        return video

    except Exception as exc:
        video.retry_count = (video.retry_count or 0) + 1
        video.lifecycle_status = YouTubeVideoLifecycleStatus.FAILED.value
        video.sanitized_error = str(exc)[:450]
        session_row.upload_state = (
            YouTubeUploadState.RESUMABLE_PAUSED.value
            if getattr(exc, "retryable", False)
            else YouTubeUploadState.FAILED.value
        )
        session_row.last_error = str(exc)[:450]
        await db.flush()
        raise


async def _sync_video_processing_internal(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    video: YouTubeVideo,
    channel: YouTubeChannel,
    access_token: str,
    adapter: YouTubeAdapter,
) -> YouTubeVideo:
    if not video.youtube_video_id:
        return video
    cost = await _check_daily_quota_budget(
        db, organization_id=organization_id, operation_name="videos.list"
    )
    details = await adapter.get_video_status_and_details(
        access_token=access_token,
        youtube_video_id=video.youtube_video_id,
        fallback_privacy=video.privacy_status,
    )
    now = datetime.now(timezone.utc)
    video.last_synced_at = now
    if details:
        proc = details.get("processingDetails") or {}
        st = details.get("status") or {}
        stats = details.get("statistics") or {}
        raw_proc = str(proc.get("processingStatus") or "processing").upper()
        proc_map = {
            "PROCESSING": YouTubeProcessingStatus.PROCESSING.value,
            "SUCCEEDED": YouTubeProcessingStatus.SUCCEEDED.value,
            "FAILED": YouTubeProcessingStatus.FAILED.value,
            "TERMINATED": YouTubeProcessingStatus.TERMINATED.value,
        }
        video.processing_status = proc_map.get(raw_proc, YouTubeProcessingStatus.PROCESSING.value)
        video.processing_progress_json = dict(proc.get("processingProgress") or {})
        video.privacy_status = str(st.get("privacyStatus") or video.privacy_status)
        video.statistics_json = dict(stats)

        if video.processing_status in {
            YouTubeProcessingStatus.FAILED.value,
            YouTubeProcessingStatus.TERMINATED.value,
        }:
            video.lifecycle_status = YouTubeVideoLifecycleStatus.FAILED.value
            video.sanitized_error = (
                f"YouTube video processing ended with status={video.processing_status}."
            )
        elif video.processing_status == YouTubeProcessingStatus.SUCCEEDED.value:
            # If scheduled for future release via SocionAI or YouTube publishAt, respect SCHEDULED vs PUBLISHED
            if (
                video.scheduled_at is not None
                and video.scheduled_at > now
                and video.privacy_status == YouTubePrivacyStatus.PRIVATE.value
            ):
                video.lifecycle_status = YouTubeVideoLifecycleStatus.SCHEDULED.value
            else:
                video.lifecycle_status = YouTubeVideoLifecycleStatus.PUBLISHED.value
                video.published_at = video.published_at or now
        video.provider_response = details

    _record_sync_log(
        db,
        organization_id=organization_id,
        channel_db_id=channel.id,
        sync_type="VIDEO_STATUS_SYNC",
        items_processed=1,
        quota_units_consumed=cost,
        details={
            "youtube_video_id": video.youtube_video_id,
            "processing_status": video.processing_status,
        },
    )
    await db.flush()
    return video


async def create_youtube_video(
    db: AsyncSession,
    dto: YouTubeVideoCreateRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> YouTubeVideo:
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )

    if idempotency_key:
        existing = (
            await db.execute(
                select(YouTubeVideo).where(
                    YouTubeVideo.organization_id == org_id,
                    YouTubeVideo.idempotency_key == idempotency_key,
                    YouTubeVideo.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    channel, _, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=dto.channel_db_id
    )

    session_row: YouTubeUploadSession | None = None
    if dto.upload_session_id is not None or dto.media_ref_token:
        stmt = select(YouTubeUploadSession).where(YouTubeUploadSession.organization_id == org_id)
        if dto.upload_session_id is not None:
            stmt = stmt.where(YouTubeUploadSession.id == dto.upload_session_id)
        else:
            stmt = stmt.where(YouTubeUploadSession.media_ref_token == dto.media_ref_token)
        session_row = (await db.execute(stmt)).scalar_one_or_none()
        if session_row is None:
            raise ResourceNotFoundException(
                "YouTubeUploadSession", str(dto.upload_session_id or dto.media_ref_token)
            )
    elif dto.publish_immediately:
        raise ValidationException(
            "An upload_session_id or media_ref_token is required to publish a video."
        )

    cleaned = validate_video_metadata(
        title=dto.title,
        description=dto.description,
        tags=dto.tags,
        category_id=dto.category_id,
        default_language=dto.default_language,
        privacy_status=dto.privacy_status,
    )
    aware_sched, native_publish = validate_publish_schedule(
        scheduled_at=dto.scheduled_at,
        requested_privacy_status=str(cleaned["privacy_status"]),
        use_native_publish_at=dto.use_native_publish_at,
    )

    is_short = classify_short_candidate(
        aspect_ratio=dto.aspect_ratio, duration_seconds=dto.duration_seconds
    )

    if dto.publish_immediately:
        initial_status = YouTubeVideoLifecycleStatus.APPROVED.value
    elif aware_sched is not None and not dto.submit_for_approval:
        initial_status = YouTubeVideoLifecycleStatus.SCHEDULED.value
    elif dto.submit_for_approval:
        initial_status = YouTubeVideoLifecycleStatus.PENDING_APPROVAL.value
    else:
        initial_status = YouTubeVideoLifecycleStatus.DRAFT.value

    await _enforce_youtube_entitlement(
        db, organization_id=org_id, feature_key="youtube.videos.monthly", units=1, reserve=True
    )

    video = YouTubeVideo(
        id=uuid.uuid4(),
        organization_id=org_id,
        channel_db_id=channel.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        upload_session_id=session_row.id if session_row else None,
        title=str(cleaned["title"]),
        description=str(cleaned["description"]),
        tags_json=list(cleaned["tags"]),  # type: ignore[arg-type]
        category_id=str(cleaned["category_id"]),
        default_language=cleaned["default_language"],  # type: ignore[arg-type]
        made_for_kids=dto.made_for_kids,
        requested_privacy_status=str(cleaned["privacy_status"]),
        privacy_status=YouTubePrivacyStatus.PRIVATE.value
        if aware_sched
        else str(cleaned["privacy_status"]),
        lifecycle_status=initial_status,
        scheduled_at=aware_sched,
        use_native_publish_at=native_publish,
        is_short_candidate=is_short,
        aspect_ratio=dto.aspect_ratio,
        duration_seconds=dto.duration_seconds,
        idempotency_key=idempotency_key,
        created_by_user_id=tenant_context.user.id,
    )
    if initial_status in {
        YouTubeVideoLifecycleStatus.APPROVED.value,
        YouTubeVideoLifecycleStatus.SCHEDULED.value,
    }:
        video.approved_by_user_id = tenant_context.user.id
        video.approved_at = datetime.now(timezone.utc)
    db.add(video)
    await db.flush()

    should_upload_now = session_row is not None and (
        dto.publish_immediately or (native_publish and aware_sched is not None and dto.auto_upload)
    )
    if should_upload_now:
        await _execute_resumable_upload_for_video(db, organization_id=org_id, video=video)

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="youtube:video_created",
        resource_type="youtube_video",
        resource_id=str(video.id),
        payload={"lifecycle_status": video.lifecycle_status, "is_short_candidate": is_short},
    )
    await db.commit()
    await db.refresh(video)
    return video


async def _load_video_for_tenant(
    db: AsyncSession, organization_id: uuid.UUID, video_db_id: uuid.UUID
) -> YouTubeVideo:
    video = (
        await db.execute(
            select(YouTubeVideo).where(
                YouTubeVideo.id == video_db_id,
                YouTubeVideo.organization_id == organization_id,
                YouTubeVideo.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not video:
        raise ResourceNotFoundException("YouTubeVideo", str(video_db_id))
    return video


async def list_youtube_videos(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    channel_db_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    lifecycle_status: str | None = None,
) -> list[YouTubeVideo]:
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
        select(YouTubeVideo)
        .where(
            YouTubeVideo.organization_id == tenant_context.organization.id,
            YouTubeVideo.is_deleted.is_(False),
        )
        .order_by(YouTubeVideo.created_at.desc())
        .limit(100)
    )
    if channel_db_id is not None:
        stmt = stmt.where(YouTubeVideo.channel_db_id == channel_db_id)
    if business_id is not None:
        stmt = stmt.where(YouTubeVideo.business_id == business_id)
    if lifecycle_status:
        stmt = stmt.where(YouTubeVideo.lifecycle_status == lifecycle_status)
    return list((await db.execute(stmt)).scalars().all())


async def get_youtube_video_detail(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    return await _load_video_for_tenant(db, tenant_context.organization.id, video_db_id)


async def submit_youtube_video_for_approval(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    video = await _load_video_for_tenant(db, tenant_context.organization.id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if video.lifecycle_status not in {
        YouTubeVideoLifecycleStatus.DRAFT.value,
        YouTubeVideoLifecycleStatus.FAILED.value,
    }:
        raise ValidationException(
            f"Cannot submit video in '{video.lifecycle_status}' state for approval."
        )
    video.lifecycle_status = YouTubeVideoLifecycleStatus.PENDING_APPROVAL.value
    await db.commit()
    await db.refresh(video)
    return video


async def approve_youtube_video(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    video = await _load_video_for_tenant(db, tenant_context.organization.id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if video.lifecycle_status not in {
        YouTubeVideoLifecycleStatus.DRAFT.value,
        YouTubeVideoLifecycleStatus.PENDING_APPROVAL.value,
    }:
        raise ValidationException(f"Video in '{video.lifecycle_status}' state cannot be approved.")
    from app.modules.approvals.gatekeeper import enforce_legacy_channel_approve_gate

    await enforce_legacy_channel_approve_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=video.business_id,
        location_id=video.location_id,
        provider_key="youtube",
        entity_id=video.id,
    )
    video.approved_by_user_id = tenant_context.user.id
    video.approved_at = datetime.now(timezone.utc)
    video.lifecycle_status = (
        YouTubeVideoLifecycleStatus.SCHEDULED.value
        if video.scheduled_at is not None
        else YouTubeVideoLifecycleStatus.APPROVED.value
    )
    await db.commit()
    await db.refresh(video)
    return video


async def schedule_youtube_video(
    db: AsyncSession,
    video_db_id: uuid.UUID,
    dto: YouTubeVideoScheduleRequestDTO,
    tenant_context: TenantContext,
) -> YouTubeVideo:
    video = await _load_video_for_tenant(db, tenant_context.organization.id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if video.lifecycle_status in {
        YouTubeVideoLifecycleStatus.PUBLISHED.value,
        YouTubeVideoLifecycleStatus.CANCELLED.value,
    }:
        raise ValidationException("Published or cancelled videos cannot be rescheduled.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=video.business_id,
        location_id=video.location_id,
        provider_key="youtube",
        entity_id=video.id,
        explicit_status=video.lifecycle_status,
        actor_user_id=tenant_context.user.id,
        operation_name="youtube_schedule_video",
    )
    aware_dt, native_pub = validate_publish_schedule(
        scheduled_at=dto.scheduled_at,
        requested_privacy_status=dto.requested_privacy_status,
        use_native_publish_at=dto.use_native_publish_at,
    )
    video.scheduled_at = aware_dt
    video.requested_privacy_status = dto.requested_privacy_status.strip().lower()
    video.use_native_publish_at = native_pub
    video.lifecycle_status = YouTubeVideoLifecycleStatus.SCHEDULED.value
    video.approved_by_user_id = tenant_context.user.id
    video.approved_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(video)
    return video


async def publish_youtube_video_now(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    org_id = tenant_context.organization.id
    video = await _load_video_for_tenant(db, org_id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if video.lifecycle_status == YouTubeVideoLifecycleStatus.CANCELLED.value:
        raise ValidationException("Cancelled video cannot be published.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=org_id,
        business_id=video.business_id,
        location_id=video.location_id,
        provider_key="youtube",
        entity_id=video.id,
        explicit_status=video.lifecycle_status,
        actor_user_id=tenant_context.user.id,
        operation_name="youtube_publish_video_now",
    )
    video.approved_by_user_id = video.approved_by_user_id or tenant_context.user.id
    video.approved_at = video.approved_at or datetime.now(timezone.utc)

    # If already uploaded as private scheduled video, promote privacy via videos.update
    if video.youtube_video_id and video.privacy_status != video.requested_privacy_status:
        channel, conn, scopes = await _load_channel_with_connection(
            db, organization_id=org_id, channel_db_id=video.channel_db_id
        )
        adapter = _get_youtube_adapter()
        _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
        token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        cost = await _check_daily_quota_budget(
            db, organization_id=org_id, operation_name="videos.update"
        )
        await adapter.update_video_metadata(
            access_token=token,
            youtube_video_id=video.youtube_video_id,
            snippet={
                "title": video.title,
                "description": video.description,
                "categoryId": video.category_id,
                "tags": list(video.tags_json or []),
            },
            status_body={
                "privacyStatus": video.requested_privacy_status,
                "selfDeclaredMadeForKids": video.made_for_kids,
            },
        )
        video.privacy_status = video.requested_privacy_status
        video.lifecycle_status = YouTubeVideoLifecycleStatus.PUBLISHED.value
        video.published_at = datetime.now(timezone.utc)
        _record_sync_log(
            db,
            organization_id=org_id,
            channel_db_id=channel.id,
            sync_type="VIDEO_PUBLISH_TRANSITION",
            items_processed=1,
            quota_units_consumed=cost,
        )
    else:
        await _execute_resumable_upload_for_video(db, organization_id=org_id, video=video)

    await db.commit()
    await db.refresh(video)
    return video


async def retry_youtube_video(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    video = await _load_video_for_tenant(db, tenant_context.organization.id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if video.lifecycle_status != YouTubeVideoLifecycleStatus.FAILED.value:
        raise ValidationException("Only FAILED videos can be retried.")
    from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

    await enforce_channel_publish_gate(
        db,
        organization_id=tenant_context.organization.id,
        business_id=video.business_id,
        location_id=video.location_id,
        provider_key="youtube",
        entity_id=video.id,
        explicit_status=video.lifecycle_status,
        actor_user_id=tenant_context.user.id,
        operation_name="youtube_retry_video",
    )
    await _execute_resumable_upload_for_video(
        db, organization_id=tenant_context.organization.id, video=video
    )
    await db.commit()
    await db.refresh(video)
    return video


async def cancel_youtube_video(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    video = await _load_video_for_tenant(db, tenant_context.organization.id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if video.lifecycle_status == YouTubeVideoLifecycleStatus.PUBLISHED.value:
        raise ValidationException(
            "Published YouTube videos cannot be cancelled; use explicit confirmed deletion instead."
        )
    video.lifecycle_status = YouTubeVideoLifecycleStatus.CANCELLED.value
    if video.upload_session_id is not None:
        sess = (
            await db.execute(
                select(YouTubeUploadSession).where(
                    YouTubeUploadSession.id == video.upload_session_id,
                    YouTubeUploadSession.organization_id == tenant_context.organization.id,
                )
            )
        ).scalar_one_or_none()
        if sess:
            sess.upload_state = YouTubeUploadState.CANCELLED.value
    await db.commit()
    await db.refresh(video)
    return video


async def refresh_youtube_video_processing_status(
    db: AsyncSession, video_db_id: uuid.UUID, tenant_context: TenantContext
) -> YouTubeVideo:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    org_id = tenant_context.organization.id
    video = await _load_video_for_tenant(db, org_id, video_db_id)
    if not video.youtube_video_id:
        raise ValidationException("Video has not been uploaded to YouTube yet.")
    channel, conn, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=video.channel_db_id
    )
    adapter = _get_youtube_adapter()
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    await _sync_video_processing_internal(
        db,
        organization_id=org_id,
        video=video,
        channel=channel,
        access_token=token,
        adapter=adapter,
    )
    await db.commit()
    await db.refresh(video)
    return video


async def update_youtube_video_metadata(
    db: AsyncSession,
    video_db_id: uuid.UUID,
    dto: YouTubeVideoUpdateRequestDTO,
    tenant_context: TenantContext,
) -> YouTubeVideo:
    org_id = tenant_context.organization.id
    video = await _load_video_for_tenant(db, org_id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )

    new_title = dto.title if dto.title is not None else video.title
    new_desc = dto.description if dto.description is not None else video.description
    new_tags = dto.tags if dto.tags is not None else list(video.tags_json or [])
    new_cat = dto.category_id if dto.category_id is not None else video.category_id
    new_lang = dto.default_language if dto.default_language is not None else video.default_language
    new_priv = (
        dto.privacy_status if dto.privacy_status is not None else video.requested_privacy_status
    )
    new_kids = dto.made_for_kids if dto.made_for_kids is not None else video.made_for_kids

    cleaned = validate_video_metadata(
        title=new_title,
        description=new_desc,
        tags=new_tags,
        category_id=new_cat,
        default_language=new_lang,
        privacy_status=new_priv,
    )

    if dto.scheduled_at is not None or dto.use_native_publish_at is not None:
        sched, nat = validate_publish_schedule(
            scheduled_at=dto.scheduled_at or video.scheduled_at,
            requested_privacy_status=str(cleaned["privacy_status"]),
            use_native_publish_at=(
                dto.use_native_publish_at
                if dto.use_native_publish_at is not None
                else video.use_native_publish_at
            ),
        )
        video.scheduled_at = sched
        video.use_native_publish_at = nat

    video.title = str(cleaned["title"])
    video.description = str(cleaned["description"])
    video.tags_json = list(cleaned["tags"])  # type: ignore[arg-type]
    video.category_id = str(cleaned["category_id"])
    video.default_language = cleaned["default_language"]  # type: ignore[arg-type]
    video.made_for_kids = new_kids
    video.requested_privacy_status = str(cleaned["privacy_status"])

    if video.youtube_video_id:
        channel, conn, scopes = await _load_channel_with_connection(
            db, organization_id=org_id, channel_db_id=video.channel_db_id
        )
        adapter = _get_youtube_adapter()
        _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
        token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        cost = await _check_daily_quota_budget(
            db, organization_id=org_id, operation_name="videos.update"
        )
        snippet: dict[str, Any] = {
            "title": video.title,
            "description": video.description,
            "categoryId": video.category_id,
            "tags": list(video.tags_json or []),
        }
        if video.default_language:
            snippet["defaultLanguage"] = video.default_language
        status_body: dict[str, Any] = {
            "privacyStatus": str(cleaned["privacy_status"]),
            "selfDeclaredMadeForKids": video.made_for_kids,
        }
        if (
            video.use_native_publish_at
            and video.scheduled_at
            and status_body["privacyStatus"] == "private"
        ):
            status_body["publishAt"] = video.scheduled_at.astimezone(timezone.utc).isoformat()

        resp = await adapter.update_video_metadata(
            access_token=token,
            youtube_video_id=video.youtube_video_id,
            snippet=snippet,
            status_body=status_body,
        )
        video.privacy_status = str(cleaned["privacy_status"])
        video.provider_response = resp
        _record_sync_log(
            db,
            organization_id=org_id,
            channel_db_id=channel.id,
            sync_type="VIDEO_METADATA_UPDATE",
            items_processed=1,
            quota_units_consumed=cost,
        )

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=video.business_id,
        actor_user_id=tenant_context.user.id,
        action="youtube:video_updated",
        resource_type="youtube_video",
        resource_id=str(video.id),
    )
    await db.commit()
    await db.refresh(video)
    return video


async def delete_youtube_video(
    db: AsyncSession,
    video_db_id: uuid.UUID,
    tenant_context: TenantContext,
    *,
    confirm: bool,
) -> dict[str, Any]:
    if not confirm:
        raise ValidationException(
            "Explicit user confirmation (confirm=true) is required to permanently delete a YouTube video."
        )
    org_id = tenant_context.organization.id
    video = await _load_video_for_tenant(db, org_id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )

    if video.youtube_video_id:
        channel, conn, scopes = await _load_channel_with_connection(
            db, organization_id=org_id, channel_db_id=video.channel_db_id
        )
        adapter = _get_youtube_adapter()
        _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
        token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        cost = await _check_daily_quota_budget(
            db, organization_id=org_id, operation_name="videos.delete"
        )
        await adapter.delete_video(access_token=token, youtube_video_id=video.youtube_video_id)
        _record_sync_log(
            db,
            organization_id=org_id,
            channel_db_id=channel.id,
            sync_type="VIDEO_DELETE",
            items_processed=1,
            quota_units_consumed=cost,
        )

    video.is_deleted = True
    video.deleted_at = datetime.now(timezone.utc)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        business_id=video.business_id,
        actor_user_id=tenant_context.user.id,
        action="youtube:video_deleted",
        resource_type="youtube_video",
        resource_id=str(video.id),
        payload={"youtube_video_id": video.youtube_video_id},
    )
    await db.commit()
    return {"id": str(video.id), "deleted": True, "youtube_video_id": video.youtube_video_id}


async def upload_youtube_thumbnail(
    db: AsyncSession,
    video_db_id: uuid.UUID,
    dto: YouTubeThumbnailUploadRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    video = await _load_video_for_tenant(db, org_id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if not video.youtube_video_id:
        raise ValidationException("Video must be uploaded before setting a custom thumbnail.")
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=video.channel_db_id
    )
    if not channel.is_verified_for_custom_thumbnails:
        raise ValidationException(
            "YouTube channel must complete phone/intermediate feature verification for custom thumbnails."
        )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_UPLOAD,), adapter)
    mime_type, warning = validate_thumbnail_spec(
        mime_type=dto.mime_type, file_size_bytes=dto.file_size_bytes
    )
    image_bytes = (
        base64.b64decode(dto.image_base64)
        if dto.image_base64
        else b"\xff\xd8\xff\xe0socionai-thumb"
    )
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="thumbnails.set"
    )
    res = await adapter.set_thumbnail(
        access_token=token,
        youtube_video_id=video.youtube_video_id,
        image_bytes=image_bytes,
        mime_type=mime_type,
    )
    items = res.get("items") or []
    thumb_url = (
        ((items[0].get("high") or items[0].get("default") or {}).get("url"))
        if items and isinstance(items[0], dict)
        else None
    )
    video.thumbnail_uploaded = True
    video.thumbnail_url = thumb_url
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="THUMBNAIL_SET",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    return {
        "video_db_id": str(video.id),
        "thumbnail_uploaded": True,
        "thumbnail_url": thumb_url,
        "warning": warning,
    }


async def upload_youtube_caption(
    db: AsyncSession,
    video_db_id: uuid.UUID,
    dto: YouTubeCaptionUploadRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    video = await _load_video_for_tenant(db, org_id, video_db_id)
    await authorize_business_access(
        db,
        tenant_context=tenant_context,
        business_id=video.business_id,
        location_id=video.location_id,
        permission=Permission.POSTS_PUBLISH.value,
    )
    if not video.youtube_video_id:
        raise ValidationException("Video must be uploaded before attaching captions.")
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=video.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
    caption_bytes = dto.content_text.encode("utf-8")
    lang, name, mime_type = validate_caption_spec(
        language=dto.language,
        name=dto.name,
        mime_type=dto.mime_type,
        file_size_bytes=len(caption_bytes),
    )
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="captions.insert"
    )
    created = await adapter.insert_caption(
        access_token=token,
        youtube_video_id=video.youtube_video_id,
        language=lang,
        name=name,
        is_draft=dto.is_draft,
        caption_bytes=caption_bytes,
        mime_type=mime_type,
    )
    track = {
        "id": str(created.get("id") or ""),
        "language": lang,
        "name": name,
        "is_draft": dto.is_draft,
    }
    tracks = list(video.caption_tracks_json or [])
    tracks.append(track)
    video.caption_tracks_json = tracks
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="CAPTION_INSERT",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    return track


async def dispatch_due_scheduled_videos_for_org(
    db: AsyncSession, organization_id: uuid.UUID
) -> dict[str, int]:
    """Executed by Celery Beat to release SocionAI-scheduled videos and poll PROCESSING videos."""
    now = datetime.now(timezone.utc)
    due_videos = list(
        (
            await db.execute(
                select(YouTubeVideo).where(
                    YouTubeVideo.organization_id == organization_id,
                    YouTubeVideo.is_deleted.is_(False),
                    YouTubeVideo.lifecycle_status == YouTubeVideoLifecycleStatus.SCHEDULED.value,
                    YouTubeVideo.scheduled_at <= now,
                )
            )
        )
        .scalars()
        .all()
    )
    dispatched = 0
    failed = 0
    for video in due_videos:
        from app.core.exceptions import ConflictException
        from app.modules.approvals.gatekeeper import enforce_channel_publish_gate

        try:
            await enforce_channel_publish_gate(
                db,
                organization_id=organization_id,
                business_id=video.business_id,
                location_id=video.location_id,
                provider_key="youtube",
                entity_id=video.id,
                explicit_status=video.lifecycle_status,
                operation_name="youtube_scheduled_worker_dispatch",
            )
            if not video.youtube_video_id:
                await _execute_resumable_upload_for_video(
                    db, organization_id=organization_id, video=video
                )
            elif video.privacy_status != video.requested_privacy_status:
                channel, conn, _ = await _load_channel_with_connection(
                    db, organization_id=organization_id, channel_db_id=video.channel_db_id
                )
                adapter = _get_youtube_adapter()
                token = await _get_valid_access_token(
                    db, organization_id=organization_id, connection=conn, adapter=adapter
                )
                await adapter.update_video_metadata(
                    access_token=token,
                    youtube_video_id=video.youtube_video_id,
                    snippet={
                        "title": video.title,
                        "description": video.description,
                        "categoryId": video.category_id,
                        "tags": list(video.tags_json or []),
                    },
                    status_body={
                        "privacyStatus": video.requested_privacy_status,
                        "selfDeclaredMadeForKids": video.made_for_kids,
                    },
                )
                video.privacy_status = video.requested_privacy_status
                video.lifecycle_status = YouTubeVideoLifecycleStatus.PUBLISHED.value
                video.published_at = now
            dispatched += 1
        except ConflictException:
            video.lifecycle_status = YouTubeVideoLifecycleStatus.PENDING_APPROVAL.value
            failed += 1
        except Exception:
            failed += 1

    processing_videos = list(
        (
            await db.execute(
                select(YouTubeVideo).where(
                    YouTubeVideo.organization_id == organization_id,
                    YouTubeVideo.is_deleted.is_(False),
                    YouTubeVideo.lifecycle_status == YouTubeVideoLifecycleStatus.PROCESSING.value,
                    YouTubeVideo.youtube_video_id.is_not(None),
                )
            )
        )
        .scalars()
        .all()
    )
    proc_updated = 0
    for pv in processing_videos:
        try:
            channel, conn, _ = await _load_channel_with_connection(
                db, organization_id=organization_id, channel_db_id=pv.channel_db_id
            )
            adapter = _get_youtube_adapter()
            token = await _get_valid_access_token(
                db, organization_id=organization_id, connection=conn, adapter=adapter
            )
            await _sync_video_processing_internal(
                db,
                organization_id=organization_id,
                video=pv,
                channel=channel,
                access_token=token,
                adapter=adapter,
            )
            proc_updated += 1
        except Exception:
            continue

    await db.commit()
    return {"dispatched": dispatched, "failed": failed, "processing_checked": proc_updated}


# ── Comments & Manual Engagement (Zero Auto-Publish AI) ──────────────────────


async def sync_youtube_comments(
    db: AsyncSession, dto: YouTubeCommentSyncRequestDTO, tenant_context: TenantContext
) -> list[YouTubeComment]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    org_id = tenant_context.organization.id
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=dto.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_READONLY,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )

    yt_video_id: str | None = None
    video_row: YouTubeVideo | None = None
    if dto.video_db_id is not None:
        video_row = await _load_video_for_tenant(db, org_id, dto.video_db_id)
        yt_video_id = video_row.youtube_video_id

    biz_map = (
        await db.execute(
            select(YouTubeBusinessMapping)
            .where(
                YouTubeBusinessMapping.organization_id == org_id,
                YouTubeBusinessMapping.channel_db_id == channel.id,
                YouTubeBusinessMapping.is_active.is_(True),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    default_biz_id = (
        video_row.business_id if video_row else (biz_map.business_id if biz_map else None)
    )

    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="commentThreads.list"
    )
    threads = await adapter.list_comment_threads(
        access_token=token, channel_id=channel.channel_id, video_id=yt_video_id
    )
    upserted: list[YouTubeComment] = []

    for th in threads:
        th_snip = th.get("snippet") or {}
        top = th_snip.get("topLevelComment") or {}
        vid_str = str(th_snip.get("videoId") or yt_video_id or "")
        if not video_row and vid_str:
            linked_vid = (
                await db.execute(
                    select(YouTubeVideo).where(
                        YouTubeVideo.organization_id == org_id,
                        YouTubeVideo.youtube_video_id == vid_str,
                    )
                )
            ).scalar_one_or_none()
        else:
            linked_vid = video_row

        comments_to_store: list[tuple[dict[str, Any], bool, str | None]] = [
            (top, True, None),
        ]
        for rep in (th.get("replies") or {}).get("comments") or []:
            comments_to_store.append((rep, False, str(top.get("id") or th.get("id") or "")))

        for c_obj, is_top, parent_id in comments_to_store:
            cid = str(c_obj.get("id") or "")
            if not cid:
                continue
            cs = c_obj.get("snippet") or {}
            row = (
                await db.execute(
                    select(YouTubeComment).where(
                        YouTubeComment.organization_id == org_id,
                        YouTubeComment.channel_db_id == channel.id,
                        YouTubeComment.youtube_comment_id == cid,
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                row = YouTubeComment(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    channel_db_id=channel.id,
                    video_db_id=linked_vid.id if linked_vid else None,
                    business_id=linked_vid.business_id if linked_vid else default_biz_id,
                    youtube_video_id=vid_str,
                    youtube_comment_id=cid,
                    youtube_thread_id=str(th.get("id") or cid),
                    parent_comment_id=parent_id,
                    is_top_level=is_top,
                    author_display_name=str(cs.get("authorDisplayName") or "YouTube Viewer"),
                    text_display=str(cs.get("textDisplay") or cs.get("textOriginal") or ""),
                    text_original=str(cs.get("textOriginal") or cs.get("textDisplay") or ""),
                )
                db.add(row)

            row.is_deleted = False
            row.author_channel_id = (cs.get("authorChannelId") or {}).get("value")
            row.author_profile_image_url = cs.get("authorProfileImageUrl")
            row.text_display = str(cs.get("textDisplay") or cs.get("textOriginal") or "")
            row.text_original = str(cs.get("textOriginal") or cs.get("textDisplay") or "")
            row.like_count = int(cs.get("likeCount") or 0)
            row.reply_count = int(th_snip.get("totalReplyCount") or 0) if is_top else 0
            row.moderation_status = str(cs.get("moderationStatus") or "published")
            row.can_reply = bool(th_snip.get("canReply", True))
            row.published_at_remote = _parse_iso_dt(cs.get("publishedAt"))
            row.updated_at_remote = _parse_iso_dt(cs.get("updatedAt"))
            row.raw_payload = c_obj
            await db.flush()
            upserted.append(row)

    await db.flush()
    from app.modules.inbox.normalizer import project_youtube_comment

    for yt_cmt in upserted:
        await project_youtube_comment(db, comment=yt_cmt)

    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="COMMENTS_SYNC",
        items_processed=len(upserted),
        quota_units_consumed=cost,
    )
    await db.commit()
    return upserted


async def list_youtube_comments(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    channel_db_id: uuid.UUID | None = None,
    video_db_id: uuid.UUID | None = None,
) -> list[YouTubeComment]:
    if not tenant_context.has_permission(Permission.COMMENTS_VIEW.value):
        raise PermissionDeniedException(Permission.COMMENTS_VIEW.value)
    stmt = (
        select(YouTubeComment)
        .where(
            YouTubeComment.organization_id == tenant_context.organization.id,
            YouTubeComment.is_deleted.is_(False),
        )
        .order_by(YouTubeComment.created_at.desc())
        .limit(100)
    )
    if channel_db_id is not None:
        stmt = stmt.where(YouTubeComment.channel_db_id == channel_db_id)
    if video_db_id is not None:
        stmt = stmt.where(YouTubeComment.video_db_id == video_db_id)
    return list((await db.execute(stmt)).scalars().all())


async def reply_to_youtube_comment(
    db: AsyncSession,
    comment_db_id: uuid.UUID,
    dto: YouTubeCommentReplyRequestDTO,
    tenant_context: TenantContext,
) -> YouTubeComment:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)
    if not dto.manual_confirm:
        raise ValidationException(
            "Explicit manual human confirmation (manual_confirm=true) is required; auto-published AI replies are forbidden."
        )
    org_id = tenant_context.organization.id
    parent = (
        await db.execute(
            select(YouTubeComment).where(
                YouTubeComment.id == comment_db_id,
                YouTubeComment.organization_id == org_id,
                YouTubeComment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not parent:
        raise ResourceNotFoundException("YouTubeComment", str(comment_db_id))
    if not parent.can_reply:
        raise ValidationException("Replies are disabled for this comment thread.")

    reply_text = validate_comment_reply(text=dto.reply_text)
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=parent.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="comments.insert"
    )
    parent_external_id = parent.youtube_thread_id or parent.youtube_comment_id
    created = await adapter.reply_to_comment(
        access_token=token, parent_comment_id=parent_external_id, text_original=reply_text
    )
    snip = created.get("snippet") or {}
    now = datetime.now(timezone.utc)
    reply_row = YouTubeComment(
        id=uuid.uuid4(),
        organization_id=org_id,
        channel_db_id=parent.channel_db_id,
        video_db_id=parent.video_db_id,
        business_id=parent.business_id,
        youtube_video_id=parent.youtube_video_id,
        youtube_comment_id=str(created.get("id") or uuid.uuid4()),
        youtube_thread_id=parent_external_id,
        parent_comment_id=parent_external_id,
        is_top_level=False,
        author_display_name=str(snip.get("authorDisplayName") or channel.title),
        text_display=str(snip.get("textDisplay") or reply_text),
        text_original=str(snip.get("textOriginal") or reply_text),
        moderation_status=str(snip.get("moderationStatus") or "published"),
        can_reply=False,
        published_at_remote=now,
        last_replied_by_user_id=tenant_context.user.id,
        last_replied_at=now,
        raw_payload=created,
    )
    parent.reply_count = (parent.reply_count or 0) + 1
    parent.last_replied_by_user_id = tenant_context.user.id
    parent.last_replied_at = now
    db.add(reply_row)
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="COMMENT_REPLY",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    await db.refresh(reply_row)
    return reply_row


async def moderate_youtube_comment(
    db: AsyncSession,
    comment_db_id: uuid.UUID,
    dto: YouTubeCommentModerationRequestDTO,
    tenant_context: TenantContext,
) -> YouTubeComment:
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)
    org_id = tenant_context.organization.id
    row = (
        await db.execute(
            select(YouTubeComment).where(
                YouTubeComment.id == comment_db_id,
                YouTubeComment.organization_id == org_id,
                YouTubeComment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise ResourceNotFoundException("YouTubeComment", str(comment_db_id))

    mod_status, ban_author = validate_comment_moderation(
        moderation_status=dto.moderation_status, ban_author=dto.ban_author
    )
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=row.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="comments.setModerationStatus"
    )
    await adapter.set_comment_moderation_status(
        access_token=token,
        comment_id=row.youtube_comment_id,
        moderation_status=mod_status,
        ban_author=ban_author,
    )
    row.moderation_status = mod_status
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="COMMENT_MODERATE",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    await db.refresh(row)
    return row


async def generate_ai_comment_suggestion(
    db: AsyncSession,
    comment_db_id: uuid.UUID,
    tone: str,
    tenant_context: TenantContext,
) -> YouTubeComment:
    """
    Stores a human-reviewable AI draft suggestion on YouTubeComment without publishing.
    """
    if not tenant_context.has_permission(Permission.COMMENTS_MODERATE.value):
        raise PermissionDeniedException(Permission.COMMENTS_MODERATE.value)
    org_id = tenant_context.organization.id
    row = (
        await db.execute(
            select(YouTubeComment).where(
                YouTubeComment.id == comment_db_id,
                YouTubeComment.organization_id == org_id,
                YouTubeComment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise ResourceNotFoundException("YouTubeComment", str(comment_db_id))
    row.ai_suggested_reply = (
        f"[{tone.title()} Draft - Approval Required] Thank you {row.author_display_name} "
        f"for engaging with our video! We appreciate your feedback."
    )
    await db.commit()
    await db.refresh(row)
    return row


# ── Playlist Management ───────────────────────────────────────────────────────


async def sync_youtube_playlists(
    db: AsyncSession, channel_db_id: uuid.UUID, tenant_context: TenantContext
) -> list[YouTubePlaylist]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    org_id = tenant_context.organization.id
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_READONLY,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="playlists.list"
    )
    raw_lists = await adapter.list_playlists(access_token=token)
    now = datetime.now(timezone.utc)
    out: list[YouTubePlaylist] = []
    for pl in raw_lists:
        plid = str(pl.get("id") or "")
        if not plid:
            continue
        snip = pl.get("snippet") or {}
        st = pl.get("status") or {}
        cd = pl.get("contentDetails") or {}
        thumb = ((snip.get("thumbnails") or {}).get("high") or {}).get("url")
        row = (
            await db.execute(
                select(YouTubePlaylist).where(
                    YouTubePlaylist.organization_id == org_id,
                    YouTubePlaylist.channel_db_id == channel.id,
                    YouTubePlaylist.youtube_playlist_id == plid,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            row = YouTubePlaylist(
                id=uuid.uuid4(),
                organization_id=org_id,
                channel_db_id=channel.id,
                youtube_playlist_id=plid,
                title=str(snip.get("title") or "Untitled Playlist"),
            )
            db.add(row)
        row.is_deleted = False
        row.title = str(snip.get("title") or row.title)
        row.description = snip.get("description")
        row.privacy_status = str(st.get("privacyStatus") or "public")
        row.item_count = int(cd.get("itemCount") or 0)
        row.thumbnail_url = thumb
        row.default_language = snip.get("defaultLanguage")
        row.published_at = _parse_iso_dt(snip.get("publishedAt"))
        row.last_synced_at = now
        row.raw_metadata = pl
        await db.flush()
        out.append(row)

    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="PLAYLISTS_SYNC",
        items_processed=len(out),
        quota_units_consumed=cost,
    )
    await db.commit()
    return out


async def list_youtube_playlists(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    channel_db_id: uuid.UUID | None = None,
) -> list[YouTubePlaylist]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    stmt = (
        select(YouTubePlaylist)
        .where(
            YouTubePlaylist.organization_id == tenant_context.organization.id,
            YouTubePlaylist.is_deleted.is_(False),
        )
        .order_by(YouTubePlaylist.created_at.desc())
    )
    if channel_db_id is not None:
        stmt = stmt.where(YouTubePlaylist.channel_db_id == channel_db_id)
    return list((await db.execute(stmt)).scalars().all())


async def create_youtube_playlist(
    db: AsyncSession, dto: YouTubePlaylistCreateRequestDTO, tenant_context: TenantContext
) -> YouTubePlaylist:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=dto.channel_db_id
    )
    title, desc, privacy = validate_playlist_payload(
        title=dto.title, description=dto.description, privacy_status=dto.privacy_status
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="playlists.insert"
    )
    created = await adapter.create_playlist(
        access_token=token, title=title, description=desc, privacy_status=privacy
    )
    now = datetime.now(timezone.utc)
    row = YouTubePlaylist(
        id=uuid.uuid4(),
        organization_id=org_id,
        channel_db_id=channel.id,
        youtube_playlist_id=str(created.get("id") or f"PL_{uuid.uuid4().hex[:10]}"),
        title=title,
        description=desc,
        privacy_status=privacy,
        item_count=0,
        published_at=now,
        last_synced_at=now,
        raw_metadata=created,
    )
    db.add(row)
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="PLAYLIST_CREATE",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    await db.refresh(row)
    return row


async def update_youtube_playlist(
    db: AsyncSession,
    playlist_db_id: uuid.UUID,
    dto: YouTubePlaylistUpdateRequestDTO,
    tenant_context: TenantContext,
) -> YouTubePlaylist:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    row = (
        await db.execute(
            select(YouTubePlaylist).where(
                YouTubePlaylist.id == playlist_db_id,
                YouTubePlaylist.organization_id == org_id,
                YouTubePlaylist.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise ResourceNotFoundException("YouTubePlaylist", str(playlist_db_id))
    title, desc, privacy = validate_playlist_payload(
        title=dto.title, description=dto.description, privacy_status=dto.privacy_status
    )
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=row.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="playlists.update"
    )
    updated = await adapter.update_playlist(
        access_token=token,
        playlist_id=row.youtube_playlist_id,
        title=title,
        description=desc,
        privacy_status=privacy,
    )
    row.title = title
    row.description = desc
    row.privacy_status = privacy
    row.raw_metadata = updated
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="PLAYLIST_UPDATE",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    await db.refresh(row)
    return row


async def list_youtube_playlist_items(
    db: AsyncSession, playlist_db_id: uuid.UUID, tenant_context: TenantContext
) -> list[YouTubePlaylistItem]:
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)
    org_id = tenant_context.organization.id
    pl = (
        await db.execute(
            select(YouTubePlaylist).where(
                YouTubePlaylist.id == playlist_db_id,
                YouTubePlaylist.organization_id == org_id,
                YouTubePlaylist.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not pl:
        raise ResourceNotFoundException("YouTubePlaylist", str(playlist_db_id))
    rows = (
        (
            await db.execute(
                select(YouTubePlaylistItem)
                .where(
                    YouTubePlaylistItem.organization_id == org_id,
                    YouTubePlaylistItem.playlist_db_id == pl.id,
                )
                .order_by(YouTubePlaylistItem.position.asc())
            )
        )
        .scalars()
        .all()
    )
    if rows:
        return list(rows)

    channel, conn, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=pl.channel_db_id
    )
    adapter = _get_youtube_adapter()
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="playlistItems.list"
    )
    remote_items = await adapter.list_playlist_items(
        access_token=token, playlist_id=pl.youtube_playlist_id
    )
    out: list[YouTubePlaylistItem] = []
    for item in remote_items:
        snip = item.get("snippet") or {}
        vid_id = str((snip.get("resourceId") or {}).get("videoId") or "")
        ext_item_id = str(item.get("id") or "")
        if not ext_item_id or not vid_id:
            continue
        pi = YouTubePlaylistItem(
            id=uuid.uuid4(),
            organization_id=org_id,
            playlist_db_id=pl.id,
            youtube_playlist_item_id=ext_item_id,
            youtube_video_id=vid_id,
            position=int(snip.get("position") or 0),
            title=snip.get("title"),
            added_at=_parse_iso_dt(snip.get("publishedAt")),
            raw_metadata=item,
        )
        db.add(pi)
        out.append(pi)
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="PLAYLIST_ITEMS_SYNC",
        items_processed=len(out),
        quota_units_consumed=cost,
    )
    await db.commit()
    return out


async def add_youtube_playlist_item(
    db: AsyncSession,
    playlist_db_id: uuid.UUID,
    dto: YouTubePlaylistItemAddRequestDTO,
    tenant_context: TenantContext,
) -> YouTubePlaylistItem:
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    pl = (
        await db.execute(
            select(YouTubePlaylist).where(
                YouTubePlaylist.id == playlist_db_id,
                YouTubePlaylist.organization_id == org_id,
                YouTubePlaylist.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if not pl:
        raise ResourceNotFoundException("YouTubePlaylist", str(playlist_db_id))
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=pl.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    cost = await _check_daily_quota_budget(
        db, organization_id=org_id, operation_name="playlistItems.insert"
    )
    created = await adapter.add_playlist_item(
        access_token=token,
        playlist_id=pl.youtube_playlist_id,
        youtube_video_id=dto.youtube_video_id,
        position=dto.position,
    )
    snip = created.get("snippet") or {}
    linked_vid = (
        await db.execute(
            select(YouTubeVideo).where(
                YouTubeVideo.organization_id == org_id,
                YouTubeVideo.youtube_video_id == dto.youtube_video_id,
            )
        )
    ).scalar_one_or_none()
    item = YouTubePlaylistItem(
        id=uuid.uuid4(),
        organization_id=org_id,
        playlist_db_id=pl.id,
        video_db_id=linked_vid.id if linked_vid else None,
        youtube_playlist_item_id=str(created.get("id") or f"PLI_{uuid.uuid4().hex[:10]}"),
        youtube_video_id=dto.youtube_video_id,
        position=int(snip.get("position") or dto.position or 0),
        title=snip.get("title") or (linked_vid.title if linked_vid else None),
        added_at=datetime.now(timezone.utc),
        raw_metadata=created,
    )
    pl.item_count = (pl.item_count or 0) + 1
    db.add(item)
    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="PLAYLIST_ITEM_ADD",
        items_processed=1,
        quota_units_consumed=cost,
    )
    await db.commit()
    await db.refresh(item)
    return item


async def remove_youtube_playlist_item(
    db: AsyncSession,
    playlist_db_id: uuid.UUID,
    item_db_id: uuid.UUID,
    tenant_context: TenantContext,
    *,
    confirm: bool,
) -> dict[str, Any]:
    if not confirm:
        raise ValidationException(
            "Explicit confirmation (confirm=true) is required to remove a video from a playlist."
        )
    if not tenant_context.has_permission(Permission.POSTS_PUBLISH.value):
        raise PermissionDeniedException(Permission.POSTS_PUBLISH.value)
    org_id = tenant_context.organization.id
    item = (
        await db.execute(
            select(YouTubePlaylistItem).where(
                YouTubePlaylistItem.id == item_db_id,
                YouTubePlaylistItem.playlist_db_id == playlist_db_id,
                YouTubePlaylistItem.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not item:
        raise ResourceNotFoundException("YouTubePlaylistItem", str(item_db_id))
    pl = (
        await db.execute(
            select(YouTubePlaylist).where(
                YouTubePlaylist.id == playlist_db_id,
                YouTubePlaylist.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if pl:
        channel, conn, scopes = await _load_channel_with_connection(
            db, organization_id=org_id, channel_db_id=pl.channel_db_id
        )
        adapter = _get_youtube_adapter()
        _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_FORCE_SSL,), adapter)
        token = await _get_valid_access_token(
            db, organization_id=org_id, connection=conn, adapter=adapter
        )
        cost = await _check_daily_quota_budget(
            db, organization_id=org_id, operation_name="playlistItems.delete"
        )
        await adapter.remove_playlist_item(
            access_token=token, playlist_item_id=item.youtube_playlist_item_id
        )
        pl.item_count = max(0, (pl.item_count or 0) - 1)
        _record_sync_log(
            db,
            organization_id=org_id,
            channel_db_id=channel.id,
            sync_type="PLAYLIST_ITEM_REMOVE",
            items_processed=1,
            quota_units_consumed=cost,
        )

    await db.delete(item)
    await db.commit()
    return {"removed": True, "item_db_id": str(item_db_id)}


# ── YouTube Analytics API v2 Reporting ────────────────────────────────────────


async def query_youtube_analytics(
    db: AsyncSession, dto: YouTubeAnalyticsQueryRequestDTO, tenant_context: TenantContext
) -> list[YouTubeAnalyticsRecord]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    await _enforce_youtube_entitlement(
        db, organization_id=org_id, feature_key="youtube.analytics.read"
    )
    channel, conn, scopes = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=dto.channel_db_id
    )
    adapter = _get_youtube_adapter()
    _enforce_channel_scopes(channel, scopes, (YOUTUBE_SCOPE_ANALYTICS_READONLY,), adapter)

    query_metrics, query_dims, unavailable = validate_analytics_query(
        start_date=dto.start_date,
        end_date=dto.end_date,
        metrics=dto.metrics,
        dimensions=dto.dimensions,
    )
    yt_video_id: str | None = None
    if dto.video_db_id is not None:
        v = await _load_video_for_tenant(db, org_id, dto.video_db_id)
        yt_video_id = v.youtube_video_id

    token = await _get_valid_access_token(
        db, organization_id=org_id, connection=conn, adapter=adapter
    )
    report = await adapter.query_analytics_report(
        access_token=token,
        start_date=dto.start_date.isoformat(),
        end_date=dto.end_date.isoformat(),
        metrics=query_metrics,
        dimensions=query_dims,
        video_id=yt_video_id,
    )

    headers = [str(h.get("name")) for h in (report.get("columnHeaders") or [])]
    rows = report.get("rows") or []
    scope_val = (
        YouTubeAnalyticsScope.VIDEO.value
        if dto.video_db_id
        else YouTubeAnalyticsScope.CHANNEL.value
    )
    records: list[YouTubeAnalyticsRecord] = []
    period_start_dt = datetime.combine(dto.start_date, datetime.min.time(), tzinfo=timezone.utc)
    period_end_dt = datetime.combine(dto.end_date, datetime.max.time(), tzinfo=timezone.utc)

    for raw_row in rows:
        mapped = {headers[i]: raw_row[i] for i in range(min(len(headers), len(raw_row)))}
        dim_type = query_dims[0] if query_dims else "day"
        dim_val = str(mapped.get(dim_type) or dto.start_date.isoformat())
        rec = YouTubeAnalyticsRecord(
            id=uuid.uuid4(),
            organization_id=org_id,
            channel_db_id=channel.id,
            video_db_id=dto.video_db_id,
            youtube_video_id=yt_video_id,
            report_scope=scope_val,
            dimension_type=dim_type,
            dimension_value=dim_val,
            period_start=period_start_dt,
            period_end=period_end_dt,
            views=int(mapped.get("views") or 0),
            estimated_minutes_watched=float(mapped.get("estimatedMinutesWatched") or 0.0),
            average_view_duration=float(mapped.get("averageViewDuration") or 0.0),
            average_view_percentage=(
                float(mapped["averageViewPercentage"])
                if mapped.get("averageViewPercentage") is not None
                else None
            ),
            subscribers_gained=int(mapped.get("subscribersGained") or 0),
            subscribers_lost=int(mapped.get("subscribersLost") or 0),
            likes=int(mapped.get("likes") or 0),
            dislikes=int(mapped.get("dislikes") or 0),
            comments=int(mapped.get("comments") or 0),
            shares=int(mapped.get("shares") or 0),
            videos_added_to_playlists=int(mapped.get("videosAddedToPlaylists") or 0),
            videos_removed_from_playlists=int(mapped.get("videosRemovedFromPlaylists") or 0),
            unavailable_metrics_json=unavailable or dict(report.get("unavailable_metrics") or {}),
            metrics_json=mapped,
            data_latency_hours=72,
        )
        if dto.persist_snapshot:
            db.add(rec)
        records.append(rec)

    _record_sync_log(
        db,
        organization_id=org_id,
        channel_db_id=channel.id,
        sync_type="ANALYTICS_QUERY",
        items_processed=len(records),
        quota_units_consumed=0,
        details={"scope": scope_val, "dimensions": query_dims},
    )
    await db.commit()
    for rec in records:
        if dto.persist_snapshot:
            await db.refresh(rec)
    return records


async def list_youtube_analytics_records(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    channel_db_id: uuid.UUID | None = None,
    video_db_id: uuid.UUID | None = None,
) -> list[YouTubeAnalyticsRecord]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    stmt = (
        select(YouTubeAnalyticsRecord)
        .where(YouTubeAnalyticsRecord.organization_id == tenant_context.organization.id)
        .order_by(YouTubeAnalyticsRecord.created_at.desc())
        .limit(200)
    )
    if channel_db_id is not None:
        stmt = stmt.where(YouTubeAnalyticsRecord.channel_db_id == channel_db_id)
    if video_db_id is not None:
        stmt = stmt.where(YouTubeAnalyticsRecord.video_db_id == video_db_id)
    return list((await db.execute(stmt)).scalars().all())


async def compare_youtube_videos_analytics(
    db: AsyncSession,
    *,
    channel_db_id: uuid.UUID,
    video_db_ids: list[uuid.UUID],
    start_date: date,
    end_date: date,
    tenant_context: TenantContext,
) -> list[dict[str, Any]]:
    comparisons: list[dict[str, Any]] = []
    for vid in video_db_ids:
        v = await _load_video_for_tenant(db, tenant_context.organization.id, vid)
        recs = await query_youtube_analytics(
            db,
            YouTubeAnalyticsQueryRequestDTO(
                channel_db_id=channel_db_id,
                video_db_id=vid,
                start_date=start_date,
                end_date=end_date,
                dimensions=["day"],
                persist_snapshot=True,
            ),
            tenant_context,
        )
        comparisons.append(
            {
                "video_db_id": str(v.id),
                "youtube_video_id": v.youtube_video_id,
                "title": v.title,
                "total_views": sum(r.views for r in recs),
                "total_minutes_watched": sum(r.estimated_minutes_watched for r in recs),
                "total_likes": sum(r.likes for r in recs),
                "total_comments": sum(r.comments for r in recs),
                "total_shares": sum(r.shares for r in recs),
                "unavailable_metrics": recs[0].unavailable_metrics_json if recs else {},
            }
        )
    return comparisons


# ── Synchronization & WebSub (PubSubHubbub) ───────────────────────────────────


async def sync_youtube_channel_full(
    db: AsyncSession, dto: YouTubeSyncRequestDTO, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    channels = await list_youtube_channels(db, tenant_context)
    if dto.channel_db_id is not None:
        channels = [c for c in channels if c.id == dto.channel_db_id]
    if not channels:
        return {"channels_synced": 0, "comments_synced": 0, "playlists_synced": 0}

    comments_total = 0
    playlists_total = 0
    websub_updated = 0
    for ch in channels:
        await sync_youtube_channel_metadata(db, ch.id, tenant_context)
        if dto.sync_comments:
            c_rows = await sync_youtube_comments(
                db, YouTubeCommentSyncRequestDTO(channel_db_id=ch.id), tenant_context
            )
            comments_total += len(c_rows)
        if dto.sync_playlists:
            p_rows = await sync_youtube_playlists(db, ch.id, tenant_context)
            playlists_total += len(p_rows)
        if dto.subscribe_websub and not ch.websub_subscribed:
            ok = await subscribe_channel_websub(db, ch.id, tenant_context)
            if ok.get("subscribed"):
                websub_updated += 1

    return {
        "channels_synced": len(channels),
        "comments_synced": comments_total,
        "playlists_synced": playlists_total,
        "websub_subscribed_count": websub_updated,
    }


async def subscribe_channel_websub(
    db: AsyncSession, channel_db_id: uuid.UUID, tenant_context: TenantContext
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    channel, _, _ = await _load_channel_with_connection(
        db, organization_id=org_id, channel_db_id=channel_db_id
    )
    settings = get_settings()
    callback = (
        settings.YOUTUBE_WEBSUB_CALLBACK_URL
        or f"{settings.APP_BASE_URL.rstrip('/')}/api/v1/integrations/webhooks/youtube"
    )
    lease = 432000
    ok = await _get_youtube_adapter().subscribe_websub(
        channel_id=channel.channel_id,
        callback_url=callback,
        mode="subscribe",
        lease_seconds=lease,
        secret=settings.YOUTUBE_WEBHOOK_SECRET or None,
    )
    if ok:
        channel.websub_subscribed = True
        channel.websub_lease_seconds = lease
        channel.websub_expires_at = datetime.now(timezone.utc) + timedelta(seconds=lease)
        await db.commit()
    return {
        "channel_db_id": str(channel.id),
        "channel_id": channel.channel_id,
        "subscribed": ok,
        "lease_seconds": lease,
    }


async def process_websub_notification(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    payload: dict[str, Any],
) -> None:
    events = payload.get("events") or []
    now = datetime.now(timezone.utc)
    for ev in events:
        channel_id = ev.get("channel_id")
        video_id = ev.get("video_id")
        if not channel_id:
            continue
        channel = (
            await db.execute(
                select(YouTubeChannel).where(
                    YouTubeChannel.organization_id == organization_id,
                    YouTubeChannel.channel_id == channel_id,
                    YouTubeChannel.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if channel is None:
            continue

        cp = (
            await db.execute(
                select(YouTubeSyncCheckpoint).where(
                    YouTubeSyncCheckpoint.organization_id == organization_id,
                    YouTubeSyncCheckpoint.channel_db_id == channel.id,
                    YouTubeSyncCheckpoint.resource_type == "WEBSUB_VIDEO",
                )
            )
        ).scalar_one_or_none()
        if cp is None:
            cp = YouTubeSyncCheckpoint(
                id=uuid.uuid4(),
                organization_id=organization_id,
                channel_db_id=channel.id,
                resource_type="WEBSUB_VIDEO",
            )
            db.add(cp)
        cp.cursor_token = video_id
        cp.last_synced_at = now
        cp.metadata_json = ev

        if ev.get("event_type") == "VIDEO_DELETED" and video_id:
            vid = (
                await db.execute(
                    select(YouTubeVideo).where(
                        YouTubeVideo.organization_id == organization_id,
                        YouTubeVideo.channel_db_id == channel.id,
                        YouTubeVideo.youtube_video_id == video_id,
                    )
                )
            ).scalar_one_or_none()
            if vid is not None:
                vid.is_deleted = True
                vid.deleted_at = now

        _record_sync_log(
            db,
            organization_id=organization_id,
            channel_db_id=channel.id,
            sync_type="WEBSUB_EVENT",
            items_processed=1,
            quota_units_consumed=0,
            details=ev,
        )
    await db.flush()


async def handle_youtube_websub_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    """Adapter hook invoked by Prompt 17 webhook processor upon WebSub Atom XML arrival."""
    _ = connection_id, event_type
    await process_websub_notification(
        db,
        organization_id=organization_id,
        payload=payload,
    )


async def list_youtube_sync_logs(
    db: AsyncSession, tenant_context: TenantContext
) -> list[YouTubeSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    rows = (
        (
            await db.execute(
                select(YouTubeSyncLog)
                .where(YouTubeSyncLog.organization_id == tenant_context.organization.id)
                .order_by(YouTubeSyncLog.created_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)
