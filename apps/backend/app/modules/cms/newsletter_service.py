"""Record opt-in newsletter subscriptions and deliver unsubscribe controls."""

import hashlib
import html
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService
from app.common.pagination import ListQueryParams, PaginationMeta, paginate_select
from app.core.config import get_settings
from app.modules.cms.newsletter_models import NewsletterSubscriber
from app.modules.cms.newsletter_schemas import (
    NewsletterAdminActionResult,
    NewsletterSubscribeInput,
    NewsletterSubscriberDTO,
    NewsletterSubscribeResult,
    NewsletterUnsubscribeResult,
)

UNSUBSCRIBE_TOKEN_TTL_DAYS = 30

NEUTRAL_ACCEPTED_MESSAGE = (
    "If this email address is eligible, your subscription is active. "
    "Check your inbox for confirmation and unsubscribe details."
)


def _neutralize_csv_cell(value: str) -> str:
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


class NewsletterDeliveryError(Exception):
    """The subscriber record could not be paired with its unsubscribe delivery."""


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def subscribe(
    db: AsyncSession, payload: NewsletterSubscribeInput
) -> NewsletterSubscribeResult:
    if not payload.consent:
        return NewsletterSubscribeResult(
            subscribed=False,
            status="consent_required",
            message="Please provide consent before subscribing.",
        )

    email = str(payload.email).lower()
    result = await db.execute(
        select(NewsletterSubscriber).where(
            NewsletterSubscriber.portal_scope == payload.portal_scope,
            NewsletterSubscriber.email == email,
        )
    )
    subscriber = result.scalar_one_or_none()
    if (
        subscriber is not None
        and subscriber.subscribed
        and subscriber.unsubscribe_token_hash is not None
    ):
        return NewsletterSubscribeResult(
            subscribed=True,
            status="accepted",
            message=NEUTRAL_ACCEPTED_MESSAGE,
        )

    token: str | None = None
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=UNSUBSCRIBE_TOKEN_TTL_DAYS)
    if subscriber is None:
        token = secrets.token_urlsafe(32)
        subscriber = NewsletterSubscriber(
            portal_scope=payload.portal_scope,
            email=email,
            consented=True,
            consented_at=now,
            subscribed=True,
            unsubscribe_token_hash=_token_hash(token),
            unsubscribe_token_expires_at=expires_at,
            source="public-footer",
        )
        db.add(subscriber)
    else:
        token = secrets.token_urlsafe(32)
        if not subscriber.subscribed:
            subscriber.consented = True
            subscriber.consented_at = now
            subscriber.subscribed = True
            subscriber.unsubscribed_at = None
        subscriber.unsubscribe_token_hash = _token_hash(token)
        subscriber.unsubscribe_token_expires_at = expires_at

    if token is not None:
        settings = get_settings()
        portal_urls = {
            "customer": settings.NEXT_PUBLIC_CUSTOMER_URL,
            "partner": settings.NEXT_PUBLIC_PARTNER_URL,
            "admin": settings.NEXT_PUBLIC_ADMIN_URL,
        }
        unsubscribe_url = (
            f"{portal_urls[payload.portal_scope].rstrip('/')}"
            f"/newsletter/unsubscribe#token={token}"
        )
        text_body = (
            "Your SocionAI newsletter subscription is active.\n\n"
            f"To unsubscribe, submit this request: {unsubscribe_url}\n"
        )
        html_body = (
            "<p>Your SocionAI newsletter subscription is active.</p>"
            f'<p><a href="{html.escape(unsubscribe_url, quote=True)}">'
            "Unsubscribe from this portal newsletter</a></p>"
        )
        await db.flush()
        delivery = await EmailService.send_email(
            db,
            EmailSendRequest(
                to_emails=[email],
                subject="SocionAI newsletter subscription",
                text_body=text_body,
                html_body=html_body,
                category="NEWSLETTER",
                template_key="newsletter_subscription",
                metadata={"portal_scope": payload.portal_scope},
            ),
        )
        if delivery.status != "SENT":
            raise NewsletterDeliveryError
    else:
        await db.flush()
    return NewsletterSubscribeResult(
        subscribed=True,
        status="accepted",
        message=NEUTRAL_ACCEPTED_MESSAGE,
    )


async def unsubscribe(
    db: AsyncSession, token: str, portal_scope: str
) -> NewsletterUnsubscribeResult:
    token_hash = _token_hash(token)
    result = await db.execute(
        select(NewsletterSubscriber).where(
            NewsletterSubscriber.unsubscribe_token_hash == token_hash,
            NewsletterSubscriber.portal_scope == portal_scope,
            NewsletterSubscriber.subscribed.is_(True),
        )
    )
    subscriber = result.scalar_one_or_none()
    if subscriber is None:
        return NewsletterUnsubscribeResult(unsubscribed=False, reason="invalid_or_used")
    now = datetime.now(timezone.utc)
    expires_at = getattr(subscriber, "unsubscribe_token_expires_at", None)
    if expires_at is not None:
        normalized_expiry = (
            expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=timezone.utc)
        )
        if normalized_expiry <= now:
            return NewsletterUnsubscribeResult(unsubscribed=False, reason="expired")
    subscriber.subscribed = False
    subscriber.unsubscribed_at = now
    subscriber.unsubscribe_token_hash = None
    if hasattr(subscriber, "unsubscribe_token_expires_at"):
        subscriber.unsubscribe_token_expires_at = None
    await db.flush()
    return NewsletterUnsubscribeResult(unsubscribed=True, reason="unsubscribed")


