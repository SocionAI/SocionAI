"""
SQLAlchemy 2.0 Declarative Models for Prompt 37:
Advanced AI Creative Studio, Brand Asset Management & Enterprise Design Templates.

Includes 1 global system design template catalog (`creative_system_templates`) and
11 tenant-scoped tables enforcing `organization_id` + PostgreSQL ENABLE/FORCE ROW LEVEL SECURITY,
B-tree FK indexes, and composite `(organization_id, created_at DESC)` indexes.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class BrandAssetCategory(str, enum.Enum):
    PRIMARY_LOGO = "PRIMARY_LOGO"
    SECONDARY_LOGO = "SECONDARY_LOGO"
    LIGHT_LOGO = "LIGHT_LOGO"
    DARK_LOGO = "DARK_LOGO"
    BRAND_ICON = "BRAND_ICON"
    BRAND_ILLUSTRATION = "BRAND_ILLUSTRATION"
    PRODUCT_IMAGE = "PRODUCT_IMAGE"
    SERVICE_IMAGE = "SERVICE_IMAGE"
    BACKGROUND_IMAGE = "BACKGROUND_IMAGE"
    FONT = "FONT"
    BRAND_PATTERN = "BRAND_PATTERN"
    MARKETING_BANNER = "MARKETING_BANNER"
    APPROVED_TEMPLATE = "APPROVED_TEMPLATE"
    OTHER = "OTHER"


class DesignTemplateCategory(str, enum.Enum):
    SOCIAL_POST = "SOCIAL_POST"
    STORY = "STORY"
    REELS_COVER = "REELS_COVER"
    YOUTUBE_THUMBNAIL = "YOUTUBE_THUMBNAIL"
    LINKEDIN_GRAPHIC = "LINKEDIN_GRAPHIC"
    PROMOTIONAL_BANNER = "PROMOTIONAL_BANNER"
    PRODUCT_AD = "PRODUCT_AD"
    EVENT_ANNOUNCEMENT = "EVENT_ANNOUNCEMENT"
    FESTIVAL_CREATIVE = "FESTIVAL_CREATIVE"
    OFFER_DISCOUNT = "OFFER_DISCOUNT"
    BUSINESS_ANNOUNCEMENT = "BUSINESS_ANNOUNCEMENT"
    WEBSITE_BANNER = "WEBSITE_BANNER"
    EMAIL_GRAPHIC = "EMAIL_GRAPHIC"


class CreativeCategory(str, enum.Enum):
    SOCIAL_MEDIA_CREATIVE = "SOCIAL_MEDIA_CREATIVE"
    MARKETING_BANNER = "MARKETING_BANNER"
    ADVERTISEMENT = "ADVERTISEMENT"
    PROMOTIONAL_GRAPHIC = "PROMOTIONAL_GRAPHIC"
    BUSINESS_ANNOUNCEMENT = "BUSINESS_ANNOUNCEMENT"
    EVENT_CREATIVE = "EVENT_CREATIVE"
    PRODUCT_PROMOTION = "PRODUCT_PROMOTION"
    EMAIL_BANNER = "EMAIL_BANNER"
    WEBSITE_BANNER = "WEBSITE_BANNER"
    CUSTOM = "CUSTOM"


class CreativeDocumentStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ARCHIVED = "ARCHIVED"


class CreativeExportFormat(str, enum.Enum):
    PNG = "PNG"
    JPEG = "JPEG"
    WEBP = "WEBP"
    SVG = "SVG"
    PDF = "PDF"


class CreativeApprovalStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


# ── Global Platform System Design Templates ───────────────────────────────────


class CreativeSystemTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Built-in platform design templates (never contains tenant-private data)."""

    __tablename__ = "creative_system_templates"

    template_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    target_platform: Mapped[str] = mapped_column(
        String(48), default="instagram", nullable=False, index=True
    )
    format_preset: Mapped[str] = mapped_column(String(64), default="SQUARE_SOCIAL", nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1080, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=1080, nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(24), default="1:1", nullable=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    design_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


# ── Tenant-Scoped RLS-Forced Entities (12 Tables) ─────────────────────────────


class CreativeStudioSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-organization admin & studio configuration (quotas, upload bounds, retention, approval rules)."""

    __tablename__ = "creative_studio_settings"
    __table_args__ = (
        UniqueConstraint("organization_id", name="uq_creative_settings_org"),
        Index("ix_creative_settings_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    max_upload_size_mb: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    allowed_mime_types_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    allowed_template_categories_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    require_approval_for_creatives: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    require_approval_for_brand_assets: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    asset_retention_days: Mapped[int] = mapped_column(Integer, default=730, nullable=False)
    ai_image_generation_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_image_editing_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_export_quality: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    virus_scan_mode: Mapped[str] = mapped_column(
        String(32), default="DISABLED_UNCONFIGURED", nullable=False
    )
    custom_rules_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeBrandGuideline(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Reusable customer brand guideline kits (multi-brand & agency-client safe; never SocionAI chrome)."""

    __tablename__ = "creative_brand_guidelines"
    __table_args__ = (
        Index("ix_creative_brand_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_brand_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("business_brand_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    brand_voice_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_brand_voice_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    brand_name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    logo_variants_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    color_palette_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    typography_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    brand_voice: Mapped[str | None] = mapped_column(String(120), nullable=True)
    tone_of_communication: Mapped[str | None] = mapped_column(String(200), nullable=True)
    visual_style: Mapped[str | None] = mapped_column(String(160), nullable=True)
    image_preferences_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    logo_placement_rules_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    spacing_guidance_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    background_preferences_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    approved_messaging_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    brand_restrictions_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class BrandAssetCollection(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Folders / collections for organizing centralized brand assets."""

    __tablename__ = "brand_asset_collections"
    __table_args__ = (Index("ix_brand_coll_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    brand_guideline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_brand_guidelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_collection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("brand_asset_collections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeBrandAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Centralized private S3-backed Brand Asset Library with version history & usage tracking."""

    __tablename__ = "creative_brand_assets"
    __table_args__ = (
        Index("ix_cbrand_asset_org_created", "organization_id", desc("created_at")),
        Index("ix_cbrand_asset_org_sha", "organization_id", "sha256_checksum"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    brand_guideline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_brand_guidelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    collection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("brand_asset_collections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    legacy_business_brand_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_brand_assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(
        String(48), default=BrandAssetCategory.OTHER.value, nullable=False, index=True
    )
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    thumbnail_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    optimized_variants_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default=CreativeApprovalStatus.DRAFT.value, nullable=False, index=True
    )
    active_approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_cbrand_asset_active_approval",
        ),
        nullable=True,
        index=True,
    )
    approved_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    virus_scan_status: Mapped[str] = mapped_column(
        String(32), default="SCAN_SKIPPED_UNCONFIGURED", nullable=False
    )
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeBrandAssetVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable version snapshot created on brand asset upload or replacement."""

    __tablename__ = "creative_brand_asset_versions"
    __table_args__ = (
        UniqueConstraint("brand_asset_id", "version_number", name="uq_cbrand_asset_ver"),
        Index("ix_cbrand_asset_ver_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    brand_asset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("creative_brand_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    thumbnail_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    change_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeDesignTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tenant-isolated reusable visual design templates with version history & approval."""

    __tablename__ = "creative_design_templates"
    __table_args__ = (Index("ix_cdesign_tpl_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_guideline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_brand_guidelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_system_template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_system_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_design_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(
        String(48), default=DesignTemplateCategory.SOCIAL_POST.value, nullable=False, index=True
    )
    target_platform: Mapped[str] = mapped_column(
        String(48), default="instagram", nullable=False, index=True
    )
    format_preset: Mapped[str] = mapped_column(String(64), default="SQUARE_SOCIAL", nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1080, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=1080, nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(24), default="1:1", nullable=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    design_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    thumbnail_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default=CreativeApprovalStatus.DRAFT.value, nullable=False, index=True
    )
    active_approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_cdesign_tpl_active_approval",
        ),
        nullable=True,
        index=True,
    )
    approved_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeDesignTemplateVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable version snapshots for tenant design templates."""

    __tablename__ = "creative_design_template_versions"
    __table_args__ = (
        UniqueConstraint("template_id", "version_number", name="uq_cdesign_tpl_ver"),
        Index("ix_cdesign_tpl_ver_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("creative_design_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    design_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    change_notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeProject(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Creative workspace project grouping multi-platform documents & campaign assets."""

    __tablename__ = "creative_projects"
    __table_args__ = (Index("ix_cproject_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_guideline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_brand_guidelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    objective: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False, index=True)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Structured, versioned visual creative document edited in the Visual Design Editor."""

    __tablename__ = "creative_documents"
    __table_args__ = (Index("ix_cdoc_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("business_locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_guideline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_brand_guidelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_design_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    system_template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("creative_system_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_content_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_generated_contents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ai_media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("ai_generated_media_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    category: Mapped[str] = mapped_column(
        String(48), default=CreativeCategory.SOCIAL_MEDIA_CREATIVE.value, nullable=False, index=True
    )
    target_platform: Mapped[str] = mapped_column(
        String(48), default="instagram", nullable=False, index=True
    )
    format_preset: Mapped[str] = mapped_column(String(64), default="SQUARE_SOCIAL", nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1080, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=1080, nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(24), default="1:1", nullable=False)
    canvas_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    preview_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    needs_manual_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    adaptation_warnings_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=CreativeDocumentStatus.DRAFT.value, nullable=False, index=True
    )
    approval_status: Mapped[str] = mapped_column(
        String(32), default=CreativeApprovalStatus.DRAFT.value, nullable=False, index=True
    )
    active_approval_instance_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "approval_instances.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_cdoc_active_approval",
        ),
        nullable=True,
        index=True,
    )
    approved_version_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeDocumentVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable version history for visual creative documents."""

    __tablename__ = "creative_document_versions"
    __table_args__ = (
        UniqueConstraint("creative_document_id", "version_number", name="uq_cdoc_ver"),
        Index("ix_cdoc_ver_org_created", "organization_id", desc("created_at")),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    creative_document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("creative_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    canvas_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeExport(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Rendered & validated creative export records stored securely in S3."""

    __tablename__ = "creative_exports"
    __table_args__ = (Index("ix_cexport_org_created", "organization_id", desc("created_at")),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    creative_document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("creative_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    transparent_background: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quality: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="READY", nullable=False)
    publishing_media_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("publishing_media_assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    exported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeAssetUsage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Cross-module usage ledger linking brand assets & creatives to campaigns, schedules, and docs."""

    __tablename__ = "creative_asset_usages"
    __table_args__ = (
        Index("ix_cusage_org_created", "organization_id", desc("created_at")),
        Index("ix_cusage_target", "organization_id", "usage_target_type", "usage_target_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    brand_asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_brand_assets.id", ondelete="CASCADE"), nullable=True, index=True
    )
    creative_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_documents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    creative_export_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("creative_exports.id", ondelete="SET NULL"), nullable=True, index=True
    )
    usage_target_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    usage_target_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    usage_label: Mapped[str | None] = mapped_column(String(240), nullable=True)
    platform: Mapped[str | None] = mapped_column(String(48), nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )


class CreativeAuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit log for Creative Studio, brand assets, templates, and exports."""

    __tablename__ = "creative_audit_logs"
    __table_args__ = (Index("ix_caudit_org_created", "organization_id", desc("created_at")),)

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
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
