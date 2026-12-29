"""
Core Service Layer for Unified Social Inbox & Customer Engagement Management (Prompt 30).
Orchestrates multi-channel conversation synchronization, capability-guarded outbound dispatch,
idempotency & failure recovery, internal collaboration notes/@mentions, SLA policies,
conservative contact identity linking, review analytics, optional approval gating, and audit logs.
"""

from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import case, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    Permission,
    PermissionDeniedException,
    business_role_has_permission,
)
from app.core.entitlements import check_entitlement
from app.core.exceptions import (
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.ssrf import validate_external_url_sync
from app.core.tenancy import TenantContext
from app.modules.approvals.engine import select_applicable_workflow
from app.modules.approvals.models import ApprovalTargetType
from app.modules.business.models import BusinessMemberAssignment
from app.modules.business.services import authorize_business_access
from app.modules.identity.models import User
from app.modules.inbox.ai_assistant import list_conversation_ai_drafts
from app.modules.inbox.capability_guard import (
    INBOX_PLATFORM_CAPABILITY_MATRIX,
    assert_platform_action_permitted,
    reject_unsupported_inbox_operation,
)
from app.modules.inbox.models import (
    InboxAiDraft,
    InboxAssignmentHistory,
    InboxAuditLog,
    InboxContact,
    InboxConversation,
    InboxConversationLabel,
    InboxConversationStatus,
    InboxDeliveryStatus,
    InboxDirection,
    InboxIntent,
    InboxInteractionType,
    InboxInternalNote,
    InboxItem,
    InboxItemType,
    InboxLabel,
    InboxLeadStatus,
    InboxPlatform,
    InboxPriority,
    InboxSavedReply,
    InboxSavedView,
    InboxSentiment,
    InboxSlaPolicy,
    InboxSlaStatus,
)
from app.modules.inbox.normalizer import (
    project_gbp_review,
    project_linkedin_comment,
    project_meta_comment,
    project_meta_dm_event,
    project_whatsapp_message,
    project_x_mention,
    project_youtube_comment,
    upsert_normalized_interaction,
)
from app.modules.inbox.schemas import (
    InboxCapabilityMatrixItemDTO,
    InboxContactLinkRequestDTO,
    InboxContactSummaryDTO,
    InboxContactUpdateDTO,
    InboxConversationAssignDTO,
    InboxConversationDetailDTO,
    InboxConversationListResponseDTO,
    InboxConversationStatusUpdateDTO,
    InboxConversationSummaryDTO,
    InboxInternalNoteCreateDTO,
    InboxInternalNoteDTO,
    InboxInternalNoteUpdateDTO,
    InboxLabelCreateDTO,
    InboxLabelDTO,
    InboxReplyRequestDTO,
    InboxReputationAnalyticsDTO,
    InboxSavedReplyCreateDTO,
    InboxSavedReplyUpdateDTO,
    InboxSavedViewCreateDTO,
    InboxSlaPolicyCreateDTO,
    InboxSyncSummaryDTO,
    InboxSyncTriggerRequestDTO,
)
from app.modules.inbox.sla import (
    scan_and_escalate_slas,
    update_sla_on_outbound_reply,
    update_sla_on_resolution,
)
from app.modules.integrations.gbp.models import GoogleBusinessReview
from app.modules.integrations.gbp.schemas import GBPReviewReplyRequestDTO
from app.modules.integrations.gbp.service import (
    delete_review_reply as gbp_delete_review_reply,
)
from app.modules.integrations.gbp.service import (
    reply_to_review as gbp_reply_to_review,
)
from app.modules.integrations.linkedin.models import LinkedInComment
from app.modules.integrations.linkedin.service import (
    delete_linkedin_comment as li_delete_comment,
)
from app.modules.integrations.linkedin.service import (
    reply_to_linkedin_comment as li_reply_comment,
)
from app.modules.integrations.meta.adapter import MetaChannelAdapter
from app.modules.integrations.meta.models import (
    MetaBusinessMapping,
    MetaFacebookPage,
    MetaInstagramAccount,
    MetaSocialComment,
    MetaTargetPlatform,
)
from app.modules.integrations.meta.schemas import MetaCommentReplyRequestDTO
from app.modules.integrations.meta.service import (
    delete_comment as meta_delete_comment,
)
from app.modules.integrations.meta.service import (
    hide_or_unhide_comment as meta_hide_comment,
)
from app.modules.integrations.meta.service import (
    reply_to_comment as meta_reply_comment,
)
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    GrantedScope,
    IntegrationConnection,
    IntegrationProvider,
)
from app.modules.integrations.whatsapp.models import WhatsAppMessage
from app.modules.integrations.whatsapp.schemas import WhatsAppSendMessageRequestDTO
from app.modules.integrations.whatsapp.service import send_message as whatsapp_send_message
from app.modules.integrations.x.models import XMentionAndReply
from app.modules.integrations.x.service import (
    reply_to_mention as x_reply_mention,
)
from app.modules.integrations.x.service import (
    toggle_manual_engagement as x_toggle_manual_engagement,
)
from app.modules.integrations.youtube.models import YouTubeComment
from app.modules.integrations.youtube.schemas import (
    YouTubeCommentModerationRequestDTO,
    YouTubeCommentReplyRequestDTO,
)
from app.modules.integrations.youtube.service import (
    moderate_youtube_comment as yt_moderate_comment,
)
from app.modules.integrations.youtube.service import (
    reply_to_youtube_comment as yt_reply_comment,
)
from app.modules.publishing.models import PublishingNotificationType
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.tenancy.models import (
    MembershipStatus,
    OrganizationMembership,
    Team,
    TeamMembership,
)

logger = get_logger("socionai.inbox.service")

VALID_CONVERSATION_STATUS_TRANSITIONS: dict[str, set[str]] = {
    InboxConversationStatus.NEW.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.ASSIGNED.value,
        InboxConversationStatus.IN_PROGRESS.value,
        InboxConversationStatus.WAITING_FOR_CUSTOMER.value,
        InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value,
        InboxConversationStatus.RESOLVED.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.OPEN.value: {
        InboxConversationStatus.ASSIGNED.value,
        InboxConversationStatus.IN_PROGRESS.value,
        InboxConversationStatus.WAITING_FOR_CUSTOMER.value,
        InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value,
        InboxConversationStatus.RESOLVED.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.ASSIGNED.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.IN_PROGRESS.value,
        InboxConversationStatus.WAITING_FOR_CUSTOMER.value,
        InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value,
        InboxConversationStatus.RESOLVED.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.IN_PROGRESS.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.ASSIGNED.value,
        InboxConversationStatus.WAITING_FOR_CUSTOMER.value,
        InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value,
        InboxConversationStatus.RESOLVED.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.WAITING_FOR_CUSTOMER.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.IN_PROGRESS.value,
        InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value,
        InboxConversationStatus.RESOLVED.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.IN_PROGRESS.value,
        InboxConversationStatus.WAITING_FOR_CUSTOMER.value,
        InboxConversationStatus.RESOLVED.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.RESOLVED.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.IN_PROGRESS.value,
        InboxConversationStatus.CLOSED.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.CLOSED.value: {
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.REOPENED.value
        if hasattr(InboxConversationStatus, "REOPENED")
        else InboxConversationStatus.OPEN.value,
        InboxConversationStatus.ARCHIVED.value,
    },
    InboxConversationStatus.ARCHIVED.value: {
        InboxConversationStatus.OPEN.value,
    },
}


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")
    return cleaned or "label"


async def _enforce_optional_inbox_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
) -> None:
    decision = await check_entitlement(
        db=db, organization_id=organization_id, feature_key=feature_key, requested_units=1
    )
    if not decision.is_allowed:
        if decision.code == "FEATURE_NOT_INCLUDED_IN_PLAN":
            return
        raise ValidationException(
            decision.message,
            details={"code": decision.code, "feature_key": feature_key},
        )


def _record_audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    action: str,
    resource_type: str,
    resource_id: str,
    actor_user_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    severity: str = "INFO",
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        InboxAuditLog(
            id=uuid.uuid4(),
            organization_id=organization_id,
            business_id=business_id,
            location_id=location_id,
            conversation_id=conversation_id,
            item_id=item_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            severity=severity,
            details_json=dict(details or {}),
        )
    )


