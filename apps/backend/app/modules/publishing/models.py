"""
SQLAlchemy 2.0 Domain Models for Content Calendar, Multi-Platform Publishing Scheduler,
Per-Target Execution Attempts, Media Staging, Notifications & Audit Trails.
Every entity enforces multi-tenant PostgreSQL Row-Level Security (RLS) via `organization_id`.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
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


class PublishingLifecycleStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    SCHEDULED = "SCHEDULED"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    UPLOADING = "UPLOADING"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    PARTIALLY_PUBLISHED = "PARTIALLY_PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    PAUSED = "PAUSED"
    REQUIRES_ATTENTION = "REQUIRES_ATTENTION"


class PublishingMediaKind(str, enum.Enum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    DOCUMENT = "DOCUMENT"


class PublishingMediaState(str, enum.Enum):
    PRESIGNED = "PRESIGNED"
    READY = "READY"
    FAILED = "FAILED"


class PublishingAttemptStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"
    RECONCILED_PUBLISHED = "RECONCILED_PUBLISHED"


class PublishingNotificationType(str, enum.Enum):
    POST_PUBLISHED = "POST_PUBLISHED"
    POST_FAILED = "POST_FAILED"
    POST_PARTIALLY_PUBLISHED = "POST_PARTIALLY_PUBLISHED"
    POST_REQUIRES_ATTENTION = "POST_REQUIRES_ATTENTION"
    POST_CANCELLED = "POST_CANCELLED"
    ACCOUNT_REAUTH_REQUIRED = "ACCOUNT_REAUTH_REQUIRED"
    MEDIA_VALIDATION_FAILED = "MEDIA_VALIDATION_FAILED"
    PERMISSION_MISSING = "PERMISSION_MISSING"
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"
    APPROVAL_APPROVED = "APPROVAL_APPROVED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    APPROVAL_REVISION_REQUESTED = "APPROVAL_REVISION_REQUESTED"
    APPROVAL_RESUBMITTED = "APPROVAL_RESUBMITTED"
    APPROVAL_MENTION = "APPROVAL_MENTION"
    APPROVAL_REMINDER = "APPROVAL_REMINDER"
    APPROVAL_OVERDUE = "APPROVAL_OVERDUE"
    APPROVAL_DELEGATED = "APPROVAL_DELEGATED"
    PUBLISHING_BLOCKED_APPROVAL = "PUBLISHING_BLOCKED_APPROVAL"
    INBOX_ASSIGNED = "INBOX_ASSIGNED"
    INBOX_MENTION = "INBOX_MENTION"
    INBOX_SLA_WARNING = "INBOX_SLA_WARNING"
    INBOX_SLA_BREACHED = "INBOX_SLA_BREACHED"
    INBOX_HIGH_PRIORITY = "INBOX_HIGH_PRIORITY"
    INBOX_APPROVAL_REQUIRED = "INBOX_APPROVAL_REQUIRED"


class PublishingMediaAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """S3-staged or AI Creative Studio media asset attached to scheduled posts (s3_key redacted)."""

    __tablename__ = "publishing_media_assets"
    __table_args__ = (
        UniqueConstraint("organization_id", "media_ref_token", name="uq_pub_media_org_token"),
        Index("ix_pub_media_org_created", "organization_id", desc("created_at")),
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
    ai_media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_generated_media_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    media_kind: Mapped[str] = mapped_column(
        String(24), default=PublishingMediaKind.IMAGE.value, nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    byte_length: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    aspect_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    s3_key: Mapped[str] = mapped_column(String(512), nullable=False)
    media_ref_token: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    upload_state: Mapped[str] = mapped_column(
        String(24), default=PublishingMediaState.PRESIGNED.value, nullable=False, index=True
    )
    sha256_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ContentSchedule(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Master omnichannel content schedule item supporting multi-account independent targets."""

    __tablename__ = "content_schedules"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_pub_sched_org_idemp"),
        Index("ix_pub_sched_org_created", "organization_id", desc("created_at")),
        Index("ix_pub_sched_org_utc", "organization_id", "scheduled_at_utc"),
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
    ai_content_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_generated_contents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    creative_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    base_body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    hashtags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    media_asset_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(48), default="SOCIAL_POST", nullable=False, index=True
    )
    content_category: Mapped[str] = mapped_column(
        String(64), default="GENERAL", nullable=False, index=True
    )
    campaign_label: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)

    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    scheduled_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    scheduled_local_iso: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_immediate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    aggregate_status: Mapped[str] = mapped_column(
        String(32), default=PublishingLifecycleStatus.DRAFT.value, nullable=False, index=True
    )
    source_mode: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("usage_reservations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default="NONE", nullable=False, index=True
    )
    active_approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_content_schedules_active_approval_instance",
        ),
        nullable=True,
        index=True,
    )
    approved_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reserved_publish_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    targets: Mapped[list[PublishingTarget]] = relationship(
        "PublishingTarget",
        back_populates="schedule",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class PublishingTarget(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Per-account independent publishing job belonging to a master ContentSchedule."""

    __tablename__ = "publishing_targets"
    __table_args__ = (
        Index("ix_pub_target_org_created", "organization_id", desc("created_at")),
        Index("ix_pub_target_due_scan", "organization_id", "status", "scheduled_at_utc"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    integration_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    provider_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    external_account_ref_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    destination_label: Mapped[str] = mapped_column(String(200), nullable=False)
    account_type: Mapped[str | None] = mapped_column(String(64), nullable=True)

    platform_variant_payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    media_asset_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    warning_flags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    status: Mapped[str] = mapped_column(
        String(32), default=PublishingLifecycleStatus.DRAFT.value, nullable=False, index=True
    )
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    scheduled_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    queued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    external_post_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    external_post_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    downstream_entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    downstream_entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    ambiguous_provider_state: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provider_response_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("usage_reservations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    schedule: Mapped[ContentSchedule] = relationship("ContentSchedule", back_populates="targets")
    attempts: Mapped[list[PublishingAttempt]] = relationship(
        "PublishingAttempt",
        back_populates="target",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class PublishingAttempt(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable per-execution telemetry & reconciliation ledger for PublishingTarget."""

    __tablename__ = "publishing_attempts"
    __table_args__ = (
        Index("ix_pub_attempt_org_created", "organization_id", desc("created_at")),
        Index("ix_pub_attempt_target_num", "target_id", "attempt_number"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("publishing_targets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="CASCADE"), nullable=False, index=True
    )

    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    execution_mode: Mapped[str] = mapped_column(
        String(32), default="SCHEDULED_WORKER", nullable=False
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    worker_lock_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=PublishingAttemptStatus.RUNNING.value, nullable=False, index=True
    )
    request_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider_response_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    external_post_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    external_post_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_category: Mapped[str | None] = mapped_column(String(48), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    target: Mapped[PublishingTarget] = relationship("PublishingTarget", back_populates="attempts")


class PublishingNotification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Deduplicated tenant & operator notifications for publishing outcomes and auth alerts."""

    __tablename__ = "publishing_notifications"
    __table_args__ = (
        UniqueConstraint("organization_id", "dedup_key", name="uq_pub_notif_org_dedup"),
        Index("ix_pub_notif_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recipient_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("publishing_targets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_pub_notif_approval_instance",
        ),
        nullable=True,
        index=True,
    )
    comment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_comments.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_pub_notif_approval_comment",
        ),
        nullable=True,
        index=True,
    )

    notification_type: Mapped[str] = mapped_column(
        String(48),
        default=PublishingNotificationType.POST_PUBLISHED.value,
        nullable=False,
        index=True,
    )
    severity: Mapped[str] = mapped_column(String(16), default="INFO", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    dedup_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    email_delivery_status: Mapped[str] = mapped_column(
        String(32), default="NOT_REQUESTED", nullable=False
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class PublishingAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit trail for calendar scheduling, rescheduling, publishing & queue controls."""

    __tablename__ = "publishing_audit_logs"
    __table_args__ = (Index("ix_pub_audit_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("content_schedules.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("publishing_targets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_pub_audit_approval_instance",
        ),
        nullable=True,
        index=True,
    )
    comment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_comments.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_pub_audit_approval_comment",
        ),
        nullable=True,
        index=True,
    )

    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
