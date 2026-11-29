"""
Pydantic v2 Schemas & DTOs for Unified Campaign Management & Orchestration.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.campaigns.models import CampaignObjective, CampaignPriority, CampaignStatus

VALID_OBJECTIVES = {o.value for o in CampaignObjective}
VALID_PRIORITIES = {p.value for p in CampaignPriority}
VALID_STATUSES = {s.value for s in CampaignStatus}


class CampaignObjectiveDescriptorDTO(BaseModel):
    code: str
    label: str
    description: str
    recommended_channels: list[str]
    primary_kpi: str


class ChannelCapabilityDescriptorDTO(BaseModel):
    provider_key: str
    label: str
    supported_modes: list[str]
    capability_status: str
    notes: str


class CampaignChannelAttachDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_key: str = Field(min_length=1, max_length=48)
    channel_type: str = Field(default="SOCIAL_ORGANIC", max_length=32)
    publishing_mode: str = Field(default="ORGANIC_POST", max_length=32)
    integration_connection_id: uuid.UUID | None = None
    linked_google_ads_campaign_id: uuid.UUID | None = None
    linked_whatsapp_campaign_id: uuid.UUID | None = None
    external_account_id: str | None = Field(default=None, max_length=160)
    external_account_name: str | None = Field(default=None, max_length=200)
    config_json: dict[str, Any] = Field(default_factory=dict)


class CampaignChannelResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    provider_key: str
    channel_type: str
    publishing_mode: str
    integration_connection_id: uuid.UUID | None = None
    linked_google_ads_campaign_id: uuid.UUID | None = None
    linked_whatsapp_campaign_id: uuid.UUID | None = None
    external_account_id: str | None = None
    external_account_name: str | None = None
    capability_status: str
    capability_notes: str | None = None
    sync_status: str
    config_json: dict[str, Any] = Field(default_factory=dict)


class CampaignAssetLinkCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_kind: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=1, max_length=240)
    ai_content_id: uuid.UUID | None = None
    ai_media_asset_id: uuid.UUID | None = None
    publishing_media_asset_id: uuid.UUID | None = None
    content_schedule_id: uuid.UUID | None = None
    external_template_id: str | None = Field(default=None, max_length=160)
    variant_label: str | None = Field(default=None, max_length=80)
    sort_order: int = Field(default=0, ge=0, le=500)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class CampaignAssetLinkResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    asset_kind: str
    title: str
    ai_content_id: uuid.UUID | None = None
    ai_media_asset_id: uuid.UUID | None = None
    publishing_media_asset_id: uuid.UUID | None = None
    content_schedule_id: uuid.UUID | None = None
    external_template_id: str | None = None
    variant_label: str | None = None
    sort_order: int
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class CampaignAudienceSegmentCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=1000)
    segment_type: str = Field(default="INBOX_LEADS", max_length=40)
    filter_rules_json: dict[str, Any] = Field(default_factory=dict)
    consent_required: bool = True


class CampaignAudienceSegmentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    segment_type: str
    filter_rules_json: dict[str, Any] = Field(default_factory=dict)
    consent_required: bool
    estimated_reach: int
    opted_in_count: int
    suppressed_count: int
    synced_at: datetime | None = None
    created_at: datetime


class CampaignAudienceAttachDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    segment_id: uuid.UUID
    is_exclusion: bool = False


class CampaignBudgetAllocationDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_key: str = Field(min_length=1, max_length=48)
    campaign_channel_id: uuid.UUID | None = None
    planned_amount_cents: int = Field(ge=0)
    allocated_amount_cents: int = Field(default=0, ge=0)
    actual_spend_cents: int = Field(default=0, ge=0)
    daily_cap_cents: int | None = Field(default=None, ge=0)


class CampaignBudgetUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = Field(default="USD", min_length=3, max_length=8)
    planned_budget_cents: int = Field(ge=0)
    approved_budget_cents: int = Field(default=0, ge=0)
    committed_spend_cents: int = Field(default=0, ge=0)
    actual_spend_cents: int = Field(default=0, ge=0)
    alert_threshold_pct: int = Field(default=80, ge=10, le=100)
    notes: str | None = Field(default=None, max_length=1000)
    allocations: list[CampaignBudgetAllocationDTO] = Field(default_factory=list)


class CampaignBudgetAllocationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_key: str
    campaign_channel_id: uuid.UUID | None = None
    planned_amount_cents: int
    allocated_amount_cents: int
    actual_spend_cents: int
    daily_cap_cents: int | None = None


class CampaignBudgetResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    currency: str
    planned_budget_cents: int
    approved_budget_cents: int
    committed_spend_cents: int
    actual_spend_cents: int
    alert_threshold_pct: int
    alert_80_triggered_at: datetime | None = None
    alert_100_triggered_at: datetime | None = None
    notes: str | None = None
    utilization_pct: float = 0.0
    allocations: list[CampaignBudgetAllocationResponseDTO] = Field(default_factory=list)


class CampaignUtmCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=160)
    base_url: str = Field(min_length=8, max_length=1024)
    utm_source: str = Field(min_length=1, max_length=120)
    utm_medium: str = Field(min_length=1, max_length=120)
    utm_campaign: str = Field(min_length=1, max_length=160)
    utm_term: str | None = Field(default=None, max_length=120)
    utm_content: str | None = Field(default=None, max_length=120)
    click_target_provider: str | None = Field(default=None, max_length=48)


class CampaignUtmResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    label: str
    base_url: str
    utm_source: str
    utm_medium: str
    utm_campaign: str
    utm_term: str | None = None
    utm_content: str | None = None
    generated_url: str
    click_target_provider: str | None = None
    created_at: datetime


class CampaignMetricSnapshotDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    provider_key: str
    metric_date: date
    impressions: int
    reach: int
    clicks: int
    engagements: int
    leads: int
    conversions: int
    video_views: int
    spend_cents: int
    revenue_cents: int
    source_type: str


class CampaignTaskCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=240)
    description: str | None = Field(default=None, max_length=1000)
    assignee_user_id: uuid.UUID | None = None
    priority: str = Field(default="MEDIUM", max_length=24)
    due_at: datetime | None = None


class CampaignTaskUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(default=None, max_length=24)
    priority: str | None = Field(default=None, max_length=24)
    assignee_user_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=240)
    due_at: datetime | None = None


class CampaignTaskResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    title: str
    description: str | None = None
    assignee_user_id: uuid.UUID | None = None
    status: str
    priority: str
    due_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class CampaignCommentCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=2000)
    parent_comment_id: uuid.UUID | None = None
    is_internal: bool = True


class CampaignCommentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    author_user_id: uuid.UUID | None = None
    parent_comment_id: uuid.UUID | None = None
    body: str
    is_internal: bool
    created_at: datetime


class CampaignActivityResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    activity_type: str
    summary: str
    details_json: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime


class CampaignStatusHistoryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    from_status: str | None = None
    to_status: str
    reason: str | None = None
    created_at: datetime


class CampaignCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    objective: str = Field(default=CampaignObjective.BRAND_AWARENESS.value, max_length=48)
    priority: str = Field(default=CampaignPriority.MEDIUM.value, max_length=24)
    start_at: datetime | None = None
    end_at: datetime | None = None
    timezone: str = Field(default="UTC", min_length=2, max_length=64)
    approval_required: bool = True
    target_kpi_json: dict[str, Any] = Field(default_factory=dict)
    tags_json: list[str] = Field(default_factory=list)
    planned_budget_cents: int = Field(default=0, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    wizard_step: int = Field(default=1, ge=1, le=6)
    wizard_payload_json: dict[str, Any] = Field(default_factory=dict)
    channels: list[CampaignChannelAttachDTO] = Field(default_factory=list)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _validate_fields(self) -> CampaignCreateDTO:
        if self.objective not in VALID_OBJECTIVES:
            raise ValueError(f"Unsupported campaign objective '{self.objective}'.")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(f"Unsupported campaign priority '{self.priority}'.")
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValueError("end_at must be strictly after start_at.")
        return self


class CampaignUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    objective: str | None = Field(default=None, max_length=48)
    priority: str | None = Field(default=None, max_length=24)
    start_at: datetime | None = None
    end_at: datetime | None = None
    timezone: str | None = Field(default=None, min_length=2, max_length=64)
    approval_required: bool | None = None
    target_kpi_json: dict[str, Any] | None = None
    tags_json: list[str] | None = None
    wizard_step: int | None = Field(default=None, ge=1, le=6)
    wizard_payload_json: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _validate_updates(self) -> CampaignUpdateDTO:
        if self.objective is not None and self.objective not in VALID_OBJECTIVES:
            raise ValueError(f"Unsupported campaign objective '{self.objective}'.")
        if self.priority is not None and self.priority not in VALID_PRIORITIES:
            raise ValueError(f"Unsupported campaign priority '{self.priority}'.")
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValueError("end_at must be strictly after start_at.")
        return self


class CampaignTransitionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: str
    reason: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _validate_status(self) -> CampaignTransitionDTO:
        if self.target_status not in VALID_STATUSES:
            raise ValueError(f"Unsupported status '{self.target_status}'.")
        return self


class CampaignSubmitApprovalDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: uuid.UUID | None = None
    submission_notes: str | None = Field(default=None, max_length=1000)


class CampaignSummaryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    code: str
    name: str
    objective: str
    status: str
    priority: str
    start_at: datetime | None = None
    end_at: datetime | None = None
    timezone: str
    approval_required: bool
    approval_status: str
    planned_budget_cents: int = 0
    actual_spend_cents: int = 0
    currency: str = "USD"
    channels_count: int = 0
    channel_keys: list[str] = Field(default_factory=list)
    tags_json: list[str] = Field(default_factory=list)
    wizard_step: int = 1
    created_at: datetime
    updated_at: datetime


class CampaignDetailDTO(CampaignSummaryDTO):
    description: str | None = None
    parent_campaign_id: uuid.UUID | None = None
    active_approval_instance_id: uuid.UUID | None = None
    target_kpi_json: dict[str, Any] = Field(default_factory=dict)
    wizard_payload_json: dict[str, Any] = Field(default_factory=dict)
    activated_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    archived_at: datetime | None = None
    last_error_code: str | None = None
    last_error_message: str | None = None
    channels: list[CampaignChannelResponseDTO] = Field(default_factory=list)
    assets: list[CampaignAssetLinkResponseDTO] = Field(default_factory=list)
    audiences: list[CampaignAudienceSegmentResponseDTO] = Field(default_factory=list)
    budget: CampaignBudgetResponseDTO | None = None
    utms: list[CampaignUtmResponseDTO] = Field(default_factory=list)
    metrics: list[CampaignMetricSnapshotDTO] = Field(default_factory=list)
    history: list[CampaignStatusHistoryDTO] = Field(default_factory=list)
    tasks: list[CampaignTaskResponseDTO] = Field(default_factory=list)
    comments: list[CampaignCommentResponseDTO] = Field(default_factory=list)
    activities: list[CampaignActivityResponseDTO] = Field(default_factory=list)


class CampaignDashboardDTO(BaseModel):
    total_campaigns: int
    active_campaigns: int
    scheduled_campaigns: int
    pending_approval_campaigns: int
    completed_campaigns: int
    total_planned_budget_cents: int
    total_actual_spend_cents: int
    total_impressions: int
    total_clicks: int
    total_leads: int
    total_conversions: int
    total_revenue_cents: int
    budget_utilization_pct: float
    roas: float
    status_breakdown: dict[str, int] = Field(default_factory=dict)
    channel_breakdown: dict[str, int] = Field(default_factory=dict)


class CampaignCalendarEventDTO(BaseModel):
    id: uuid.UUID
    event_kind: str  # CAMPAIGN_SPAN | SCHEDULED_POST
    campaign_id: uuid.UUID
    campaign_name: str
    title: str
    status: str
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    channels: list[str] = Field(default_factory=list)


class CampaignAnalyticsSummaryDTO(BaseModel):
    total_impressions: int
    total_reach: int
    total_clicks: int
    total_engagements: int
    total_leads: int
    total_conversions: int
    total_spend_cents: int
    total_revenue_cents: int
    ctr_pct: float
    cpc_cents: int
    cpl_cents: int
    roas: float
    by_channel: list[dict[str, Any]] = Field(default_factory=list)
    by_campaign: list[dict[str, Any]] = Field(default_factory=list)
