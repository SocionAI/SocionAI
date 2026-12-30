"""FastAPI Router for Business Operations Suite (/api/v1/business-ops/*)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.business_ops.models import (
    AppointmentBooking,
    CallRecord,
    CustomerOrder,
    ReviewRequestCampaign,
)

router = APIRouter(prefix="/business-ops", tags=["Business Operations Suite"])


class AppointmentCreateDTO(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    customer_name: str = Field(min_length=2, max_length=160)
    customer_email: str | None = Field(default=None, max_length=255)
    meeting_provider: str = Field(default="ZOOM", max_length=32)
    scheduled_at: datetime
    duration_minutes: int = Field(default=30, ge=15, le=240)
    notes: str = Field(default="", max_length=2000)


class AppointmentStatusDTO(BaseModel):
    status: str = Field(min_length=2, max_length=32)


class OrderCreateDTO(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    customer_email: str | None = Field(default=None, max_length=255)
    item_summary: str = Field(min_length=2, max_length=300)
    amount_cents: int = Field(ge=0)
    currency: str = Field(default="USD", max_length=12)


class ReviewRequestCreateDTO(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=160)
    recipient_contact: str = Field(min_length=3, max_length=255)
    channel: str = Field(default="EMAIL", max_length=32)
    platform: str = Field(default="GOOGLE", max_length=48)


class CallRecordCreateDTO(BaseModel):
    direction: str = Field(default="OUTGOING", max_length=16)
    phone_number: str = Field(min_length=3, max_length=40)
    contact_name: str | None = Field(default=None, max_length=160)
    duration_seconds: int = Field(default=45, ge=0)
    transcript_summary: str = Field(default="", max_length=4000)


@router.get("/appointments", response_model=StandardResponseEnvelope[list[dict[str, Any]]])
async def list_appointments_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(AppointmentBooking)
                .where(AppointmentBooking.organization_id == ctx.organization.id)
                .order_by(desc(AppointmentBooking.scheduled_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "title": r.title,
                "customer_name": r.customer_name,
                "customer_email": r.customer_email,
                "meeting_provider": r.meeting_provider,
                "meeting_url": r.meeting_url,
                "scheduled_at": r.scheduled_at.isoformat(),
                "duration_minutes": r.duration_minutes,
                "status": r.status,
                "notes": r.notes,
            }
            for r in rows
        ]
    )


@router.post(
    "/appointments",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_appointment_endpoint(
    dto: AppointmentCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = AppointmentBooking(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        title=dto.title.strip(),
        customer_name=dto.customer_name.strip(),
        customer_email=dto.customer_email,
        meeting_provider=dto.meeting_provider.upper(),
        meeting_url=f"https://meet.socionai.local/{uuid.uuid4().hex[:10]}",
        scheduled_at=dto.scheduled_at,
        duration_minutes=dto.duration_minutes,
        status="CONFIRMED",
        notes=dto.notes.strip(),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "title": row.title,
            "customer_name": row.customer_name,
            "meeting_provider": row.meeting_provider,
            "meeting_url": row.meeting_url,
            "scheduled_at": row.scheduled_at.isoformat(),
            "duration_minutes": row.duration_minutes,
            "status": row.status,
        }
    )


@router.patch(
    "/appointments/{appointment_id}/status",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def update_appointment_status_endpoint(
    appointment_id: uuid.UUID,
    dto: AppointmentStatusDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = (
        await db.execute(
            select(AppointmentBooking).where(
                AppointmentBooking.id == appointment_id,
                AppointmentBooking.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("Appointment not found.")
    row.status = dto.status.upper()
    await db.commit()
    return StandardResponseEnvelope(data={"id": str(row.id), "status": row.status})


@router.get("/orders", response_model=StandardResponseEnvelope[dict[str, Any]])
async def list_orders_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    rows = (
        (
            await db.execute(
                select(CustomerOrder)
                .where(CustomerOrder.organization_id == ctx.organization.id)
                .order_by(desc(CustomerOrder.created_at))
            )
        )
        .scalars()
        .all()
    )
    total_points = int(
        (
            await db.execute(
                select(func.coalesce(func.sum(CustomerOrder.loyalty_points_earned), 0)).where(
                    CustomerOrder.organization_id == ctx.organization.id
                )
            )
        ).scalar_one()
        or 0
    )
    return StandardResponseEnvelope(
        data={
            "loyalty_points_total": total_points,
            "orders": [
                {
                    "id": str(r.id),
                    "order_number": r.order_number,
                    "customer_name": r.customer_name,
                    "item_summary": r.item_summary,
                    "amount_cents": r.amount_cents,
                    "currency": r.currency,
                    "status": r.status,
                    "loyalty_points_earned": r.loyalty_points_earned,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ],
        }
    )


@router.post(
    "/orders",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_order_endpoint(
    dto: OrderCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    points = max(1, dto.amount_cents // 100)
    row = CustomerOrder(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        order_number=f"ORD-{uuid.uuid4().hex[:8].upper()}",
        customer_name=dto.customer_name.strip(),
        customer_email=dto.customer_email,
        item_summary=dto.item_summary.strip(),
        amount_cents=dto.amount_cents,
        currency=dto.currency.upper(),
        status="CONFIRMED",
        loyalty_points_earned=points,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "order_number": row.order_number,
            "loyalty_points_earned": row.loyalty_points_earned,
            "status": row.status,
        }
    )


@router.get("/review-requests", response_model=StandardResponseEnvelope[list[dict[str, Any]]])
async def list_review_requests_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(ReviewRequestCampaign)
                .where(ReviewRequestCampaign.organization_id == ctx.organization.id)
                .order_by(desc(ReviewRequestCampaign.created_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "recipient_name": r.recipient_name,
                "recipient_contact": r.recipient_contact,
                "channel": r.channel,
                "platform": r.platform,
                "status": r.status,
                "sent_at": r.sent_at.isoformat(),
            }
            for r in rows
        ]
    )


@router.post(
    "/review-requests",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_review_request_endpoint(
    dto: ReviewRequestCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = ReviewRequestCampaign(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        recipient_name=dto.recipient_name.strip(),
        recipient_contact=dto.recipient_contact.strip(),
        channel=dto.channel.upper(),
        platform=dto.platform.upper(),
        status="SENT",
        sent_at=datetime.now(timezone.utc),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "recipient_name": row.recipient_name,
            "channel": row.channel,
            "platform": row.platform,
            "status": row.status,
        }
    )


@router.get("/calls", response_model=StandardResponseEnvelope[list[dict[str, Any]]])
async def list_calls_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(CallRecord)
                .where(CallRecord.organization_id == ctx.organization.id)
                .order_by(desc(CallRecord.created_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "direction": r.direction,
                "phone_number": r.phone_number,
                "contact_name": r.contact_name,
                "duration_seconds": r.duration_seconds,
                "status": r.status,
                "transcript_summary": r.transcript_summary,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    )


@router.post(
    "/calls",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_call_record_endpoint(
    dto: CallRecordCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = CallRecord(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        direction=dto.direction.upper(),
        phone_number=dto.phone_number.strip(),
        contact_name=dto.contact_name,
        duration_seconds=dto.duration_seconds,
        status="COMPLETED",
        transcript_summary=dto.transcript_summary.strip()
        or f"Call with {dto.contact_name or dto.phone_number} logged via SocionAI Softphone.",
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "phone_number": row.phone_number,
            "status": row.status,
            "transcript_summary": row.transcript_summary,
        }
    )