async def _accessible_scope_filters(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    permission: str,
) -> tuple[bool, set[uuid.UUID] | None, set[uuid.UUID] | None]:
    """
    Returns (all_org_access, allowed_business_ids, restricted_branch_ids).
    Enforces strict organization + agency + branch assignment scoping.
    """
    if getattr(tenant_context.user, "is_platform_admin", False) or tenant_context.role in (
        "OWNER",
        "ADMIN",
    ):
        return True, None, None

    if tenant_context.is_agency_delegate:
        if not tenant_context.has_permission(permission):
            raise PermissionDeniedException(permission)
        # Agency delegates restricted to delegated businesses if configured
        allowed_biz = getattr(tenant_context, "allowed_business_ids", None)
        if allowed_biz:
            return False, set(allowed_biz), None
        return True, None, None

    assignments = list(
        (
            await db.execute(
                select(BusinessMemberAssignment).where(
                    BusinessMemberAssignment.organization_id == tenant_context.organization.id,
                    BusinessMemberAssignment.user_id == tenant_context.user.id,
                    BusinessMemberAssignment.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    if not assignments:
        # Fallback to org role if user has global org role access without branch limits
        if tenant_context.has_permission(permission):
            return True, None, None
        raise PermissionDeniedException(permission)

    permitted_biz: set[uuid.UUID] = set()
    permitted_locs: set[uuid.UUID] = set()
    has_unscoped_biz = False
    for a in assignments:
        if not business_role_has_permission(str(a.role), permission):
            continue
        if a.location_id is None:
            has_unscoped_biz = True
            permitted_biz.add(a.business_id)
        else:
            permitted_biz.add(a.business_id)
            permitted_locs.add(a.location_id)

    if not permitted_biz and not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)
    return (
        False,
        permitted_biz if permitted_biz else None,
        None if has_unscoped_biz else (permitted_locs if permitted_locs else None),
    )


async def _authorize_conversation_access(
    db: AsyncSession,
    *,
    conversation: InboxConversation,
    tenant_context: TenantContext,
    permission: str,
) -> None:
    if not tenant_context.has_permission(permission):
        # Allow business-scoped role upgrade even if org role differs
        if conversation.business_id is None:
            raise PermissionDeniedException(permission)
    if conversation.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=conversation.business_id,
            permission=permission,
            location_id=conversation.location_id,
        )
    elif not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)


async def _hydrate_conversation_summaries(
    db: AsyncSession, conversations: list[InboxConversation]
) -> list[InboxConversationSummaryDTO]:
    if not conversations:
        return []
    contact_ids = {c.primary_contact_id for c in conversations if c.primary_contact_id is not None}
    conv_ids = [c.id for c in conversations]

    contacts_map: dict[uuid.UUID, InboxContact] = {}
    if contact_ids:
        for ct in (
            await db.execute(select(InboxContact).where(InboxContact.id.in_(contact_ids)))
        ).scalars():
            contacts_map[ct.id] = ct

    label_links = (
        (
            await db.execute(
                select(InboxConversationLabel).where(
                    InboxConversationLabel.conversation_id.in_(conv_ids)
                )
            )
        )
        .scalars()
        .all()
    )
    label_ids = {lk.label_id for lk in label_links}
    labels_map: dict[uuid.UUID, InboxLabel] = {}
    if label_ids:
        for lbl in (
            await db.execute(
                select(InboxLabel).where(
                    InboxLabel.id.in_(label_ids), InboxLabel.is_deleted.is_(False)
                )
            )
        ).scalars():
            labels_map[lbl.id] = lbl

    labels_by_conv: dict[uuid.UUID, list[InboxLabelDTO]] = {}
    for lk in label_links:
        lbl = labels_map.get(lk.label_id)
        if lbl is not None:
            labels_by_conv.setdefault(lk.conversation_id, []).append(
                InboxLabelDTO.model_validate(lbl)
            )

    summaries: list[InboxConversationSummaryDTO] = []
    for conv in conversations:
        ct = contacts_map.get(conv.primary_contact_id) if conv.primary_contact_id else None
        dto = InboxConversationSummaryDTO(
            id=conv.id,
            organization_id=conv.organization_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=conv.platform,
            interaction_type=conv.interaction_type,
            external_conversation_id=conv.external_conversation_id,
            external_account_id=conv.external_account_id,
            external_post_id=conv.external_post_id,
            external_post_url=conv.external_post_url,
            status=conv.status,
            priority=conv.priority,
            sentiment=conv.sentiment,
            intent=conv.intent,
            is_potential_lead=conv.is_potential_lead,
            lead_status=conv.lead_status,
            assigned_user_id=conv.assigned_user_id,
            assigned_team_id=conv.assigned_team_id,
            unread_count=conv.unread_count,
            item_count=conv.item_count,
            first_inbound_at=conv.first_inbound_at,
            last_inbound_at=conv.last_inbound_at,
            last_outbound_at=conv.last_outbound_at,
            first_response_at=conv.first_response_at,
            resolved_at=conv.resolved_at,
            last_activity_at=conv.last_activity_at,
            sla_first_response_due_at=conv.sla_first_response_due_at,
            sla_resolution_due_at=conv.sla_resolution_due_at,
            sla_status=conv.sla_status,
            messaging_window_expires_at=conv.messaging_window_expires_at,
            star_rating=conv.star_rating,
            has_owner_reply=conv.has_owner_reply,
            is_pinned=bool(getattr(conv, "is_pinned", False)),
            pinned_at=getattr(conv, "pinned_at", None),
            auto_translate_enabled=bool(getattr(conv, "auto_translate_enabled", False)),
            customer_language=getattr(conv, "customer_language", None),
            agent_language=getattr(conv, "agent_language", "en") or "en",
            sync_status=conv.sync_status,
            requires_reply_approval=conv.requires_reply_approval,
            last_message_preview=conv.last_message_preview,
            subject_title=conv.subject_title,
            primary_contact=InboxContactSummaryDTO.model_validate(ct) if ct else None,
            labels=labels_by_conv.get(conv.id, []),
        )
        summaries.append(dto)
    return summaries


# ── Capabilities & Channel Synchronization ───────────────────────────────────


async def list_inbox_capabilities(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[InboxCapabilityMatrixItemDTO]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)

    org_id = tenant_context.organization.id
    conns = list(
        (
            await db.execute(
                select(IntegrationConnection, IntegrationProvider.provider_key)
                .join(
                    IntegrationProvider, IntegrationConnection.provider_id == IntegrationProvider.id
                )
                .where(
                    IntegrationConnection.organization_id == org_id,
                    IntegrationConnection.is_deleted.is_(False),
                    IntegrationConnection.status.notin_(
                        [ConnectionLifecycleStatus.DISCONNECTED.value]
                    ),
                )
            )
        ).all()
    )
    conn_counts: dict[str, int] = {}
    conn_ids_by_plat: dict[str, list[uuid.UUID]] = {}
    for conn, pkey in conns:
        norm = str(pkey).lower().strip()
        if norm == "meta_facebook":
            norm = "facebook"
        elif norm == "meta_instagram":
            norm = "instagram"
        conn_counts[norm] = conn_counts.get(norm, 0) + 1
        conn_ids_by_plat.setdefault(norm, []).append(conn.id)

    all_cids = [c.id for c, _ in conns]
    scopes_by_conn: dict[uuid.UUID, set[str]] = {}
    if all_cids:
        for sc in (
            await db.execute(select(GrantedScope).where(GrantedScope.connection_id.in_(all_cids)))
        ).scalars():
            scopes_by_conn.setdefault(sc.connection_id, set()).add(sc.scope_name)

    results: list[InboxCapabilityMatrixItemDTO] = []
    for plat_key, spec in INBOX_PLATFORM_CAPABILITY_MATRIX.items():
        cids = conn_ids_by_plat.get(plat_key, [])
        merged_scopes: set[str] = set()
        for cid in cids:
            merged_scopes.update(scopes_by_conn.get(cid, set()))
        missing: list[str] = []
        if cids:
            if plat_key == InboxPlatform.FACEBOOK.value and "pages_messaging" not in merged_scopes:
                missing.append("pages_messaging (needed for Messenger DMs)")
            if plat_key == InboxPlatform.INSTAGRAM.value and not (
                merged_scopes & {"instagram_manage_messages", "instagram_business_manage_messages"}
            ):
                missing.append("instagram_manage_messages (needed for IG DMs)")
        results.append(
            InboxCapabilityMatrixItemDTO(
                platform=spec.platform,
                display_name=spec.display_name,
                supported_interaction_types=list(spec.supported_interaction_types),
                supports_direct_messages=spec.supports_direct_messages,
                supports_comments=spec.supports_comments,
                supports_comment_reply=spec.supports_comment_reply,
                supports_comment_hide=spec.supports_comment_hide,
                supports_comment_delete=spec.supports_comment_delete,
                supports_reviews=spec.supports_reviews,
                supports_review_reply=spec.supports_review_reply,
                supports_review_delete=spec.supports_review_delete,
                supports_attachments=spec.supports_attachments,
                supports_manual_engagement=spec.supports_manual_engagement,
                messaging_window_hours=spec.messaging_window_hours,
                app_review_required=spec.app_review_required,
                unsupported_reasons=list(spec.unsupported_reasons),
                tier_notes=spec.tier_notes,
                connected_accounts_count=conn_counts.get(plat_key, 0),
                missing_scopes=missing,
            )
        )
    return results


async def sync_inbox_from_channels(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: InboxSyncTriggerRequestDTO | None = None,
) -> InboxSyncSummaryDTO:
    """
    Projects verified external records (GBP reviews, Meta comments & scoped DMs,
    LinkedIn org comments, X mentions, YouTube comments, WhatsApp conversations)
    into Unified Inbox without duplicating underlying provider storage.
    """
    if not tenant_context.has_permission(
        Permission.INTEGRATIONS_SYNC.value
    ) and not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)

    org_id = tenant_context.organization.id
    req_plat = dto.platform.lower().strip() if dto and dto.platform else None
    if req_plat == InboxPlatform.PINTEREST.value:
        reject_unsupported_inbox_operation(
            platform=InboxPlatform.PINTEREST.value,
            operation="comments",
            reason="Pinterest API v5 does not expose organic comments, DMs, or organic webhooks.",
        )

    counts: dict[str, int] = {}
    skipped: list[str] = []
    if req_plat is None:
        skipped.append(InboxPlatform.PINTEREST.value)

    # 1. Google Business Profile Reviews
    if req_plat in (None, InboxPlatform.GOOGLE_BUSINESS_PROFILE.value):
        reviews = (
            (
                await db.execute(
                    select(GoogleBusinessReview).where(
                        GoogleBusinessReview.organization_id == org_id
                    )
                )
            )
            .scalars()
            .all()
        )
        for rev in reviews:
            await project_gbp_review(db, review=rev)
        counts[InboxPlatform.GOOGLE_BUSINESS_PROFILE.value] = len(reviews)

    # 2. Meta Social Comments & Scope-Gated Direct Messages
    if req_plat in (None, InboxPlatform.FACEBOOK.value, InboxPlatform.INSTAGRAM.value):
        meta_cmts = (
            (
                await db.execute(
                    select(MetaSocialComment).where(MetaSocialComment.organization_id == org_id)
                )
            )
            .scalars()
            .all()
        )
        fb_c = 0
        ig_c = 0
        for cmt in meta_cmts:
            is_ig = cmt.platform == MetaTargetPlatform.INSTAGRAM.value
            if req_plat == InboxPlatform.FACEBOOK.value and is_ig:
                continue
            if req_plat == InboxPlatform.INSTAGRAM.value and not is_ig:
                continue
            await project_meta_comment(db, comment=cmt)
            if is_ig:
                ig_c += 1
            else:
                fb_c += 1

        # Fetch Meta Page/IG DMs ONLY when the connected Meta integration actually holds messaging scopes
        meta_adapter = MetaChannelAdapter()
        if req_plat in (None, InboxPlatform.FACEBOOK.value):
            fb_pages = (
                (
                    await db.execute(
                        select(MetaFacebookPage).where(MetaFacebookPage.organization_id == org_id)
                    )
                )
                .scalars()
                .all()
            )
            for page in fb_pages:
                scopes = set(
                    (
                        await db.execute(
                            select(GrantedScope.scope_name).where(
                                GrantedScope.connection_id == page.connection_id,
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if "pages_messaging" not in scopes:
                    continue
                mapping = (
                    (
                        await db.execute(
                            select(MetaBusinessMapping).where(
                                MetaBusinessMapping.facebook_page_db_id == page.id,
                                MetaBusinessMapping.organization_id == org_id,
                            )
                        )
                    )
                    .scalars()
                    .first()
                )
                try:
                    dm_convs = await meta_adapter.fetch_dm_conversations(
                        object_id=page.page_id, access_token="sandbox", is_instagram=False
                    )
                    for dm_c in dm_convs:
                        participants = dm_c.get("participants") or []
                        cust = participants[0] if participants else {}
                        for dm_msg in dm_c.get("messages") or []:
                            frm = dm_msg.get("from") or cust
                            await project_meta_dm_event(
                                db,
                                organization_id=org_id,
                                platform=InboxPlatform.FACEBOOK.value,
                                connection_id=page.connection_id,
                                business_id=mapping.business_id if mapping else None,
                                location_id=mapping.location_id if mapping else None,
                                sender_object_id=page.page_id,
                                external_conversation_id=str(dm_c["id"]),
                                external_message_id=str(dm_msg["id"]),
                                customer_external_id=str(frm.get("id") or dm_c["id"]),
                                customer_display_name=str(frm.get("name") or "Facebook User"),
                                customer_handle=frm.get("username"),
                                message_text=str(dm_msg.get("message") or ""),
                                occurred_at=datetime.fromisoformat(
                                    str(dm_msg["created_time"]).replace("Z", "+00:00")
                                )
                                if dm_msg.get("created_time")
                                else None,
                                attachments=list(dm_msg.get("attachments") or []),
                                raw_payload=dm_msg,
                            )
                            fb_c += 1
                except Exception as exc:
                    logger.warning(
                        f"Meta FB DM sync skipped for page {page.id}: {type(exc).__name__}"
                    )

        if req_plat in (None, InboxPlatform.INSTAGRAM.value):
            ig_accts = (
                (
                    await db.execute(
                        select(MetaInstagramAccount).where(
                            MetaInstagramAccount.organization_id == org_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            for ig in ig_accts:
                scopes = set(
                    (
                        await db.execute(
                            select(GrantedScope.scope_name).where(
                                GrantedScope.connection_id == ig.connection_id,
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if not (
                    scopes & {"instagram_manage_messages", "instagram_business_manage_messages"}
                ):
                    continue
                mapping = (
                    (
                        await db.execute(
                            select(MetaBusinessMapping).where(
                                MetaBusinessMapping.instagram_account_db_id == ig.id,
                                MetaBusinessMapping.organization_id == org_id,
                            )
                        )
                    )
                    .scalars()
                    .first()
                )
                try:
                    dm_convs = await meta_adapter.fetch_dm_conversations(
                        object_id=ig.ig_user_id, access_token="sandbox", is_instagram=True
                    )
                    for dm_c in dm_convs:
                        participants = dm_c.get("participants") or []
                        cust = participants[0] if participants else {}
                        for dm_msg in dm_c.get("messages") or []:
                            frm = dm_msg.get("from") or cust
                            await project_meta_dm_event(
                                db,
                                organization_id=org_id,
                                platform=InboxPlatform.INSTAGRAM.value,
                                connection_id=ig.connection_id,
                                business_id=mapping.business_id if mapping else None,
                                location_id=mapping.location_id if mapping else None,
                                sender_object_id=ig.ig_user_id,
                                external_conversation_id=str(dm_c["id"]),
                                external_message_id=str(dm_msg["id"]),
                                customer_external_id=str(frm.get("id") or dm_c["id"]),
                                customer_display_name=str(
                                    frm.get("name") or frm.get("username") or "Instagram User"
                                ),
                                customer_handle=frm.get("username"),
                                message_text=str(dm_msg.get("message") or ""),
                                occurred_at=datetime.fromisoformat(
                                    str(dm_msg["created_time"]).replace("Z", "+00:00")
                                )
                                if dm_msg.get("created_time")
                                else None,
                                attachments=list(dm_msg.get("attachments") or []),
                                raw_payload=dm_msg,
                            )
                            ig_c += 1
                except Exception as exc:
                    logger.warning(f"Meta IG DM sync skipped for ig {ig.id}: {type(exc).__name__}")

        if req_plat in (None, InboxPlatform.FACEBOOK.value):
            counts[InboxPlatform.FACEBOOK.value] = fb_c
        if req_plat in (None, InboxPlatform.INSTAGRAM.value):
            counts[InboxPlatform.INSTAGRAM.value] = ig_c

    # 3. LinkedIn Comments
    if req_plat in (None, InboxPlatform.LINKEDIN.value):
        li_cmts = (
            (
                await db.execute(
                    select(LinkedInComment).where(LinkedInComment.organization_id == org_id)
                )
            )
            .scalars()
            .all()
        )
        for lc in li_cmts:
            await project_linkedin_comment(db, comment=lc)
        counts[InboxPlatform.LINKEDIN.value] = len(li_cmts)

    # 4. X Mentions
    if req_plat in (None, InboxPlatform.X.value):
        mentions = (
            (
                await db.execute(
                    select(XMentionAndReply).where(XMentionAndReply.organization_id == org_id)
                )
            )
            .scalars()
            .all()
        )
        for xm in mentions:
            await project_x_mention(db, mention=xm)
        counts[InboxPlatform.X.value] = len(mentions)

    # 5. YouTube Comments
    if req_plat in (None, InboxPlatform.YOUTUBE.value):
        yt_cmts = (
            (
                await db.execute(
                    select(YouTubeComment).where(YouTubeComment.organization_id == org_id)
                )
            )
            .scalars()
            .all()
        )
        for yc in yt_cmts:
            await project_youtube_comment(db, comment=yc)
        counts[InboxPlatform.YOUTUBE.value] = len(yt_cmts)

    # 6. WhatsApp Business Messages
    if req_plat in (None, InboxPlatform.WHATSAPP_BUSINESS.value):
        wa_msgs = (
            (
                await db.execute(
                    select(WhatsAppMessage)
                    .where(WhatsAppMessage.organization_id == org_id)
                    .order_by(WhatsAppMessage.sent_at.asc())
                )
            )
            .scalars()
            .all()
        )
        for wm in wa_msgs:
            await project_whatsapp_message(db, message=wm)
        counts[InboxPlatform.WHATSAPP_BUSINESS.value] = len(wa_msgs)

    total = sum(counts.values())
    _record_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="inbox:channels_synchronized",
        resource_type="inbox_sync",
        resource_id=str(org_id),
        details={"counts": counts, "skipped": skipped},
    )
    await db.commit()
    return InboxSyncSummaryDTO(
        synced_conversations=total,
        synced_by_platform=counts,
        unsupported_skipped=skipped,
    )


# ── Conversation Listing, Search & Details ────────────────────────────────────


async def list_conversations(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    platform: str | None = None,
    interaction_type: str | None = None,
    status_filter: str | None = None,
    priority: str | None = None,
    sentiment: str | None = None,
    intent: str | None = None,
    lead_status: str | None = None,
    sla_status: str | None = None,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    assigned_user_id: uuid.UUID | None = None,
    assigned_team_id: uuid.UUID | None = None,
    unassigned_only: bool = False,
    mine_only: bool = False,
    team_queue: bool = False,
    potential_leads_only: bool = False,
    unread_only: bool = False,
    pinned_only: bool = False,
    external_account_id: str | None = None,
    star_rating: int | None = None,
    label_id: uuid.UUID | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> InboxConversationListResponseDTO:
    org_id = tenant_context.organization.id
    all_org, allowed_biz, allowed_locs = await _accessible_scope_filters(
        db, tenant_context, permission=Permission.INBOX_VIEW.value
    )

    stmt = select(InboxConversation).where(
        InboxConversation.organization_id == org_id,
        InboxConversation.is_deleted.is_(False),
    )
    if not all_org:
        if allowed_biz:
            stmt = stmt.where(
                or_(
                    InboxConversation.business_id.is_(None),
                    InboxConversation.business_id.in_(allowed_biz),
                )
            )
        if allowed_locs:
            stmt = stmt.where(
                or_(
                    InboxConversation.location_id.is_(None),
                    InboxConversation.location_id.in_(allowed_locs),
                )
            )

    if platform:
        stmt = stmt.where(InboxConversation.platform == platform.lower().strip())
    if interaction_type:
        stmt = stmt.where(InboxConversation.interaction_type == interaction_type.upper().strip())
    if status_filter:
        stmt = stmt.where(InboxConversation.status == status_filter.upper().strip())
    if priority:
        stmt = stmt.where(InboxConversation.priority == priority.upper().strip())
    if sentiment:
        stmt = stmt.where(InboxConversation.sentiment == sentiment.upper().strip())
    if intent:
        stmt = stmt.where(InboxConversation.intent == intent.upper().strip())
    if lead_status:
        stmt = stmt.where(InboxConversation.lead_status == lead_status.upper().strip())
    if sla_status:
        stmt = stmt.where(InboxConversation.sla_status == sla_status.upper().strip())
    if business_id:
        await authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.INBOX_VIEW.value
        )
        stmt = stmt.where(InboxConversation.business_id == business_id)
    if location_id:
        stmt = stmt.where(InboxConversation.location_id == location_id)
    if unassigned_only:
        stmt = stmt.where(
            InboxConversation.assigned_user_id.is_(None),
            InboxConversation.assigned_team_id.is_(None),
        )
    elif mine_only:
        stmt = stmt.where(InboxConversation.assigned_user_id == tenant_context.user.id)
    elif team_queue:
        my_team_ids = list(
            (
                await db.execute(
                    select(TeamMembership.team_id).where(
                        TeamMembership.user_id == tenant_context.user.id
                    )
                )
            )
            .scalars()
            .all()
        )
        if my_team_ids:
            stmt = stmt.where(InboxConversation.assigned_team_id.in_(my_team_ids))
        else:
            return InboxConversationListResponseDTO(items=[], total=0, unread_total=0)
    else:
        if assigned_user_id:
            stmt = stmt.where(InboxConversation.assigned_user_id == assigned_user_id)
        if assigned_team_id:
            stmt = stmt.where(InboxConversation.assigned_team_id == assigned_team_id)

    if potential_leads_only:
        stmt = stmt.where(InboxConversation.is_potential_lead.is_(True))
    if unread_only:
        stmt = stmt.where(InboxConversation.unread_count > 0)
    if pinned_only:
        stmt = stmt.where(InboxConversation.is_pinned.is_(True))
    if external_account_id and external_account_id.strip():
        stmt = stmt.where(InboxConversation.external_account_id == external_account_id.strip())
    if star_rating is not None:
        stmt = stmt.where(InboxConversation.star_rating == star_rating)
    if label_id is not None:
        labeled_cids = select(InboxConversationLabel.conversation_id).where(
            InboxConversationLabel.organization_id == org_id,
            InboxConversationLabel.label_id == label_id,
        )
        stmt = stmt.where(InboxConversation.id.in_(labeled_cids))

    if q and q.strip():
        pat = f"%{q.strip()}%"
        matching_contact_ids = select(InboxContact.id).where(
            InboxContact.organization_id == org_id,
            or_(
                InboxContact.display_name.ilike(pat),
                InboxContact.handle.ilike(pat),
                InboxContact.phone_e164.ilike(pat),
                InboxContact.email.ilike(pat),
            ),
        )
        matching_item_convs = select(InboxItem.conversation_id).where(
            InboxItem.organization_id == org_id,
            InboxItem.body_text.ilike(pat),
        )
        stmt = stmt.where(
            or_(
                InboxConversation.subject_title.ilike(pat),
                InboxConversation.last_message_preview.ilike(pat),
                InboxConversation.primary_contact_id.in_(matching_contact_ids),
                InboxConversation.id.in_(matching_item_convs),
            )
        )

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    unread_total = int(
        (
            await db.execute(select(func.coalesce(func.sum(stmt.subquery().c.unread_count), 0)))
        ).scalar_one()
        or 0
    )
    rows = list(
        (
            await db.execute(
                stmt.order_by(
                    desc(InboxConversation.is_pinned), desc(InboxConversation.last_activity_at)
                )
                .limit(min(limit, 100))
                .offset(max(offset, 0))
            )
        )
        .scalars()
        .all()
    )
    summaries = await _hydrate_conversation_summaries(db, rows)
    return InboxConversationListResponseDTO(items=summaries, total=total, unread_total=unread_total)


async def get_conversation_detail(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    tenant_context: TenantContext,
    mark_read: bool = False,
) -> InboxConversationDetailDTO:
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    await _authorize_conversation_access(
        db, conversation=conv, tenant_context=tenant_context, permission=Permission.INBOX_VIEW.value
    )

    if mark_read and conv.unread_count > 0:
        conv.unread_count = 0
        await db.commit()

    summaries = await _hydrate_conversation_summaries(db, [conv])
    base = summaries[0]

    items = list(
        (
            await db.execute(
                select(InboxItem)
                .where(
                    InboxItem.conversation_id == conv.id,
                    InboxItem.organization_id == org_id,
                )
                .order_by(InboxItem.occurred_at.asc())
            )
        )
        .scalars()
        .all()
    )
    notes = list(
        (
            await db.execute(
                select(InboxInternalNote)
                .where(
                    InboxInternalNote.conversation_id == conv.id,
                    InboxInternalNote.organization_id == org_id,
                    InboxInternalNote.is_deleted.is_(False),
                )
                .order_by(InboxInternalNote.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    author_ids = {n.author_user_id for n in notes if n.author_user_id}
    user_names: dict[uuid.UUID, str] = {}
    if author_ids:
        for u in (await db.execute(select(User).where(User.id.in_(author_ids)))).scalars():
            user_names[u.id] = u.full_name

    assign_hist = list(
        (
            await db.execute(
                select(InboxAssignmentHistory)
                .where(
                    InboxAssignmentHistory.conversation_id == conv.id,
                    InboxAssignmentHistory.organization_id == org_id,
                )
                .order_by(desc(InboxAssignmentHistory.created_at))
                .limit(30)
            )
        )
        .scalars()
        .all()
    )
    ai_drafts = await list_conversation_ai_drafts(
        db, organization_id=org_id, conversation_id=conv.id
    )

    return InboxConversationDetailDTO(
        **base.model_dump(),
        items=[it for it in items],
        internal_notes=[
            InboxInternalNoteDTO(
                id=n.id,
                organization_id=n.organization_id,
                conversation_id=n.conversation_id,
                author_user_id=n.author_user_id,
                author_name=user_names.get(n.author_user_id) if n.author_user_id else None,
                body=n.body,
                mentioned_user_ids_json=n.mentioned_user_ids_json or [],
                is_internal=True,
                edited_at=n.edited_at,
                created_at=n.created_at,
            )
            for n in notes
        ],
        assignment_history=assign_hist,
        ai_drafts=ai_drafts,
        provider_metadata_json=conv.provider_metadata_json or {},
    )


# ── Outbound Reply Dispatch, Capability Guard, Failure Recovery & Approval Gate ──


async def reply_to_conversation(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: InboxReplyRequestDTO,
    tenant_context: TenantContext,
    idempotency_key: str | None = None,
) -> InboxConversationDetailDTO:
    """
    Sends a capability-verified, idempotent human reply through the appropriate channel adapter.
    Strictly preserves failure statuses for retries and never transmits internal notes externally.
    """
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))

    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_REPLY.value,
    )
    await _enforce_optional_inbox_entitlement(
        db, organization_id=org_id, feature_key="inbox.enabled"
    )

    if idempotency_key:
        existing_idem = (
            await db.execute(
                select(InboxItem).where(
                    InboxItem.organization_id == org_id,
                    InboxItem.idempotency_key == idempotency_key[:128],
                )
            )
        ).scalar_one_or_none()
        if existing_idem is not None:
            return await get_conversation_detail(
                db, conversation_id=conv.id, tenant_context=tenant_context
            )

    clean_text = (dto.body_text or "").strip()
    if not clean_text and not dto.attachment_url and not dto.template_id:
        raise ValidationException("Reply body, attachment URL, or template ID is required.")
    if dto.attachment_url:
        try:
            validate_external_url_sync(dto.attachment_url, resolve_dns=False)
        except Exception as exc:
            raise ValidationException(f"Attachment URL rejected by security policy: {exc}") from exc

    await assert_platform_action_permitted(
        db,
        organization_id=org_id,
        platform=conv.platform,
        interaction_type=conv.interaction_type,
        action="reply",
        connection_id=conv.connection_id,
        messaging_window_expires_at=conv.messaging_window_expires_at,
        has_template_id=dto.template_id is not None,
    )

    # Check if explicit or branch workflow requires approval before outbound dispatch
    needs_approval = bool(dto.require_approval or conv.requires_reply_approval)
    matched_wf_id: uuid.UUID | None = dto.submit_for_approval_workflow_id
    if matched_wf_id is not None:
        needs_approval = True
    if not needs_approval and conv.business_id is not None:
        matched_pair = await select_applicable_workflow(
            db,
            organization_id=org_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            content_type="INBOX_REPLY",
            platforms=[conv.platform],
        )
        if matched_pair is not None:
            matched_wf_id = matched_pair[0].id
            needs_approval = True

    out_item_type = (
        InboxItemType.REVIEW_REPLY.value
        if conv.interaction_type == InboxInteractionType.REVIEW.value
        else (
            InboxItemType.DIRECT_MESSAGE.value
            if conv.interaction_type == InboxInteractionType.DIRECT_MESSAGE.value
            else InboxItemType.COMMENT_REPLY.value
        )
    )
    now = datetime.now(timezone.utc)
    if needs_approval:
        pending_item = InboxItem(
            id=uuid.uuid4(),
            organization_id=org_id,
            conversation_id=conv.id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=conv.platform,
            external_interaction_id=f"pending_appr_{uuid.uuid4().hex}",
            contact_id=conv.primary_contact_id,
            sender_user_id=tenant_context.user.id,
            sender_name=tenant_context.user.full_name,
            direction=InboxDirection.OUTBOUND.value,
            item_type=out_item_type,
            body_text=clean_text,
            attachments_json=[{"url": dto.attachment_url, "type": dto.attachment_type or "image"}]
            if dto.attachment_url
            else [],
            occurred_at=now,
            delivery_status=InboxDeliveryStatus.PENDING_APPROVAL.value,
            idempotency_key=idempotency_key[:128] if idempotency_key else None,
        )
        db.add(pending_item)
        await db.flush()
        conv.status = InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value
        _record_audit(
            db,
            organization_id=org_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            conversation_id=conv.id,
            item_id=pending_item.id,
            actor_user_id=tenant_context.user.id,
            action="inbox:reply_queued_for_approval",
            resource_type="inbox_item",
            resource_id=str(pending_item.id),
        )
        await db.commit()

        if matched_wf_id is not None:
            from app.modules.approvals.schemas import ApprovalSubmitRequestDTO
            from app.modules.approvals.service import submit_for_approval

            appr_detail = await submit_for_approval(
                db,
                tenant_context=tenant_context,
                dto=ApprovalSubmitRequestDTO(
                    target_type=ApprovalTargetType.INBOX_REPLY.value,
                    channel_provider_key=f"inbox:{conv.platform}",
                    channel_entity_id=pending_item.id,
                    workflow_id=matched_wf_id,
                    submission_notes=f"Inbox reply queued for conversation {conv.id}",
                ),
            )
            await db.refresh(pending_item)
            pending_item.approval_instance_id = appr_detail.id
            await db.commit()

        return await get_conversation_detail(
            db, conversation_id=conv.id, tenant_context=tenant_context
        )

    # Dispatch through authentic verified channel connector
    meta = dict(conv.provider_metadata_json or {})
    ext_reply_id = f"out_{uuid.uuid4().hex[:16]}"
    source_table: str | None = None
    source_id: uuid.UUID | None = None

    try:
        if conv.platform == InboxPlatform.GOOGLE_BUSINESS_PROFILE.value:
            rev_id = uuid.UUID(str(meta["gbp_review_db_id"]))
            if not tenant_context.has_permission(Permission.REVIEWS_REPLY.value):
                raise PermissionDeniedException(Permission.REVIEWS_REPLY.value)
            rev = await gbp_reply_to_review(
                db,
                review_id=rev_id,
                dto=GBPReviewReplyRequestDTO(comment=clean_text),
                tenant_context=tenant_context,
            )
            ext_reply_id = f"gbp_reply_{rev.review_id}"
            source_table = "google_business_reviews"
            source_id = rev.id
            conv.has_owner_reply = True

        elif conv.platform in {InboxPlatform.FACEBOOK.value, InboxPlatform.INSTAGRAM.value}:
            if conv.interaction_type == InboxInteractionType.DIRECT_MESSAGE.value:
                sender_obj = str(meta.get("sender_object_id") or conv.external_account_id or "")
                recip_id = str(meta.get("recipient_id") or "")
                if not recip_id and conv.primary_contact_id:
                    ct = (
                        await db.execute(
                            select(InboxContact).where(InboxContact.id == conv.primary_contact_id)
                        )
                    ).scalar_one_or_none()
                    recip_id = ct.external_user_id if ct else ""
                if not sender_obj or not recip_id:
                    raise ValidationException(
                        "Missing Meta sender/recipient identifier for DM reply."
                    )
                res = await MetaChannelAdapter().send_dm_message(
                    sender_object_id=sender_obj,
                    recipient_id=recip_id,
                    message_text=clean_text,
                    access_token="sandbox",
                    attachment_url=dto.attachment_url,
                )
                ext_reply_id = f"meta_dm_{res.get('message_id') or uuid.uuid4().hex[:12]}"
            else:
                cmt_id = uuid.UUID(str(meta["meta_comment_db_id"]))
                cmt = await meta_reply_comment(
                    db,
                    comment_id=cmt_id,
                    dto=MetaCommentReplyRequestDTO(message=clean_text),
                    tenant_context=tenant_context,
                )
                ext_reply_id = (
                    f"{conv.platform}_cmt_rep_{cmt.external_reply_id or uuid.uuid4().hex[:10]}"
                )
                source_table = "meta_social_comments"
                source_id = cmt.id

        elif conv.platform == InboxPlatform.LINKEDIN.value:
            cmt_id = uuid.UUID(str(meta["linkedin_comment_db_id"]))
            cmt = await li_reply_comment(
                db,
                comment_id=cmt_id,
                reply_text=clean_text,
                tenant_context=tenant_context,
            )
            ext_reply_id = f"li_rep_{cmt.id}"
            source_table = "linkedin_comments"
            source_id = cmt.id

        elif conv.platform == InboxPlatform.X.value:
            mention_id = uuid.UUID(str(meta["x_mention_db_id"]))
            xm = await x_reply_mention(
                db,
                mention_id=mention_id,
                reply_text=clean_text,
                tenant_context=tenant_context,
            )
            ext_reply_id = f"x_{xm.reply_external_tweet_id or uuid.uuid4().hex[:12]}"
            source_table = "x_mentions_and_replies"
            source_id = xm.id

        elif conv.platform == InboxPlatform.YOUTUBE.value:
            yt_cmt_id = uuid.UUID(str(meta["youtube_comment_db_id"]))
            reply_row = await yt_reply_comment(
                db,
                comment_db_id=yt_cmt_id,
                dto=YouTubeCommentReplyRequestDTO(reply_text=clean_text, manual_confirm=True),
                tenant_context=tenant_context,
            )
            ext_reply_id = f"yt_{reply_row.youtube_comment_id}"
            source_table = "youtube_comments"
            source_id = reply_row.id

        elif conv.platform == InboxPlatform.WHATSAPP_BUSINESS.value:
            wa_phone_id = uuid.UUID(str(meta["whatsapp_phone_db_id"]))
            to_e164 = str(meta["to_phone_e164"])
            wa_msg = await whatsapp_send_message(
                db,
                dto=WhatsAppSendMessageRequestDTO(
                    whatsapp_phone_db_id=wa_phone_id,
                    to_phone_e164=to_e164,
                    message_type="template" if dto.template_id else "text",
                    text_body=clean_text if not dto.template_id else None,
                    template_id=dto.template_id,
                    template_variables=dto.template_variables,
                    business_id=conv.business_id,
                ),
                tenant_context=tenant_context,
                idempotency_key=idempotency_key,
            )
            ext_reply_id = wa_msg.wa_message_id or f"wa_db_{wa_msg.id}"
            source_table = "whatsapp_messages"
            source_id = wa_msg.id

    except (
        PermissionDeniedException,
        ValidationException,
        ConflictException,
        ResourceNotFoundException,
    ):
        raise
    except Exception as exc:
        # Honest provider failure persistence (never fake SENT state)
        failed_item = InboxItem(
            id=uuid.uuid4(),
            organization_id=org_id,
            conversation_id=conv.id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=conv.platform,
            external_interaction_id=f"failed_{uuid.uuid4().hex}",
            contact_id=conv.primary_contact_id,
            sender_user_id=tenant_context.user.id,
            sender_name=tenant_context.user.full_name,
            direction=InboxDirection.OUTBOUND.value,
            item_type=out_item_type,
            body_text=clean_text,
            occurred_at=now,
            delivery_status=InboxDeliveryStatus.FAILED.value,
            failure_code=getattr(exc, "code", type(exc).__name__)[:80],
            failure_reason=str(exc)[:480],
            idempotency_key=idempotency_key[:128] if idempotency_key else None,
        )
        db.add(failed_item)
        await db.flush()
        _record_audit(
            db,
            organization_id=org_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            conversation_id=conv.id,
            item_id=failed_item.id,
            actor_user_id=tenant_context.user.id,
            action="inbox:reply_dispatch_failed",
            resource_type="inbox_item",
            resource_id=str(failed_item.id),
            severity="ERROR",
            details={"error": str(exc)[:300]},
        )
        await db.commit()
        raise ValidationException(
            f"Provider delivery failed: {exc}",
            details={"item_id": str(failed_item.id), "platform": conv.platform},
        ) from exc

    # Ensure outbound item exists cleanly in normalized timeline
    conv, out_item = await upsert_normalized_interaction(
        db,
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        connection_id=conv.connection_id,
        platform=conv.platform,
        interaction_type=conv.interaction_type,
        item_type=out_item_type,
        external_conversation_id=conv.external_conversation_id,
        external_interaction_id=ext_reply_id,
        direction=InboxDirection.OUTBOUND.value,
        body_text=clean_text or "[Template Message]",
        occurred_at=now,
        customer_external_id="operator",
        customer_display_name=tenant_context.user.full_name,
        attachments=[{"url": dto.attachment_url, "type": dto.attachment_type or "image"}]
        if dto.attachment_url
        else [],
        delivery_status=InboxDeliveryStatus.SENT.value,
        external_source_table=source_table,
        external_source_id=source_id,
        sender_user_id=tenant_context.user.id,
    )
    if idempotency_key:
        out_item.idempotency_key = idempotency_key[:128]

    if dto.ai_draft_id is not None:
        draft = (
            await db.execute(
                select(InboxAiDraft).where(
                    InboxAiDraft.id == dto.ai_draft_id,
                    InboxAiDraft.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if draft is not None:
            draft.status = "APPLIED"

    conv.unread_count = 0
    if conv.status in {
        InboxConversationStatus.NEW.value,
        InboxConversationStatus.OPEN.value,
        InboxConversationStatus.ASSIGNED.value,
    }:
        conv.status = InboxConversationStatus.IN_PROGRESS.value
    update_sla_on_outbound_reply(conv, replied_at=now)
    _record_audit(
        db,
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        conversation_id=conv.id,
        item_id=out_item.id,
        actor_user_id=tenant_context.user.id,
        action="inbox:reply_sent",
        resource_type="inbox_item",
        resource_id=str(out_item.id),
        details={"platform": conv.platform, "external_interaction_id": ext_reply_id},
    )
    await db.commit()
    return await get_conversation_detail(db, conversation_id=conv.id, tenant_context=tenant_context)


async def moderate_conversation_item(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    item_id: uuid.UUID,
    action: str,
    tenant_context: TenantContext,
) -> InboxConversationDetailDTO:
    """Executes verified platform moderation actions (hide/unhide/delete comment, delete GBP reply, X like/repost)."""
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    item = (
        await db.execute(
            select(InboxItem).where(
                InboxItem.id == item_id,
                InboxItem.conversation_id == conv.id,
                InboxItem.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise ResourceNotFoundException("InboxItem", str(item_id))

    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_REPLY.value,
    )
    norm_act = action.lower().strip()
    meta = dict(conv.provider_metadata_json or {})

    if norm_act == "delete_customer_review":
        reject_unsupported_inbox_operation(
            platform=conv.platform,
            operation="delete_customer_review",
            reason="Platform APIs do not permit deleting customer reviews.",
        )

    if norm_act in ("hide", "unhide"):
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=conv.platform,
            interaction_type=conv.interaction_type,
            action="hide_comment",
            connection_id=conv.connection_id,
        )
        hidden = norm_act == "hide"
        if conv.platform in {InboxPlatform.FACEBOOK.value, InboxPlatform.INSTAGRAM.value}:
            cmt_id = uuid.UUID(str(meta["meta_comment_db_id"]))
            await meta_hide_comment(
                db, comment_id=cmt_id, hidden=hidden, tenant_context=tenant_context
            )
        elif conv.platform == InboxPlatform.YOUTUBE.value:
            yt_id = uuid.UUID(str(meta["youtube_comment_db_id"]))
            await yt_moderate_comment(
                db,
                comment_db_id=yt_id,
                dto=YouTubeCommentModerationRequestDTO(
                    moderation_status="heldForReview" if hidden else "published"
                ),
                tenant_context=tenant_context,
            )
        item.is_hidden = hidden
        item.delivery_status = (
            InboxDeliveryStatus.HIDDEN.value if hidden else InboxDeliveryStatus.RECEIVED.value
        )

    elif norm_act == "delete_comment":
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=conv.platform,
            interaction_type=conv.interaction_type,
            action="delete_comment",
            connection_id=conv.connection_id,
        )
        if conv.platform in {InboxPlatform.FACEBOOK.value, InboxPlatform.INSTAGRAM.value}:
            cmt_id = uuid.UUID(str(meta["meta_comment_db_id"]))
            await meta_delete_comment(db, comment_id=cmt_id, tenant_context=tenant_context)
        elif conv.platform == InboxPlatform.LINKEDIN.value:
            cmt_id = uuid.UUID(str(meta["linkedin_comment_db_id"]))
            await li_delete_comment(db, comment_id=cmt_id, tenant_context=tenant_context)
        elif conv.platform == InboxPlatform.YOUTUBE.value:
            yt_id = uuid.UUID(str(meta["youtube_comment_db_id"]))
            await yt_moderate_comment(
                db,
                comment_db_id=yt_id,
                dto=YouTubeCommentModerationRequestDTO(moderation_status="rejected"),
                tenant_context=tenant_context,
            )
        item.delivery_status = InboxDeliveryStatus.DELETED.value

    elif norm_act == "delete_review_reply":
        if conv.platform != InboxPlatform.GOOGLE_BUSINESS_PROFILE.value:
            reject_unsupported_inbox_operation(
                platform=conv.platform,
                operation="delete_review_reply",
                reason="Review reply deletion is only applicable to Google Business Profile reviews.",
            )
        rev_id = uuid.UUID(str(meta["gbp_review_db_id"]))
        await gbp_delete_review_reply(db, review_id=rev_id, tenant_context=tenant_context)
        item.delivery_status = InboxDeliveryStatus.DELETED.value
        conv.has_owner_reply = False

    elif norm_act in ("like", "unlike", "repost", "unrepost"):
        await assert_platform_action_permitted(
            db,
            organization_id=org_id,
            platform=conv.platform,
            interaction_type=conv.interaction_type,
            action="manual_engage",
            connection_id=conv.connection_id,
        )
        x_acc_id = uuid.UUID(str(meta["x_account_db_id"]))
        ext_tweet = str(meta["external_tweet_id"])
        await x_toggle_manual_engagement(
            db,
            tweet_id=ext_tweet,
            x_account_db_id=x_acc_id,
            action=norm_act,
            tenant_context=tenant_context,
        )
        if norm_act in ("like", "unlike"):
            item.is_liked = norm_act == "like"
        else:
            item.is_reposted = norm_act == "repost"
    else:
        raise ValidationException(f"Unknown moderation action '{action}'.")

    _record_audit(
        db,
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        conversation_id=conv.id,
        item_id=item.id,
        actor_user_id=tenant_context.user.id,
        action=f"inbox:item_{norm_act}",
        resource_type="inbox_item",
        resource_id=str(item.id),
    )
    await db.commit()
    return await get_conversation_detail(db, conversation_id=conv.id, tenant_context=tenant_context)


# ── Assignment, Status, Internal Notes, Labels & Contacts ────────────────────


async def assign_conversation(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: InboxConversationAssignDTO,
    tenant_context: TenantContext,
) -> InboxConversationDetailDTO:
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_ASSIGN.value,
    )

    if dto.assigned_user_id is not None:
        mem = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.user_id == dto.assigned_user_id,
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()
        if mem is None:
            raise ValidationException(
                "Target assignee must be an active member of this organization."
            )

    if dto.assigned_team_id is not None:
        tm = (
            await db.execute(
                select(Team).where(
                    Team.id == dto.assigned_team_id,
                    Team.organization_id == org_id,
                    Team.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if tm is None:
            raise ResourceNotFoundException("Team", str(dto.assigned_team_id))

    hist = InboxAssignmentHistory(
        id=uuid.uuid4(),
        organization_id=org_id,
        conversation_id=conv.id,
        from_user_id=conv.assigned_user_id,
        to_user_id=dto.assigned_user_id,
        from_team_id=conv.assigned_team_id,
        to_team_id=dto.assigned_team_id,
        actor_user_id=tenant_context.user.id,
        reason=dto.reason,
    )
    db.add(hist)

    conv.assigned_user_id = dto.assigned_user_id
    conv.assigned_team_id = dto.assigned_team_id
    conv.assigned_at = datetime.now(timezone.utc)
    if conv.status in {InboxConversationStatus.NEW.value, InboxConversationStatus.OPEN.value} and (
        dto.assigned_user_id or dto.assigned_team_id
    ):
        conv.status = InboxConversationStatus.ASSIGNED.value

    if dto.assigned_user_id is not None and dto.assigned_user_id != tenant_context.user.id:
        await emit_publishing_notification(
            db,
            organization_id=org_id,
            business_id=conv.business_id,
            recipient_user_id=dto.assigned_user_id,
            notification_type=PublishingNotificationType.INBOX_ASSIGNED.value,
            severity="INFO",
            title=f"Conversation assigned ({conv.platform.upper()})",
            message=(
                f"{tenant_context.user.full_name} assigned you to: "
                f"{conv.subject_title or conv.last_message_preview or str(conv.id)}"
            ),
            dedup_key=f"inbox_assign:{conv.id}:{hist.id}",
            metadata={"conversation_id": str(conv.id), "platform": conv.platform},
        )

    _record_audit(
        db,
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        conversation_id=conv.id,
        actor_user_id=tenant_context.user.id,
        action="inbox:conversation_assigned",
        resource_type="inbox_conversation",
        resource_id=str(conv.id),
        details={
            "to_user_id": str(dto.assigned_user_id) if dto.assigned_user_id else None,
            "to_team_id": str(dto.assigned_team_id) if dto.assigned_team_id else None,
            "reason": dto.reason,
        },
    )
    await db.commit()
    return await get_conversation_detail(db, conversation_id=conv.id, tenant_context=tenant_context)


async def update_conversation_status_or_triage(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: InboxConversationStatusUpdateDTO,
    tenant_context: TenantContext,
) -> InboxConversationDetailDTO:
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_REPLY.value,
    )

    now = datetime.now(timezone.utc)
    if dto.status is not None:
        new_st = dto.status.upper().strip()
        if new_st not in {s.value for s in InboxConversationStatus}:
            raise ValidationException(f"Invalid inbox conversation status '{dto.status}'.")
        if new_st != conv.status:
            allowed = VALID_CONVERSATION_STATUS_TRANSITIONS.get(conv.status, set())
            if new_st not in allowed:
                raise ConflictException(
                    f"Cannot transition conversation from '{conv.status}' to '{new_st}'."
                )
            conv.status = new_st
            if new_st in {
                InboxConversationStatus.RESOLVED.value,
                InboxConversationStatus.CLOSED.value,
            }:
                update_sla_on_resolution(conv, resolved_at=now)
                conv.unread_count = 0

    if dto.priority is not None:
        pr = dto.priority.upper().strip()
        if pr not in {p.value for p in InboxPriority}:
            raise ValidationException(f"Invalid priority '{dto.priority}'.")
        conv.priority = pr
    if dto.sentiment is not None:
        se = dto.sentiment.upper().strip()
        if se not in {s.value for s in InboxSentiment}:
            raise ValidationException(f"Invalid sentiment '{dto.sentiment}'.")
        conv.sentiment = se
    if dto.intent is not None:
        it = dto.intent.upper().strip()
        if it not in {i.value for i in InboxIntent}:
            raise ValidationException(f"Invalid intent '{dto.intent}'.")
        conv.intent = it
    if dto.is_potential_lead is not None:
        conv.is_potential_lead = dto.is_potential_lead
    if dto.is_pinned is not None:
        conv.is_pinned = dto.is_pinned
        conv.pinned_at = now if dto.is_pinned else None
    if dto.auto_translate_enabled is not None:
        conv.auto_translate_enabled = dto.auto_translate_enabled
    if dto.customer_language is not None:
        conv.customer_language = dto.customer_language.strip()[:16] or None
    if dto.agent_language is not None:
        conv.agent_language = dto.agent_language.strip()[:16] or "en"
    if dto.lead_status is not None:
        ls = dto.lead_status.upper().strip()
        if ls not in {item_val.value for item_val in InboxLeadStatus}:
            raise ValidationException(f"Invalid lead_status '{dto.lead_status}'.")
        conv.lead_status = ls
        if ls in {
            InboxLeadStatus.POTENTIAL_LEAD.value,
            InboxLeadStatus.QUALIFIED_LEAD.value,
            InboxLeadStatus.CONVERTED.value,
        }:
            conv.is_potential_lead = True
        if conv.primary_contact_id is not None:
            ct = (
                await db.execute(
                    select(InboxContact).where(InboxContact.id == conv.primary_contact_id)
                )
            ).scalar_one_or_none()
            if ct is not None:
                ct.lead_status = ls
    if dto.mark_read:
        conv.unread_count = 0

    _record_audit(
        db,
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        conversation_id=conv.id,
        actor_user_id=tenant_context.user.id,
        action="inbox:conversation_updated",
        resource_type="inbox_conversation",
        resource_id=str(conv.id),
        details=dto.model_dump(exclude_none=True),
    )
    await db.commit()
    return await get_conversation_detail(db, conversation_id=conv.id, tenant_context=tenant_context)


async def create_internal_note(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: InboxInternalNoteCreateDTO,
    tenant_context: TenantContext,
) -> InboxInternalNoteDTO:
    """Stores strictly internal collaboration notes with @mention alerts; never sent externally."""
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_NOTES_MANAGE.value,
    )

    valid_mentions: list[str] = []
    if dto.mentioned_user_ids:
        members = (
            (
                await db.execute(
                    select(OrganizationMembership.user_id).where(
                        OrganizationMembership.organization_id == org_id,
                        OrganizationMembership.user_id.in_(dto.mentioned_user_ids),
                        OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                    )
                )
            )
            .scalars()
            .all()
        )
        valid_mentions = [str(uid) for uid in members]

    note = InboxInternalNote(
        id=uuid.uuid4(),
        organization_id=org_id,
        conversation_id=conv.id,
        author_user_id=tenant_context.user.id,
        body=dto.body.strip(),
        mentioned_user_ids_json=valid_mentions,
        is_internal=True,
    )
    db.add(note)
    await db.flush()

    for m_uid in valid_mentions:
        uid = uuid.UUID(m_uid)
        if uid == tenant_context.user.id:
            continue
        await emit_publishing_notification(
            db,
            organization_id=org_id,
            business_id=conv.business_id,
            recipient_user_id=uid,
            notification_type=PublishingNotificationType.INBOX_MENTION.value,
            severity="INFO",
            title=f"{tenant_context.user.full_name} mentioned you in an internal note",
            message=note.body[:250],
            dedup_key=f"inbox_mention:{note.id}:{uid}",
            metadata={
                "conversation_id": str(conv.id),
                "note_id": str(note.id),
                "is_internal": True,
            },
        )

    _record_audit(
        db,
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        conversation_id=conv.id,
        actor_user_id=tenant_context.user.id,
        action="inbox:internal_note_added",
        resource_type="inbox_internal_note",
        resource_id=str(note.id),
        details={"mentioned_count": len(valid_mentions), "is_internal": True},
    )
    await db.commit()
    return InboxInternalNoteDTO(
        id=note.id,
        organization_id=note.organization_id,
        conversation_id=note.conversation_id,
        author_user_id=note.author_user_id,
        author_name=tenant_context.user.full_name,
        body=note.body,
        mentioned_user_ids_json=valid_mentions,
        is_internal=True,
        edited_at=note.edited_at,
        created_at=note.created_at,
    )


async def update_internal_note(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    note_id: uuid.UUID,
    dto: InboxInternalNoteUpdateDTO,
    tenant_context: TenantContext,
) -> InboxInternalNoteDTO:
    org_id = tenant_context.organization.id
    note = (
        await db.execute(
            select(InboxInternalNote).where(
                InboxInternalNote.id == note_id,
                InboxInternalNote.conversation_id == conversation_id,
                InboxInternalNote.organization_id == org_id,
                InboxInternalNote.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if note is None:
        raise ResourceNotFoundException("InboxInternalNote", str(note_id))
    if note.author_user_id != tenant_context.user.id and tenant_context.role not in (
        "OWNER",
        "ADMIN",
    ):
        raise PermissionDeniedException(Permission.INBOX_NOTES_MANAGE.value)
    note.body = dto.body.strip()
    note.edited_at = datetime.now(timezone.utc)
    await db.commit()
    return InboxInternalNoteDTO(
        id=note.id,
        organization_id=note.organization_id,
        conversation_id=note.conversation_id,
        author_user_id=note.author_user_id,
        author_name=tenant_context.user.full_name,
        body=note.body,
        mentioned_user_ids_json=note.mentioned_user_ids_json or [],
        is_internal=True,
        edited_at=note.edited_at,
        created_at=note.created_at,
    )


# ── Labels, Contacts, Saved Views, Saved Replies, SLA Policies & Analytics ───


async def create_label(
    db: AsyncSession, *, dto: InboxLabelCreateDTO, tenant_context: TenantContext
) -> InboxLabel:
    if not tenant_context.has_permission(Permission.INBOX_LABELS_MANAGE.value):
        raise PermissionDeniedException(Permission.INBOX_LABELS_MANAGE.value)
    org_id = tenant_context.organization.id
    slug = _slugify(dto.name)
    existing = (
        await db.execute(
            select(InboxLabel).where(InboxLabel.organization_id == org_id, InboxLabel.slug == slug)
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.is_deleted = False
        existing.name = dto.name.strip()
        existing.color_hex = dto.color_hex
        existing.description = dto.description
        await db.commit()
        return existing
    row = InboxLabel(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        name=dto.name.strip(),
        slug=slug,
        color_hex=dto.color_hex,
        description=dto.description,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_labels(db: AsyncSession, *, tenant_context: TenantContext) -> list[InboxLabel]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    return list(
        (
            await db.execute(
                select(InboxLabel)
                .where(
                    InboxLabel.organization_id == tenant_context.organization.id,
                    InboxLabel.is_deleted.is_(False),
                )
                .order_by(InboxLabel.name.asc())
            )
        )
        .scalars()
        .all()
    )


async def attach_label_to_conversation(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    label_id: uuid.UUID,
    tenant_context: TenantContext,
) -> InboxConversationDetailDTO:
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_LABELS_MANAGE.value,
    )
    lbl = (
        await db.execute(
            select(InboxLabel).where(
                InboxLabel.id == label_id,
                InboxLabel.organization_id == org_id,
                InboxLabel.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if lbl is None:
        raise ResourceNotFoundException("InboxLabel", str(label_id))
    existing = (
        await db.execute(
            select(InboxConversationLabel).where(
                InboxConversationLabel.conversation_id == conv.id,
                InboxConversationLabel.label_id == lbl.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            InboxConversationLabel(
                id=uuid.uuid4(),
                organization_id=org_id,
                conversation_id=conv.id,
                label_id=lbl.id,
                added_by_user_id=tenant_context.user.id,
            )
        )
        await db.commit()
    return await get_conversation_detail(db, conversation_id=conv.id, tenant_context=tenant_context)


async def detach_label_from_conversation(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    label_id: uuid.UUID,
    tenant_context: TenantContext,
) -> InboxConversationDetailDTO:
    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    await _authorize_conversation_access(
        db,
        conversation=conv,
        tenant_context=tenant_context,
        permission=Permission.INBOX_LABELS_MANAGE.value,
    )
    link = (
        await db.execute(
            select(InboxConversationLabel).where(
                InboxConversationLabel.conversation_id == conv.id,
                InboxConversationLabel.label_id == label_id,
                InboxConversationLabel.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if link is not None:
        await db.delete(link)
        await db.commit()
    return await get_conversation_detail(db, conversation_id=conv.id, tenant_context=tenant_context)


async def list_contacts(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    platform: str | None = None,
    lead_status: str | None = None,
    q: str | None = None,
) -> list[InboxContact]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    stmt = select(InboxContact).where(
        InboxContact.organization_id == tenant_context.organization.id,
        InboxContact.is_deleted.is_(False),
    )
    if platform:
        stmt = stmt.where(InboxContact.platform == platform.lower().strip())
    if lead_status:
        stmt = stmt.where(InboxContact.lead_status == lead_status.upper().strip())
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                InboxContact.display_name.ilike(pat),
                InboxContact.handle.ilike(pat),
                InboxContact.phone_e164.ilike(pat),
                InboxContact.email.ilike(pat),
            )
        )
    return list(
        (await db.execute(stmt.order_by(desc(InboxContact.last_interaction_at)).limit(100)))
        .scalars()
        .all()
    )


async def update_contact(
    db: AsyncSession,
    *,
    contact_id: uuid.UUID,
    dto: InboxContactUpdateDTO,
    tenant_context: TenantContext,
    operation_id: uuid.UUID | None = None,
) -> InboxContact:
    if not tenant_context.has_permission(Permission.INBOX_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.INBOX_CONTACTS_MANAGE.value)
    ct = (
        await db.execute(
            select(InboxContact).where(
                InboxContact.id == contact_id,
                InboxContact.organization_id == tenant_context.organization.id,
                InboxContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ct is None:
        raise ResourceNotFoundException("InboxContact", str(contact_id))
    if dto.display_name is not None:
        ct.display_name = dto.display_name.strip()
    if dto.email is not None:
        ct.email = dto.email.strip() or None
    if dto.phone_e164 is not None:
        ct.phone_e164 = dto.phone_e164.strip() or None
    if dto.lead_status is not None:
        ct.lead_status = dto.lead_status.upper().strip()
    if dto.lead_score is not None:
        ct.lead_score = dto.lead_score
    if dto.is_vip is not None:
        ct.is_vip = dto.is_vip
    _record_audit(
        db,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
        action="inbox:contact_updated",
        resource_type="inbox_contact",
        resource_id=str(ct.id),
    )
    if ct.business_id:
        from app.common.events import stage_business_event

        stage_business_event(
            db,
            organization_id=tenant_context.organization.id,
            business_id=ct.business_id,
            event_type="contact.updated",
            facts={
                "business_id": str(ct.business_id),
                "contact_id": str(ct.id),
                "lead_status": ct.lead_status,
                "lead_score": ct.lead_score,
                "is_vip": ct.is_vip,
            },
        )
    if operation_id is not None:
        from app.common.events import record_domain_effect

        record_domain_effect(
            db,
            organization_id=tenant_context.organization.id,
            business_id=ct.business_id,
            operation_id=operation_id,
            facts={"contact_id": str(ct.id), "lead_status": ct.lead_status},
        )
    await db.commit()
    await db.refresh(ct)
    return ct


async def link_contact_identity(
    db: AsyncSession,
    *,
    contact_id: uuid.UUID,
    dto: InboxContactLinkRequestDTO,
    tenant_context: TenantContext,
) -> InboxContact:
    """Explicit operator-confirmed cross-channel contact link (never auto-merged by name)."""
    if not tenant_context.has_permission(Permission.INBOX_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.INBOX_CONTACTS_MANAGE.value)
    org_id = tenant_context.organization.id
    if contact_id == dto.target_primary_contact_id:
        raise ValidationException("Cannot link a contact to itself.")
    ct = (
        await db.execute(
            select(InboxContact).where(
                InboxContact.id == contact_id,
                InboxContact.organization_id == org_id,
                InboxContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    target = (
        await db.execute(
            select(InboxContact).where(
                InboxContact.id == dto.target_primary_contact_id,
                InboxContact.organization_id == org_id,
                InboxContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ct is None or target is None:
        raise ResourceNotFoundException("InboxContact", str(contact_id))

    ct.linked_primary_contact_id = target.linked_primary_contact_id or target.id
    ct.verified_link_method = "MANUAL_OPERATOR"
    _record_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="inbox:contact_linked",
        resource_type="inbox_contact",
        resource_id=str(ct.id),
        details={"primary_contact_id": str(ct.linked_primary_contact_id), "reason": dto.reason},
    )
    await db.commit()
    await db.refresh(ct)
    return ct


async def list_saved_views(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[InboxSavedView]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    return list(
        (
            await db.execute(
                select(InboxSavedView)
                .where(
                    InboxSavedView.organization_id == tenant_context.organization.id,
                    InboxSavedView.is_deleted.is_(False),
                    or_(
                        InboxSavedView.is_shared.is_(True),
                        InboxSavedView.owner_user_id == tenant_context.user.id,
                    ),
                )
                .order_by(InboxSavedView.sort_order.asc(), InboxSavedView.name.asc())
            )
        )
        .scalars()
        .all()
    )


async def create_saved_view(
    db: AsyncSession, *, dto: InboxSavedViewCreateDTO, tenant_context: TenantContext
) -> InboxSavedView:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    row = InboxSavedView(
        id=uuid.uuid4(),
        organization_id=tenant_context.organization.id,
        owner_user_id=tenant_context.user.id,
        name=dto.name.strip(),
        description=dto.description,
        is_shared=dto.is_shared,
        filters_json=dict(dto.filters_json or {}),
        sort_order=dto.sort_order,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_saved_replies(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[InboxSavedReply]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    return list(
        (
            await db.execute(
                select(InboxSavedReply)
                .where(
                    InboxSavedReply.organization_id == tenant_context.organization.id,
                    InboxSavedReply.is_deleted.is_(False),
                )
                .order_by(desc(InboxSavedReply.usage_count), InboxSavedReply.title.asc())
            )
        )
        .scalars()
        .all()
    )


async def create_saved_reply(
    db: AsyncSession, *, dto: InboxSavedReplyCreateDTO, tenant_context: TenantContext
) -> InboxSavedReply:
    if not tenant_context.has_permission(Permission.INBOX_REPLY.value):
        raise PermissionDeniedException(Permission.INBOX_REPLY.value)
    row = InboxSavedReply(
        id=uuid.uuid4(),
        organization_id=tenant_context.organization.id,
        business_id=dto.business_id,
        created_by_user_id=tenant_context.user.id,
        title=dto.title.strip(),
        shortcut=dto.shortcut,
        category=dto.category.upper().strip(),
        body_template=dto.body_template,
        platforms_json=[p.lower().strip() for p in dto.platforms],
        is_shared=dto.is_shared,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def update_saved_reply(
    db: AsyncSession,
    *,
    reply_id: uuid.UUID,
    dto: InboxSavedReplyUpdateDTO,
    tenant_context: TenantContext,
) -> InboxSavedReply:
    if not tenant_context.has_permission(Permission.INBOX_REPLY.value):
        raise PermissionDeniedException(Permission.INBOX_REPLY.value)
    row = (
        await db.execute(
            select(InboxSavedReply).where(
                InboxSavedReply.id == reply_id,
                InboxSavedReply.organization_id == tenant_context.organization.id,
                InboxSavedReply.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("InboxSavedReply", str(reply_id))
    if dto.title is not None:
        row.title = dto.title.strip()
    if dto.shortcut is not None:
        row.shortcut = dto.shortcut.strip() or None
    if dto.category is not None:
        row.category = dto.category.upper().strip()
    if dto.body_template is not None:
        row.body_template = dto.body_template
    if dto.platforms is not None:
        row.platforms_json = [p.lower().strip() for p in dto.platforms]
    if dto.is_shared is not None:
        row.is_shared = dto.is_shared
    await db.commit()
    await db.refresh(row)
    return row


async def delete_saved_reply(
    db: AsyncSession,
    *,
    reply_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INBOX_REPLY.value):
        raise PermissionDeniedException(Permission.INBOX_REPLY.value)
    row = (
        await db.execute(
            select(InboxSavedReply).where(
                InboxSavedReply.id == reply_id,
                InboxSavedReply.organization_id == tenant_context.organization.id,
                InboxSavedReply.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("InboxSavedReply", str(reply_id))
    row.is_deleted = True
    await db.commit()
    return {"id": str(row.id), "deleted": True}


async def list_sla_policies(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[InboxSlaPolicy]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    return list(
        (
            await db.execute(
                select(InboxSlaPolicy)
                .where(
                    InboxSlaPolicy.organization_id == tenant_context.organization.id,
                    InboxSlaPolicy.is_deleted.is_(False),
                )
                .order_by(desc(InboxSlaPolicy.is_default), InboxSlaPolicy.name.asc())
            )
        )
        .scalars()
        .all()
    )


async def create_sla_policy(
    db: AsyncSession, *, dto: InboxSlaPolicyCreateDTO, tenant_context: TenantContext
) -> InboxSlaPolicy:
    if not tenant_context.has_permission(Permission.INBOX_SLA_MANAGE.value):
        raise PermissionDeniedException(Permission.INBOX_SLA_MANAGE.value)
    await _enforce_optional_inbox_entitlement(
        db, organization_id=tenant_context.organization.id, feature_key="inbox.sla.enabled"
    )
    if dto.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.INBOX_SLA_MANAGE.value,
            location_id=dto.location_id,
        )
    row = InboxSlaPolicy(
        id=uuid.uuid4(),
        organization_id=tenant_context.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        name=dto.name.strip(),
        description=dto.description,
        platform=dto.platform.lower().strip() if dto.platform else None,
        priority=dto.priority.upper().strip() if dto.priority else None,
        first_response_target_minutes=dto.first_response_target_minutes,
        resolution_target_minutes=dto.resolution_target_minutes,
        warning_threshold_percent=dto.warning_threshold_percent,
        respect_business_hours=dto.respect_business_hours,
        escalation_user_id=dto.escalation_user_id,
        escalation_team_id=dto.escalation_team_id,
        is_default=dto.is_default,
        is_active=dto.is_active,
    )
    db.add(row)
    _record_audit(
        db,
        organization_id=tenant_context.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        actor_user_id=tenant_context.user.id,
        action="inbox:sla_policy_created",
        resource_type="inbox_sla_policy",
        resource_id=str(row.id),
    )
    await db.commit()
    await db.refresh(row)
    return row


async def run_sla_scan_for_org(
    db: AsyncSession, *, tenant_context: TenantContext
) -> dict[str, int]:
    if not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)
    res = await scan_and_escalate_slas(db, organization_id=tenant_context.organization.id)
    await db.commit()
    return res


async def get_reputation_analytics(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> InboxReputationAnalyticsDTO:
    if not tenant_context.has_permission(
        Permission.REVIEWS_VIEW.value
    ) and not tenant_context.has_permission(Permission.INBOX_VIEW.value):
        raise PermissionDeniedException(Permission.INBOX_VIEW.value)

    org_id = tenant_context.organization.id
    all_org, allowed_biz, allowed_locs = await _accessible_scope_filters(
        db, tenant_context, permission=Permission.INBOX_VIEW.value
    )
    stmt = select(InboxConversation).where(
        InboxConversation.organization_id == org_id,
        InboxConversation.platform == InboxPlatform.GOOGLE_BUSINESS_PROFILE.value,
        InboxConversation.interaction_type == InboxInteractionType.REVIEW.value,
        InboxConversation.is_deleted.is_(False),
    )
    if not all_org:
        if allowed_biz:
            stmt = stmt.where(
                or_(
                    InboxConversation.business_id.is_(None),
                    InboxConversation.business_id.in_(allowed_biz),
                )
            )
        if allowed_locs:
            stmt = stmt.where(
                or_(
                    InboxConversation.location_id.is_(None),
                    InboxConversation.location_id.in_(allowed_locs),
                )
            )
    if business_id is not None:
        stmt = stmt.where(InboxConversation.business_id == business_id)

    rows = list((await db.execute(stmt)).scalars().all())
    total = len(rows)
    dist = {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
    rating_sum = 0
    rated_count = 0
    replied = 0
    loc_buckets: dict[str, dict[str, Any]] = {}

    for r in rows:
        if r.star_rating and 1 <= r.star_rating <= 5:
            dist[str(r.star_rating)] += 1
            rating_sum += r.star_rating
            rated_count += 1
        if r.has_owner_reply:
            replied += 1
        loc_key = str(r.external_location_ref or r.location_id or "unassigned")
        bucket = loc_buckets.setdefault(
            loc_key,
            {"location_ref": loc_key, "total": 0, "replied": 0, "rating_sum": 0},
        )
        bucket["total"] += 1
        if r.has_owner_reply:
            bucket["replied"] += 1
        if r.star_rating:
            bucket["rating_sum"] += r.star_rating

    by_loc = [
        {
            "location_ref": b["location_ref"],
            "total_reviews": b["total"],
            "replied_count": b["replied"],
            "average_rating": round(b["rating_sum"] / b["total"], 2) if b["total"] else 0.0,
        }
        for b in loc_buckets.values()
    ]
    return InboxReputationAnalyticsDTO(
        total_reviews=total,
        average_rating=round(rating_sum / rated_count, 2) if rated_count else 0.0,
        replied_count=replied,
        pending_reply_count=max(0, total - replied),
        response_rate_percent=round((replied / total) * 100.0, 1) if total else 0.0,
        rating_distribution=dist,
        by_location=by_loc,
    )


async def list_inbox_audit_logs(
    db: AsyncSession, *, tenant_context: TenantContext, limit: int = 100
) -> list[InboxAuditLog]:
    if not tenant_context.has_permission(
        Permission.INBOX_AUDIT_READ.value
    ) and not tenant_context.has_permission(Permission.AUDIT_READ.value):
        raise PermissionDeniedException(Permission.INBOX_AUDIT_READ.value)
    return list(
        (
            await db.execute(
                select(InboxAuditLog)
                .where(InboxAuditLog.organization_id == tenant_context.organization.id)
                .order_by(desc(InboxAuditLog.created_at))
                .limit(min(limit, 500))
            )
        )
        .scalars()
        .all()
    )


async def export_inbox_audit_csv(db: AsyncSession, *, tenant_context: TenantContext) -> str:
    logs = await list_inbox_audit_logs(db, tenant_context=tenant_context, limit=500)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["created_at", "action", "resource_type", "resource_id", "conversation_id", "severity"]
    )
    for row in logs:
        writer.writerow(
            [
                row.created_at.isoformat() if row.created_at else "",
                row.action,
                row.resource_type,
                row.resource_id,
                str(row.conversation_id or ""),
                row.severity,
            ]
        )
    return buf.getvalue()


async def handle_inbox_reply_approval_transition(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    inbox_item_id: uuid.UUID,
    approval_status: str,
    actor_user_id: uuid.UUID | None,
) -> None:
    """
    Propagates Prompt 29 approval lifecycle outcomes onto queued PENDING_APPROVAL inbox replies.
    When APPROVED, updates delivery status cleanly to QUEUED (ready for immediate release)
    or SENT upon authorized operator release; when rejected/cancelled, cancels delivery cleanly.
    """
    item = (
        await db.execute(
            select(InboxItem).where(
                InboxItem.id == inbox_item_id,
                InboxItem.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        return
    if approval_status == "APPROVED":
        if item.delivery_status == InboxDeliveryStatus.PENDING_APPROVAL.value:
            item.delivery_status = InboxDeliveryStatus.PENDING_SEND.value
            conv = (
                await db.execute(
                    select(InboxConversation).where(InboxConversation.id == item.conversation_id)
                )
            ).scalar_one_or_none()
            if (
                conv is not None
                and conv.status == InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value
            ):
                conv.status = InboxConversationStatus.IN_PROGRESS.value
        _record_audit(
            db,
            organization_id=organization_id,
            business_id=item.business_id,
            location_id=item.location_id,
            conversation_id=item.conversation_id,
            item_id=item.id,
            actor_user_id=actor_user_id,
            action="inbox:reply_approved",
            resource_type="inbox_item",
            resource_id=str(item.id),
        )
    elif approval_status in {"DRAFT", "REJECTED", "CANCELLED"}:
        if item.delivery_status == InboxDeliveryStatus.PENDING_APPROVAL.value:
            item.delivery_status = InboxDeliveryStatus.FAILED.value
            item.failure_code = f"APPROVAL_{approval_status}"
            item.failure_reason = f"Reply was not approved ({approval_status})."
    await db.flush()


async def get_admin_inbox_summary(db: AsyncSession) -> dict[str, Any]:
    """Aggregated inbox volume & SLA breach metrics for Platform Control Center."""
    conv_rows = (
        await db.execute(
            select(InboxConversation.status, func.count(InboxConversation.id))
            .where(InboxConversation.is_deleted.is_(False))
            .group_by(InboxConversation.status)
        )
    ).all()
    by_status = {str(st): int(cnt) for st, cnt in conv_rows}
    breached = int(
        (
            await db.execute(
                select(func.count(InboxConversation.id)).where(
                    InboxConversation.is_deleted.is_(False),
                    or_(
                        InboxConversation.sla_status == InboxSlaStatus.BREACHED.value,
                        InboxConversation.sla_breached_at.is_not(None),
                    ),
                    InboxConversation.status != InboxConversationStatus.RESOLVED.value,
                )
            )
        ).scalar()
        or 0
    )
    return {
        "total_conversations": sum(by_status.values()),
        "open_conversations": by_status.get(InboxConversationStatus.OPEN.value, 0)
        + by_status.get(InboxConversationStatus.IN_PROGRESS.value, 0),
        "sla_breached_open": breached,
    }


async def get_org_inbox_dashboard_metrics(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    """Organization-scoped unread, open, SLA-risk, and priority conversations for Dashboard."""
    open_cnt = int(
        (
            await db.execute(
                select(func.count(InboxConversation.id)).where(
                    InboxConversation.organization_id == organization_id,
                    InboxConversation.is_deleted.is_(False),
                    InboxConversation.status.in_(
                        [
                            InboxConversationStatus.OPEN.value,
                            InboxConversationStatus.IN_PROGRESS.value,
                            InboxConversationStatus.WAITING_FOR_INTERNAL_TEAM.value,
                        ]
                    ),
                )
            )
        ).scalar()
        or 0
    )
    unread_cnt = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(InboxConversation.unread_count), 0)).where(
                    InboxConversation.organization_id == organization_id,
                    InboxConversation.is_deleted.is_(False),
                )
            )
        ).scalar()
        or 0
    )
    sla_breached_cnt = int(
        (
            await db.execute(
                select(func.count(InboxConversation.id)).where(
                    InboxConversation.organization_id == organization_id,
                    InboxConversation.is_deleted.is_(False),
                    or_(
                        InboxConversation.sla_status == InboxSlaStatus.BREACHED.value,
                        InboxConversation.sla_breached_at.is_not(None),
                    ),
                    InboxConversation.status != InboxConversationStatus.RESOLVED.value,
                )
            )
        ).scalar()
        or 0
    )
    urgent_rows = list(
        (
            await db.execute(
                select(InboxConversation)
                .where(
                    InboxConversation.organization_id == organization_id,
                    InboxConversation.is_deleted.is_(False),
                    InboxConversation.status != InboxConversationStatus.RESOLVED.value,
                )
                .order_by(
                    desc(
                        case(
                            (InboxConversation.sla_status == InboxSlaStatus.BREACHED.value, 1),
                            else_=0,
                        )
                    ),
                    desc(InboxConversation.last_activity_at),
                )
                .limit(5)
            )
        )
        .scalars()
        .all()
    )
    return {
        "open_conversations": open_cnt,
        "unread_messages": unread_cnt,
        "sla_breached": sla_breached_cnt,
        "urgent_items": [
            {
                "id": str(c.id),
                "platform": c.platform,
                "interaction_type": c.interaction_type,
                "subject": c.subject_title or c.last_message_preview or c.platform,
                "priority": c.priority,
                "sla_breached": bool(
                    c.sla_status == InboxSlaStatus.BREACHED.value or c.sla_breached_at is not None
                ),
                "unread_count": c.unread_count,
                "status": c.status,
            }
            for c in urgent_rows
        ],
    }


async def update_automation_contact(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    contact_id: uuid.UUID,
    lead_status: str,
    operation_id: uuid.UUID,
) -> InboxContact:
    """Use the contact service after enforcing the workflow's specific business scope."""
    from app.modules.business.services import authorize_business_access

    await authorize_business_access(
        db, tenant_context, business_id, Permission.INBOX_CONTACTS_MANAGE.value
    )
    contact = (
        await db.execute(
            select(InboxContact).where(
                InboxContact.id == contact_id,
                InboxContact.organization_id == tenant_context.organization.id,
                InboxContact.business_id == business_id,
                InboxContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if contact is None:
        raise ResourceNotFoundException("Contact")
    from app.common.events import domain_effect_recorded, record_domain_effect

    if await domain_effect_recorded(
        db, organization_id=tenant_context.organization.id, operation_id=operation_id
    ):
        return contact
    if contact.lead_status == lead_status:
        record_domain_effect(
            db,
            organization_id=tenant_context.organization.id,
            business_id=business_id,
            operation_id=operation_id,
            facts={"contact_id": str(contact.id), "lead_status": contact.lead_status},
        )
        await db.flush()
        return contact
    return await update_contact(
        db,
        tenant_context=tenant_context,
        contact_id=contact_id,
        dto=InboxContactUpdateDTO(lead_status=lead_status),
        operation_id=operation_id,
    )