async def list_subscribers(
    db: AsyncSession, portal_scope: str
) -> list[NewsletterSubscriberDTO]:
    result = await db.execute(
        select(NewsletterSubscriber)
        .where(NewsletterSubscriber.portal_scope == portal_scope)
        .order_by(NewsletterSubscriber.created_at.desc())
    )
    return [
        NewsletterSubscriberDTO.model_validate(subscriber)
        for subscriber in result.scalars().all()
    ]


async def list_subscribers_paginated(
    db: AsyncSession,
    *,
    portal_scope: str,
    status_filter: str | None,
    params: ListQueryParams,
) -> tuple[list[NewsletterSubscriberDTO], PaginationMeta]:
    stmt = select(NewsletterSubscriber).where(
        NewsletterSubscriber.portal_scope == portal_scope
    )
    if status_filter == "subscribed":
        stmt = stmt.where(NewsletterSubscriber.subscribed.is_(True))
    elif status_filter == "unsubscribed":
        stmt = stmt.where(NewsletterSubscriber.subscribed.is_(False))
    if params.search:
        like_term = f"%{params.search.lower()}%"
        stmt = stmt.where(
            or_(
                NewsletterSubscriber.email.ilike(like_term),
                NewsletterSubscriber.source.ilike(like_term),
            )
        )

    allowed_sort = {
        "created_at": NewsletterSubscriber.created_at,
        "email": NewsletterSubscriber.email,
        "consented_at": NewsletterSubscriber.consented_at,
        "unsubscribed_at": NewsletterSubscriber.unsubscribed_at,
        "subscribed": NewsletterSubscriber.subscribed,
    }
    rows, meta = await paginate_select(
        db,
        stmt,
        params=params,
        allowed_sort_columns=allowed_sort,
        default_sort=("created_at", "desc"),
        filters_applied={
            "portal_scope": portal_scope,
            "status": status_filter,
            "search": params.search,
        },
    )
    return [NewsletterSubscriberDTO.model_validate(row) for row in rows], meta


async def admin_unsubscribe_subscriber(
    db: AsyncSession, *, portal_scope: str, email: str
) -> NewsletterAdminActionResult:
    normalized = email.strip().lower()
    result = await db.execute(
        select(NewsletterSubscriber).where(
            NewsletterSubscriber.portal_scope == portal_scope,
            NewsletterSubscriber.email == normalized,
        )
    )
    subscriber = result.scalar_one_or_none()
    if subscriber is None or not subscriber.subscribed:
        return NewsletterAdminActionResult(
            portal_scope=portal_scope,  # type: ignore[arg-type]
            email=normalized,
            affected=False,
            action="unsubscribed",
        )
    subscriber.subscribed = False
    subscriber.unsubscribed_at = datetime.now(timezone.utc)
    subscriber.unsubscribe_token_hash = None
    await db.flush()
    return NewsletterAdminActionResult(
        portal_scope=portal_scope,  # type: ignore[arg-type]
        email=normalized,
        affected=True,
        action="unsubscribed",
    )


async def admin_delete_subscriber(
    db: AsyncSession, *, portal_scope: str, email: str
) -> NewsletterAdminActionResult:
    normalized = email.strip().lower()
    result = await db.execute(
        delete(NewsletterSubscriber).where(
            NewsletterSubscriber.portal_scope == portal_scope,
            NewsletterSubscriber.email == normalized,
        )
    )
    await db.flush()
    affected = bool(getattr(result, "rowcount", 0))
    return NewsletterAdminActionResult(
        portal_scope=portal_scope,  # type: ignore[arg-type]
        email=normalized,
        affected=affected,
        action="deleted",
    )


async def export_subscribers_csv(
    db: AsyncSession, *, portal_scope: str, status_filter: str | None = None
) -> str:
    import csv
    import io

    stmt = (
        select(NewsletterSubscriber)
        .where(NewsletterSubscriber.portal_scope == portal_scope)
        .order_by(NewsletterSubscriber.created_at.desc())
    )
    if status_filter == "subscribed":
        stmt = stmt.where(NewsletterSubscriber.subscribed.is_(True))
    elif status_filter == "unsubscribed":
        stmt = stmt.where(NewsletterSubscriber.subscribed.is_(False))
    rows = (await db.execute(stmt)).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "portal_scope",
            "email",
            "subscribed",
            "consented",
            "consented_at",
            "unsubscribed_at",
            "source",
            "created_at",
        ]
    )
    for row in rows:
        writer.writerow([
            _neutralize_csv_cell(row.portal_scope),
            _neutralize_csv_cell(row.email),
            "true" if row.subscribed else "false",
            "true" if row.consented else "false",
            row.consented_at.isoformat() if row.consented_at else "",
            row.unsubscribed_at.isoformat() if row.unsubscribed_at else "",
            _neutralize_csv_cell(row.source),
            row.created_at.isoformat() if row.created_at else "",
        ])
    return buf.getvalue()
