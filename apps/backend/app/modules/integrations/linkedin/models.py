"""
SQLAlchemy 2.0 Declarative Models for LinkedIn Professional & Organization Integration.
All 7 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS)
and reuse Prompt 17 connections/vault/webhooks/sync and Prompt 16 businesses/locations.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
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

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin

# ── Enumerations ──────────────────────────────────────────────────────────────


class LinkedInAuthProfile(str, enum.Enum):
    COMMUNITY_MANAGEMENT = "COMMUNITY_MANAGEMENT"
    MEMBER_SHARE_OIDC = "MEMBER_SHARE_OIDC"


class LinkedInTargetType(str, enum.Enum):
    ORGANIZATION = "ORGANIZATION"
    MEMBER = "MEMBER"


class LinkedInContentFormat(str, enum.Enum):
    TEXT = "TEXT"
    ARTICLE = "ARTICLE"
    IMAGE = "IMAGE"
    MULTI_IMAGE = "MULTI_IMAGE"
    VIDEO = "VIDEO"
    DOCUMENT = "DOCUMENT"
    POLL = "POLL"


class LinkedInPostVisibility(str, enum.Enum):
    PUBLIC = "PUBLIC"
    CONNECTIONS = "CONNECTIONS"
    LOGGED_IN = "LOGGED_IN"


class LinkedInPostWorkflowStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SCHEDULED = "SCHEDULED"
    QUEUED = "QUEUED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class LinkedInCommentModerationStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    REPLIED = "REPLIED"
    DELETED = "DELETED"


class LinkedInAnalyticsScope(str, enum.Enum):
    SHARE_STATS = "SHARE_STATS"
    FOLLOWER_STATS = "FOLLOWER_STATS"
    PAGE_STATS = "PAGE_STATS"
    MEMBER_POST_STATS = "MEMBER_POST_STATS"


# ── Models ────────────────────────────────────────────────────────────────────


class LinkedInMemberProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Discovered LinkedIn member identity authenticated via OpenID Connect (/v2/userinfo)."""

    __tablename__ = "linkedin_member_profiles"
    __table_args__ = (
        UniqueConstraint("connection_id", "person_urn", name="uq_li_member_conn_urn"),
        Index("ix_li_members_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    person_urn: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    member_sub: Mapped[str] = mapped_column(String(128), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    headline: Mapped[str | None] = mapped_column(String(500), nullable=True)
    vanity_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    can_publish_member_posts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_read_member_analytics: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sync_cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LinkedInOrganization(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Discovered LinkedIn Company Page authorized via /rest/organizationAcls."""

    __tablename__ = "linkedin_organizations"
    __table_args__ = (
        UniqueConstraint("connection_id", "organization_urn", name="uq_li_org_conn_urn"),
        Index("ix_li_orgs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    organization_urn: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    linkedin_org_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    localized_name: Mapped[str] = mapped_column(String(255), nullable=False)
    vanity_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    acl_roles_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    acl_state: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    can_publish_org_posts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_moderate_org_comments: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_read_org_analytics: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    followers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=900, nullable=False)
    webhook_subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    api_tier: Mapped[str] = mapped_column(String(32), default="DEVELOPMENT", nullable=False)
    sync_cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LinkedInBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Explicit mapping between SocionAI Business/Branch and a LinkedIn Organization or Member Profile."""

    __tablename__ = "linkedin_business_mappings"
    __table_args__ = (Index("ix_li_mappings_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_type: Mapped[str] = mapped_column(
        String(32), default=LinkedInTargetType.ORGANIZATION.value, nullable=False
    )
    linkedin_organization_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    linkedin_member_profile_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_member_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default_for_publishing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    linkedin_organization: Mapped[LinkedInOrganization | None] = relationship(
        "LinkedInOrganization",
        lazy="selectin",
    )
    linkedin_member_profile: Mapped[LinkedInMemberProfile | None] = relationship(
        "LinkedInMemberProfile",
        lazy="selectin",
    )


class LinkedInPost(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Unified LinkedIn post & SocionAI Celery scheduled post record (/rest/posts)."""

    __tablename__ = "linkedin_posts"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_li_post_org_idem"),
        Index(
            "ix_li_posts_org_sched",
            "organization_id",
            "workflow_status",
            "scheduled_for",
        ),
        Index("ix_li_posts_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_type: Mapped[str] = mapped_column(
        String(32), default=LinkedInTargetType.ORGANIZATION.value, nullable=False
    )
    author_urn: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    linkedin_organization_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    linkedin_member_profile_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_member_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    content_format: Mapped[str] = mapped_column(
        String(32), default=LinkedInContentFormat.TEXT.value, nullable=False
    )
    commentary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(32), default=LinkedInPostVisibility.PUBLIC.value, nullable=False
    )
    article_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    article_title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    article_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    article_thumbnail_urn: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_items_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    poll_options_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    uploaded_asset_urns_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    workflow_status: Mapped[str] = mapped_column(
        String(32), default=LinkedInPostWorkflowStatus.DRAFT.value, nullable=False, index=True
    )
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_post_urn: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    permalink: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LinkedInComment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Synced LinkedIn social comments and manual operator moderation audit state."""

    __tablename__ = "linkedin_comments"
    __table_args__ = (
        UniqueConstraint("organization_id", "external_comment_urn", name="uq_li_comment_org_urn"),
        Index("ix_li_comments_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    linkedin_organization_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    linkedin_post_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_posts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_post_urn: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    external_comment_urn: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    parent_comment_urn: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_urn: Mapped[str | None] = mapped_column(String(128), nullable=True)
    author_name: Mapped[str] = mapped_column(String(255), nullable=False)
    message_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    likes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reactions_summary_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    moderation_status: Mapped[str] = mapped_column(
        String(32), default=LinkedInCommentModerationStatus.ACTIVE.value, nullable=False
    )
    replied_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replied_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    comment_created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LinkedInAnalyticsSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """LinkedIn Organization Share, Follower, Page, and scoped Member Post Analytics snapshots."""

    __tablename__ = "linkedin_analytics_snapshots"
    __table_args__ = (Index("ix_li_analytics_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_type: Mapped[str] = mapped_column(
        String(32), default=LinkedInTargetType.ORGANIZATION.value, nullable=False
    )
    linkedin_organization_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    linkedin_member_profile_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("linkedin_member_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    target_urn: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    post_urn: Mapped[str | None] = mapped_column(String(255), nullable=True)
    metric_scope: Mapped[str] = mapped_column(
        String(64), default=LinkedInAnalyticsScope.SHARE_STATS.value, nullable=False
    )
    period_type: Mapped[str] = mapped_column(String(32), default="DAY", nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engagement_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    followers_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    followers_gained: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_visitors: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    demographics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    raw_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class LinkedInSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Operational sync, webhook, and quota telemetry log for LinkedIn accounts."""

    __tablename__ = "linkedin_sync_logs"
    __table_args__ = (Index("ix_li_sync_logs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sync_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SUCCEEDED", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rate_limit_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
