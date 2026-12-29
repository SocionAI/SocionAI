"""
SQLAlchemy 2.0 Declarative Models for X (Twitter) API v2 Integration.
All 9 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS)
and reuse Prompt 17 OAuth/Vault/Webhooks/Sync and Prompt 16 Business/Location models.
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

# ── Enumerations ──────────────────────────────────────────────────────────────


class XApiTier(str, enum.Enum):
    FREE = "FREE"
    BASIC = "BASIC"
    PAY_PER_USE = "PAY_PER_USE"
    PRO = "PRO"
    ENTERPRISE = "ENTERPRISE"


class XMediaCategory(str, enum.Enum):
    TWEET_IMAGE = "tweet_image"
    TWEET_GIF = "tweet_gif"
    TWEET_VIDEO = "tweet_video"


class XMediaProcessingState(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class XPostType(str, enum.Enum):
    SINGLE = "SINGLE"
    MEDIA = "MEDIA"
    REPLY = "REPLY"
    QUOTE = "QUOTE"
    THREAD = "THREAD"


class XPostWorkflowStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SCHEDULED = "SCHEDULED"
    QUEUED = "QUEUED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    PARTIALLY_FAILED = "PARTIALLY_FAILED"
    FAILED = "FAILED"
    DELETED = "DELETED"
    CANCELLED = "CANCELLED"


class XThreadSegmentStatus(str, enum.Enum):
    PENDING = "PENDING"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    DELETED = "DELETED"


class XMentionItemType(str, enum.Enum):
    MENTION = "MENTION"
    REPLY = "REPLY"
    CONVERSATION = "CONVERSATION"


class XMentionModerationStatus(str, enum.Enum):
    OPEN = "OPEN"
    REPLIED = "REPLIED"
    IGNORED = "IGNORED"
    ARCHIVED = "ARCHIVED"


class XAnalyticsScope(str, enum.Enum):
    ACCOUNT = "ACCOUNT"
    POST = "POST"


# ── Discovered X Account & Business Mapping ───────────────────────────────────


class XAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Connected X API v2 user account discovered via GET /2/users/me."""

    __tablename__ = "x_accounts"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "connection_id",
            "x_user_id",
            name="uq_x_accounts_org_conn_user",
        ),
        Index("ix_x_accounts_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    x_user_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_type: Mapped[str] = mapped_column(String(32), default="none", nullable=False)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    api_tier: Mapped[str] = mapped_column(
        String(40), default=XApiTier.PAY_PER_USE.value, nullable=False
    )
    uses_byok: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=1800, nullable=False)
    webhooks_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tweet_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    listed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    mentions_since_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tweets_since_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    mappings: Mapped[list[XBusinessMapping]] = relationship(
        "XBusinessMapping", back_populates="x_account", cascade="all, delete-orphan"
    )


class XBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a connected X account to a SocionAI Business or optional BusinessLocation branch."""

    __tablename__ = "x_business_mappings"
    __table_args__ = (
        Index("ix_x_business_mappings_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    x_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default_for_publishing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    x_account: Mapped[XAccount] = relationship("XAccount", back_populates="mappings")


# ── Media, Publishing & Threads ───────────────────────────────────────────────


class XMediaAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks staged media assets & X API v2 chunked upload lifecycle (/2/media/upload/*)."""

    __tablename__ = "x_media_assets"
    __table_args__ = (
        Index("ix_x_media_assets_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_post_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_posts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    media_category: Mapped[str] = mapped_column(String(32), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1500), nullable=True)
    alt_text: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    external_media_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    media_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    processing_state: Mapped[str] = mapped_column(
        String(32), default=XMediaProcessingState.PENDING.value, nullable=False
    )
    check_after_secs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    raw_response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class XPost(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """X Post or Thread Campaign supporting single, media, reply, quote & multi-tweet threads."""

    __tablename__ = "x_posts"
    __table_args__ = (
        Index("ix_x_posts_org_created", "organization_id", desc("created_at")),
        Index("ix_x_posts_status_sched", "status", "scheduled_at"),
        Index("ix_x_posts_org_idempotency", "organization_id", "idempotency_key"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    x_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    post_type: Mapped[str] = mapped_column(
        String(30), default=XPostType.SINGLE.value, nullable=False
    )
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reply_settings: Mapped[str | None] = mapped_column(String(32), nullable=True)
    in_reply_to_tweet_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    quote_tweet_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    media_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=XPostWorkflowStatus.DRAFT.value, index=True, nullable=False
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_upstream_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    external_tweet_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider_response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    thread_segments: Mapped[list[XPostThread]] = relationship(
        "XPostThread",
        back_populates="post",
        cascade="all, delete-orphan",
        order_by="XPostThread.segment_index",
        lazy="selectin",
    )


class XPostThread(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Sequential ordered tweet segments for X threads supporting partial-failure resume."""

    __tablename__ = "x_post_threads"
    __table_args__ = (
        UniqueConstraint("x_post_id", "segment_index", name="uq_x_post_threads_post_idx"),
        Index("ix_x_post_threads_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_post_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_posts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    media_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    in_reply_to_tweet_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    external_tweet_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=XThreadSegmentStatus.PENDING.value, nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider_response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    post: Mapped[XPost] = relationship("XPost", back_populates="thread_segments")


# ── Mentions, Engagement & Search Monitors ────────────────────────────────────


class XMentionAndReply(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Synced mentions, conversation replies & manual operator engagement state."""

    __tablename__ = "x_mentions_and_replies"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "x_account_db_id",
            "external_tweet_id",
            name="uq_x_mentions_org_acc_tweet",
        ),
        Index("ix_x_mentions_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_tweet_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    in_reply_to_tweet_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    item_type: Mapped[str] = mapped_column(
        String(32), default=XMentionItemType.MENTION.value, nullable=False
    )
    author_x_user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    author_username: Mapped[str] = mapped_column(String(64), nullable=False)
    author_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    tweet_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    moderation_status: Mapped[str] = mapped_column(
        String(32), default=XMentionModerationStatus.OPEN.value, index=True, nullable=False
    )
    reply_external_tweet_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reply_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replied_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    liked_by_account: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reposted_by_account: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class XAnalyticsSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Time-series X account and post analytics snapshot.
    Stores author-owned non_public_metrics / organic_metrics before the 30-day upstream window expires.
    """

    __tablename__ = "x_analytics_snapshots"
    __table_args__ = (Index("ix_x_analytics_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_post_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_posts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    snapshot_scope: Mapped[str] = mapped_column(
        String(32), default=XAnalyticsScope.ACCOUNT.value, nullable=False
    )
    external_tweet_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tweet_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    listed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    replies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reposts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quotes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bookmarks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    url_link_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    user_profile_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    includes_non_public_metrics: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    non_public_window_expired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class XSearchMonitor(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Scoped 7-day /2/tweets/search/recent monitor with strict daily FinOps read-budget guards."""

    __tablename__ = "x_search_monitors"
    __table_args__ = (
        Index("ix_x_search_monitors_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    query_string: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    since_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    max_results_per_run: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    daily_read_budget: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    reads_consumed_today: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    budget_reset_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    last_executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_results_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recent_results_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )


class XSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Auditable X API v2 synchronization log tracking read-cost units and cursors."""

    __tablename__ = "x_sync_logs"
    __table_args__ = (Index("ix_x_sync_logs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    x_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("x_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sync_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="SUCCESS", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    api_calls_made: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_read_units: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cursor_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
