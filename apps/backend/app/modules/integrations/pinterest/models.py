"""
SQLAlchemy 2.0 Declarative Models for Pinterest API v5 Integration.
All 8 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS)
and reuse Prompt 17 OAuth/Vault/Sync and Prompt 16 Business/Location models.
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

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

# ── Enumerations ──────────────────────────────────────────────────────────────


class PinterestAccountType(str, enum.Enum):
    BUSINESS = "BUSINESS"
    PINNER = "PINNER"


class PinterestBoardPrivacy(str, enum.Enum):
    PUBLIC = "PUBLIC"
    PROTECTED = "PROTECTED"
    SECRET = "SECRET"


class PinterestMediaState(str, enum.Enum):
    PRESIGNED = "PRESIGNED"
    MEDIA_READY = "MEDIA_READY"
    REGISTERED = "REGISTERED"
    PROCESSING = "PROCESSING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class PinterestMediaSourceType(str, enum.Enum):
    IMAGE_URL = "image_url"
    IMAGE_BASE64 = "image_base64"
    MULTIPLE_IMAGE_URLS = "multiple_image_urls"
    VIDEO_ID = "video_id"


class PinterestPinLifecycleStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SCHEDULED = "SCHEDULED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class PinterestAnalyticsScope(str, enum.Enum):
    ACCOUNT = "ACCOUNT"
    PIN = "PIN"
    BOARD_ROLLUP = "BOARD_ROLLUP"


# ── Discovered Pinterest Account & Business Mapping ───────────────────────────


class PinterestAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Connected Pinterest Business or Creator Account retrieved via GET /v5/user_account."""

    __tablename__ = "pinterest_accounts"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "connection_id",
            "pinterest_user_id",
            name="uq_pin_accounts_org_conn_uid",
        ),
        Index("ix_pin_accounts_org_created", "organization_id", desc("created_at")),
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

    pinterest_user_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    business_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    account_type: Mapped[str] = mapped_column(
        String(32), default=PinterestAccountType.BUSINESS.value, nullable=False
    )
    profile_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    about: Mapped[str | None] = mapped_column(Text, nullable=True)
    access_tier: Mapped[str] = mapped_column(String(32), default="TRIAL", nullable=False)

    follower_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    board_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pin_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    monthly_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class PinterestBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a connected Pinterest Account to a SocionAI Business and optional Branch Location."""

    __tablename__ = "pinterest_business_mappings"
    __table_args__ = (Index("ix_pin_biz_map_org_created", "organization_id", desc("created_at")),)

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
    pinterest_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default_for_publishing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    account: Mapped[PinterestAccount] = relationship("PinterestAccount", lazy="selectin")


# ── Boards Management ─────────────────────────────────────────────────────────


class PinterestBoard(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Pinterest Board synced from or created via /v5/boards."""

    __tablename__ = "pinterest_boards"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "pinterest_account_db_id",
            "board_id",
            name="uq_pin_boards_org_acct_bid",
        ),
        Index("ix_pin_boards_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pinterest_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    board_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    privacy: Mapped[str] = mapped_column(
        String(32), default=PinterestBoardPrivacy.PUBLIC.value, nullable=False
    )
    owner_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    pin_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    follower_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    board_pins_modified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── Media Upload Staging & Async Video /v5/media ──────────────────────────────


class PinterestMediaUpload(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Tracks private SocionAI S3 pre-signed staging + Pinterest 3-step /v5/media processing.
    Internal s3_key & S3 form credentials are never exposed in frontend DTOs.
    """

    __tablename__ = "pinterest_media_uploads"
    __table_args__ = (Index("ix_pin_media_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pinterest_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    media_ref_token: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    media_kind: Mapped[str] = mapped_column(String(32), default="IMAGE", nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pinterest_media_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    upload_state: Mapped[str] = mapped_column(
        String(32), default=PinterestMediaState.PRESIGNED.value, index=True, nullable=False
    )
    processing_details_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ── Pins & 8-State Publishing Lifecycle ───────────────────────────────────────


class PinterestPin(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """
    Pinterest Pin managing the explicit 8-state SocionAI lifecycle:
    DRAFT -> PENDING_APPROVAL -> APPROVED -> SCHEDULED -> PUBLISHING -> PUBLISHED / FAILED / CANCELLED.
    """

    __tablename__ = "pinterest_pins"
    __table_args__ = (
        Index("ix_pin_pins_org_created", "organization_id", desc("created_at")),
        Index("ix_pin_pins_status_sched", "lifecycle_status", "scheduled_at"),
        Index("ix_pin_pins_org_idempotency", "organization_id", "idempotency_key"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pinterest_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    board_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_boards.id", ondelete="CASCADE"),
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
    media_upload_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_media_uploads.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    pinterest_pin_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    remote_board_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    board_section_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    link_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    alt_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dominant_color: Mapped[str | None] = mapped_column(String(16), nullable=True)

    media_source_type: Mapped[str] = mapped_column(
        String(32), default=PinterestMediaSourceType.IMAGE_URL.value, nullable=False
    )
    media_url: Mapped[str | None] = mapped_column(String(1500), nullable=True)
    carousel_items_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    cover_image_url: Mapped[str | None] = mapped_column(String(1500), nullable=True)
    cover_image_key_frame_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pin_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    lifecycle_status: Mapped[str] = mapped_column(
        String(32), default=PinterestPinLifecycleStatus.DRAFT.value, index=True, nullable=False
    )
    is_trial_restricted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pin_metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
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
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider_response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── Pinterest Analytics v5 Records ────────────────────────────────────────────


class PinterestAnalyticsRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Time-series Pinterest API v5 analytics rows (account, Pin & derived board rollup)."""

    __tablename__ = "pinterest_analytics_records"
    __table_args__ = (
        Index("ix_pin_analytics_org_created", "organization_id", desc("created_at")),
        Index(
            "ix_pin_analytics_lookup",
            "organization_id",
            "pinterest_account_db_id",
            "report_scope",
            "period_start",
            "period_end",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pinterest_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    board_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_boards.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    pin_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_pins.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    pinterest_pin_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    report_scope: Mapped[str] = mapped_column(
        String(32), default=PinterestAnalyticsScope.ACCOUNT.value, nullable=False
    )
    date_key: Mapped[str] = mapped_column(String(32), nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pin_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outbound_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    saves: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engagement: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engagement_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    save_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    pin_click_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    outbound_click_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    video_mrc_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_avg_watch_time: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    video_v50_watch_time: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quartile_95_percent_view: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    unavailable_metrics_json: Mapped[dict[str, str]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── Polling Sync Checkpoints & Rate-Limit Logs ────────────────────────────────


class PinterestSyncCheckpoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-account paginated bookmark checkpoint across Pinterest polling sync cycles."""

    __tablename__ = "pinterest_sync_checkpoints"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "pinterest_account_db_id",
            "resource_type",
            name="uq_pin_sync_cp_org_acct_res",
        ),
        Index("ix_pin_sync_cp_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pinterest_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    bookmark_token: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class PinterestSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Rate-limit-aware polling synchronization telemetry per Pinterest Account."""

    __tablename__ = "pinterest_sync_logs"
    __table_args__ = (Index("ix_pin_sync_logs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pinterest_account_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pinterest_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sync_type: Mapped[str] = mapped_column(String(64), nullable=False)
    rate_limit_category: Mapped[str] = mapped_column(String(32), default="org_read", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SUCCEEDED", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    api_calls_made: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rate_limit_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cursor_value: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
