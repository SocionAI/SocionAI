"""
Engagement, Support, Directory Sync, Partner Ops, Availability & IVR Models (Phase 4).
All tables are tenant-scoped with organization_id + tenant_id and PostgreSQL RLS.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SupportTicket(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "support_tickets"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(48), default="GENERAL", nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="NORMAL", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)


class SupportTicketMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "support_ticket_messages"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("support_tickets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sender_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class KnowledgeBaseArticle(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "knowledge_base_articles"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="FAQ", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CustomerHealthScore(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_health_scores"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    risk_tier: Mapped[str] = mapped_column(String(24), default="LOW", nullable=False)
    signals_json: Mapped[dict[str, object]] = mapped_column(JSON, default=dict, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CustomerLoyaltyLedger(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "customer_loyalty_ledgers"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    reference_id: Mapped[str | None] = mapped_column(String(120), nullable=True)


class BusinessDirectoryListing(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "business_directory_listings"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    directory_key: Mapped[str] = mapped_column(String(64), nullable=False)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    address_line: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(48), nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sync_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PartnerVerificationDoc(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "partner_verification_docs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    doc_type: Mapped[str] = mapped_column(String(64), nullable=False)
    document_url: Mapped[str] = mapped_column(String(500), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    reviewer_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)


class PartnerPayoutLedger(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "partner_payout_ledgers"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    amount_usd: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(12), default="USD", nullable=False)
    payout_status: Mapped[str] = mapped_column(String(32), default="SCHEDULED", nullable=False)
    period_label: Mapped[str] = mapped_column(String(48), nullable=False)


class StaffAvailabilityRule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "staff_availability_rules"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    staff_name: Mapped[str] = mapped_column(String(160), nullable=False)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon..6=Sun
    start_time_hhmm: Mapped[str] = mapped_column(String(5), nullable=False)
    end_time_hhmm: Mapped[str] = mapped_column(String(5), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class IvrQueueConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ivr_queue_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    queue_name: Mapped[str] = mapped_column(String(120), nullable=False)
    greeting_prompt: Mapped[str] = mapped_column(String(500), nullable=False)
    require_recording_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    voice_ai_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
