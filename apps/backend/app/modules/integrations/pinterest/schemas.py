"""
Pydantic v2 Request & Response Schemas for Pinterest API v5 Integration.
Strictly omits OAuth secrets, raw credentials, and internal S3 storage keys (`s3_key`).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PinterestStatusResponseDTO(BaseModel):
    connected: bool
    connections_count: int
    accounts_count: int
    active_mappings_count: int
    boards_count: int
    pins_count: int
    published_pins_count: int
    scheduled_pins_count: int
    failed_pins_count: int
    analytics_records_count: int
    access_tier: str
    continuous_refresh: bool
    sandbox_mode: bool


class PinterestOAuthAuthorizeRequestDTO(BaseModel):
    redirect_uri: str = Field(..., min_length=8, max_length=1000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    scopes: list[str] | None = None


class PinterestOAuthCallbackRequestDTO(BaseModel):
    state: str = Field(..., min_length=8, max_length=512)
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    redirect_uri: str | None = None


class PinterestDiscoverRequestDTO(BaseModel):
    connection_id: uuid.UUID | None = None
    include_health_check: bool = True


class PinterestAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None
    pinterest_user_id: str
    username: str
    display_name: str | None
    business_name: str | None
    account_type: str
    profile_url: str | None
    profile_image_url: str | None
    website_url: str | None
    about: str | None
    access_tier: str
    follower_count: int
    following_count: int
    board_count: int
    pin_count: int
    monthly_views: int
    granted_scopes_json: list[str]
    sync_interval_seconds: int
    last_synced_at: datetime | None
    next_sync_at: datetime | None
    last_discovered_at: datetime
    created_at: datetime


class PinterestMappingCreateRequestDTO(BaseModel):
    pinterest_account_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    is_default_for_publishing: bool = False


class PinterestMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None
    pinterest_account_db_id: uuid.UUID
    integration_mapping_id: uuid.UUID | None
    is_active: bool
    is_default_for_publishing: bool
    created_at: datetime


class PinterestBoardCreateRequestDTO(BaseModel):
    pinterest_account_db_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=500)
    privacy: str = Field(default="PUBLIC", max_length=32)
    business_id: uuid.UUID | None = None


class PinterestBoardUpdateRequestDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=500)
    privacy: str | None = Field(default=None, max_length=32)
    business_id: uuid.UUID | None = None


class PinterestBoardResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    pinterest_account_db_id: uuid.UUID
    business_id: uuid.UUID | None
    board_id: str
    name: str
    description: str | None
    privacy: str
    owner_username: str | None
    cover_image_url: str | None
    pin_count: int
    follower_count: int
    board_pins_modified_at: datetime | None
    last_synced_at: datetime | None
    created_at: datetime


class PinterestMediaPresignRequestDTO(BaseModel):
    pinterest_account_db_id: uuid.UUID
    media_kind: str = Field(default="IMAGE", max_length=32)
    filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = Field(..., min_length=3, max_length=120)
    file_size_bytes: int = Field(..., ge=1)


class PinterestMediaPresignResponseDTO(BaseModel):
    media_upload_id: uuid.UUID
    media_ref_token: str
    media_kind: str
    presigned_upload_url: str
    expires_in_seconds: int
    upload_state: str


class PinterestMediaCompleteRequestDTO(BaseModel):
    register_with_pinterest: bool = True


class PinterestMediaUploadResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    pinterest_account_db_id: uuid.UUID
    media_ref_token: str
    media_kind: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    pinterest_media_id: str | None
    upload_state: str
    processing_details_json: dict[str, Any]
    last_error: str | None
    completed_at: datetime | None
    created_at: datetime


class PinterestCarouselItemDTO(BaseModel):
    url: str = Field(..., min_length=8, max_length=1500)
    title: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    link: str | None = Field(default=None, max_length=2048)


class PinterestPinCreateRequestDTO(BaseModel):
    pinterest_account_db_id: uuid.UUID
    board_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    board_section_id: str | None = Field(default=None, max_length=128)
    title: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=800)
    link_url: str | None = Field(default=None, max_length=2048)
    alt_text: str | None = Field(default=None, max_length=500)
    dominant_color: str | None = Field(default=None, max_length=16)
    media_source_type: str = Field(default="image_url", max_length=32)
    media_url: str | None = Field(default=None, max_length=1500)
    media_ref_token: str | None = Field(default=None, max_length=64)
    carousel_items: list[PinterestCarouselItemDTO] | None = None
    cover_image_url: str | None = Field(default=None, max_length=1500)
    cover_image_key_frame_time_ms: int | None = Field(default=None, ge=0)
    scheduled_at: datetime | None = None
    publish_immediately: bool = False
    require_approval: bool = False


class PinterestPinUpdateRequestDTO(BaseModel):
    board_db_id: uuid.UUID | None = None
    board_section_id: str | None = Field(default=None, max_length=128)
    title: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=800)
    link_url: str | None = Field(default=None, max_length=2048)
    alt_text: str | None = Field(default=None, max_length=500)
    dominant_color: str | None = Field(default=None, max_length=16)


class PinterestPinScheduleRequestDTO(BaseModel):
    scheduled_at: datetime


class PinterestPinResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    pinterest_account_db_id: uuid.UUID
    board_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None
    media_upload_id: uuid.UUID | None
    pinterest_pin_id: str | None
    remote_board_id: str
    board_section_id: str | None
    title: str | None
    description: str | None
    link_url: str | None
    alt_text: str | None
    dominant_color: str | None
    media_source_type: str
    media_url: str | None
    carousel_items_json: list[dict[str, Any]]
    cover_image_url: str | None
    cover_image_key_frame_time_ms: int | None
    pin_url: str | None
    lifecycle_status: str
    is_trial_restricted: bool
    scheduled_at: datetime | None
    published_at: datetime | None
    pin_metrics_json: dict[str, Any]
    retry_count: int
    last_attempt_at: datetime | None
    last_synced_at: datetime | None
    sanitized_error: str | None
    created_at: datetime
    updated_at: datetime


class PinterestAnalyticsQueryRequestDTO(BaseModel):
    pinterest_account_db_id: uuid.UUID
    start_date: date
    end_date: date
    metric_types: list[str] | None = None
    app_types: str = Field(default="ALL", max_length=16)
    pin_db_id: uuid.UUID | None = None
    board_db_id: uuid.UUID | None = None
    ad_account_id: str | None = Field(default=None, max_length=64)


class PinterestAnalyticsRecordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    pinterest_account_db_id: uuid.UUID
    board_db_id: uuid.UUID | None
    pin_db_id: uuid.UUID | None
    pinterest_pin_id: str | None
    report_scope: str
    date_key: str
    period_start: datetime
    period_end: datetime
    impressions: int
    pin_clicks: int
    outbound_clicks: int
    saves: int
    engagement: int
    engagement_rate: float | None
    save_rate: float | None
    pin_click_rate: float | None
    outbound_click_rate: float | None
    video_mrc_views: int
    video_avg_watch_time: float
    video_v50_watch_time: int
    quartile_95_percent_view: int
    unavailable_metrics_json: dict[str, str]
    metrics_json: dict[str, Any]
    created_at: datetime


class PinterestAnalyticsQueryResultDTO(BaseModel):
    account_db_id: uuid.UUID
    account_type: str
    scope: str
    start_date: date
    end_date: date
    derived_rollup: bool
    summary_metrics: dict[str, Any]
    unavailable_metrics: dict[str, str]
    records: list[PinterestAnalyticsRecordResponseDTO]


class PinterestSyncRequestDTO(BaseModel):
    pinterest_account_db_id: uuid.UUID | None = None
    sync_boards: bool = True
    sync_pins: bool = True
    sync_analytics: bool = True


class PinterestSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    pinterest_account_db_id: uuid.UUID | None
    sync_type: str
    rate_limit_category: str
    status: str
    items_processed: int
    api_calls_made: int
    rate_limit_remaining: int | None
    cursor_value: str | None
    started_at: datetime
    completed_at: datetime | None
    sanitized_error: str | None
    details_json: dict[str, Any]


class PinterestUnsupportedActionRequestDTO(BaseModel):
    note: str | None = Field(default=None, max_length=255)
