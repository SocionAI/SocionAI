"""Public newsletter subscription with explicit consent capture."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.config import get_settings
from app.core.database import get_db_session
from app.core.tenancy import require_platform_admin
from app.modules.cms import newsletter_service
from app.modules.cms.newsletter_schemas import (
    NewsletterAdminActionResult,
    NewsletterAdminSubscriberTarget,
    NewsletterSubscribeInput,
    NewsletterSubscriberDTO,
    NewsletterSubscribeResult,
    NewsletterUnsubscribeInput,
    NewsletterUnsubscribeResult,
)
from app.modules.identity.models import User
from app.modules.platform_ops.security_audit_service import record_security_event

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
    status_filter: Annotated[
        str | None,
        Query(alias="status", pattern="^(subscribed|unsubscribed|all)$"),
    ] = None,
    params: Annotated[ListQueryParams, Depends(get_list_query_params)] = None,  # type: ignore[assignment]
) -> StandardResponseEnvelope[list[NewsletterSubscriberDTO]]:
    effective_params = params or ListQueryParams()
    normalized_status = None if status_filter in (None, "all") else status_filter
    items, meta = await newsletter_service.list_subscribers_paginated(
        db,
        portal_scope=portal_scope,
        status_filter=normalized_status,
        params=effective_params,
    )
    return StandardResponseEnvelope(data=items, meta=meta.model_dump())


@router.post(
    "/platform/newsletter/subscribers/unsubscribe",
    response_model=StandardResponseEnvelope[NewsletterAdminActionResult],
)
async def admin_unsubscribe_newsletter_subscriber(
    admin: Annotated[User, Depends(require_platform_admin)],
    payload: NewsletterAdminSubscriberTarget,
    db: Database,
) -> StandardResponseEnvelope[NewsletterAdminActionResult]:
    result = await newsletter_service.admin_unsubscribe_subscriber(
        db, portal_scope=payload.portal_scope, email=str(payload.email)
    )
    await record_security_event(
        db,
        environment_key=get_settings().ENVIRONMENT.upper(),
        event_type="NEWSLETTER_ADMIN_UNSUBSCRIBE",
        severity="LOW",
        actor_user_id=admin.id,
        details_json={
            "portal_scope": payload.portal_scope,
            "affected": result.affected,
        },
    )
    return StandardResponseEnvelope(data=result)


@router.delete(
    "/platform/newsletter/subscribers",
    response_model=StandardResponseEnvelope[NewsletterAdminActionResult],
)
async def admin_delete_newsletter_subscriber(
    admin: Annotated[User, Depends(require_platform_admin)],
    portal_scope: Annotated[str, Query(pattern="^(customer|partner|admin)$")],
    email: Annotated[EmailStr, Query(...)],
    db: Database,
) -> StandardResponseEnvelope[NewsletterAdminActionResult]:
    result = await newsletter_service.admin_delete_subscriber(
        db, portal_scope=portal_scope, email=str(email)
    )
    await record_security_event(
        db,
        environment_key=get_settings().ENVIRONMENT.upper(),
        event_type="NEWSLETTER_ADMIN_DELETE",
        severity="MEDIUM",
        actor_user_id=admin.id,
        details_json={
            "portal_scope": portal_scope,
            "affected": result.affected,
        },
    )
    return StandardResponseEnvelope(data=result)


@router.get("/platform/newsletter/subscribers/export")
async def export_newsletter_subscribers(
    admin: Annotated[User, Depends(require_platform_admin)],
    portal_scope: Annotated[str, Query(pattern="^(customer|partner|admin)$")],
    db: Database,
    status_filter: Annotated[
        str | None,
        Query(alias="status", pattern="^(subscribed|unsubscribed|all)$"),
    ] = None,
) -> Response:
    normalized_status = None if status_filter in (None, "all") else status_filter
    csv_body = await newsletter_service.export_subscribers_csv(
        db, portal_scope=portal_scope, status_filter=normalized_status
    )
    await record_security_event(
        db,
        environment_key=get_settings().ENVIRONMENT.upper(),
        event_type="NEWSLETTER_ADMIN_EXPORT",
        severity="MEDIUM",
        actor_user_id=admin.id,
        details_json={
            "portal_scope": portal_scope,
            "status_filter": normalized_status or "all",
        },
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="newsletter-{portal_scope}.csv"'
        },
    )
