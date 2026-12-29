"""
SQLAlchemy 2.0 Declarative Models for Google Business Profile (GBP) Domain Entities.
All tenant-scoped tables enforce organization_id + PostgreSQL Row-Level Security (RLS)
and reuse Prompt 17 connections/vault and Prompt 16 businesses/locations without duplication.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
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


class GBPVerificationStatus(str, enum.Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    VERIFICATION_REQUESTED = "VERIFICATION_REQUESTED"
    SUSPENDED = "SUSPENDED"
    DUPLICATE = "DUPLICATE"


class GBPVoiceOfMerchantState(str, enum.Enum):
    COMPLIANT = "COMPLIANT"
    UNVERIFIED = "UNVERIFIED"
    SUSPENDED = "SUSPENDED"
    DUPLICATE = "DUPLICATE"
    UNKNOWN = "UNKNOWN"


class GBPSyncDirection(str, enum.Enum):
    IMPORT_ONLY = "IMPORT_ONLY"
    PUSH_ONLY = "PUSH_ONLY"
    BIDIRECTIONAL = "BIDIRECTIONAL"


class GBPConflictPolicy(str, enum.Enum):
    MANUAL_REVIEW = "MANUAL_REVIEW"
    PREFER_GOOGLE = "PREFER_GOOGLE"
    PREFER_SOCIONAI = "PREFER_SOCIONAI"


class GBPStarRating(str, enum.Enum):
    ONE = "ONE"
    TWO = "TWO"
    THREE = "THREE"
    FOUR = "FOUR"
    FIVE = "FIVE"


STAR_RATING_TO_INT: dict[str, int] = {
    GBPStarRating.ONE.value: 1,
    GBPStarRating.TWO.value: 2,
    GBPStarRating.THREE.value: 3,
    GBPStarRating.FOUR.value: 4,
    GBPStarRating.FIVE.value: 5,
}


class GBPReviewReplyStatus(str, enum.Enum):
    UNREPLIED = "UNREPLIED"
    REPLIED = "REPLIED"
    DELETED = "DELETED"
    FAILED = "FAILED"


class GBPPostTopicType(str, enum.Enum):
    STANDARD = "STANDARD"
    EVENT = "EVENT"
    OFFER = "OFFER"
    ALERT = "ALERT"


class GBPPostCallToActionType(str, enum.Enum):
    BOOK = "BOOK"
    ORDER = "ORDER"
    SHOP = "SHOP"
    LEARN_MORE = "LEARN_MORE"
    SIGN_UP = "SIGN_UP"
    CALL = "CALL"


class GBPPostStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SCHEDULED = "SCHEDULED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    DELETED = "DELETED"


class GBPMediaFormat(str, enum.Enum):
    PHOTO = "PHOTO"
    VIDEO = "VIDEO"


class GBPMediaCategory(str, enum.Enum):
    COVER = "COVER"
    PROFILE = "PROFILE"
    LOGO = "LOGO"
    EXTERIOR = "EXTERIOR"
    INTERIOR = "INTERIOR"
    PRODUCT = "PRODUCT"
    AT_WORK = "AT_WORK"
    FOOD_AND_DRINK = "FOOD_AND_DRINK"
    MENU = "MENU"
    COMMON_AREA = "COMMON_AREA"
    ROOMS = "ROOMS"
    TEAMS = "TEAMS"
    ADDITIONAL = "ADDITIONAL"


class GBPMediaStatus(str, enum.Enum):
    PENDING = "PENDING"
    UPLOADED = "UPLOADED"
    FAILED = "FAILED"
    DELETED = "DELETED"


class GBPSyncType(str, enum.Enum):
    DISCOVERY = "DISCOVERY"
    PROFILE_IMPORT = "PROFILE_IMPORT"
    PROFILE_PUSH = "PROFILE_PUSH"
    REVIEWS = "REVIEWS"
    POSTS = "POSTS"
    MEDIA = "MEDIA"
    WEBHOOK_EVENT = "WEBHOOK_EVENT"
    SCHEDULED_POST = "SCHEDULED_POST"


# ── Models ────────────────────────────────────────────────────────────────────


class GoogleBusinessAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Discovered Google Business Profile Account (Personal or Location Group)."""

    __tablename__ = "google_business_accounts"
    __table_args__ = (
        UniqueConstraint("connection_id", "google_account_name", name="uq_gbp_conn_account_name"),
        Index("ix_gbp_accounts_org_created", "organization_id", desc("created_at")),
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
    google_account_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    account_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    account_type: Mapped[str] = mapped_column(String(64), default="PERSONAL", nullable=False)
    role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    vetted_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    permission_level: Mapped[str | None] = mapped_column(String(64), nullable=True)
    primary_owner: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    locations: Mapped[list[GoogleBusinessLocation]] = relationship(
        "GoogleBusinessLocation",
        back_populates="gbp_account",
        cascade="all, delete-orphan",
    )


class GoogleBusinessLocation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized Google Business Profile Location snapshot & capability state."""

    __tablename__ = "google_business_locations"
    __table_args__ = (
        UniqueConstraint("connection_id", "google_location_name", name="uq_gbp_conn_location_name"),
        Index("ix_gbp_locations_org_created", "organization_id", desc("created_at")),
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
    gbp_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_business_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    google_location_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    google_v4_location_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    place_id: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    store_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    language_code: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    primary_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    additional_phones: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    website_uri: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    profile_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    address_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    latlng_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    regular_hours_payload: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    special_hours_payload: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    categories_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    service_items_payload: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    attributes_payload: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    maps_uri: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    new_review_uri: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(64), default=GBPVerificationStatus.UNVERIFIED.value, index=True, nullable=False
    )
    voice_of_merchant_state: Mapped[str] = mapped_column(
        String(64), default=GBPVoiceOfMerchantState.UNKNOWN.value, nullable=False
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_modify_info: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_reply_reviews: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_publish_posts: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_pending_edits: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    gbp_account: Mapped[GoogleBusinessAccount] = relationship(
        "GoogleBusinessAccount", back_populates="locations"
    )
    mappings: Mapped[list[GoogleBusinessLocationMapping]] = relationship(
        "GoogleBusinessLocationMapping",
        back_populates="gbp_location",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list[GoogleBusinessReview]] = relationship(
        "GoogleBusinessReview",
        back_populates="gbp_location",
        cascade="all, delete-orphan",
    )
    posts: Mapped[list[GoogleBusinessPost]] = relationship(
        "GoogleBusinessPost",
        back_populates="gbp_location",
        cascade="all, delete-orphan",
    )
    media_items: Mapped[list[GoogleBusinessMedia]] = relationship(
        "GoogleBusinessMedia",
        back_populates="gbp_location",
        cascade="all, delete-orphan",
    )


class GoogleBusinessLocationMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a Google Business Location to a SocionAI Business and optional Branch Location."""

    __tablename__ = "google_business_location_mappings"
    __table_args__ = (
        Index("ix_gbp_map_org_created", "organization_id", desc("created_at")),
        Index(
            "uq_active_gbp_location_mapping",
            "gbp_location_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    gbp_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_business_locations.id", ondelete="CASCADE"),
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
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    business_integration_mapping_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_integration_mappings.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    mapped_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    sync_direction: Mapped[str] = mapped_column(
        String(40), default=GBPSyncDirection.BIDIRECTIONAL.value, nullable=False
    )
    conflict_policy: Mapped[str] = mapped_column(
        String(40), default=GBPConflictPolicy.MANUAL_REVIEW.value, nullable=False
    )
    auto_sync_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    unmapped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    gbp_location: Mapped[GoogleBusinessLocation] = relationship(
        "GoogleBusinessLocation", back_populates="mappings"
    )


class GoogleBusinessReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Synchronized GBP customer review and owner reply state (My Business v4 API)."""

    __tablename__ = "google_business_reviews"
    __table_args__ = (
        UniqueConstraint("gbp_location_id", "review_id", name="uq_gbp_location_review_id"),
        CheckConstraint(
            "numeric_rating >= 1 AND numeric_rating <= 5", name="ck_gbp_review_rating_1_5"
        ),
        Index("ix_gbp_reviews_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    gbp_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_business_locations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_review_name: Mapped[str] = mapped_column(String(500), nullable=False)
    review_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    reviewer_display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewer_profile_photo_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    star_rating: Mapped[str] = mapped_column(String(16), nullable=False)
    numeric_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    review_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reply_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reply_author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    has_reply: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    reply_status: Mapped[str] = mapped_column(
        String(32), default=GBPReviewReplyStatus.UNREPLIED.value, index=True, nullable=False
    )
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    gbp_location: Mapped[GoogleBusinessLocation] = relationship(
        "GoogleBusinessLocation", back_populates="reviews"
    )


class GoogleBusinessPost(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """GBP Local Post supporting draft, SocionAI Celery scheduling, and live v4 publishing."""

    __tablename__ = "google_business_posts"
    __table_args__ = (
        Index("ix_gbp_posts_org_created", "organization_id", desc("created_at")),
        Index(
            "uq_gbp_post_remote_name",
            "gbp_location_id",
            "local_post_name",
            unique=True,
            postgresql_where=text("local_post_name IS NOT NULL"),
        ),
        Index(
            "uq_gbp_post_org_idempotency",
            "organization_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    gbp_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_business_locations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    local_post_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    remote_post_id: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    topic_type: Mapped[str] = mapped_column(
        String(32), default=GBPPostTopicType.STANDARD.value, nullable=False
    )
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    language_code: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    call_to_action: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    event_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    offer_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    media_items: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    search_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=GBPPostStatus.DRAFT.value, index=True, nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    gbp_location: Mapped[GoogleBusinessLocation] = relationship(
        "GoogleBusinessLocation", back_populates="posts"
    )


class GoogleBusinessMedia(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """GBP Location photo/media item linked via Silo/MinIO or verified public URL."""

    __tablename__ = "google_business_media"
    __table_args__ = (Index("ix_gbp_media_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    gbp_location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_business_locations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    google_media_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    media_format: Mapped[str] = mapped_column(
        String(20), default=GBPMediaFormat.PHOTO.value, nullable=False
    )
    category: Mapped[str] = mapped_column(
        String(40), default=GBPMediaCategory.ADDITIONAL.value, nullable=False
    )
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    silo_object_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    google_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=GBPMediaStatus.PENDING.value, index=True, nullable=False
    )
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    gbp_location: Mapped[GoogleBusinessLocation] = relationship(
        "GoogleBusinessLocation", back_populates="media_items"
    )


class GoogleBusinessSyncLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-location GBP synchronization & conflict audit log (sanitized, zero secrets)."""

    __tablename__ = "google_business_sync_logs"
    __table_args__ = (Index("ix_gbp_synclog_org_created", "organization_id", desc("created_at")),)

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
    gbp_location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("google_business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sync_job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sync_jobs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    sync_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    items_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflicts_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
