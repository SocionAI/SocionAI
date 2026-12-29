"""
Business Domain Models: Businesses, Locations, Operating Hours, Catalogue, Brand Profiles & Verification.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    pass


class BusinessStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    ARCHIVED = "ARCHIVED"


class BranchType(str, enum.Enum):
    HEADQUARTERS = "HEADQUARTERS"
    RETAIL_BRANCH = "RETAIL_BRANCH"
    WAREHOUSE = "WAREHOUSE"
    SERVICE_CENTER = "SERVICE_CENTER"
    POPUP = "POPUP"
    VIRTUAL = "VIRTUAL"


class LocationStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    ARCHIVED = "ARCHIVED"


class CatalogueItemType(str, enum.Enum):
    PRODUCT = "PRODUCT"
    SERVICE = "SERVICE"


class AvailabilityStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    IN_STOCK = "IN_STOCK"
    OUT_OF_STOCK = "OUT_OF_STOCK"


class AssetType(str, enum.Enum):
    LOGO = "LOGO"
    ICON = "ICON"
    BANNER = "BANNER"
    IMAGE = "IMAGE"
    PALETTE = "PALETTE"


class BusinessRole(str, enum.Enum):
    BUSINESS_OWNER = "BUSINESS_OWNER"
    BUSINESS_ADMIN = "BUSINESS_ADMIN"
    BUSINESS_MANAGER = "BUSINESS_MANAGER"
    BRANCH_MANAGER = "BRANCH_MANAGER"
    MARKETING_MANAGER = "MARKETING_MANAGER"
    CONTENT_CREATOR = "CONTENT_CREATOR"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


class VerificationStatus(str, enum.Enum):
    NOT_SUBMITTED = "NOT_SUBMITTED"
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class IntegrationPlatform(str, enum.Enum):
    GOOGLE_BUSINESS_PROFILE = "GOOGLE_BUSINESS_PROFILE"
    FACEBOOK_PAGE = "FACEBOOK_PAGE"
    INSTAGRAM_BUSINESS = "INSTAGRAM_BUSINESS"
    LINKEDIN_PAGE = "LINKEDIN_PAGE"
    X_PROFILE = "X_PROFILE"
    YOUTUBE_CHANNEL = "YOUTUBE_CHANNEL"
    PINTEREST_BOARD = "PINTEREST_BOARD"
    WHATSAPP_BUSINESS = "WHATSAPP_BUSINESS"


class ConnectionStatus(str, enum.Enum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTED = "CONNECTED"
    NEEDS_REAUTH = "NEEDS_REAUTH"


class SyncStatus(str, enum.Enum):
    IDLE = "IDLE"
    SYNCING = "SYNCING"
    ERROR = "ERROR"


# ── Business Taxonomy ─────────────────────────────────────────────────────────


class BusinessCategory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Hierarchical business category classification."""

    __tablename__ = "business_categories"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    parent: Mapped[BusinessCategory | None] = relationship(
        "BusinessCategory", remote_side="BusinessCategory.id", backref="subcategories"
    )


