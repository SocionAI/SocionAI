"""
Pydantic v2 Schemas for Google Analytics 4 (GA4) Integration & Cross-Platform Reporting.
Never exposes OAuth secrets, raw access tokens, or unvalidated query structures.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GoogleAnalyticsOAuthAuthorizeRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    redirect_uri: str = Field(min_length=8, max_length=500)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    scopes: list[str] | None = None


class GoogleAnalyticsOAuthCallbackRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str = Field(min_length=8, max_length=500)
    code: str | None = Field(default=None, max_length=512)
    error: str | None = Field(default=None, max_length=120)
    error_description: str | None = Field(default=None, max_length=500)


class GoogleAnalyticsDiscoverRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: uuid.UUID


class GoogleAnalyticsStatusResponseDTO(BaseModel):
    provider_key: str
    data_api_version: str
    admin_api_version: str
    sandbox_mode: bool
    sandbox_scenario: str
    required_scope: str
    freshness_notice: str
    quota_policy: dict[str, int]
    connected_accounts_count: int
    connected_properties_count: int
    mapped_properties_count: int
    saved_report_definitions_count: int
    insufficient_permission_properties_count: int
    last_synced_at: datetime | None = None


class GoogleAnalyticsAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    account_id: str
    resource_name: str
    display_name: str
    region_code: str | None = None
    last_synced_at: datetime | None = None
    created_at: datetime


class GoogleAnalyticsDataStreamResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_analytics_property_db_id: uuid.UUID
    stream_id: str
    resource_name: str
    stream_type: str
    display_name: str
    measurement_id: str | None = None
    firebase_app_id: str | None = None
    default_uri: str | None = None
    enhanced_measurement_enabled: bool
    stream_create_time: datetime | None = None
    created_at: datetime


class GoogleAnalyticsPropertyResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_analytics_account_db_id: uuid.UUID
    connection_id: uuid.UUID
    property_id: str
    resource_name: str
    parent_account_id: str
    display_name: str
    property_type: str
    service_level: str
    time_zone: str
    currency_code: str
    industry_category: str | None = None
    property_create_time: datetime | None = None
    ecommerce_enabled: bool
    google_signals_active: bool
    has_insufficient_permissions: bool
    access_status: str
    data_retention_event_ttl: str | None = None
    last_synced_at: datetime | None = None
    last_data_freshness_at: datetime | None = None
    freshness_lag_hours: int
    custom_dimensions_json: list[dict[str, Any]]
    custom_metrics_json: list[dict[str, Any]]
    key_events_json: list[dict[str, Any]]
    google_ads_links_json: list[dict[str, Any]]
    created_at: datetime


class GoogleAnalyticsMappingCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_analytics_property_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    website_url: str | None = Field(default=None, max_length=512)
    app_identifier: str | None = Field(default=None, max_length=255)
    mapping_label: str | None = Field(default=None, max_length=200)
    is_primary: bool = True


class GoogleAnalyticsMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    google_analytics_property_db_id: uuid.UUID
    integration_mapping_id: uuid.UUID | None = None
    website_url: str | None = None
    app_identifier: str | None = None
    mapping_label: str | None = None
    is_primary: bool
    is_active: bool
    created_at: datetime


class GA4DimensionFilterDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(min_length=1, max_length=128)
    match_type: str = Field(default="EXACT", max_length=32)
    value: str = Field(min_length=1, max_length=512)


class GA4OrderByDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_name: str = Field(min_length=1, max_length=128)
    direction: str = Field(default="DESCENDING", max_length=16)


class GA4StandardReportRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_analytics_property_db_id: uuid.UUID
    start_date: str = Field(min_length=10, max_length=10)
    end_date: str = Field(min_length=10, max_length=10)
    dimensions: list[str] | None = None
    metrics: list[str] | None = None
    row_limit: int = Field(default=50, ge=1, le=10000)
    offset: int = Field(default=0, ge=0)
    persist_records: bool = True


class GA4RealtimeReportRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_analytics_property_db_id: uuid.UUID
    dimensions: list[str] = Field(
        default_factory=lambda: ["minutesAgo", "country", "deviceCategory", "unifiedScreenName"]
    )
    metrics: list[str] = Field(
        default_factory=lambda: ["activeUsers", "screenPageViews", "eventCount", "keyEvents"]
    )
    row_limit: int = Field(default=25, ge=1, le=200)


class GA4CustomReportValidateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_analytics_property_db_id: uuid.UUID
    dimensions: list[str] = Field(default_factory=list, max_length=9)
    metrics: list[str] = Field(min_length=1, max_length=10)
    dimension_filter: GA4DimensionFilterDTO | None = None
    order_bys: list[GA4OrderByDTO] = Field(default_factory=list)
    row_limit: int = Field(default=100, ge=1, le=10000)


class GA4CustomReportExecuteRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_analytics_property_db_id: uuid.UUID
    report_definition_db_id: uuid.UUID | None = None
    start_date: str = Field(min_length=10, max_length=10)
    end_date: str = Field(min_length=10, max_length=10)
    dimensions: list[str] = Field(default_factory=list, max_length=9)
    metrics: list[str] = Field(min_length=1, max_length=10)
    dimension_filter: GA4DimensionFilterDTO | None = None
    order_bys: list[GA4OrderByDTO] = Field(default_factory=list)
    row_limit: int = Field(default=100, ge=1, le=10000)
    offset: int = Field(default=0, ge=0)
    persist_records: bool = True


class GA4ReportDefinitionCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_analytics_property_db_id: uuid.UUID
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    report_category: str = Field(default="CUSTOM", max_length=40)
    dimensions: list[str] = Field(default_factory=list, max_length=9)
    metrics: list[str] = Field(min_length=1, max_length=10)
    date_range_start: str = Field(min_length=10, max_length=10)
    date_range_end: str = Field(min_length=10, max_length=10)
    dimension_filter: GA4DimensionFilterDTO | None = None
    order_bys: list[GA4OrderByDTO] = Field(default_factory=list)
    row_limit: int = Field(default=100, ge=1, le=10000)
    is_scheduled: bool = False
    schedule_frequency: str = Field(default="MANUAL", max_length=32)


class GA4ReportDefinitionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_analytics_property_db_id: uuid.UUID
    name: str
    description: str | None = None
    report_category: str
    dimensions_json: list[str]
    metrics_json: list[str]
    date_range_start: str
    date_range_end: str
    dimension_filter_json: dict[str, Any] | None = None
    order_bys_json: list[dict[str, Any]]
    row_limit: int
    compatibility_verified: bool
    compatibility_warnings_json: list[str]
    is_scheduled: bool
    schedule_frequency: str
    last_executed_at: datetime | None = None
    created_at: datetime


class GA4AdminConfigMutateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=2, max_length=64)
    confirm_admin_change: bool = False


class GA4MetricRecordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    google_analytics_property_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    provider_key: str
    property_id: str
    report_category: str
    metric_name: str
    metric_value: str
    dimensions_json: dict[str, str]
    reporting_period_start: datetime
    reporting_period_end: datetime
    is_realtime: bool
    currency_code: str | None = None
    data_source: str
    retrieved_at: datetime
    freshness_note: str
    is_thresholded: bool


class CrossPlatformAnalyticsSeriesItemDTO(BaseModel):
    provider_key: str
    account_or_property_id: str
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    metric_name: str
    metric_value: str
    dimensions: dict[str, Any]
    reporting_period_start: datetime | None = None
    reporting_period_end: datetime | None = None
    currency_code: str | None = None
    retrieved_at: datetime
    freshness_note: str
    data_source: str
