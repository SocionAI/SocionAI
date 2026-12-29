"""
SQLAlchemy 2.0 Declarative Models for YouTube Data API v3 & YouTube Analytics API v2 Integration.
All 10 tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS)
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


class YouTubePrivacyStatus(str, enum.Enum):
    PRIVATE = "private"
    UNLISTED = "unlisted"
    PUBLIC = "public"


class YouTubeVideoLifecycleStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SCHEDULED = "SCHEDULED"
    UPLOADING = "UPLOADING"
    PROCESSING = "PROCESSING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class YouTubeProcessingStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    TERMINATED = "TERMINATED"


class YouTubeUploadState(str, enum.Enum):
    PRESIGNED = "PRESIGNED"
    MEDIA_READY = "MEDIA_READY"
    INITIALIZED = "INITIALIZED"
    UPLOADING = "UPLOADING"
    RESUMABLE_PAUSED = "RESUMABLE_PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class YouTubeCommentModerationStatus(str, enum.Enum):
    PUBLISHED = "published"
    HELD_FOR_REVIEW = "heldForReview"
    REJECTED = "rejected"


class YouTubeAnalyticsScope(str, enum.Enum):
    CHANNEL = "CHANNEL"
    VIDEO = "VIDEO"


# ── Discovered YouTube Channel & Business Mapping ─────────────────────────────


class YouTubeChannel(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """
    Connected YouTube Channel discovered via YouTube Data API v3 channels.list(mine=true).
    Stores Google Account identity fields separately from YouTube Channel identity.
    """

    __tablename__ = "youtube_channels"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "connection_id",
            "channel_id",
            name="uq_yt_channels_org_conn_chan",
        ),
        Index("ix_yt_channels_org_created", "organization_id", desc("created_at")),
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
    # Separate Google Account identity (from OIDC userinfo/id_token)
    google_account_sub: Mapped[str | None] = mapped_column(String(128), nullable=True)
    google_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    google_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # YouTube Channel identity & metadata
    channel_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    custom_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    thumbnails_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    country: Mapped[str | None] = mapped_column(String(16), nullable=True)
    default_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    uploads_playlist_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    privacy_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_linked_brand_account: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified_for_custom_thumbnails: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    # Data API v3 public statistics (distinct from YouTube Analytics API v2 reports)
    subscriber_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hidden_subscriber_count: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    statistics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    sync_interval_seconds: Mapped[int] = mapped_column(Integer, default=900, nullable=False)
    websub_subscribed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    websub_lease_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    websub_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class YouTubeBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a connected YouTube channel to a SocionAI Business and optional Branch Location."""

    __tablename__ = "youtube_business_mappings"
    __table_args__ = (Index("ix_yt_biz_map_org_created", "organization_id", desc("created_at")),)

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
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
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

    channel: Mapped[YouTubeChannel] = relationship("YouTubeChannel", lazy="selectin")


# ── Resumable Upload Sessions & Video Lifecycle ───────────────────────────────


class YouTubeUploadSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Tracks direct-to-S3 media ingestion and YouTube Data API v3 resumable upload state.
    Internal s3_key and encrypted session URI are never exposed directly in frontend responses.
    """

    __tablename__ = "youtube_upload_sessions"
    __table_args__ = (
        Index("ix_yt_upload_sess_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    media_ref_token: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    s3_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1500), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)

    resumable_session_uri_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    bytes_uploaded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(
        Integer, default=262144, nullable=False
    )  # 256 KB minimum alignment
    upload_state: Mapped[str] = mapped_column(
        String(32), default=YouTubeUploadState.PRESIGNED.value, index=True, nullable=False
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class YouTubeVideo(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """
    YouTube Video / Short record managing the explicit 9-state SocionAI lifecycle:
    Draft -> Pending Approval -> Approved -> Scheduled -> Uploading -> Processing -> Published / Failed / Cancelled.
    """

    __tablename__ = "youtube_videos"
    __table_args__ = (
        Index("ix_yt_videos_org_created", "organization_id", desc("created_at")),
        Index("ix_yt_videos_status_sched", "lifecycle_status", "scheduled_at"),
        Index("ix_yt_videos_org_idempotency", "organization_id", "idempotency_key"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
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
    upload_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_upload_sessions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    youtube_video_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    watch_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    category_id: Mapped[str] = mapped_column(String(32), default="22", nullable=False)
    default_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    made_for_kids: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    requested_privacy_status: Mapped[str] = mapped_column(
        String(32), default=YouTubePrivacyStatus.PRIVATE.value, nullable=False
    )
    privacy_status: Mapped[str] = mapped_column(
        String(32), default=YouTubePrivacyStatus.PRIVATE.value, nullable=False
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(32), default=YouTubeVideoLifecycleStatus.DRAFT.value, index=True, nullable=False
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    use_native_publish_at: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    upload_progress_pct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(32), default=YouTubeProcessingStatus.PENDING.value, nullable=False
    )
    processing_progress_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    is_short_candidate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    aspect_ratio: Mapped[str | None] = mapped_column(String(16), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    thumbnail_s3_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    thumbnail_uploaded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    caption_tracks_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    statistics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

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
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    provider_response: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── Playlists & Playlist Items ────────────────────────────────────────────────


class YouTubePlaylist(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """YouTube Channel Playlist managed via YouTube Data API v3 playlists resource."""

    __tablename__ = "youtube_playlists"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "channel_db_id",
            "youtube_playlist_id",
            name="uq_yt_playlists_org_chan_plid",
        ),
        Index("ix_yt_playlists_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    youtube_playlist_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    privacy_status: Mapped[str] = mapped_column(
        String(32), default=YouTubePrivacyStatus.PUBLIC.value, nullable=False
    )
    item_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    default_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class YouTubePlaylistItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Video membership entry inside a YouTube Playlist (playlistItems resource)."""

    __tablename__ = "youtube_playlist_items"
    __table_args__ = (
        UniqueConstraint(
            "playlist_db_id",
            "youtube_playlist_item_id",
            name="uq_yt_playlist_item_pl_extid",
        ),
        Index("ix_yt_playlist_items_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    playlist_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_playlists.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    video_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_videos.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    youtube_playlist_item_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    youtube_video_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    added_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── Comments & Manual Moderation ──────────────────────────────────────────────


class YouTubeComment(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """
    Synchronized YouTube Comment Threads & Replies associated with Channel, Video, Business & Tenant.
    Supports manual operator replies & owner moderation; AI suggestions never auto-publish.
    """

    __tablename__ = "youtube_comments"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "channel_db_id",
            "youtube_comment_id",
            name="uq_yt_comments_org_chan_cid",
        ),
        Index("ix_yt_comments_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    video_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_videos.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    youtube_video_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    youtube_comment_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    youtube_thread_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    parent_comment_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    is_top_level: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    author_display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    author_channel_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    author_profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    text_display: Mapped[str] = mapped_column(Text, nullable=False)
    text_original: Mapped[str] = mapped_column(Text, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reply_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    moderation_status: Mapped[str] = mapped_column(
        String(32),
        default=YouTubeCommentModerationStatus.PUBLISHED.value,
        index=True,
        nullable=False,
    )
    can_reply: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    published_at_remote: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at_remote: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_replied_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ai_suggested_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


# ── YouTube Analytics API v2 Records ──────────────────────────────────────────


class YouTubeAnalyticsRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Time-series YouTube Analytics API v2 reporting rows (channel-level & video-level).
    Strictly separate from YouTube Data API v3 cumulative statistics.
    Explicitly records unavailable metrics (e.g. thumbnail impressions/CTR without Reporting API).
    """

    __tablename__ = "youtube_analytics_records"
    __table_args__ = (
        Index("ix_yt_analytics_org_created", "organization_id", desc("created_at")),
        Index(
            "ix_yt_analytics_lookup",
            "organization_id",
            "channel_db_id",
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
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    video_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_videos.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    youtube_video_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    report_scope: Mapped[str] = mapped_column(
        String(32), default=YouTubeAnalyticsScope.CHANNEL.value, nullable=False
    )
    dimension_type: Mapped[str] = mapped_column(String(32), default="day", nullable=False)
    dimension_value: Mapped[str] = mapped_column(String(128), nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_minutes_watched: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    average_view_duration: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    average_view_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    subscribers_gained: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    subscribers_lost: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dislikes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    videos_added_to_playlists: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    videos_removed_from_playlists: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    unavailable_metrics_json: Mapped[dict[str, str]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    data_latency_hours: Mapped[int] = mapped_column(Integer, default=72, nullable=False)


# ── Sync Checkpoints & Quota-Aware Telemetry Logs ─────────────────────────────


class YouTubeSyncCheckpoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-channel incremental synchronization checkpoint by resource type."""

    __tablename__ = "youtube_sync_checkpoints"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "channel_db_id",
            "resource_type",
            name="uq_yt_sync_cp_org_chan_res",
        ),
        Index("ix_yt_sync_cp_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    cursor_token: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class YouTubeSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Quota-aware sync and WebSub telemetry log per YouTube channel."""

    __tablename__ = "youtube_sync_logs"
    __table_args__ = (Index("ix_yt_sync_logs_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel_db_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("youtube_channels.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sync_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SUCCESS", nullable=False)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quota_units_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    upload_calls_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    api_calls_made: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cursor_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
