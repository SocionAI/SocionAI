"""
Verified Platform Interaction Capability Matrix & Permission/Window Guards.
Ensures Unified Inbox never simulates, promises, or attempts unsupported external operations.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import PermissionDeniedException
from app.core.exceptions import BasePlatformException, ValidationException
from app.modules.inbox.models import InboxInteractionType, InboxPlatform
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    GrantedScope,
    IntegrationConnection,
)
from app.modules.integrations.pinterest.validators import raise_unsupported_pinterest_operation


@dataclass(frozen=True)
class PlatformInboxCapabilitiesDTO:
    platform: str
    display_name: str
    supported_interaction_types: list[str]
    supports_direct_messages: bool
    supports_comments: bool
    supports_comment_reply: bool
    supports_comment_hide: bool
    supports_comment_delete: bool
    supports_reviews: bool
    supports_review_reply: bool
    supports_review_delete: bool
    supports_attachments: bool
    supports_manual_engagement: bool
    messaging_window_hours: int | None
    app_review_required: bool
    unsupported_reasons: list[str] = field(default_factory=list)
    tier_notes: str | None = None


INBOX_PLATFORM_CAPABILITY_MATRIX: dict[str, PlatformInboxCapabilitiesDTO] = {
    InboxPlatform.GOOGLE_BUSINESS_PROFILE.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.GOOGLE_BUSINESS_PROFILE.value,
        display_name="Google Business Profile",
        supported_interaction_types=[InboxInteractionType.REVIEW.value],
        supports_direct_messages=False,
        supports_comments=False,
        supports_comment_reply=False,
        supports_comment_hide=False,
        supports_comment_delete=False,
        supports_reviews=True,
        supports_review_reply=True,
        supports_review_delete=False,
        supports_attachments=False,
        supports_manual_engagement=False,
        messaging_window_hours=None,
        app_review_required=True,
        unsupported_reasons=[
            "Google Business Profile API does not allow deleting customer reviews (owner reply update/delete only).",
            "Google Business Profile Business Messages / Q&A APIs are discontinued and unavailable.",
        ],
    ),
    InboxPlatform.FACEBOOK.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.FACEBOOK.value,
        display_name="Facebook Pages",
        supported_interaction_types=[
            InboxInteractionType.COMMENT.value,
            InboxInteractionType.DIRECT_MESSAGE.value,
        ],
        supports_direct_messages=True,
        supports_comments=True,
        supports_comment_reply=True,
        supports_comment_hide=True,
        supports_comment_delete=True,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=True,
        supports_manual_engagement=False,
        messaging_window_hours=24,
        app_review_required=True,
        unsupported_reasons=[
            "Page Messenger DMs require granted 'pages_messaging' scope (Meta App Review Advanced Access) and enforce a 24h standard customer messaging window.",
            "Personal Facebook user timelines and private messages are strictly unsupported.",
        ],
    ),
    InboxPlatform.INSTAGRAM.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.INSTAGRAM.value,
        display_name="Instagram Professional",
        supported_interaction_types=[
            InboxInteractionType.COMMENT.value,
            InboxInteractionType.DIRECT_MESSAGE.value,
        ],
        supports_direct_messages=True,
        supports_comments=True,
        supports_comment_reply=True,
        supports_comment_hide=True,
        supports_comment_delete=True,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=True,
        supports_manual_engagement=False,
        messaging_window_hours=24,
        app_review_required=True,
        unsupported_reasons=[
            "IG Direct Messages require granted 'instagram_manage_messages' / 'instagram_business_manage_messages' scope and a 24h customer window.",
            "Personal Instagram accounts are unsupported; Business or Creator accounts required.",
        ],
    ),
    InboxPlatform.LINKEDIN.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.LINKEDIN.value,
        display_name="LinkedIn Organization Pages",
        supported_interaction_types=[InboxInteractionType.COMMENT.value],
        supports_direct_messages=False,
        supports_comments=True,
        supports_comment_reply=True,
        supports_comment_hide=False,
        supports_comment_delete=True,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=False,
        supports_manual_engagement=False,
        messaging_window_hours=None,
        app_review_required=True,
        unsupported_reasons=[
            "LinkedIn Community Management API does not expose private member InMail or corporate DM inbox messaging.",
            "LinkedIn does not offer comment hiding (reply and delete only; requires Organization Admin ACL).",
        ],
    ),
    InboxPlatform.X.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.X.value,
        display_name="X (Twitter)",
        supported_interaction_types=[InboxInteractionType.MENTION.value],
        supports_direct_messages=False,
        supports_comments=False,
        supports_comment_reply=True,
        supports_comment_hide=False,
        supports_comment_delete=False,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=False,
        supports_manual_engagement=True,
        messaging_window_hours=None,
        app_review_required=False,
        unsupported_reasons=[
            "X Direct Messages are unavailable without Enterprise/Pay-Per-Use DM tier scopes and are intentionally disabled on Free/Standard tiers.",
            "Mentions sync and Activity webhooks are subject to X API tier/BYOK read-credit limits.",
        ],
        tier_notes="30-minute adaptive polling by default; 5-minute polling & webhooks gated to Pro/Enterprise/BYOK.",
    ),
    InboxPlatform.YOUTUBE.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.YOUTUBE.value,
        display_name="YouTube",
        supported_interaction_types=[InboxInteractionType.COMMENT.value],
        supports_direct_messages=False,
        supports_comments=True,
        supports_comment_reply=True,
        supports_comment_hide=True,
        supports_comment_delete=True,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=False,
        supports_manual_engagement=False,
        messaging_window_hours=None,
        app_review_required=True,
        unsupported_reasons=[
            "YouTube Data API v3 does not expose direct messaging or channel inbox chat.",
            "Comment moderation requires 'youtube.force-ssl' channel owner scope and is blocked on disabled or made-for-kids videos.",
        ],
    ),
    InboxPlatform.PINTEREST.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.PINTEREST.value,
        display_name="Pinterest",
        supported_interaction_types=[],
        supports_direct_messages=False,
        supports_comments=False,
        supports_comment_reply=False,
        supports_comment_hide=False,
        supports_comment_delete=False,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=False,
        supports_manual_engagement=False,
        messaging_window_hours=None,
        app_review_required=True,
        unsupported_reasons=[
            "Pinterest API v5 does not provide organic comment read/reply/moderation, direct message inbox, or organic comment webhooks.",
        ],
    ),
    InboxPlatform.WHATSAPP_BUSINESS.value: PlatformInboxCapabilitiesDTO(
        platform=InboxPlatform.WHATSAPP_BUSINESS.value,
        display_name="WhatsApp Business Cloud API",
        supported_interaction_types=[InboxInteractionType.DIRECT_MESSAGE.value],
        supports_direct_messages=True,
        supports_comments=False,
        supports_comment_reply=False,
        supports_comment_hide=False,
        supports_comment_delete=False,
        supports_reviews=False,
        supports_review_reply=False,
        supports_review_delete=False,
        supports_attachments=True,
        supports_manual_engagement=False,
        messaging_window_hours=24,
        app_review_required=True,
        unsupported_reasons=[
            "Free-form messages outside the 24-hour Customer Service Window (or 72h CTWA Free Entry Point) require an APPROVED Meta WhatsApp template.",
            "Outbound messages are blocked when the contact has opted out (STOP) or wallet balance/quality gate denies dispatch.",
        ],
    ),
}


def reject_unsupported_inbox_operation(
    *,
    platform: str,
    operation: str,
    reason: str,
) -> None:
    """Explicitly refuses unsupported platform inbox actions with HTTP 422."""
    if platform == InboxPlatform.PINTEREST.value and operation in {
        "comments",
        "messaging",
        "organic_webhooks",
    }:
        raise_unsupported_pinterest_operation(operation)
    raise BasePlatformException(
        message=reason,
        code="UNSUPPORTED_PROVIDER_OPERATION",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        details={"provider_key": platform, "operation": operation},
    )


async def load_connection_granted_scopes(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None,
) -> tuple[IntegrationConnection | None, set[str]]:
    if connection_id is None:
        return None, set()
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        return None, set()
    rows = (
        (
            await db.execute(
                select(GrantedScope.scope_name).where(
                    GrantedScope.connection_id == conn.id,
                )
            )
        )
        .scalars()
        .all()
    )
    return conn, {str(s).strip() for s in rows if s}


async def assert_platform_action_permitted(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    platform: str,
    interaction_type: str,
    action: str,
    connection_id: uuid.UUID | None,
    messaging_window_expires_at: datetime | None = None,
    has_template_id: bool = False,
) -> None:
    """
    Validates platform capability matrix, connection status, OAuth scopes, and messaging windows
    before allowing outbound dispatch or moderation.
    """
    spec = INBOX_PLATFORM_CAPABILITY_MATRIX.get(platform)
    if spec is None:
        reject_unsupported_inbox_operation(
            platform=platform,
            operation=action,
            reason=f"Platform '{platform}' is not registered in the Unified Inbox capability matrix.",
        )
        return

    if platform == InboxPlatform.PINTEREST.value:
        op_key = (
            "messaging"
            if interaction_type == InboxInteractionType.DIRECT_MESSAGE.value
            else "comments"
        )
        raise_unsupported_pinterest_operation(op_key)

    if action == "delete_customer_review":
        reject_unsupported_inbox_operation(
            platform=platform,
            operation=action,
            reason="Customer reviews cannot be deleted via platform APIs; only owner replies can be edited or deleted.",
        )

    if (
        interaction_type == InboxInteractionType.DIRECT_MESSAGE.value
        and not spec.supports_direct_messages
    ):
        reject_unsupported_inbox_operation(
            platform=platform,
            operation=action,
            reason=f"{spec.display_name} does not support direct messaging via verified APIs.",
        )

    if action == "hide_comment" and not spec.supports_comment_hide:
        reject_unsupported_inbox_operation(
            platform=platform,
            operation=action,
            reason=f"{spec.display_name} does not expose comment hide/unhide via its API.",
        )

    if action == "delete_comment" and not spec.supports_comment_delete:
        reject_unsupported_inbox_operation(
            platform=platform,
            operation=action,
            reason=f"{spec.display_name} does not support deleting customer comments via this inbox action.",
        )

    if action == "manual_engage" and not spec.supports_manual_engagement:
        reject_unsupported_inbox_operation(
            platform=platform,
            operation=action,
            reason=f"{spec.display_name} does not support manual like/repost actions from the inbox.",
        )

    conn, scopes = await load_connection_granted_scopes(
        db, organization_id=organization_id, connection_id=connection_id
    )
    if conn is not None and conn.status in {
        ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value,
        ConnectionLifecycleStatus.EXPIRED.value,
        ConnectionLifecycleStatus.DISCONNECTED.value,
        ConnectionLifecycleStatus.SUSPENDED.value,
        ConnectionLifecycleStatus.ERROR.value,
    }:
        raise ValidationException(
            f"Connected {spec.display_name} account is '{conn.status}'. Re-authenticate before sending.",
            details={"connection_id": str(conn.id), "connection_status": conn.status},
        )

    # Meta DM scope + 24h standard messaging window checks
    if (
        platform in {InboxPlatform.FACEBOOK.value, InboxPlatform.INSTAGRAM.value}
        and interaction_type == InboxInteractionType.DIRECT_MESSAGE.value
        and action == "reply"
    ):
        required_any = (
            {"pages_messaging"}
            if platform == InboxPlatform.FACEBOOK.value
            else {"instagram_manage_messages", "instagram_business_manage_messages"}
        )
        if not (scopes & required_any):
            req_name = sorted(required_any)[0]
            raise PermissionDeniedException(
                req_name,
                details={
                    "platform": platform,
                    "missing_oauth_scopes": sorted(required_any),
                    "app_review_required": True,
                },
            )
        if messaging_window_expires_at is not None:
            exp = messaging_window_expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= datetime.now(timezone.utc):
                raise ValidationException(
                    f"{spec.display_name} 24-hour customer messaging window has expired. "
                    "A new inbound message from the customer is required before sending.",
                    details={"window_expires_at": exp.isoformat(), "platform": platform},
                )

    # WhatsApp 24h CSW window check (template override handled cleanly in whatsapp_service.send_message)
    if (
        platform == InboxPlatform.WHATSAPP_BUSINESS.value
        and action == "reply"
        and not has_template_id
        and messaging_window_expires_at is not None
    ):
        exp = messaging_window_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            raise ValidationException(
                "WhatsApp 24-hour Customer Service Window is closed. "
                "Select an APPROVED WhatsApp template to initiate an outbound message.",
                details={
                    "code": "WHATSAPP_CSW_CLOSED",
                    "window_expires_at": exp.isoformat(),
                    "requires_template": True,
                },
            )
