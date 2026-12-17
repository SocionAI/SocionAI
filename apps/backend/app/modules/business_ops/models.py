"""SQLAlchemy 2.0 models for Business Operations Suite (Phase 3)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, Uuid, desc
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AppointmentBooking(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "appointment_bookings"
    __table_args__ = (Index("ix_appt_org_sched", "organization_id", desc("scheduled_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    meeting_provider: Mapped[str] = mapped_column(String(32), default="ZOOM", nullable=False)
    meeting_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class CustomerOrder(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_orders"
    __table_args__ = (Index("ix_cust_orders_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    order_number: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    item_summary: Mapped[str] = mapped_column(String(300), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(12), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False)
    loyalty_points_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ReviewRequestCampaign(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "review_request_campaigns"
    __table_args__ = (Index("ix_rev_req_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(160), nullable=False)
    recipient_contact: Mapped[str] = mapped_column(String(255), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), default="EMAIL", nullable=False)
    platform: Mapped[str] = mapped_column(String(48), default="GOOGLE", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SENT", nullable=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class CallRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "call_records"
    __table_args__ = (Index("ix_call_rec_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    direction: Mapped[str] = mapped_column(String(16), default="OUTGOING", nullable=False)
    phone_number: Mapped[str] = mapped_column(String(40), nullable=False)
    contact_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    transcript_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
