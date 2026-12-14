"""Pydantic v2 Schemas (Request/Response DTOs) for Enterprise CRM (Prompt 35)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CrmBaseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ── Settings, Lifecycle, Tags & Custom Fields ─────────────────────────────────


class CrmSettingsDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    default_currency: str
    auto_create_lead_from_inbox: bool
    inactive_customer_days: int
    qualified_score_threshold: int
    high_priority_score_threshold: int
    duplicate_match_fields_json: list[str]
    ai_capabilities_json: dict[str, bool]
    enabled_lead_statuses_json: list[str]
    enabled_activity_types_json: list[str]
    import_max_rows: int
    export_expiry_hours: int
    data_retention_days: int
    updated_at: datetime


class CrmSettingsUpdateDTO(BaseModel):
    default_currency: str | None = Field(default=None, min_length=3, max_length=8)
    auto_create_lead_from_inbox: bool | None = None
    inactive_customer_days: int | None = Field(default=None, ge=1, le=3650)
    qualified_score_threshold: int | None = Field(default=None, ge=0, le=100)
    high_priority_score_threshold: int | None = Field(default=None, ge=0, le=100)
    duplicate_match_fields_json: list[str] | None = None
    ai_capabilities_json: dict[str, bool] | None = None
    enabled_lead_statuses_json: list[str] | None = None
    enabled_activity_types_json: list[str] | None = None
    import_max_rows: int | None = Field(default=None, ge=10, le=50000)
    export_expiry_hours: int | None = Field(default=None, ge=1, le=720)
    data_retention_days: int | None = Field(default=None, ge=30, le=3650)


class CrmLifecycleStageDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    stage_key: str
    display_name: str
    description: str | None = None
    display_order: int
    is_system: bool
    is_active: bool


class CrmLifecycleStageUpsertDTO(BaseModel):
    stage_key: str = Field(min_length=2, max_length=48, pattern=r"^[A-Z0-9_]+$")
    display_name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    display_order: int = Field(default=1, ge=1, le=200)
    is_active: bool = True


class CrmTagDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    slug: str
    color_hex: str
    description: str | None = None


class CrmTagCreateDTO(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color_hex: str = Field(default="#E32200", pattern=r"^#[0-9A-Fa-f]{6}$")
    description: str | None = Field(default=None, max_length=255)


class CrmCustomFieldDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    entity_type: str
    field_key: str
    label: str
    field_type: str
    options_json: list[str]
    is_required: bool
    is_active: bool
    display_order: int


class CrmCustomFieldCreateDTO(BaseModel):
    entity_type: Literal["CONTACT", "COMPANY", "LEAD", "OPPORTUNITY"]
    field_key: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=120)
    field_type: Literal["TEXT", "NUMBER", "BOOLEAN", "DATE", "SELECT", "MULTI_SELECT"] = "TEXT"
    options_json: list[str] = Field(default_factory=list)
    is_required: bool = False
    display_order: int = Field(default=1, ge=1, le=500)


# ── Companies ─────────────────────────────────────────────────────────────────


class CrmCompanyCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=240)
    domain: str | None = Field(default=None, max_length=255)
    industry: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=512)
    phone: str | None = Field(default=None, max_length=48)
    email: str | None = Field(default=None, max_length=255)
    address_line1: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    employee_count: int | None = Field(default=None, ge=0)
    annual_revenue_cents: int | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    tags_json: list[str] = Field(default_factory=list)
    custom_fields_json: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


class CrmCompanyUpdateDTO(BaseModel):
    owner_user_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=240)
    domain: str | None = Field(default=None, max_length=255)
    industry: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=512)
    phone: str | None = Field(default=None, max_length=48)
    email: str | None = Field(default=None, max_length=255)
    address_line1: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    employee_count: int | None = Field(default=None, ge=0)
    annual_revenue_cents: int | None = Field(default=None, ge=0)
    status: Literal["ACTIVE", "INACTIVE", "ARCHIVED"] | None = None
    tags_json: list[str] | None = None
    custom_fields_json: dict[str, Any] | None = None
    notes: str | None = None


class CrmCompanyDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    name: str
    domain: str | None = None
    industry: str | None = None
    website: str | None = None
    phone: str | None = None
    email: str | None = None
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    region: str | None = None
    postal_code: str | None = None
    employee_count: int | None = None
    annual_revenue_cents: int | None = None
    currency: str
    status: str
    tags_json: list[str]
    custom_fields_json: dict[str, Any]
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


# ── Contacts & Consent ────────────────────────────────────────────────────────


class CrmContactCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    inbox_contact_id: uuid.UUID | None = None
    whatsapp_contact_id: uuid.UUID | None = None
    full_name: str = Field(min_length=1, max_length=240)
    first_name: str | None = Field(default=None, max_length=120)
    last_name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    secondary_emails_json: list[str] = Field(default_factory=list)
    phone_e164: str | None = Field(default=None, max_length=32)
    secondary_phones_json: list[str] = Field(default_factory=list)
    company_name: str | None = Field(default=None, max_length=240)
    job_title: str | None = Field(default=None, max_length=160)
    address_line1: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    contact_source: str = Field(default="MANUAL", max_length=64)
    lifecycle_stage_key: str = Field(default="LEAD", max_length=48)
    customer_status: str = Field(default="PROSPECT", max_length=32)
    tags_json: list[str] = Field(default_factory=list)
    custom_fields_json: dict[str, Any] = Field(default_factory=dict)
    communication_preferences_json: dict[str, Any] = Field(
        default_factory=lambda: {"email": True, "whatsapp": False, "sms": False, "phone": True}
    )
    consent_status: Literal["OPTED_IN", "OPTED_OUT", "PENDING", "UNKNOWN", "REVOKED"] = "UNKNOWN"
    do_not_contact: bool = False


class CrmContactUpdateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=240)
    first_name: str | None = Field(default=None, max_length=120)
    last_name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=255)
    secondary_emails_json: list[str] | None = None
    phone_e164: str | None = Field(default=None, max_length=32)
    secondary_phones_json: list[str] | None = None
    company_name: str | None = Field(default=None, max_length=240)
    job_title: str | None = Field(default=None, max_length=160)
    address_line1: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    contact_source: str | None = Field(default=None, max_length=64)
    lifecycle_stage_key: str | None = Field(default=None, max_length=48)
    customer_status: str | None = Field(default=None, max_length=32)
    tags_json: list[str] | None = None
    custom_fields_json: dict[str, Any] | None = None
    communication_preferences_json: dict[str, Any] | None = None
    consent_status: Literal["OPTED_IN", "OPTED_OUT", "PENDING", "UNKNOWN", "REVOKED"] | None = None
    do_not_contact: bool | None = None
    is_archived: bool | None = None


class CrmContactDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    inbox_contact_id: uuid.UUID | None = None
    whatsapp_contact_id: uuid.UUID | None = None
    lifecycle_stage_id: uuid.UUID | None = None
    merged_into_contact_id: uuid.UUID | None = None
    full_name: str
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    secondary_emails_json: list[str]
    phone_e164: str | None = None
    secondary_phones_json: list[str]
    company_name: str | None = None
    job_title: str | None = None
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    region: str | None = None
    postal_code: str | None = None
    contact_source: str
    lifecycle_stage_key: str
    customer_status: str
    tags_json: list[str]
    custom_fields_json: dict[str, Any]
    communication_preferences_json: dict[str, Any]
    consent_status: str
    do_not_contact: bool
    pii_redacted: bool = False
    last_interaction_at: datetime | None = None
    converted_to_customer_at: datetime | None = None
    is_archived: bool
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CrmDuplicateCandidateDTO(BaseModel):
    contact_id: uuid.UUID
    duplicate_contact_id: uuid.UUID
    full_name: str
    duplicate_full_name: str
    match_reasons: list[str]
    confidence: Literal["HIGH", "MEDIUM", "LOW"]


class CrmContactMergeRequestDTO(BaseModel):
    duplicate_contact_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=500)
    prefer_duplicate_fields: list[str] = Field(default_factory=list)


class CrmConsentRecordCreateDTO(BaseModel):
    channel: Literal["EMAIL", "WHATSAPP", "SMS", "SOCIAL", "PHONE", "MARKETING"]
    status: Literal["OPTED_IN", "OPTED_OUT", "PENDING", "REVOKED"]
    lawful_basis: str | None = Field(default=None, max_length=120)
    source: str = Field(default="MANUAL", max_length=120)
    proof_reference: str | None = Field(default=None, max_length=255)
    expires_at: datetime | None = None


class CrmConsentRecordDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    channel: str
    status: str
    lawful_basis: str | None = None
    source: str
    proof_reference: str | None = None
    occurred_at: datetime
    expires_at: datetime | None = None


# ── Leads, Sources, Assignment & Scoring ──────────────────────────────────────


class CrmLeadSourceCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    source_key: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    channel_type: Literal[
        "WEBSITE_FORM",
        "LANDING_PAGE",
        "CAMPAIGN",
        "FACEBOOK_LEAD_FORM",
        "INSTAGRAM_LEAD_FORM",
        "WHATSAPP",
        "SOCIAL",
        "GOOGLE_ADS",
        "GBP",
        "MANUAL",
        "CSV_IMPORT",
        "API",
    ]
    provider_key: str | None = Field(default=None, max_length=48)
    external_form_id: str | None = Field(default=None, max_length=160)
    default_owner_user_id: uuid.UUID | None = None
    default_score: int = Field(default=15, ge=0, le=100)


class CrmLeadSourceDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    source_key: str
    channel_type: str
    provider_key: str | None = None
    external_form_id: str | None = None
    default_owner_user_id: uuid.UUID | None = None
    default_score: int
    is_active: bool
    capability_status: str
    metadata_json: dict[str, Any]


class CrmAssignmentRuleCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    priority: int = Field(default=100, ge=1, le=1000)
    source_key: str | None = Field(default=None, max_length=80)
    platform: str | None = Field(default=None, max_length=48)
    region: str | None = Field(default=None, max_length=120)
    strategy: Literal["DIRECT_OWNER", "ROUND_ROBIN", "TEAM"] = "DIRECT_OWNER"
    target_user_id: uuid.UUID | None = None
    target_team_id: uuid.UUID | None = None


class CrmAssignmentRuleDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    name: str
    priority: int
    source_key: str | None = None
    platform: str | None = None
    region: str | None = None
    strategy: str
    target_user_id: uuid.UUID | None = None
    target_team_id: uuid.UUID | None = None
    is_active: bool


class CrmScoringRuleCreateDTO(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    rule_type: Literal["RULE", "ENGAGEMENT", "CAMPAIGN", "COMPLETENESS", "SOURCE_QUALITY", "CUSTOM"]
    field_key: str = Field(min_length=1, max_length=80)
    operator: Literal["equals", "not_equals", "contains", "exists", "gte", "lte"] = "equals"
    expected_value: str | None = Field(default=None, max_length=255)
    score_delta: int = Field(ge=-100, le=100)
    priority: int = Field(default=100, ge=1, le=1000)
    description: str | None = Field(default=None, max_length=500)


class CrmScoringRuleDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    rule_type: str
    field_key: str
    operator: str
    expected_value: str | None = None
    score_delta: int
    priority: int
    is_active: bool
    description: str | None = None


class CrmLeadCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    inbox_conversation_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    full_name: str = Field(min_length=1, max_length=240)
    email: str | None = Field(default=None, max_length=255)
    phone_e164: str | None = Field(default=None, max_length=32)
    company_name: str | None = Field(default=None, max_length=240)
    source_key: str = Field(default="MANUAL", max_length=80)
    platform: str | None = Field(default=None, max_length=48)
    status: Literal[
        "NEW", "UNQUALIFIED", "QUALIFIED", "HIGH_PRIORITY", "NURTURING", "CONVERTED", "LOST"
    ] = "NEW"
    manual_score_override: int | None = Field(default=None, ge=0, le=100)
    consent_status: Literal["OPTED_IN", "OPTED_OUT", "PENDING", "UNKNOWN", "REVOKED"] = "UNKNOWN"
    communication_preferences_json: dict[str, Any] = Field(
        default_factory=lambda: {"email": True, "whatsapp": False}
    )
    notes: str | None = None
    custom_fields_json: dict[str, Any] = Field(default_factory=dict)
    create_contact_if_missing: bool = True


class CrmLeadUpdateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    full_name: str | None = Field(default=None, min_length=1, max_length=240)
    email: str | None = Field(default=None, max_length=255)
    phone_e164: str | None = Field(default=None, max_length=32)
    company_name: str | None = Field(default=None, max_length=240)
    status: (
        Literal[
            "NEW", "UNQUALIFIED", "QUALIFIED", "HIGH_PRIORITY", "NURTURING", "CONVERTED", "LOST"
        ]
        | None
    ) = None
    manual_score_override: int | None = Field(default=None, ge=0, le=100)
    consent_status: Literal["OPTED_IN", "OPTED_OUT", "PENDING", "UNKNOWN", "REVOKED"] | None = None
    communication_preferences_json: dict[str, Any] | None = None
    lost_reason: str | None = Field(default=None, max_length=500)
    notes: str | None = None
    custom_fields_json: dict[str, Any] | None = None


class CrmLeadConvertRequestDTO(BaseModel):
    create_opportunity: bool = True
    opportunity_title: str | None = Field(default=None, max_length=240)
    pipeline_id: uuid.UUID | None = None
    amount_cents: int = Field(default=0, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    expected_close_date: date | None = None


class CrmLeadDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    lead_source_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    inbox_conversation_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    full_name: str
    email: str | None = None
    phone_e164: str | None = None
    company_name: str | None = None
    source_key: str
    platform: str | None = None
    status: str
    lead_score: int
    manual_score_override: int | None = None
    score_breakdown_json: dict[str, Any]
    ai_score: int | None = None
    ai_explanation_json: dict[str, Any]
    ai_reviewed_by_user_id: uuid.UUID | None = None
    ai_reviewed_at: datetime | None = None
    consent_status: str
    communication_preferences_json: dict[str, Any]
    pii_redacted: bool = False
    first_response_at: datetime | None = None
    last_activity_at: datetime | None = None
    converted_at: datetime | None = None
    lost_reason: str | None = None
    notes: str | None = None
    custom_fields_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


# ── Pipelines & Opportunities ─────────────────────────────────────────────────


class CrmPipelineStageInputDTO(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    stage_key: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    display_order: int = Field(ge=1, le=100)
    default_probability: int = Field(default=25, ge=0, le=100)
    stage_type: Literal["OPEN", "WON", "LOST"] = "OPEN"
    color_hex: str = Field(default="#2563EB", pattern=r"^#[0-9A-Fa-f]{6}$")


class CrmPipelineStageDTO(CrmBaseDTO):
    id: uuid.UUID
    pipeline_id: uuid.UUID
    name: str
    stage_key: str
    display_order: int
    default_probability: int
    stage_type: str
    color_hex: str
    is_active: bool


class CrmPipelineCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    is_default: bool = False
    stages: list[CrmPipelineStageInputDTO] = Field(default_factory=list)


class CrmPipelineDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    currency: str
    is_default: bool
    is_active: bool
    stages: list[CrmPipelineStageDTO] = Field(default_factory=list)
    created_at: datetime


class CrmOpportunityProductInputDTO(BaseModel):
    product_service_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    quantity: int = Field(default=1, ge=1, le=100000)
    unit_price_cents: int = Field(ge=0)
    discount_cents: int = Field(default=0, ge=0)


class CrmOpportunityProductDTO(CrmBaseDTO):
    id: uuid.UUID
    product_service_id: uuid.UUID | None = None
    name: str
    quantity: int
    unit_price_cents: int
    discount_cents: int
    total_cents: int
    currency: str


class CrmOpportunityCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    pipeline_id: uuid.UUID | None = None
    stage_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=240)
    amount_cents: int = Field(default=0, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    probability: int | None = Field(default=None, ge=0, le=100)
    expected_close_date: date | None = None
    notes: str | None = None
    tags_json: list[str] = Field(default_factory=list)
    custom_fields_json: dict[str, Any] = Field(default_factory=dict)
    products: list[CrmOpportunityProductInputDTO] = Field(default_factory=list)


class CrmOpportunityUpdateDTO(BaseModel):
    owner_user_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=240)
    amount_cents: int | None = Field(default=None, ge=0)
    probability: int | None = Field(default=None, ge=0, le=100)
    expected_close_date: date | None = None
    notes: str | None = None
    tags_json: list[str] | None = None
    custom_fields_json: dict[str, Any] | None = None


class CrmOpportunityMoveStageDTO(BaseModel):
    stage_id: uuid.UUID
    win_loss_reason: str | None = Field(default=None, max_length=500)


class CrmOpportunityDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    pipeline_id: uuid.UUID
    stage_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    owner_user_id: uuid.UUID | None = None
    title: str
    amount_cents: int
    currency: str
    probability: int
    expected_close_date: date | None = None
    status: str
    win_loss_reason: str | None = None
    closed_at: datetime | None = None
    notes: str | None = None
    tags_json: list[str]
    custom_fields_json: dict[str, Any]
    products: list[CrmOpportunityProductDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CrmOpportunityHistoryDTO(CrmBaseDTO):
    id: uuid.UUID
    opportunity_id: uuid.UUID
    from_stage_id: uuid.UUID | None = None
    to_stage_id: uuid.UUID | None = None
    from_status: str | None = None
    to_status: str
    from_amount_cents: int | None = None
    to_amount_cents: int | None = None
    actor_user_id: uuid.UUID | None = None
    reason: str | None = None
    occurred_at: datetime


# ── Activities, Timeline, Segments & Comms ────────────────────────────────────


class CrmActivityCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    activity_type: Literal[
        "CALL", "MEETING", "EMAIL", "WHATSAPP", "FOLLOW_UP", "TASK", "NOTE", "REMINDER", "CUSTOM"
    ] = "TASK"
    custom_type_label: str | None = Field(default=None, max_length=80)
    title: str = Field(min_length=1, max_length=240)
    description: str | None = None
    priority: Literal["LOW", "MEDIUM", "HIGH", "URGENT"] = "MEDIUM"
    due_at: datetime | None = None
    reminder_at: datetime | None = None
    sync_google_calendar: bool = False


class CrmActivityUpdateDTO(BaseModel):
    assigned_user_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = None
    status: Literal["OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"] | None = None
    priority: Literal["LOW", "MEDIUM", "HIGH", "URGENT"] | None = None
    due_at: datetime | None = None
    reminder_at: datetime | None = None


class CrmActivityDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    contact_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    created_by_user_id: uuid.UUID | None = None
    activity_type: str
    custom_type_label: str | None = None
    title: str
    description: str | None = None
    status: str
    priority: str
    due_at: datetime | None = None
    reminder_at: datetime | None = None
    overdue_notified_at: datetime | None = None
    completed_at: datetime | None = None
    external_calendar_status: str
    created_at: datetime
    updated_at: datetime


class CrmTimelineItemDTO(BaseModel):
    id: str
    source: str
    event_type: str
    title: str
    summary: str | None = None
    occurred_at: datetime
    actor_user_id: uuid.UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CrmSegmentCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    segment_mode: Literal["DYNAMIC", "STATIC"] = "DYNAMIC"
    criteria_json: dict[str, Any] = Field(default_factory=dict)
    static_contact_ids_json: list[str] = Field(default_factory=list)


class CrmSegmentDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    segment_mode: str
    criteria_json: dict[str, Any]
    static_contact_ids_json: list[str]
    member_count: int
    last_calculated_at: datetime | None = None
    is_active: bool
    created_at: datetime


class CrmCommunicationSendDTO(BaseModel):
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    channel: Literal["EMAIL", "WHATSAPP"]
    subject: str | None = Field(default=None, max_length=255)
    body: str = Field(min_length=1, max_length=4000)
    template_key: str | None = Field(default=None, max_length=120)
    whatsapp_phone_db_id: uuid.UUID | None = None
    human_approved: bool = False


class CrmCommunicationLogDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    channel: str
    direction: str
    subject: str | None = None
    body_preview: str
    template_key: str | None = None
    status: str
    external_reference: str | None = None
    error_message: str | None = None
    occurred_at: datetime


class CrmAiAssistRequestDTO(BaseModel):
    capability: Literal[
        "lead_summary",
        "interaction_summary",
        "suggested_actions",
        "draft_email",
        "draft_whatsapp",
        "lead_qualification",
        "opportunity_summary",
        "sentiment_analysis",
        "meeting_prep",
        "retention_suggestions",
    ]
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    opportunity_id: uuid.UUID | None = None
    context_notes: str | None = Field(default=None, max_length=1500)


class CrmAiAssistResponseDTO(BaseModel):
    capability: str
    summary: str
    recommendations: list[str]
    factors: list[str]
    draft_subject: str | None = None
    draft_body: str | None = None
    predicted_score: int | None = None
    requires_human_review: bool = True
    is_prediction: bool = True
    provider_key: str
    model_key: str
    prompt_tokens: int
    completion_tokens: int


# ── Import / Export & Analytics ───────────────────────────────────────────────


class CrmImportPreviewRequestDTO(BaseModel):
    entity_type: Literal["CONTACT", "LEAD"] = "CONTACT"
    filename: str = Field(min_length=1, max_length=255)
    file_format: Literal["CSV", "XLSX"] = "CSV"
    content_base64: str = Field(min_length=1)
    column_mapping_json: dict[str, str] = Field(default_factory=dict)
    duplicate_policy: Literal["SKIP", "UPDATE", "FLAG"] = "SKIP"
    business_id: uuid.UUID | None = None


class CrmImportJobDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    entity_type: str
    filename: str
    file_format: str
    status: str
    column_mapping_json: dict[str, str]
    duplicate_policy: str
    total_rows: int
    valid_rows: int
    created_count: int
    updated_count: int
    skipped_count: int
    duplicate_count: int
    error_count: int
    errors_json: list[dict[str, Any]]
    preview_json: list[dict[str, Any]]
    created_at: datetime
    completed_at: datetime | None = None


class CrmExportRequestDTO(BaseModel):
    entity_type: Literal["CONTACT", "LEAD", "OPPORTUNITY", "SEGMENT"] = "CONTACT"
    export_format: Literal["CSV", "XLSX"] = "CSV"
    selected_fields_json: list[str] = Field(default_factory=list)
    filters_json: dict[str, Any] = Field(default_factory=dict)


class CrmExportJobDTO(CrmBaseDTO):
    id: uuid.UUID
    organization_id: uuid.UUID
    entity_type: str
    export_format: str
    status: str
    row_count: int
    filename: str
    file_size_bytes: int
    checksum_sha256: str | None = None
    expires_at: datetime | None = None
    created_at: datetime
    completed_at: datetime | None = None


class CrmInboxLinkRequestDTO(BaseModel):
    conversation_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    create_lead: bool = False
    confirmed_match: bool = False
    lead_source_key: str = "SOCIAL_INBOX"


class CrmAdminOverviewDTO(BaseModel):
    organizations_total: int = 0
    crm_enabled_organizations: int = 0
    total_contacts: int = 0
    total_leads: int = 0
    qualified_leads: int = 0
    converted_leads: int = 0
    total_opportunities: int = 0
    won_opportunities: int = 0
    active_pipelines: int = 0
    active_segments: int = 0
    import_jobs_total: int = 0
    export_jobs_total: int = 0
    privacy_notice: str = "Aggregated non-PII CRM governance counts across active organizations."
