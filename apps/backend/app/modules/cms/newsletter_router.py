"""Public newsletter subscription with explicit consent capture."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import require_platform_admin
from app.modules.cms import newsletter_service
from app.modules.cms.newsletter_schemas import (
    NewsletterSubscribeInput,
    NewsletterSubscriberDTO,
    NewsletterSubscribeResult,
    NewsletterUnsubscribeInput,
    NewsletterUnsubscribeResult,
)
from app.modules.identity.models import User

router = APIRouter(tags=["Public Newsletter"])

Database = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "/public/newsletter/subscribe",
    response_model=StandardResponseEnvelope[NewsletterSubscribeResult],
)
async def subscribe_newsletter(
    payload: NewsletterSubscribeInput, db: Database
) -> StandardResponseEnvelope[NewsletterSubscribeResult]:
    try:
        result = await newsletter_service.subscribe(db, payload)
    except newsletter_service.NewsletterDeliveryError as exc:
        await db.rollback()
        raise HTTPException(status_code=503, detail="Subscription email delivery failed.") from exc
    return StandardResponseEnvelope(data=result)


@router.post(
    "/public/newsletter/unsubscribe",
    response_model=StandardResponseEnvelope[NewsletterUnsubscribeResult],
)
async def unsubscribe_newsletter(
    payload: NewsletterUnsubscribeInput, db: Database
) -> StandardResponseEnvelope[NewsletterUnsubscribeResult]:
    return StandardResponseEnvelope(
        data=await newsletter_service.unsubscribe(db, payload.token, payload.portal_scope)
    )


@router.get(
    "/platform/newsletter/subscribers",
    response_model=StandardResponseEnvelope[list[NewsletterSubscriberDTO]],
)
async def list_newsletter_subscribers(
    _admin: Annotated[User, Depends(require_platform_admin)],
    portal_scope: Annotated[str, Query(pattern="^(customer|partner|admin)$")],
    db: Database,
) -> StandardResponseEnvelope[list[NewsletterSubscriberDTO]]:
    return StandardResponseEnvelope(
        data=await newsletter_service.list_subscribers(db, portal_scope)
    )
