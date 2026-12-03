"""Transactional, bounded business facts shared by domain producers and consumers."""

from __future__ import annotations

import json
import uuid
from contextvars import ContextVar
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin

EVENT_FIELDS = frozenset(
    {
        "business_id",
        "location_id",
        "campaign_id",
        "contact_id",
        "conversation_id",
        "approval_instance_id",
        "content_schedule_id",
        "record_id",
        "status",
        "previous_status",
        "platform",
        "rating",
        "lead_status",
        "lead_score",
        "is_vip",
        "message_type",
        "occurred_at",
        "lead_id",
        "opportunity_id",
        "activity_id",
        "segment_id",
        "owner_user_id",
        "lifecycle_stage",
        "customer_status",
        "amount_cents",
        "member_count",
    }
)
EVENT_TYPES = frozenset(
    {
        "contact.created",
        "lead.created",
        "inbox.comment_received",
        "manual",
        "schedule",
        "business.created",
        "campaign.created",
        "campaign.status_changed",
        "contact.updated",
        "inbox.message_received",
        "review.received",
        "approval.completed",
        "approval.rejected",
        "crm.lead_qualified",
        "crm.lead_score_changed",
        "crm.contact_assigned",
        "crm.opportunity_created",
        "crm.opportunity_stage_changed",
        "crm.opportunity_won",
        "crm.opportunity_lost",
        "crm.customer_converted",
        "crm.customer_inactive",
        "crm.followup_overdue",
        "crm.segment_membership_changed",
        "seo.audit_completed",
        "seo.critical_issue_detected",
        "seo.domain_verification_failed",
        "seo.sitemap_unavailable",
        "seo.keyword_performance_changed",
        "seo.local_profile_inconsistency",
        "seo.smo_profile_health_changed",
        "seo.scheduled_audit_failed",
    }
)
event_lineage: ContextVar[tuple[uuid.UUID, int] | None] = ContextVar("event_lineage", default=None)


def stage_business_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    event_type: str,
    business_id: uuid.UUID,
    facts: dict,
    lineage: tuple[uuid.UUID, int] | None = None,
) -> uuid.UUID:
    """Stage one fact for a genuine domain transition in its current transaction."""
    if event_type not in EVENT_TYPES:
        raise ValueError("Unsupported business event type.")
    event_id = uuid.uuid4()
    lineage = lineage or event_lineage.get()
    root_id, depth = (lineage[0], lineage[1] + 1) if lineage else (event_id, 0)
    if depth > 8:
        raise ValueError("Automation event depth exceeded.")
    db.add(
        DomainEvent(
            id=event_id,
            organization_id=organization_id,
            tenant_id=organization_id,
            event_key=f"domain:{event_id}",
            event_type=event_type,
            business_id=business_id,
            root_event_id=root_id,
            depth=depth,
            payload=validate_facts(facts),
        )
    )
    return event_id


class DomainEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Outbox records commit atomically with their originating domain changes."""

    __tablename__ = "domain_events"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_domain_events_org_id"),
        UniqueConstraint("organization_id", "event_key", name="uq_domain_events_key"),
        CheckConstraint("tenant_id = organization_id", name="ck_domain_events_tenant"),
        CheckConstraint("depth >= 0 AND depth <= 8", name="ck_domain_events_depth"),
        Index("ix_domain_events_org_created", "organization_id", text("created_at DESC")),
        Index("ix_domain_events_tenant_created", "tenant_id", text("created_at DESC")),
        Index("ix_domain_events_pending", "organization_id", "dispatched_at", "created_at"),
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id"), index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    event_key: Mapped[str] = mapped_column(String(160))
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id"), index=True
    )
    root_event_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


def validate_facts(facts: dict) -> dict:
    """No arbitrary strings, nested objects, credentials or executable templates."""
    if set(facts) - EVENT_FIELDS:
        raise ValueError("Unsupported business event fields.")
    for value in facts.values():
        if not isinstance(value, (str, int, float, bool, type(None))) or (
            isinstance(value, str) and len(value) > 128
        ):
            raise ValueError("Business facts must be small scalar values.")
    if len(json.dumps(facts, allow_nan=False)) > 4096:
        raise ValueError("Business event exceeds its size limit.")
    return dict(facts)


async def publish_business_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    event_type: str,
    event_key: str,
    business_id: uuid.UUID | None,
    facts: dict,
) -> uuid.UUID:
    """Insert without committing; repeated keys retain the original event identity."""
    if event_type not in EVENT_TYPES or not event_key or len(event_key) > 160:
        raise ValueError("Unsupported business event identity.")
    payload = validate_facts(facts)
    event_id = uuid.uuid4()
    lineage = event_lineage.get()
    root_id, depth = (lineage[0], lineage[1] + 1) if lineage else (event_id, 0)
    if depth > 8:
        raise ValueError("Automation event depth exceeded.")
    result = await db.execute(
        insert(DomainEvent)
        .values(
            id=event_id,
            organization_id=organization_id,
            tenant_id=organization_id,
            event_key=event_key,
            event_type=event_type,
            business_id=business_id,
            root_event_id=root_id,
            depth=depth,
            payload=payload,
        )
        .on_conflict_do_update(
            index_elements=["organization_id", "event_key"],
            set_={"event_key": event_key},
        )
        .returning(DomainEvent.id)
    )
    return result.scalar_one()


async def domain_effect_recorded(
    db: AsyncSession, *, organization_id: uuid.UUID, operation_id: uuid.UUID
) -> bool:
    """Read a domain effect receipt without exposing another module's internals."""
    return (
        await db.execute(
            select(DomainEvent.id).where(
                DomainEvent.organization_id == organization_id,
                DomainEvent.event_key == f"effect:{operation_id}",
                DomainEvent.event_type == "automation.effect_recorded",
            )
        )
    ).scalar_one_or_none() is not None


def record_domain_effect(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID,
    operation_id: uuid.UUID,
    facts: dict,
) -> None:
    """Commit an internal receipt with the domain mutation, including no-op outcomes.

    Internal receipts are already dispatched and cannot be selected as triggers.
    This prevents crash recovery from overwriting a later human modification.
    """
    from datetime import timezone

    now = datetime.now(timezone.utc)
    lineage = event_lineage.get()
    db.add(
        DomainEvent(
            id=uuid.uuid4(),
            organization_id=organization_id,
            tenant_id=organization_id,
            event_key=f"effect:{operation_id}",
            event_type="automation.effect_recorded",
            business_id=business_id,
            root_event_id=lineage[0] if lineage else operation_id,
            depth=lineage[1] if lineage else 0,
            payload=validate_facts(facts),
            dispatched_at=now,
        )
    )
