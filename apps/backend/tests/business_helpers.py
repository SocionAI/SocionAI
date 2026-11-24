"""
Test Helpers & Factory Functions for Business, Location, Catalogue, Brand & Verification.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

from app.modules.business.models import (
    AssetType,
    BranchType,
    Business,
    BusinessBrandAsset,
    BusinessBrandProfile,
    BusinessCategory,
    BusinessIndustry,
    BusinessLocation,
    BusinessMemberAssignment,
    BusinessOperatingHours,
    BusinessProductService,
    BusinessRole,
    BusinessSpecialHours,
    BusinessStatus,
    BusinessVerificationRequest,
    CatalogueItemType,
    LocationStatus,
    VerificationStatus,
)


def create_mock_category(
    category_id: uuid.UUID | None = None,
    name: str = "Restaurant and Food",
    slug: str = "restaurant-and-food",
    parent_id: uuid.UUID | None = None,
) -> BusinessCategory:
    cat = BusinessCategory(
        id=category_id or uuid.uuid4(),
        name=name,
        slug=slug,
        description=f"{name} description",
        parent_id=parent_id,
        is_active=True,
        display_order=0,
    )
    cat.created_at = datetime.now(timezone.utc)
    cat.updated_at = datetime.now(timezone.utc)
    return cat


def create_mock_industry(
    industry_id: uuid.UUID | None = None,
    name: str = "Technology",
    code: str = "TECH",
) -> BusinessIndustry:
    ind = BusinessIndustry(
        id=industry_id or uuid.uuid4(),
        name=name,
        code=code,
        description=f"{name} industry",
        is_active=True,
    )
    ind.created_at = datetime.now(timezone.utc)
    ind.updated_at = datetime.now(timezone.utc)
    return ind


def create_mock_business(
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    name: str = "Acme Retail",
    slug: str = "acme-retail",
    status: BusinessStatus = BusinessStatus.ACTIVE,
    created_by: uuid.UUID | None = None,
) -> Business:
    bid = business_id or uuid.uuid4()
    bus = Business(
        id=bid,
        organization_id=organization_id,
        name=name,
        legal_name=f"{name} LLC",
        slug=slug,
        category_id=None,
        industry_id=None,
        website="https://acme.example.com",
        email="contact@acme.example.com",
        phone="+12025550199",
        secondary_phone=None,
        logo_url="https://cdn.example.com/logo.png",
        cover_image_url="https://cdn.example.com/cover.png",
        business_type="Corporation",
        business_size="10-50",
        year_established=2020,
        registration_number="REG-12345",
        tax_identifier="TAX-67890",
        brand_name=name,
        brand_tagline="Empowering Growth",
        short_description="Leading retail company",
        long_description="Acme Retail offers premium consumer products.",
        target_audience="General public",
        brand_voice="Professional & Friendly",
        content_language="en",
        primary_keywords=["retail", "goods"],
        secondary_keywords=["ecommerce", "shop"],
        marketing_preferences={},
        country="US",
        default_language="en",
        timezone="America/New_York",
        currency="USD",
        date_format="YYYY-MM-DD",
        status=status,
        verification_status=VerificationStatus.NOT_SUBMITTED,
        created_by=created_by or uuid.uuid4(),
        is_deleted=False,
        deleted_at=None,
    )
    bus.created_at = datetime.now(timezone.utc)
    bus.updated_at = datetime.now(timezone.utc)
    return bus


def create_mock_location(
    business_id: uuid.UUID,
    organization_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    name: str = "Downtown Flagship",
    is_primary: bool = True,
    status: LocationStatus = LocationStatus.ACTIVE,
) -> BusinessLocation:
    lid = location_id or uuid.uuid4()
    loc = BusinessLocation(
        id=lid,
        business_id=business_id,
        organization_id=organization_id,
        name=name,
        code="BRANCH-001",
        branch_type=BranchType.RETAIL_BRANCH,
        email="downtown@acme.example.com",
        phone="+12025550188",
        website="https://acme.example.com/downtown",
        country="US",
        state="NY",
        city="New York",
        postal_code="10001",
        address_line1="350 5th Ave",
        address_line2="Floor 10",
        landmark="Empire State Building",
        latitude=Decimal("40.748817"),
        longitude=Decimal("-73.985428"),
        google_maps_url="https://maps.google.com/?q=40.748817,-73.985428",
        timezone="America/New_York",
        is_primary=is_primary,
        status=status,
        is_deleted=False,
        deleted_at=None,
    )
    loc.created_at = datetime.now(timezone.utc)
    loc.updated_at = datetime.now(timezone.utc)
    return loc


def create_mock_operating_hours(
    location_id: uuid.UUID,
    day_of_week: int = 0,
    open_time: time | None = time(9, 0),
    close_time: time | None = time(18, 0),
    is_closed: bool = False,
    is_24_hours: bool = False,
) -> BusinessOperatingHours:
    h = BusinessOperatingHours(
        id=uuid.uuid4(),
        location_id=location_id,
        day_of_week=day_of_week,
        period_index=0,
        open_time=open_time,
        close_time=close_time,
        is_closed=is_closed,
        is_24_hours=is_24_hours,
    )
    h.created_at = datetime.now(timezone.utc)
    h.updated_at = datetime.now(timezone.utc)
    return h


def create_mock_special_hours(
    location_id: uuid.UUID,
    specific_date: date = date(2026, 12, 25),
    holiday_name: str = "Christmas Day",
    is_closed: bool = True,
) -> BusinessSpecialHours:
    sh = BusinessSpecialHours(
        id=uuid.uuid4(),
        location_id=location_id,
        specific_date=specific_date,
        holiday_name=holiday_name,
        is_closed=is_closed,
        open_time=None,
        close_time=None,
        notes="Closed for public holiday",
    )
    sh.created_at = datetime.now(timezone.utc)
    sh.updated_at = datetime.now(timezone.utc)
    return sh


def create_mock_product(
    business_id: uuid.UUID,
    name: str = "Premium Coffee",
    price: Decimal = Decimal("4.50"),
    item_type: CatalogueItemType = CatalogueItemType.PRODUCT,
) -> BusinessProductService:
    p = BusinessProductService(
        id=uuid.uuid4(),
        business_id=business_id,
        category_id=None,
        item_type=item_type,
        name=name,
        sku_code="SKU-COF-001",
        description=f"{name} description",
        price=price,
        currency="USD",
        image_url="https://cdn.example.com/coffee.jpg",
        availability_status="AVAILABLE",
        display_order=0,
        is_active=True,
        is_deleted=False,
        deleted_at=None,
    )
    p.created_at = datetime.now(timezone.utc)
    p.updated_at = datetime.now(timezone.utc)
    return p


def create_mock_brand_profile(
    business_id: uuid.UUID,
    primary_color: str = "#FF5722",
    tagline: str = "Innovative Products",
) -> BusinessBrandProfile:
    bp = BusinessBrandProfile(
        id=uuid.uuid4(),
        business_id=business_id,
        logo_light_url="https://cdn.example.com/light.png",
        logo_dark_url="https://cdn.example.com/dark.png",
        cover_image_url="https://cdn.example.com/cover.png",
        primary_color=primary_color,
        secondary_color="#2196F3",
        accent_color="#FFC107",
        font_family_primary="Inter",
        font_family_secondary="Roboto",
        tagline=tagline,
        brand_voice_description="Modern and confident",
        content_guidelines="Clear and concise",
        visual_style="Minimalist",
        ai_generation_preferences={"art_style": "photorealistic"},
    )
    bp.created_at = datetime.now(timezone.utc)
    bp.updated_at = datetime.now(timezone.utc)
    return bp


def create_mock_brand_asset(
    business_id: uuid.UUID,
    asset_name: str = "Primary Logo",
    asset_type: AssetType = AssetType.LOGO,
) -> BusinessBrandAsset:
    ba = BusinessBrandAsset(
        id=uuid.uuid4(),
        business_id=business_id,
        asset_type=asset_type,
        asset_name=asset_name,
        asset_url="https://cdn.example.com/asset.png",
        file_format="image/png",
        file_size_bytes=102400,
        metadata_json={"dimensions": "500x500"},
    )
    ba.created_at = datetime.now(timezone.utc)
    ba.updated_at = datetime.now(timezone.utc)
    return ba


def create_mock_member_assignment(
    business_id: uuid.UUID,
    user_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    role: BusinessRole = BusinessRole.BUSINESS_MANAGER,
) -> BusinessMemberAssignment:
    ma = BusinessMemberAssignment(
        id=uuid.uuid4(),
        business_id=business_id,
        location_id=location_id,
        user_id=user_id,
        role=role,
        is_active=True,
    )
    ma.created_at = datetime.now(timezone.utc)
    ma.updated_at = datetime.now(timezone.utc)
    return ma


def create_mock_verification_request(
    business_id: uuid.UUID,
    status: VerificationStatus = VerificationStatus.PENDING,
) -> BusinessVerificationRequest:
    vr = BusinessVerificationRequest(
        id=uuid.uuid4(),
        business_id=business_id,
        status=status,
        submission_notes="Official business registration submission",
        documents=[{"type": "LICENSE", "url": "https://cdn.example.com/license.pdf"}],
        submitted_by_id=uuid.uuid4(),
    )
    vr.created_at = datetime.now(timezone.utc)
    vr.updated_at = datetime.now(timezone.utc)
    return vr
