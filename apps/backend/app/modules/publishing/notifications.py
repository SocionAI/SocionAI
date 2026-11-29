"""
Deduplicated Multi-Tenant Notifications Service for Publishing Lifecycle Events.
Delivers persistent in-app alerts (success, partial failure, failure, reauth needed) and optional
safe email hook without risking duplicate alerts across retries or worker restarts.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundException
from app.modules.publishing.models import PublishingNotification


async def emit_publishing_notification(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    notification_type: str,
    title: str,
    message: str,
    severity: str = "INFO",
    business_id: uuid.UUID | None = None,
    recipient_user_id: uuid.UUID | None = None,
    schedule_id: uuid.UUID | None = None,
    target_id: uuid.UUID | None = None,
    approval_instance_id: uuid.UUID | None = None,
    comment_id: uuid.UUID | None = None,
    dedup_key: str | None = None,
    metadata: dict[str, Any] | None = None,
    request_email_hook: bool = False,
    recipient_email: str | None = None,
) -> PublishingNotification:
    """Inserts a deduplicated notification record inside the current RLS transaction."""
    if dedup_key:
        existing = (
            await db.execute(
                select(PublishingNotification).where(
                    PublishingNotification.organization_id == organization_id,
                    PublishingNotification.dedup_key == dedup_key[:160],
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    email_status = "HOOK_RECORDED" if request_email_hook else "NOT_REQUESTED"
    if request_email_hook and recipient_email:
        from app.common.email import (
            EmailSendRequest,
            EmailService,
            render_notification_email,
        )

        subject, text_body, html_body = render_notification_email(
            title=title,
            message=message,
            category=notification_type,
            severity=severity,
        )
        send_res = await EmailService.send_email(
            db,
            EmailSendRequest(
                to_emails=[recipient_email],
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                category=notification_type[:48],
                template_key="publishing_notification",
                organization_id=organization_id,
                user_id=recipient_user_id,
                metadata={
                    k: v
                    for k, v in dict(metadata or {}).items()
                    if "otp" not in k.lower() and "secret" not in k.lower()
                },
            ),
        )
        email_status = send_res.status

    row = PublishingNotification(
        id=uuid.uuid4(),
        organization_id=organization_id,
        business_id=business_id,
        recipient_user_id=recipient_user_id,
        schedule_id=schedule_id,
        target_id=target_id,
        approval_instance_id=approval_instance_id,
        comment_id=comment_id,
        notification_type=notification_type,
        severity=severity,
        title=title[:255],
        message=message[:2000],
        dedup_key=dedup_key[:160] if dedup_key else None,
        email_delivery_status=email_status,
        metadata_json=dict(metadata or {}),
    )
    db.add(row)
    await db.flush()
    return row


async def list_publishing_notifications(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    unread_only: bool = False,
    limit: int = 50,
    user_id: uuid.UUID | None = None,
    allowed_business_ids: list[uuid.UUID] | None = None,
) -> tuple[int, list[PublishingNotification]]:
    conditions = [PublishingNotification.organization_id == organization_id]
    if business_id is not None:
        conditions.append(PublishingNotification.business_id == business_id)
    if allowed_business_ids is not None:
        conditions.append(
            or_(
                PublishingNotification.business_id.is_(None),
                PublishingNotification.business_id.in_(allowed_business_ids),
            )
        )
    if user_id is not None:
        conditions.append(
            or_(
                PublishingNotification.recipient_user_id.is_(None),
                PublishingNotification.recipient_user_id == user_id,
            )
        )

    unread_stmt = select(func.count(PublishingNotification.id)).where(
        *conditions,
        PublishingNotification.is_read.is_(False),
    )
    unread_count = int((await db.execute(unread_stmt)).scalar_one() or 0)

    stmt = select(PublishingNotification).where(*conditions)
    if unread_only:
        stmt = stmt.where(PublishingNotification.is_read.is_(False))
    rows = list(
        (await db.execute(stmt.order_by(desc(PublishingNotification.created_at)).limit(limit)))
        .scalars()
        .all()
    )
    return unread_count, rows


async def mark_notification_read(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    notification_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
) -> PublishingNotification:
    stmt = select(PublishingNotification).where(
        PublishingNotification.id == notification_id,
        PublishingNotification.organization_id == organization_id,
    )
    if user_id is not None:
        stmt = stmt.where(
            or_(
                PublishingNotification.recipient_user_id.is_(None),
                PublishingNotification.recipient_user_id == user_id,
            )
        )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("PublishingNotification", str(notification_id))
    if not row.is_read:
        row.is_read = True
        row.read_at = datetime.now(timezone.utc)
        await db.flush()
    return row


async def mark_all_notifications_read(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
) -> int:
    stmt = (
        update(PublishingNotification)
        .where(
            PublishingNotification.organization_id == organization_id,
            PublishingNotification.is_read.is_(False),
        )
        .values(is_read=True, read_at=datetime.now(timezone.utc))
    )
    if business_id is not None:
        stmt = stmt.where(PublishingNotification.business_id == business_id)
    if user_id is not None:
        stmt = stmt.where(
            or_(
                PublishingNotification.recipient_user_id.is_(None),
                PublishingNotification.recipient_user_id == user_id,
            )
        )
    res = await db.execute(stmt)
    await db.flush()
    return int(res.rowcount or 0)
