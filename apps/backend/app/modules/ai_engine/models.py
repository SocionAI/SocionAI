"""
SQLAlchemy 2.0 Declarative Models for AI Content Generation & Creative Studio (Prompt 27).
Separates platform AI catalogs (providers, models, capabilities, system default templates) from
11 tenant-scoped tables enforcing organization_id + PostgreSQL ENABLE/FORCE ROW LEVEL SECURITY,
B-tree FK indexes, composite (organization_id, created_at DESC) indexes, AES-256-GCM encrypted
provider credentials, immutable content version history, and FinOps token/media accounting.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

# ── Enumerations ──────────────────────────────────────────────────────────────


class AiModality(str, enum.Enum):
    TEXT = "TEXT"
    JSON = "JSON"
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    EMBEDDING = "EMBEDDING"


class AiProviderHealthStatus(str, enum.Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNCONFIGURED = "UNCONFIGURED"
    UNAVAILABLE = "UNAVAILABLE"


class AiPromptCategory(str, enum.Enum):
    SOCIAL_CAPTION = "SOCIAL_CAPTION"
    SOCIAL_POST = "SOCIAL_POST"
    BLOG_ARTICLE = "BLOG_ARTICLE"
    SEO_CONTENT = "SEO_CONTENT"
    GBP_POST = "GBP_POST"
    ADVERTISING_COPY = "ADVERTISING_COPY"
    PRODUCT_DESCRIPTION = "PRODUCT_DESCRIPTION"
    SERVICE_DESCRIPTION = "SERVICE_DESCRIPTION"
    PROMOTIONAL_CAMPAIGN = "PROMOTIONAL_CAMPAIGN"
    WHATSAPP_DRAFT = "WHATSAPP_DRAFT"
    VIDEO_SCRIPT = "VIDEO_SCRIPT"
    VIDEO_STORYBOARD = "VIDEO_STORYBOARD"
    IMAGE_PROMPT = "IMAGE_PROMPT"
    HASHTAG_SUGGESTIONS = "HASHTAG_SUGGESTIONS"
    CALL_TO_ACTION = "CALL_TO_ACTION"


class AiBrandVoicePreset(str, enum.Enum):
    PROFESSIONAL = "PROFESSIONAL"
    FRIENDLY = "FRIENDLY"
    CONVERSATIONAL = "CONVERSATIONAL"
    PREMIUM = "PREMIUM"
    LUXURY = "LUXURY"
    EDUCATIONAL = "EDUCATIONAL"
    PROMOTIONAL = "PROMOTIONAL"
    INFORMATIVE = "INFORMATIVE"
    HUMOROUS = "HUMOROUS"
    INSPIRATIONAL = "INSPIRATIONAL"
    FORMAL = "FORMAL"
    CUSTOM = "CUSTOM"


class AiContentType(str, enum.Enum):
    SOCIAL_POST = "SOCIAL_POST"
    SOCIAL_CAPTION = "SOCIAL_CAPTION"
    BLOG_ARTICLE = "BLOG_ARTICLE"
    SEO_COPY = "SEO_COPY"
    ADVERTISING_COPY = "ADVERTISING_COPY"
    PRODUCT_DESCRIPTION = "PRODUCT_DESCRIPTION"
    SERVICE_DESCRIPTION = "SERVICE_DESCRIPTION"
    WHATSAPP_DRAFT = "WHATSAPP_DRAFT"
    VIDEO_SCRIPT = "VIDEO_SCRIPT"
    VIDEO_STORYBOARD = "VIDEO_STORYBOARD"
    IMAGE_PROMPT = "IMAGE_PROMPT"


class AiJobStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    UNAVAILABLE = "UNAVAILABLE"
    CANCELLED = "CANCELLED"


class AiEditAction(str, enum.Enum):
    INITIAL = "INITIAL"
    MANUAL_EDIT = "MANUAL_EDIT"
    REGENERATE = "REGENERATE"
    REWRITE = "REWRITE"
    IMPROVE_GRAMMAR = "IMPROVE_GRAMMAR"
    SHORTEN = "SHORTEN"
    EXPAND = "EXPAND"
    CHANGE_TONE = "CHANGE_TONE"
    SIMPLIFY = "SIMPLIFY"
    MAKE_PROFESSIONAL = "MAKE_PROFESSIONAL"
    MAKE_CONVERSATIONAL = "MAKE_CONVERSATIONAL"
    TRANSLATE = "TRANSLATE"
    ALTERNATIVE = "ALTERNATIVE"
    ADD_HASHTAGS = "ADD_HASHTAGS"
    IMPROVE_SEO = "IMPROVE_SEO"
    STRONGER_HEADLINES = "STRONGER_HEADLINES"
    IMPROVE_CTA = "IMPROVE_CTA"
    ADAPT_PLATFORM = "ADAPT_PLATFORM"
    RESTORE = "RESTORE"


class AiImageFormatPreset(str, enum.Enum):
    SQUARE_SOCIAL = "SQUARE_SOCIAL"
    PORTRAIT_SOCIAL = "PORTRAIT_SOCIAL"
    LANDSCAPE_SOCIAL = "LANDSCAPE_SOCIAL"
    STORY_REEL_COVER = "STORY_REEL_COVER"
    YOUTUBE_THUMBNAIL = "YOUTUBE_THUMBNAIL"
    PROMOTIONAL_BANNER = "PROMOTIONAL_BANNER"


# ── Global / Platform AI Catalog Registry ─────────────────────────────────────


class AiProvider(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Global catalog of supported AI vendor gateways & capability flags."""

    __tablename__ = "ai_providers"

    provider_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    vendor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    adapter_class: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    api_base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    auth_header_name: Mapped[str] = mapped_column(String(80), nullable=False)
    requires_api_key: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_text: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_structured_json: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_image: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_video: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_embeddings: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    health_status: Mapped[str] = mapped_column(
        String(32), default=AiProviderHealthStatus.UNCONFIGURED.value, nullable=False
    )
    last_health_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    default_timeout_seconds: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    default_priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    default_rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    platform_api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    platform_api_key_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    platform_key_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AiModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Registered AI models with context limits, image formats, and nullable verified pricing."""

    __tablename__ = "ai_models"
    __table_args__ = (
        UniqueConstraint("provider_key", "model_key", name="uq_ai_model_provider_key"),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    modality: Mapped[str] = mapped_column(String(32), nullable=False)
    max_context_tokens: Mapped[int] = mapped_column(Integer, default=32000, nullable=False)
    max_output_tokens: Mapped[int] = mapped_column(Integer, default=4096, nullable=False)
    supported_aspect_ratios: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supported_resolutions: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supports_streaming: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_json_schema: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    input_cost_per_1m_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    output_cost_per_1m_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    unit_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    pricing_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pricing_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_default_for_modality: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AiModelCapability(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Granular capability registry per registered AI model."""

    __tablename__ = "ai_model_capabilities"
    __table_args__ = (
        UniqueConstraint("model_id", "capability_key", name="uq_ai_model_capability"),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_models.id", ondelete="CASCADE"), nullable=False, index=True
    )
    capability_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    is_supported: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    constraints_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)


class AiSystemPromptTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Built-in platform prompt catalog (system instructions kept confidential)."""

    __tablename__ = "ai_system_prompt_templates"

    template_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    system_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    user_prompt_template: Mapped[str] = mapped_column(Text, nullable=False)
    variables_schema_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    output_format: Mapped[str] = mapped_column(String(32), default="TEXT", nullable=False)
    default_temperature: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)
    default_max_tokens: Mapped[int] = mapped_column(Integer, default=1200, nullable=False)
    recommended_model_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# ── Tenant-Scoped RLS-Forced AI Studio Entities (11 Tables) ───────────────────


class AiProviderConfiguration(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Per-organization encrypted AI provider credentials, timeout & fallback preferences."""

    __tablename__ = "ai_provider_configurations"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider_key", name="uq_ai_provider_cfg_org_key"),
        Index("ix_ai_prov_cfg_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    api_key_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    api_key_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    key_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    custom_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    preferred_model_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fallback_priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_test_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    configured_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AiPromptTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tenant-specific reusable & version-controlled AI prompt templates."""

    __tablename__ = "ai_prompt_templates"
    __table_args__ = (
        UniqueConstraint("organization_id", "slug", name="uq_ai_prompt_org_slug"),
        Index("ix_ai_prompt_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    variables_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    output_format: Mapped[str] = mapped_column(String(32), default="TEXT", nullable=False)
    active_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class AiPromptTemplateVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable version snapshots for tenant prompt templates."""

    __tablename__ = "ai_prompt_template_versions"
    __table_args__ = (
        UniqueConstraint("prompt_template_id", "version_number", name="uq_ai_prompt_ver_num"),
        Index("ix_ai_prompt_ver_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prompt_template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_prompt_templates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    system_instructions_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    model_config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_format: Mapped[str] = mapped_column(String(32), default="TEXT", nullable=False)
    change_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class AiBrandVoiceProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Brand voice presets, terminology guardrails, approved claims, and CTAs per business."""

    __tablename__ = "ai_brand_voice_profiles"
    __table_args__ = (Index("ix_ai_voice_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    voice_preset: Mapped[str] = mapped_column(
        String(40), default=AiBrandVoicePreset.PROFESSIONAL.value, nullable=False
    )
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    target_audience: Mapped[str | None] = mapped_column(Text, nullable=True)
    communication_style: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_guidelines_override: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_terminology_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    restricted_terminology_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    preferred_ctas_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    approved_claims_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    custom_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class AiContentFolder(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Hierarchical folders for organizing saved Creative Studio drafts & creative assets."""

    __tablename__ = "ai_content_folders"
    __table_args__ = (
        Index("ix_ai_folder_org_created", "organization_id", desc("created_at")),
        Index("ix_ai_folder_org_parent", "organization_id", "parent_folder_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    parent_folder_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_content_folders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class AiContentJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Execution lifecycle, fallback trail, and quota reservation linkage for AI tasks."""

    __tablename__ = "ai_content_jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_ai_job_org_idemp"),
        Index("ix_ai_job_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default=AiJobStatus.PENDING.value, nullable=False, index=True
    )
    provider_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fallback_trail_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    request_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    result_content_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    result_media_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("usage_reservations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AiGeneratedContent(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Centralized Content Library draft item (never auto-published; requires human review)."""

    __tablename__ = "ai_generated_contents"
    __table_args__ = (Index("ix_ai_content_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    folder_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_content_folders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_content_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    prompt_template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_prompt_templates.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_voice_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_brand_voice_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(64), default="general", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    tone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    headline: Mapped[str | None] = mapped_column(String(500), nullable=True)
    call_to_action: Mapped[str | None] = mapped_column(String(300), nullable=True)
    hashtags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    seo_keywords_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    seo_meta_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_meta_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    structured_payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    claims_requiring_verification_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    guardrail_warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False)
    is_sandbox_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    human_review_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approval_status: Mapped[str] = mapped_column(
        String(32), default="NONE", nullable=False, index=True
    )
    active_approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_ai_contents_active_approval_instance",
        ),
        nullable=True,
        index=True,
    )
    approved_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AiContentVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit & rollback version history for AiGeneratedContent."""

    __tablename__ = "ai_content_versions"
    __table_args__ = (
        UniqueConstraint("content_id", "version_number", name="uq_ai_content_ver_num"),
        Index("ix_ai_content_ver_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_generated_contents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    edit_action: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    headline: Mapped[str | None] = mapped_column(String(500), nullable=True)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    call_to_action: Mapped[str | None] = mapped_column(String(300), nullable=True)
    hashtags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    seo_keywords_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    structured_payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    claims_requiring_verification_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    provider_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class AiGeneratedMediaAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """S3/MinIO-backed AI creative images & video assets (never raw binaries in Postgres)."""

    __tablename__ = "ai_generated_media_assets"
    __table_args__ = (Index("ix_ai_media_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_content_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    content_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_generated_contents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_brand_assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    media_type: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="CREATIVE", nullable=False)
    format_preset: Mapped[str] = mapped_column(String(64), nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(20), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    original_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    enhanced_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    style_preset: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False)
    is_sandbox_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    c2pa_provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    generation_metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="READY", nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class AiUsageRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """FinOps ledger of token, image, video, and optional verified-cost consumption."""

    __tablename__ = "ai_usage_records"
    __table_args__ = (Index("ix_ai_usage_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_content_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("usage_reservations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    modality: Mapped[str] = mapped_column(String(24), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    video_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    cost_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SETTLED", nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AiAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log for AI provider configs, prompt updates, moderation flags & actions."""

    __tablename__ = "ai_audit_logs"
    __table_args__ = (Index("ix_ai_audit_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class AiKnowledgeBase(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tenant-scoped RAG knowledge base container."""

    __tablename__ = "ai_knowledge_bases"
    __table_args__ = (
        Index("ix_ai_kb_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    embedding_model: Mapped[str] = mapped_column(
        String(120), default="socionai-tfidf-v1", nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class AiDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Uploaded or pasted knowledge document indexed into RAG chunks."""

    __tablename__ = "ai_documents"
    __table_args__ = (
        Index("ix_ai_docs_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    knowledge_base_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_knowledge_bases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    source_type: Mapped[str] = mapped_column(String(48), default="TEXT", nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="INDEXED", nullable=False)


class AiDocumentChunk(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Chunked document segment with vector representation for similarity search."""

    __tablename__ = "ai_document_chunks"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    knowledge_base_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_knowledge_bases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_json: Mapped[list[float]] = mapped_column(JSON, default=list, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AiMarketplaceItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Global catalog of prebuilt AI agents, assistants, and prompt packs."""

    __tablename__ = "ai_marketplace_items"

    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    default_model: Mapped[str] = mapped_column(
        String(120), default="gemini-2.5-flash", nullable=False
    )
    icon_name: Mapped[str] = mapped_column(String(64), default="Sparkles", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AiMarketplaceInstallation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tenant installation record for an AI Marketplace item."""

    __tablename__ = "ai_marketplace_installations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_marketplace_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    installed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="INSTALLED", nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
