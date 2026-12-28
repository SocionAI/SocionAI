"""
RESTful Endpoints for Business Profiles, Locations, Operating Hours, Catalogue, Brand & Verification.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, require_permission
from app.modules.business import services
from app.modules.business.models import (
    AssetType,
    BranchType,
    BusinessStatus,
    CatalogueItemType,
    LocationStatus,
)
from app.modules.business.schemas import (
    BranchProductOverrideDTO,
    BranchProductOverrideResponseDTO,
    BranchProductResolvedDTO,
    BrandAssetCreateDTO,
    BrandAssetResponseDTO,
    BrandProfileResponseDTO,
    BrandProfileUpdateDTO,
    BusinessAuditLogResponseDTO,
    BusinessCreateDTO,
    BusinessResponseDTO,
    BusinessUpdateDTO,
    CategoryCreateDTO,
    CategoryResponseDTO,
    CategoryUpdateDTO,
    IndustryCreateDTO,
    IndustryResponseDTO,
    IndustryUpdateDTO,
    IntegrationPlaceholderResponseDTO,
    IntegrationPlaceholderUpsertDTO,
    LocationCreateDTO,
    LocationOperatingStatusDTO,
    LocationResponseDTO,
    LocationUpdateDTO,
    MemberAssignmentResponseDTO,
    MemberAssignRequestDTO,
    OperatingHoursBatchUpdateDTO,
    OperatingHoursResponseDTO,
    ProductCategoryCreateDTO,
    ProductCategoryResponseDTO,
    ProductCreateDTO,
    ProductResponseDTO,
    ProductUpdateDTO,
    SpecialHoursCreateDTO,
    SpecialHoursResponseDTO,
    VerificationHistoryResponseDTO,
    VerificationResponseDTO,
    VerificationReviewRequestDTO,
    VerificationSubmitRequestDTO,
)

router = APIRouter(tags=["Business Profile & Multi-Location Management"])


# ── Business Taxonomy Endpoints ───────────────────────────────────────────────


@router.get(
    "/businesses/categories",
    response_model=StandardResponseEnvelope[list[CategoryResponseDTO]],
    summary="List Business Categories",
)
async def list_categories_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    parent_id: uuid.UUID | None = Query(None, description="Optional parent category ID"),
    active_only: bool = Query(True, description="Filter to active categories only"),
) -> StandardResponseEnvelope[list[CategoryResponseDTO]]:
    categories = await services.list_categories(db, parent_id=parent_id, active_only=active_only)
    return StandardResponseEnvelope(
        data=[CategoryResponseDTO.model_validate(c) for c in categories]
    )


@router.post(
    "/businesses/categories",
    response_model=StandardResponseEnvelope[CategoryResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Business Category",
)
async def create_category_endpoint(
    dto: CategoryCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CategoryResponseDTO]:
    cat = await services.create_category(db, dto)
    return StandardResponseEnvelope(data=CategoryResponseDTO.model_validate(cat))


@router.patch(
    "/businesses/categories/{category_id}",
    response_model=StandardResponseEnvelope[CategoryResponseDTO],
    summary="Update or Activate/Deactivate Business Category",
)
async def update_category_endpoint(
    category_id: uuid.UUID,
    dto: CategoryUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CategoryResponseDTO]:
    cat = await services.update_category(db, category_id, dto)
    return StandardResponseEnvelope(data=CategoryResponseDTO.model_validate(cat))


@router.get(
    "/businesses/industries",
    response_model=StandardResponseEnvelope[list[IndustryResponseDTO]],
    summary="List Business Industries",
)
async def list_industries_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    active_only: bool = Query(True, description="Filter to active industries only"),
) -> StandardResponseEnvelope[list[IndustryResponseDTO]]:
    industries = await services.list_industries(db, active_only=active_only)
    return StandardResponseEnvelope(
        data=[IndustryResponseDTO.model_validate(i) for i in industries]
    )


@router.post(
    "/businesses/industries",
    response_model=StandardResponseEnvelope[IndustryResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Business Industry",
)
async def create_industry_endpoint(
    dto: IndustryCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IndustryResponseDTO]:
    ind = await services.create_industry(db, dto)
    return StandardResponseEnvelope(data=IndustryResponseDTO.model_validate(ind))


@router.patch(
    "/businesses/industries/{industry_id}",
    response_model=StandardResponseEnvelope[IndustryResponseDTO],
    summary="Update or Activate/Deactivate Business Industry",
)
async def update_industry_endpoint(
    industry_id: uuid.UUID,
    dto: IndustryUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IndustryResponseDTO]:
    ind = await services.update_industry(db, industry_id, dto)
    return StandardResponseEnvelope(data=IndustryResponseDTO.model_validate(ind))


@router.post(
    "/businesses/taxonomy/seed",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Seed Standard Business Taxonomy",
)
async def seed_taxonomy_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    await services.seed_default_taxonomy(db)
    return StandardResponseEnvelope(data={"status": "Taxonomy seeded successfully"})


# ── Business Core CRUD Endpoints ──────────────────────────────────────────────


@router.post(
    "/businesses",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Business Profile",
)
async def create_business_endpoint(
    dto: BusinessCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    if dto.organization_id != tenant_context.organization.id:
        dto.organization_id = tenant_context.organization.id

    business = await services.create_business(db, dto, current_user_id=tenant_context.user.id)
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


@router.get(
    "/businesses",
    response_model=StandardResponseEnvelope[list[BusinessResponseDTO]],
    summary="List Accessible Businesses",
)
async def list_businesses_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    search: str | None = Query(None, description="Search term for name or description"),
    category_id: uuid.UUID | None = Query(None, description="Filter by category"),
    industry_id: uuid.UUID | None = Query(None, description="Filter by industry"),
    status_filter: BusinessStatus | None = Query(
        None, alias="status", description="Filter by business status"
    ),
    include_archived: bool = Query(False, description="Include soft-deleted businesses"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> StandardResponseEnvelope[list[BusinessResponseDTO]]:
    businesses, total = await services.list_businesses(
        db=db,
        organization_id=tenant_context.organization.id,
        search=search,
        category_id=category_id,
        industry_id=industry_id,
        status=status_filter,
        include_archived=include_archived,
        restricted_business_ids=tenant_context.restricted_business_ids or None,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[BusinessResponseDTO.model_validate(b) for b in businesses],
        meta={"total": total, "limit": limit, "offset": offset},
    )


@router.get(
    "/businesses/{business_id}",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    summary="Get Business Profile Details",
)
async def get_business_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_VIEW.value
    )
    business = await services.get_business(
        db=db,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


@router.patch(
    "/businesses/{business_id}",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    summary="Update Business Profile",
)
async def update_business_endpoint(
    business_id: uuid.UUID,
    dto: BusinessUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_UPDATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_UPDATE.value
    )
    business = await services.update_business(
        db=db,
        business_id=business_id,
        dto=dto,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


@router.post(
    "/businesses/{business_id}/activate",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    summary="Activate Business Profile",
)
async def activate_business_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_MANAGE.value
    )
    business = await services.set_business_status(
        db=db,
        business_id=business_id,
        target_status=BusinessStatus.ACTIVE,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


@router.post(
    "/businesses/{business_id}/deactivate",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    summary="Deactivate Business Profile",
)
async def deactivate_business_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_MANAGE.value
    )
    business = await services.set_business_status(
        db=db,
        business_id=business_id,
        target_status=BusinessStatus.INACTIVE,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


@router.post(
    "/businesses/{business_id}/archive",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    summary="Archive / Soft-Delete Business",
)
async def archive_business_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_DELETE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_DELETE.value
    )
    business = await services.archive_business(
        db=db,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


@router.post(
    "/businesses/{business_id}/restore",
    response_model=StandardResponseEnvelope[BusinessResponseDTO],
    summary="Restore Archived Business (Quota Re-verified)",
)
async def restore_business_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BusinessResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_MANAGE.value
    )
    business = await services.restore_business(
        db=db,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=BusinessResponseDTO.model_validate(business))


# ── Location & Branch Management Endpoints ────────────────────────────────────


@router.post(
    "/businesses/{business_id}/locations",
    response_model=StandardResponseEnvelope[LocationResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Branch / Location (Quota Checked)",
)
async def create_location_endpoint(
    business_id: uuid.UUID,
    dto: LocationCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LocationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_CREATE.value
    )
    location = await services.create_location(
        db=db,
        business_id=business_id,
        dto=dto,
        current_user_id=tenant_context.user.id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=LocationResponseDTO.model_validate(location))


@router.get(
    "/businesses/{business_id}/locations",
    response_model=StandardResponseEnvelope[list[LocationResponseDTO]],
    summary="List & Search Branches for Business",
)
async def list_locations_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    search: str | None = Query(None, description="Search branch name, code, city, or address"),
    country: str | None = Query(None, min_length=2, max_length=2),
    city: str | None = Query(None),
    branch_type: BranchType | None = Query(None),
    status_filter: LocationStatus | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> StandardResponseEnvelope[list[LocationResponseDTO]]:
    allowed_location_ids = await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_VIEW.value
    )
    locations, total = await services.list_locations(
        db=db,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        search=search,
        country=country,
        city=city,
        branch_type=branch_type,
        status=status_filter,
        allowed_location_ids=allowed_location_ids,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[LocationResponseDTO.model_validate(loc) for loc in locations],
        meta={"total": total, "limit": limit, "offset": offset},
    )


@router.get(
    "/businesses/{business_id}/locations/{location_id}",
    response_model=StandardResponseEnvelope[LocationResponseDTO],
    summary="Get Branch Details",
)
async def get_location_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LocationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_VIEW.value, location_id=location_id
    )
    location = await services.get_location(
        db=db,
        location_id=location_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=LocationResponseDTO.model_validate(location))


@router.patch(
    "/businesses/{business_id}/locations/{location_id}",
    response_model=StandardResponseEnvelope[LocationResponseDTO],
    summary="Update Branch Details & Primary Flag",
)
async def update_location_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    dto: LocationUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_UPDATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LocationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_UPDATE.value, location_id=location_id
    )
    location = await services.update_location(
        db=db,
        location_id=location_id,
        dto=dto,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=LocationResponseDTO.model_validate(location))


@router.post(
    "/businesses/{business_id}/locations/{location_id}/set-primary",
    response_model=StandardResponseEnvelope[LocationResponseDTO],
    summary="Designate Branch as Business Primary Location",
)
async def set_primary_location_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LocationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_MANAGE.value, location_id=location_id
    )
    location = await services.set_primary_location(
        db=db,
        location_id=location_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=LocationResponseDTO.model_validate(location))


@router.post(
    "/businesses/{business_id}/locations/{location_id}/archive",
    response_model=StandardResponseEnvelope[LocationResponseDTO],
    summary="Archive / Soft-Delete Branch",
)
async def archive_location_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_DELETE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LocationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_DELETE.value, location_id=location_id
    )
    location = await services.archive_location(
        db=db,
        location_id=location_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=LocationResponseDTO.model_validate(location))


# ── Operating Hours & Special Hours Endpoints ─────────────────────────────────


@router.get(
    "/businesses/{business_id}/hours",
    response_model=StandardResponseEnvelope[list[OperatingHoursResponseDTO]],
    summary="Get Primary Branch Operating Hours",
)
async def get_business_hours_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[OperatingHoursResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_VIEW.value
    )
    hours = await services.get_primary_or_first_location_hours(
        db=db, business_id=business_id, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(
        data=[OperatingHoursResponseDTO.model_validate(h) for h in hours]
    )


@router.put(
    "/businesses/{business_id}/locations/{location_id}/hours",
    response_model=StandardResponseEnvelope[list[OperatingHoursResponseDTO]],
    summary="Set Weekly Operating Hours (Split Shifts, 24h)",
)
async def set_operating_hours_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    dto: OperatingHoursBatchUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[OperatingHoursResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_MANAGE.value, location_id=location_id
    )
    hours = await services.set_operating_hours(
        db=db,
        location_id=location_id,
        dto=dto,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(
        data=[OperatingHoursResponseDTO.model_validate(h) for h in hours]
    )


@router.get(
    "/businesses/{business_id}/locations/{location_id}/hours",
    response_model=StandardResponseEnvelope[list[OperatingHoursResponseDTO]],
    summary="Get Branch Operating Hours",
)
async def get_operating_hours_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[OperatingHoursResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_VIEW.value, location_id=location_id
    )
    hours = await services.get_operating_hours(
        db=db,
        location_id=location_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(
        data=[OperatingHoursResponseDTO.model_validate(h) for h in hours]
    )


@router.get(
    "/businesses/{business_id}/locations/{location_id}/hours/status",
    response_model=StandardResponseEnvelope[LocationOperatingStatusDTO],
    summary="Get Timezone-Aware Current Open/Closed Operating Status",
)
async def get_operating_status_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LocationOperatingStatusDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_VIEW.value, location_id=location_id
    )
    status_dto = await services.get_location_operating_status(
        db=db,
        location_id=location_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=status_dto)


@router.post(
    "/businesses/{business_id}/locations/{location_id}/special-hours",
    response_model=StandardResponseEnvelope[SpecialHoursResponseDTO],
    summary="Add Holiday Closure or Special Hours",
)
async def add_special_hours_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    dto: SpecialHoursCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SpecialHoursResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_MANAGE.value, location_id=location_id
    )
    special = await services.add_special_hours(
        db=db,
        location_id=location_id,
        dto=dto,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=SpecialHoursResponseDTO.model_validate(special))


@router.get(
    "/businesses/{business_id}/locations/{location_id}/special-hours",
    response_model=StandardResponseEnvelope[list[SpecialHoursResponseDTO]],
    summary="List Branch Special Hours & Holiday Closures",
)
async def list_special_hours_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRANCH_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SpecialHoursResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRANCH_VIEW.value, location_id=location_id
    )
    specials = await services.list_special_hours(
        db=db,
        location_id=location_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(
        data=[SpecialHoursResponseDTO.model_validate(s) for s in specials]
    )


# ── Products and Services Catalogue Endpoints ─────────────────────────────────


@router.post(
    "/businesses/{business_id}/product-categories",
    response_model=StandardResponseEnvelope[ProductCategoryResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Catalogue Product Category",
)
async def create_product_category_endpoint(
    business_id: uuid.UUID,
    dto: ProductCategoryCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ProductCategoryResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_MANAGE.value
    )
    cat = await services.create_product_category(
        db=db, business_id=business_id, dto=dto, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=ProductCategoryResponseDTO.model_validate(cat))


@router.get(
    "/businesses/{business_id}/product-categories",
    response_model=StandardResponseEnvelope[list[ProductCategoryResponseDTO]],
    summary="List Catalogue Product Categories",
)
async def list_product_categories_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ProductCategoryResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_VIEW.value
    )
    cats = await services.list_product_categories(
        db=db, business_id=business_id, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(
        data=[ProductCategoryResponseDTO.model_validate(c) for c in cats]
    )


@router.post(
    "/businesses/{business_id}/products",
    response_model=StandardResponseEnvelope[ProductResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Catalogue Product or Service",
)
async def create_product_endpoint(
    business_id: uuid.UUID,
    dto: ProductCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ProductResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_MANAGE.value
    )
    prod = await services.create_product(
        db=db, business_id=business_id, dto=dto, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=ProductResponseDTO.model_validate(prod))


@router.get(
    "/businesses/{business_id}/products",
    response_model=StandardResponseEnvelope[list[ProductResponseDTO]],
    summary="List Catalogue Products and Services",
)
async def list_products_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    category_id: uuid.UUID | None = Query(None),
    item_type: CatalogueItemType | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> StandardResponseEnvelope[list[ProductResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_VIEW.value
    )
    prods, total = await services.list_products(
        db=db,
        business_id=business_id,
        category_id=category_id,
        item_type=item_type,
        organization_id=tenant_context.organization.id,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[ProductResponseDTO.model_validate(p) for p in prods],
        meta={"total": total, "limit": limit, "offset": offset},
    )


@router.post(
    "/businesses/{business_id}/services",
    response_model=StandardResponseEnvelope[ProductResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Business Service Item",
)
async def create_service_endpoint(
    business_id: uuid.UUID,
    dto: ProductCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ProductResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_MANAGE.value
    )
    dto.item_type = CatalogueItemType.SERVICE
    prod = await services.create_product(
        db=db, business_id=business_id, dto=dto, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=ProductResponseDTO.model_validate(prod))


@router.get(
    "/businesses/{business_id}/services",
    response_model=StandardResponseEnvelope[list[ProductResponseDTO]],
    summary="List Business Services",
)
async def list_services_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    category_id: uuid.UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> StandardResponseEnvelope[list[ProductResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_VIEW.value
    )
    prods, total = await services.list_products(
        db=db,
        business_id=business_id,
        category_id=category_id,
        item_type=CatalogueItemType.SERVICE,
        organization_id=tenant_context.organization.id,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[ProductResponseDTO.model_validate(p) for p in prods],
        meta={"total": total, "limit": limit, "offset": offset},
    )


@router.get(
    "/businesses/{business_id}/products/{product_id}",
    response_model=StandardResponseEnvelope[ProductResponseDTO],
    summary="Get Catalogue Product / Service by ID",
)
async def get_product_endpoint(
    business_id: uuid.UUID,
    product_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ProductResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_VIEW.value
    )
    prod = await services.get_product(
        db=db,
        product_id=product_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=ProductResponseDTO.model_validate(prod))


@router.patch(
    "/businesses/{business_id}/products/{product_id}",
    response_model=StandardResponseEnvelope[ProductResponseDTO],
    summary="Update Catalogue Product or Service",
)
async def update_product_endpoint(
    business_id: uuid.UUID,
    product_id: uuid.UUID,
    dto: ProductUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ProductResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_MANAGE.value
    )
    prod = await services.update_product(
        db=db,
        product_id=product_id,
        dto=dto,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=ProductResponseDTO.model_validate(prod))


@router.delete(
    "/businesses/{business_id}/products/{product_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Delete Catalogue Product or Service",
)
async def delete_product_endpoint(
    business_id: uuid.UUID,
    product_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.CATALOGUE_MANAGE.value
    )
    await services.delete_product(
        db=db,
        product_id=product_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data={"status": "Catalogue item deleted successfully"})


@router.put(
    "/businesses/{business_id}/locations/{location_id}/products/{product_id}/override",
    response_model=StandardResponseEnvelope[BranchProductOverrideResponseDTO],
    summary="Set Branch Product Price or Availability Override",
)
async def set_branch_override_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    product_id: uuid.UUID,
    dto: BranchProductOverrideDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BranchProductOverrideResponseDTO]:
    await services.authorize_business_access(
        db,
        tenant_context,
        business_id,
        Permission.CATALOGUE_MANAGE.value,
        location_id=location_id,
    )
    override = await services.set_branch_product_override(
        db=db,
        location_id=location_id,
        product_id=product_id,
        dto=dto,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=BranchProductOverrideResponseDTO.model_validate(override))


@router.get(
    "/businesses/{business_id}/locations/{location_id}/products",
    response_model=StandardResponseEnvelope[list[BranchProductResolvedDTO]],
    summary="List Branch Catalogue with Local Price & Availability Overrides Applied",
)
async def list_branch_products_endpoint(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.CATALOGUE_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[BranchProductResolvedDTO]]:
    await services.authorize_business_access(
        db,
        tenant_context,
        business_id,
        Permission.CATALOGUE_VIEW.value,
        location_id=location_id,
    )
    resolved = await services.list_branch_products(
        db=db,
        business_id=business_id,
        location_id=location_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=resolved)


# ── Brand Profile and Brand Assets Endpoints ──────────────────────────────────


@router.get(
    "/businesses/{business_id}/brand",
    response_model=StandardResponseEnvelope[BrandProfileResponseDTO],
    summary="Get Business Brand Profile (Customer Brand)",
)
async def get_brand_profile_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandProfileResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRAND_VIEW.value
    )
    profile = await services.get_brand_profile(
        db=db, business_id=business_id, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=BrandProfileResponseDTO.model_validate(profile))


@router.put(
    "/businesses/{business_id}/brand",
    response_model=StandardResponseEnvelope[BrandProfileResponseDTO],
    summary="Update Business Brand Profile",
)
async def update_brand_profile_endpoint(
    business_id: uuid.UUID,
    dto: BrandProfileUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandProfileResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRAND_MANAGE.value
    )
    profile = await services.update_brand_profile(
        db=db,
        business_id=business_id,
        dto=dto,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=BrandProfileResponseDTO.model_validate(profile))


@router.post(
    "/businesses/{business_id}/brand/assets",
    response_model=StandardResponseEnvelope[BrandAssetResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Upload / Register Business Brand Asset",
)
async def create_brand_asset_endpoint(
    business_id: uuid.UUID,
    dto: BrandAssetCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BrandAssetResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRAND_MANAGE.value
    )
    asset = await services.create_brand_asset(
        db=db, business_id=business_id, dto=dto, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=BrandAssetResponseDTO.model_validate(asset))


@router.get(
    "/businesses/{business_id}/brand/assets",
    response_model=StandardResponseEnvelope[list[BrandAssetResponseDTO]],
    summary="List Business Brand Assets",
)
async def list_brand_assets_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    asset_type: AssetType | None = Query(None),
) -> StandardResponseEnvelope[list[BrandAssetResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRAND_VIEW.value
    )
    assets = await services.list_brand_assets(
        db=db,
        business_id=business_id,
        asset_type=asset_type,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=[BrandAssetResponseDTO.model_validate(a) for a in assets])


@router.delete(
    "/businesses/{business_id}/brand/assets/{asset_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Delete Brand Asset",
)
async def delete_brand_asset_endpoint(
    business_id: uuid.UUID,
    asset_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BRAND_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BRAND_MANAGE.value
    )
    await services.delete_brand_asset(
        db=db,
        asset_id=asset_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data={"status": "Brand asset deleted successfully"})


# ── Business Member Assignments Endpoints ─────────────────────────────────────


@router.post(
    "/businesses/{business_id}/members",
    response_model=StandardResponseEnvelope[MemberAssignmentResponseDTO],
    summary="Assign User to Business or Branch",
)
async def assign_member_endpoint(
    business_id: uuid.UUID,
    dto: MemberAssignRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MemberAssignmentResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_MANAGE.value
    )
    assignment = await services.assign_member(
        db=db,
        business_id=business_id,
        dto=dto,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=MemberAssignmentResponseDTO.model_validate(assignment))


@router.get(
    "/businesses/{business_id}/members",
    response_model=StandardResponseEnvelope[list[MemberAssignmentResponseDTO]],
    summary="List Business and Branch Members",
)
async def list_members_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    location_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[MemberAssignmentResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_VIEW.value, location_id=location_id
    )
    members = await services.list_members(
        db=db,
        business_id=business_id,
        location_id=location_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(
        data=[MemberAssignmentResponseDTO.model_validate(m) for m in members]
    )


@router.delete(
    "/businesses/{business_id}/members/{assignment_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Remove Member Assignment",
)
async def remove_member_endpoint(
    business_id: uuid.UUID,
    assignment_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_MANAGE.value
    )
    await services.remove_member(
        db=db,
        assignment_id=assignment_id,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data={"status": "Member assignment deactivated successfully"})


# ── Business Verification Lifecycle Endpoints ─────────────────────────────────


@router.post(
    "/businesses/{business_id}/verification",
    response_model=StandardResponseEnvelope[VerificationResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Submit Business Verification Request",
)
async def submit_verification_endpoint(
    business_id: uuid.UUID,
    dto: VerificationSubmitRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.VERIFICATION_SUBMIT.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[VerificationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.VERIFICATION_SUBMIT.value
    )
    req = await services.submit_verification(
        db=db,
        business_id=business_id,
        dto=dto,
        current_user_id=tenant_context.user.id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=VerificationResponseDTO.model_validate(req))


@router.post(
    "/businesses/{business_id}/verification/review",
    response_model=StandardResponseEnvelope[VerificationResponseDTO],
    summary="Admin Review Verification Request (VERIFIED / REJECTED)",
)
async def review_verification_endpoint(
    business_id: uuid.UUID,
    dto: VerificationReviewRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.VERIFICATION_REVIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[VerificationResponseDTO]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.VERIFICATION_REVIEW.value
    )
    req = await services.review_verification(
        db=db,
        business_id=business_id,
        dto=dto,
        current_admin_id=tenant_context.user.id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(data=VerificationResponseDTO.model_validate(req))


@router.get(
    "/businesses/{business_id}/verification/history",
    response_model=StandardResponseEnvelope[list[VerificationHistoryResponseDTO]],
    summary="List Business Verification Transition History",
)
async def list_verification_history_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[VerificationHistoryResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_VIEW.value
    )
    history = await services.list_verification_history(
        db=db, business_id=business_id, organization_id=tenant_context.organization.id
    )
    return StandardResponseEnvelope(
        data=[VerificationHistoryResponseDTO.model_validate(h) for h in history]
    )


# ── External Platform Integration Placeholders & Audit Logs ───────────────────


@router.put(
    "/businesses/{business_id}/integrations",
    response_model=StandardResponseEnvelope[IntegrationPlaceholderResponseDTO],
    summary="Register External Platform Integration Placeholder (No Tokens)",
)
async def upsert_integration_placeholder_endpoint(
    business_id: uuid.UUID,
    dto: IntegrationPlaceholderUpsertDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IntegrationPlaceholderResponseDTO]:
    await services.authorize_business_access(
        db,
        tenant_context,
        business_id,
        Permission.BUSINESS_MANAGE.value,
        location_id=dto.location_id,
    )
    record = await services.upsert_integration_placeholder(
        db=db,
        business_id=business_id,
        dto=dto,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
    )
    return StandardResponseEnvelope(data=IntegrationPlaceholderResponseDTO.model_validate(record))


@router.get(
    "/businesses/{business_id}/integrations",
    response_model=StandardResponseEnvelope[list[IntegrationPlaceholderResponseDTO]],
    summary="List External Platform Integration Readiness Metadata",
)
async def list_integration_placeholders_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BUSINESS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    location_id: uuid.UUID | None = Query(None),
) -> StandardResponseEnvelope[list[IntegrationPlaceholderResponseDTO]]:
    allowed_location_ids = await services.authorize_business_access(
        db, tenant_context, business_id, Permission.BUSINESS_VIEW.value, location_id=location_id
    )
    records = await services.list_integration_placeholders(
        db=db,
        business_id=business_id,
        location_id=location_id,
        organization_id=tenant_context.organization.id,
        allowed_location_ids=allowed_location_ids,
    )
    return StandardResponseEnvelope(
        data=[IntegrationPlaceholderResponseDTO.model_validate(r) for r in records]
    )


@router.get(
    "/businesses/{business_id}/audit-logs",
    response_model=StandardResponseEnvelope[list[BusinessAuditLogResponseDTO]],
    summary="List Business Audit Events",
)
async def list_business_audit_logs_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AUDIT_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> StandardResponseEnvelope[list[BusinessAuditLogResponseDTO]]:
    await services.authorize_business_access(
        db, tenant_context, business_id, Permission.AUDIT_READ.value
    )
    logs = await services.list_business_audit_logs(
        db=db,
        business_id=business_id,
        organization_id=tenant_context.organization.id,
        limit=limit,
        offset=offset,
    )
    return StandardResponseEnvelope(
        data=[BusinessAuditLogResponseDTO.model_validate(entry) for entry in logs]
    )
