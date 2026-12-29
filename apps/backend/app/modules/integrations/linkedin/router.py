"""
RESTful Endpoints for LinkedIn Professional & Organization Integration.
Mounted under /api/v1/integrations/linkedin.
Reuses Prompt 17 OAuth/Vault/Webhook/Sync framework and enforces Tenant RLS + RBAC.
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
from app.modules.integrations.linkedin import service
from app.modules.integrations.linkedin.schemas import (
    LinkedInAnalyticsSnapshotResponseDTO,
    LinkedInAnalyticsSyncRequestDTO,
    LinkedInCommentReplyRequestDTO,
    LinkedInCommentResponseDTO,
    LinkedInCommentsSyncRequestDTO,
    LinkedInDiscoverRequestDTO,
    LinkedInMappingCreateRequestDTO,
    LinkedInMappingResponseDTO,
    LinkedInMediaPresignRequestDTO,
    LinkedInMediaPresignResponseDTO,
    LinkedInMemberProfileResponseDTO,
    LinkedInOAuthAuthorizeRequestDTO,
    LinkedInOAuthCallbackRequestDTO,
    LinkedInOrganizationResponseDTO,
    LinkedInPostCreateRequestDTO,
    LinkedInPostResponseDTO,
    LinkedInPostScheduleRequestDTO,
    LinkedInPostUpdateRequestDTO,
    LinkedInStatusResponseDTO,
    LinkedInSyncLogResponseDTO,
    LinkedInSyncRequestDTO,
    LinkedInWebhookChallengeResponseDTO,
)
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.schemas import (
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
    OAuthCallbackResultDTO,
    ProviderCapabilityDTO,
    WebhookIngestResponseDTO,
)

router = APIRouter(
    prefix="/integrations/linkedin",
    tags=["LinkedIn Professional & Organization"],
)


# ── Status & Verified Capability Matrix ───────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[LinkedInStatusResponseDTO],
    summary="Get LinkedIn Integration Status & Summary",
)
async def get_linkedin_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LinkedInStatusResponseDTO]:
    data = await service.get_linkedin_status(db, tenant_context)
    return StandardResponseEnvelope(data=LinkedInStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified LinkedIn Capabilities & Policy Restrictions",
)
async def list_linkedin_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db, ProviderKey.LINKEDIN.value, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── OAuth Proxy Helpers (Reusing Prompt 17 OAuth Framework) ───────────────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate LinkedIn OAuth 2.0 Authorization (Community Management or OIDC Share)",
)
async def initiate_linkedin_oauth_endpoint(
    dto: LinkedInOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    scopes = dto.scopes
    if not scopes and dto.auth_profile.upper() == "MEMBER_SHARE_OIDC":
        scopes = ["openid", "profile", "email", "w_member_social"]
    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=scopes,
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.LINKEDIN.value,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete LinkedIn OAuth Callback & Initial Member/Organization Discovery",
)
async def complete_linkedin_oauth_callback_endpoint(
    dto: LinkedInOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.LINKEDIN.value,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
        tenant_context=tenant_context,
    )
    conn = res.get("connection")
    if conn is not None:
        await service.discover_linkedin_assets_for_org(db, tenant_context, connection_id=conn.id)
    return StandardResponseEnvelope(data=OAuthCallbackResultDTO(**res))


# ── Member Profile & Company Organization Discovery ───────────────────────────


@router.post(
    "/discover",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Discover LinkedIn Member Identity (/v2/userinfo) & Administered Organizations",
)
async def discover_linkedin_assets_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: LinkedInDiscoverRequestDTO | None = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.discover_linkedin_assets_for_org(
        db,
        tenant_context,
        connection_id=dto.connection_id if dto else None,
    )
    members = [LinkedInMemberProfileResponseDTO.model_validate(m) for m in res["member_profiles"]]
    orgs = [LinkedInOrganizationResponseDTO.model_validate(o) for o in res["organizations"]]
    return StandardResponseEnvelope(
        data={"member_profiles": members, "organizations": orgs},
        meta={"member_profiles_count": len(members), "organizations_count": len(orgs)},
    )


@router.get(
    "/members",
    response_model=StandardResponseEnvelope[list[LinkedInMemberProfileResponseDTO]],
    summary="List Discovered LinkedIn Member Identities",
)
async def list_linkedin_members_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[LinkedInMemberProfileResponseDTO]]:
    rows = await service.list_member_profiles(db, tenant_context, connection_id=connection_id)
    return StandardResponseEnvelope(
        data=[LinkedInMemberProfileResponseDTO.model_validate(m) for m in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/organizations",
    response_model=StandardResponseEnvelope[list[LinkedInOrganizationResponseDTO]],
    summary="List Discovered LinkedIn Company Organization Pages",
)
async def list_linkedin_organizations_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[LinkedInOrganizationResponseDTO]]:
    rows = await service.list_linkedin_organizations(
        db, tenant_context, connection_id=connection_id
    )
    return StandardResponseEnvelope(
        data=[LinkedInOrganizationResponseDTO.model_validate(o) for o in rows],
        meta={"total": len(rows)},
    )


# ── Business & Branch Mappings ────────────────────────────────────────────────


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[LinkedInMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map LinkedIn Organization or Member Profile to SocionAI Business / Branch",
)
async def create_linkedin_mapping_endpoint(
    dto: LinkedInMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LinkedInMappingResponseDTO]:
    mapping = await service.create_linkedin_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(data=LinkedInMappingResponseDTO.model_validate(mapping))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[LinkedInMappingResponseDTO]],
    summary="List LinkedIn-to-Business Mappings",
)
async def list_linkedin_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[LinkedInMappingResponseDTO]]:
    rows = await service.list_linkedin_mappings(db, tenant_context, business_id=business_id)
    return StandardResponseEnvelope(
        data=[LinkedInMappingResponseDTO.model_validate(m) for m in rows],
        meta={"total": len(rows)},
    )


@router.delete(
    "/mappings/{mapping_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Deactivate LinkedIn Business/Branch Mapping",
)
async def delete_linkedin_mapping_endpoint(
    mapping_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_linkedin_mapping(db, mapping_id, tenant_context)
    return StandardResponseEnvelope(data=res)


# ── Media Presign & Multi-Format /rest/posts Publishing ───────────────────────


@router.post(
    "/media/presign-upload",
    response_model=StandardResponseEnvelope[LinkedInMediaPresignResponseDTO],
    summary="Issue S3 Pre-Signed URL for LinkedIn Image, Video, or Document Upload",
)
async def presign_linkedin_media_endpoint(
    dto: LinkedInMediaPresignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> StandardResponseEnvelope[LinkedInMediaPresignResponseDTO]:
    res = service.presign_linkedin_media_upload(dto, tenant_context)
    return StandardResponseEnvelope(data=LinkedInMediaPresignResponseDTO(**res))


@router.post(
    "/posts",
    response_model=StandardResponseEnvelope[LinkedInPostResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create LinkedIn Post (Text, Article, Single/Multi-Image, Video, Document, Poll)",
)
async def create_linkedin_post_endpoint(
    dto: LinkedInPostCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[LinkedInPostResponseDTO]:
    post = await service.create_linkedin_post(
        db, dto, tenant_context, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=LinkedInPostResponseDTO.model_validate(post))


@router.get(
    "/posts",
    response_model=StandardResponseEnvelope[list[LinkedInPostResponseDTO]],
    summary="List LinkedIn Posts & Scheduled Queue",
)
async def list_linkedin_posts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    workflow_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[LinkedInPostResponseDTO]]:
    posts = await service.list_linkedin_posts(
        db,
        tenant_context,
        business_id=business_id,
        workflow_status=workflow_status,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[LinkedInPostResponseDTO.model_validate(p) for p in posts],
        meta={"total": len(posts)},
    )


@router.patch(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[LinkedInPostResponseDTO],
    summary="Update Draft or Scheduled LinkedIn Post",
)
async def update_linkedin_post_endpoint(
    post_id: uuid.UUID,
    dto: LinkedInPostUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LinkedInPostResponseDTO]:
    post = await service.update_linkedin_post(db, post_id, dto, tenant_context)
    return StandardResponseEnvelope(data=LinkedInPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/schedule",
    response_model=StandardResponseEnvelope[LinkedInPostResponseDTO],
    summary="Schedule LinkedIn Post in SocionAI Celery Scheduler",
)
async def schedule_linkedin_post_endpoint(
    post_id: uuid.UUID,
    dto: LinkedInPostScheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LinkedInPostResponseDTO]:
    post = await service.schedule_linkedin_post(db, post_id, dto.scheduled_for, tenant_context)
    return StandardResponseEnvelope(data=LinkedInPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/publish",
    response_model=StandardResponseEnvelope[LinkedInPostResponseDTO],
    summary="Publish Approved/Draft LinkedIn Post Immediately (/rest/posts)",
)
async def publish_linkedin_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LinkedInPostResponseDTO]:
    post = await service.publish_linkedin_post_now(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=LinkedInPostResponseDTO.model_validate(post))


@router.delete(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Delete Published or Cancel Scheduled LinkedIn Post",
)
async def delete_linkedin_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_linkedin_post(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=res)


# ── Comments & Manual Moderation Endpoints ────────────────────────────────────


@router.post(
    "/comments/sync",
    response_model=StandardResponseEnvelope[list[LinkedInCommentResponseDTO]],
    summary="Sync LinkedIn Organization Post Comments & Social Reactions",
)
async def sync_linkedin_comments_endpoint(
    dto: LinkedInCommentsSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[LinkedInCommentResponseDTO]]:
    items = await service.sync_linkedin_comments(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[LinkedInCommentResponseDTO.model_validate(c) for c in items],
        meta={"total": len(items)},
    )


@router.get(
    "/comments",
    response_model=StandardResponseEnvelope[list[LinkedInCommentResponseDTO]],
    summary="List Synced LinkedIn Comments",
)
async def list_linkedin_comments_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    linkedin_organization_db_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> StandardResponseEnvelope[list[LinkedInCommentResponseDTO]]:
    items = await service.list_linkedin_comments(
        db,
        tenant_context,
        linkedin_organization_db_id=linkedin_organization_db_id,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[LinkedInCommentResponseDTO.model_validate(c) for c in items],
        meta={"total": len(items)},
    )


@router.post(
    "/comments/{comment_id}/reply",
    response_model=StandardResponseEnvelope[LinkedInCommentResponseDTO],
    summary="Reply to a LinkedIn Comment (Manual Operator Moderation Only)",
)
async def reply_linkedin_comment_endpoint(
    comment_id: uuid.UUID,
    dto: LinkedInCommentReplyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LinkedInCommentResponseDTO]:
    item = await service.reply_to_linkedin_comment(db, comment_id, dto.text, tenant_context)
    return StandardResponseEnvelope(data=LinkedInCommentResponseDTO.model_validate(item))


@router.delete(
    "/comments/{comment_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Delete a LinkedIn Organization Comment",
)
async def delete_linkedin_comment_endpoint(
    comment_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_linkedin_comment(db, comment_id, tenant_context)
    return StandardResponseEnvelope(data=res)


# ── Analytics & Sync Endpoints ────────────────────────────────────────────────


@router.post(
    "/analytics/sync",
    response_model=StandardResponseEnvelope[list[LinkedInAnalyticsSnapshotResponseDTO]],
    summary="Sync LinkedIn Organization Share, Follower, Page & Scoped Member Analytics",
)
async def sync_linkedin_analytics_endpoint(
    dto: LinkedInAnalyticsSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[LinkedInAnalyticsSnapshotResponseDTO]]:
    snaps = await service.sync_linkedin_analytics(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[LinkedInAnalyticsSnapshotResponseDTO.model_validate(s) for s in snaps],
        meta={"total": len(snaps)},
    )


@router.get(
    "/analytics/snapshots",
    response_model=StandardResponseEnvelope[list[LinkedInAnalyticsSnapshotResponseDTO]],
    summary="List LinkedIn Analytics Snapshots",
)
async def list_linkedin_analytics_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    target_urn: str | None = Query(default=None),
    metric_scope: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> StandardResponseEnvelope[list[LinkedInAnalyticsSnapshotResponseDTO]]:
    snaps = await service.list_analytics_snapshots(
        db,
        tenant_context,
        target_urn=target_urn,
        metric_scope=metric_scope,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[LinkedInAnalyticsSnapshotResponseDTO.model_validate(s) for s in snaps],
        meta={"total": len(snaps)},
    )


@router.post(
    "/sync",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Trigger Consolidated LinkedIn Sync (Assets, Comments, Analytics)",
)
async def sync_linkedin_all_endpoint(
    dto: LinkedInSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.run_linkedin_sync(db, dto, tenant_context)
    return StandardResponseEnvelope(data=res)


@router.get(
    "/sync-logs",
    response_model=StandardResponseEnvelope[list[LinkedInSyncLogResponseDTO]],
    summary="List LinkedIn Sync & Quota Telemetry Logs",
)
async def list_linkedin_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[LinkedInSyncLogResponseDTO]]:
    logs = await service.list_linkedin_sync_logs(db, tenant_context, limit=limit)
    return StandardResponseEnvelope(
        data=[LinkedInSyncLogResponseDTO.model_validate(item) for item in logs],
        meta={"total": len(logs)},
    )


# ── LinkedIn Webhooks (challengeCode HMAC + X-LI-Signature Push) ──────────────


@router.get(
    "/webhooks",
    response_model=LinkedInWebhookChallengeResponseDTO,
    summary="LinkedIn Webhook URL Ownership Validation (challengeCode HMAC-SHA256)",
)
async def linkedin_webhook_challenge_endpoint(
    challenge_code: str = Query(..., alias="challengeCode"),
) -> LinkedInWebhookChallengeResponseDTO:
    data = service.resolve_linkedin_webhook_challenge(challenge_code)
    return LinkedInWebhookChallengeResponseDTO(**data)


@router.post(
    "/webhooks",
    response_model=StandardResponseEnvelope[WebhookIngestResponseDTO],
    summary="Ingest Verified LinkedIn Organization Social Action Notification Webhook",
)
async def linkedin_webhook_ingest_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WebhookIngestResponseDTO]:
    payload_bytes = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    res = await int_services.ingest_provider_webhook(
        db,
        provider_id_or_key=ProviderKey.LINKEDIN.value,
        payload_bytes=payload_bytes,
        headers=headers,
    )
    return StandardResponseEnvelope(data=WebhookIngestResponseDTO(**res))
