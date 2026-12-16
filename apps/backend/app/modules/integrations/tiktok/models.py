"""SQLAlchemy 2.0 Declarative Models for TikTok Open API v2 Integration."""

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
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class TikTokVideoLifecycleStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    UPLOADING = "UPLOADING"
    PROCESSING = "PROCESSING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TikTokAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Connected TikTok creator or business account."""

    __tablename__ = "tiktok_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "open_id", name="uq_tiktok_accounts_org_open_id"),
        Index("ix_tiktok_accounts_org_created", "organization_id", desc("created_at")),
        Index("ix_tiktok_accounts_conn", "connection_id"),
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
    )
    open_id: Mapped[str] = mapped_column(String(128), nullable=False)
    union_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_deep_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    follower_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    granted_scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TikTokBusinessMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Maps a TikTok account to an organization business/location."""

    __tablename__ = "tiktok_business_mappings"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "tiktok_account_db_id",
            "business_id",
            name="uq_tiktok_mapping_org_acct_biz",
        ),
        Index("ix_tiktok_mappings_org_created", "organization_id", desc("created_at")),
        Index("ix_tiktok_mappings_biz", "business_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tiktok_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tiktok_accounts.id", ondelete="CASCADE"),
        nullable=False,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TikTokVideo(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Published or in-flight TikTok video record via Content Posting API v2."""

    __tablename__ = "tiktok_videos"
    __table_args__ = (
        Index("ix_tiktok_videos_org_created", "organization_id", desc("created_at")),
        Index("ix_tiktok_videos_acct", "tiktok_account_db_id"),
        Index("ix_tiktok_videos_biz", "business_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tiktok_account_db_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tiktok_accounts.id", ondelete="CASCADE"),
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    publish_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    tiktok_video_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    share_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    caption: Mapped[str] = mapped_column(Text, default="", nullable=False)
    privacy_level: Mapped[str] = mapped_column(
        String(48), default="PUBLIC_TO_EVERYONE", nullable=False
    )
    disable_duet: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disable_comment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disable_stitch: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_video_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lifecycle_status: Mapped[str] = mapped_column(
        String(32), default=TikTokVideoLifecycleStatus.DRAFT.value, nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
