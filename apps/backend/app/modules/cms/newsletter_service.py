"""Record opt-in newsletter subscriptions and deliver unsubscribe controls."""

import hashlib
import html
import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService
from app.core.config import get_settings
from app.modules.cms.newsletter_models import NewsletterSubscriber
from app.modules.cms.newsletter_schemas import (
    NewsletterSubscribeInput,
    NewsletterSubscriberDTO,
    NewsletterSubscribeResult,
    NewsletterUnsubscribeResult,
)


class NewsletterDeliveryError(Exception):
    """The subscriber record could not be paired with its unsubscribe delivery."""


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def subscribe(
    db: AsyncSession, payload: NewsletterSubscribeInput
) -> NewsletterSubscribeResult:
    if not payload.consent:
        return NewsletterSubscribeResult(
            subscribed=False, status="consent_required"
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
        return NewsletterSubscribeResult(subscribed=True, status="accepted")

    token: str | None = None
    if subscriber is None:
        token = secrets.token_urlsafe(32)
        subscriber = NewsletterSubscriber(
            portal_scope=payload.portal_scope,
            email=email,
            consented=True,
            consented_at=datetime.now(timezone.utc),
            subscribed=True,
            unsubscribe_token_hash=_token_hash(token),
            source="public-footer",
        )
        db.add(subscriber)
    else:
        token = secrets.token_urlsafe(32)
        if not subscriber.subscribed:
            subscriber.consented = True
            subscriber.consented_at = datetime.now(timezone.utc)
            subscriber.subscribed = True
            subscriber.unsubscribed_at = None
        subscriber.unsubscribe_token_hash = _token_hash(token)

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
    return NewsletterSubscribeResult(subscribed=True, status="accepted")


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
        return NewsletterUnsubscribeResult(unsubscribed=False)
    subscriber.subscribed = False
    subscriber.unsubscribed_at = datetime.now(timezone.utc)
    subscriber.unsubscribe_token_hash = None
    await db.flush()
    return NewsletterUnsubscribeResult(unsubscribed=True)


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
