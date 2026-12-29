"""
RESTful Endpoints for X (Twitter) API v2 Integration.
Mounted under /api/v1/integrations/x.
Reuses Prompt 17 OAuth/Vault/BYOK/Webhooks/Sync framework and enforces Tenant RLS + RBAC.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, status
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
    WebhookIngestResponseDTO,
)
from app.modules.integrations.x import service
from app.modules.integrations.x.schemas import (
    XAccountResponseDTO,
    XAccountSyncPolicyRequestDTO,
    XAnalyticsSnapshotResponseDTO,
    XByokConfigRequestDTO,
    XByokConfigResponseDTO,
    XDiscoverRequestDTO,
    XManualEngagementRequestDTO,
    XMappingCreateRequestDTO,
    XMappingResponseDTO,
    XMediaAssetResponseDTO,
    XMediaPresignRequestDTO,
    XMediaPresignResponseDTO,
    XMediaRegisterRequestDTO,
    XMentionReplyRequestDTO,
    XMentionResponseDTO,
    XOAuthAuthorizeRequestDTO,
    XOAuthCallbackRequestDTO,
    XPostCreateRequestDTO,
    XPostResponseDTO,
    XPostScheduleRequestDTO,
    XPostUpdateRequestDTO,
    XRecentSearchRequestDTO,
    XSearchMonitorCreateRequestDTO,
    XSearchMonitorResponseDTO,
    XStatusResponseDTO,
    XSyncLogResponseDTO,
    XSyncRequestDTO,
    XWebhookChallengeResponseDTO,
)

router = APIRouter(
    prefix="/integrations/x",
    tags=["X (Twitter) API v2"],
)


# ── Status & Capability Matrix ────────────────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[XStatusResponseDTO],
    summary="Get X Integration Status, BYOK Summary & Adaptive Sync Policy",
)
async def get_x_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XStatusResponseDTO]:
    data = await service.get_x_status(db, tenant_context)
    return StandardResponseEnvelope(data=XStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified X API v2 Capabilities & Tier/Policy Constraints",
)
async def list_x_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db, ProviderKey.X.value, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── OAuth 2.0 PKCE & Tenant BYOK Credential Management ────────────────────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate X OAuth 2.0 + PKCE Authorization (Platform or Tenant BYOK)",
)
async def x_oauth_authorize_endpoint(
    dto: XOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    await service._enforce_starter_byok_if_required(
        db,
        organization_id=tenant_context.organization.id,
        has_byok_credentials=bool((dto.byok_client_id or "").strip()),
    )
    core_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=dto.scopes,
        display_label=dto.display_label,
        byok_client_id=dto.byok_client_id,
        byok_client_secret=dto.byok_client_secret,
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.X.value,
        dto=core_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete X OAuth 2.0 + PKCE Callback & Discover Connected Account",
)
async def x_oauth_callback_endpoint(
    dto: XOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.X.value,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
        tenant_context=tenant_context,
    )
    if res.get("connection") is not None:
        try:
            await service.discover_x_accounts(
                db,
                connection_id=res["connection"].id,
                tenant_context=tenant_context,
            )
        except Exception:
            pass
    return StandardResponseEnvelope(data=OAuthCallbackResultDTO.model_validate(res))


@router.put(
    "/connections/{connection_id}/byok",
    response_model=StandardResponseEnvelope[XByokConfigResponseDTO],
    summary="Configure or Rotate Encrypted Tenant BYOK X App Credentials",
)
async def configure_x_byok_endpoint(
    connection_id: uuid.UUID,
    dto: XByokConfigRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XByokConfigResponseDTO]:
    res = await service.configure_x_connection_byok(
        db,
        connection_id=connection_id,
        dto=dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=XByokConfigResponseDTO(**res))


# ── Account Discovery, Sync Policy & Business Mapping ─────────────────────────


@router.post(
    "/accounts/discover",
    response_model=StandardResponseEnvelope[list[XAccountResponseDTO]],
    summary="Discover & Sync Connected X Account Profile via GET /2/users/me",
)
async def discover_x_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: XDiscoverRequestDTO | None = None,
) -> StandardResponseEnvelope[list[XAccountResponseDTO]]:
    accounts = await service.discover_x_accounts(
        db,
        connection_id=dto.connection_id if dto else None,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(
        data=[XAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.get(
    "/accounts",
    response_model=StandardResponseEnvelope[list[XAccountResponseDTO]],
    summary="List Connected X Accounts",
)
async def list_x_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[XAccountResponseDTO]]:
    accounts = await service.list_x_accounts(db, tenant_context)
    return StandardResponseEnvelope(
        data=[XAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.patch(
    "/accounts/{x_account_db_id}/sync-policy",
    response_model=StandardResponseEnvelope[XAccountResponseDTO],
    summary="Configure Tier-Aware Adaptive Polling Interval (1800s default; >=300s Pro/Enterprise/BYOK)",
)
async def update_x_sync_policy_endpoint(
    x_account_db_id: uuid.UUID,
    dto: XAccountSyncPolicyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XAccountResponseDTO]:
    acct = await service.update_x_account_sync_policy(
        db,
        x_account_db_id=x_account_db_id,
        dto=dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=XAccountResponseDTO.model_validate(acct))


@router.post(
    "/mappings",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[XMappingResponseDTO],
    summary="Map X Account to SocionAI Business or Branch Location",
)
async def create_x_mapping_endpoint(
    dto: XMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XMappingResponseDTO]:
    mapping = await service.create_x_mapping(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XMappingResponseDTO.model_validate(mapping))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[XMappingResponseDTO]],
    summary="List Active X Business/Branch Mappings",
)
async def list_x_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[XMappingResponseDTO]]:
    maps = await service.list_x_mappings(db, tenant_context, business_id=business_id)
    return StandardResponseEnvelope(
        data=[XMappingResponseDTO.model_validate(m) for m in maps],
        meta={"total": len(maps)},
    )


@router.delete(
    "/mappings/{mapping_id}",
    response_model=StandardResponseEnvelope[dict[str, bool]],
    summary="Remove X Business/Branch Mapping",
)
async def delete_x_mapping_endpoint(
    mapping_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, bool]]:
    await service.delete_x_mapping(db, mapping_id=mapping_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data={"removed": True})


# ── Media Presign & Native v2 Upload ──────────────────────────────────────────


@router.post(
    "/media/presign-upload",
    response_model=StandardResponseEnvelope[XMediaPresignResponseDTO],
    summary="Presign Direct S3 Upload URL for X Image/GIF/Video Asset",
)
async def presign_x_media_endpoint(
    dto: XMediaPresignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XMediaPresignResponseDTO]:
    res = await service.presign_x_media_upload(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XMediaPresignResponseDTO(**res))


@router.post(
    "/media/register",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[XMediaAssetResponseDTO],
    summary="Register S3 or SSRF-Validated HTTPS Media & Execute Native v2 Chunked Upload",
)
async def register_x_media_endpoint(
    dto: XMediaRegisterRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XMediaAssetResponseDTO]:
    asset = await service.register_x_media_asset(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XMediaAssetResponseDTO.model_validate(asset))


# ── Post & Sequential Thread Publishing ───────────────────────────────────────


@router.post(
    "/posts",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[XPostResponseDTO],
    summary="Create, Schedule, or Immediately Publish X Post or Sequential Thread",
)
async def create_x_post_endpoint(
    dto: XPostCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[XPostResponseDTO]:
    post = await service.create_x_post(
        db, dto=dto, tenant_context=tenant_context, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=XPostResponseDTO.model_validate(post))


@router.get(
    "/posts",
    response_model=StandardResponseEnvelope[list[XPostResponseDTO]],
    summary="List X Posts & Threads",
)
async def list_x_posts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[XPostResponseDTO]]:
    posts = await service.list_x_posts(
        db, tenant_context, business_id=business_id, status_filter=status_filter
    )
    return StandardResponseEnvelope(
        data=[XPostResponseDTO.model_validate(p) for p in posts],
        meta={"total": len(posts)},
    )


@router.patch(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[XPostResponseDTO],
    summary="Update Draft or Scheduled X Post (Blocks Published Post Mutation per X API v2)",
)
async def update_x_post_endpoint(
    post_id: uuid.UUID,
    dto: XPostUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XPostResponseDTO]:
    post = await service.update_x_post(db, post_id=post_id, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/schedule",
    response_model=StandardResponseEnvelope[XPostResponseDTO],
    summary="Schedule Draft X Post or Thread via SocionAI Celery Beat",
)
async def schedule_x_post_endpoint(
    post_id: uuid.UUID,
    dto: XPostScheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XPostResponseDTO]:
    post = await service.schedule_x_post(
        db, post_id=post_id, scheduled_at=dto.scheduled_at, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=XPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/publish",
    response_model=StandardResponseEnvelope[XPostResponseDTO],
    summary="Immediately Publish X Post/Thread or Resume Partially Failed Thread",
)
async def publish_x_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XPostResponseDTO]:
    post = await service.publish_x_post_now(db, post_id=post_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/retry",
    response_model=StandardResponseEnvelope[XPostResponseDTO],
    summary="Retry Failed or Partially Failed X Post / Thread Safely",
)
async def retry_x_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XPostResponseDTO]:
    post = await service.publish_x_post_now(db, post_id=post_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XPostResponseDTO.model_validate(post))


@router.delete(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[XPostResponseDTO],
    summary="Cancel Draft/Scheduled Post or Delete Published Tweet/Thread via DELETE /2/tweets/:id",
)
async def delete_x_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XPostResponseDTO]:
    post = await service.delete_x_post(db, post_id=post_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XPostResponseDTO.model_validate(post))


# ── Mentions, Conversation Threads & Manual Engagement ────────────────────────


@router.post(
    "/mentions/sync",
    response_model=StandardResponseEnvelope[list[XMentionResponseDTO]],
    summary="Sync X Mentions via GET /2/users/:id/mentions",
)
async def sync_x_mentions_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: XSyncRequestDTO | None = None,
) -> StandardResponseEnvelope[list[XMentionResponseDTO]]:
    items = await service.sync_x_mentions(
        db, dto=dto or XSyncRequestDTO(), tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[XMentionResponseDTO.model_validate(m) for m in items],
        meta={"total": len(items)},
    )


@router.get(
    "/mentions",
    response_model=StandardResponseEnvelope[list[XMentionResponseDTO]],
    summary="List Synced X Mentions & Replies",
)
async def list_x_mentions_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_account_db_id: uuid.UUID | None = Query(default=None),
    moderation_status: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[XMentionResponseDTO]]:
    items = await service.list_x_mentions(
        db,
        tenant_context,
        x_account_db_id=x_account_db_id,
        moderation_status=moderation_status,
    )
    return StandardResponseEnvelope(
        data=[XMentionResponseDTO.model_validate(m) for m in items],
        meta={"total": len(items)},
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Retrieve Conversation Thread Items via conversation_id",
)
async def get_x_conversation_endpoint(
    conversation_id: str,
    x_account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_x_conversation_thread(
        db,
        conversation_id=conversation_id,
        x_account_db_id=x_account_db_id,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=data)


@router.post(
    "/mentions/{mention_id}/reply",
    response_model=StandardResponseEnvelope[XMentionResponseDTO],
    summary="Send Manual Human-Initiated Reply to an X Mention (No Auto-Reply)",
)
async def reply_x_mention_endpoint(
    mention_id: uuid.UUID,
    dto: XMentionReplyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XMentionResponseDTO]:
    mention = await service.reply_to_mention(
        db, mention_id=mention_id, reply_text=dto.reply_text, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=XMentionResponseDTO.model_validate(mention))


@router.post(
    "/tweets/{tweet_id}/like",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Manually Like an X Post (Operator Action Only)",
)
async def like_x_tweet_endpoint(
    tweet_id: str,
    dto: XManualEngagementRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.toggle_manual_engagement(
        db,
        tweet_id=tweet_id,
        x_account_db_id=dto.x_account_db_id,
        action="like",
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=res)


@router.delete(
    "/tweets/{tweet_id}/like",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Manually Remove Like from an X Post",
)
async def unlike_x_tweet_endpoint(
    tweet_id: str,
    x_account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.toggle_manual_engagement(
        db,
        tweet_id=tweet_id,
        x_account_db_id=x_account_db_id,
        action="unlike",
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/tweets/{tweet_id}/repost",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Manually Repost an X Post (Operator Action Only)",
)
async def repost_x_tweet_endpoint(
    tweet_id: str,
    dto: XManualEngagementRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.toggle_manual_engagement(
        db,
        tweet_id=tweet_id,
        x_account_db_id=dto.x_account_db_id,
        action="repost",
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=res)


@router.delete(
    "/tweets/{tweet_id}/repost",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Manually Undo Repost on an X Post",
)
async def unrepost_x_tweet_endpoint(
    tweet_id: str,
    x_account_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.toggle_manual_engagement(
        db,
        tweet_id=tweet_id,
        x_account_db_id=x_account_db_id,
        action="unrepost",
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=res)


# ── Scoped 7-Day Search & FinOps Monitors ─────────────────────────────────────


@router.post(
    "/search/recent",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Execute Quota-Controlled 7-Day X Search (/2/tweets/search/recent)",
)
async def search_recent_x_endpoint(
    dto: XRecentSearchRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.execute_recent_search(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=res)


@router.post(
    "/search/monitors",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[XSearchMonitorResponseDTO],
    summary="Create Budget-Capped Saved 7-Day X Search Monitor",
)
async def create_x_search_monitor_endpoint(
    dto: XSearchMonitorCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XSearchMonitorResponseDTO]:
    monitor = await service.create_search_monitor(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=XSearchMonitorResponseDTO.model_validate(monitor))


@router.get(
    "/search/monitors",
    response_model=StandardResponseEnvelope[list[XSearchMonitorResponseDTO]],
    summary="List Saved X Search Monitors",
)
async def list_x_search_monitors_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[XSearchMonitorResponseDTO]]:
    monitors = await service.list_search_monitors(db, tenant_context)
    return StandardResponseEnvelope(
        data=[XSearchMonitorResponseDTO.model_validate(m) for m in monitors],
        meta={"total": len(monitors)},
    )


@router.post(
    "/search/monitors/{monitor_id}/run",
    response_model=StandardResponseEnvelope[XSearchMonitorResponseDTO],
    summary="Execute Saved X Search Monitor Within Daily FinOps Read Budget",
)
async def run_x_search_monitor_endpoint(
    monitor_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[XSearchMonitorResponseDTO]:
    monitor = await service.run_search_monitor(
        db, monitor_id=monitor_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=XSearchMonitorResponseDTO.model_validate(monitor))


@router.delete(
    "/search/monitors/{monitor_id}",
    response_model=StandardResponseEnvelope[dict[str, bool]],
    summary="Deactivate X Search Monitor",
)
async def delete_x_search_monitor_endpoint(
    monitor_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, bool]]:
    await service.delete_search_monitor(db, monitor_id=monitor_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(data={"removed": True})


# ── Analytics & Sync Logs ─────────────────────────────────────────────────────


@router.post(
    "/analytics/sync",
    response_model=StandardResponseEnvelope[list[XAnalyticsSnapshotResponseDTO]],
    summary="Sync X Account & Post Metrics (Capturing 30-Day Author Non-Public Metrics)",
)
async def sync_x_analytics_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: XSyncRequestDTO | None = None,
) -> StandardResponseEnvelope[list[XAnalyticsSnapshotResponseDTO]]:
    snaps = await service.sync_x_analytics(
        db, dto=dto or XSyncRequestDTO(), tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[XAnalyticsSnapshotResponseDTO.model_validate(s) for s in snaps],
        meta={"total": len(snaps)},
    )


@router.get(
    "/analytics",
    response_model=StandardResponseEnvelope[list[XAnalyticsSnapshotResponseDTO]],
    summary="List Persisted X Account & Post Analytics Snapshots",
)
async def list_x_analytics_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_account_db_id: uuid.UUID | None = Query(default=None),
    scope: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[XAnalyticsSnapshotResponseDTO]]:
    snaps = await service.list_x_analytics(
        db, tenant_context, x_account_db_id=x_account_db_id, scope=scope
    )
    return StandardResponseEnvelope(
        data=[XAnalyticsSnapshotResponseDTO.model_validate(s) for s in snaps],
        meta={"total": len(snaps)},
    )


@router.get(
    "/sync-logs",
    response_model=StandardResponseEnvelope[list[XSyncLogResponseDTO]],
    summary="List X Sync Execution & Estimated Read-Unit Logs",
)
async def list_x_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[XSyncLogResponseDTO]]:
    logs = await service.list_x_sync_logs(db, tenant_context)
    return StandardResponseEnvelope(
        data=[XSyncLogResponseDTO.model_validate(item) for item in logs],
        meta={"total": len(logs)},
    )


# ── Public Webhooks (CRC Handshake + X-Twitter-Webhooks-Signature) ────────────


@router.get(
    "/webhooks",
    response_model=XWebhookChallengeResponseDTO,
    summary="Verify X Webhook CRC Challenge (crc_token -> sha256=<base64>)",
)
async def verify_x_webhook_crc_endpoint(
    crc_token: str = Query(..., min_length=1),
) -> XWebhookChallengeResponseDTO:
    res = service.compute_x_webhook_crc_payload(crc_token)
    return XWebhookChallengeResponseDTO(**res)


@router.post(
    "/webhooks",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StandardResponseEnvelope[WebhookIngestResponseDTO],
    summary="Ingest Verified X Activity Webhook Event via Prompt 17 WebhookEvent",
)
async def ingest_x_webhook_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dispatch_async: bool = Query(default=False),
) -> StandardResponseEnvelope[WebhookIngestResponseDTO]:
    payload_bytes = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    res = await service.ingest_x_webhook(
        db,
        payload_bytes=payload_bytes,
        headers=headers,
        dispatch_async=dispatch_async,
    )
    return StandardResponseEnvelope(data=WebhookIngestResponseDTO(**res))
