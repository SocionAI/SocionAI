"""Pydantic v2 Schemas for Phase 8A Ecosystem, Low-Code, Voice AI, Search & Sub-Models."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _OrmSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PluginMarketplaceItemCreateDTO(BaseModel):
    slug: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(default="INTEGRATION", max_length=64)
    version: str = Field(default="1.0.0", max_length=32)
    summary: str = Field(min_length=3, max_length=400)
    manifest_json: dict[str, Any] = Field(default_factory=dict)


class PluginMarketplaceItemResponseDTO(_OrmSchema):
    id: uuid.UUID
    slug: str
    name: str
    category: str
    version: str
    summary: str
    is_verified: bool
    is_published: bool
    created_at: datetime


class TenantPluginInstallDTO(BaseModel):
    plugin_id: uuid.UUID
    config_json: dict[str, Any] = Field(default_factory=dict)


class TenantPluginInstallationResponseDTO(_OrmSchema):
    id: uuid.UUID
    organization_id: uuid.UUID
    plugin_id: uuid.UUID
    status: str
    config_json: dict[str, Any]
    created_at: datetime


class DeveloperAppCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    redirect_uris: list[str] = Field(default_factory=list)
    scopes: list[str] = Field(default_factory=lambda: ["read:content"])


class DeveloperAppResponseDTO(_OrmSchema):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    client_id: str
    redirect_uris: list[str]
    scopes: list[str]
    status: str
    created_at: datetime


class DeveloperAppCreatedDTO(DeveloperAppResponseDTO):
    client_secret: str


class SdkSpecResponseDTO(_OrmSchema):
    id: uuid.UUID
    sdk_key: str
    language: str
    package_name: str
    latest_version: str
    docs_url: str


class VisualWorkflowCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    trigger_type: str = Field(default="WEBHOOK", max_length=64)
    nodes_json: list[dict[str, Any]] = Field(default_factory=list)
    edges_json: list[dict[str, Any]] = Field(default_factory=list)


class VisualWorkflowResponseDTO(_OrmSchema):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    trigger_type: str
    nodes_json: list[dict[str, Any]]
    edges_json: list[dict[str, Any]]
    is_active: bool
    created_at: datetime


class VisualWorkflowExecuteDTO(BaseModel):
    input_json: dict[str, Any] = Field(default_factory=dict)


class VisualWorkflowExecutionResponseDTO(_OrmSchema):
    id: uuid.UUID
    workflow_id: uuid.UUID
    status: str
    input_json: dict[str, Any]
    output_json: dict[str, Any]
    created_at: datetime


class VoiceAiInteractionCreateDTO(BaseModel):
    ivr_queue_id: uuid.UUID | None = None
    caller_number_masked: str = Field(min_length=4, max_length=32)
    recording_consent_granted: bool = False
    consent_reference: str | None = Field(default=None, min_length=3, max_length=500)
    transcript: str = ""
    sentiment: str = Field(default="UNKNOWN", max_length=32)


class VoiceAiInteractionResponseDTO(_OrmSchema):
    id: uuid.UUID
    organization_id: uuid.UUID
    ivr_queue_id: uuid.UUID | None
    caller_number_masked: str
    recording_consent_granted: bool
    consent_evidence_json: dict[str, Any] = Field(default_factory=dict)
    transcript: str
    sentiment: str
    status: str
    created_at: datetime


class SearchDocumentCreateDTO(BaseModel):
    entity_type: str = Field(min_length=2, max_length=64)
    entity_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    snippet: str = ""
    tags_json: list[str] = Field(default_factory=list)


class SearchDocumentResponseDTO(_OrmSchema):
    id: uuid.UUID
    entity_type: str
    entity_id: str
    title: str
    snippet: str
    tags_json: list[str]
    created_at: datetime


class SavedSearchCreateDTO(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    query_text: str = Field(min_length=1, max_length=240)
    filters_json: dict[str, Any] = Field(default_factory=dict)


class SavedSearchResponseDTO(_OrmSchema):
    id: uuid.UUID
    name: str
    query_text: str
    filters_json: dict[str, Any]
    created_at: datetime


class CollabTeamCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=300)


class CollabTeamResponseDTO(_OrmSchema):
    id: uuid.UUID
    name: str
    description: str
    created_at: datetime


class CollabMessageCreateDTO(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class CollabMessageResponseDTO(_OrmSchema):
    id: uuid.UUID
    team_id: uuid.UUID
    sender_user_id: uuid.UUID | None
    body: str
    created_at: datetime


class CrmRoutingRuleCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    criteria_json: dict[str, Any] = Field(default_factory=dict)
    assign_to_role: str = Field(default="SALES_REP", max_length=64)
    priority_order: int = 1


class CrmRoutingRuleResponseDTO(_OrmSchema):
    id: uuid.UUID
    name: str
    criteria_json: dict[str, Any]
    assign_to_role: str
    priority_order: int
    is_active: bool
    created_at: datetime


class CustomerQuotationCreateDTO(BaseModel):
    quote_number: str = Field(min_length=2, max_length=64)
    customer_email: str = Field(min_length=3, max_length=255)
    total_cents: int = Field(ge=0)
    currency: str = Field(default="USD", max_length=12)


class CustomerQuotationResponseDTO(_OrmSchema):
    id: uuid.UUID
    quote_number: str
    customer_email: str
    total_cents: int
    currency: str
    status: str
    created_at: datetime


class BookingWidgetCreateDTO(BaseModel):
    widget_name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120)
    theme_color: str = Field(default="#E32200", max_length=24)


class BookingWidgetResponseDTO(_OrmSchema):
    id: uuid.UUID
    widget_name: str
    slug: str
    theme_color: str
    is_active: bool
    created_at: datetime


class CallbackScheduleCreateDTO(BaseModel):
    customer_phone_masked: str = Field(min_length=4, max_length=32)
    scheduled_for: datetime


class CallbackScheduleResponseDTO(_OrmSchema):
    id: uuid.UUID
    customer_phone_masked: str
    scheduled_for: datetime
    status: str
    created_at: datetime


class TaxRateCreateDTO(BaseModel):
    region_code: str = Field(min_length=2, max_length=24)
    label: str = Field(min_length=2, max_length=80)
    rate_bps: int = Field(ge=0, le=10000)


class TaxRateResponseDTO(_OrmSchema):
    id: uuid.UUID
    region_code: str
    label: str
    rate_bps: int
    is_active: bool
    created_at: datetime
