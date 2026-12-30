"""Record opt-in newsletter subscriptions without sending email."""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cms.newsletter_models import NewsletterSubscriber
from app.modules.cms.newsletter_schemas import NewsletterSubscribeInput, NewsletterSubscribeResult


async def subscribe(
    db: AsyncSession, payload: NewsletterSubscribeInput
) -> NewsletterSubscribeResult:
    if not payload.consent:
        return NewsletterSubscribeResult(email=str(payload.email), subscribed=False)
    await db.execute(
        insert(NewsletterSubscriber)
        .values(email=str(payload.email).lower(), consented=True)
        .on_conflict_do_nothing(index_elements=["email"])
    )
    await db.flush()
    return NewsletterSubscribeResult(email=str(payload.email).lower(), subscribed=True)
