"""
Unified Publishing Channel Adapters & Adapter Registry (Prompt 28).
Wraps existing verified integration services (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`,
`whatsapp`) behind the standard `PublishingChannelAdapterPort` without duplicating OAuth, encryption,
or HTTP client logic. Enforces honest capabilities and zero silent simulation.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.storage import build_presigned_media_url
from app.core.tenancy import TenantContext
from app.modules.integrations import services as int_services
from app.modules.integrations.gbp import service as gbp_service
from app.modules.integrations.gbp.schemas import GBPPostCreateRequestDTO
from app.modules.integrations.linkedin import service as linkedin_service
from app.modules.integrations.linkedin.schemas import (
    LinkedInMediaItemInputDTO,
    LinkedInPostCreateRequestDTO,
)
from app.modules.integrations.meta import service as meta_service
from app.modules.integrations.meta.schemas import (
    MetaMediaItemInputDTO,
    MetaPostDestinationInputDTO,
    MetaSocialPostCreateRequestDTO,
)
from app.modules.integrations.pinterest import service as pinterest_service
from app.modules.integrations.pinterest.client import PinterestApiError
from app.modules.integrations.pinterest.schemas import PinterestPinCreateRequestDTO
from app.modules.integrations.resilience import ProviderErrorCategory, classify_provider_error
from app.modules.integrations.tiktok import service as tiktok_service
from app.modules.integrations.tiktok.schemas import TikTokVideoCreateRequestDTO
from app.modules.integrations.whatsapp import service as whatsapp_service
from app.modules.integrations.whatsapp.schemas import WhatsAppSendMessageRequestDTO
from app.modules.integrations.x import service as x_service
from app.modules.integrations.x.schemas import (
    XMediaRegisterRequestDTO,
    XPostCreateRequestDTO,
    XThreadSegmentInputDTO,
)
from app.modules.integrations.youtube import service as youtube_service
from app.modules.integrations.youtube.client import YouTubeApiError
from app.modules.integrations.youtube.schemas import YouTubeVideoCreateRequestDTO
from app.modules.publishing.ports import (
    ConnectedDestinationAccount,
    PublishingChannelAdapterPort,
    PublishingDispatchRequest,
    PublishingDispatchResult,
)

ACTIVE_CONNECTION_STATES: frozenset[str] = frozenset({"CONNECTED", "ACTIVE", "EXPIRING_SOON"})


def _is_connection_active(status_value: str | None) -> bool:
    if status_value is None:
        return True
    return status_value.upper() in ACTIVE_CONNECTION_STATES


async def _load_connection_status_map(
    db: AsyncSession, tenant_context: TenantContext, *, provider_key: str | None = None
) -> dict[uuid.UUID, str]:
    """Loads active tenant IntegrationConnection status map safely across provider aliases."""
    connections = await int_services.list_connections(db, tenant_context)
    return {conn.id: str(conn.status) for conn in connections}


def _resolve_external_media_url(media_item: dict[str, Any]) -> str | None:
    """
    Resolves a safe HTTPS URL for external channel pull-fetching.
    Never downgrades SSRF checks for user URLs; translates local MinIO sandbox URLs into a
    deterministic sandbox CDN HTTPS endpoint ONLY when ENABLE_SANDBOX_MODE is active.
    """
    source_url = media_item.get("source_url") or media_item.get("public_url")
    if isinstance(source_url, str) and source_url.strip().startswith("https://"):
        return source_url.strip()

    s3_key = media_item.get("s3_key")
    if not s3_key:
        return None
    presigned = build_presigned_media_url(str(s3_key), expires_in_seconds=3600, method="GET")
    if (
        presigned.startswith("https://")
        and "localhost" not in presigned
        and "minio" not in presigned
    ):
        return presigned

    if get_settings().ENABLE_SANDBOX_MODE:
        token = str(media_item.get("media_ref_token") or media_item.get("id") or "staged")
        safe_name = str(media_item.get("filename") or "asset.bin").replace("/", "_")
        return f"https://media-sandbox.socionai-cdn.example/staged/{token}/{safe_name}"
    return None


def _combine_post_copy(req: PublishingDispatchRequest) -> str:
    variant = req.variant_payload or {}
    raw_body = str(variant.get("caption") or variant.get("text") or req.body_text or "").strip()
    tags = [f"#{t.lstrip('#')}" for t in (req.hashtags or []) if str(t).strip()]
    if tags:
        tags_str = " ".join(tags)
        if tags_str not in raw_body:
            return f"{raw_body}\n\n{tags_str}".strip() if raw_body else tags_str
    return raw_body


def _normalize_exception(exc: Exception, provider_key: str) -> PublishingDispatchResult:
    status_code = getattr(exc, "status_code", None)
    error_code = str(
        getattr(exc, "code", None)
        or getattr(exc, "reason", None)
        or getattr(exc, "error_code", None)
        or type(exc).__name__
    )
    message = str(getattr(exc, "message", None) or str(exc) or f"{provider_key} dispatch error")
    if isinstance(exc, (YouTubeApiError, PinterestApiError)):
        status_code = getattr(exc, "status_code", status_code)
    cat, should_retry = classify_provider_error(
        status_code=status_code if isinstance(status_code, int) else None,
        error_code=error_code,
        message=message,
    )
    requires_reauth = cat in {
        ProviderErrorCategory.PERMANENT_AUTH,
        ProviderErrorCategory.PERMANENT_PERMISSION,
    }
    msg_l = message.lower()
    ambiguous = (
        status_code in {502, 503, 504}
        or "timeout" in msg_l
        or "timed out" in msg_l
        or "ambiguous" in msg_l
    )
    if isinstance(exc, ValidationException):
        should_retry = False
        cat = ProviderErrorCategory.PERMANENT_BAD_REQUEST
    return PublishingDispatchResult(
        status="REQUIRES_ATTENTION" if requires_reauth else "FAILED",
        error_code=error_code[:80],
        error_message=message[:1000],
        error_category=cat.value,
        is_retryable=should_retry,
        ambiguous_provider_state=ambiguous,
        requires_reauth=requires_reauth,
    )


class GoogleBusinessProfilePublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "google_business_profile"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        locs = await gbp_service.list_gbp_locations(db, tenant_context, business_id=business_id)
        conn_map = await _load_connection_status_map(
            db, tenant_context, provider_key="google_business_profile"
        )
        results: list[ConnectedDestinationAccount] = []
        for loc in locs:
            conn_status = conn_map.get(loc.connection_id, "ACTIVE")
            eligible = (
                _is_connection_active(conn_status)
                and bool(loc.is_verified)
                and not bool(loc.is_suspended)
                and bool(loc.can_publish_posts)
            )
            reason: str | None = None
            if not _is_connection_active(conn_status):
                reason = f"Google connection status is {conn_status}; reconnection required."
            elif not loc.is_verified:
                reason = "GBP location is unverified; Google prohibits publishing local posts."
            elif loc.is_suspended:
                reason = "GBP location is suspended."
            elif not loc.can_publish_posts:
                reason = "GBP location lacks local posting eligibility."

            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(loc.id),
                    integration_connection_id=loc.connection_id,
                    destination_label=loc.title,
                    account_type="GBP_LOCATION",
                    connection_status=conn_status,
                    business_id=loc.active_mapping.business_id if loc.active_mapping else None,
                    location_id=loc.active_mapping.location_id if loc.active_mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=reason,
                    granted_scopes=[],
                    metadata={
                        "google_location_name": loc.google_location_name,
                        "is_verified": loc.is_verified,
                        "can_publish_posts": loc.can_publish_posts,
                    },
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        all_dests = await self.list_publishable_destinations(db, tenant_context=tenant_context)
        for d in all_dests:
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("GoogleBusinessLocation", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        variant = req.variant_payload or {}
        topic_type = str(variant.get("topic_type") or "STANDARD").upper()
        summary = _combine_post_copy(req)[:1500]
        media_items: list[dict[str, Any]] = []
        for asset in req.media_assets:
            if str(asset.get("media_kind") or "").upper() != "IMAGE":
                continue
            url = _resolve_external_media_url(asset)
            if url:
                media_items.append({"media_format": "PHOTO", "source_url": url})
        cta = variant.get("call_to_action")
        if not cta and req.link_url:
            cta = {"actionType": "LEARN_MORE", "url": req.link_url}
        dto = GBPPostCreateRequestDTO(
            gbp_location_id=uuid.UUID(req.external_account_ref_id),
            topic_type=topic_type,
            summary=summary or req.title,
            language_code=str(variant.get("language_code") or "en"),
            call_to_action=cta if isinstance(cta, dict) else None,
            event_payload=variant.get("event_payload") if topic_type == "EVENT" else None,
            offer_payload=variant.get("offer_payload") if topic_type == "OFFER" else None,
            media_items=media_items,
            publish_immediately=True,
        )
        try:
            post = await gbp_service.create_post(
                db,
                dto=dto,
                tenant_context=tenant_context,
                idempotency_key=req.idempotency_key,
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if str(post.status).upper() == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=post.remote_post_id or post.local_post_name,
                external_post_url=post.search_url,
                downstream_entity_type="GoogleBusinessPost",
                downstream_entity_id=str(post.id),
                provider_response=dict(post.raw_payload or {}),
            )
        cat, should_retry = classify_provider_error(
            error_code=post.failure_code, message=post.failure_message
        )
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="GoogleBusinessPost",
            downstream_entity_id=str(post.id),
            error_code=post.failure_code or "GBP_PUBLISH_FAILED",
            error_message=post.failure_message or f"GBP post ended in status {post.status}",
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        posts = await gbp_service.list_posts(
            db,
            tenant_context=tenant_context,
            gbp_location_id=uuid.UUID(req.external_account_ref_id),
            limit=50,
        )
        for p in posts:
            matched = (
                downstream_entity_id and str(p.id) == downstream_entity_id
            ) or p.idempotency_key == req.idempotency_key
            if matched and str(p.status).upper() == "PUBLISHED":
                return PublishingDispatchResult(
                    status="PUBLISHED",
                    external_post_id=p.remote_post_id or p.local_post_name,
                    external_post_url=p.search_url,
                    downstream_entity_type="GoogleBusinessPost",
                    downstream_entity_id=str(p.id),
                    provider_response=dict(p.raw_payload or {}),
                )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        return True


class MetaFacebookPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "facebook"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        pages = await meta_service.list_facebook_pages(db, tenant_context)
        mappings = await meta_service.list_meta_mappings(
            db, tenant_context, business_id=business_id
        )
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="meta")
        map_by_page = {m.facebook_page_db_id: m for m in mappings if m.facebook_page_db_id}

        results: list[ConnectedDestinationAccount] = []
        for p in pages:
            mapping = map_by_page.get(p.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(p.connection_id, "ACTIVE")
            eligible = _is_connection_active(conn_status)
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(p.id),
                    integration_connection_id=p.connection_id,
                    destination_label=p.page_name,
                    account_type="FACEBOOK_PAGE",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=None if eligible else f"Meta connection is {conn_status}.",
                    granted_scopes=[],
                    metadata={"page_id": p.page_id, "linked_ig_user_id": p.linked_ig_user_id},
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("MetaFacebookPage", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        variant = req.variant_payload or {}
        caption = _combine_post_copy(req)[:63206]
        link_url = str(variant.get("link_url") or req.link_url or "").strip() or None
        media_dtos: list[MetaMediaItemInputDTO] = []
        for asset in req.media_assets:
            url = _resolve_external_media_url(asset)
            if not url:
                continue
            kind = "VIDEO" if str(asset.get("media_kind") or "").upper() == "VIDEO" else "IMAGE"
            media_dtos.append(
                MetaMediaItemInputDTO(
                    url=url,
                    media_kind=kind,
                    mime_type=asset.get("mime_type"),
                    file_size_bytes=asset.get("byte_length") or None,
                )
            )
        if any(m.media_kind == "VIDEO" for m in media_dtos):
            default_media_type = "REELS" if variant.get("is_reel") else "VIDEO"
        elif len(media_dtos) > 1:
            default_media_type = "MULTI_PHOTO"
        elif len(media_dtos) == 1:
            default_media_type = "PHOTO"
        elif link_url:
            default_media_type = "LINK"
        else:
            default_media_type = "TEXT"

        media_type = str(variant.get("media_type") or default_media_type).upper()
        dto = MetaSocialPostCreateRequestDTO(
            business_id=req.business_id,
            location_id=req.location_id,
            title=req.title[:255] if req.title else None,
            caption=caption,
            link_url=link_url,
            media_items=media_dtos,
            destinations=[
                MetaPostDestinationInputDTO(
                    platform="FACEBOOK_PAGE",
                    facebook_page_db_id=uuid.UUID(req.external_account_ref_id),
                    media_type=media_type,
                )
            ],
            publish_now=True,
            personal_profile_requested=bool(variant.get("personal_profile_requested", False)),
        )
        try:
            post = await meta_service.create_social_post(
                db, dto=dto, tenant_context=tenant_context, idempotency_key=req.idempotency_key
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        target = next((t for t in post.targets if t.target_platform == "FACEBOOK_PAGE"), None)
        if target and target.workflow_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=target.external_post_id,
                external_post_url=target.permalink,
                downstream_entity_type="MetaSocialPost",
                downstream_entity_id=str(post.id),
                provider_response=dict(target.raw_response or {}),
            )
        err_code = target.error_code if target else "META_PUBLISH_FAILED"
        err_msg = (
            target.sanitized_error
            if target
            else f"Meta post workflow ended in {post.workflow_status}"
        )
        cat, should_retry = classify_provider_error(error_code=err_code, message=err_msg)
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="MetaSocialPost",
            downstream_entity_id=str(post.id),
            error_code=err_code,
            error_message=err_msg,
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        matched_post = None
        if downstream_entity_id:
            try:
                matched_post = await meta_service.get_social_post(
                    db, uuid.UUID(downstream_entity_id), tenant_context
                )
            except ResourceNotFoundException:
                matched_post = None
        if matched_post is None:
            for p in await meta_service.list_social_posts(
                db, tenant_context, business_id=req.business_id, limit=50
            ):
                if p.idempotency_key == req.idempotency_key:
                    matched_post = p
                    break
        if matched_post is None:
            return None
        target = next(
            (t for t in matched_post.targets if t.target_platform == "FACEBOOK_PAGE"), None
        )
        if target and target.workflow_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=target.external_post_id,
                external_post_url=target.permalink,
                downstream_entity_type="MetaSocialPost",
                downstream_entity_id=str(matched_post.id),
                provider_response=dict(target.raw_response or {}),
            )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        if downstream_entity_id:
            try:
                await meta_service.cancel_social_post(
                    db, uuid.UUID(downstream_entity_id), tenant_context
                )
            except Exception:
                return False
        return True


class MetaInstagramPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "instagram"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        accounts = await meta_service.list_instagram_accounts(db, tenant_context)
        mappings = await meta_service.list_meta_mappings(
            db, tenant_context, business_id=business_id
        )
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="meta")
        map_by_ig = {m.instagram_account_db_id: m for m in mappings if m.instagram_account_db_id}

        results: list[ConnectedDestinationAccount] = []
        for acct in accounts:
            mapping = map_by_ig.get(acct.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(acct.connection_id, "ACTIVE")
            acct_type = str(acct.account_type or "BUSINESS").upper()
            eligible = _is_connection_active(conn_status) and acct_type in {
                "BUSINESS",
                "MEDIA_CREATOR",
            }
            reason = None
            if not _is_connection_active(conn_status):
                reason = f"Meta connection is {conn_status}."
            elif acct_type not in {"BUSINESS", "MEDIA_CREATOR"}:
                reason = f"Instagram account type '{acct_type}' is not Professional."

            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(acct.id),
                    integration_connection_id=acct.connection_id,
                    destination_label=f"@{acct.username}"
                    if acct.username
                    else (acct.name or "Instagram"),
                    account_type=acct_type,
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=reason,
                    granted_scopes=[],
                    metadata={
                        "ig_user_id": acct.ig_user_id,
                        "username": acct.username,
                        "account_type": acct_type,
                    },
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("MetaInstagramAccount", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        variant = req.variant_payload or {}
        caption = _combine_post_copy(req)[:2200]
        media_dtos: list[MetaMediaItemInputDTO] = []
        for asset in req.media_assets:
            url = _resolve_external_media_url(asset)
            if not url:
                continue
            kind = "VIDEO" if str(asset.get("media_kind") or "").upper() == "VIDEO" else "IMAGE"
            media_dtos.append(
                MetaMediaItemInputDTO(
                    url=url,
                    media_kind=kind,
                    mime_type=asset.get("mime_type"),
                    file_size_bytes=asset.get("byte_length") or None,
                )
            )
        if len(media_dtos) > 1:
            default_media_type = "CAROUSEL"
        elif any(m.media_kind == "VIDEO" for m in media_dtos):
            default_media_type = "REELS"
        else:
            default_media_type = "PHOTO"

        media_type = str(variant.get("media_type") or default_media_type).upper()
        dto = MetaSocialPostCreateRequestDTO(
            business_id=req.business_id,
            location_id=req.location_id,
            title=req.title[:255] if req.title else None,
            caption=caption,
            media_items=media_dtos,
            destinations=[
                MetaPostDestinationInputDTO(
                    platform="INSTAGRAM",
                    instagram_account_db_id=uuid.UUID(req.external_account_ref_id),
                    media_type=media_type,
                )
            ],
            publish_now=True,
            story_link_sticker_requested=bool(variant.get("story_link_sticker_requested", False)),
        )
        try:
            post = await meta_service.create_social_post(
                db, dto=dto, tenant_context=tenant_context, idempotency_key=req.idempotency_key
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        target = next((t for t in post.targets if t.target_platform == "INSTAGRAM"), None)
        if target and target.workflow_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=target.external_post_id,
                external_post_url=target.permalink,
                downstream_entity_type="MetaSocialPost",
                downstream_entity_id=str(post.id),
                provider_response=dict(target.raw_response or {}),
            )
        if target and target.workflow_status in {
            "PUBLISHING",
            "PROCESSING",
            "CONTAINER_PROCESSING",
        }:
            return PublishingDispatchResult(
                status="UPLOADING",
                downstream_entity_type="MetaSocialPost",
                downstream_entity_id=str(post.id),
                provider_response=dict(target.raw_response or {}),
            )
        err_code = target.error_code if target else "INSTAGRAM_PUBLISH_FAILED"
        err_msg = (
            target.sanitized_error
            if target
            else f"Instagram container ended in {post.workflow_status}"
        )
        cat, should_retry = classify_provider_error(error_code=err_code, message=err_msg)
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="MetaSocialPost",
            downstream_entity_id=str(post.id),
            error_code=err_code,
            error_message=err_msg,
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        matched_post = None
        if downstream_entity_id:
            try:
                matched_post = await meta_service.get_social_post(
                    db, uuid.UUID(downstream_entity_id), tenant_context
                )
            except ResourceNotFoundException:
                matched_post = None
        if matched_post is None:
            for p in await meta_service.list_social_posts(
                db, tenant_context, business_id=req.business_id, limit=50
            ):
                if p.idempotency_key == req.idempotency_key:
                    matched_post = p
                    break
        if matched_post is None:
            return None
        target = next((t for t in matched_post.targets if t.target_platform == "INSTAGRAM"), None)
        if target and target.workflow_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=target.external_post_id,
                external_post_url=target.permalink,
                downstream_entity_type="MetaSocialPost",
                downstream_entity_id=str(matched_post.id),
                provider_response=dict(target.raw_response or {}),
            )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        if downstream_entity_id:
            try:
                await meta_service.cancel_social_post(
                    db, uuid.UUID(downstream_entity_id), tenant_context
                )
            except Exception:
                return False
        return True


class LinkedInPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "linkedin"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        orgs = await linkedin_service.list_linkedin_organizations(db, tenant_context)
        members = await linkedin_service.list_member_profiles(db, tenant_context)
        mappings = await linkedin_service.list_linkedin_mappings(
            db, tenant_context, business_id=business_id
        )
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="linkedin")
        map_by_org = {
            m.linkedin_organization_db_id: m for m in mappings if m.linkedin_organization_db_id
        }
        map_by_member = {
            m.linkedin_member_profile_db_id: m for m in mappings if m.linkedin_member_profile_db_id
        }

        results: list[ConnectedDestinationAccount] = []
        for org in orgs:
            mapping = map_by_org.get(org.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(org.connection_id, "ACTIVE")
            eligible = _is_connection_active(conn_status)
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(org.id),
                    integration_connection_id=org.connection_id,
                    destination_label=f"{org.localized_name} (Company)",
                    account_type="ORGANIZATION",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=None
                    if eligible
                    else f"LinkedIn connection is {conn_status}.",
                    granted_scopes=[],
                    metadata={
                        "target_type": "ORGANIZATION",
                        "organization_urn": org.organization_urn,
                    },
                )
            )
        for mem in members:
            mapping = map_by_member.get(mem.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(mem.connection_id, "ACTIVE")
            eligible = _is_connection_active(conn_status) and bool(mem.can_publish_member_posts)
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(mem.id),
                    integration_connection_id=mem.connection_id,
                    destination_label=f"{mem.full_name} (Profile)",
                    account_type="MEMBER",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=None
                    if eligible
                    else (
                        f"LinkedIn connection is {conn_status}."
                        if not _is_connection_active(conn_status)
                        else "Missing 'w_member_social' scope for member posts."
                    ),
                    granted_scopes=list(mem.granted_scopes_json or []),
                    metadata={"target_type": "MEMBER", "person_urn": mem.person_urn},
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("LinkedInDestination", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        dest = await self.validate_destination_eligibility(
            db, tenant_context=tenant_context, external_account_ref_id=req.external_account_ref_id
        )
        target_type = str(dest.account_type or "ORGANIZATION").upper()
        ref_uuid = uuid.UUID(req.external_account_ref_id)
        variant = req.variant_payload or {}
        commentary = _combine_post_copy(req)[:3000]
        article_url = str(variant.get("link_url") or req.link_url or "").strip() or None

        media_dtos: list[LinkedInMediaItemInputDTO] = []
        for asset in req.media_assets:
            url = _resolve_external_media_url(asset)
            if not url:
                continue
            kind = str(asset.get("media_kind") or "IMAGE").upper()
            if kind not in {"IMAGE", "VIDEO", "DOCUMENT"}:
                kind = "IMAGE"
            media_dtos.append(
                LinkedInMediaItemInputDTO(
                    url=url,
                    media_kind=kind,
                    mime_type=asset.get("mime_type"),
                    file_size_bytes=asset.get("byte_length") or None,
                    title=str(asset.get("filename") or "")[:255] or None,
                )
            )

        if any(m.media_kind == "DOCUMENT" for m in media_dtos):
            default_fmt = "DOCUMENT"
        elif any(m.media_kind == "VIDEO" for m in media_dtos):
            default_fmt = "VIDEO"
        elif len(media_dtos) > 1:
            default_fmt = "MULTI_IMAGE"
        elif len(media_dtos) == 1:
            default_fmt = "IMAGE"
        elif article_url:
            default_fmt = "ARTICLE"
        else:
            default_fmt = "TEXT"

        dto = LinkedInPostCreateRequestDTO(
            business_id=req.business_id,
            location_id=req.location_id,
            target_type=target_type,
            linkedin_organization_db_id=ref_uuid if target_type == "ORGANIZATION" else None,
            linkedin_member_profile_db_id=ref_uuid if target_type == "MEMBER" else None,
            content_format=str(variant.get("content_format") or default_fmt).upper(),
            commentary=commentary,
            visibility=str(variant.get("visibility") or "PUBLIC").upper(),
            article_url=article_url,
            article_title=str(variant.get("article_title") or req.title or "")[:500] or None
            if article_url
            else None,
            media_items=media_dtos,
            scheduled_for=None,
            use_native_linkedin_scheduling=False,
            publish_now=True,
        )
        try:
            post = await linkedin_service.create_linkedin_post(
                db, dto=dto, tenant_context=tenant_context, idempotency_key=req.idempotency_key
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if post.workflow_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=post.external_post_urn,
                external_post_url=post.permalink,
                downstream_entity_type="LinkedInPost",
                downstream_entity_id=str(post.id),
                provider_response={
                    "external_post_urn": post.external_post_urn,
                    "permalink": post.permalink,
                },
            )
        cat, should_retry = classify_provider_error(
            error_code=post.error_code, message=post.sanitized_error
        )
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="LinkedInPost",
            downstream_entity_id=str(post.id),
            error_code=post.error_code or "LINKEDIN_PUBLISH_FAILED",
            error_message=post.sanitized_error
            or f"LinkedIn workflow ended in {post.workflow_status}",
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        posts = await linkedin_service.list_linkedin_posts(
            db, tenant_context, business_id=req.business_id, limit=50
        )
        for p in posts:
            matched = (
                downstream_entity_id and str(p.id) == downstream_entity_id
            ) or p.idempotency_key == req.idempotency_key
            if matched and p.workflow_status == "PUBLISHED":
                return PublishingDispatchResult(
                    status="PUBLISHED",
                    external_post_id=p.external_post_urn,
                    external_post_url=p.permalink,
                    downstream_entity_type="LinkedInPost",
                    downstream_entity_id=str(p.id),
                )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        return True


class XPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "x"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        accounts = await x_service.list_x_accounts(db, tenant_context)
        mappings = await x_service.list_x_mappings(db, tenant_context, business_id=business_id)
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="x")
        map_by_acct = {m.x_account_db_id: m for m in mappings}

        results: list[ConnectedDestinationAccount] = []
        for acct in accounts:
            mapping = map_by_acct.get(acct.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(acct.connection_id, "ACTIVE")
            eligible = _is_connection_active(conn_status)
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(acct.id),
                    integration_connection_id=acct.connection_id,
                    destination_label=f"@{acct.username}",
                    account_type="X_PREMIUM" if acct.is_premium else "X_STANDARD",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=None if eligible else f"X connection is {conn_status}.",
                    granted_scopes=list(acct.granted_scopes_json or []),
                    metadata={
                        "x_user_id": acct.x_user_id,
                        "username": acct.username,
                        "is_premium": acct.is_premium,
                    },
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("XAccount", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        acct_uuid = uuid.UUID(req.external_account_ref_id)
        variant = req.variant_payload or {}
        try:
            media_ids: list[uuid.UUID] = []
            for asset in req.media_assets[:4]:
                kind = str(asset.get("media_kind") or "IMAGE").upper()
                cat = (
                    "tweet_video"
                    if kind == "VIDEO"
                    else ("tweet_gif" if asset.get("mime_type") == "image/gif" else "tweet_image")
                )
                reg = await x_service.register_x_media_asset(
                    db,
                    dto=XMediaRegisterRequestDTO(
                        x_account_db_id=acct_uuid,
                        media_category=cat,
                        mime_type=str(asset.get("mime_type") or "image/jpeg"),
                        size_bytes=max(1, int(asset.get("byte_length") or 1024)),
                        s3_key=asset.get("s3_key"),
                        source_url=None
                        if asset.get("s3_key")
                        else _resolve_external_media_url(asset),
                        upload_immediately=True,
                    ),
                    tenant_context=tenant_context,
                )
                media_ids.append(reg.id)

            raw_segments = variant.get("thread_segments")
            if isinstance(raw_segments, list) and len(raw_segments) >= 2:
                seg_dtos = [
                    XThreadSegmentInputDTO(
                        segment_index=idx,
                        text=str(seg.get("text") or ""),
                    )
                    for idx, seg in enumerate(raw_segments)
                ]
                post_dto = XPostCreateRequestDTO(
                    business_id=req.business_id,
                    location_id=req.location_id,
                    x_account_db_id=acct_uuid,
                    post_type="THREAD",
                    thread_segments=seg_dtos,
                    publish_now=True,
                )
            else:
                text_val = _combine_post_copy(req)
                if req.link_url and req.link_url not in text_val:
                    text_val = f"{text_val}\n{req.link_url}".strip()
                post_dto = XPostCreateRequestDTO(
                    business_id=req.business_id,
                    location_id=req.location_id,
                    x_account_db_id=acct_uuid,
                    post_type="SINGLE",
                    text=text_val,
                    media_asset_ids=media_ids,
                    publish_now=True,
                )
            post = await x_service.create_x_post(
                db, dto=post_dto, tenant_context=tenant_context, idempotency_key=req.idempotency_key
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if str(post.status).upper() == "PUBLISHED":
            tweet_url = (
                f"https://x.com/i/web/status/{post.external_tweet_id}"
                if post.external_tweet_id
                else None
            )
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=post.external_tweet_id,
                external_post_url=tweet_url,
                downstream_entity_type="XPost",
                downstream_entity_id=str(post.id),
                provider_response=dict(post.provider_response or {}),
            )
        cat, should_retry = classify_provider_error(message=post.sanitized_error)
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="XPost",
            downstream_entity_id=str(post.id),
            error_code="X_PUBLISH_FAILED",
            error_message=post.sanitized_error or f"X post ended in {post.status}",
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        for p in await x_service.list_x_posts(db, tenant_context, business_id=req.business_id):
            matched = (
                downstream_entity_id and str(p.id) == downstream_entity_id
            ) or p.idempotency_key == req.idempotency_key
            if matched and str(p.status).upper() == "PUBLISHED":
                tweet_url = (
                    f"https://x.com/i/web/status/{p.external_tweet_id}"
                    if p.external_tweet_id
                    else None
                )
                return PublishingDispatchResult(
                    status="PUBLISHED",
                    external_post_id=p.external_tweet_id,
                    external_post_url=tweet_url,
                    downstream_entity_type="XPost",
                    downstream_entity_id=str(p.id),
                )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        return True


class YouTubePublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "youtube"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        channels = await youtube_service.list_youtube_channels(db, tenant_context)
        mappings = await youtube_service.list_youtube_mappings(
            db, tenant_context, business_id=business_id
        )
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="youtube")
        map_by_ch = {m.channel_db_id: m for m in mappings}

        results: list[ConnectedDestinationAccount] = []
        for ch in channels:
            mapping = map_by_ch.get(ch.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(ch.connection_id, "ACTIVE")
            eligible = _is_connection_active(conn_status)
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(ch.id),
                    integration_connection_id=ch.connection_id,
                    destination_label=ch.title,
                    account_type="YOUTUBE_CHANNEL",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=None if eligible else f"YouTube connection is {conn_status}.",
                    granted_scopes=list(ch.granted_scopes_json or []),
                    metadata={"channel_id": ch.channel_id, "custom_url": ch.custom_url},
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("YouTubeChannel", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        video_asset = next(
            (a for a in req.media_assets if str(a.get("media_kind") or "").upper() == "VIDEO"),
            None,
        )
        if video_asset is None:
            return PublishingDispatchResult(
                status="FAILED",
                error_code="YOUTUBE_VIDEO_REQUIRED",
                error_message="YouTube publishing requires a staged VIDEO asset.",
                error_category=ProviderErrorCategory.PERMANENT_BAD_REQUEST.value,
                is_retryable=False,
            )

        ch_uuid = uuid.UUID(req.external_account_ref_id)
        variant = req.variant_payload or {}
        try:
            session_row = await youtube_service.stage_upload_session_from_s3(
                db,
                organization_id=req.organization_id,
                channel_db_id=ch_uuid,
                s3_key=str(video_asset.get("s3_key") or ""),
                filename=str(video_asset.get("filename") or "video.mp4"),
                mime_type=str(video_asset.get("mime_type") or "video/mp4"),
                byte_length=int(video_asset.get("byte_length") or 1024),
            )
            dto = YouTubeVideoCreateRequestDTO(
                channel_db_id=ch_uuid,
                business_id=req.business_id,
                location_id=req.location_id,
                upload_session_id=session_row.id,
                media_ref_token=session_row.media_ref_token,
                title=str(variant.get("title") or req.title or "Untitled Video")[:100],
                description=_combine_post_copy(req)[:5000],
                tags=[t.lstrip("#") for t in (req.hashtags or [])][:30],
                category_id=str(variant.get("category_id") or "22"),
                default_language=variant.get("default_language"),
                made_for_kids=bool(variant.get("made_for_kids", False)),
                privacy_status=str(variant.get("privacy_status") or "public").lower(),
                aspect_ratio=variant.get("aspect_ratio"),
                duration_seconds=int(video_asset.get("duration_seconds") or 10)
                if video_asset.get("duration_seconds")
                else None,
                use_native_publish_at=False,
                publish_immediately=True,
            )
            video = await youtube_service.create_youtube_video(
                db, dto=dto, tenant_context=tenant_context, idempotency_key=req.idempotency_key
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if video.lifecycle_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=video.youtube_video_id,
                external_post_url=video.watch_url,
                downstream_entity_type="YouTubeVideo",
                downstream_entity_id=str(video.id),
            )
        if video.lifecycle_status in {"UPLOADING", "PROCESSING"}:
            return PublishingDispatchResult(
                status="UPLOADING",
                external_post_id=video.youtube_video_id,
                external_post_url=video.watch_url,
                downstream_entity_type="YouTubeVideo",
                downstream_entity_id=str(video.id),
            )
        cat, should_retry = classify_provider_error(message=video.last_error)
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="YouTubeVideo",
            downstream_entity_id=str(video.id),
            error_code="YOUTUBE_PUBLISH_FAILED",
            error_message=video.last_error or f"YouTube video ended in {video.lifecycle_status}",
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        if not downstream_entity_id:
            return None
        try:
            video = await youtube_service.get_youtube_video_detail(
                db, uuid.UUID(downstream_entity_id), tenant_context
            )
        except ResourceNotFoundException:
            return None
        if video.lifecycle_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=video.youtube_video_id,
                external_post_url=video.watch_url,
                downstream_entity_type="YouTubeVideo",
                downstream_entity_id=str(video.id),
            )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        if downstream_entity_id:
            try:
                await youtube_service.cancel_youtube_video(
                    db, uuid.UUID(downstream_entity_id), tenant_context
                )
            except Exception:
                return False
        return True


class PinterestPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "pinterest"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        accounts = await pinterest_service.list_pinterest_accounts(db, tenant_context)
        mappings = await pinterest_service.list_pinterest_mappings(
            db, tenant_context, business_id=business_id
        )
        boards = await pinterest_service.list_pinterest_boards(
            db, tenant_context, business_id=business_id
        )
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="pinterest")
        map_by_acct = {m.pinterest_account_db_id: m for m in mappings}

        results: list[ConnectedDestinationAccount] = []
        for acct in accounts:
            mapping = map_by_acct.get(acct.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(acct.connection_id, "ACTIVE")
            acct_boards = [b for b in boards if b.pinterest_account_db_id == acct.id]
            eligible = _is_connection_active(conn_status) and len(acct_boards) > 0
            reason = None
            if not _is_connection_active(conn_status):
                reason = f"Pinterest connection is {conn_status}."
            elif not acct_boards:
                reason = "No Pinterest Boards synced or created for this account yet."
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(acct.id),
                    integration_connection_id=acct.connection_id,
                    destination_label=acct.display_name or acct.username,
                    account_type=acct.account_type,
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=reason,
                    granted_scopes=list(acct.granted_scopes_json or []),
                    metadata={
                        "username": acct.username,
                        "access_tier": acct.access_tier,
                        "boards": [
                            {"id": str(b.id), "name": b.name, "privacy": b.privacy}
                            for b in acct_boards
                        ],
                    },
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("PinterestAccount", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        variant = req.variant_payload or {}
        board_raw = variant.get("board_db_id")
        if not board_raw:
            return PublishingDispatchResult(
                status="FAILED",
                error_code="PINTEREST_BOARD_REQUIRED",
                error_message="Pinterest Pins require selecting a board_db_id.",
                error_category=ProviderErrorCategory.PERMANENT_BAD_REQUEST.value,
                is_retryable=False,
            )
        if not req.media_assets:
            return PublishingDispatchResult(
                status="FAILED",
                error_code="PINTEREST_MEDIA_REQUIRED",
                error_message="Pinterest Pins require an image or video asset.",
                error_category=ProviderErrorCategory.PERMANENT_BAD_REQUEST.value,
                is_retryable=False,
            )

        acct_uuid = uuid.UUID(req.external_account_ref_id)
        board_uuid = uuid.UUID(str(board_raw))
        primary_asset = req.media_assets[0]
        kind = str(primary_asset.get("media_kind") or "IMAGE").upper()
        try:
            if kind == "VIDEO":
                media_row = await pinterest_service.stage_media_upload_from_s3(
                    db,
                    organization_id=req.organization_id,
                    pinterest_account_db_id=acct_uuid,
                    media_kind="VIDEO",
                    s3_key=str(primary_asset.get("s3_key") or ""),
                    filename=str(primary_asset.get("filename") or "pin.mp4"),
                    mime_type=str(primary_asset.get("mime_type") or "video/mp4"),
                    byte_length=int(primary_asset.get("byte_length") or 1024),
                )
                dto = PinterestPinCreateRequestDTO(
                    pinterest_account_db_id=acct_uuid,
                    board_db_id=board_uuid,
                    business_id=req.business_id,
                    location_id=req.location_id,
                    title=str(variant.get("title") or req.title or "")[:100] or None,
                    description=_combine_post_copy(req)[:800] or None,
                    link_url=str(variant.get("link_url") or req.link_url or "").strip() or None,
                    alt_text=variant.get("alt_text"),
                    media_source_type="video_id",
                    media_ref_token=media_row.media_ref_token,
                    publish_immediately=True,
                )
            else:
                img_url = _resolve_external_media_url(primary_asset)
                if not img_url:
                    raise ValidationException(
                        "Unable to derive accessible HTTPS image URL for Pinterest."
                    )
                dto = PinterestPinCreateRequestDTO(
                    pinterest_account_db_id=acct_uuid,
                    board_db_id=board_uuid,
                    business_id=req.business_id,
                    location_id=req.location_id,
                    title=str(variant.get("title") or req.title or "")[:100] or None,
                    description=_combine_post_copy(req)[:800] or None,
                    link_url=str(variant.get("link_url") or req.link_url or "").strip() or None,
                    alt_text=variant.get("alt_text"),
                    media_source_type="image_url",
                    media_url=img_url,
                    publish_immediately=True,
                )
            pin = await pinterest_service.create_pinterest_pin(
                db, dto=dto, tenant_context=tenant_context, idempotency_key=req.idempotency_key
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if pin.lifecycle_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=pin.pinterest_pin_id,
                external_post_url=pin.pin_url,
                downstream_entity_type="PinterestPin",
                downstream_entity_id=str(pin.id),
            )
        cat, should_retry = classify_provider_error(message=pin.sanitized_error)
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="PinterestPin",
            downstream_entity_id=str(pin.id),
            error_code="PINTEREST_PUBLISH_FAILED",
            error_message=pin.sanitized_error or f"Pinterest Pin ended in {pin.lifecycle_status}",
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        if not downstream_entity_id:
            return None
        try:
            pin = await pinterest_service.get_pinterest_pin(
                db, uuid.UUID(downstream_entity_id), tenant_context
            )
        except ResourceNotFoundException:
            return None
        if pin.lifecycle_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=pin.pinterest_pin_id,
                external_post_url=pin.pin_url,
                downstream_entity_type="PinterestPin",
                downstream_entity_id=str(pin.id),
            )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        if downstream_entity_id:
            try:
                await pinterest_service.cancel_pinterest_pin(
                    db, uuid.UUID(downstream_entity_id), tenant_context
                )
            except Exception:
                return False
        return True


class WhatsAppBusinessPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "whatsapp_business"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        phones = await whatsapp_service.list_phone_numbers(db, tenant_context)
        mappings = await whatsapp_service.list_mappings(db, tenant_context, business_id=business_id)
        templates = await whatsapp_service.list_templates(db, tenant_context)
        contacts = await whatsapp_service.list_contacts(db, tenant_context)
        conn_map = await _load_connection_status_map(
            db, tenant_context, provider_key="whatsapp_business"
        )
        map_by_phone = {m.whatsapp_phone_db_id: m for m in mappings}

        approved_templates = [
            {
                "id": str(t.id),
                "name": t.name,
                "language": t.language,
                "category": t.category,
                "whatsapp_account_db_id": str(t.whatsapp_account_db_id),
            }
            for t in templates
            if str(t.status).upper() == "APPROVED"
        ]
        opted_in_contacts = [
            {
                "id": str(c.id),
                "phone_e164": c.phone_e164,
                "profile_name": c.profile_name,
            }
            for c in contacts
            if str(c.opt_in_status).upper() == "OPTED_IN"
        ]

        results: list[ConnectedDestinationAccount] = []
        for ph in phones:
            mapping = map_by_phone.get(ph.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(ph.connection_id, "ACTIVE")
            phone_templates = [
                t
                for t in approved_templates
                if t["whatsapp_account_db_id"] == str(ph.whatsapp_account_db_id)
            ]
            eligible = _is_connection_active(conn_status) and len(phone_templates) > 0
            reason = None
            if not _is_connection_active(conn_status):
                reason = f"WhatsApp connection is {conn_status}."
            elif not phone_templates:
                reason = "No Meta APPROVED WhatsApp Templates exist for this WABA."

            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(ph.id),
                    integration_connection_id=ph.connection_id,
                    destination_label=f"{ph.verified_name} ({ph.display_phone_number})",
                    account_type="WHATSAPP_PHONE_TEMPLATE_ONLY",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=reason,
                    granted_scopes=[],
                    metadata={
                        "whatsapp_account_db_id": str(ph.whatsapp_account_db_id),
                        "display_phone_number": ph.display_phone_number,
                        "quality_rating": ph.quality_rating,
                        "approved_templates": phone_templates,
                        "opted_in_contacts": opted_in_contacts,
                    },
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        variant = req.variant_payload or {}
        tpl_id = variant.get("whatsapp_template_db_id")
        contact_id = variant.get("whatsapp_contact_db_id")
        if not tpl_id or not contact_id:
            return PublishingDispatchResult(
                status="FAILED",
                error_code="WHATSAPP_TEMPLATE_CONTACT_REQUIRED",
                error_message="WhatsApp scheduled dispatch requires an APPROVED template and OPTED_IN contact.",
                error_category=ProviderErrorCategory.PERMANENT_BAD_REQUEST.value,
                is_retryable=False,
            )

        try:
            contacts = await whatsapp_service.list_contacts(db, tenant_context)
            contact = next((c for c in contacts if str(c.id) == str(contact_id)), None)
            if contact is None:
                raise ResourceNotFoundException("WhatsAppContact", str(contact_id))
            if str(contact.opt_in_status).upper() != "OPTED_IN":
                raise ValidationException(
                    "WhatsApp recipient contact is not OPTED_IN; outbound dispatch blocked."
                )

            templates = await whatsapp_service.list_templates(db, tenant_context)
            tpl = next((t for t in templates if str(t.id) == str(tpl_id)), None)
            if tpl is None:
                raise ResourceNotFoundException("WhatsAppTemplate", str(tpl_id))
            if str(tpl.status).upper() != "APPROVED":
                raise ValidationException(
                    f"WhatsApp template '{tpl.name}' is status '{tpl.status}'; only APPROVED templates are allowed."
                )

            msg = await whatsapp_service.send_message(
                db,
                dto=WhatsAppSendMessageRequestDTO(
                    whatsapp_phone_db_id=uuid.UUID(req.external_account_ref_id),
                    to_phone_e164=contact.phone_e164,
                    message_type="template",
                    template_id=tpl.id,
                    template_variables=dict(variant.get("template_variables") or {}),
                    business_id=req.business_id,
                ),
                tenant_context=tenant_context,
                idempotency_key=req.idempotency_key,
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if str(msg.delivery_status).upper() in {"SENT", "DELIVERED", "READ", "ACCEPTED"}:
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=msg.wa_message_id,
                downstream_entity_type="WhatsAppMessage",
                downstream_entity_id=str(msg.id),
                provider_response=dict(msg.payload_json or {}),
            )
        cat, should_retry = classify_provider_error(
            error_code=msg.error_code, message=msg.error_message
        )
        return PublishingDispatchResult(
            status="REQUIRES_ATTENTION"
            if cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION}
            else "FAILED",
            downstream_entity_type="WhatsAppMessage",
            downstream_entity_id=str(msg.id),
            error_code=msg.error_code or "WHATSAPP_SEND_FAILED",
            error_message=msg.error_message or f"WhatsApp message status: {msg.delivery_status}",
            error_category=cat.value,
            is_retryable=should_retry,
            requires_reauth=cat
            in {ProviderErrorCategory.PERMANENT_AUTH, ProviderErrorCategory.PERMANENT_PERMISSION},
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        return True


class TikTokPublishingAdapter(PublishingChannelAdapterPort):
    provider_key = "tiktok"

    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        accounts = await tiktok_service.list_tiktok_accounts(db, tenant_context)
        mappings = await tiktok_service.list_tiktok_mappings(
            db, tenant_context, business_id=business_id
        )
        conn_map = await _load_connection_status_map(db, tenant_context, provider_key="tiktok")
        map_by_acct = {m.tiktok_account_db_id: m for m in mappings}

        results: list[ConnectedDestinationAccount] = []
        for acct in accounts:
            mapping = map_by_acct.get(acct.id)
            if business_id is not None and mapping is None:
                continue
            conn_status = conn_map.get(acct.connection_id, "ACTIVE")
            eligible = _is_connection_active(conn_status)
            results.append(
                ConnectedDestinationAccount(
                    provider_key=self.provider_key,
                    external_account_ref_id=str(acct.id),
                    integration_connection_id=acct.connection_id,
                    destination_label=acct.display_name or acct.username or acct.open_id,
                    account_type="TIKTOK_CREATOR",
                    connection_status=conn_status,
                    business_id=mapping.business_id if mapping else None,
                    location_id=mapping.location_id if mapping else None,
                    is_eligible_to_publish=eligible,
                    ineligible_reason=None if eligible else f"TikTok connection is {conn_status}.",
                    granted_scopes=list(acct.granted_scopes_json or []),
                    metadata={"open_id": acct.open_id, "username": acct.username},
                )
            )
        return results

    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        for d in await self.list_publishable_destinations(db, tenant_context=tenant_context):
            if d.external_account_ref_id == str(external_account_ref_id):
                return d
        raise ResourceNotFoundException("TikTokAccount", str(external_account_ref_id))

    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        video_asset = next(
            (a for a in req.media_assets if str(a.get("media_kind") or "").upper() == "VIDEO"),
            None,
        )
        if video_asset is None:
            return PublishingDispatchResult(
                status="FAILED",
                error_code="TIKTOK_VIDEO_REQUIRED",
                error_message="TikTok publishing requires a staged VIDEO asset.",
                error_category=ProviderErrorCategory.PERMANENT_BAD_REQUEST.value,
                is_retryable=False,
            )

        acct_uuid = uuid.UUID(req.external_account_ref_id)
        variant = req.variant_payload or {}
        try:
            video = await tiktok_service.create_tiktok_video(
                db,
                dto=TikTokVideoCreateRequestDTO(
                    tiktok_account_db_id=acct_uuid,
                    business_id=req.business_id,
                    location_id=req.location_id,
                    title=str(variant.get("title") or req.title or "Viral AI Video")[:2200],
                    caption=_combine_post_copy(req)[:2200],
                    privacy_level=variant.get("privacy_level") or "PUBLIC_TO_EVERYONE",
                    disable_duet=bool(variant.get("disable_duet", False)),
                    disable_comment=bool(variant.get("disable_comment", False)),
                    disable_stitch=bool(variant.get("disable_stitch", False)),
                    source_s3_key=video_asset.get("s3_key"),
                    source_video_url=video_asset.get("url") or video_asset.get("public_url"),
                    duration_seconds=int(video_asset["duration_seconds"])
                    if video_asset.get("duration_seconds")
                    else None,
                ),
                tenant_context=tenant_context,
                idempotency_key=req.idempotency_key,
            )
        except Exception as exc:
            return _normalize_exception(exc, self.provider_key)

        if video.lifecycle_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=video.tiktok_video_id or video.publish_id,
                external_post_url=video.share_url,
                downstream_entity_type="TikTokVideo",
                downstream_entity_id=str(video.id),
            )
        if video.lifecycle_status in {"UPLOADING", "PROCESSING"}:
            return PublishingDispatchResult(
                status="UPLOADING",
                external_post_id=video.publish_id,
                external_post_url=video.share_url,
                downstream_entity_type="TikTokVideo",
                downstream_entity_id=str(video.id),
            )
        return PublishingDispatchResult(
            status="FAILED",
            error_code="TIKTOK_PUBLISH_FAILED",
            error_message=video.last_error or "TikTok publish failed.",
            error_category=ProviderErrorCategory.TRANSIENT_UPSTREAM.value,
            is_retryable=True,
        )

    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        if not downstream_entity_id:
            return None
        try:
            video = await tiktok_service.get_tiktok_video(
                db, tenant_context, video_id=uuid.UUID(downstream_entity_id)
            )
        except ResourceNotFoundException:
            return None
        if video.lifecycle_status == "PUBLISHED":
            return PublishingDispatchResult(
                status="PUBLISHED",
                external_post_id=video.tiktok_video_id or video.publish_id,
                external_post_url=video.share_url,
                downstream_entity_type="TikTokVideo",
                downstream_entity_id=str(video.id),
            )
        return None

    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        if downstream_entity_id:
            try:
                await tiktok_service.cancel_tiktok_video(
                    db, tenant_context, video_id=uuid.UUID(downstream_entity_id)
                )
            except Exception:
                return False
        return True


class PublishingAdapterRegistry:
    """Lookup registry routing standardized publishable targets to verified channel adapters."""

    _adapters: dict[str, PublishingChannelAdapterPort] = {
        "google_business_profile": GoogleBusinessProfilePublishingAdapter(),
        "facebook": MetaFacebookPublishingAdapter(),
        "instagram": MetaInstagramPublishingAdapter(),
        "linkedin": LinkedInPublishingAdapter(),
        "x": XPublishingAdapter(),
        "youtube": YouTubePublishingAdapter(),
        "pinterest": PinterestPublishingAdapter(),
        "tiktok": TikTokPublishingAdapter(),
        "whatsapp_business": WhatsAppBusinessPublishingAdapter(),
    }

    @classmethod
    def get_adapter(cls, provider_key: str) -> PublishingChannelAdapterPort:
        key = (provider_key or "").lower().strip()
        adapter = cls._adapters.get(key)
        if adapter is None:
            raise ValidationException(
                f"Provider '{provider_key}' has no registered publishing channel adapter."
            )
        return adapter

    @classmethod
    def supported_providers(cls) -> list[str]:
        return list(cls._adapters.keys())