class BusinessIndustry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Industry classification for business sector segmentation."""

    __tablename__ = "business_industries"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# ── Business Core Profile ─────────────────────────────────────────────────────


class Business(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Core Business profile entity representing an organization's brand or commercial unit."""

    __tablename__ = "businesses"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Basic Info
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    legal_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    slug: Mapped[str] = mapped_column(String(220), index=True, nullable=False)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    industry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_industries.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    secondary_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # Business Identity & Registration
    business_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    business_size: Mapped[str | None] = mapped_column(String(50), nullable=True)
    year_established: Mapped[int | None] = mapped_column(Integer, nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tax_identifier: Mapped[str | None] = mapped_column(String(100), nullable=True)
    brand_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    brand_tagline: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Marketing Metadata
    short_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    long_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_audience: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_voice: Mapped[str | None] = mapped_column(String(100), nullable=True)
    content_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    primary_keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    secondary_keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    marketing_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    # Localization & Settings
    country: Mapped[str] = mapped_column(String(2), default="US", nullable=False)
    default_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    date_format: Mapped[str] = mapped_column(String(20), default="YYYY-MM-DD", nullable=False)
    status: Mapped[BusinessStatus] = mapped_column(
        String(20), default=BusinessStatus.ACTIVE, nullable=False, index=True
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        String(20), default=VerificationStatus.NOT_SUBMITTED, nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    category: Mapped[BusinessCategory | None] = relationship("BusinessCategory")
    industry: Mapped[BusinessIndustry | None] = relationship("BusinessIndustry")
    locations: Mapped[list[BusinessLocation]] = relationship(
        "BusinessLocation", back_populates="business", cascade="all, delete-orphan"
    )
    brand_profile: Mapped[BusinessBrandProfile | None] = relationship(
        "BusinessBrandProfile",
        back_populates="business",
        uselist=False,
        cascade="all, delete-orphan",
    )
    brand_assets: Mapped[list[BusinessBrandAsset]] = relationship(
        "BusinessBrandAsset", back_populates="business", cascade="all, delete-orphan"
    )
    product_categories: Mapped[list[BusinessProductCategory]] = relationship(
        "BusinessProductCategory", back_populates="business", cascade="all, delete-orphan"
    )
    products: Mapped[list[BusinessProductService]] = relationship(
        "BusinessProductService", back_populates="business", cascade="all, delete-orphan"
    )
    members: Mapped[list[BusinessMemberAssignment]] = relationship(
        "BusinessMemberAssignment", back_populates="business", cascade="all, delete-orphan"
    )
    verification_requests: Mapped[list[BusinessVerificationRequest]] = relationship(
        "BusinessVerificationRequest", back_populates="business", cascade="all, delete-orphan"
    )
    integrations: Mapped[list[BusinessIntegrationPlaceholder]] = relationship(
        "BusinessIntegrationPlaceholder", back_populates="business", cascade="all, delete-orphan"
    )


# ── Multi-Location & Operating Hours ──────────────────────────────────────────


class BusinessLocation(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Physical branch or service location belonging to a business."""

    __tablename__ = "business_locations"
    __table_args__ = (
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_location_lat_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_location_lon_range",
        ),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    branch_type: Mapped[BranchType] = mapped_column(
        String(30), default=BranchType.RETAIL_BRANCH, nullable=False
    )
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # International Geographic & Address Model
    country: Mapped[str] = mapped_column(String(2), default="US", nullable=False)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    landmark: Mapped[str | None] = mapped_column(String(200), nullable=True)

    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    google_maps_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)

    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[LocationStatus] = mapped_column(
        String(20), default=LocationStatus.ACTIVE, nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    business: Mapped[Business] = relationship("Business", back_populates="locations")
    operating_hours: Mapped[list[BusinessOperatingHours]] = relationship(
        "BusinessOperatingHours", back_populates="location", cascade="all, delete-orphan"
    )
    special_hours: Mapped[list[BusinessSpecialHours]] = relationship(
        "BusinessSpecialHours", back_populates="location", cascade="all, delete-orphan"
    )
    product_overrides: Mapped[list[BranchProductOverride]] = relationship(
        "BranchProductOverride", back_populates="location", cascade="all, delete-orphan"
    )
    members: Mapped[list[BusinessMemberAssignment]] = relationship(
        "BusinessMemberAssignment", back_populates="location", cascade="all, delete-orphan"
    )
    integrations: Mapped[list[BusinessIntegrationPlaceholder]] = relationship(
        "BusinessIntegrationPlaceholder", back_populates="location", cascade="all, delete-orphan"
    )


class BusinessOperatingHours(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Weekly recurring operating hours per branch, supporting split shifts and 24h days."""

    __tablename__ = "business_operating_hours"
    __table_args__ = (
        CheckConstraint("day_of_week >= 0 AND day_of_week <= 6", name="ck_operating_day_of_week"),
    )

    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Monday .. 6=Sunday
    period_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    open_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    close_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_24_hours: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    location: Mapped[BusinessLocation] = relationship(
        "BusinessLocation", back_populates="operating_hours"
    )


class BusinessSpecialHours(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Specific calendar date holiday closures or custom operating hours."""

    __tablename__ = "business_special_hours"

    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    specific_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    holiday_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    open_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    close_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    location: Mapped[BusinessLocation] = relationship(
        "BusinessLocation", back_populates="special_hours"
    )


# ── Products and Services Catalogue ───────────────────────────────────────────


class BusinessProductCategory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Category grouping for products and services catalogue items."""

    __tablename__ = "business_product_categories"

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    business: Mapped[Business] = relationship("Business", back_populates="product_categories")
    products: Mapped[list[BusinessProductService]] = relationship(
        "BusinessProductService", back_populates="category"
    )


class BusinessProductService(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Item in business product and service catalogue."""

    __tablename__ = "business_product_services"

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_product_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    item_type: Mapped[CatalogueItemType] = mapped_column(
        String(20), default=CatalogueItemType.PRODUCT, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    sku_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    availability_status: Mapped[AvailabilityStatus] = mapped_column(
        String(20), default=AvailabilityStatus.AVAILABLE, nullable=False
    )
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    business: Mapped[Business] = relationship("Business", back_populates="products")
    category: Mapped[BusinessProductCategory | None] = relationship(
        "BusinessProductCategory", back_populates="products"
    )
    overrides: Mapped[list[BranchProductOverride]] = relationship(
        "BranchProductOverride", back_populates="product", cascade="all, delete-orphan"
    )


class BranchProductOverride(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Branch-level overrides for product/service pricing and availability."""

    __tablename__ = "branch_product_overrides"
    __table_args__ = (
        UniqueConstraint("location_id", "product_id", name="uq_location_product_override"),
    )

    location_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_product_services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    price_override: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    is_available_override: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    location: Mapped[BusinessLocation] = relationship(
        "BusinessLocation", back_populates="product_overrides"
    )
    product: Mapped[BusinessProductService] = relationship(
        "BusinessProductService", back_populates="overrides"
    )


# ── Brand Assets and Brand Profile ────────────────────────────────────────────


class BusinessBrandProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Business customer brand styling & guidelines (strictly separate from platform SocionAI brand)."""

    __tablename__ = "business_brand_profiles"

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    logo_light_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    logo_dark_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    primary_color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    secondary_color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    accent_color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    font_family_primary: Mapped[str | None] = mapped_column(String(100), nullable=True)
    font_family_secondary: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tagline: Mapped[str | None] = mapped_column(String(500), nullable=True)
    brand_voice_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_guidelines: Mapped[str | None] = mapped_column(Text, nullable=True)
    visual_style: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ai_generation_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    business: Mapped[Business] = relationship("Business", back_populates="brand_profile")


class BusinessBrandAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Media assets (logos, icons, banners) associated with the business brand."""

    __tablename__ = "business_brand_assets"

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_type: Mapped[AssetType] = mapped_column(
        String(20), default=AssetType.IMAGE, nullable=False
    )
    asset_name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_format: Mapped[str | None] = mapped_column(String(50), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    business: Mapped[Business] = relationship("Business", back_populates="brand_assets")


# ── Business-Team Access & Scoped RBAC ────────────────────────────────────────


class BusinessMemberAssignment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Scoped membership mapping a user to a specific business and optionally a branch."""

    __tablename__ = "business_member_assignments"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "location_id", "user_id", name="uq_business_location_user_role"
        ),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[BusinessRole] = mapped_column(
        String(30), default=BusinessRole.VIEWER, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    business: Mapped[Business] = relationship("Business", back_populates="members")
    location: Mapped[BusinessLocation | None] = relationship(
        "BusinessLocation", back_populates="members"
    )


# ── Business Verification Lifecycle ───────────────────────────────────────────


class BusinessVerificationRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Internal verification requests for business authentication and profile validation."""

    __tablename__ = "business_verification_requests"

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[VerificationStatus] = mapped_column(
        String(30), default=VerificationStatus.PENDING, nullable=False, index=True
    )
    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    documents: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    submitted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    business: Mapped[Business] = relationship("Business", back_populates="verification_requests")


class BusinessVerificationHistory(Base, UUIDPrimaryKeyMixin):
    """Audit log tracking all business verification state transitions."""

    __tablename__ = "business_verification_history"

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[str] = mapped_column(String(30), nullable=False)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


# ── External Platform Integration Placeholders ────────────────────────────────


class BusinessIntegrationPlaceholder(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Readiness metadata placeholders for future external social and search platform connections."""

    __tablename__ = "business_integration_placeholders"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "location_id", "platform", name="uq_business_location_platform"
        ),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    platform: Mapped[IntegrationPlatform] = mapped_column(String(50), nullable=False)
    account_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    connection_status: Mapped[ConnectionStatus] = mapped_column(
        String(30), default=ConnectionStatus.DISCONNECTED, nullable=False
    )
    sync_status: Mapped[SyncStatus] = mapped_column(
        String(30), default=SyncStatus.IDLE, nullable=False
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    business: Mapped[Business] = relationship("Business", back_populates="integrations")
    location: Mapped[BusinessLocation | None] = relationship(
        "BusinessLocation", back_populates="integrations"
    )


# ── Business Audit Trail ──────────────────────────────────────────────────────


class BusinessAuditLog(Base, UUIDPrimaryKeyMixin):
    """Immutable audit log recording business, branch, catalogue, brand, and verification events."""

    __tablename__ = "business_audit_logs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
