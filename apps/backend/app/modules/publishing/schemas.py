"""
Pydantic v2 Request and Response Schemas for Content Calendar & Omnichannel Publishing Scheduler.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DestinationAccountDTO(BaseModel):
    provider_key: str
    external_account_ref_id: str
    integration_connection_id: uuid.UUID | None = None
    destination_label: str
    account_type: str | None = None
    connection_status: str
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    is_eligible_to_publish: bool
    ineligible_reason: str | None = None
    granted_scopes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class MediaPresignRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    media_kind: Literal["IMAGE", "VIDEO", "DOCUMENT"] = "IMAGE"
    filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = Field(..., min_length=3, max_length=128)
    byte_length: int = Field(..., ge=1)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)
    duration_seconds: float | None = Field(default=None, gt=0.0)


class MediaPresignResponseDTO(BaseModel):
    media_asset_id: uuid.UUID
    media_ref_token: str
    presigned_upload_url: str
    upload_state: str
    expires_in_seconds: int


class ImportAiMediaRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    ai_media_asset_id: uuid.UUID


class PublishingMediaAssetDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    ai_media_asset_id: uuid.UUID | None = None
    media_kind: str
    filename: str
    mime_type: str
    byte_length: int
    width: int | None = None
    height: int | None = None
    duration_seconds: float | None = None
    aspect_ratio: float | None = None
    media_ref_token: str
    upload_state: str
    is_ai_generated: bool
    preview_url: str | None = None
    created_at: datetime


class PublishingTargetInputDTO(BaseModel):
    provider_key: str = Field(..., min_length=1, max_length=64)
    external_account_ref_id: str = Field(..., min_length=1, max_length=128)
    destination_label: str | None = Field(default=None, max_length=200)
    location_id: uuid.UUID | None = None
    variant_payload: dict[str, Any] = Field(default_factory=dict)
    media_asset_ids: list[uuid.UUID] | None = None


class ScheduleCreateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    title: str = Field(..., min_length=1, max_length=300)
    base_body: str = Field(default="", max_length=63206)
    link_url: str | None = Field(default=None, max_length=2048)
    hashtags: list[str] = Field(default_factory=list, max_length=50)
    media_asset_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    content_type: str = Field(default="SOCIAL_POST", max_length=48)
    content_category: str = Field(default="GENERAL", max_length=64)
    campaign_label: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    scheduled_at: datetime | str | None = None
    dst_fold: int = Field(default=0, ge=0, le=1)
    publish_now: bool = False
    save_as_draft: bool = False
    submit_for_approval: bool = False
    approval_workflow_id: uuid.UUID | None = None
    targets: list[PublishingTargetInputDTO] = Field(..., min_length=1, max_length=25)


class ScheduleUpdateRequestDTO(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    base_body: str | None = Field(default=None, max_length=63206)
    link_url: str | None = Field(default=None, max_length=2048)
    hashtags: list[str] | None = Field(default=None, max_length=50)
    media_asset_ids: list[uuid.UUID] | None = Field(default=None, max_length=20)
    content_category: str | None = Field(default=None, max_length=64)
    campaign_label: str | None = Field(default=None, max_length=120)
    assigned_user_id: uuid.UUID | None = None
    timezone: str | None = Field(default=None, max_length=64)
    scheduled_at: datetime | str | None = None
    dst_fold: int = Field(default=0, ge=0, le=1)
    targets: list[PublishingTargetInputDTO] | None = Field(
        default=None, min_length=1, max_length=25
    )


class RescheduleRequestDTO(BaseModel):
    scheduled_at: datetime | str
    timezone: str | None = Field(default=None, max_length=64)
    dst_fold: int = Field(default=0, ge=0, le=1)


class DuplicateScheduleRequestDTO(BaseModel):
    scheduled_at: datetime | str | None = None
    timezone: str | None = Field(default=None, max_length=64)
    save_as_draft: bool = True


class TargetValidateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    title: str = Field(default="", max_length=300)
    base_body: str = Field(default="", max_length=63206)
    link_url: str | None = Field(default=None, max_length=2048)
    hashtags: list[str] = Field(default_factory=list)
    media_asset_ids: list[uuid.UUID] = Field(default_factory=list)
    content_type: str = Field(default="SOCIAL_POST", max_length=48)
    targets: list[PublishingTargetInputDTO] = Field(..., min_length=1, max_length=25)


class TargetValidationItemDTO(BaseModel):
    provider_key: str
    external_account_ref_id: str
    destination_label: str | None = None
    is_valid: bool
    is_eligible: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    character_count: int = 0
    character_limit: int = 3000


class PreflightValidationResponseDTO(BaseModel):
    is_valid: bool
    results: list[TargetValidationItemDTO] = Field(default_factory=list)


class PublishingAttemptDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    target_id: uuid.UUID
    attempt_number: int
    execution_mode: str
    status: str
    external_post_id: str | None = None
    external_post_url: str | None = None
    error_code: str | None = None
    error_category: str | None = None
    sanitized_error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class PublishingTargetDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    schedule_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    provider_key: str
    external_account_ref_id: str
    destination_label: str
    account_type: str | None = None
    platform_variant_payload_json: dict[str, Any] = Field(default_factory=dict)
    media_asset_ids_json: list[str] = Field(default_factory=list)
    warning_flags_json: list[str] = Field(default_factory=list)
    status: str
    timezone: str
    scheduled_at_utc: datetime | None = None
    scheduled_local_iso: str | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    published_at: datetime | None = None
    external_post_id: str | None = None
    external_post_url: str | None = None
    downstream_entity_type: str | None = None
    downstream_entity_id: str | None = None
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None = None
    last_error_code: str | None = None
    last_error_message: str | None = None
    ambiguous_provider_state: bool
    created_at: datetime
    updated_at: datetime


class ContentScheduleDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID | None = None
    title: str
    base_body: str
    link_url: str | None = None
    hashtags_json: list[str] = Field(default_factory=list)
    media_asset_ids_json: list[str] = Field(default_factory=list)
    content_type: str
    content_category: str
    campaign_label: str | None = None
    timezone: str
    scheduled_at_utc: datetime | None = None
    scheduled_local_iso: str | None = None
    is_immediate: bool
    aggregate_status: str
    source_mode: str
    current_version_number: int = 1
    approval_status: str = "NONE"
    active_approval_instance_id: uuid.UUID | None = None
    approved_version_number: int | None = None
    approved_at: datetime | None = None
    reserved_publish_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    targets: list[PublishingTargetDTO] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CalendarItemDTO(BaseModel):
    id: str
    source_origin: str = "PUBLISHING_SCHEDULER"
    schedule_id: uuid.UUID | None = None
    target_id: uuid.UUID | None = None
    provider: str
    entity_type: str
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    title: str | None = None
    text_preview: str = ""
    status: str
    destination_label: str | None = None
    content_type: str | None = None
    content_category: str | None = None
    campaign_label: str | None = None
    assigned_user_id: uuid.UUID | None = None
    timezone: str = "UTC"
    scheduled_at: datetime | None = None
    scheduled_local_iso: str | None = None
    published_at: datetime | None = None
    external_id: str | None = None
    permalink: str | None = None
    attempt_count: int = 0
    max_attempts: int = 3
    last_error: str | None = None
    created_at: datetime


class CalendarQueryResponseDTO(BaseModel):
    view_mode: str
    anchor_date: date
    timezone: str
    range_start_utc: datetime
    range_end_utc: datetime
    total: int
    items: list[CalendarItemDTO] = Field(default_factory=list)
    schedules: list[ContentScheduleDTO] = Field(default_factory=list)


class PublishingQueueResponseDTO(BaseModel):
    total: int
    counts_by_status: dict[str, int] = Field(default_factory=dict)
    targets: list[PublishingTargetDTO] = Field(default_factory=list)


class PublishingHistorySummaryDTO(BaseModel):
    total_attempts: int
    published_count: int
    failed_count: int
    cancelled_count: int
    requires_attention_count: int
    failure_rate_percent: float
    by_provider: dict[str, dict[str, int]] = Field(default_factory=dict)
    daily_trend: list[dict[str, Any]] = Field(default_factory=list)


class PublishingHistoryResponseDTO(BaseModel):
    summary: PublishingHistorySummaryDTO
    targets: list[PublishingTargetDTO] = Field(default_factory=list)
    recent_attempts: list[PublishingAttemptDTO] = Field(default_factory=list)


class PublishingNotificationDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID | None = None
    recipient_user_id: uuid.UUID | None = None
    schedule_id: uuid.UUID | None = None
    target_id: uuid.UUID | None = None
    approval_instance_id: uuid.UUID | None = None
    comment_id: uuid.UUID | None = None
    notification_type: str
    severity: str
    title: str
    message: str
    email_delivery_status: str
    is_read: bool
    read_at: datetime | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class NotificationListResponseDTO(BaseModel):
    unread_count: int
    items: list[PublishingNotificationDTO] = Field(default_factory=list)


class PublishingAuditLogDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    schedule_id: uuid.UUID | None = None
    target_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    severity: str
    details_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
