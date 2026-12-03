"""
SQLAlchemy 2.0 Declarative Models for Unified Campaign Management & Orchestration.
All 13 tenant-scoped tables enforce organization_id + PostgreSQL ENABLE/FORCE ROW LEVEL SECURITY
with strict composite (organization_id, created_at DESC) indexes and FK b-tree indexes.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class CampaignStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PLANNED = "PLANNED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SCHEDULED = "SCHEDULED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    ARCHIVED = "ARCHIVED"
    FAILED = "FAILED"


class CampaignObjective(str, enum.Enum):
    BRAND_AWARENESS = "BRAND_AWARENESS"
    REACH = "REACH"
    TRAFFIC = "TRAFFIC"
    ENGAGEMENT = "ENGAGEMENT"
    LEAD_GENERATION = "LEAD_GENERATION"
    CONVERSIONS = "CONVERSIONS"
    APP_PROMOTION = "APP_PROMOTION"
    VIDEO_VIEWS = "VIDEO_VIEWS"
    LOCAL_STORE_VISITS = "LOCAL_STORE_VISITS"
    PRODUCT_LAUNCH = "PRODUCT_LAUNCH"
    EVENT_PROMOTION = "EVENT_PROMOTION"
    CUSTOMER_RETENTION = "CUSTOMER_RETENTION"


class CampaignPriority(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class CampaignTaskStatus(str, enum.Enum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    BLOCKED = "BLOCKED"
    DONE = "DONE"


class Campaign(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Master omnichannel marketing campaign aggregate root."""

    __tablename__ = "campaigns"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_camp_org_code"),
        UniqueConstraint("organization_id", "idempotency_key", name="uq_camp_org_idemp"),
        Index("ix_camp_org_created", "organization_id", desc("created_at")),
        Index("ix_camp_org_status_dates", "organization_id", "status", "start_at", "end_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    parent_campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    active_approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("approval_instances.id", ondelete="SET NULL"), nullable=True, index=True
    )

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    objective: Mapped[str] = mapped_column(
        String(48), default=CampaignObjective.BRAND_AWARENESS.value, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=CampaignStatus.DRAFT.value, nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(
        String(24), default=CampaignPriority.MEDIUM.value, nullable=False
    )

    start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)

    approval_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default="NONE", nullable=False, index=True
    )
    target_kpi_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    wizard_step: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    wizard_payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    channels: Mapped[list[CampaignChannel]] = relationship(
        "CampaignChannel",
        back_populates="campaign",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    budget: Mapped[CampaignBudget | None] = relationship(
        "CampaignBudget",
        back_populates="campaign",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class CampaignChannel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Channel execution binding linking Campaign to connected platform accounts and ad/messaging engines."""

    __tablename__ = "campaign_channels"
    __table_args__ = (
        Index("ix_camp_ch_org_created", "organization_id", desc("created_at")),
        Index("ix_camp_ch_camp_provider", "campaign_id", "provider_key"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    integration_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    linked_google_ads_campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("google_ads_campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    linked_whatsapp_campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("whatsapp_campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )

    provider_key: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    channel_type: Mapped[str] = mapped_column(String(32), default="SOCIAL_ORGANIC", nullable=False)
    publishing_mode: Mapped[str] = mapped_column(String(32), default="ORGANIC_POST", nullable=False)
    external_account_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    external_account_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    capability_status: Mapped[str] = mapped_column(String(32), default="SUPPORTED", nullable=False)
    capability_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    sync_status: Mapped[str] = mapped_column(String(32), default="READY", nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    campaign: Mapped[Campaign] = relationship("Campaign", back_populates="channels")


class CampaignAssetLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Links AI Creative Studio drafts/media, publishing media, and scheduled posts to a campaign."""

    __tablename__ = "campaign_asset_links"
    __table_args__ = (
        Index("ix_camp_asset_org_created", "organization_id", desc("created_at")),
        Index("ix_camp_asset_camp_kind", "campaign_id", "asset_kind"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ai_content_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_generated_contents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_generated_media_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    publishing_media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("publishing_media_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    content_schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="SET NULL"), nullable=True, index=True
    )
    creative_project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    creative_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_brand_assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_template_id: Mapped[str | None] = mapped_column(String(160), nullable=True)

    asset_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    variant_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class CampaignAudienceSegment(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Reusable audience segment evaluating InboxContact & opt-in/suppression rules."""

    __tablename__ = "campaign_audience_segments"
    __table_args__ = (Index("ix_camp_aud_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    segment_type: Mapped[str] = mapped_column(String(40), default="INBOX_LEADS", nullable=False)
    filter_rules_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    consent_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    estimated_reach: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    opted_in_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    suppressed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CampaignAudienceLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Binds reusable Audience Segments cleanly to specific Campaigns."""

    __tablename__ = "campaign_audience_links"
    __table_args__ = (
        UniqueConstraint("campaign_id", "segment_id", name="uq_camp_aud_link"),
        Index("ix_camp_aud_link_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("campaign_audience_segments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_exclusion: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    estimated_count_snapshot: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class CampaignBudget(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Master planned-vs-actual campaign budget ledger with threshold alerting."""

    __tablename__ = "campaign_budgets"
    __table_args__ = (
        UniqueConstraint("campaign_id", name="uq_camp_budget_campaign"),
        Index("ix_camp_budget_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )

    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    planned_budget_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    approved_budget_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    committed_spend_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    actual_spend_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    alert_threshold_pct: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    alert_80_triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    alert_100_triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    campaign: Mapped[Campaign] = relationship("Campaign", back_populates="budget")
    allocations: Mapped[list[CampaignBudgetAllocation]] = relationship(
        "CampaignBudgetAllocation",
        back_populates="budget",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class CampaignBudgetAllocation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-channel budget split and actual spend tracker linked to CampaignBudget."""

    __tablename__ = "campaign_budget_allocations"
    __table_args__ = (Index("ix_camp_alloc_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    budget_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaign_budgets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_channel_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("campaign_channels.id", ondelete="SET NULL"), nullable=True, index=True
    )

    provider_key: Mapped[str] = mapped_column(String(48), nullable=False)
    planned_amount_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    allocated_amount_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    actual_spend_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    daily_cap_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    budget: Mapped[CampaignBudget] = relationship("CampaignBudget", back_populates="allocations")


class CampaignUtmConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Validated UTM attribution link configurations bound to campaigns."""

    __tablename__ = "campaign_utm_configs"
    __table_args__ = (Index("ix_camp_utm_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )

    label: Mapped[str] = mapped_column(String(160), nullable=False)
    base_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    utm_source: Mapped[str] = mapped_column(String(120), nullable=False)
    utm_medium: Mapped[str] = mapped_column(String(120), nullable=False)
    utm_campaign: Mapped[str] = mapped_column(String(160), nullable=False)
    utm_term: Mapped[str | None] = mapped_column(String(120), nullable=True)
    utm_content: Mapped[str | None] = mapped_column(String(120), nullable=True)
    generated_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    click_target_provider: Mapped[str | None] = mapped_column(String(48), nullable=True)


class CampaignMetricSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Daily channel-attributed performance metrics supporting live, GA4, and sandbox snapshots."""

    __tablename__ = "campaign_metric_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "provider_key",
            "metric_date",
            "source_type",
            name="uq_camp_metric_day_src",
        ),
        Index("ix_camp_metric_org_created", "organization_id", desc("created_at")),
        Index("ix_camp_metric_camp_date", "campaign_id", "metric_date"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )

    provider_key: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    metric_date: Mapped[date] = mapped_column(Date, nullable=False)
    impressions: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    reach: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    engagements: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    leads: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conversions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_views: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    spend_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    revenue_cents: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="SYNCED_LIVE", nullable=False)
    raw_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class CampaignStatusHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit trail of campaign lifecycle state transitions."""

    __tablename__ = "campaign_status_history"
    __table_args__ = (Index("ix_camp_hist_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class CampaignTask(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Team execution task checklist bound to a campaign."""

    __tablename__ = "campaign_tasks"
    __table_args__ = (
        Index("ix_camp_task_org_created", "organization_id", desc("created_at")),
        Index("ix_camp_task_camp_status", "campaign_id", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignee_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=CampaignTaskStatus.TODO.value, nullable=False
    )
    priority: Mapped[str] = mapped_column(
        String(24), default=CampaignPriority.MEDIUM.value, nullable=False
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CampaignComment(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Internal team collaboration comments on a campaign."""

    __tablename__ = "campaign_comments"
    __table_args__ = (Index("ix_camp_comment_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    parent_comment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("campaign_comments.id", ondelete="SET NULL"), nullable=True, index=True
    )

    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CampaignActivity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Chronological collaboration & orchestration activity timeline per campaign."""

    __tablename__ = "campaign_activities"
    __table_args__ = (Index("ix_camp_act_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    activity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
