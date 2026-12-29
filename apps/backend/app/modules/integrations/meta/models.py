"""
SQLAlchemy 2.0 Declarative Models for Meta (Facebook & Instagram) Business Integration.
All tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS)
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
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin

# ── Enumerations ──────────────────────────────────────────────────────────────


class MetaAuthFlowType(str, enum.Enum):
    FACEBOOK_LOGIN = "FACEBOOK_LOGIN"
    INSTAGRAM_LOGIN = "INSTAGRAM_LOGIN"


class MetaInstagramAccountType(str, enum.Enum):
    BUSINESS = "BUSINESS"
    MEDIA_CREATOR = "MEDIA_CREATOR"
    PERSONAL = "PERSONAL"


class MetaTargetPlatform(str, enum.Enum):
    FACEBOOK_PAGE = "FACEBOOK_PAGE"
    INSTAGRAM = "INSTAGRAM"


class MetaMediaType(str, enum.Enum):
    TEXT = "TEXT"
    LINK = "LINK"
    PHOTO = "PHOTO"
    MULTI_PHOTO = "MULTI_PHOTO"
    VIDEO = "VIDEO"
    REELS = "REELS"
    STORIES = "STORIES"
    CAROUSEL = "CAROUSEL"


class MetaPostWorkflowStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SCHEDULED = "SCHEDULED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class MetaContainerStatus(str, enum.Enum):
    NOT_APPLICABLE = "NOT_APPLICABLE"
    IN_PROGRESS = "IN_PROGRESS"
    FINISHED = "FINISHED"
    PUBLISHED = "PUBLISHED"
    ERROR = "ERROR"
    EXPIRED = "EXPIRED"


class MetaCommentReplyStatus(str, enum.Enum):
    UNREPLIED = "UNREPLIED"
    REPLIED = "REPLIED"
    HIDDEN = "HIDDEN"
    DELETED = "DELETED"


class MetaSyncType(str, enum.Enum):
    PAGES_DISCOVERY = "PAGES_DISCOVERY"
    IG_DISCOVERY = "IG_DISCOVERY"
    POSTS = "POSTS"
    COMMENTS = "COMMENTS"
    INSIGHTS = "INSIGHTS"
    WEBHOOK = "WEBHOOK"


# ── Models ────────────────────────────────────────────────────────────────────


class MetaFacebookPage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Discovered managed Facebook Page with AES-256-GCM encrypted Page Access Token."""

    __tablename__ = "meta_facebook_pages"
    __table_args__ = (
        UniqueConstraint("connection_id", "page_id", name="uq_meta_fb_conn_page"),
        Index("ix_meta_fb_pages_org_created", "organization_id", desc("created_at")),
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
    page_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    page_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(255), nullable=True)
    about: Mapped[str | None] = mapped_column(Text, nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tasks_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    has_create_content_task: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_manage_task: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_moderate_task: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Page Access Token encrypted at rest with TokenVaultService (org+conn+page AAD)
    page_access_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_key_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    has_linked_instagram: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    linked_ig_user_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    webhook_subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webhook_fields_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    followers_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sync_cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class MetaInstagramAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Discovered Instagram Professional (Business or Creator) account; personal rejected."""

    __tablename__ = "meta_instagram_accounts"
    __table_args__ = (
        UniqueConstraint("connection_id", "ig_user_id", name="uq_meta_ig_conn_user"),
        Index("ix_meta_ig_accounts_org_created", "organization_id", desc("created_at")),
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
    linked_facebook_page_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_facebook_pages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ig_user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    account_type: Mapped[str] = mapped_column(
        String(32), default=MetaInstagramAccountType.BUSINESS.value, nullable=False
    )
    auth_flow_type: Mapped[str] = mapped_column(
        String(32), default=MetaAuthFlowType.FACEBOOK_LOGIN.value, nullable=False
    )
    linked_facebook_page_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    biography: Mapped[str | None] = mapped_column(Text, nullable=True)
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    follows_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    media_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_publish_quota_total: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    daily_publish_quota_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    webhook_subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sync_cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class MetaBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Explicit mapping between SocionAI Business/Branch and discovered Meta FB Page or IG Account."""

    __tablename__ = "meta_business_mappings"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "mapping_fingerprint",
            name="uq_meta_org_mapping_fingerprint",
        ),
        Index("ix_meta_mappings_org_created", "organization_id", desc("created_at")),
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
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    facebook_page_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_facebook_pages.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    instagram_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_instagram_accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    mapping_fingerprint: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )


