"""
Business Management Domain Services: Profiles, Branches, Operating Hours, Catalogue, Brand, Access & Verification.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, time, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, delete, false, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    Permission,
    PermissionDeniedException,
    business_role_has_permission,
)
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.business.models import (
    AssetType,
    BranchProductOverride,
    BranchType,
    Business,
    BusinessAuditLog,
    BusinessBrandAsset,
    BusinessBrandProfile,
    BusinessCategory,
    BusinessIndustry,
    BusinessIntegrationPlaceholder,
    BusinessLocation,
    BusinessMemberAssignment,
    BusinessOperatingHours,
    BusinessProductCategory,
    BusinessProductService,
    BusinessRole,
    BusinessSpecialHours,
    BusinessStatus,
    BusinessVerificationHistory,
    BusinessVerificationRequest,
    CatalogueItemType,
    LocationStatus,
    VerificationStatus,
)
from app.modules.business.schemas import (
    BranchProductOverrideDTO,
    BranchProductResolvedDTO,
    BrandAssetCreateDTO,
    BrandProfileUpdateDTO,
    BusinessCreateDTO,
    BusinessUpdateDTO,
    CategoryCreateDTO,
    CategoryUpdateDTO,
    IndustryCreateDTO,
    IndustryUpdateDTO,
    IntegrationPlaceholderUpsertDTO,
    LocationCreateDTO,
    LocationOperatingStatusDTO,
    LocationUpdateDTO,
    MemberAssignRequestDTO,
    OperatingHoursBatchUpdateDTO,
    ProductCategoryCreateDTO,
    ProductCreateDTO,
    ProductUpdateDTO,
    SpecialHoursCreateDTO,
    VerificationReviewRequestDTO,
    VerificationSubmitRequestDTO,
)
from app.modules.tenancy.models import Organization


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-") or "business"


def _enum_str(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _record_business_audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    location_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> BusinessAuditLog:
    entry = BusinessAuditLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=payload or {},
    )
    db.add(entry)
    return entry


# ── Backend Scoped Authorization ──────────────────────────────────────────────


async def authorize_business_access(
    db: AsyncSession,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    permission: str,
    location_id: uuid.UUID | None = None,
) -> list[uuid.UUID] | None:
    """
    Validates fine-grained backend business- and branch-scoped RBAC.
    Returns None if caller can access all branches of the business, or a restricted
    list of permitted location UUIDs when caller holds branch-scoped assignments only.
    """
    if not tenant_context.allows_business(business_id):
        raise PermissionDeniedException(
            permission,
            details={
                "reason": "Agency delegation is restricted from accessing this business.",
                "business_id": str(business_id),
            },
        )

    if getattr(tenant_context.user, "is_platform_admin", False):
        return None

    if tenant_context.is_agency_delegate:
        if not tenant_context.has_permission(permission):
            raise PermissionDeniedException(permission)
        return None

    if tenant_context.role in ("OWNER", "ADMIN"):
        return None

    stmt = select(BusinessMemberAssignment).where(
        BusinessMemberAssignment.business_id == business_id,
        BusinessMemberAssignment.user_id == tenant_context.user.id,
        BusinessMemberAssignment.is_active.is_(True),
    )
    assignments = list((await db.execute(stmt)).scalars().all())
    if not assignments:
        raise PermissionDeniedException(
            permission,
            details={
                "reason": "User has no active assignment for this business.",
                "business_id": str(business_id),
            },
        )

    business_wide = [a for a in assignments if a.location_id is None]
    if business_wide:
        if any(business_role_has_permission(_enum_str(a.role), permission) for a in business_wide):
            return None
        raise PermissionDeniedException(permission)

    # Branch-scoped assignments ONLY: access must never bleed across branches
    permitted_branches = [
        a.location_id
        for a in assignments
        if a.location_id is not None and business_role_has_permission(_enum_str(a.role), permission)
    ]
    if location_id is not None:
        branch_matches = [a for a in assignments if a.location_id == location_id]
        if not branch_matches:
            raise PermissionDeniedException(
                permission,
                details={
                    "reason": "Access denied: user is not assigned to the target branch.",
                    "business_id": str(business_id),
                    "location_id": str(location_id),
                },
            )
        if any(business_role_has_permission(_enum_str(a.role), permission) for a in branch_matches):
            return permitted_branches
        raise PermissionDeniedException(permission)

    if permitted_branches:
        return permitted_branches
    raise PermissionDeniedException(permission)


async def _enforce_and_record_capacity(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    model_cls: type[Business] | type[BusinessLocation],
    actor_user_id: uuid.UUID | None,
) -> None:
    """
    Concurrency-safe active quota guard for business and branch creation/restoration.
    Caller must hold a row-level FOR UPDATE lock on the Organization row.
    """
    decision = await check_entitlement(
        db=db,
        organization_id=organization_id,
        feature_key=feature_key,
        requested_units=1,
    )
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code,
            message=decision.message,
            feature_key=feature_key,
        )

    if not decision.is_unlimited and decision.allowance is not None:
        active_count = (
            await db.execute(
                select(func.count())
                .select_from(model_cls)
                .where(
                    model_cls.organization_id == organization_id,
                    model_cls.is_deleted.is_(False),
                )
            )
        ).scalar() or 0
        if active_count >= decision.allowance:
            raise QuotaExhaustedException(
                message=(
                    f"Active quota for '{feature_key}' reached. "
                    f"Allowance: {decision.allowance}, Active: {active_count}."
                ),
                feature_key=feature_key,
                allowance=decision.allowance,
                consumed=active_count,
            )

    await _sync_capacity_usage_delta(
        db=db,
        organization_id=organization_id,
        feature_key=feature_key,
        delta=1,
        actor_user_id=actor_user_id,
    )


async def _sync_capacity_usage_delta(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    delta: int,
    actor_user_id: uuid.UUID | None = None,
) -> None:
    """Synchronizes active gauge usage with Billing UsageAggregate & UsageRecord if subscribed."""
    sub_stmt = (
        select(CustomerSubscription)
        .where(
            CustomerSubscription.organization_id == organization_id,
            CustomerSubscription.is_deleted.is_(False),
            CustomerSubscription.status.in_(
                [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value]
            ),
        )
        .order_by(CustomerSubscription.created_at.desc())
        .limit(1)
    )
    sub = (await db.execute(sub_stmt)).scalar_one_or_none()
    if not sub:
        return

    now = datetime.now(timezone.utc)
    agg_stmt = select(UsageAggregate).where(
        UsageAggregate.subscription_id == sub.id,
        UsageAggregate.feature_key == feature_key,
        UsageAggregate.billing_period_start <= now,
        UsageAggregate.billing_period_end >= now,
    )
    aggregate = (await db.execute(agg_stmt)).scalar_one_or_none()
    if aggregate:
        aggregate.units_consumed = max(0, aggregate.units_consumed + delta)
    elif delta > 0:
        db.add(
            UsageAggregate(
                id=uuid.uuid4(),
                organization_id=organization_id,
                subscription_id=sub.id,
                feature_key=feature_key,
                billing_period_start=sub.current_period_start,
                billing_period_end=sub.current_period_end,
                units_consumed=delta,
                units_reserved=0,
            )
        )

    if delta != 0:
        db.add(
            UsageRecord(
                id=uuid.uuid4(),
                organization_id=organization_id,
                subscription_id=sub.id,
                feature_key=feature_key,
                units_consumed=delta,
                actor_user_id=actor_user_id,
                metadata_payload={"event": "capacity_adjustment"},
            )
        )


# ── Taxonomy Services ─────────────────────────────────────────────────────────


async def list_categories(
    db: AsyncSession,
    parent_id: uuid.UUID | None = None,
    active_only: bool = True,
) -> list[BusinessCategory]:
    stmt = select(BusinessCategory)
    if parent_id is not None:
        stmt = stmt.where(BusinessCategory.parent_id == parent_id)
    if active_only:
        stmt = stmt.where(BusinessCategory.is_active.is_(True))
    stmt = stmt.order_by(BusinessCategory.display_order.asc(), BusinessCategory.name.asc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_category(db: AsyncSession, dto: CategoryCreateDTO) -> BusinessCategory:
    slug = dto.slug or slugify(dto.name)
    existing = await db.execute(select(BusinessCategory).where(BusinessCategory.slug == slug))
    if existing.scalar_one_or_none():
        slug = f"{slug}-{uuid.uuid4().hex[:6]}"

    category = BusinessCategory(
        id=uuid.uuid4(),
        name=dto.name,
        slug=slug,
        description=dto.description,
        parent_id=dto.parent_id,
        is_active=dto.is_active,
        display_order=dto.display_order,
    )
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


async def update_category(
    db: AsyncSession,
    category_id: uuid.UUID,
    dto: CategoryUpdateDTO,
) -> BusinessCategory:
    res = await db.execute(select(BusinessCategory).where(BusinessCategory.id == category_id))
    category = res.scalar_one_or_none()
    if not category:
        raise ResourceNotFoundException("BusinessCategory", str(category_id))

    for field, val in dto.model_dump(exclude_unset=True).items():
        setattr(category, field, val)

    await db.commit()
    await db.refresh(category)
    return category


async def list_industries(db: AsyncSession, active_only: bool = True) -> list[BusinessIndustry]:
    stmt = select(BusinessIndustry)
    if active_only:
        stmt = stmt.where(BusinessIndustry.is_active.is_(True))
    stmt = stmt.order_by(BusinessIndustry.name.asc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_industry(db: AsyncSession, dto: IndustryCreateDTO) -> BusinessIndustry:
    existing = await db.execute(select(BusinessIndustry).where(BusinessIndustry.code == dto.code))
    if existing.scalar_one_or_none():
        raise ConflictException(f"Industry code '{dto.code}' already exists.")

    industry = BusinessIndustry(
        id=uuid.uuid4(),
        name=dto.name,
        code=dto.code,
        description=dto.description,
        is_active=dto.is_active,
    )
    db.add(industry)
    await db.commit()
    await db.refresh(industry)
    return industry


async def update_industry(
    db: AsyncSession,
    industry_id: uuid.UUID,
    dto: IndustryUpdateDTO,
) -> BusinessIndustry:
    res = await db.execute(select(BusinessIndustry).where(BusinessIndustry.id == industry_id))
    industry = res.scalar_one_or_none()
    if not industry:
        raise ResourceNotFoundException("BusinessIndustry", str(industry_id))

    for field, val in dto.model_dump(exclude_unset=True).items():
        setattr(industry, field, val)

    await db.commit()
    await db.refresh(industry)
    return industry


async def seed_default_taxonomy(db: AsyncSession) -> None:
    categories = [
        ("Restaurant and Food", "restaurant-and-food", "Dining, cafes, and catering"),
        ("Retail", "retail", "Consumer goods and retail stores"),
        ("Healthcare", "healthcare", "Medical clinics, dental, and wellness centers"),
        ("Education", "education", "Schools, universities, and tutoring"),
        ("Professional Services", "professional-services", "Legal, accounting, and consulting"),
        ("Beauty and Wellness", "beauty-and-wellness", "Salons, spas, and personal care"),
        (
            "Travel and Hospitality",
            "travel-and-hospitality",
            "Hotels, resorts, and travel agencies",
        ),
        ("Real Estate", "real-estate", "Property agencies and development"),
        ("Automotive", "automotive", "Dealers, repair shops, and rentals"),
        ("Fitness", "fitness", "Gyms, trainers, and athletic centers"),
        ("Entertainment", "entertainment", "Venues, events, and recreation"),
        ("Manufacturing", "manufacturing", "Industrial production and logistics"),
        ("Technology", "technology", "Software, IT services, and hardware"),
        ("Other", "other", "Miscellaneous business categories"),
    ]
    for name, slug, desc in categories:
        res = await db.execute(select(BusinessCategory).where(BusinessCategory.slug == slug))
        if not res.scalar_one_or_none():
            db.add(
                BusinessCategory(
                    id=uuid.uuid4(), name=name, slug=slug, description=desc, is_active=True
                )
            )

    industries = [
        ("Information Technology", "IT", "Tech services & software"),
        ("Food & Beverage", "FNB", "Food preparation and service"),
        ("Healthcare & Life Sciences", "HLS", "Healthcare & medical services"),
        ("Retail Trade", "RETAIL", "Retail sales and distribution"),
        ("Financial Services", "FIN", "Banking, insurance, and investment"),
    ]
    for name, code, desc in industries:
        res = await db.execute(select(BusinessIndustry).where(BusinessIndustry.code == code))
        if not res.scalar_one_or_none():
            db.add(
                BusinessIndustry(
                    id=uuid.uuid4(), name=name, code=code, description=desc, is_active=True
                )
            )

    await db.commit()


# ── Business Core Profile Services ────────────────────────────────────────────


async def create_business(
    db: AsyncSession,
    dto: BusinessCreateDTO,
    current_user_id: uuid.UUID,
) -> Business:
    # 1. Acquire row-level FOR UPDATE lock on Organization to serialize concurrent quota checks
    org_res = await db.execute(
        select(Organization)
        .where(Organization.id == dto.organization_id, Organization.is_deleted.is_(False))
        .with_for_update()
    )
    org = org_res.scalar_one_or_none()
    if not org:
        raise ResourceNotFoundException("Target organization does not exist.")

    # 2. Enforce Subscription Entitlement & Active Business Quota
    await _enforce_and_record_capacity(
        db=db,
        organization_id=dto.organization_id,
        feature_key="business.count",
        model_cls=Business,
        actor_user_id=current_user_id,
    )

    # 3. Generate unique slug within the organization
    base_slug = slugify(dto.name)
    slug = base_slug
    idx = 1
    while True:
        existing = await db.execute(
            select(Business).where(
                Business.organization_id == dto.organization_id,
                Business.slug == slug,
                Business.is_deleted.is_(False),
            )
        )
        if not existing.scalar_one_or_none():
            break
        idx += 1
        slug = f"{base_slug}-{idx}"

    business = Business(
        id=uuid.uuid4(),
        organization_id=dto.organization_id,
        name=dto.name,
        legal_name=dto.legal_name,
        slug=slug,
        category_id=dto.category_id,
        industry_id=dto.industry_id,
        website=dto.website,
        email=dto.email,
        phone=dto.phone,
        secondary_phone=dto.secondary_phone,
        logo_url=dto.logo_url,
        cover_image_url=dto.cover_image_url,
        business_type=dto.business_type,
        business_size=dto.business_size,
        year_established=dto.year_established,
        registration_number=dto.registration_number,
        tax_identifier=dto.tax_identifier,
        brand_name=dto.brand_name,
        brand_tagline=dto.brand_tagline,
        short_description=dto.short_description,
        long_description=dto.long_description,
        target_audience=dto.target_audience,
        brand_voice=dto.brand_voice,
        content_language=dto.content_language,
        primary_keywords=dto.primary_keywords,
        secondary_keywords=dto.secondary_keywords,
        marketing_preferences=dto.marketing_preferences,
        country=dto.country,
        default_language=dto.default_language,
        timezone=dto.timezone,
        currency=dto.currency,
        date_format=dto.date_format,
        status=BusinessStatus.ACTIVE,
        verification_status=VerificationStatus.NOT_SUBMITTED,
        created_by=current_user_id,
    )
    db.add(business)
    await db.flush()

    # Initialize default customer brand profile (isolated from SocionAI brand)
    db.add(
        BusinessBrandProfile(
            id=uuid.uuid4(),
            business_id=business.id,
            logo_light_url=dto.logo_url,
            tagline=dto.brand_tagline,
            brand_voice_description=dto.brand_voice,
        )
    )

    # Assign creator as BUSINESS_OWNER
    db.add(
        BusinessMemberAssignment(
            id=uuid.uuid4(),
            business_id=business.id,
            location_id=None,
            user_id=current_user_id,
            role=BusinessRole.BUSINESS_OWNER,
            is_active=True,
        )
    )

    _record_business_audit(
        db,
        organization_id=dto.organization_id,
        business_id=business.id,
        action="business:created",
        resource_type="business",
        resource_id=str(business.id),
        actor_user_id=current_user_id,
        payload={"name": dto.name, "slug": slug},
    )

    from app.common.events import stage_business_event

    stage_business_event(
        db,
        organization_id=dto.organization_id,
        business_id=business.id,
        event_type="business.created",
        facts={"business_id": str(business.id), "status": business.status},
    )
    await db.commit()
    await db.refresh(business)
    return business


async def get_business(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> Business:
    stmt = select(Business).where(
        Business.id == business_id,
        Business.is_deleted.is_(False),
    )
    if organization_id is not None:
        stmt = stmt.where(Business.organization_id == organization_id)
    res = await db.execute(stmt)
    business = res.scalar_one_or_none()
    if not business:
        raise ResourceNotFoundException("Business not found.")
    return business


async def list_businesses(
    db: AsyncSession,
    organization_id: uuid.UUID,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    industry_id: uuid.UUID | None = None,
    status: BusinessStatus | None = None,
    include_archived: bool = False,
    restricted_business_ids: list[str] | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Business], int]:
    stmt = select(Business).where(Business.organization_id == organization_id)

    if restricted_business_ids:
        allowed_uuids = [uuid.UUID(str(bid)) for bid in restricted_business_ids]
        stmt = stmt.where(Business.id.in_(allowed_uuids))
    if not include_archived:
        stmt = stmt.where(Business.is_deleted.is_(False))
    if status is not None:
        stmt = stmt.where(Business.status == status)
    if category_id is not None:
        stmt = stmt.where(Business.category_id == category_id)
    if industry_id is not None:
        stmt = stmt.where(Business.industry_id == industry_id)
    if search:
        search_filter = f"%{search}%"
        stmt = stmt.where(
            or_(
                Business.name.ilike(search_filter),
                Business.legal_name.ilike(search_filter),
                Business.short_description.ilike(search_filter),
            )
        )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_count = (await db.execute(count_stmt)).scalar() or 0

    stmt = stmt.order_by(Business.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all()), total_count


async def update_business(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: BusinessUpdateDTO,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> Business:
    business = await get_business(db, business_id, organization_id)

    update_data = dto.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        if field == "name" and val and val != business.name:
            business.name = val
            business.slug = slugify(val)
        else:
            setattr(business, field, val)

    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action="business:updated",
        resource_type="business",
        resource_id=str(business.id),
        actor_user_id=actor_user_id,
        payload={"updated_fields": sorted(update_data.keys())},
    )

    await db.commit()
    await db.refresh(business)
    return business


async def set_business_status(
    db: AsyncSession,
    business_id: uuid.UUID,
    target_status: BusinessStatus,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> Business:
    business = await get_business(db, business_id, organization_id)
    business.status = target_status
    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action=f"business:status_{_enum_str(target_status).lower()}",
        resource_type="business",
        resource_id=str(business.id),
        actor_user_id=actor_user_id,
    )
    await db.commit()
    await db.refresh(business)
    return business


async def archive_business(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> Business:
    business = await get_business(db, business_id, organization_id)
    business.is_deleted = True
    business.deleted_at = datetime.now(timezone.utc)
    business.status = BusinessStatus.ARCHIVED

    await _sync_capacity_usage_delta(
        db=db,
        organization_id=business.organization_id,
        feature_key="business.count",
        delta=-1,
        actor_user_id=actor_user_id,
    )
    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action="business:archived",
        resource_type="business",
        resource_id=str(business.id),
        actor_user_id=actor_user_id,
    )

    await db.commit()
    await db.refresh(business)
    return business


async def restore_business(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> Business:
    stmt = select(Business).where(Business.id == business_id)
    if organization_id is not None:
        stmt = stmt.where(Business.organization_id == organization_id)
    res = await db.execute(stmt)
    business = res.scalar_one_or_none()
    if not business:
        raise ResourceNotFoundException("Business not found.")

    # Lock Organization before quota re-verification
    await db.execute(
        select(Organization).where(Organization.id == business.organization_id).with_for_update()
    )
    await _enforce_and_record_capacity(
        db=db,
        organization_id=business.organization_id,
        feature_key="business.count",
        model_cls=Business,
        actor_user_id=actor_user_id,
    )

    business.is_deleted = False
    business.deleted_at = None
    business.status = BusinessStatus.ACTIVE

    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action="business:restored",
        resource_type="business",
        resource_id=str(business.id),
        actor_user_id=actor_user_id,
    )

    await db.commit()
    await db.refresh(business)
    return business


# ── Location & Branch Services ────────────────────────────────────────────────


async def create_location(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: LocationCreateDTO,
    current_user_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> BusinessLocation:
    business = await get_business(db, business_id, organization_id)

    # Acquire Organization row lock to serialize concurrent branch creations
    await db.execute(
        select(Organization).where(Organization.id == business.organization_id).with_for_update()
    )

    # Enforce Subscription Entitlement & Active Branch Quota
    await _enforce_and_record_capacity(
        db=db,
        organization_id=business.organization_id,
        feature_key="branch.count",
        model_cls=BusinessLocation,
        actor_user_id=current_user_id,
    )

    existing_locations_count = (
        await db.execute(
            select(func.count())
            .select_from(BusinessLocation)
            .where(
                BusinessLocation.business_id == business.id,
                BusinessLocation.is_deleted.is_(False),
            )
        )
    ).scalar() or 0

    is_primary = dto.is_primary or (existing_locations_count == 0)
    if is_primary:
        existing_primaries = await db.execute(
            select(BusinessLocation).where(
                BusinessLocation.business_id == business.id,
                BusinessLocation.is_primary.is_(True),
            )
        )
        for prim in existing_primaries.scalars().all():
            prim.is_primary = False

    location = BusinessLocation(
        id=uuid.uuid4(),
        business_id=business.id,
        organization_id=business.organization_id,
        name=dto.name,
        code=dto.code,
        branch_type=dto.branch_type,
        email=dto.email,
        phone=dto.phone,
        website=dto.website,
        country=dto.country,
        state=dto.state,
        city=dto.city,
        postal_code=dto.postal_code,
        address_line1=dto.address_line1,
        address_line2=dto.address_line2,
        landmark=dto.landmark,
        latitude=dto.latitude,
        longitude=dto.longitude,
        google_maps_url=dto.google_maps_url,
        timezone=dto.timezone,
        is_primary=is_primary,
        status=LocationStatus.ACTIVE,
        created_by=current_user_id,
    )
    db.add(location)
    await db.flush()

    # Initialize standard operating hours (Monday - Friday 09:00 - 18:00)
    for day in range(7):
        is_closed = day in (5, 6)
        db.add(
            BusinessOperatingHours(
                id=uuid.uuid4(),
                location_id=location.id,
                day_of_week=day,
                period_index=0,
                open_time=None if is_closed else time(9, 0),
                close_time=None if is_closed else time(18, 0),
                is_closed=is_closed,
                is_24_hours=False,
            )
        )

    db.add(
        BusinessMemberAssignment(
            id=uuid.uuid4(),
            business_id=business.id,
            location_id=location.id,
            user_id=current_user_id,
            role=BusinessRole.BRANCH_MANAGER,
            is_active=True,
        )
    )

    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        location_id=location.id,
        action="location:created",
        resource_type="business_location",
        resource_id=str(location.id),
        actor_user_id=current_user_id,
        payload={"name": dto.name, "country": dto.country, "timezone": dto.timezone},
    )

    await db.commit()
    await db.refresh(location)
    return location


async def get_location(
    db: AsyncSession,
    location_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> BusinessLocation:
    stmt = select(BusinessLocation).where(
        BusinessLocation.id == location_id,
        BusinessLocation.is_deleted.is_(False),
    )
    if business_id is not None:
        stmt = stmt.where(BusinessLocation.business_id == business_id)
    if organization_id is not None:
        stmt = stmt.where(BusinessLocation.organization_id == organization_id)
    res = await db.execute(stmt)
    location = res.scalar_one_or_none()
    if not location:
        raise ResourceNotFoundException("Branch / Location not found.")
    return location


async def list_locations(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    search: str | None = None,
    country: str | None = None,
    city: str | None = None,
    branch_type: BranchType | None = None,
    status: LocationStatus | None = None,
    allowed_location_ids: list[uuid.UUID] | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[BusinessLocation], int]:
    await get_business(db, business_id, organization_id)
    stmt = select(BusinessLocation).where(
        BusinessLocation.business_id == business_id,
        BusinessLocation.is_deleted.is_(False),
    )
    if organization_id is not None:
        stmt = stmt.where(BusinessLocation.organization_id == organization_id)
    if allowed_location_ids is not None:
        stmt = stmt.where(BusinessLocation.id.in_(allowed_location_ids))
    if status is not None:
        stmt = stmt.where(BusinessLocation.status == status)
    if country:
        stmt = stmt.where(BusinessLocation.country == country.upper())
    if city:
        stmt = stmt.where(BusinessLocation.city.ilike(f"%{city}%"))
    if branch_type is not None:
        stmt = stmt.where(BusinessLocation.branch_type == branch_type)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                BusinessLocation.name.ilike(pattern),
                BusinessLocation.code.ilike(pattern),
                BusinessLocation.city.ilike(pattern),
                BusinessLocation.address_line1.ilike(pattern),
            )
        )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_count = (await db.execute(count_stmt)).scalar() or 0

    stmt = (
        stmt.order_by(BusinessLocation.is_primary.desc(), BusinessLocation.name.asc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all()), total_count


async def update_location(
    db: AsyncSession,
    location_id: uuid.UUID,
    dto: LocationUpdateDTO,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> BusinessLocation:
    location = await get_location(db, location_id, business_id, organization_id)

    if dto.is_primary is True and not location.is_primary:
        other_primaries = await db.execute(
            select(BusinessLocation).where(
                BusinessLocation.business_id == location.business_id,
                BusinessLocation.id != location.id,
                BusinessLocation.is_primary.is_(True),
            )
        )
        for prim in other_primaries.scalars().all():
            prim.is_primary = False

    update_data = dto.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(location, field, val)

    _record_business_audit(
        db,
        organization_id=location.organization_id,
        business_id=location.business_id,
        location_id=location.id,
        action="location:updated",
        resource_type="business_location",
        resource_id=str(location.id),
        actor_user_id=actor_user_id,
        payload={"updated_fields": sorted(update_data.keys())},
    )

    await db.commit()
    await db.refresh(location)
    return location


async def set_primary_location(
    db: AsyncSession,
    location_id: uuid.UUID,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> BusinessLocation:
    location = await get_location(db, location_id, business_id, organization_id)
    other_primaries = await db.execute(
        select(BusinessLocation).where(
            BusinessLocation.business_id == location.business_id,
            BusinessLocation.id != location.id,
            BusinessLocation.is_primary.is_(True),
        )
    )
    for prim in other_primaries.scalars().all():
        prim.is_primary = False
    location.is_primary = True

    _record_business_audit(
        db,
        organization_id=location.organization_id,
        business_id=location.business_id,
        location_id=location.id,
        action="location:primary_changed",
        resource_type="business_location",
        resource_id=str(location.id),
        actor_user_id=actor_user_id,
    )

    await db.commit()
    await db.refresh(location)
    return location


async def archive_location(
    db: AsyncSession,
    location_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> BusinessLocation:
    location = await get_location(db, location_id, business_id, organization_id)
    location.is_deleted = True
    location.deleted_at = datetime.now(timezone.utc)
    location.status = LocationStatus.ARCHIVED
    location.is_primary = False

    await _sync_capacity_usage_delta(
        db=db,
        organization_id=location.organization_id,
        feature_key="branch.count",
        delta=-1,
        actor_user_id=actor_user_id,
    )
    _record_business_audit(
        db,
        organization_id=location.organization_id,
        business_id=location.business_id,
        location_id=location.id,
        action="location:archived",
        resource_type="business_location",
        resource_id=str(location.id),
        actor_user_id=actor_user_id,
    )

    await db.commit()
    await db.refresh(location)
    return location


# ── Operating Hours & Special Hours ───────────────────────────────────────────


async def set_operating_hours(
    db: AsyncSession,
    location_id: uuid.UUID,
    dto: OperatingHoursBatchUpdateDTO,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> list[BusinessOperatingHours]:
    location = await get_location(db, location_id, business_id, organization_id)

    await db.execute(
        delete(BusinessOperatingHours).where(BusinessOperatingHours.location_id == location_id)
    )

    new_hours: list[BusinessOperatingHours] = []
    for p in dto.periods:
        h = BusinessOperatingHours(
            id=uuid.uuid4(),
            location_id=location_id,
            day_of_week=p.day_of_week,
            period_index=p.period_index,
            open_time=p.open_time,
            close_time=p.close_time,
            is_closed=p.is_closed,
            is_24_hours=p.is_24_hours,
        )
        db.add(h)
        new_hours.append(h)

    _record_business_audit(
        db,
        organization_id=location.organization_id,
        business_id=location.business_id,
        location_id=location.id,
        action="location:hours_updated",
        resource_type="business_operating_hours",
        resource_id=str(location.id),
        actor_user_id=actor_user_id,
        payload={"period_count": len(new_hours)},
    )

    await db.commit()
    return new_hours


async def get_operating_hours(
    db: AsyncSession,
    location_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessOperatingHours]:
    await get_location(db, location_id, business_id, organization_id)
    stmt = (
        select(BusinessOperatingHours)
        .where(BusinessOperatingHours.location_id == location_id)
        .order_by(
            BusinessOperatingHours.day_of_week.asc(), BusinessOperatingHours.period_index.asc()
        )
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_primary_or_first_location_hours(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessOperatingHours]:
    await get_business(db, business_id, organization_id)
    loc_stmt = (
        select(BusinessLocation)
        .where(
            BusinessLocation.business_id == business_id,
            BusinessLocation.is_deleted.is_(False),
        )
        .order_by(BusinessLocation.is_primary.desc(), BusinessLocation.created_at.asc())
        .limit(1)
    )
    loc = (await db.execute(loc_stmt)).scalar_one_or_none()
    if not loc:
        return []
    return await get_operating_hours(
        db, loc.id, business_id=business_id, organization_id=organization_id
    )


async def add_special_hours(
    db: AsyncSession,
    location_id: uuid.UUID,
    dto: SpecialHoursCreateDTO,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> BusinessSpecialHours:
    await get_location(db, location_id, business_id, organization_id)

    existing = await db.execute(
        select(BusinessSpecialHours).where(
            BusinessSpecialHours.location_id == location_id,
            BusinessSpecialHours.specific_date == dto.specific_date,
        )
    )
    record = existing.scalar_one_or_none()
    if record:
        record.holiday_name = dto.holiday_name
        record.is_closed = dto.is_closed
        record.open_time = dto.open_time
        record.close_time = dto.close_time
        record.notes = dto.notes
    else:
        record = BusinessSpecialHours(
            id=uuid.uuid4(),
            location_id=location_id,
            specific_date=dto.specific_date,
            holiday_name=dto.holiday_name,
            is_closed=dto.is_closed,
            open_time=dto.open_time,
            close_time=dto.close_time,
            notes=dto.notes,
        )
        db.add(record)

    await db.commit()
    await db.refresh(record)
    return record


async def list_special_hours(
    db: AsyncSession,
    location_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessSpecialHours]:
    await get_location(db, location_id, business_id, organization_id)
    stmt = (
        select(BusinessSpecialHours)
        .where(BusinessSpecialHours.location_id == location_id)
        .order_by(BusinessSpecialHours.specific_date.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _time_in_period(current: time, start: time | None, end: time | None) -> bool:
    if start is None or end is None:
        return False
    if start <= end:
        return start <= current < end
    return current >= start or current < end


async def get_location_operating_status(
    db: AsyncSession,
    location_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    at_utc: datetime | None = None,
) -> LocationOperatingStatusDTO:
    """Computes timezone-aware open/closed status evaluating special hours before weekly schedule."""
    location = await get_location(db, location_id, business_id, organization_id)
    tz = ZoneInfo(location.timezone)
    ref_utc = at_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    local_dt = ref_utc.astimezone(tz)
    local_date = local_dt.date()
    local_time = local_dt.time()
    weekday = local_dt.weekday()

    special_res = await db.execute(
        select(BusinessSpecialHours).where(
            BusinessSpecialHours.location_id == location.id,
            BusinessSpecialHours.specific_date == local_date,
        )
    )
    special = special_res.scalar_one_or_none()
    if special:
        if special.is_closed:
            return LocationOperatingStatusDTO(
                location_id=location.id,
                timezone=location.timezone,
                local_datetime=local_dt.isoformat(),
                day_of_week=weekday,
                is_open_now=False,
                source="SPECIAL_HOURS",
                holiday_name=special.holiday_name,
                active_periods=[],
            )
        is_open = _time_in_period(local_time, special.open_time, special.close_time)
        return LocationOperatingStatusDTO(
            location_id=location.id,
            timezone=location.timezone,
            local_datetime=local_dt.isoformat(),
            day_of_week=weekday,
            is_open_now=is_open,
            source="SPECIAL_HOURS",
            holiday_name=special.holiday_name,
            active_periods=[
                {
                    "open_time": special.open_time.isoformat() if special.open_time else None,
                    "close_time": special.close_time.isoformat() if special.close_time else None,
                }
            ],
        )

    weekly_res = await db.execute(
        select(BusinessOperatingHours)
        .where(
            BusinessOperatingHours.location_id == location.id,
            BusinessOperatingHours.day_of_week == weekday,
        )
        .order_by(BusinessOperatingHours.period_index.asc())
    )
    periods = list(weekly_res.scalars().all())
    if not periods or all(p.is_closed for p in periods):
        return LocationOperatingStatusDTO(
            location_id=location.id,
            timezone=location.timezone,
            local_datetime=local_dt.isoformat(),
            day_of_week=weekday,
            is_open_now=False,
            source="CLOSED",
            active_periods=[],
        )

    if any(p.is_24_hours for p in periods):
        return LocationOperatingStatusDTO(
            location_id=location.id,
            timezone=location.timezone,
            local_datetime=local_dt.isoformat(),
            day_of_week=weekday,
            is_open_now=True,
            source="24_HOURS",
            active_periods=[{"open_time": "00:00:00", "close_time": "23:59:59"}],
        )

    is_open = any(
        _time_in_period(local_time, p.open_time, p.close_time) for p in periods if not p.is_closed
    )
    return LocationOperatingStatusDTO(
        location_id=location.id,
        timezone=location.timezone,
        local_datetime=local_dt.isoformat(),
        day_of_week=weekday,
        is_open_now=is_open,
        source="WEEKLY_SCHEDULE",
        active_periods=[
            {
                "open_time": p.open_time.isoformat() if p.open_time else None,
                "close_time": p.close_time.isoformat() if p.close_time else None,
            }
            for p in periods
            if not p.is_closed
        ],
    )


# ── Products and Services Catalogue ───────────────────────────────────────────


async def create_product_category(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: ProductCategoryCreateDTO,
    organization_id: uuid.UUID | None = None,
) -> BusinessProductCategory:
    await get_business(db, business_id, organization_id)
    cat = BusinessProductCategory(
        id=uuid.uuid4(),
        business_id=business_id,
        name=dto.name,
        description=dto.description,
        display_order=dto.display_order,
        is_active=dto.is_active,
    )
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return cat


async def list_product_categories(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessProductCategory]:
    await get_business(db, business_id, organization_id)
    stmt = (
        select(BusinessProductCategory)
        .where(BusinessProductCategory.business_id == business_id)
        .order_by(BusinessProductCategory.display_order.asc(), BusinessProductCategory.name.asc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_product(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: ProductCreateDTO,
    organization_id: uuid.UUID | None = None,
) -> BusinessProductService:
    await get_business(db, business_id, organization_id)

    if dto.category_id:
        cat_res = await db.execute(
            select(BusinessProductCategory).where(
                BusinessProductCategory.id == dto.category_id,
                BusinessProductCategory.business_id == business_id,
            )
        )
        if not cat_res.scalar_one_or_none():
            raise ValidationException("Category does not belong to this business.")

    product = BusinessProductService(
        id=uuid.uuid4(),
        business_id=business_id,
        category_id=dto.category_id,
        item_type=dto.item_type,
        name=dto.name,
        sku_code=dto.sku_code,
        description=dto.description,
        price=dto.price,
        currency=dto.currency,
        image_url=dto.image_url,
        availability_status=dto.availability_status,
        display_order=dto.display_order,
        is_active=dto.is_active,
    )
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


async def get_product(
    db: AsyncSession,
    product_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> BusinessProductService:
    if organization_id is not None and business_id is not None:
        await get_business(db, business_id, organization_id)
    stmt = select(BusinessProductService).where(
        BusinessProductService.id == product_id,
        BusinessProductService.is_deleted.is_(False),
    )
    if business_id is not None:
        stmt = stmt.where(BusinessProductService.business_id == business_id)
    res = await db.execute(stmt)
    product = res.scalar_one_or_none()
    if not product:
        raise ResourceNotFoundException("Catalogue item not found.")
    return product


async def list_products(
    db: AsyncSession,
    business_id: uuid.UUID,
    category_id: uuid.UUID | None = None,
    item_type: CatalogueItemType | None = None,
    organization_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[BusinessProductService], int]:
    await get_business(db, business_id, organization_id)

    stmt = select(BusinessProductService).where(
        BusinessProductService.business_id == business_id,
        BusinessProductService.is_deleted.is_(False),
    )
    if category_id is not None:
        stmt = stmt.where(BusinessProductService.category_id == category_id)
    if item_type is not None:
        stmt = stmt.where(BusinessProductService.item_type == item_type)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_count = (await db.execute(count_stmt)).scalar() or 0

    stmt = (
        stmt.order_by(BusinessProductService.display_order.asc(), BusinessProductService.name.asc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all()), total_count


async def update_product(
    db: AsyncSession,
    product_id: uuid.UUID,
    dto: ProductUpdateDTO,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> BusinessProductService:
    product = await get_product(db, product_id, business_id, organization_id)

    for field, val in dto.model_dump(exclude_unset=True).items():
        setattr(product, field, val)

    await db.commit()
    await db.refresh(product)
    return product


async def delete_product(
    db: AsyncSession,
    product_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> None:
    product = await get_product(db, product_id, business_id, organization_id)
    product.is_deleted = True
    product.deleted_at = datetime.now(timezone.utc)
    await db.commit()


async def set_branch_product_override(
    db: AsyncSession,
    location_id: uuid.UUID,
    product_id: uuid.UUID,
    dto: BranchProductOverrideDTO,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> BranchProductOverride:
    await get_location(db, location_id, business_id, organization_id)
    await get_product(db, product_id, business_id)

    existing = await db.execute(
        select(BranchProductOverride).where(
            BranchProductOverride.location_id == location_id,
            BranchProductOverride.product_id == product_id,
        )
    )
    override = existing.scalar_one_or_none()
    if override:
        if dto.price_override is not None:
            override.price_override = dto.price_override
        if dto.is_available_override is not None:
            override.is_available_override = dto.is_available_override
    else:
        override = BranchProductOverride(
            id=uuid.uuid4(),
            location_id=location_id,
            product_id=product_id,
            price_override=dto.price_override,
            is_available_override=dto.is_available_override,
        )
        db.add(override)

    await db.commit()
    await db.refresh(override)
    return override


async def list_branch_products(
    db: AsyncSession,
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> list[BranchProductResolvedDTO]:
    await get_location(db, location_id, business_id, organization_id)
    products_stmt = (
        select(BusinessProductService)
        .where(
            BusinessProductService.business_id == business_id,
            BusinessProductService.is_deleted.is_(False),
            BusinessProductService.is_active.is_(True),
        )
        .order_by(BusinessProductService.display_order.asc(), BusinessProductService.name.asc())
    )
    products = list((await db.execute(products_stmt)).scalars().all())

    overrides_stmt = select(BranchProductOverride).where(
        BranchProductOverride.location_id == location_id
    )
    overrides = {o.product_id: o for o in (await db.execute(overrides_stmt)).scalars().all()}

    resolved: list[BranchProductResolvedDTO] = []
    for prod in products:
        ov = overrides.get(prod.id)
        avail_str = _enum_str(prod.availability_status)
        default_available = avail_str in ("AVAILABLE", "IN_STOCK")
        resolved.append(
            BranchProductResolvedDTO(
                product_id=prod.id,
                location_id=location_id,
                name=prod.name,
                item_type=prod.item_type,
                category_id=prod.category_id,
                sku_code=prod.sku_code,
                description=prod.description,
                base_price=prod.price,
                effective_price=(
                    ov.price_override if ov and ov.price_override is not None else prod.price
                ),
                currency=prod.currency,
                availability_status=prod.availability_status,
                is_available_at_branch=(
                    ov.is_available_override
                    if ov and ov.is_available_override is not None
                    else default_available
                ),
                is_overridden=ov is not None,
            )
        )
    return resolved


# ── Brand Profile and Brand Assets ────────────────────────────────────────────


async def get_brand_profile(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> BusinessBrandProfile:
    await get_business(db, business_id, organization_id)
    res = await db.execute(
        select(BusinessBrandProfile).where(BusinessBrandProfile.business_id == business_id)
    )
    profile = res.scalar_one_or_none()
    if not profile:
        profile = BusinessBrandProfile(
            id=uuid.uuid4(),
            business_id=business_id,
        )
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


async def update_brand_profile(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: BrandProfileUpdateDTO,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> BusinessBrandProfile:
    business = await get_business(db, business_id, organization_id)
    res = await db.execute(
        select(BusinessBrandProfile).where(BusinessBrandProfile.business_id == business_id)
    )
    profile = res.scalar_one_or_none()
    if not profile:
        profile = BusinessBrandProfile(id=uuid.uuid4(), business_id=business_id)
        db.add(profile)

    update_data = dto.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(profile, field, val)

    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action="brand:updated",
        resource_type="business_brand_profile",
        resource_id=str(profile.id),
        actor_user_id=actor_user_id,
        payload={"updated_fields": sorted(update_data.keys())},
    )

    await db.commit()
    await db.refresh(profile)
    return profile


async def create_brand_asset(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: BrandAssetCreateDTO,
    organization_id: uuid.UUID | None = None,
) -> BusinessBrandAsset:
    await get_business(db, business_id, organization_id)

    asset = BusinessBrandAsset(
        id=uuid.uuid4(),
        business_id=business_id,
        asset_type=dto.asset_type,
        asset_name=dto.asset_name,
        asset_url=dto.asset_url,
        file_format=dto.file_format,
        file_size_bytes=dto.file_size_bytes,
        metadata_json=dto.metadata_json,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return asset


async def list_brand_assets(
    db: AsyncSession,
    business_id: uuid.UUID,
    asset_type: AssetType | None = None,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessBrandAsset]:
    await get_business(db, business_id, organization_id)
    stmt = select(BusinessBrandAsset).where(BusinessBrandAsset.business_id == business_id)
    if asset_type is not None:
        stmt = stmt.where(BusinessBrandAsset.asset_type == asset_type)
    stmt = stmt.order_by(BusinessBrandAsset.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def delete_brand_asset(
    db: AsyncSession,
    asset_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> None:
    if organization_id is not None and business_id is not None:
        await get_business(db, business_id, organization_id)
    stmt = select(BusinessBrandAsset).where(BusinessBrandAsset.id == asset_id)
    if business_id is not None:
        stmt = stmt.where(BusinessBrandAsset.business_id == business_id)
    res = await db.execute(stmt)
    asset = res.scalar_one_or_none()
    if not asset:
        raise ResourceNotFoundException("Brand asset not found.")
    await db.delete(asset)
    await db.commit()


# ── Business Member Assignments & Scoped RBAC ─────────────────────────────────


async def assign_member(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: MemberAssignRequestDTO,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> BusinessMemberAssignment:
    business = await get_business(db, business_id, organization_id)
    if dto.location_id is not None:
        await get_location(
            db, dto.location_id, business_id=business.id, organization_id=organization_id
        )

    existing = await db.execute(
        select(BusinessMemberAssignment).where(
            BusinessMemberAssignment.business_id == business_id,
            BusinessMemberAssignment.location_id == dto.location_id,
            BusinessMemberAssignment.user_id == dto.user_id,
        )
    )
    assignment = existing.scalar_one_or_none()
    if assignment:
        assignment.role = dto.role
        assignment.is_active = True
    else:
        assignment = BusinessMemberAssignment(
            id=uuid.uuid4(),
            business_id=business_id,
            location_id=dto.location_id,
            user_id=dto.user_id,
            role=dto.role,
            is_active=True,
        )
        db.add(assignment)

    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        location_id=dto.location_id,
        action="member:assigned",
        resource_type="business_member_assignment",
        resource_id=str(assignment.id),
        actor_user_id=actor_user_id,
        payload={"target_user_id": str(dto.user_id), "role": _enum_str(dto.role)},
    )

    await db.commit()
    await db.refresh(assignment)
    return assignment


async def list_members(
    db: AsyncSession,
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessMemberAssignment]:
    await get_business(db, business_id, organization_id)
    stmt = select(BusinessMemberAssignment).where(
        BusinessMemberAssignment.business_id == business_id,
        BusinessMemberAssignment.is_active.is_(True),
    )
    if location_id is not None:
        stmt = stmt.where(BusinessMemberAssignment.location_id == location_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def remove_member(
    db: AsyncSession,
    assignment_id: uuid.UUID,
    business_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> None:
    if organization_id is not None and business_id is not None:
        await get_business(db, business_id, organization_id)
    stmt = select(BusinessMemberAssignment).where(BusinessMemberAssignment.id == assignment_id)
    if business_id is not None:
        stmt = stmt.where(BusinessMemberAssignment.business_id == business_id)
    res = await db.execute(stmt)
    assignment = res.scalar_one_or_none()
    if not assignment:
        raise ResourceNotFoundException("Member assignment not found.")
    assignment.is_active = False
    await db.commit()


# ── Business Verification Lifecycle ───────────────────────────────────────────


async def submit_verification(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: VerificationSubmitRequestDTO,
    current_user_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> BusinessVerificationRequest:
    business = await get_business(db, business_id, organization_id)
    from_status = _enum_str(business.verification_status)

    req = BusinessVerificationRequest(
        id=uuid.uuid4(),
        business_id=business_id,
        status=VerificationStatus.PENDING,
        submission_notes=dto.submission_notes,
        documents=dto.documents,
        submitted_by_id=current_user_id,
    )
    db.add(req)

    business.verification_status = VerificationStatus.PENDING

    db.add(
        BusinessVerificationHistory(
            id=uuid.uuid4(),
            business_id=business_id,
            from_status=from_status,
            to_status=VerificationStatus.PENDING.value,
            changed_by_id=current_user_id,
            change_reason="User submitted SocionAI internal verification request",
        )
    )
    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action="verification:submitted",
        resource_type="business_verification_request",
        resource_id=str(req.id),
        actor_user_id=current_user_id,
        payload={"from_status": from_status, "to_status": VerificationStatus.PENDING.value},
    )

    await db.commit()
    await db.refresh(req)
    return req


async def review_verification(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: VerificationReviewRequestDTO,
    current_admin_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> BusinessVerificationRequest:
    business = await get_business(db, business_id, organization_id)

    req_res = await db.execute(
        select(BusinessVerificationRequest)
        .where(BusinessVerificationRequest.business_id == business_id)
        .order_by(BusinessVerificationRequest.created_at.desc())
        .limit(1)
    )
    req = req_res.scalar_one_or_none()
    if not req:
        raise ResourceNotFoundException("No active verification request found for this business.")

    from_status = _enum_str(business.verification_status)
    to_status = _enum_str(dto.status)

    req.status = dto.status
    req.reviewed_by_id = current_admin_id
    req.review_notes = dto.review_notes
    req.reviewed_at = datetime.now(timezone.utc)

    business.verification_status = dto.status

    db.add(
        BusinessVerificationHistory(
            id=uuid.uuid4(),
            business_id=business_id,
            from_status=from_status,
            to_status=to_status,
            changed_by_id=current_admin_id,
            change_reason=dto.review_notes or f"Admin changed status to {to_status}",
        )
    )
    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        action="verification:reviewed",
        resource_type="business_verification_request",
        resource_id=str(req.id),
        actor_user_id=current_admin_id,
        payload={"from_status": from_status, "to_status": to_status},
    )

    await db.commit()
    await db.refresh(req)
    return req


async def list_verification_history(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> list[BusinessVerificationHistory]:
    await get_business(db, business_id, organization_id)
    stmt = (
        select(BusinessVerificationHistory)
        .where(BusinessVerificationHistory.business_id == business_id)
        .order_by(BusinessVerificationHistory.created_at.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ── External Platform Integration Readiness ───────────────────────────────────


async def upsert_integration_placeholder(
    db: AsyncSession,
    business_id: uuid.UUID,
    dto: IntegrationPlaceholderUpsertDTO,
    organization_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> BusinessIntegrationPlaceholder:
    business = await get_business(db, business_id, organization_id)
    if dto.location_id is not None:
        await get_location(
            db, dto.location_id, business_id=business.id, organization_id=organization_id
        )

    stmt = select(BusinessIntegrationPlaceholder).where(
        BusinessIntegrationPlaceholder.business_id == business.id,
        BusinessIntegrationPlaceholder.location_id == dto.location_id,
        BusinessIntegrationPlaceholder.platform == dto.platform,
    )
    record = (await db.execute(stmt)).scalar_one_or_none()
    if record:
        record.account_identifier = dto.account_identifier
        record.connection_status = dto.connection_status
        record.sync_status = dto.sync_status
        record.config_metadata = dto.config_metadata
    else:
        record = BusinessIntegrationPlaceholder(
            id=uuid.uuid4(),
            business_id=business.id,
            location_id=dto.location_id,
            platform=dto.platform,
            account_identifier=dto.account_identifier,
            connection_status=dto.connection_status,
            sync_status=dto.sync_status,
            config_metadata=dto.config_metadata,
        )
        db.add(record)

    _record_business_audit(
        db,
        organization_id=business.organization_id,
        business_id=business.id,
        location_id=dto.location_id,
        action="integration:placeholder_updated",
        resource_type="business_integration_placeholder",
        resource_id=str(record.id),
        actor_user_id=actor_user_id,
        payload={"platform": _enum_str(dto.platform), "status": _enum_str(dto.connection_status)},
    )

    await db.commit()
    await db.refresh(record)
    return record


async def list_integration_placeholders(
    db: AsyncSession,
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    *,
    allowed_location_ids: list[uuid.UUID] | None = None,
) -> list[BusinessIntegrationPlaceholder]:
    await get_business(db, business_id, organization_id)
    stmt = select(BusinessIntegrationPlaceholder).where(
        BusinessIntegrationPlaceholder.business_id == business_id
    )
    if location_id is not None:
        stmt = stmt.where(BusinessIntegrationPlaceholder.location_id == location_id)
    if allowed_location_ids is not None:
        stmt = stmt.where(BusinessIntegrationPlaceholder.location_id.in_(allowed_location_ids))
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_business_audit_logs(
    db: AsyncSession,
    business_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[BusinessAuditLog]:
    await get_business(db, business_id, organization_id)
    stmt = (
        select(BusinessAuditLog)
        .where(BusinessAuditLog.business_id == business_id)
        .order_by(BusinessAuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_admin_business_summary(db: AsyncSession) -> dict[str, Any]:
    """Aggregated business & branch counts across platform for Admin Overview."""
    biz_total = int(
        (
            await db.execute(select(func.count(Business.id)).where(Business.is_deleted.is_(False)))
        ).scalar()
        or 0
    )
    loc_total = int(
        (
            await db.execute(
                select(func.count(BusinessLocation.id)).where(
                    BusinessLocation.is_deleted.is_(False)
                )
            )
        ).scalar()
        or 0
    )
    verif_pending = int(
        (
            await db.execute(
                select(func.count(BusinessVerificationRequest.id)).where(
                    BusinessVerificationRequest.status == VerificationStatus.PENDING.value
                )
            )
        ).scalar()
        or 0
    )
    return {
        "total_businesses": biz_total,
        "total_branches": loc_total,
        "pending_verifications": verif_pending,
    }


async def automation_business_scope(
    db: AsyncSession,
    tenant_context: TenantContext,
    permission: str,
) -> list[uuid.UUID]:
    """Automation owns business-wide workflows; branch-only grants cannot broaden scope."""
    if not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)
    stmt = select(Business.id).where(
        Business.organization_id == tenant_context.organization.id, Business.is_deleted.is_(False)
    )
    if tenant_context.is_agency_delegate:
        if tenant_context.restricted_business_ids:
            stmt = stmt.where(
                Business.id.in_([uuid.UUID(str(v)) for v in tenant_context.restricted_business_ids])
            )
    elif not getattr(
        tenant_context.user, "is_platform_admin", False
    ) and tenant_context.role not in {"OWNER", "ADMIN"}:
        from app.core.authorization import BUSINESS_ROLE_PERMISSIONS

        roles = [
            role
            for role in BUSINESS_ROLE_PERMISSIONS
            if business_role_has_permission(role, permission)
        ]
        stmt = stmt.where(
            Business.id.in_(
                select(BusinessMemberAssignment.business_id).where(
                    BusinessMemberAssignment.user_id == tenant_context.user.id,
                    BusinessMemberAssignment.is_active.is_(True),
                    BusinessMemberAssignment.location_id.is_(None),
                    BusinessMemberAssignment.role.in_(roles),
                )
            )
        )
    return list((await db.execute(stmt)).scalars())


async def search_business_scope(
    db: AsyncSession, ctx: TenantContext, permission: str
) -> dict[uuid.UUID, set[uuid.UUID] | None] | None:
    """Resolve search access. None means all businesses, an empty map means none."""
    if not ctx.has_permission(permission):
        return {}
    if ctx.is_agency_delegate:
        return (
            {uuid.UUID(str(value)): None for value in ctx.restricted_business_ids}
            if ctx.restricted_business_ids
            else None
        )
    if getattr(ctx.user, "is_platform_admin", False) or ctx.role in {"OWNER", "ADMIN"}:
        return None
    rows = (
        await db.execute(
            select(
                BusinessMemberAssignment.business_id,
                BusinessMemberAssignment.location_id,
                BusinessMemberAssignment.role,
            )
            .join(Business, Business.id == BusinessMemberAssignment.business_id)
            .where(
                Business.organization_id == ctx.organization.id,
                Business.is_deleted.is_(False),
                BusinessMemberAssignment.user_id == ctx.user.id,
                BusinessMemberAssignment.is_active.is_(True),
            )
        )
    ).all()
    scope: dict[uuid.UUID, set[uuid.UUID] | None] = {}
    for row in rows:
        if not business_role_has_permission(_enum_str(row.role), permission):
            continue
        if row.location_id is None:
            scope[row.business_id] = None
        elif row.business_id not in scope:
            scope[row.business_id] = {row.location_id}
        elif scope[row.business_id] is not None:
            locations = scope[row.business_id]
            if locations is not None:
                locations.add(row.location_id)
    return scope


def search_scope_filter(
    scope: dict[uuid.UUID, set[uuid.UUID] | None] | None,
    business_column: Any,
    location_column: Any | None = None,
) -> Any:
    """Restrict search before applying the result limit."""
    if scope is None:
        return true()
    if location_column is None:
        return business_column.in_(list(scope))
    clauses = [
        business_column == business_id
        if locations is None
        else and_(business_column == business_id, location_column.in_(list(locations)))
        for business_id, locations in scope.items()
    ]
    return or_(*clauses) if clauses else false()


def literal_search_pattern(query: str) -> str:
    """Escape SQL LIKE metacharacters for literal substring matching."""
    return "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


async def search_businesses_summary(
    db: AsyncSession, *, ctx: TenantContext, q: str, limit: int = 5
) -> list[dict[str, str]]:
    """Return only businesses visible to the current actor."""
    scope = await search_business_scope(db, ctx, Permission.BUSINESS_VIEW.value)
    rows = (
        await db.execute(
            select(Business.id, Business.name, Business.brand_name)
            .where(
                Business.organization_id == ctx.organization.id,
                Business.is_deleted.is_(False),
                search_scope_filter(scope, Business.id),
                Business.name.ilike(literal_search_pattern(q), escape="\\"),
            )
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "type": "business",
            "title": row.name,
            "subtitle": row.brand_name or "Business Profile",
            "target_tab": "businesses",
        }
        for row in rows
    ]
