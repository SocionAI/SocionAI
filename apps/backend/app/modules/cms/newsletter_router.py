"""Public newsletter subscription with explicit consent capture."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.modules.cms import newsletter_service
from app.modules.cms.newsletter_schemas import NewsletterSubscribeInput, NewsletterSubscribeResult

router = APIRouter(tags=["Public Newsletter"])

Database = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "/public/newsletter/subscribe",
    response_model=StandardResponseEnvelope[NewsletterSubscribeResult],
)
async def subscribe_newsletter(
    payload: NewsletterSubscribeInput, db: Database
) -> StandardResponseEnvelope[NewsletterSubscribeResult]:
    return StandardResponseEnvelope(data=await newsletter_service.subscribe(db, payload))
