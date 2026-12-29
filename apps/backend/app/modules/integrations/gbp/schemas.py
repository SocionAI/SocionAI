"""
Pydantic v2 DTOs for Google Business Profile (GBP) Integration Workflows.
Enforces strict field validation, topic/media constraints, and secret-free responses.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GBPAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    google_account_name: str
    account_number: str | None = None
    account_name: str
    account_type: str
    role: str | None = None
    verification_state: str | None = None
    vetted_state: str | None = None
    permission_level: str | None = None
    primary_owner: str | None = None
    last_discovered_at: datetime


class GBPLocationMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    gbp_location_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    business_integration_mapping_id: uuid.UUID | None = None
    mapped_by_user_id: uuid.UUID | None = None
    sync_direction: str
    conflict_policy: str
    auto_sync_enabled: bool
    is_active: bool
    created_at: datetime
    unmapped_at: datetime | None = None


class GBPLocationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    gbp_account_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    google_location_name: str
    google_v4_location_path: str | None = None
    place_id: str | None = None
    store_code: str | None = None
    title: str
    language_code: str
    primary_phone: str | None = None
    additional_phones: list[str]
    website_uri: str | None = None
    profile_description: str | None = None
    address_payload: dict[str, Any]
    latlng_payload: dict[str, Any]
    regular_hours_payload: dict[str, Any]
    special_hours_payload: dict[str, Any]
    categories_payload: dict[str, Any]
    service_items_payload: list[dict[str, Any]]
    attributes_payload: list[dict[str, Any]]
    maps_uri: str | None = None
    new_review_uri: str | None = None
    verification_status: str
    voice_of_merchant_state: str
    is_verified: bool
    is_suspended: bool
    is_duplicate: bool
    can_modify_info: bool
    can_reply_reviews: bool
    can_publish_posts: bool
    has_pending_edits: bool
    last_synced_at: datetime | None = None
    active_mapping: GBPLocationMappingResponseDTO | None = None


class GBPDiscoverRequestDTO(BaseModel):
    connection_id: uuid.UUID


class GBPLocationMapRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    sync_direction: Literal["IMPORT_ONLY", "PUSH_ONLY", "BIDIRECTIONAL"] = "BIDIRECTIONAL"
    conflict_policy: Literal["MANUAL_REVIEW", "PREFER_GOOGLE", "PREFER_SOCIONAI"] = "MANUAL_REVIEW"
    auto_sync_enabled: bool = True


class GBPFieldDiffItemDTO(BaseModel):
    field_key: str
    label: str
    socionai_value: Any = None
    gbp_value: Any = None
    has_conflict: bool
    is_writable_to_google: bool
    restriction_note: str | None = None


class GBPLocationDiffResponseDTO(BaseModel):
    gbp_location_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    is_verified: bool
    can_modify_info: bool
    diffs: list[GBPFieldDiffItemDTO]
    conflict_count: int
    checked_at: datetime


class GBPProfileSyncRequestDTO(BaseModel):
    mode: Literal["import_to_socionai", "import_to_socionai", "push_to_google"]
    fields: list[str] | None = None
    validate_only: bool = False
    resolve_conflicts_with: Literal["socionai", "google"] = "socionai"


class GBPProfileSyncResultDTO(BaseModel):
    gbp_location_id: uuid.UUID
    mode: str
    validate_only: bool
    applied_fields: list[str]
    skipped_fields: list[str]
    conflicts_remaining: int
    has_pending_edits: bool
    message: str
    location: GBPLocationResponseDTO


class GBPReviewResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    gbp_location_id: uuid.UUID
    google_review_name: str
    review_id: str
    reviewer_display_name: str | None = None
    reviewer_profile_photo_url: str | None = None
    is_anonymous: bool
    star_rating: str
    numeric_rating: int
    comment: str | None = None
    review_created_at: datetime | None = None
    review_updated_at: datetime | None = None
    reply_comment: str | None = None
    reply_updated_at: datetime | None = None
    reply_author_user_id: uuid.UUID | None = None
    has_reply: bool
    reply_status: str


class GBPReviewSyncRequestDTO(BaseModel):
    connection_id: uuid.UUID | None = None
    gbp_location_id: uuid.UUID | None = None


class GBPReviewReplyRequestDTO(BaseModel):
    comment: str = Field(..., min_length=1, max_length=4096)

    @field_validator("comment")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Review reply comment cannot be blank.")
        return cleaned


class GBPPostCreateRequestDTO(BaseModel):
    gbp_location_id: uuid.UUID
    topic_type: str = "STANDARD"
    summary: str = Field(..., min_length=1, max_length=1500)
    language_code: str = Field(default="en", min_length=2, max_length=16)
    call_to_action: dict[str, Any] | None = None
    event_payload: dict[str, Any] | None = None
    offer_payload: dict[str, Any] | None = None
    media_items: list[dict[str, Any]] = Field(default_factory=list, max_length=10)
    scheduled_for: datetime | None = None
    publish_immediately: bool = False


class GBPPostUpdateRequestDTO(BaseModel):
    summary: str | None = Field(default=None, min_length=1, max_length=1500)
    call_to_action: dict[str, Any] | None = None
    event_payload: dict[str, Any] | None = None
    offer_payload: dict[str, Any] | None = None
    media_items: list[dict[str, Any]] | None = Field(default=None, max_length=10)
    scheduled_for: datetime | None = None


class GBPPostResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    gbp_location_id: uuid.UUID
    local_post_name: str | None = None
    remote_post_id: str | None = None
    topic_type: str
    summary: str | None = None
    language_code: str
    call_to_action: dict[str, Any] | None = None
    event_payload: dict[str, Any] | None = None
    offer_payload: dict[str, Any] | None = None
    media_items: list[dict[str, Any]]
    scheduled_for: datetime | None = None
    published_at: datetime | None = None
    search_url: str | None = None
    state: str | None = None
    status: str
    failure_code: str | None = None
    failure_message: str | None = None
    created_at: datetime
    updated_at: datetime


class GBPMediaCreateRequestDTO(BaseModel):
    gbp_location_id: uuid.UUID
    media_format: Literal["PHOTO", "VIDEO"] = "PHOTO"
    category: Literal[
        "COVER",
        "PROFILE",
        "LOGO",
        "EXTERIOR",
        "INTERIOR",
        "PRODUCT",
        "AT_WORK",
        "FOOD_AND_DRINK",
        "MENU",
        "COMMON_AREA",
        "ROOMS",
        "TEAMS",
        "ADDITIONAL",
    ] = "ADDITIONAL"
    source_url: str = Field(..., min_length=8, max_length=1000)
    stage_to_silo: bool = False


class GBPMediaResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    gbp_location_id: uuid.UUID
    google_media_name: str | None = None
    media_format: str
    category: str
    source_url: str | None = None
    silo_object_key: str | None = None
    google_url: str | None = None
    thumbnail_url: str | None = None
    status: str
    failure_message: str | None = None
    created_at: datetime


class GBPNotificationConfigRequestDTO(BaseModel):
    connection_id: uuid.UUID
    pubsub_topic: str = Field(..., min_length=10, max_length=500)
    notification_types: list[str] = Field(
        default_factory=lambda: [
            "NEW_REVIEW",
            "UPDATED_REVIEW",
            "NEW_CUSTOMER_MEDIA",
            "DUPLICATE_LOCATION",
        ]
    )


class GBPNotificationConfigResponseDTO(BaseModel):
    connection_id: uuid.UUID
    google_account_name: str
    pubsub_topic: str
    notification_types: list[str]
    pubsub_service_account_required: str
    configured_at: datetime


class GBPSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    gbp_location_id: uuid.UUID | None = None
    sync_job_id: uuid.UUID | None = None
    sync_type: str
    status: str
    items_discovered: int
    items_updated: int
    conflicts_detected: int
    error_code: str | None = None
    sanitized_error: str | None = None
    details: dict[str, Any]
    created_at: datetime


class GBPStatusResponseDTO(BaseModel):
    provider_key: str
    sandbox_mode_active: bool
    approved_qpm_limit: int
    connected_accounts_count: int
    discovered_locations_count: int
    verified_locations_count: int
    mapped_locations_count: int
    unreplied_reviews_count: int
    scheduled_posts_count: int
    connections: list[dict[str, Any]]
    api_limitations: list[str]
