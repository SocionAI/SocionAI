"""
Pydantic v2 Request & Response DTOs for Prompt 37:
Advanced AI Creative Studio, Brand Asset Management, Visual Design Editor & Templates.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# ── Admin / Studio Settings ───────────────────────────────────────────────────


class CreativeStudioSettingsDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    max_upload_size_mb: int
    allowed_mime_types_json: list[str]
    allowed_template_categories_json: list[str]
    require_approval_for_creatives: bool
    require_approval_for_brand_assets: bool
    asset_retention_days: int
    ai_image_generation_enabled: bool
    ai_image_editing_enabled: bool
    default_export_quality: int
    virus_scan_mode: str
    custom_rules_json: dict[str, Any]
    updated_at: datetime


class CreativeStudioSettingsUpdateDTO(BaseModel):
    max_upload_size_mb: int | None = Field(default=None, ge=1, le=200)
    allowed_mime_types_json: list[str] | None = None
    allowed_template_categories_json: list[str] | None = None
    require_approval_for_creatives: bool | None = None
    require_approval_for_brand_assets: bool | None = None
    asset_retention_days: int | None = Field(default=None, ge=30, le=3650)
    ai_image_generation_enabled: bool | None = None
    ai_image_editing_enabled: bool | None = None
    default_export_quality: int | None = Field(default=None, ge=10, le=100)
    custom_rules_json: dict[str, Any] | None = None


# ── Brand Guidelines & Profiles ───────────────────────────────────────────────


class BrandGuidelineCreateDTO(BaseModel):
    business_id: uuid.UUID
    brand_name: str = Field(min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    is_default: bool = False
    brand_voice_profile_id: uuid.UUID | None = None
    logo_variants_json: dict[str, Any] = Field(default_factory=dict)
    color_palette_json: dict[str, Any] = Field(default_factory=dict)
    typography_json: dict[str, Any] = Field(default_factory=dict)
    brand_voice: str | None = Field(default=None, max_length=120)
    tone_of_communication: str | None = Field(default=None, max_length=200)
    visual_style: str | None = Field(default=None, max_length=160)
    image_preferences_json: dict[str, Any] = Field(default_factory=dict)
    logo_placement_rules_json: dict[str, Any] = Field(default_factory=dict)
    spacing_guidance_json: dict[str, Any] = Field(default_factory=dict)
    background_preferences_json: dict[str, Any] = Field(default_factory=dict)
    approved_messaging_json: list[str] = Field(default_factory=list)
    brand_restrictions_json: list[str] = Field(default_factory=list)


class BrandGuidelineUpdateDTO(BaseModel):
    brand_name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    is_default: bool | None = None
    brand_voice_profile_id: uuid.UUID | None = None
    logo_variants_json: dict[str, Any] | None = None
    color_palette_json: dict[str, Any] | None = None
    typography_json: dict[str, Any] | None = None
    brand_voice: str | None = Field(default=None, max_length=120)
    tone_of_communication: str | None = Field(default=None, max_length=200)
    visual_style: str | None = Field(default=None, max_length=160)
    image_preferences_json: dict[str, Any] | None = None
    logo_placement_rules_json: dict[str, Any] | None = None
    spacing_guidance_json: dict[str, Any] | None = None
    background_preferences_json: dict[str, Any] | None = None
    approved_messaging_json: list[str] | None = None
    brand_restrictions_json: list[str] | None = None


class BrandGuidelineResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    business_brand_profile_id: uuid.UUID | None = None
    brand_voice_profile_id: uuid.UUID | None = None
    brand_name: str
    description: str | None = None
    is_default: bool
    logo_variants_json: dict[str, Any]
    color_palette_json: dict[str, Any]
    typography_json: dict[str, Any]
    brand_voice: str | None = None
    tone_of_communication: str | None = None
    visual_style: str | None = None
    image_preferences_json: dict[str, Any]
    logo_placement_rules_json: dict[str, Any]
    spacing_guidance_json: dict[str, Any]
    background_preferences_json: dict[str, Any]
    approved_messaging_json: list[str]
    brand_restrictions_json: list[str]
    created_at: datetime
    updated_at: datetime


# ── Brand Assets & Collections ────────────────────────────────────────────────


class BrandAssetCollectionCreateDTO(BaseModel):
    business_id: uuid.UUID
    brand_guideline_id: uuid.UUID | None = None
    parent_collection_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=500)


class BrandAssetCollectionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    brand_guideline_id: uuid.UUID | None = None
    parent_collection_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class BrandAssetUploadBase64RequestDTO(BaseModel):
    business_id: uuid.UUID
    brand_guideline_id: uuid.UUID | None = None
    collection_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str = Field(default="OTHER", max_length=48)
    filename: str = Field(min_length=1, max_length=255)
    declared_mime_type: str | None = Field(default=None, max_length=128)
    content_base64: str = Field(min_length=4)
    tags: list[str] = Field(default_factory=list)


class BrandAssetUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=48)
    collection_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    tags: list[str] | None = None


class BrandAssetReplaceBase64RequestDTO(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    declared_mime_type: str | None = Field(default=None, max_length=128)
    content_base64: str = Field(min_length=4)
    change_notes: str | None = Field(default=None, max_length=500)


class BrandAssetVersionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    brand_asset_id: uuid.UUID
    version_number: int
    file_type: str
    mime_type: str
    width: int | None = None
    height: int | None = None
    file_size_bytes: int
    sha256_checksum: str | None = None
    change_notes: str | None = None
    uploaded_by_user_id: uuid.UUID | None = None
    created_at: datetime


class BrandAssetResponseDTO(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    brand_guideline_id: uuid.UUID | None = None
    collection_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    category: str
    file_type: str
    mime_type: str
    width: int | None = None
    height: int | None = None
    file_size_bytes: int
    sha256_checksum: str | None = None
    signed_preview_url: str | None = None
    signed_thumbnail_url: str | None = None
    tags_json: list[str]
    current_version_number: int
    approval_status: str
    active_approval_instance_id: uuid.UUID | None = None
    approved_version_number: int | None = None
    virus_scan_status: str
    usage_count: int
    is_archived: bool
    archived_at: datetime | None = None
    uploaded_by_user_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


# ── Design Templates ──────────────────────────────────────────────────────────


class DesignTemplateCreateDTO(BaseModel):
    business_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    category: str = Field(default="SOCIAL_POST", max_length=48)
    target_platform: str = Field(default="instagram", max_length=48)
    format_preset: str = Field(default="INSTAGRAM_POST_SQUARE", max_length=64)
    width: int = Field(default=1080, ge=64, le=8192)
    height: int = Field(default=1080, ge=64, le=8192)
    aspect_ratio: str = Field(default="1:1", max_length=24)
    tags: list[str] = Field(default_factory=list)
    design_json: dict[str, Any] = Field(default_factory=dict)


class DesignTemplateUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=48)
    target_platform: str | None = Field(default=None, max_length=48)
    tags: list[str] | None = None
    is_favorite: bool | None = None
    design_json: dict[str, Any] | None = None
    change_notes: str | None = Field(default=None, max_length=500)


class DesignTemplateResponseDTO(BaseModel):
    id: uuid.UUID
    is_system: bool
    organization_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    category: str
    target_platform: str
    format_preset: str
    width: int
    height: int
    aspect_ratio: str
    tags_json: list[str]
    design_json: dict[str, Any]
    is_favorite: bool = False
    current_version_number: int = 1
    approval_status: str = "APPROVED"
    created_at: datetime
    updated_at: datetime


class DesignTemplateVersionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_id: uuid.UUID
    version_number: int
    design_json: dict[str, Any]
    change_notes: str | None = None
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime


# ── Creative Projects & Visual Design Documents ───────────────────────────────


class CreativeProjectCreateDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    objective: str | None = Field(default=None, max_length=120)
    tags: list[str] = Field(default_factory=list)


class CreativeProjectUpdateDTO(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    objective: str | None = Field(default=None, max_length=120)
    status: str | None = Field(default=None, max_length=32)
    campaign_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    tags: list[str] | None = None


class CreativeProjectResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    name: str
    description: str | None = None
    objective: str | None = None
    status: str
    tags_json: list[str]
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class CreativeDocumentCreateDTO(BaseModel):
    business_id: uuid.UUID
    project_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    system_template_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=240)
    category: str = Field(default="SOCIAL_MEDIA_CREATIVE", max_length=48)
    target_platform: str = Field(default="instagram", max_length=48)
    format_preset: str = Field(default="INSTAGRAM_POST_SQUARE", max_length=64)
    width: int = Field(default=1080, ge=64, le=8192)
    height: int = Field(default=1080, ge=64, le=8192)
    aspect_ratio: str = Field(default="1:1", max_length=24)
    canvas_json: dict[str, Any] | None = None
    tags: list[str] = Field(default_factory=list)


class CreativeDocumentUpdateDTO(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    category: str | None = Field(default=None, max_length=48)
    target_platform: str | None = Field(default=None, max_length=48)
    width: int | None = Field(default=None, ge=64, le=8192)
    height: int | None = Field(default=None, ge=64, le=8192)
    canvas_json: dict[str, Any] | None = None
    tags: list[str] | None = None
    needs_manual_review: bool | None = None
    change_summary: str | None = Field(default=None, max_length=500)


class CreativeDocumentVersionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    creative_document_id: uuid.UUID
    version_number: int
    width: int
    height: int
    canvas_json: dict[str, Any]
    change_summary: str | None = None
    created_by_user_id: uuid.UUID | None = None
    created_at: datetime


class CreativeDocumentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    project_id: uuid.UUID | None = None
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    system_template_id: uuid.UUID | None = None
    parent_document_id: uuid.UUID | None = None
    ai_content_id: uuid.UUID | None = None
    ai_media_asset_id: uuid.UUID | None = None
    title: str
    category: str
    target_platform: str
    format_preset: str
    width: int
    height: int
    aspect_ratio: str
    canvas_json: dict[str, Any]
    tags_json: list[str]
    needs_manual_review: bool
    adaptation_warnings_json: list[str]
    status: str
    approval_status: str
    active_approval_instance_id: uuid.UUID | None = None
    approved_version_number: int | None = None
    current_version_number: int
    created_at: datetime
    updated_at: datetime


class CreativeAdaptTargetItemDTO(BaseModel):
    format_preset: str = Field(min_length=1, max_length=64)
    target_platform: str = Field(min_length=1, max_length=48)
    width: int | None = Field(default=None, ge=64, le=8192)
    height: int | None = Field(default=None, ge=64, le=8192)
    title: str | None = Field(default=None, max_length=240)


class CreativeDocumentAdaptRequestDTO(BaseModel):
    targets: list[CreativeAdaptTargetItemDTO] = Field(min_length=1, max_length=12)


# ── AI Creative Generation Wizard & Image Ops ─────────────────────────────────


class CreativeWizardGenerateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    brand_guideline_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    creative_category: str = Field(default="SOCIAL_MEDIA_CREATIVE", max_length=48)
    target_platform: str = Field(default="instagram", max_length=48)
    purpose: str = Field(default="Awareness", max_length=120)
    brief: str = Field(min_length=3, max_length=2500)
    design_style: str = Field(default="editorial_photography", max_length=64)
    format_preset: str = Field(default="INSTAGRAM_POST_SQUARE", max_length=64)
    custom_width: int | None = Field(default=None, ge=64, le=8192)
    custom_height: int | None = Field(default=None, ge=64, le=8192)
    selected_brand_asset_ids: list[uuid.UUID] = Field(default_factory=list)
    headline_override: str | None = Field(default=None, max_length=240)
    body_override: str | None = Field(default=None, max_length=1000)
    cta_override: str | None = Field(default=None, max_length=120)
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)
    generate_ai_background_image: bool = True
    save_to_media_library: bool = True
    title: str | None = Field(default=None, max_length=240)


class AiImageEditOperationRequestDTO(BaseModel):
    business_id: uuid.UUID
    operation: str = Field(min_length=2, max_length=40)
    source_media_asset_id: uuid.UUID | None = None
    source_brand_asset_id: uuid.UUID | None = None
    source_image_base64: str | None = None
    mask_base64: str | None = None
    prompt: str | None = Field(default=None, max_length=2000)
    negative_prompt: str | None = Field(default=None, max_length=1000)
    aspect_ratio: str = Field(default="1:1", max_length=24)
    target_width: int = Field(default=1024, ge=64, le=4096)
    target_height: int = Field(default=1024, ge=64, le=4096)
    expand_left: int = Field(default=0, ge=0, le=512)
    expand_right: int = Field(default=0, ge=0, le=512)
    expand_up: int = Field(default=0, ge=0, le=512)
    expand_down: int = Field(default=0, ge=0, le=512)
    provider_key: str | None = Field(default=None, max_length=64)
    model_key: str | None = Field(default=None, max_length=120)
    save_to_brand_assets: bool = False


class AiCreativeRecommendationsRequestDTO(BaseModel):
    business_id: uuid.UUID
    brand_guideline_id: uuid.UUID | None = None
    target_platform: str = Field(default="instagram", max_length=48)
    creative_category: str = Field(default="SOCIAL_MEDIA_CREATIVE", max_length=48)
    brief: str = Field(min_length=3, max_length=2500)
    current_headline: str | None = Field(default=None, max_length=240)
    current_cta: str | None = Field(default=None, max_length=120)
    provider_key: str | None = Field(default=None, max_length=64)


class AiCreativeRecommendationsResponseDTO(BaseModel):
    improved_brief: str
    visual_concepts: list[str]
    headlines: list[str]
    ctas: list[str]
    color_recommendations: list[dict[str, Any]]
    improved_image_prompt: str
    platform_recommendations: list[str]
    quality_checks: list[str]
    explanation: str
    provider_key: str
    model_key: str
    is_sandbox: bool


# ── Exports, Campaign & Calendar Links, Analytics ─────────────────────────────


class CreativeExportRequestDTO(BaseModel):
    export_format: str = Field(default="PNG", max_length=16)
    width: int | None = Field(default=None, ge=64, le=8192)
    height: int | None = Field(default=None, ge=64, le=8192)
    preserve_aspect_ratio: bool = True
    transparent_background: bool = False
    quality: int = Field(default=90, ge=10, le=100)
    client_rendered_base64: str | None = None
    stage_for_publishing: bool = False


class CreativeExportResponseDTO(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    creative_document_id: uuid.UUID
    document_version_number: int
    export_format: str
    width: int
    height: int
    transparent_background: bool
    quality: int
    file_size_bytes: int
    sha256_checksum: str | None = None
    status: str
    publishing_media_asset_id: uuid.UUID | None = None
    signed_download_url: str | None = None
    created_at: datetime


class CreativeAttachCampaignRequestDTO(BaseModel):
    campaign_id: uuid.UUID
    variant_label: str | None = Field(default=None, max_length=80)
    creative_export_id: uuid.UUID | None = None


class CreativeScheduleLinkRequestDTO(BaseModel):
    content_schedule_id: uuid.UUID
    creative_export_id: uuid.UUID | None = None


class CreativeUsageRecordDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    brand_asset_id: uuid.UUID | None = None
    creative_document_id: uuid.UUID | None = None
    creative_export_id: uuid.UUID | None = None
    usage_target_type: str
    usage_target_id: uuid.UUID
    usage_label: str | None = None
    platform: str | None = None
    created_at: datetime
