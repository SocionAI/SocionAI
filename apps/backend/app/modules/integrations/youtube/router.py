"""
RESTful Endpoints for YouTube Data API v3 & YouTube Analytics API v2 Integration.
Mounted under /api/v1/integrations/youtube.
Reuses Prompt 17 OAuth/Vault/Webhook/Sync framework, enforces Tenant RLS + RBAC,
idempotency keys, confirmed deletions, and manual-only comment replies.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.integrations import services as int_services
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.schemas import (
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
    OAuthCallbackResultDTO,
    ProviderCapabilityDTO,
)
from app.modules.integrations.youtube import service
from app.modules.integrations.youtube.schemas import (
    YouTubeAnalyticsCompareRequestDTO,
    YouTubeAnalyticsQueryRequestDTO,
    YouTubeAnalyticsRecordResponseDTO,
    YouTubeCaptionUploadRequestDTO,
    YouTubeChannelResponseDTO,
    YouTubeCommentAISuggestionRequestDTO,
    YouTubeCommentModerationRequestDTO,
    YouTubeCommentReplyRequestDTO,
    YouTubeCommentResponseDTO,
    YouTubeCommentSyncRequestDTO,
    YouTubeDiscoverRequestDTO,
    YouTubeMappingCreateRequestDTO,
    YouTubeMappingResponseDTO,
    YouTubeMediaPresignRequestDTO,
    YouTubeMediaPresignResponseDTO,
    YouTubeOAuthAuthorizeRequestDTO,
    YouTubeOAuthCallbackRequestDTO,
    YouTubePlaylistCreateRequestDTO,
    YouTubePlaylistItemAddRequestDTO,
    YouTubePlaylistItemResponseDTO,
    YouTubePlaylistResponseDTO,
    YouTubePlaylistUpdateRequestDTO,
    YouTubeStatusResponseDTO,
    YouTubeSyncLogResponseDTO,
    YouTubeSyncRequestDTO,
    YouTubeThumbnailUploadRequestDTO,
    YouTubeUploadSessionResponseDTO,
    YouTubeVideoCreateRequestDTO,
    YouTubeVideoResponseDTO,
    YouTubeVideoScheduleRequestDTO,
    YouTubeVideoUpdateRequestDTO,
)
from app.modules.integrations.youtube.validators import (
    OIDC_SCOPE_EMAIL,
    OIDC_SCOPE_OPENID,
    OIDC_SCOPE_PROFILE,
    YOUTUBE_SCOPE_ANALYTICS_READONLY,
    YOUTUBE_SCOPE_FORCE_SSL,
    YOUTUBE_SCOPE_READONLY,
    YOUTUBE_SCOPE_UPLOAD,
    raise_unsupported_youtube_operation,
)

router = APIRouter(
    prefix="/integrations/youtube",
    tags=["YouTube Data & Analytics"],
)


# ── Status & Capability Matrix ────────────────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[YouTubeStatusResponseDTO],
    summary="Get YouTube Integration Status & Daily Quota Summary",
)
async def get_youtube_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeStatusResponseDTO]:
    data = await service.get_youtube_status(db, tenant_context)
    return StandardResponseEnvelope(data=YouTubeStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified YouTube Data & Analytics Capabilities",
)
async def list_youtube_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db, ProviderKey.YOUTUBE.value, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── Google OAuth 2.0 Connection (Separate Google & Channel Identities) ────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate Google OAuth 2.0 Authorization for YouTube (with PKCE & select_account)",
)
async def initiate_youtube_oauth_endpoint(
    dto: YouTubeOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    scopes = dto.scopes
    if not scopes:
        scopes = [
            OIDC_SCOPE_OPENID,
            OIDC_SCOPE_EMAIL,
            OIDC_SCOPE_PROFILE,
            YOUTUBE_SCOPE_READONLY,
            YOUTUBE_SCOPE_UPLOAD,
            YOUTUBE_SCOPE_FORCE_SSL,
        ]
        if dto.include_analytics:
            scopes.append(YOUTUBE_SCOPE_ANALYTICS_READONLY)

    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=scopes,
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.YOUTUBE.value,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete Google OAuth Callback & Discover Eligible YouTube Channels",
)
async def complete_youtube_oauth_callback_endpoint(
    dto: YouTubeOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.YOUTUBE.value,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
        tenant_context=tenant_context,
    )
    conn = res.get("connection")
    if conn is not None:
        await service.discover_youtube_channels(db, tenant_context, connection_id=conn.id)
    return StandardResponseEnvelope(data=OAuthCallbackResultDTO(**res))


# ── Channel Discovery, Metadata Sync, Health & Disconnect ─────────────────────


@router.post(
    "/discover",
    response_model=StandardResponseEnvelope[list[YouTubeChannelResponseDTO]],
    summary="Discover Eligible YouTube Channels & Separate Google OIDC Identity",
)
async def discover_youtube_channels_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: YouTubeDiscoverRequestDTO | None = None,
) -> StandardResponseEnvelope[list[YouTubeChannelResponseDTO]]:
    rows = await service.discover_youtube_channels(
        db,
        tenant_context,
        connection_id=dto.connection_id if dto else None,
        include_health_check=dto.include_health_check if dto else True,
    )
    return StandardResponseEnvelope(
        data=[YouTubeChannelResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/channels",
    response_model=StandardResponseEnvelope[list[YouTubeChannelResponseDTO]],
    summary="List Connected YouTube Channels",
)
async def list_youtube_channels_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[YouTubeChannelResponseDTO]]:
    rows = await service.list_youtube_channels(db, tenant_context, connection_id=connection_id)
    return StandardResponseEnvelope(
        data=[YouTubeChannelResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/channels/{channel_db_id}",
    response_model=StandardResponseEnvelope[YouTubeChannelResponseDTO],
    summary="Get Connected YouTube Channel Detail",
)
async def get_youtube_channel_detail_endpoint(
    channel_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeChannelResponseDTO]:
    row = await service.get_youtube_channel_detail(db, channel_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeChannelResponseDTO.model_validate(row))


@router.post(
    "/channels/{channel_db_id}/sync-metadata",
    response_model=StandardResponseEnvelope[YouTubeChannelResponseDTO],
    summary="Synchronize YouTube Channel Metadata & Statistics",
)
async def sync_youtube_channel_metadata_endpoint(
    channel_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeChannelResponseDTO]:
    row = await service.sync_youtube_channel_metadata(db, channel_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeChannelResponseDTO.model_validate(row))


@router.get(
    "/channels/{channel_db_id}/health",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Verify YouTube Channel Token & Scope Health",
)
async def check_youtube_channel_health_endpoint(
    channel_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.check_youtube_channel_health(db, channel_db_id, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.post(
    "/channels/{channel_db_id}/disconnect",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Disconnect YouTube Channel & Revoke Unused Google Token",
)
async def disconnect_youtube_channel_endpoint(
    channel_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.disconnect_youtube_channel(db, channel_db_id, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.post(
    "/channels/{channel_db_id}/websub/subscribe",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Subscribe YouTube Channel Atom Feed to Google WebSub Hub",
)
async def subscribe_youtube_websub_endpoint(
    channel_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.subscribe_channel_websub(db, channel_db_id, tenant_context)
    return StandardResponseEnvelope(data=data)


# ── Business & Branch Mappings ────────────────────────────────────────────────


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[YouTubeMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map YouTube Channel to SocionAI Business / Branch",
)
async def create_youtube_mapping_endpoint(
    dto: YouTubeMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeMappingResponseDTO]:
    mapping = await service.create_youtube_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubeMappingResponseDTO.model_validate(mapping))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[YouTubeMappingResponseDTO]],
    summary="List YouTube-to-Business Mappings",
)
async def list_youtube_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[YouTubeMappingResponseDTO]]:
    rows = await service.list_youtube_mappings(db, tenant_context, business_id=business_id)
    return StandardResponseEnvelope(
        data=[YouTubeMappingResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.delete(
    "/mappings/{mapping_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Deactivate YouTube Business/Branch Mapping",
)
async def delete_youtube_mapping_endpoint(
    mapping_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_youtube_mapping(db, mapping_id, tenant_context)
    return StandardResponseEnvelope(data=res)


# ── Media Pre-Signing & Video Upload / Publishing Lifecycle ───────────────────


@router.post(
    "/media/presign",
    response_model=StandardResponseEnvelope[YouTubeMediaPresignResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Generate Pre-signed S3 Upload Session for YouTube Video",
)
async def presign_youtube_media_endpoint(
    dto: YouTubeMediaPresignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeMediaPresignResponseDTO]:
    res = await service.presign_youtube_media_upload(db, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubeMediaPresignResponseDTO(**res))


@router.post(
    "/media/{upload_session_id}/complete",
    response_model=StandardResponseEnvelope[YouTubeUploadSessionResponseDTO],
    summary="Finalize Media Upload Object Readiness",
)
async def complete_youtube_media_endpoint(
    upload_session_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeUploadSessionResponseDTO]:
    row = await service.complete_media_upload_registration(db, upload_session_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeUploadSessionResponseDTO.model_validate(row))


@router.get(
    "/media/sessions",
    response_model=StandardResponseEnvelope[list[YouTubeUploadSessionResponseDTO]],
    summary="List YouTube Upload Sessions",
)
async def list_youtube_upload_sessions_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[YouTubeUploadSessionResponseDTO]]:
    rows = await service.list_upload_sessions(db, tenant_context)
    return StandardResponseEnvelope(
        data=[YouTubeUploadSessionResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/videos",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create, Schedule, or Upload YouTube Video / Short",
)
async def create_youtube_video_endpoint(
    dto: YouTubeVideoCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    video = await service.create_youtube_video(
        db, dto, tenant_context, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(video))


@router.get(
    "/videos",
    response_model=StandardResponseEnvelope[list[YouTubeVideoResponseDTO]],
    summary="List YouTube Videos",
)
async def list_youtube_videos_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    channel_db_id: uuid.UUID | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
    lifecycle_status: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[YouTubeVideoResponseDTO]]:
    rows = await service.list_youtube_videos(
        db,
        tenant_context,
        channel_db_id=channel_db_id,
        business_id=business_id,
        lifecycle_status=lifecycle_status,
    )
    return StandardResponseEnvelope(
        data=[YouTubeVideoResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/videos/{video_db_id}",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Get YouTube Video Detail",
)
async def get_youtube_video_detail_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.get_youtube_video_detail(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.patch(
    "/videos/{video_db_id}",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Update Editable YouTube Video Metadata / Privacy",
)
async def update_youtube_video_endpoint(
    video_db_id: uuid.UUID,
    dto: YouTubeVideoUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.update_youtube_video_metadata(db, video_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/submit-approval",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Submit YouTube Video Draft for Approval",
)
async def submit_youtube_video_approval_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.submit_youtube_video_for_approval(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/approve",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Approve YouTube Video for Publication",
)
async def approve_youtube_video_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.approve_youtube_video(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/schedule",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Schedule or Reschedule YouTube Video Publication",
)
async def schedule_youtube_video_endpoint(
    video_db_id: uuid.UUID,
    dto: YouTubeVideoScheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.schedule_youtube_video(db, video_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/publish-now",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Execute Immediate Upload & Processing Verification for YouTube Video",
)
async def publish_youtube_video_now_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.publish_youtube_video_now(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/retry",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Retry Failed YouTube Resumable Upload",
)
async def retry_youtube_video_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.retry_youtube_video(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/cancel",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Cancel Pre-Publication YouTube Video",
)
async def cancel_youtube_video_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.cancel_youtube_video(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/refresh-status",
    response_model=StandardResponseEnvelope[YouTubeVideoResponseDTO],
    summary="Poll YouTube Processing & Publication Verification Status",
)
async def refresh_youtube_video_status_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeVideoResponseDTO]:
    row = await service.refresh_youtube_video_processing_status(db, video_db_id, tenant_context)
    return StandardResponseEnvelope(data=YouTubeVideoResponseDTO.model_validate(row))


@router.post(
    "/videos/{video_db_id}/thumbnail",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Upload Custom Thumbnail for Uploaded YouTube Video",
)
async def upload_youtube_thumbnail_endpoint(
    video_db_id: uuid.UUID,
    dto: YouTubeThumbnailUploadRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.upload_youtube_thumbnail(db, video_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.post(
    "/videos/{video_db_id}/captions",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Upload Caption / Subtitle Track for YouTube Video",
)
async def upload_youtube_caption_endpoint(
    video_db_id: uuid.UUID,
    dto: YouTubeCaptionUploadRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.upload_youtube_caption(db, video_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.delete(
    "/videos/{video_db_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Permanently Delete YouTube Video (Requires Explicit confirm=true)",
)
async def delete_youtube_video_endpoint(
    video_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    confirm: bool = Query(default=False),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.delete_youtube_video(db, video_db_id, tenant_context, confirm=confirm)
    return StandardResponseEnvelope(data=data)


# ── Comments, Threads & Manual Moderation ─────────────────────────────────────


@router.post(
    "/comments/sync",
    response_model=StandardResponseEnvelope[list[YouTubeCommentResponseDTO]],
    summary="Synchronize YouTube Comment Threads & Replies",
)
async def sync_youtube_comments_endpoint(
    dto: YouTubeCommentSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[YouTubeCommentResponseDTO]]:
    rows = await service.sync_youtube_comments(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[YouTubeCommentResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/comments",
    response_model=StandardResponseEnvelope[list[YouTubeCommentResponseDTO]],
    summary="List Synchronized YouTube Comments",
)
async def list_youtube_comments_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    channel_db_id: uuid.UUID | None = Query(default=None),
    video_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[YouTubeCommentResponseDTO]]:
    rows = await service.list_youtube_comments(
        db, tenant_context, channel_db_id=channel_db_id, video_db_id=video_db_id
    )
    return StandardResponseEnvelope(
        data=[YouTubeCommentResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/comments/{comment_db_id}/reply",
    response_model=StandardResponseEnvelope[YouTubeCommentResponseDTO],
    summary="Publish Manual Human Reply to YouTube Comment",
)
async def reply_to_youtube_comment_endpoint(
    comment_db_id: uuid.UUID,
    dto: YouTubeCommentReplyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeCommentResponseDTO]:
    row = await service.reply_to_youtube_comment(db, comment_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubeCommentResponseDTO.model_validate(row))


@router.post(
    "/comments/{comment_db_id}/moderate",
    response_model=StandardResponseEnvelope[YouTubeCommentResponseDTO],
    summary="Moderate YouTube Comment (Channel Owner Permission Required)",
)
async def moderate_youtube_comment_endpoint(
    comment_db_id: uuid.UUID,
    dto: YouTubeCommentModerationRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeCommentResponseDTO]:
    row = await service.moderate_youtube_comment(db, comment_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubeCommentResponseDTO.model_validate(row))


@router.post(
    "/comments/{comment_db_id}/ai-suggest",
    response_model=StandardResponseEnvelope[YouTubeCommentResponseDTO],
    summary="Generate Review-Only AI Reply Draft (Never Auto-Publishes)",
)
async def suggest_ai_comment_reply_endpoint(
    comment_db_id: uuid.UUID,
    dto: YouTubeCommentAISuggestionRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubeCommentResponseDTO]:
    row = await service.generate_ai_comment_suggestion(db, comment_db_id, dto.tone, tenant_context)
    return StandardResponseEnvelope(data=YouTubeCommentResponseDTO.model_validate(row))


# ── Playlists & Playlist Items ────────────────────────────────────────────────


@router.post(
    "/playlists/sync",
    response_model=StandardResponseEnvelope[list[YouTubePlaylistResponseDTO]],
    summary="Synchronize Channel Playlists",
)
async def sync_youtube_playlists_endpoint(
    channel_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[YouTubePlaylistResponseDTO]]:
    rows = await service.sync_youtube_playlists(db, channel_db_id, tenant_context)
    return StandardResponseEnvelope(
        data=[YouTubePlaylistResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/playlists",
    response_model=StandardResponseEnvelope[list[YouTubePlaylistResponseDTO]],
    summary="List Channel Playlists",
)
async def list_youtube_playlists_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    channel_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[YouTubePlaylistResponseDTO]]:
    rows = await service.list_youtube_playlists(db, tenant_context, channel_db_id=channel_db_id)
    return StandardResponseEnvelope(
        data=[YouTubePlaylistResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/playlists",
    response_model=StandardResponseEnvelope[YouTubePlaylistResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create YouTube Playlist",
)
async def create_youtube_playlist_endpoint(
    dto: YouTubePlaylistCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubePlaylistResponseDTO]:
    row = await service.create_youtube_playlist(db, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubePlaylistResponseDTO.model_validate(row))


@router.patch(
    "/playlists/{playlist_db_id}",
    response_model=StandardResponseEnvelope[YouTubePlaylistResponseDTO],
    summary="Update YouTube Playlist Metadata",
)
async def update_youtube_playlist_endpoint(
    playlist_db_id: uuid.UUID,
    dto: YouTubePlaylistUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubePlaylistResponseDTO]:
    row = await service.update_youtube_playlist(db, playlist_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubePlaylistResponseDTO.model_validate(row))


@router.get(
    "/playlists/{playlist_db_id}/items",
    response_model=StandardResponseEnvelope[list[YouTubePlaylistItemResponseDTO]],
    summary="List Videos Inside Playlist",
)
async def list_youtube_playlist_items_endpoint(
    playlist_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[YouTubePlaylistItemResponseDTO]]:
    rows = await service.list_youtube_playlist_items(db, playlist_db_id, tenant_context)
    return StandardResponseEnvelope(
        data=[YouTubePlaylistItemResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/playlists/{playlist_db_id}/items",
    response_model=StandardResponseEnvelope[YouTubePlaylistItemResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Add Video to Playlist",
)
async def add_youtube_playlist_item_endpoint(
    playlist_db_id: uuid.UUID,
    dto: YouTubePlaylistItemAddRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[YouTubePlaylistItemResponseDTO]:
    row = await service.add_youtube_playlist_item(db, playlist_db_id, dto, tenant_context)
    return StandardResponseEnvelope(data=YouTubePlaylistItemResponseDTO.model_validate(row))


@router.delete(
    "/playlists/{playlist_db_id}/items/{item_db_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Remove Video from Playlist (Requires Explicit confirm=true)",
)
async def remove_youtube_playlist_item_endpoint(
    playlist_db_id: uuid.UUID,
    item_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    confirm: bool = Query(default=False),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.remove_youtube_playlist_item(
        db, playlist_db_id, item_db_id, tenant_context, confirm=confirm
    )
    return StandardResponseEnvelope(data=data)


# ── YouTube Analytics API v2 Reporting ────────────────────────────────────────


@router.post(
    "/analytics/query",
    response_model=StandardResponseEnvelope[list[YouTubeAnalyticsRecordResponseDTO]],
    summary="Query YouTube Analytics API v2 Reports (Channel, Video & Daily Trends)",
)
async def query_youtube_analytics_endpoint(
    dto: YouTubeAnalyticsQueryRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[YouTubeAnalyticsRecordResponseDTO]]:
    rows = await service.query_youtube_analytics(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[YouTubeAnalyticsRecordResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/analytics/records",
    response_model=StandardResponseEnvelope[list[YouTubeAnalyticsRecordResponseDTO]],
    summary="List Stored YouTube Analytics Reports",
)
async def list_youtube_analytics_records_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    channel_db_id: uuid.UUID | None = Query(default=None),
    video_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[YouTubeAnalyticsRecordResponseDTO]]:
    rows = await service.list_youtube_analytics_records(
        db, tenant_context, channel_db_id=channel_db_id, video_db_id=video_db_id
    )
    return StandardResponseEnvelope(
        data=[YouTubeAnalyticsRecordResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/analytics/compare",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="Compare Multiple YouTube Videos Across Date Range",
)
async def compare_youtube_videos_analytics_endpoint(
    dto: YouTubeAnalyticsCompareRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    data = await service.compare_youtube_videos_analytics(
        db,
        channel_db_id=dto.channel_db_id,
        video_db_ids=dto.video_db_ids,
        start_date=dto.start_date,
        end_date=dto.end_date,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=data, meta={"total": len(data)})


# ── Full Sync & Quota Telemetry ───────────────────────────────────────────────


@router.post(
    "/sync",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Trigger Quota-Aware Full YouTube Synchronization",
)
async def sync_youtube_channel_full_endpoint(
    dto: YouTubeSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.sync_youtube_channel_full(db, dto, tenant_context)
    return StandardResponseEnvelope(data=data)


@router.get(
    "/sync-logs",
    response_model=StandardResponseEnvelope[list[YouTubeSyncLogResponseDTO]],
    summary="List YouTube Sync & Quota Telemetry Logs",
)
async def list_youtube_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[YouTubeSyncLogResponseDTO]]:
    rows = await service.list_youtube_sync_logs(db, tenant_context)
    return StandardResponseEnvelope(
        data=[YouTubeSyncLogResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


# ── Explicit Unsupported Operations ──────────────────────────────────────────


@router.post(
    "/unsupported/live-streams",
    summary="YouTube Live Streaming (Explicitly Unsupported / Out of Scope)",
)
async def unsupported_live_streams_endpoint() -> None:
    raise_unsupported_youtube_operation("live_streaming")


@router.get(
    "/unsupported/brand-account-managers",
    summary="Brand Account Manager Roster Discovery (Not Exposed by Official API)",
)
async def unsupported_brand_account_managers_endpoint() -> None:
    raise_unsupported_youtube_operation("brand_account_manager_discovery")


@router.post(
    "/unsupported/shorts",
    summary="Dedicated Shorts Endpoint Does Not Exist (Use Standard /videos Endpoint)",
)
async def unsupported_dedicated_shorts_endpoint() -> None:
    raise_unsupported_youtube_operation("dedicated_shorts_endpoint")
