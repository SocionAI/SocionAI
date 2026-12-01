"""
Unified Social Inbox Normalization & Projection Pipeline.
Normalizes GBP Reviews, Meta Comments & Messages, LinkedIn Comments, X Mentions,
YouTube Comments, and WhatsApp Messages idempotently without duplicating underlying
provider tables or out-of-order regressions.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inbox.models import (
    InboxAuditLog,
    InboxContact,
    InboxConversation,
    InboxConversationStatus,
    InboxDeliveryStatus,
    InboxDirection,
    InboxIntent,
    InboxInteractionType,
    InboxItem,
    InboxItemType,
    InboxLeadStatus,
    InboxPlatform,
    InboxPriority,
    InboxSentiment,
    InboxSyncStatus,
)
from app.modules.inbox.sla import apply_sla_on_inbound, update_sla_on_outbound_reply
from app.modules.integrations.gbp.models import (
    GoogleBusinessLocation,
    GoogleBusinessLocationMapping,
    GoogleBusinessReview,
)
from app.modules.integrations.linkedin.models import (
    LinkedInBusinessMapping,
    LinkedInComment,
    LinkedInCommentModerationStatus,
)
from app.modules.integrations.meta.models import (
    MetaBusinessMapping,
    MetaFacebookPage,
    MetaInstagramAccount,
    MetaSocialComment,
    MetaTargetPlatform,
)
from app.modules.integrations.services import redact_sensitive_fields
from app.modules.integrations.whatsapp.models import (
    WhatsAppContact,
    WhatsAppConversation,
    WhatsAppMessage,
    WhatsAppPhoneNumber,
)
from app.modules.integrations.x.models import (
    XBusinessMapping,
    XMentionAndReply,
    XMentionItemType,
)
from app.modules.integrations.youtube.models import YouTubeChannel, YouTubeComment
from app.modules.publishing.models import PublishingNotificationType
from app.modules.publishing.notifications import emit_publishing_notification

HIGH_URGENCY_KEYWORDS = ("urgent", "refund", "broken", "fraud", "scam", "lawsuit", "complaint")
LEAD_KEYWORDS = ("price", "pricing", "quote", "book", "appointment", "cost", "demo", "buy", "hire")


def _ensure_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def infer_initial_signals(
    *,
    text_body: str,
    interaction_type: str,
    star_rating: int | None = None,
) -> tuple[str, str, str, bool]:
    """Deterministic lightweight baseline classification (priority, sentiment, intent, lead_hint)."""
    lowered = (text_body or "").lower()
    is_lead = any(k in lowered for k in LEAD_KEYWORDS)
    is_urgent = any(k in lowered for k in HIGH_URGENCY_KEYWORDS)

    if star_rating is not None:
        sentiment = (
            InboxSentiment.NEGATIVE.value
            if star_rating <= 2
            else (
                InboxSentiment.NEUTRAL.value if star_rating == 3 else InboxSentiment.POSITIVE.value
            )
        )
        priority = InboxPriority.HIGH.value if star_rating <= 2 else InboxPriority.NORMAL.value
        intent = InboxIntent.COMPLAINT.value if star_rating <= 2 else InboxIntent.REVIEW.value
        return priority, sentiment, intent, is_lead

    if is_urgent:
        return (
            InboxPriority.HIGH.value,
            InboxSentiment.NEGATIVE.value,
            InboxIntent.COMPLAINT.value,
            is_lead,
        )
    if is_lead:
        return (
            InboxPriority.NORMAL.value,
            InboxSentiment.POSITIVE.value,
            InboxIntent.LEAD.value,
            True,
        )
    if "?" in text_body or interaction_type == InboxInteractionType.DIRECT_MESSAGE.value:
        return (
            InboxPriority.NORMAL.value,
            InboxSentiment.NEUTRAL.value,
            InboxIntent.ENQUIRY.value,
            False,
        )
    return InboxPriority.NORMAL.value, InboxSentiment.NEUTRAL.value, InboxIntent.OTHER.value, False


async def upsert_inbox_contact(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    platform: str,
    external_user_id: str,
    display_name: str,
    handle: str | None = None,
    phone_e164: str | None = None,
    profile_url: str | None = None,
    avatar_url: str | None = None,
    whatsapp_contact_id: uuid.UUID | None = None,
    occurred_at: datetime | None = None,
) -> InboxContact:
    ext_uid = str(external_user_id or "").strip() or f"anon_{uuid.uuid4().hex[:12]}"
    contact = (
        await db.execute(
            select(InboxContact).where(
                InboxContact.organization_id == organization_id,
                InboxContact.platform == platform,
                InboxContact.external_user_id == ext_uid[:255],
            )
        )
    ).scalar_one_or_none()
    now_dt = _ensure_utc(occurred_at)
    if contact is None:
        # Conservative automatic identity match strictly on verified E.164 phone number only
        verified_primary_id: uuid.UUID | None = None
        verified_method: str | None = None
        if phone_e164:
            match = (
                (
                    await db.execute(
                        select(InboxContact)
                        .where(
                            InboxContact.organization_id == organization_id,
                            InboxContact.phone_e164 == phone_e164[:32],
                            InboxContact.is_deleted.is_(False),
                        )
                        .order_by(InboxContact.created_at.asc())
                    )
                )
                .scalars()
                .first()
            )
            if match is not None:
                verified_primary_id = match.linked_primary_contact_id or match.id
                verified_method = "VERIFIED_PHONE_E164"

        contact = InboxContact(
            id=uuid.uuid4(),
            organization_id=organization_id,
            business_id=business_id,
            platform=platform,
            external_user_id=ext_uid[:255],
            whatsapp_contact_id=whatsapp_contact_id,
            linked_primary_contact_id=verified_primary_id,
            verified_link_method=verified_method,
            display_name=(display_name or handle or ext_uid)[:255],
            handle=handle[:255] if handle else None,
            phone_e164=phone_e164[:32] if phone_e164 else None,
            profile_url=profile_url[:1024] if profile_url else None,
            avatar_url=avatar_url[:1024] if avatar_url else None,
            interaction_count=0,
            last_interaction_at=now_dt,
        )
        db.add(contact)
        await db.flush()
        if business_id:
            from app.common.events import stage_business_event

            stage_business_event(
                db,
                organization_id=organization_id,
                business_id=business_id,
                event_type="contact.created",
                facts={
                    "business_id": str(business_id),
                    "contact_id": str(contact.id),
                    "platform": platform,
                },
            )

    else:
        if display_name and (not contact.display_name or contact.display_name == ext_uid):
            contact.display_name = display_name[:255]
        if handle and not contact.handle:
            contact.handle = handle[:255]
        if whatsapp_contact_id and not contact.whatsapp_contact_id:
            contact.whatsapp_contact_id = whatsapp_contact_id
        if business_id and not contact.business_id:
            contact.business_id = business_id
        if contact.last_interaction_at is None or now_dt > _ensure_utc(contact.last_interaction_at):
            contact.last_interaction_at = now_dt
    return contact


async def upsert_normalized_interaction(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    connection_id: uuid.UUID | None,
    platform: str,
    interaction_type: str,
    item_type: str,
    external_conversation_id: str,
    external_interaction_id: str,
    direction: str,
    body_text: str,
    occurred_at: datetime | None,
    customer_external_id: str,
    customer_display_name: str,
    customer_handle: str | None = None,
    customer_phone_e164: str | None = None,
    customer_profile_url: str | None = None,
    customer_avatar_url: str | None = None,
    whatsapp_contact_id: uuid.UUID | None = None,
    whatsapp_conversation_id: uuid.UUID | None = None,
    external_account_id: str | None = None,
    external_post_id: str | None = None,
    external_post_url: str | None = None,
    external_location_ref: str | None = None,
    parent_external_id: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    delivery_status: str | None = None,
    is_hidden: bool = False,
    is_liked: bool | None = None,
    is_reposted: bool | None = None,
    star_rating: int | None = None,
    messaging_window_expires_at: datetime | None = None,
    subject_title: str | None = None,
    provider_metadata: dict[str, Any] | None = None,
    raw_payload: dict[str, Any] | None = None,
    external_source_table: str | None = None,
    external_source_id: uuid.UUID | None = None,
    sender_user_id: uuid.UUID | None = None,
) -> tuple[InboxConversation, InboxItem]:
    """
    Idempotently normalizes a single external interaction into `inbox_conversations` & `inbox_items`.
    Guarded against duplicate webhooks and out-of-order timestamps.
    """
    occ = _ensure_utc(occurred_at)
    ext_conv_id = str(external_conversation_id)[:255]
    ext_item_id = str(external_interaction_id)[:255]

    contact = await upsert_inbox_contact(
        db,
        organization_id=organization_id,
        business_id=business_id,
        platform=platform,
        external_user_id=customer_external_id,
        display_name=customer_display_name,
        handle=customer_handle,
        phone_e164=customer_phone_e164,
        profile_url=customer_profile_url,
        avatar_url=customer_avatar_url,
        whatsapp_contact_id=whatsapp_contact_id,
        occurred_at=occ,
    )

    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.organization_id == organization_id,
                InboxConversation.platform == platform,
                InboxConversation.external_conversation_id == ext_conv_id,
            )
        )
    ).scalar_one_or_none()

    priority, sentiment, intent, is_lead = infer_initial_signals(
        text_body=body_text,
        interaction_type=interaction_type,
        star_rating=star_rating,
    )

    conv_created = False
    if conv is None:
        conv_created = True
        conv = InboxConversation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            business_id=business_id,
            location_id=location_id,
            connection_id=connection_id,
            platform=platform,
            interaction_type=interaction_type,
            external_conversation_id=ext_conv_id,
            external_account_id=external_account_id,
            external_post_id=external_post_id,
            external_post_url=external_post_url,
            external_location_ref=external_location_ref,
            whatsapp_conversation_id=whatsapp_conversation_id,
            primary_contact_id=contact.id,
            status=(
                InboxConversationStatus.NEW.value
                if direction == InboxDirection.INBOUND.value
                else InboxConversationStatus.OPEN.value
            ),
            priority=priority,
            sentiment=sentiment,
            intent=intent,
            is_potential_lead=is_lead,
            lead_status=InboxLeadStatus.POTENTIAL_LEAD.value
            if is_lead
            else InboxLeadStatus.NONE.value,
            unread_count=0,
            item_count=0,
            last_activity_at=occ,
            star_rating=star_rating,
            messaging_window_expires_at=messaging_window_expires_at,
            sync_status=InboxSyncStatus.SYNCED.value,
            subject_title=(subject_title or customer_display_name or ext_conv_id)[:300],
            provider_metadata_json=dict(provider_metadata or {}),
        )
        db.add(conv)
        await db.flush()
    else:
        if business_id and not conv.business_id:
            conv.business_id = business_id
        if location_id and not conv.location_id:
            conv.location_id = location_id
        if connection_id and not conv.connection_id:
            conv.connection_id = connection_id
        if star_rating is not None:
            conv.star_rating = star_rating
        if messaging_window_expires_at is not None and (
            conv.messaging_window_expires_at is None
            or _ensure_utc(messaging_window_expires_at)
            > _ensure_utc(conv.messaging_window_expires_at)
        ):
            conv.messaging_window_expires_at = _ensure_utc(messaging_window_expires_at)
        if is_lead and conv.lead_status == InboxLeadStatus.NONE.value:
            conv.is_potential_lead = True
            conv.lead_status = InboxLeadStatus.POTENTIAL_LEAD.value
        if provider_metadata:
            merged = dict(conv.provider_metadata_json or {})
            merged.update(provider_metadata)
            conv.provider_metadata_json = merged

    existing_item = (
        await db.execute(
            select(InboxItem).where(
                InboxItem.organization_id == organization_id,
                InboxItem.platform == platform,
                InboxItem.external_interaction_id == ext_item_id,
            )
        )
    ).scalar_one_or_none()

    resolved_deliv = delivery_status or (
        InboxDeliveryStatus.RECEIVED.value
        if direction == InboxDirection.INBOUND.value
        else InboxDeliveryStatus.SENT.value
    )
    safe_raw = redact_sensitive_fields(raw_payload or {})

    if existing_item is not None:
        existing_item.body_text = body_text or existing_item.body_text
        existing_item.is_hidden = is_hidden
        if is_liked is not None:
            existing_item.is_liked = is_liked
        if is_reposted is not None:
            existing_item.is_reposted = is_reposted
        if delivery_status is not None:
            existing_item.delivery_status = delivery_status
        if safe_raw:
            existing_item.raw_payload_json = safe_raw
        await db.flush()
        return conv, existing_item

    item = InboxItem(
        id=uuid.uuid4(),
        organization_id=organization_id,
        conversation_id=conv.id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        connection_id=conv.connection_id,
        platform=platform,
        external_interaction_id=ext_item_id,
        parent_external_id=parent_external_id,
        contact_id=contact.id if direction == InboxDirection.INBOUND.value else None,
        sender_user_id=sender_user_id,
        sender_name=customer_display_name[:255] if customer_display_name else None,
        direction=direction,
        item_type=item_type,
        body_text=body_text or "",
        attachments_json=list(attachments or []),
        occurred_at=occ,
        delivery_status=resolved_deliv,
        is_hidden=is_hidden,
        is_liked=is_liked,
        is_reposted=is_reposted,
        sync_status=InboxSyncStatus.SYNCED.value,
        external_source_table=external_source_table,
        external_source_id=external_source_id,
        raw_payload_json=safe_raw,
    )
    db.add(item)

    # Monotonic thread updates (out-of-order older messages never clobber latest preview)
    conv.item_count = (conv.item_count or 0) + 1
    contact.interaction_count = (contact.interaction_count or 0) + 1
    if occ >= _ensure_utc(conv.last_activity_at):
        conv.last_activity_at = occ
        conv.last_message_preview = (body_text or f"[{item_type}]")[:500]

    if direction == InboxDirection.INBOUND.value:
        if conv.first_inbound_at is None or occ < _ensure_utc(conv.first_inbound_at):
            conv.first_inbound_at = occ
        if conv.last_inbound_at is None or occ >= _ensure_utc(conv.last_inbound_at):
            conv.last_inbound_at = occ
        conv.unread_count = (conv.unread_count or 0) + 1
        if conv.status in {
            InboxConversationStatus.RESOLVED.value,
            InboxConversationStatus.CLOSED.value,
            InboxConversationStatus.WAITING_FOR_CUSTOMER.value,
        }:
            conv.status = InboxConversationStatus.OPEN.value
        await apply_sla_on_inbound(db, conversation=conv, inbound_at=occ)
        if conv.priority == InboxPriority.HIGH.value or conv.priority == InboxPriority.URGENT.value:
            await emit_publishing_notification(
                db,
                organization_id=organization_id,
                business_id=conv.business_id,
                recipient_user_id=conv.assigned_user_id,
                notification_type=PublishingNotificationType.INBOX_HIGH_PRIORITY.value,
                severity="WARNING",
                title=f"High-priority {platform.upper()} interaction",
                message=(body_text or f"New {interaction_type.lower()} requires attention")[:250],
                dedup_key=f"inbox_high_prio:{item.id}",
                metadata={"conversation_id": str(conv.id), "platform": platform},
            )
    elif direction == InboxDirection.OUTBOUND.value:
        if conv.last_outbound_at is None or occ >= _ensure_utc(conv.last_outbound_at):
            conv.last_outbound_at = occ
        if item_type == InboxItemType.REVIEW_REPLY.value:
            conv.has_owner_reply = True
        update_sla_on_outbound_reply(conv, replied_at=occ)

    await db.flush()

    if conv_created:
        db.add(
            InboxAuditLog(
                id=uuid.uuid4(),
                organization_id=organization_id,
                business_id=conv.business_id,
                location_id=conv.location_id,
                conversation_id=conv.id,
                item_id=item.id,
                action="inbox:conversation_ingested",
                resource_type="inbox_conversation",
                resource_id=str(conv.id),
                severity="INFO",
                details_json={
                    "platform": platform,
                    "interaction_type": interaction_type,
                    "external_conversation_id": ext_conv_id,
                },
            )
        )
        await db.flush()
    if direction == InboxDirection.INBOUND.value and conv.business_id:
        from app.common.events import stage_business_event

        facts = {
            "business_id": str(conv.business_id),
            "conversation_id": str(conv.id),
            "contact_id": str(contact.id),
            "record_id": str(item.id),
            "platform": platform,
            "message_type": item_type,
            "lead_status": conv.lead_status,
            "occurred_at": occ.isoformat(),
        }
        if conv.location_id:
            facts["location_id"] = str(conv.location_id)
        if star_rating is not None:
            facts["rating"] = star_rating
        stage_business_event(
            db,
            organization_id=organization_id,
            business_id=conv.business_id,
            event_type="inbox.message_received",
            facts=facts,
        )
        if star_rating is not None:
            stage_business_event(
                db,
                organization_id=organization_id,
                business_id=conv.business_id,
                event_type="review.received",
                facts=facts,
            )
        elif "COMMENT" in interaction_type.upper():
            stage_business_event(
                db,
                organization_id=organization_id,
                business_id=conv.business_id,
                event_type="inbox.comment_received",
                facts=facts,
            )
        if conv_created and is_lead:
            stage_business_event(
                db,
                organization_id=organization_id,
                business_id=conv.business_id,
                event_type="lead.created",
                facts=facts,
            )
    return conv, item


# ── Per-Provider Channel Table Projection Adapters ────────────────────────────


async def project_gbp_review(
    db: AsyncSession,
    *,
    review: GoogleBusinessReview,
    location: GoogleBusinessLocation | None = None,
) -> InboxConversation:
    loc = (
        location
        or (
            await db.execute(
                select(GoogleBusinessLocation).where(
                    GoogleBusinessLocation.id == review.gbp_location_id
                )
            )
        ).scalar_one_or_none()
    )
    mapping = (
        (
            await db.execute(
                select(GoogleBusinessLocationMapping).where(
                    GoogleBusinessLocationMapping.gbp_location_id == review.gbp_location_id,
                    GoogleBusinessLocationMapping.organization_id == review.organization_id,
                )
            )
        )
        .scalars()
        .first()
    )
    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=review.organization_id,
        business_id=mapping.business_id if mapping else None,
        location_id=mapping.location_id if mapping else None,
        connection_id=loc.connection_id if loc else None,
        platform=InboxPlatform.GOOGLE_BUSINESS_PROFILE.value,
        interaction_type=InboxInteractionType.REVIEW.value,
        item_type=InboxItemType.REVIEW.value,
        external_conversation_id=review.google_review_name or review.review_id,
        external_interaction_id=f"gbp_rev_{review.review_id}",
        direction=InboxDirection.INBOUND.value,
        body_text=review.comment or f"{review.numeric_rating}★ rating (no text)",
        occurred_at=review.review_created_at or review.created_at,
        customer_external_id=f"gbp_reviewer_{review.review_id}",
        customer_display_name=review.reviewer_display_name or "Google Reviewer",
        customer_avatar_url=review.reviewer_profile_photo_url,
        external_account_id=loc.google_location_name if loc else None,
        external_location_ref=loc.google_v4_location_path or loc.google_location_name
        if loc
        else None,
        star_rating=review.numeric_rating,
        subject_title=f"{review.numeric_rating}★ Review — {loc.title if loc else 'GBP Location'}",
        provider_metadata={
            "gbp_review_db_id": str(review.id),
            "gbp_location_db_id": str(review.gbp_location_id),
            "star_rating_enum": review.star_rating,
            "is_verified": bool(loc.is_verified and not loc.is_suspended) if loc else True,
        },
        raw_payload=review.raw_payload,
        external_source_table="google_business_reviews",
        external_source_id=review.id,
    )
    if review.has_reply and review.reply_comment:
        conv.has_owner_reply = True
        await upsert_normalized_interaction(
            db,
            organization_id=review.organization_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=InboxPlatform.GOOGLE_BUSINESS_PROFILE.value,
            interaction_type=InboxInteractionType.REVIEW.value,
            item_type=InboxItemType.REVIEW_REPLY.value,
            external_conversation_id=conv.external_conversation_id,
            external_interaction_id=f"gbp_reply_{review.review_id}",
            direction=InboxDirection.OUTBOUND.value,
            body_text=review.reply_comment,
            occurred_at=review.reply_updated_at or review.updated_at,
            customer_external_id=f"gbp_reviewer_{review.review_id}",
            customer_display_name="Owner Reply",
            parent_external_id=f"gbp_rev_{review.review_id}",
            delivery_status=InboxDeliveryStatus.SENT.value,
            external_source_table="google_business_reviews",
            external_source_id=review.id,
            sender_user_id=review.reply_author_user_id,
        )
    return conv


async def project_meta_comment(
    db: AsyncSession,
    *,
    comment: MetaSocialComment,
) -> InboxConversation:
    is_ig = comment.platform == MetaTargetPlatform.INSTAGRAM.value
    plat = InboxPlatform.INSTAGRAM.value if is_ig else InboxPlatform.FACEBOOK.value
    conn_id: uuid.UUID | None = None
    biz_id: uuid.UUID | None = None
    loc_id: uuid.UUID | None = None
    ext_acc_id: str | None = None

    if not is_ig and comment.facebook_page_db_id is not None:
        page = (
            await db.execute(
                select(MetaFacebookPage).where(MetaFacebookPage.id == comment.facebook_page_db_id)
            )
        ).scalar_one_or_none()
        if page is not None:
            conn_id = page.connection_id
            ext_acc_id = page.page_id
        mapping = (
            (
                await db.execute(
                    select(MetaBusinessMapping).where(
                        MetaBusinessMapping.facebook_page_db_id == comment.facebook_page_db_id,
                        MetaBusinessMapping.organization_id == comment.organization_id,
                    )
                )
            )
            .scalars()
            .first()
        )
        if mapping is not None:
            biz_id = mapping.business_id
            loc_id = mapping.location_id
    elif is_ig and comment.instagram_account_db_id is not None:
        ig = (
            await db.execute(
                select(MetaInstagramAccount).where(
                    MetaInstagramAccount.id == comment.instagram_account_db_id
                )
            )
        ).scalar_one_or_none()
        if ig is not None:
            conn_id = ig.connection_id
            ext_acc_id = ig.ig_user_id
        mapping = (
            (
                await db.execute(
                    select(MetaBusinessMapping).where(
                        MetaBusinessMapping.instagram_account_db_id
                        == comment.instagram_account_db_id,
                        MetaBusinessMapping.organization_id == comment.organization_id,
                    )
                )
            )
            .scalars()
            .first()
        )
        if mapping is not None:
            biz_id = mapping.business_id
            loc_id = mapping.location_id

    conv_key = f"{comment.external_post_id or 'post'}:{comment.external_comment_id}"
    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=comment.organization_id,
        business_id=biz_id,
        location_id=loc_id,
        connection_id=conn_id,
        platform=plat,
        interaction_type=InboxInteractionType.COMMENT.value,
        item_type=InboxItemType.COMMENT.value,
        external_conversation_id=conv_key,
        external_interaction_id=f"{plat}_cmt_{comment.external_comment_id}",
        direction=InboxDirection.INBOUND.value,
        body_text=comment.message,
        occurred_at=comment.commented_at or comment.created_at,
        customer_external_id=str(
            comment.author_id or comment.author_username or comment.external_comment_id
        ),
        customer_display_name=comment.author_name or comment.author_username or "Meta User",
        customer_handle=comment.author_username,
        external_account_id=ext_acc_id,
        external_post_id=comment.external_post_id,
        is_hidden=comment.is_hidden,
        delivery_status=(
            InboxDeliveryStatus.DELETED.value
            if comment.is_deleted_remote
            else (
                InboxDeliveryStatus.HIDDEN.value
                if comment.is_hidden
                else InboxDeliveryStatus.RECEIVED.value
            )
        ),
        subject_title=f"{'Instagram' if is_ig else 'Facebook'} Comment on Post {comment.external_post_id or ''}".strip(),
        provider_metadata={
            "meta_comment_db_id": str(comment.id),
            "meta_platform": comment.platform,
            "facebook_page_db_id": str(comment.facebook_page_db_id)
            if comment.facebook_page_db_id
            else None,
            "instagram_account_db_id": str(comment.instagram_account_db_id)
            if comment.instagram_account_db_id
            else None,
        },
        raw_payload=comment.raw_payload,
        external_source_table="meta_social_comments",
        external_source_id=comment.id,
    )
    if comment.replied_message and comment.external_reply_id:
        await upsert_normalized_interaction(
            db,
            organization_id=comment.organization_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=plat,
            interaction_type=InboxInteractionType.COMMENT.value,
            item_type=InboxItemType.COMMENT_REPLY.value,
            external_conversation_id=conv.external_conversation_id,
            external_interaction_id=f"{plat}_cmt_rep_{comment.external_reply_id}",
            direction=InboxDirection.OUTBOUND.value,
            body_text=comment.replied_message,
            occurred_at=comment.replied_at or comment.updated_at,
            customer_external_id=str(comment.author_id or comment.external_comment_id),
            customer_display_name="Page Reply",
            parent_external_id=comment.external_comment_id,
            delivery_status=InboxDeliveryStatus.SENT.value,
            external_source_table="meta_social_comments",
            external_source_id=comment.id,
            sender_user_id=comment.replied_by_user_id,
        )
    return conv


async def project_meta_dm_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    platform: str,
    connection_id: uuid.UUID | None,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    sender_object_id: str,
    external_conversation_id: str,
    external_message_id: str,
    customer_external_id: str,
    customer_display_name: str,
    customer_handle: str | None,
    message_text: str,
    occurred_at: datetime | None,
    attachments: list[dict[str, Any]] | None = None,
    raw_payload: dict[str, Any] | None = None,
) -> tuple[InboxConversation, InboxItem]:
    occ = _ensure_utc(occurred_at)
    window_exp = occ + timedelta(hours=24)
    return await upsert_normalized_interaction(
        db,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        connection_id=connection_id,
        platform=platform,
        interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
        item_type=InboxItemType.DIRECT_MESSAGE.value,
        external_conversation_id=external_conversation_id,
        external_interaction_id=external_message_id,
        direction=InboxDirection.INBOUND.value,
        body_text=message_text,
        occurred_at=occ,
        customer_external_id=customer_external_id,
        customer_display_name=customer_display_name,
        customer_handle=customer_handle,
        external_account_id=sender_object_id,
        attachments=attachments,
        messaging_window_expires_at=window_exp,
        subject_title=f"{'Instagram' if platform == InboxPlatform.INSTAGRAM.value else 'Facebook'} DM — {customer_display_name}",
        provider_metadata={
            "sender_object_id": sender_object_id,
            "recipient_id": customer_external_id,
        },
        raw_payload=raw_payload,
    )


async def project_linkedin_comment(
    db: AsyncSession,
    *,
    comment: LinkedInComment,
) -> InboxConversation:
    mapping = (
        (
            await db.execute(
                select(LinkedInBusinessMapping).where(
                    LinkedInBusinessMapping.linkedin_organization_db_id
                    == comment.linkedin_organization_db_id,
                    LinkedInBusinessMapping.organization_id == comment.organization_id,
                )
            )
        )
        .scalars()
        .first()
    )
    conv_key = f"{comment.target_post_urn}:{comment.external_comment_urn}"
    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=comment.organization_id,
        business_id=mapping.business_id if mapping else None,
        location_id=mapping.location_id if mapping else None,
        connection_id=None,
        platform=InboxPlatform.LINKEDIN.value,
        interaction_type=InboxInteractionType.COMMENT.value,
        item_type=InboxItemType.COMMENT.value,
        external_conversation_id=conv_key,
        external_interaction_id=f"li_cmt_{comment.external_comment_urn}",
        direction=InboxDirection.INBOUND.value,
        body_text=comment.message_text,
        occurred_at=comment.comment_created_at or comment.created_at,
        customer_external_id=comment.actor_urn or comment.external_comment_urn,
        customer_display_name=comment.author_name or comment.actor_urn or "LinkedIn Member",
        external_post_id=comment.target_post_urn,
        parent_external_id=comment.parent_comment_urn,
        delivery_status=(
            InboxDeliveryStatus.DELETED.value
            if comment.moderation_status == LinkedInCommentModerationStatus.DELETED.value
            else InboxDeliveryStatus.RECEIVED.value
        ),
        subject_title=f"LinkedIn Comment — {comment.author_name or comment.target_post_urn}",
        provider_metadata={
            "linkedin_comment_db_id": str(comment.id),
            "target_post_urn": comment.target_post_urn,
        },
        raw_payload=comment.raw_payload,
        external_source_table="linkedin_comments",
        external_source_id=comment.id,
    )
    if comment.replied_text:
        await upsert_normalized_interaction(
            db,
            organization_id=comment.organization_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=InboxPlatform.LINKEDIN.value,
            interaction_type=InboxInteractionType.COMMENT.value,
            item_type=InboxItemType.COMMENT_REPLY.value,
            external_conversation_id=conv.external_conversation_id,
            external_interaction_id=f"li_rep_{comment.id}",
            direction=InboxDirection.OUTBOUND.value,
            body_text=comment.replied_text,
            occurred_at=comment.replied_at or comment.updated_at,
            customer_external_id=comment.actor_urn or comment.external_comment_urn,
            customer_display_name="Organization Reply",
            parent_external_id=comment.external_comment_urn,
            delivery_status=InboxDeliveryStatus.SENT.value,
            external_source_table="linkedin_comments",
            external_source_id=comment.id,
            sender_user_id=comment.replied_by_user_id,
        )
    return conv


async def project_x_mention(
    db: AsyncSession,
    *,
    mention: XMentionAndReply,
    connection_id: uuid.UUID | None = None,
) -> InboxConversation:
    mapping = (
        (
            await db.execute(
                select(XBusinessMapping).where(
                    XBusinessMapping.x_account_db_id == mention.x_account_db_id,
                    XBusinessMapping.organization_id == mention.organization_id,
                )
            )
        )
        .scalars()
        .first()
    )
    conv_id = mention.conversation_id or mention.external_tweet_id
    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=mention.organization_id,
        business_id=mapping.business_id if mapping else None,
        location_id=mapping.location_id if mapping else None,
        connection_id=connection_id,
        platform=InboxPlatform.X.value,
        interaction_type=InboxInteractionType.MENTION.value,
        item_type=(
            InboxItemType.COMMENT_REPLY.value
            if mention.item_type == XMentionItemType.REPLY.value
            else InboxItemType.MENTION.value
        ),
        external_conversation_id=conv_id,
        external_interaction_id=f"x_{mention.external_tweet_id}",
        direction=InboxDirection.INBOUND.value,
        body_text=mention.text,
        occurred_at=mention.tweet_created_at or mention.created_at,
        customer_external_id=mention.author_x_user_id
        or mention.author_username
        or mention.external_tweet_id,
        customer_display_name=mention.author_name or mention.author_username or "X User",
        customer_handle=f"@{mention.author_username.lstrip('@')}"
        if mention.author_username
        else None,
        parent_external_id=mention.in_reply_to_tweet_id,
        is_liked=mention.liked_by_account,
        is_reposted=mention.reposted_by_account,
        subject_title=f"X Mention @{mention.author_username or 'user'}",
        provider_metadata={
            "x_mention_db_id": str(mention.id),
            "x_account_db_id": str(mention.x_account_db_id),
            "external_tweet_id": mention.external_tweet_id,
        },
        raw_payload=mention.raw_payload,
        external_source_table="x_mentions_and_replies",
        external_source_id=mention.id,
    )
    if mention.reply_text and mention.reply_external_tweet_id:
        await upsert_normalized_interaction(
            db,
            organization_id=mention.organization_id,
            business_id=conv.business_id,
            location_id=conv.location_id,
            connection_id=conv.connection_id,
            platform=InboxPlatform.X.value,
            interaction_type=InboxInteractionType.MENTION.value,
            item_type=InboxItemType.COMMENT_REPLY.value,
            external_conversation_id=conv.external_conversation_id,
            external_interaction_id=f"x_{mention.reply_external_tweet_id}",
            direction=InboxDirection.OUTBOUND.value,
            body_text=mention.reply_text,
            occurred_at=mention.replied_at or mention.updated_at,
            customer_external_id=mention.author_x_user_id or mention.external_tweet_id,
            customer_display_name="Account Reply",
            parent_external_id=mention.external_tweet_id,
            delivery_status=InboxDeliveryStatus.SENT.value,
            external_source_table="x_mentions_and_replies",
            external_source_id=mention.id,
            sender_user_id=mention.replied_by_user_id,
        )
    return conv


async def project_youtube_comment(
    db: AsyncSession,
    *,
    comment: YouTubeComment,
) -> InboxConversation:
    channel = (
        await db.execute(select(YouTubeChannel).where(YouTubeChannel.id == comment.channel_db_id))
    ).scalar_one_or_none()
    thread_ref = (
        comment.youtube_thread_id or comment.parent_comment_id or comment.youtube_comment_id
    )
    conv_id = f"{comment.youtube_video_id}:{thread_ref}"
    is_owner_reply = not comment.is_top_level and comment.last_replied_by_user_id is not None
    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=comment.organization_id,
        business_id=comment.business_id,
        location_id=None,
        connection_id=channel.connection_id if channel else None,
        platform=InboxPlatform.YOUTUBE.value,
        interaction_type=InboxInteractionType.COMMENT.value,
        item_type=(
            InboxItemType.COMMENT_REPLY.value
            if not comment.is_top_level
            else InboxItemType.COMMENT.value
        ),
        external_conversation_id=conv_id,
        external_interaction_id=f"yt_{comment.youtube_comment_id}",
        direction=InboxDirection.OUTBOUND.value if is_owner_reply else InboxDirection.INBOUND.value,
        body_text=comment.text_original,
        occurred_at=comment.published_at_remote or comment.created_at,
        customer_external_id=comment.author_channel_id or comment.youtube_comment_id,
        customer_display_name=comment.author_display_name or "YouTube Viewer",
        customer_avatar_url=comment.author_profile_image_url,
        external_account_id=getattr(channel, "channel_id", None) if channel else None,
        external_post_id=comment.youtube_video_id,
        parent_external_id=comment.parent_comment_id,
        delivery_status=(
            InboxDeliveryStatus.DELETED.value
            if comment.is_deleted
            else (
                InboxDeliveryStatus.HIDDEN.value
                if comment.moderation_status != "published"
                else (
                    InboxDeliveryStatus.SENT.value
                    if is_owner_reply
                    else InboxDeliveryStatus.RECEIVED.value
                )
            )
        ),
        subject_title=f"YouTube Comment on Video {comment.youtube_video_id}",
        provider_metadata={
            "youtube_comment_db_id": str(comment.id),
            "youtube_channel_db_id": str(comment.channel_db_id),
            "youtube_video_id": comment.youtube_video_id,
        },
        raw_payload=comment.raw_payload,
        external_source_table="youtube_comments",
        external_source_id=comment.id,
        sender_user_id=comment.last_replied_by_user_id if is_owner_reply else None,
    )
    return conv


async def project_whatsapp_message(
    db: AsyncSession,
    *,
    message: WhatsAppMessage,
    conversation: WhatsAppConversation | None = None,
    contact: WhatsAppContact | None = None,
    phone: WhatsAppPhoneNumber | None = None,
) -> InboxConversation:
    wa_conv = (
        conversation
        or (
            await db.execute(
                select(WhatsAppConversation).where(
                    WhatsAppConversation.id == message.conversation_db_id
                )
            )
        ).scalar_one()
    )
    wa_contact = (
        contact
        or (
            await db.execute(
                select(WhatsAppContact).where(WhatsAppContact.id == message.contact_db_id)
            )
        ).scalar_one()
    )
    wa_phone = (
        phone
        or (
            await db.execute(
                select(WhatsAppPhoneNumber).where(
                    WhatsAppPhoneNumber.id == message.whatsapp_phone_db_id
                )
            )
        ).scalar_one_or_none()
    )

    active_window_exp = wa_conv.free_entry_point_expires_at or wa_conv.window_expires_at
    ext_mid = message.wa_message_id or f"wa_db_{message.id}"
    deliv = str(message.delivery_status or InboxDeliveryStatus.RECEIVED.value).upper()
    if deliv not in {d.value for d in InboxDeliveryStatus}:
        deliv = InboxDeliveryStatus.RECEIVED.value

    conv, _ = await upsert_normalized_interaction(
        db,
        organization_id=message.organization_id,
        business_id=wa_conv.business_id,
        location_id=None,
        connection_id=wa_phone.connection_id if wa_phone else None,
        platform=InboxPlatform.WHATSAPP_BUSINESS.value,
        interaction_type=InboxInteractionType.DIRECT_MESSAGE.value,
        item_type=InboxItemType.DIRECT_MESSAGE.value,
        external_conversation_id=str(wa_conv.id),
        external_interaction_id=ext_mid,
        direction=str(message.direction or InboxDirection.INBOUND.value).upper(),
        body_text=message.text_body or f"[{message.message_type.upper()}]",
        occurred_at=message.sent_at or message.created_at,
        customer_external_id=wa_contact.phone_e164,
        customer_display_name=wa_contact.profile_name or wa_contact.phone_e164,
        customer_phone_e164=wa_contact.phone_e164,
        whatsapp_contact_id=wa_contact.id,
        whatsapp_conversation_id=wa_conv.id,
        external_account_id=wa_phone.phone_number_id if wa_phone else None,
        delivery_status=deliv,
        messaging_window_expires_at=active_window_exp,
        subject_title=f"WhatsApp — {wa_contact.profile_name or wa_contact.phone_e164}",
        provider_metadata={
            "whatsapp_conversation_db_id": str(wa_conv.id),
            "whatsapp_phone_db_id": str(message.whatsapp_phone_db_id),
            "whatsapp_contact_db_id": str(wa_contact.id),
            "to_phone_e164": wa_contact.phone_e164,
            "opt_in_status": wa_contact.opt_in_status,
            "window_expires_at": wa_conv.window_expires_at.isoformat()
            if wa_conv.window_expires_at
            else None,
            "free_entry_point_expires_at": wa_conv.free_entry_point_expires_at.isoformat()
            if wa_conv.free_entry_point_expires_at
            else None,
        },
        raw_payload=message.payload_json,
        external_source_table="whatsapp_messages",
        external_source_id=message.id,
        sender_user_id=message.sent_by_user_id,
    )
    return conv
