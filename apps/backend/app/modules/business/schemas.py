"""
Pydantic v2 DTOs & Validation Contracts for Business, Locations, Hours, Catalogue & Brand.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.modules.business.models import (
    AssetType,
    AvailabilityStatus,
    BranchType,
    BusinessRole,
    BusinessStatus,
    CatalogueItemType,
    ConnectionStatus,
    IntegrationPlatform,
    LocationStatus,
    SyncStatus,
    VerificationStatus,
)

# ── Taxonomy DTOs ─────────────────────────────────────────────────────────────


class CategoryCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    slug: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    parent_id: uuid.UUID | None = None
    is_active: bool = True
    display_order: int = Field(default=0, ge=0)


class CategoryResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None = None
    parent_id: uuid.UUID | None = None
    is_active: bool
    display_order: int
    created_at: datetime | None = None


class CategoryUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    parent_id: uuid.UUID | None = None
    is_active: bool | None = None
    display_order: int | None = Field(default=None, ge=0)


class IndustryCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True


class IndustryUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None


class IndustryResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    description: str | None = None
    is_active: bool
    created_at: datetime | None = None


# ── Business Core Profile DTOs ────────────────────────────────────────────────


class BusinessCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: uuid.UUID
    name: str = Field(min_length=2, max_length=200)
    legal_name: str | None = Field(default=None, max_length=255)
    category_id: uuid.UUID | None = None
    industry_id: uuid.UUID | None = None
    website: str | None = Field(default=None, max_length=500)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    secondary_phone: str | None = Field(default=None, max_length=50)
    logo_url: str | None = Field(default=None, max_length=1000)
    cover_image_url: str | None = Field(default=None, max_length=1000)

    # Identity
    business_type: str | None = Field(default=None, max_length=100)
    business_size: str | None = Field(default=None, max_length=50)
    year_established: int | None = Field(default=None, ge=1800, le=2100)
    registration_number: str | None = Field(default=None, max_length=100)
    tax_identifier: str | None = Field(default=None, max_length=100)
    brand_name: str | None = Field(default=None, max_length=200)
    brand_tagline: str | None = Field(default=None, max_length=500)

    # Marketing
    short_description: str | None = Field(default=None, max_length=500)
    long_description: str | None = None
    target_audience: str | None = None
    brand_voice: str | None = Field(default=None, max_length=100)
    content_language: str = Field(default="en", min_length=2, max_length=10)
    primary_keywords: list[str] = Field(default_factory=list)
    secondary_keywords: list[str] = Field(default_factory=list)
    marketing_preferences: dict[str, Any] = Field(default_factory=dict)

    # Settings
    country: str = Field(default="US", min_length=2, max_length=2)
    default_language: str = Field(default="en", min_length=2, max_length=10)
    timezone: str = Field(default="UTC", min_length=1, max_length=50)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    date_format: str = Field(default="YYYY-MM-DD", max_length=20)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except Exception as exc:
            raise ValueError(
                f"'{v}' is not a valid IANA timezone (e.g. 'America/New_York', 'Asia/Kolkata', 'UTC')."
            ) from exc
        return v


class BusinessUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    legal_name: str | None = Field(default=None, max_length=255)
    category_id: uuid.UUID | None = None
    industry_id: uuid.UUID | None = None
    website: str | None = Field(default=None, max_length=500)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    secondary_phone: str | None = Field(default=None, max_length=50)
    logo_url: str | None = Field(default=None, max_length=1000)
    cover_image_url: str | None = Field(default=None, max_length=1000)

    business_type: str | None = Field(default=None, max_length=100)
    business_size: str | None = Field(default=None, max_length=50)
    year_established: int | None = Field(default=None, ge=1800, le=2100)
    registration_number: str | None = Field(default=None, max_length=100)
    tax_identifier: str | None = Field(default=None, max_length=100)
    brand_name: str | None = Field(default=None, max_length=200)
    brand_tagline: str | None = Field(default=None, max_length=500)

    short_description: str | None = Field(default=None, max_length=500)
    long_description: str | None = None
    target_audience: str | None = None
    brand_voice: str | None = Field(default=None, max_length=100)
    content_language: str | None = Field(default=None, min_length=2, max_length=10)
    primary_keywords: list[str] | None = None
    secondary_keywords: list[str] | None = None
    marketing_preferences: dict[str, Any] | None = None

    country: str | None = Field(default=None, min_length=2, max_length=2)
    default_language: str | None = Field(default=None, min_length=2, max_length=10)
    timezone: str | None = Field(default=None, min_length=1, max_length=50)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    date_format: str | None = Field(default=None, max_length=20)
    status: BusinessStatus | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str | None) -> str | None:
        if v is not None:
            try:
                ZoneInfo(v)
            except Exception as exc:
                raise ValueError(f"'{v}' is not a valid IANA timezone.") from exc
        return v


class BusinessResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    legal_name: str | None = None
    slug: str
    category_id: uuid.UUID | None = None
    industry_id: uuid.UUID | None = None
    website: str | None = None
    email: str | None = None
    phone: str | None = None
    secondary_phone: str | None = None
    logo_url: str | None = None
    cover_image_url: str | None = None
    business_type: str | None = None
    business_size: str | None = None
    year_established: int | None = None
    registration_number: str | None = None
    tax_identifier: str | None = None
    brand_name: str | None = None
    brand_tagline: str | None = None
    short_description: str | None = None
    long_description: str | None = None
    target_audience: str | None = None
    brand_voice: str | None = None
    content_language: str
    primary_keywords: list[str]
    secondary_keywords: list[str]
    marketing_preferences: dict[str, Any]
    country: str
    default_language: str
    timezone: str
    currency: str
    date_format: str
    status: BusinessStatus
    verification_status: VerificationStatus
    created_by: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ── Location & Branch DTOs ────────────────────────────────────────────────────


class LocationCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    branch_type: BranchType = BranchType.RETAIL_BRANCH
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    website: str | None = Field(default=None, max_length=500)

    # Address
    country: str = Field(default="US", min_length=2, max_length=2)
    state: str | None = Field(default=None, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    postal_code: str | None = Field(default=None, max_length=30)
    address_line1: str = Field(min_length=3, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=200)

    latitude: Decimal | None = None
    longitude: Decimal | None = None
    google_maps_url: str | None = Field(default=None, max_length=1000)
    timezone: str = Field(default="UTC", min_length=1, max_length=50)
    is_primary: bool = False

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and (v < Decimal("-90.0") or v > Decimal("90.0")):
            raise ValueError("Latitude must be between -90.0 and 90.0 degrees.")
        return v

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and (v < Decimal("-180.0") or v > Decimal("180.0")):
            raise ValueError("Longitude must be between -180.0 and 180.0 degrees.")
        return v

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except Exception as exc:
            raise ValueError(f"'{v}' is not a valid IANA timezone.") from exc
        return v


class LocationUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    branch_type: BranchType | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    website: str | None = Field(default=None, max_length=500)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    state: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    postal_code: str | None = Field(default=None, max_length=30)
    address_line1: str | None = Field(default=None, min_length=3, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=200)
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    google_maps_url: str | None = Field(default=None, max_length=1000)
    timezone: str | None = Field(default=None, min_length=1, max_length=50)
    is_primary: bool | None = None
    status: LocationStatus | None = None

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and (v < Decimal("-90.0") or v > Decimal("90.0")):
            raise ValueError("Latitude must be between -90.0 and 90.0 degrees.")
        return v

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and (v < Decimal("-180.0") or v > Decimal("180.0")):
            raise ValueError("Longitude must be between -180.0 and 180.0 degrees.")
        return v

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str | None) -> str | None:
        if v is not None:
            try:
                ZoneInfo(v)
            except Exception as exc:
                raise ValueError(f"'{v}' is not a valid IANA timezone.") from exc
        return v


class LocationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    code: str | None = None
    branch_type: BranchType
    email: str | None = None
    phone: str | None = None
    website: str | None = None
    country: str
    state: str | None = None
    city: str
    postal_code: str | None = None
    address_line1: str
    address_line2: str | None = None
    landmark: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    google_maps_url: str | None = None
    timezone: str
    is_primary: bool
    status: LocationStatus
    created_by: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ── Operating Hours & Special Hours DTOs ──────────────────────────────────────


class OperatingHoursPeriodDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day_of_week: int = Field(ge=0, le=6)  # 0=Monday .. 6=Sunday
    period_index: int = Field(default=0, ge=0)
    open_time: time | None = None
    close_time: time | None = None
    is_closed: bool = False
    is_24_hours: bool = False

    @model_validator(mode="after")
    def validate_schedule_period(self) -> OperatingHoursPeriodDTO:
        if self.is_closed and self.is_24_hours:
            raise ValueError("A period cannot simultaneously be closed and 24-hour.")
        if not self.is_closed and not self.is_24_hours:
            if self.open_time is None or self.close_time is None:
                raise ValueError(
                    "open_time and close_time are required unless is_closed or is_24_hours is True."
                )
            if self.open_time == self.close_time:
                raise ValueError("open_time and close_time cannot be identical.")
        return self


class OperatingHoursBatchUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    periods: list[OperatingHoursPeriodDTO]


class OperatingHoursResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    location_id: uuid.UUID
    day_of_week: int
    period_index: int
    open_time: time | None = None
    close_time: time | None = None
    is_closed: bool
    is_24_hours: bool


class SpecialHoursCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    specific_date: date
    holiday_name: str | None = Field(default=None, max_length=100)
    is_closed: bool = False
    open_time: time | None = None
    close_time: time | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def validate_special_hours(self) -> SpecialHoursCreateDTO:
        if not self.is_closed and (self.open_time is None or self.close_time is None):
            raise ValueError("open_time and close_time are required when special hours are open.")
        return self


class SpecialHoursResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    location_id: uuid.UUID
    specific_date: date
    holiday_name: str | None = None
    is_closed: bool
    open_time: time | None = None
    close_time: time | None = None
    notes: str | None = None


class LocationOperatingStatusDTO(BaseModel):
    location_id: uuid.UUID
    timezone: str
    local_datetime: str
    day_of_week: int
    is_open_now: bool
    source: str
    holiday_name: str | None = None
    active_periods: list[dict[str, str | None]] = Field(default_factory=list)


# ── Products and Services Catalogue DTOs ──────────────────────────────────────


class ProductCategoryCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    display_order: int = Field(default=0, ge=0)
    is_active: bool = True


class ProductCategoryResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    description: str | None = None
    display_order: int
    is_active: bool
    created_at: datetime | None = None


class ProductCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID | None = None
    item_type: CatalogueItemType = CatalogueItemType.PRODUCT
    name: str = Field(min_length=2, max_length=200)
    sku_code: str | None = Field(default=None, max_length=100)
    description: str | None = None
    price: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    currency: str = Field(default="USD", min_length=3, max_length=3)
    image_url: str | None = Field(default=None, max_length=1000)
    availability_status: AvailabilityStatus = AvailabilityStatus.AVAILABLE
    display_order: int = Field(default=0, ge=0)
    is_active: bool = True


class ProductUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID | None = None
    item_type: CatalogueItemType | None = None
    name: str | None = Field(default=None, min_length=2, max_length=200)
    sku_code: str | None = Field(default=None, max_length=100)
    description: str | None = None
    price: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    image_url: str | None = Field(default=None, max_length=1000)
    availability_status: AvailabilityStatus | None = None
    display_order: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class ProductResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    category_id: uuid.UUID | None = None
    item_type: CatalogueItemType
    name: str
    sku_code: str | None = None
    description: str | None = None
    price: Decimal | None = None
    currency: str
    image_url: str | None = None
    availability_status: AvailabilityStatus
    display_order: int
    is_active: bool
    created_at: datetime | None = None


class BranchProductOverrideDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_override: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    is_available_override: bool | None = None


class BranchProductOverrideResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    location_id: uuid.UUID
    product_id: uuid.UUID
    price_override: Decimal | None = None
    is_available_override: bool | None = None


# ── Brand Profile and Brand Assets DTOs ───────────────────────────────────────


class BrandProfileUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    logo_light_url: str | None = Field(default=None, max_length=1000)
    logo_dark_url: str | None = Field(default=None, max_length=1000)
    cover_image_url: str | None = Field(default=None, max_length=1000)
    primary_color: str | None = Field(default=None, max_length=30)
    secondary_color: str | None = Field(default=None, max_length=30)
    accent_color: str | None = Field(default=None, max_length=30)
    font_family_primary: str | None = Field(default=None, max_length=100)
    font_family_secondary: str | None = Field(default=None, max_length=100)
    tagline: str | None = Field(default=None, max_length=500)
    brand_voice_description: str | None = None
    content_guidelines: str | None = None
    visual_style: str | None = Field(default=None, max_length=100)
    ai_generation_preferences: dict[str, Any] | None = None


class BrandProfileResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    logo_light_url: str | None = None
    logo_dark_url: str | None = None
    cover_image_url: str | None = None
    primary_color: str | None = None
    secondary_color: str | None = None
    accent_color: str | None = None
    font_family_primary: str | None = None
    font_family_secondary: str | None = None
    tagline: str | None = None
    brand_voice_description: str | None = None
    content_guidelines: str | None = None
    visual_style: str | None = None
    ai_generation_preferences: dict[str, Any]
    created_at: datetime | None = None
    updated_at: datetime | None = None


class BrandAssetCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_type: AssetType = AssetType.IMAGE
    asset_name: str = Field(min_length=2, max_length=200)
    asset_url: str = Field(min_length=5, max_length=1000)
    file_format: str | None = Field(default=None, max_length=50)
    file_size_bytes: int | None = Field(default=None, ge=0)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class BrandAssetResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    asset_type: AssetType
    asset_name: str
    asset_url: str
    file_format: str | None = None
    file_size_bytes: int | None = None
    metadata_json: dict[str, Any]
    created_at: datetime | None = None


# ── Member Assignment DTOs ────────────────────────────────────────────────────


class MemberAssignRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    location_id: uuid.UUID | None = None
    role: BusinessRole = BusinessRole.VIEWER


class MemberAssignmentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    user_id: uuid.UUID
    role: BusinessRole
    is_active: bool
    created_at: datetime | None = None


# ── Business Verification DTOs ────────────────────────────────────────────────


class VerificationSubmitRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    submission_notes: str | None = None
    documents: list[dict[str, Any]] = Field(default_factory=list)


class VerificationReviewRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: VerificationStatus
    review_notes: str | None = None


class VerificationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    status: VerificationStatus
    submission_notes: str | None = None
    documents: list[dict[str, Any]]
    submitted_by_id: uuid.UUID | None = None
    reviewed_by_id: uuid.UUID | None = None
    review_notes: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime | None = None


class VerificationHistoryResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    from_status: str
    to_status: str
    changed_by_id: uuid.UUID | None = None
    change_reason: str | None = None
    created_at: datetime | None = None


# ── Branch Product Resolved View DTO ──────────────────────────────────────────


class BranchProductResolvedDTO(BaseModel):
    product_id: uuid.UUID
    location_id: uuid.UUID
    name: str
    item_type: CatalogueItemType
    category_id: uuid.UUID | None = None
    sku_code: str | None = None
    description: str | None = None
    base_price: Decimal | None = None
    effective_price: Decimal | None = None
    currency: str
    availability_status: AvailabilityStatus
    is_available_at_branch: bool
    is_overridden: bool = False


# ── External Platform Integration Placeholder DTOs ────────────────────────────

_FORBIDDEN_SECRET_KEYS = frozenset(
    {
        "access_token",
        "refresh_token",
        "oauth_token",
        "client_secret",
        "api_key",
        "secret_key",
        "password",
        "bearer_token",
        "private_key",
    }
)


def _assert_no_secret_keys(payload: Any) -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            if str(key).lower().strip() in _FORBIDDEN_SECRET_KEYS:
                raise ValueError(
                    f"Plaintext credential field '{key}' is prohibited in integration metadata."
                )
            _assert_no_secret_keys(value)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_secret_keys(item)


class IntegrationPlaceholderUpsertDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location_id: uuid.UUID | None = None
    platform: IntegrationPlatform
    account_identifier: str | None = Field(default=None, max_length=255)
    connection_status: ConnectionStatus = ConnectionStatus.DISCONNECTED
    sync_status: SyncStatus = SyncStatus.IDLE
    config_metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("config_metadata")
    @classmethod
    def validate_no_plaintext_secrets(cls, v: dict[str, Any]) -> dict[str, Any]:
        _assert_no_secret_keys(v)
        return v


class IntegrationPlaceholderResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    platform: IntegrationPlatform
    account_identifier: str | None = None
    connection_status: ConnectionStatus
    sync_status: SyncStatus
    last_synced_at: datetime | None = None
    config_metadata: dict[str, Any]
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ── Audit Log DTO ─────────────────────────────────────────────────────────────


class BusinessAuditLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    payload: dict[str, Any]
    created_at: datetime | None = None
