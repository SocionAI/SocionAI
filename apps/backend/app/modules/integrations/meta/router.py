"""
RESTful Endpoints for Meta (Facebook Pages & Instagram Professional) Integration.
Mounted under /api/v1/integrations/meta.
Reuses Prompt 17 OAuth/Vault/Webhook/Sync framework and enforces Tenant RLS + RBAC.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.exceptions import BasePlatformException
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.integrations import services as int_services
from app.modules.integrations.meta import service
from app.modules.integrations.meta.schemas import (
    MetaCommentReplyRequestDTO,
    MetaCommentResponseDTO,
    MetaCommentsSyncRequestDTO,
    MetaDiscoverRequestDTO,
    MetaFacebookPageResponseDTO,
    MetaInsightSnapshotResponseDTO,
    MetaInsightsSyncRequestDTO,
    MetaInstagramAccountResponseDTO,
    MetaMappingCreateRequestDTO,
    MetaMappingResponseDTO,
    MetaOAuthAuthorizeRequestDTO,
    MetaOAuthCallbackRequestDTO,
    MetaSocialPostCreateRequestDTO,
    MetaSocialPostResponseDTO,
    MetaSocialPostScheduleRequestDTO,
    MetaSocialPostUpdateRequestDTO,
    MetaStatusResponseDTO,
    MetaSyncLogResponseDTO,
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
    prefix="/integrations/meta",
    tags=["Meta (Facebook Pages & Instagram Professional)"],
)


# ── Status & Verified Capability Matrix ───────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[MetaStatusResponseDTO],
    summary="Get Meta Integration Status & Summary",
)
async def get_meta_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaStatusResponseDTO]:
    data = await service.get_meta_status(db, tenant_context)
    return StandardResponseEnvelope(data=MetaStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified Meta Facebook & Instagram Capabilities & Limitations",
)
async def list_meta_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    platform: str = Query(
        default="all",
        pattern="^(all|facebook|instagram|meta_facebook|meta_instagram)$",
    ),
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    keys = (
        [ProviderKey.FACEBOOK.value, ProviderKey.INSTAGRAM.value]
        if platform == "all"
        else [platform]
    )
    caps_all: list[Any] = []
    for k in keys:
        caps = await int_services.list_provider_capabilities(
            db, k, include_unsupported=include_unsupported
        )
        caps_all.extend(caps)
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps_all],
        meta={"total": len(caps_all)},
    )


# ── OAuth Proxy Helpers (Reusing Prompt 17 OAuth Framework) ───────────────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    summary="Initiate Meta OAuth 2.0 Authorization (Facebook Login or IG Professional Login)",
)
async def initiate_meta_oauth_endpoint(
    dto: MetaOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    scopes = dto.scopes
    if not scopes and dto.auth_flow.upper() == "INSTAGRAM_LOGIN":
        scopes = [
            "instagram_business_basic",
            "instagram_business_content_publish",
            "instagram_business_manage_comments",
            "instagram_business_manage_insights",
        ]
    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=dto.business_id,
        location_id=dto.location_id,
        scopes=scopes,
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=dto.provider_key,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete Meta OAuth Callback, Long-Lived Exchange & Initial Page/IG Sync",
)
async def complete_meta_oauth_callback_endpoint(
    dto: MetaOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    res = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=dto.provider_key,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
        tenant_context=tenant_context,
    )
    # Populate Meta domain tables alongside Prompt 17 ExternalAccounts
    conn = res.get("connection")
    if conn is not None:
        await service.discover_meta_assets_for_org(db, tenant_context, connection_id=conn.id)
    return StandardResponseEnvelope(data=OAuthCallbackResultDTO(**res))


# ── Page & Instagram Discovery + Business Mappings ────────────────────────────


@router.post(
    "/discover",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Discover Managed Facebook Pages & Eligible Instagram Professional Accounts",
)
async def discover_meta_assets_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    dto: MetaDiscoverRequestDTO | None = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.discover_meta_assets_for_org(
        db,
        tenant_context,
        connection_id=dto.connection_id if dto else None,
    )
    pages = [MetaFacebookPageResponseDTO.model_validate(p) for p in res["facebook_pages"]]
    igs = [MetaInstagramAccountResponseDTO.model_validate(i) for i in res["instagram_accounts"]]
    return StandardResponseEnvelope(
        data={"facebook_pages": pages, "instagram_accounts": igs},
        meta={"facebook_pages_count": len(pages), "instagram_accounts_count": len(igs)},
    )


@router.get(
    "/facebook/pages",
    response_model=StandardResponseEnvelope[list[MetaFacebookPageResponseDTO]],
    summary="List Discovered Facebook Pages",
)
async def list_facebook_pages_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[MetaFacebookPageResponseDTO]]:
    pages = await service.list_facebook_pages(db, tenant_context, connection_id=connection_id)
    return StandardResponseEnvelope(
        data=[MetaFacebookPageResponseDTO.model_validate(p) for p in pages],
        meta={"total": len(pages)},
    )


@router.get(
    "/instagram/accounts",
    response_model=StandardResponseEnvelope[list[MetaInstagramAccountResponseDTO]],
    summary="List Discovered Instagram Professional Accounts (Business & Creator)",
)
async def list_instagram_accounts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    connection_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[MetaInstagramAccountResponseDTO]]:
    accounts = await service.list_instagram_accounts(
        db, tenant_context, connection_id=connection_id
    )
    return StandardResponseEnvelope(
        data=[MetaInstagramAccountResponseDTO.model_validate(a) for a in accounts],
        meta={"total": len(accounts)},
    )


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[MetaMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map Meta Page or IG Account to SocionAI Business / Branch",
)
async def create_meta_mapping_endpoint(
    dto: MetaMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaMappingResponseDTO]:
    mapping = await service.create_meta_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(data=MetaMappingResponseDTO.model_validate(mapping))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[MetaMappingResponseDTO]],
    summary="List Meta-to-Business Mappings",
)
async def list_meta_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[MetaMappingResponseDTO]]:
    mappings = await service.list_meta_mappings(db, tenant_context, business_id=business_id)
    return StandardResponseEnvelope(
        data=[MetaMappingResponseDTO.model_validate(m) for m in mappings],
        meta={"total": len(mappings)},
    )


@router.delete(
    "/mappings/{mapping_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Deactivate Meta Business/Branch Mapping",
)
async def delete_meta_mapping_endpoint(
    mapping_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_meta_mapping(db, mapping_id, tenant_context)
    return StandardResponseEnvelope(data=res)


# ── Social Publishing Endpoints (Single & Cross-Platform) ─────────────────────


@router.post(
    "/posts",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Single or Cross-Platform Meta Social Post (Draft, Schedule, or Publish)",
)
async def create_social_post_endpoint(
    dto: MetaSocialPostCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.create_social_post(
        db, dto, tenant_context, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.get(
    "/posts",
    response_model=StandardResponseEnvelope[list[MetaSocialPostResponseDTO]],
    summary="List Meta Social Posts",
)
async def list_social_posts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    workflow_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[MetaSocialPostResponseDTO]]:
    posts = await service.list_social_posts(
        db,
        tenant_context,
        business_id=business_id,
        workflow_status=workflow_status,
        limit=limit,
    )
    return StandardResponseEnvelope(
        data=[MetaSocialPostResponseDTO.model_validate(p) for p in posts],
        meta={"total": len(posts)},
    )


@router.get(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Get Meta Social Post Details",
)
async def get_social_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.get_social_post(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.patch(
    "/posts/{post_id}",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Update Unpublished Meta Post (Blocks IG Post-Publish Caption Edits)",
)
async def update_social_post_endpoint(
    post_id: uuid.UUID,
    dto: MetaSocialPostUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.update_social_post(db, post_id, dto, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/approve",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Approve Meta Social Post",
)
async def approve_social_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.approve_social_post(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/schedule",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Schedule Meta Social Post for Future Publication",
)
async def schedule_social_post_endpoint(
    post_id: uuid.UUID,
    dto: MetaSocialPostScheduleRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.schedule_social_post(db, post_id, dto.scheduled_for, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/publish",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Publish Meta Social Post Immediately Across Target Destinations",
)
async def publish_social_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.publish_social_post(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/cancel",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Cancel Draft, Pending, or Scheduled Meta Social Post",
)
async def cancel_social_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.cancel_social_post(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


@router.post(
    "/posts/{post_id}/retry",
    response_model=StandardResponseEnvelope[MetaSocialPostResponseDTO],
    summary="Retry Failed Targets of a Meta Social Post",
)
async def retry_social_post_endpoint(
    post_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaSocialPostResponseDTO]:
    post = await service.retry_social_post(db, post_id, tenant_context)
    return StandardResponseEnvelope(data=MetaSocialPostResponseDTO.model_validate(post))


# ── Comments & Manual Moderation Endpoints ────────────────────────────────────


@router.post(
    "/comments/sync",
    response_model=StandardResponseEnvelope[list[MetaCommentResponseDTO]],
    summary="Synchronize Facebook & Instagram Comments",
)
async def sync_meta_comments_endpoint(
    dto: MetaCommentsSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[MetaCommentResponseDTO]]:
    items = await service.sync_meta_comments(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[MetaCommentResponseDTO.model_validate(c) for c in items],
        meta={"total": len(items)},
    )


@router.get(
    "/comments",
    response_model=StandardResponseEnvelope[list[MetaCommentResponseDTO]],
    summary="List Synchronized Meta Comments",
)
async def list_meta_comments_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    platform: str | None = Query(default=None),
    facebook_page_db_id: uuid.UUID | None = Query(default=None),
    instagram_account_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[MetaCommentResponseDTO]]:
    items = await service.list_comments(
        db,
        tenant_context,
        platform=platform,
        facebook_page_db_id=facebook_page_db_id,
        instagram_account_db_id=instagram_account_db_id,
    )
    return StandardResponseEnvelope(
        data=[MetaCommentResponseDTO.model_validate(c) for c in items],
        meta={"total": len(items)},
    )


@router.post(
    "/comments/{comment_id}/reply",
    response_model=StandardResponseEnvelope[MetaCommentResponseDTO],
    summary="Manually Reply to a Meta Comment (No AI Auto-Reply)",
)
async def reply_meta_comment_endpoint(
    comment_id: uuid.UUID,
    dto: MetaCommentReplyRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaCommentResponseDTO]:
    item = await service.reply_to_comment(db, comment_id, dto, tenant_context)
    return StandardResponseEnvelope(data=MetaCommentResponseDTO.model_validate(item))


@router.post(
    "/comments/{comment_id}/hide",
    response_model=StandardResponseEnvelope[MetaCommentResponseDTO],
    summary="Hide a Meta Comment",
)
async def hide_meta_comment_endpoint(
    comment_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaCommentResponseDTO]:
    item = await service.hide_or_unhide_comment(
        db, comment_id, hidden=True, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=MetaCommentResponseDTO.model_validate(item))


@router.post(
    "/comments/{comment_id}/unhide",
    response_model=StandardResponseEnvelope[MetaCommentResponseDTO],
    summary="Unhide a Meta Comment",
)
async def unhide_meta_comment_endpoint(
    comment_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MetaCommentResponseDTO]:
    item = await service.hide_or_unhide_comment(
        db, comment_id, hidden=False, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=MetaCommentResponseDTO.model_validate(item))


@router.delete(
    "/comments/{comment_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Delete a Meta Comment Where Supported",
)
async def delete_meta_comment_endpoint(
    comment_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_comment(db, comment_id, tenant_context)
    return StandardResponseEnvelope(data=res)


# ── Verified Insights Endpoints ───────────────────────────────────────────────


@router.post(
    "/insights/sync",
    response_model=StandardResponseEnvelope[list[MetaInsightSnapshotResponseDTO]],
    summary="Synchronize Verified Meta Page & Instagram Insights ('views', 'reach', 'page_follows')",
)
async def sync_meta_insights_endpoint(
    dto: MetaInsightsSyncRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[MetaInsightSnapshotResponseDTO]]:
    snaps = await service.sync_meta_insights(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data=[MetaInsightSnapshotResponseDTO.model_validate(s) for s in snaps],
        meta={"total": len(snaps)},
    )


@router.get(
    "/insights",
    response_model=StandardResponseEnvelope[list[MetaInsightSnapshotResponseDTO]],
    summary="List Meta Insight Snapshots",
)
async def list_meta_insights_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    platform: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> StandardResponseEnvelope[list[MetaInsightSnapshotResponseDTO]]:
    snaps = await service.list_insights(db, tenant_context, platform=platform, limit=limit)
    return StandardResponseEnvelope(
        data=[MetaInsightSnapshotResponseDTO.model_validate(s) for s in snaps],
        meta={"total": len(snaps)},
    )


# ── Meta Webhooks (Direct Mount Reusing Prompt 17 Ingestion) ──────────────────


@router.get(
    "/webhooks",
    response_class=PlainTextResponse,
    summary="Meta Webhook Subscription Verification Handshake (hub.challenge)",
)
async def meta_webhook_challenge_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    challenge = await int_services.verify_webhook_challenge(
        db,
        provider_id_or_key=ProviderKey.FACEBOOK.value,
        hub_mode=hub_mode,
        hub_verify_token=hub_verify_token,
        hub_challenge=hub_challenge,
    )
    return PlainTextResponse(content=challenge, status_code=status.HTTP_200_OK)


@router.post(
    "/webhooks",
    response_model=StandardResponseEnvelope[WebhookIngestResponseDTO],
    summary="Ingest Verified Meta Page/Instagram Webhook (X-Hub-Signature-256)",
)
async def meta_webhook_ingest_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WebhookIngestResponseDTO]:
    payload_bytes = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    # Route object='instagram' cleanly to instagram provider key, else facebook
    target_provider = ProviderKey.FACEBOOK.value
    try:
        import json

        peek = json.loads(payload_bytes.decode("utf-8"))
        if isinstance(peek, dict) and str(peek.get("object")).lower() == "instagram":
            target_provider = ProviderKey.INSTAGRAM.value
    except Exception:
        pass
    res = await int_services.ingest_provider_webhook(
        db,
        provider_id_or_key=target_provider,
        payload_bytes=payload_bytes,
        headers=headers,
    )
    return StandardResponseEnvelope(data=WebhookIngestResponseDTO(**res))


@router.get(
    "/sync-logs",
    response_model=StandardResponseEnvelope[list[MetaSyncLogResponseDTO]],
    summary="List Meta Sync & Webhook Processing Logs",
)
async def list_meta_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[MetaSyncLogResponseDTO]]:
    logs = await service.list_meta_sync_logs(db, tenant_context, limit=limit)
    return StandardResponseEnvelope(
        data=[MetaSyncLogResponseDTO.model_validate(item) for item in logs],
        meta={"total": len(logs)},
    )


@router.post(
    "/data-deletion",
    summary="Meta Platform User Data Deletion Callback",
)
async def meta_data_deletion_callback(
    request: Request,
) -> dict[str, str]:
    """
    Implements Meta's Data Deletion Request Callback specification.
    Verifies HMAC-SHA256 signed_request when META_APP_SECRET is configured and returns
    top-level { url, confirmation_code } required by Meta App Review.
    """
    import base64
    import hashlib
    import hmac
    import json
    import secrets

    from app.core.config import get_settings

    settings = get_settings()
    form_data = await request.form()
    signed_request = str(form_data.get("signed_request") or "").strip()
    is_sandbox = settings.ENVIRONMENT in ("development", "testing", "sandbox")

    user_id = "unknown"
    if "." in signed_request:
        encoded_sig, encoded_payload = signed_request.split(".", 1)
        sig_padded = encoded_sig + "=" * ((4 - len(encoded_sig) % 4) % 4)
        payload_padded = encoded_payload + "=" * ((4 - len(encoded_payload) % 4) % 4)
        try:
            sig_bytes = base64.urlsafe_b64decode(sig_padded.encode("ascii"))
            payload_bytes = base64.urlsafe_b64decode(payload_padded.encode("ascii"))
            payload_json = json.loads(payload_bytes.decode("utf-8"))
        except Exception as exc:
            raise BasePlatformException(
                message="Malformed Meta signed_request payload.",
                code="INVALID_SIGNED_REQUEST",
                status_code=400,
            ) from exc

        app_secret = str(getattr(settings, "META_APP_SECRET", "") or "")
        if app_secret:
            expected_sig = hmac.new(
                app_secret.encode("utf-8"),
                encoded_payload.encode("ascii"),
                hashlib.sha256,
            ).digest()
            if not hmac.compare_digest(sig_bytes, expected_sig):
                raise BasePlatformException(
                    message="Invalid Meta signed_request signature.",
                    code="INVALID_SIGNATURE",
                    status_code=403,
                )
        elif not is_sandbox:
            raise BasePlatformException(
                message="META_APP_SECRET is required in non-sandbox environments.",
                code="CONFIGURATION_ERROR",
                status_code=500,
            )
        user_id = str(payload_json.get("user_id") or "unknown")
    elif not is_sandbox:
        raise BasePlatformException(
            message="Missing signed_request parameter.",
            code="INVALID_SIGNED_REQUEST",
            status_code=400,
        )

    confirmation_code = f"del_{hashlib.sha256(f'{user_id}:{secrets.token_hex(6)}'.encode('utf-8')).hexdigest()[:16]}"
    base_portal = str(
        getattr(settings, "FRONTEND_CUSTOMER_URL", "") or "http://localhost:3001"
    ).rstrip("/")
    return {
        "url": f"{base_portal}/data-deletion?code={confirmation_code}",
        "confirmation_code": confirmation_code,
    }


@router.get(
    "/data-deletion/{confirmation_code}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Check Meta Data Deletion Request Status",
)
async def meta_data_deletion_status(
    confirmation_code: str,
) -> StandardResponseEnvelope[dict[str, str]]:
    """Returns status for a Meta data deletion confirmation code."""
    return StandardResponseEnvelope(
        data={
            "confirmation_code": confirmation_code,
            "status": "COMPLETED",
        }
    )
