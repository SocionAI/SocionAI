"""
Strict Pydantic v2 DTOs & Contracts for Consolidated Analytics, BI & Reporting (Prompt 34).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class MetricAvailabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    ACTUAL_ZERO = "ACTUAL_ZERO"
    NOT_CONNECTED = "NOT_CONNECTED"
    PERMISSION_UNAVAILABLE = "PERMISSION_UNAVAILABLE"
    NOT_SYNCHRONIZED = "NOT_SYNCHRONIZED"
    UNSUPPORTED_BY_PROVIDER = "UNSUPPORTED_BY_PROVIDER"
    SYNC_FAILED = "SYNC_FAILED"


class FreshnessInfoDTO(BaseModel):
    provider_key: str
    display_name: str
    connection_status: str
    availability_status: MetricAvailabilityStatus
    last_synced_at: datetime | None = None
    freshness_lag_seconds: int | None = None
    last_error: str | None = None
    unsupported_notes: str | None = None


class MetricCardDTO(BaseModel):
    metric_key: str
    display_name: str
    category: str
    unit: str
    value: float | None = None
    previous_value: float | None = None
    change_percent: float | None = None
    currency_code: str | None = None
    availability_status: MetricAvailabilityStatus
    status_reason: str | None = None
    supported_providers: list[str] = Field(default_factory=list)


class TimeSeriesPointDTO(BaseModel):
    date_key: date
    label: str
    metrics: dict[str, float | None] = Field(default_factory=dict)
    previous_metrics: dict[str, float | None] = Field(default_factory=dict)


class PlatformBreakdownDTO(BaseModel):
    provider_key: str
    display_name: str
    availability_status: MetricAvailabilityStatus
    connection_count: int = 0
    impressions: float | None = None
    reach: float | None = None
    engagement: float | None = None
    followers: float | None = None
    clicks: float | None = None
    conversions: float | None = None
    spend: float | None = None
    currency_code: str | None = None
    last_synced_at: datetime | None = None


class UnifiedDashboardResponse(BaseModel):
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    preset: str
    timezone_name: str
    start_date: date
    end_date: date
    prev_start_date: date
    prev_end_date: date
    currency_code: str | None = None
    mixed_currencies_detected: bool = False
    ai_insights_enabled: bool = True
    cards: list[MetricCardDTO] = Field(default_factory=list)
    time_series: list[TimeSeriesPointDTO] = Field(default_factory=list)
    platform_breakdown: list[PlatformBreakdownDTO] = Field(default_factory=list)
    freshness: list[FreshnessInfoDTO] = Field(default_factory=list)
    publishing_summary: dict[str, Any] = Field(default_factory=dict)
    review_summary: dict[str, Any] = Field(default_factory=dict)
    campaign_summary: dict[str, Any] = Field(default_factory=dict)


class PlatformReportResponse(BaseModel):
    provider_key: str
    display_name: str
    preset: str
    timezone_name: str
    start_date: date
    end_date: date
    availability_status: MetricAvailabilityStatus
    status_reason: str | None = None
    supported_metrics: list[str] = Field(default_factory=list)
    unsupported_notes: str | None = None
    freshness: FreshnessInfoDTO
    cards: list[MetricCardDTO] = Field(default_factory=list)
    time_series: list[TimeSeriesPointDTO] = Field(default_factory=list)
    breakdown_rows: list[dict[str, Any]] = Field(default_factory=list)
    top_items: list[dict[str, Any]] = Field(default_factory=list)


class CampaignAnalyticsItemDTO(BaseModel):
    campaign_id: uuid.UUID
    name: str
    status: str
    objective: str | None = None
    currency_code: str | None = None
    budget_amount: float | None = None
    actual_spend: float | None = None
    budget_utilization_pct: float | None = None
    impressions: float | None = None
    reach: float | None = None
    clicks: float | None = None
    engagements: float | None = None
    leads: float | None = None
    conversions: float | None = None
    revenue: float | None = None
    roi_percent: float | None = None
    cpl: float | None = None
    channel_breakdown: list[dict[str, Any]] = Field(default_factory=list)
    utm_breakdown: list[dict[str, Any]] = Field(default_factory=list)


class CampaignAnalyticsResponse(BaseModel):
    preset: str
    timezone_name: str
    start_date: date
    end_date: date
    currency_code: str | None = None
    mixed_currencies_detected: bool = False
    summary_cards: list[MetricCardDTO] = Field(default_factory=list)
    items: list[CampaignAnalyticsItemDTO] = Field(default_factory=list)
    total: int = 0


class ContentPerformanceItemDTO(BaseModel):
    post_id: uuid.UUID
    title: str
    content_type: str
    status: str
    platforms: list[str] = Field(default_factory=list)
    published_at: datetime | None = None
    impressions: float | None = None
    engagement: float | None = None
    engagement_rate: float | None = None
    clicks: float | None = None
    views: float | None = None
    is_reuse_candidate: bool = False
    availability_status: MetricAvailabilityStatus = MetricAvailabilityStatus.AVAILABLE


class ContentPerformanceResponse(BaseModel):
    preset: str
    timezone_name: str
    start_date: date
    end_date: date
    total_posts: int = 0
    published_posts: int = 0
    scheduled_posts: int = 0
    approved_posts: int = 0
    top_performing: list[ContentPerformanceItemDTO] = Field(default_factory=list)
    lowest_performing: list[ContentPerformanceItemDTO] = Field(default_factory=list)
    reuse_candidates: list[ContentPerformanceItemDTO] = Field(default_factory=list)
    by_content_type: list[dict[str, Any]] = Field(default_factory=list)
    by_platform: list[dict[str, Any]] = Field(default_factory=list)
    by_publish_hour: list[dict[str, Any]] = Field(default_factory=list)
    consistency_series: list[dict[str, Any]] = Field(default_factory=list)


class AgencyClientPerformanceDTO(BaseModel):
    business_id: uuid.UUID
    business_name: str
    relationship_type: str
    connected_platforms: list[str] = Field(default_factory=list)
    impressions: float | None = None
    engagement: float | None = None
    clicks: float | None = None
    leads: float | None = None
    conversions: float | None = None
    spend: float | None = None
    currency_code: str | None = None


class MultiLocationComparisonDTO(BaseModel):
    location_id: uuid.UUID
    business_id: uuid.UUID
    location_name: str
    city: str | None = None
    impressions: float | None = None
    website_clicks: float | None = None
    calls: float | None = None
    direction_requests: float | None = None
    reviews_count: int = 0
    average_rating: float | None = None
    availability_status: MetricAvailabilityStatus = MetricAvailabilityStatus.AVAILABLE


class AgencyMultiLocationResponse(BaseModel):
    preset: str
    timezone_name: str
    start_date: date
    end_date: date
    organization_summary: dict[str, Any] = Field(default_factory=dict)
    clients: list[AgencyClientPerformanceDTO] = Field(default_factory=list)
    locations: list[MultiLocationComparisonDTO] = Field(default_factory=list)


class ReportTemplateDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    template_key: str
    name: str
    category: str
    description: str | None = None
    default_config_json: dict[str, Any] = Field(default_factory=dict)
    is_system: bool = True


class ReportSectionConfig(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=160)
    visualization: str = Field(default="metric_cards", max_length=40)
    order: int = Field(default=1, ge=1, le=50)
    metrics: list[str] = Field(default_factory=list)


class ReportConfigPayload(BaseModel):
    date_preset: str = Field(default="last_30d", max_length=32)
    start_date: date | None = None
    end_date: date | None = None
    timezone_name: str = Field(default="UTC", max_length=64)
    compare_previous_period: bool = True
    platforms: list[str] = Field(default_factory=list)
    business_ids: list[str] = Field(default_factory=list)
    location_ids: list[str] = Field(default_factory=list)
    campaign_ids: list[str] = Field(default_factory=list)
    content_types: list[str] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=lambda: ["impressions", "engagement", "clicks"])
    dimensions: list[str] = Field(default_factory=lambda: ["date", "platform"])
    filters: dict[str, Any] = Field(default_factory=dict)
    sections: list[ReportSectionConfig] = Field(default_factory=list)


class ReportDefinitionCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    template_key: str | None = Field(default=None, max_length=96)
    business_id: uuid.UUID | None = None
    config: ReportConfigPayload = Field(default_factory=ReportConfigPayload)


class ReportDefinitionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    business_id: uuid.UUID | None = None
    config: ReportConfigPayload | None = None


class ReportDefinitionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    template_key: str | None = None
    name: str
    description: str | None = None
    config_json: dict[str, Any] = Field(default_factory=dict)
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class ReportPreviewResponse(BaseModel):
    title: str
    generated_at: datetime
    timezone_name: str
    start_date: date
    end_date: date
    currency_code: str | None = None
    cards: list[MetricCardDTO] = Field(default_factory=list)
    sections: list[dict[str, Any]] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)


class ReportExportRequest(BaseModel):
    export_format: str = Field(default="PDF", pattern="^(PDF|XLSX|CSV|pdf|xlsx|csv)$")


class ReportExecutionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_definition_id: uuid.UUID
    scheduled_report_id: uuid.UUID | None = None
    export_format: str
    status: str
    filename: str
    file_size_bytes: int
    row_count: int
    checksum_sha256: str | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ReportRecipientInput(BaseModel):
    recipient_type: str = Field(default="USER", pattern="^(USER|AUTHORIZED_EXTERNAL)$")
    user_id: uuid.UUID | None = None
    email: EmailStr


class ReportRecipientDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scheduled_report_id: uuid.UUID
    recipient_type: str
    user_id: uuid.UUID | None = None
    email: str
    is_verified: bool
    is_active: bool


class ScheduledReportCreate(BaseModel):
    report_definition_id: uuid.UUID
    name: str = Field(..., min_length=2, max_length=160)
    frequency: str = Field(default="WEEKLY", pattern="^(DAILY|WEEKLY|MONTHLY|CUSTOM)$")
    cron_expression: str | None = Field(default=None, max_length=64)
    timezone_name: str = Field(default="UTC", max_length=64)
    export_format: str = Field(default="PDF", pattern="^(PDF|XLSX|CSV)$")
    recipients: list[ReportRecipientInput] = Field(default_factory=list)


class ScheduledReportUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    frequency: str | None = Field(default=None, pattern="^(DAILY|WEEKLY|MONTHLY|CUSTOM)$")
    cron_expression: str | None = Field(default=None, max_length=64)
    timezone_name: str | None = Field(default=None, max_length=64)
    export_format: str | None = Field(default=None, pattern="^(PDF|XLSX|CSV)$")
    is_active: bool | None = None
    recipients: list[ReportRecipientInput] | None = None


class ScheduledReportDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    report_definition_id: uuid.UUID
    name: str
    frequency: str
    cron_expression: str | None = None
    timezone_name: str
    export_format: str
    is_active: bool
    next_run_at: datetime | None = None
    last_run_at: datetime | None = None
    last_status: str | None = None
    recipients: list[ReportRecipientDTO] = Field(default_factory=list)
    created_at: datetime


class AiInsightGenerateRequest(BaseModel):
    preset: str = Field(default="last_30d", max_length=32)
    start_date: date | None = None
    end_date: date | None = None
    timezone_name: str = Field(default="UTC", max_length=64)
    business_id: uuid.UUID | None = None
    provider_key: str | None = Field(default=None, max_length=48)


class AiInsightDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    provider_key: str | None = None
    period_start: date
    period_end: date
    summary_text: str
    observations_json: list[dict[str, Any]] = Field(default_factory=list)
    recommendations_json: list[dict[str, Any]] = Field(default_factory=list)
    supporting_metrics_json: dict[str, Any] = Field(default_factory=dict)
    ai_provider_key: str
    model_key: str
    prompt_tokens: int
    completion_tokens: int
    is_sandbox: bool
    created_at: datetime


class AnalyticsSettingsUpdate(BaseModel):
    ai_insights_enabled: bool | None = None
    default_timezone: str | None = Field(default=None, max_length=64)
    default_currency: str | None = Field(default=None, max_length=16)


class AnalyticsSettingsDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    organization_id: uuid.UUID
    ai_insights_enabled: bool
    default_timezone: str
    default_currency: str
    updated_at: datetime


class AnalyticsSyncTriggerRequest(BaseModel):
    provider_key: str | None = Field(default=None, max_length=48)
    preset: str = Field(default="last_30d", max_length=32)
    start_date: date | None = None
    end_date: date | None = None
    timezone_name: str = Field(default="UTC", max_length=64)


class AnalyticsSyncRunDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    provider_key: str
    status: str
    period_start: date
    period_end: date
    records_processed: int
    freshness_lag_seconds: int | None = None
    sanitized_error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class AdminPlatformBiResponse(BaseModel):
    generated_at: datetime
    period_start: date
    period_end: date
    registered_organizations: int
    active_tenants: int
    active_subscriptions: int
    connected_social_accounts: int
    connected_accounts_by_platform: list[dict[str, Any]] = Field(default_factory=list)
    integration_health_summary: list[dict[str, Any]] = Field(default_factory=list)
    analytics_sync_activity: dict[str, Any] = Field(default_factory=dict)
    report_generation_activity: dict[str, Any] = Field(default_factory=dict)
    ai_usage_summary: dict[str, Any] = Field(default_factory=dict)
    storage_consumption_bytes: int = 0
    recent_sync_runs: list[dict[str, Any]] = Field(default_factory=list)
