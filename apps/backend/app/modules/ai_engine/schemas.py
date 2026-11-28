"""
Pydantic v2 Schemas (DTOs) for the AI Content Generation & Creative Studio.
Enforces strict field validation, never returns decrypted API keys or confidential system prompts,
and ensures all generated outputs are explicitly tagged as drafts requiring human review.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AiModelCapabilityResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    capability_key: str
    is_supported: bool
    constraints_json: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


class AiModelResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_key: str
    model_key: str
    display_name: str
    modality: str
    max_context_tokens: int
    max_output_tokens: int
    supported_aspect_ratios: list[str] = Field(default_factory=list)
    supported_resolutions: list[str] = Field(default_factory=list)
    supports_streaming: bool
    supports_json_schema: bool
    input_cost_per_1m_usd: str | None = None
    output_cost_per_1m_usd: str | None = None
    unit_cost_usd: str | None = None
    pricing_verified: bool
    pricing_source: str | None = None
    is_default_for_modality: bool
    is_active: bool
    capabilities: list[AiModelCapabilityResponseDTO] = Field(default_factory=list)


class AiProviderResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_key: str
    display_name: str
    vendor_name: str
    description: str | None = None
    requires_api_key: bool
    supports_text: bool
    supports_structured_json: bool
    supports_image: bool
    supports_video: bool
    supports_embeddings: bool
    health_status: str
    last_health_check_at: datetime | None = None
    default_timeout_seconds: float
    default_priority: int
    is_active: bool
    is_sandbox_fallback_active: bool = False
    is_configured: bool = False
    has_env_key: bool = False
    has_org_key: bool = False
    api_key_masked: str | None = None
    custom_base_url: str | None = None
    preferred_model_key: str | None = None
    fallback_priority: int = 100
    timeout_seconds: float = 20.0
    max_retries: int = 2
    rate_limit_rpm: int = 60
    is_enabled: bool = True
    last_tested_at: datetime | None = None
    last_test_status: str | None = None
    last_test_message: str | None = None
    models: list[AiModelResponseDTO] = Field(default_factory=list)


class AiProviderConfigUpsertRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str | None = Field(default=None, max_length=512)
    clear_api_key: bool = False
    custom_base_url: str | None = Field(default=None, max_length=500)
    preferred_model_key: str | None = Field(default=None, max_length=120)
    fallback_priority: int = Field(default=100, ge=1, le=1000)
    timeout_seconds: float = Field(default=20.0, ge=2.0, le=120.0)
    max_retries: int = Field(default=2, ge=0, le=5)
    rate_limit_rpm: int = Field(default=60, ge=1, le=6000)
    is_enabled: bool = True


class AiProviderHealthTestResponseDTO(BaseModel):
    provider_key: str
    healthy: bool
    status: str
    sanitized_message: str
    latency_ms: int | None = None
    tested_at: datetime


class AiAdminProviderUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool | None = None
    default_priority: int | None = Field(default=None, ge=1, le=1000)
    default_timeout_seconds: float | None = Field(default=None, ge=2.0, le=120.0)
    default_rate_limit_rpm: int | None = Field(default=None, ge=1, le=60000)
    platform_api_key: str | None = Field(default=None, max_length=512)
    clear_platform_api_key: bool = False
    api_base_url: str | None = Field(default=None, max_length=500)
    metadata_json: dict[str, Any] | None = None


class AiAdminModelUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool | None = None
    is_default_for_modality: bool | None = None


class AiBrandVoiceCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=120)
    voice_preset: str = Field(default="PROFESSIONAL", max_length=40)
    is_default: bool = False
    preferred_language: str = Field(default="en", min_length=2, max_length=16)
    target_audience: str | None = Field(default=None, max_length=1000)
    communication_style: str | None = Field(default=None, max_length=1000)
    brand_guidelines_override: str | None = Field(default=None, max_length=2000)
    approved_terminology: list[str] = Field(default_factory=list, max_length=50)
    restricted_terminology: list[str] = Field(default_factory=list, max_length=50)
    preferred_ctas: list[str] = Field(default_factory=list, max_length=25)
    approved_claims: list[str] = Field(default_factory=list, max_length=30)
    custom_instructions: str | None = Field(default=None, max_length=2000)


class AiBrandVoiceUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=120)
    voice_preset: str | None = Field(default=None, max_length=40)
    is_default: bool | None = None
    preferred_language: str | None = Field(default=None, min_length=2, max_length=16)
    target_audience: str | None = Field(default=None, max_length=1000)
    communication_style: str | None = Field(default=None, max_length=1000)
    brand_guidelines_override: str | None = Field(default=None, max_length=2000)
    approved_terminology: list[str] | None = Field(default=None, max_length=50)
    restricted_terminology: list[str] | None = Field(default=None, max_length=50)
    preferred_ctas: list[str] | None = Field(default=None, max_length=25)
    approved_claims: list[str] | None = Field(default=None, max_length=30)
    custom_instructions: str | None = Field(default=None, max_length=2000)


class AiBrandVoiceResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    name: str
    voice_preset: str
    is_default: bool
    preferred_language: str
    target_audience: str | None = None
    communication_style: str | None = None
    brand_guidelines_override: str | None = None
    approved_terminology_json: list[str] = Field(default_factory=list)
    restricted_terminology_json: list[str] = Field(default_factory=list)
    preferred_ctas_json: list[str] = Field(default_factory=list)
    approved_claims_json: list[str] = Field(default_factory=list)
    custom_instructions: str | None = None
    created_at: datetime
    updated_at: datetime


class AiPromptCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=1000)
    system_instructions: str | None = Field(default=None, max_length=4000)
    user_instructions: str = Field(min_length=5, max_length=4000)
    variables: list[str] = Field(default_factory=list, max_length=25)
    output_format: str = Field(default="TEXT", max_length=32)
    model_config_json: dict[str, Any] = Field(default_factory=dict)
    is_default_override: bool = False


class AiPromptUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=160)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=1000)
    system_instructions: str | None = Field(default=None, max_length=4000)
    user_instructions: str | None = Field(default=None, min_length=5, max_length=4000)
    variables: list[str] | None = Field(default=None, max_length=25)
    output_format: str | None = Field(default=None, max_length=32)
    model_config_json: dict[str, Any] | None = None
    is_enabled: bool | None = None
    change_notes: str | None = Field(default=None, max_length=500)


class AiPromptVersionResponseDTO(BaseModel):
    id: uuid.UUID
    prompt_template_id: uuid.UUID
    version_number: int
    has_confidential_system_instructions: bool
    user_instructions: str
    model_config_json: dict[str, Any] = Field(default_factory=dict)
    output_format: str
    change_notes: str | None = None
    created_at: datetime


class AiPromptSummaryResponseDTO(BaseModel):
    id: uuid.UUID
    is_system_builtin: bool
    confidential_system_prompt_hidden: bool = True
    organization_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    name: str
    slug: str
    category: str
    description: str | None = None
    user_instructions: str
    variables: list[str] = Field(default_factory=list)
    output_format: str
    active_version_number: int = 1
    is_enabled: bool = True
    is_default_override: bool = False
    model_config_json: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime | None = None


class AiPromptRollbackRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_number: int = Field(ge=1)
    change_notes: str | None = Field(default=None, max_length=500)


class AiPromptTestRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    variables: dict[str, Any] = Field(default_factory=dict)
    brand_voice_profile_id: uuid.UUID | None = None
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)


class AiContentFolderCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID | None = None
    parent_folder_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)


class AiContentFolderUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    parent_folder_id: uuid.UUID | None = None


class AiContentFolderResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    parent_folder_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class AiGenerateCopyRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    folder_id: uuid.UUID | None = None
    prompt_template_id: uuid.UUID | None = None
    brand_voice_profile_id: uuid.UUID | None = None
    content_type: str = Field(default="SOCIAL_POST", max_length=48)
    category: str = Field(default="SOCIAL_POST", max_length=64)
    platform: str = Field(default="instagram", max_length=64)
    target_platforms: list[str] = Field(default_factory=list, max_length=8)
    topic: str = Field(min_length=3, max_length=6000)
    additional_instructions: str | None = Field(default=None, max_length=2000)
    tone_override: str | None = Field(default=None, max_length=64)
    language: str = Field(default="en", min_length=2, max_length=16)
    target_audience_override: str | None = Field(default=None, max_length=500)
    call_to_action: str | None = Field(default=None, max_length=200)
    seo_keywords: list[str] = Field(default_factory=list, max_length=20)
    variables: dict[str, Any] = Field(default_factory=dict)
    num_variants: int = Field(default=1, ge=1, le=3)
    duration_seconds: int | None = Field(default=None, ge=10, le=300)
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)
    async_mode: bool = False
    save_to_library: bool = True
    tags: list[str] = Field(default_factory=list, max_length=15)


class AiContentRefineRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=2, max_length=48)
    target_language: str | None = Field(default=None, max_length=16)
    target_tone: str | None = Field(default=None, max_length=64)
    target_platform: str | None = Field(default=None, max_length=64)
    custom_instructions: str | None = Field(default=None, max_length=2000)
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)


class AiContentUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=300)
    headline: str | None = Field(default=None, max_length=500)
    body_text: str | None = Field(default=None, min_length=1, max_length=30000)
    call_to_action: str | None = Field(default=None, max_length=300)
    hashtags: list[str] | None = Field(default=None, max_length=30)
    seo_keywords: list[str] | None = Field(default=None, max_length=25)
    seo_meta_title: str | None = Field(default=None, max_length=200)
    seo_meta_description: str | None = Field(default=None, max_length=500)
    folder_id: uuid.UUID | None = None
    clear_folder: bool = False
    tags: list[str] | None = Field(default=None, max_length=20)
    is_favorite: bool | None = None
    status: str | None = Field(default=None, max_length=32)


class AiContentRestoreRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_number: int = Field(ge=1)


class AiContentVersionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    content_id: uuid.UUID
    version_number: int
    edit_action: str
    title: str
    headline: str | None = None
    body_text: str
    call_to_action: str | None = None
    hashtags_json: list[str] = Field(default_factory=list)
    seo_keywords_json: list[str] = Field(default_factory=list)
    structured_payload_json: dict[str, Any] = Field(default_factory=dict)
    claims_requiring_verification_json: list[str] = Field(default_factory=list)
    provider_key: str | None = None
    model_key: str | None = None
    change_summary: str | None = None
    created_at: datetime


class AiGeneratedContentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    folder_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None
    prompt_template_id: uuid.UUID | None = None
    brand_voice_profile_id: uuid.UUID | None = None
    title: str
    content_type: str
    category: str
    platform: str
    status: str
    language: str
    tone: str | None = None
    body_text: str
    headline: str | None = None
    call_to_action: str | None = None
    hashtags_json: list[str] = Field(default_factory=list)
    seo_keywords_json: list[str] = Field(default_factory=list)
    seo_meta_title: str | None = None
    seo_meta_description: str | None = None
    structured_payload_json: dict[str, Any] = Field(default_factory=dict)
    claims_requiring_verification_json: list[str] = Field(default_factory=list)
    guardrail_warnings_json: list[str] = Field(default_factory=list)
    tags_json: list[str] = Field(default_factory=list)
    is_favorite: bool
    current_version_number: int
    provider_key: str
    model_key: str
    is_sandbox_generated: bool
    human_review_required: bool
    approval_status: str = "NONE"
    active_approval_instance_id: uuid.UUID | None = None
    approved_version_number: int | None = None
    created_at: datetime
    updated_at: datetime


class AiContentJobResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    job_type: str
    status: str
    provider_key: str | None = None
    model_key: str | None = None
    fallback_trail_json: list[dict[str, Any]] = Field(default_factory=list)
    result_content_id: uuid.UUID | None = None
    result_media_id: uuid.UUID | None = None
    celery_task_id: str | None = None
    error_code: str | None = None
    sanitized_error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class AiGenerateCopyResultDTO(BaseModel):
    job: AiContentJobResponseDTO
    items: list[AiGeneratedContentResponseDTO] = Field(default_factory=list)
    total_tokens: int = 0
    estimated_cost_usd: str | None = None
    cost_configured: bool = False


class AiImagePromptEnhanceRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    idea: str = Field(min_length=3, max_length=2000)
    style_preset: str | None = Field(default="editorial_photography", max_length=64)
    format_preset: str = Field(default="SQUARE_SOCIAL", max_length=64)
    brand_voice_profile_id: uuid.UUID | None = None


class AiImageGenerateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    content_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=255)
    prompt: str = Field(min_length=5, max_length=2500)
    negative_prompt: str | None = Field(default=None, max_length=1000)
    format_preset: str = Field(default="SQUARE_SOCIAL", max_length=64)
    aspect_ratio: str | None = Field(default=None, max_length=20)
    style_preset: str | None = Field(default="photorealistic", max_length=64)
    category: str = Field(default="CREATIVE", max_length=64)
    num_variations: int = Field(default=1, ge=1, le=3)
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)
    enhance_with_brand_context: bool = True
    save_to_brand_assets: bool = False
    tags: list[str] = Field(default_factory=list, max_length=15)


class AiGeneratedMediaResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None
    content_id: uuid.UUID | None = None
    brand_asset_id: uuid.UUID | None = None
    media_type: str
    title: str
    category: str
    format_preset: str
    aspect_ratio: str
    width: int
    height: int
    mime_type: str
    file_size_bytes: int
    storage_key: str
    presigned_url: str | None = None
    original_prompt: str
    enhanced_prompt: str | None = None
    style_preset: str | None = None
    tags_json: list[str] = Field(default_factory=list)
    provider_key: str
    model_key: str
    is_sandbox_generated: bool
    c2pa_provenance_json: dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: datetime


class AiVideoGenerateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=255)
    prompt: str = Field(min_length=5, max_length=2500)
    source_image_url: str | None = Field(default=None, max_length=1000)
    aspect_ratio: str = Field(default="16:9", max_length=20)
    duration_seconds: int = Field(default=5, ge=2, le=30)
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)


class AiUsageRecordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None
    provider_key: str
    model_key: str
    operation_type: str
    modality: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    image_count: int
    video_seconds: int
    estimated_cost_usd: str | None = None
    cost_configured: bool
    status: str
    is_sandbox: bool
    created_at: datetime


class AiQuotaStatusDTO(BaseModel):
    feature_key: str
    is_allowed: bool
    is_unlimited: bool
    allowance: int | None = None
    consumed: int
    reserved: int
    remaining: int | None = None


class AiUsageSummaryResponseDTO(BaseModel):
    organization_id: uuid.UUID
    window_days: int
    total_requests: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    image_count: int
    video_seconds: int
    verified_cost_usd: str | None = None
    cost_configured_requests: int
    cost_unconfigured_requests: int
    by_provider: list[dict[str, Any]] = Field(default_factory=list)
    by_operation: list[dict[str, Any]] = Field(default_factory=list)
    quotas: list[AiQuotaStatusDTO] = Field(default_factory=list)
    recent_records: list[AiUsageRecordResponseDTO] = Field(default_factory=list)


class AiAuditLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    severity: str
    details_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