class MetaSocialPost(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Single-platform or unified cross-platform Meta social post record."""

    __tablename__ = "meta_social_posts"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_meta_post_org_idem"),
        Index("ix_meta_posts_org_created", "organization_id", desc("created_at")),
        Index("ix_meta_posts_org_sched", "organization_id", "workflow_status", "scheduled_for"),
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
    campaign_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    caption: Mapped[str] = mapped_column(Text, default="", nullable=False)
    link_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_items_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    targeting_platforms_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    workflow_status: Mapped[str] = mapped_column(
        String(32), default=MetaPostWorkflowStatus.DRAFT.value, nullable=False, index=True
    )
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    targets: Mapped[list["MetaSocialPostTarget"]] = relationship(
        "MetaSocialPostTarget",
        back_populates="social_post",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class MetaSocialPostTarget(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-destination execution record tracking FB Page & IG Container lifecycle independently."""

    __tablename__ = "meta_social_post_targets"
    __table_args__ = (
        Index("ix_meta_post_targets_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    social_post_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_social_posts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    facebook_page_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_facebook_pages.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    instagram_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_instagram_accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    destination_media_type: Mapped[str] = mapped_column(String(32), nullable=False)
    workflow_status: Mapped[str] = mapped_column(
        String(32), default=MetaPostWorkflowStatus.DRAFT.value, nullable=False, index=True
    )
    ig_container_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ig_child_container_ids_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    ig_container_status: Mapped[str] = mapped_column(
        String(32), default=MetaContainerStatus.NOT_APPLICABLE.value, nullable=False
    )
    external_post_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    permalink: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    social_post: Mapped["MetaSocialPost"] = relationship("MetaSocialPost", back_populates="targets")


class MetaSocialComment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Facebook Page post comment or Instagram media comment (manual moderation only)."""

    __tablename__ = "meta_social_comments"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "external_comment_id",
            name="uq_meta_comment_org_plat_ext",
        ),
        Index("ix_meta_comments_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    facebook_page_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_facebook_pages.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    instagram_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_instagram_accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_comment_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    external_post_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    parent_comment_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    author_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    author_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    author_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_hidden: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    is_deleted_remote: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    reply_status: Mapped[str] = mapped_column(
        String(32), default=MetaCommentReplyStatus.UNREPLIED.value, nullable=False
    )
    replied_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_reply_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    replied_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    moderated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    moderated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class MetaInsightSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Synchronized verified Meta Page, Post & Instagram Professional Insights (e.g. views)."""

    __tablename__ = "meta_insight_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "platform",
            "external_subject_id",
            "metric_name",
            "metric_period",
            "snapshot_date_key",
            name="uq_meta_insight_bucket",
        ),
        Index("ix_meta_insights_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    facebook_page_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_facebook_pages.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    instagram_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("meta_instagram_accounts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject_type: Mapped[str] = mapped_column(String(32), nullable=False)
    external_subject_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    metric_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    metric_period: Mapped[str] = mapped_column(String(32), default="day", nullable=False)
    snapshot_date_key: Mapped[str] = mapped_column(String(32), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    breakdowns_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    metric_end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    api_availability_note: Mapped[str | None] = mapped_column(String(255), nullable=True)


class MetaSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Audit and telemetry trail for Meta discovery, publishing, comment, insights & webhook syncs."""

    __tablename__ = "meta_sync_logs"
    __table_args__ = (
        Index("ix_meta_sync_logs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    sync_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SUCCEEDED", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
