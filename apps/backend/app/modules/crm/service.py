"""Core CRM Services: Settings, Companies, Contacts, Duplicates, Merging, Consent, Leads & Assignment."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import asc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import (
    ListQueryParams,
    PaginationMeta,
    build_pagination_meta,
    resolve_sort_expressions,
)
from app.core.authorization import Permission, PermissionDeniedException
from app.core.entitlements import EntitlementDeniedException, check_entitlement
from app.core.exceptions import ConflictException, ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.business.services import (
    authorize_business_access,
    literal_search_pattern,
    search_business_scope,
    search_scope_filter,
)
from app.modules.crm.models import (
    DEFAULT_AI_CAPABILITIES,
    DEFAULT_LIFECYCLE_STAGES,
    CrmActivity,
    CrmAuditLog,
    CrmCompany,
    CrmConsentRecord,
    CrmContact,
    CrmCustomFieldDefinition,
    CrmLead,
    CrmLeadAssignmentRule,
    CrmLeadSource,
    CrmLeadStatus,
    CrmLifecycleHistory,
    CrmLifecycleStage,
    CrmMergeHistory,
    CrmOpportunity,
    CrmScoringRule,
    CrmSettings,
    CrmTag,
)
from app.modules.crm.schemas import (
    CrmAssignmentRuleCreateDTO,
    CrmCompanyCreateDTO,
    CrmCompanyDTO,
    CrmCompanyUpdateDTO,
    CrmConsentRecordCreateDTO,
    CrmContactCreateDTO,
    CrmContactDTO,
    CrmContactMergeRequestDTO,
    CrmContactUpdateDTO,
    CrmCustomFieldCreateDTO,
    CrmDuplicateCandidateDTO,
    CrmLeadConvertRequestDTO,
    CrmLeadCreateDTO,
    CrmLeadDTO,
    CrmLeadSourceCreateDTO,
    CrmLeadUpdateDTO,
    CrmLifecycleStageUpsertDTO,
    CrmScoringRuleCreateDTO,
    CrmSettingsUpdateDTO,
    CrmTagCreateDTO,
)
from app.modules.crm.scoring import compute_lead_score
from app.modules.crm.validators import (
    normalize_email,
    normalize_phone_e164,
    redact_contact_pii,
    redact_lead_pii,
    slugify_tag,
    source_capability_status,
    validate_safe_https_url,
)
from app.modules.tenancy.models import TeamMembership


async def ensure_crm_entitlement(
    db: AsyncSession, org_id: uuid.UUID, feature_key: str = "crm.enabled"
) -> None:
    decision = await check_entitlement(db, organization_id=org_id, feature_key=feature_key)
    if not decision.is_allowed:
        raise EntitlementDeniedException(decision.code, decision.message, feature_key)


def record_crm_audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        CrmAuditLog(
            id=uuid.uuid4(),
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )


def emit_crm_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    event_type: str,
    facts: dict[str, Any],
) -> None:
    if not business_id:
        return
    from app.common.events import EVENT_TYPES, stage_business_event

    if event_type not in EVENT_TYPES:
        return
    safe_facts = {"business_id": str(business_id), **facts}
    stage_business_event(
        db,
        organization_id=organization_id,
        business_id=business_id,
        event_type=event_type,
        facts=safe_facts,
    )


async def get_or_create_crm_settings(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> CrmSettings:
    row = (
        await db.execute(select(CrmSettings).where(CrmSettings.organization_id == organization_id))
    ).scalar_one_or_none()
    if row is None:
        row = CrmSettings(
            id=uuid.uuid4(),
            organization_id=organization_id,
            ai_capabilities_json=dict(DEFAULT_AI_CAPABILITIES),
        )
        db.add(row)
        await db.flush()
    return row


async def ensure_default_lifecycle_stages(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> list[CrmLifecycleStage]:
    existing = list(
        (
            await db.execute(
                select(CrmLifecycleStage)
                .where(CrmLifecycleStage.organization_id == organization_id)
                .order_by(CrmLifecycleStage.display_order.asc())
            )
        )
        .scalars()
        .all()
    )
    if existing:
        return existing
    rows: list[CrmLifecycleStage] = []
    for key, name, order in DEFAULT_LIFECYCLE_STAGES:
        row = CrmLifecycleStage(
            id=uuid.uuid4(),
            organization_id=organization_id,
            stage_key=key,
            display_name=name,
            display_order=order,
            is_system=True,
            is_active=True,
        )
        db.add(row)
        rows.append(row)
    await db.flush()
    return rows


async def update_crm_settings(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmSettingsUpdateDTO
) -> CrmSettings:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SETTINGS_MANAGE.value)
    row = await get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    for field, value in dto.model_dump(exclude_unset=True).items():
        if field == "default_currency" and value is not None:
            setattr(row, field, value.upper())
        elif field == "ai_capabilities_json" and value is not None:
            merged = dict(row.ai_capabilities_json or DEFAULT_AI_CAPABILITIES)
            merged.update({k: bool(v) for k, v in value.items()})
            row.ai_capabilities_json = merged
        else:
            setattr(row, field, value)
    row.updated_by_user_id = ctx.user.id
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:settings_updated",
        resource_type="crm_settings",
        resource_id=str(row.id),
    )
    await db.commit()
    await db.refresh(row)
    return row


async def upsert_lifecycle_stage(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmLifecycleStageUpsertDTO
) -> CrmLifecycleStage:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SETTINGS_MANAGE.value)
    await ensure_default_lifecycle_stages(db, organization_id=ctx.organization.id)
    row = (
        await db.execute(
            select(CrmLifecycleStage).where(
                CrmLifecycleStage.organization_id == ctx.organization.id,
                CrmLifecycleStage.stage_key == dto.stage_key,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = CrmLifecycleStage(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            stage_key=dto.stage_key,
            display_name=dto.display_name,
            description=dto.description,
            display_order=dto.display_order,
            is_system=False,
            is_active=dto.is_active,
        )
        db.add(row)
    else:
        row.display_name = dto.display_name
        row.description = dto.description
        row.display_order = dto.display_order
        row.is_active = dto.is_active
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:lifecycle_stage_upserted",
        resource_type="crm_lifecycle_stage",
        resource_id=dto.stage_key,
    )
    await db.commit()
    await db.refresh(row)
    return row


async def create_tag(db: AsyncSession, *, ctx: TenantContext, dto: CrmTagCreateDTO) -> CrmTag:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value) and not ctx.has_permission(
        Permission.CRM_CONTACTS_MANAGE.value
    ):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MANAGE.value)
    slug = slugify_tag(dto.name)
    existing = (
        await db.execute(
            select(CrmTag).where(
                CrmTag.organization_id == ctx.organization.id,
                CrmTag.slug == slug,
                CrmTag.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    tag = CrmTag(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        name=dto.name.strip(),
        slug=slug,
        color_hex=dto.color_hex,
        description=dto.description,
    )
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return tag


async def list_tags(db: AsyncSession, *, ctx: TenantContext) -> list[CrmTag]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    return list(
        (
            await db.execute(
                select(CrmTag)
                .where(CrmTag.organization_id == ctx.organization.id, CrmTag.is_deleted.is_(False))
                .order_by(CrmTag.name.asc())
            )
        )
        .scalars()
        .all()
    )


async def create_custom_field(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmCustomFieldCreateDTO
) -> CrmCustomFieldDefinition:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SETTINGS_MANAGE.value)
    existing = (
        await db.execute(
            select(CrmCustomFieldDefinition).where(
                CrmCustomFieldDefinition.organization_id == ctx.organization.id,
                CrmCustomFieldDefinition.entity_type == dto.entity_type,
                CrmCustomFieldDefinition.field_key == dto.field_key,
                CrmCustomFieldDefinition.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictException(
            f"Custom field '{dto.field_key}' already exists for {dto.entity_type}."
        )
    row = CrmCustomFieldDefinition(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        entity_type=dto.entity_type,
        field_key=dto.field_key,
        label=dto.label.strip(),
        field_type=dto.field_type,
        options_json=dto.options_json,
        is_required=dto.is_required,
        display_order=dto.display_order,
    )
    db.add(row)
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:custom_field_created",
        resource_type="crm_custom_field",
        resource_id=dto.field_key,
    )
    await db.commit()
    await db.refresh(row)
    return row


async def list_custom_fields(
    db: AsyncSession, *, ctx: TenantContext, entity_type: str | None = None
) -> list[CrmCustomFieldDefinition]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmCustomFieldDefinition).where(
        CrmCustomFieldDefinition.organization_id == ctx.organization.id,
        CrmCustomFieldDefinition.is_deleted.is_(False),
        CrmCustomFieldDefinition.is_active.is_(True),
    )
    if entity_type:
        stmt = stmt.where(CrmCustomFieldDefinition.entity_type == entity_type.upper())
    return list(
        (await db.execute(stmt.order_by(CrmCustomFieldDefinition.display_order.asc())))
        .scalars()
        .all()
    )


# ── Companies ─────────────────────────────────────────────────────────────────


async def create_company(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmCompanyCreateDTO
) -> CrmCompany:
    if not ctx.has_permission(Permission.CRM_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MANAGE.value)
    if dto.business_id:
        await authorize_business_access(
            db, ctx, dto.business_id, Permission.CRM_CONTACTS_MANAGE.value, dto.location_id
        )
    row = CrmCompany(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        owner_user_id=dto.owner_user_id or ctx.user.id,
        name=dto.name.strip(),
        domain=dto.domain.strip().lower() if dto.domain else None,
        industry=dto.industry,
        website=validate_safe_https_url(dto.website),
        phone=dto.phone,
        email=normalize_email(dto.email),
        address_line1=dto.address_line1,
        city=dto.city,
        state=dto.state,
        country=dto.country,
        region=dto.region,
        postal_code=dto.postal_code,
        employee_count=dto.employee_count,
        annual_revenue_cents=dto.annual_revenue_cents,
        currency=dto.currency.upper(),
        tags_json=dto.tags_json,
        custom_fields_json=dto.custom_fields_json,
        notes=dto.notes,
    )
    db.add(row)
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:company_created",
        resource_type="crm_company",
        resource_id=str(row.id),
    )
    await db.commit()
    await db.refresh(row)
    return row


async def list_companies(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    business_id: uuid.UUID | None = None,
    status: str | None = None,
) -> tuple[list[CrmCompanyDTO], PaginationMeta]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmCompany).where(
        CrmCompany.organization_id == ctx.organization.id,
        CrmCompany.is_deleted.is_(False),
    )
    if business_id:
        await authorize_business_access(db, ctx, business_id, Permission.CRM_VIEW.value)
        stmt = stmt.where(CrmCompany.business_id == business_id)
    if ctx.is_agency_delegate and ctx.restricted_business_ids:
        allowed_biz = [uuid.UUID(str(b)) for b in ctx.restricted_business_ids]
        stmt = stmt.where(
            or_(CrmCompany.business_id.in_(allowed_biz), CrmCompany.business_id.is_(None))
        )
    if status:
        stmt = stmt.where(CrmCompany.status == status.upper())
    if query.search:
        pat = f"%{query.search.strip()}%"
        stmt = stmt.where(
            or_(
                CrmCompany.name.ilike(pat),
                CrmCompany.domain.ilike(pat),
                CrmCompany.industry.ilike(pat),
            )
        )

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        allowed_columns={
            "created_at": CrmCompany.created_at,
            "name": CrmCompany.name,
            "annual_revenue_cents": CrmCompany.annual_revenue_cents,
        },
        default_sort=("created_at", "desc"),
    )
    rows = list(
        (await db.execute(stmt.order_by(*order_exprs).offset(query.offset).limit(query.page_size)))
        .scalars()
        .all()
    )
    meta = build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=primary_sort,
        sort_order=primary_dir,
    )
    return [CrmCompanyDTO.model_validate(r) for r in rows], meta


async def update_company(
    db: AsyncSession, *, ctx: TenantContext, company_id: uuid.UUID, dto: CrmCompanyUpdateDTO
) -> CrmCompany:
    if not ctx.has_permission(Permission.CRM_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MANAGE.value)
    row = (
        await db.execute(
            select(CrmCompany).where(
                CrmCompany.id == company_id,
                CrmCompany.organization_id == ctx.organization.id,
                CrmCompany.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CrmCompany", str(company_id))
    if row.business_id:
        await authorize_business_access(
            db, ctx, row.business_id, Permission.CRM_CONTACTS_MANAGE.value
        )
    data = dto.model_dump(exclude_unset=True)
    if "website" in data:
        data["website"] = validate_safe_https_url(data["website"])
    if "email" in data:
        data["email"] = normalize_email(data["email"])
    for k, v in data.items():
        setattr(row, k, v)
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:company_updated",
        resource_type="crm_company",
        resource_id=str(row.id),
    )
    await db.commit()
    await db.refresh(row)
    return row


# ── Contacts, Duplicates, Merge & Consent ─────────────────────────────────────


def serialize_contact(row: CrmContact, *, ctx: TenantContext) -> CrmContactDTO:
    allow_pii = ctx.has_permission(Permission.CRM_CONTACTS_PII_VIEW.value)
    raw = CrmContactDTO.model_validate(row).model_dump()
    redacted = redact_contact_pii(raw, allow_pii=allow_pii)
    return CrmContactDTO(**redacted)


async def _get_contact_or_404(
    db: AsyncSession, *, ctx: TenantContext, contact_id: uuid.UUID
) -> CrmContact:
    row = (
        await db.execute(
            select(CrmContact).where(
                CrmContact.id == contact_id,
                CrmContact.organization_id == ctx.organization.id,
                CrmContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CrmContact", str(contact_id))
    if row.business_id and not ctx.allows_business(row.business_id):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    return row


async def create_contact(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    dto: CrmContactCreateDTO,
    commit: bool = True,
) -> CrmContact:
    if not ctx.has_permission(Permission.CRM_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MANAGE.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.enabled")
    if dto.business_id:
        await authorize_business_access(
            db, ctx, dto.business_id, Permission.CRM_CONTACTS_MANAGE.value, dto.location_id
        )

    stages = await ensure_default_lifecycle_stages(db, organization_id=ctx.organization.id)
    stage_obj = next((s for s in stages if s.stage_key == dto.lifecycle_stage_key.upper()), None)

    row = CrmContact(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        company_id=dto.company_id,
        owner_user_id=dto.owner_user_id or ctx.user.id,
        inbox_contact_id=dto.inbox_contact_id,
        whatsapp_contact_id=dto.whatsapp_contact_id,
        lifecycle_stage_id=stage_obj.id if stage_obj else None,
        full_name=dto.full_name.strip(),
        first_name=dto.first_name,
        last_name=dto.last_name,
        email=normalize_email(dto.email),
        secondary_emails_json=[normalize_email(e) for e in dto.secondary_emails_json if e],
        phone_e164=normalize_phone_e164(dto.phone_e164),
        secondary_phones_json=[normalize_phone_e164(p) for p in dto.secondary_phones_json if p],
        company_name=dto.company_name,
        job_title=dto.job_title,
        address_line1=dto.address_line1,
        city=dto.city,
        state=dto.state,
        country=dto.country,
        region=dto.region,
        postal_code=dto.postal_code,
        contact_source=dto.contact_source,
        lifecycle_stage_key=dto.lifecycle_stage_key.upper(),
        customer_status=dto.customer_status.upper(),
        tags_json=dto.tags_json,
        custom_fields_json=dto.custom_fields_json,
        communication_preferences_json=dto.communication_preferences_json,
        consent_status=dto.consent_status,
        do_not_contact=dto.do_not_contact,
    )
    db.add(row)
    await db.flush()

    db.add(
        CrmLifecycleHistory(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            contact_id=row.id,
            from_stage_key=None,
            to_stage_key=row.lifecycle_stage_key,
            actor_user_id=ctx.user.id,
            trigger_source="CREATED",
        )
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:contact_created",
        resource_type="crm_contact",
        resource_id=str(row.id),
    )
    emit_crm_event(
        db,
        organization_id=ctx.organization.id,
        business_id=row.business_id,
        event_type="contact.created",
        facts={
            "contact_id": str(row.id),
            "lifecycle_stage": row.lifecycle_stage_key,
            "customer_status": row.customer_status,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    if commit:
        await db.commit()
        await db.refresh(row)
    return row


async def list_contacts(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    business_id: uuid.UUID | None = None,
    lifecycle_stage_key: str | None = None,
    customer_status: str | None = None,
    owner_user_id: uuid.UUID | None = None,
    tag: str | None = None,
    include_archived: bool = False,
) -> tuple[list[CrmContactDTO], PaginationMeta]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmContact).where(
        CrmContact.organization_id == ctx.organization.id,
        CrmContact.is_deleted.is_(False),
        CrmContact.merged_into_contact_id.is_(None),
    )
    if not include_archived:
        stmt = stmt.where(CrmContact.is_archived.is_(False))
    if business_id:
        await authorize_business_access(db, ctx, business_id, Permission.CRM_VIEW.value)
        stmt = stmt.where(CrmContact.business_id == business_id)
    if ctx.is_agency_delegate and ctx.restricted_business_ids:
        allowed_biz = [uuid.UUID(str(b)) for b in ctx.restricted_business_ids]
        stmt = stmt.where(
            or_(CrmContact.business_id.in_(allowed_biz), CrmContact.business_id.is_(None))
        )
    if lifecycle_stage_key:
        stmt = stmt.where(CrmContact.lifecycle_stage_key == lifecycle_stage_key.upper())
    if customer_status:
        stmt = stmt.where(CrmContact.customer_status == customer_status.upper())
    if owner_user_id:
        stmt = stmt.where(CrmContact.owner_user_id == owner_user_id)
    if query.search:
        pat = f"%{query.search.strip()}%"
        search_conds = [CrmContact.full_name.ilike(pat), CrmContact.company_name.ilike(pat)]
        if ctx.has_permission(Permission.CRM_CONTACTS_PII_VIEW.value):
            search_conds.extend([CrmContact.email.ilike(pat), CrmContact.phone_e164.ilike(pat)])
        stmt = stmt.where(or_(*search_conds))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        allowed_columns={
            "created_at": CrmContact.created_at,
            "full_name": CrmContact.full_name,
            "last_interaction_at": CrmContact.last_interaction_at,
            "lifecycle_stage_key": CrmContact.lifecycle_stage_key,
        },
        default_sort=("created_at", "desc"),
    )
    rows = list(
        (await db.execute(stmt.order_by(*order_exprs).offset(query.offset).limit(query.page_size)))
        .scalars()
        .all()
    )
    if tag:
        rows = [r for r in rows if tag in (r.tags_json or [])]
    meta = build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=primary_sort,
        sort_order=primary_dir,
    )
    return [serialize_contact(r, ctx=ctx) for r in rows], meta


async def update_contact(
    db: AsyncSession, *, ctx: TenantContext, contact_id: uuid.UUID, dto: CrmContactUpdateDTO
) -> CrmContact:
    if not ctx.has_permission(Permission.CRM_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MANAGE.value)
    row = await _get_contact_or_404(db, ctx=ctx, contact_id=contact_id)
    if row.business_id:
        await authorize_business_access(
            db, ctx, row.business_id, Permission.CRM_CONTACTS_MANAGE.value
        )

    prev_stage = row.lifecycle_stage_key
    prev_owner = row.owner_user_id
    data = dto.model_dump(exclude_unset=True)
    if "email" in data:
        data["email"] = normalize_email(data["email"])
    if "phone_e164" in data:
        data["phone_e164"] = normalize_phone_e164(data["phone_e164"])
    if "is_archived" in data:
        data["archived_at"] = datetime.now(timezone.utc) if data["is_archived"] else None
    if "lifecycle_stage_key" in data and data["lifecycle_stage_key"]:
        new_stage = data["lifecycle_stage_key"].upper()
        data["lifecycle_stage_key"] = new_stage
        stages = await ensure_default_lifecycle_stages(db, organization_id=ctx.organization.id)
        stage_obj = next((s for s in stages if s.stage_key == new_stage), None)
        if stage_obj:
            row.lifecycle_stage_id = stage_obj.id

    for k, v in data.items():
        setattr(row, k, v)

    if row.lifecycle_stage_key != prev_stage:
        db.add(
            CrmLifecycleHistory(
                id=uuid.uuid4(),
                organization_id=ctx.organization.id,
                contact_id=row.id,
                from_stage_key=prev_stage,
                to_stage_key=row.lifecycle_stage_key,
                actor_user_id=ctx.user.id,
                trigger_source="MANUAL_UPDATE",
            )
        )
        if (
            row.lifecycle_stage_key in {"CUSTOMER", "ACTIVE_CUSTOMER", "REPEAT_CUSTOMER"}
            and not row.converted_to_customer_at
        ):
            row.converted_to_customer_at = datetime.now(timezone.utc)
            row.customer_status = "CUSTOMER"
            emit_crm_event(
                db,
                organization_id=ctx.organization.id,
                business_id=row.business_id,
                event_type="crm.customer_converted",
                facts={"contact_id": str(row.id), "lifecycle_stage": row.lifecycle_stage_key},
            )
        elif row.lifecycle_stage_key in {"INACTIVE", "CHURNED"}:
            row.customer_status = row.lifecycle_stage_key
            emit_crm_event(
                db,
                organization_id=ctx.organization.id,
                business_id=row.business_id,
                event_type="crm.customer_inactive",
                facts={"contact_id": str(row.id), "lifecycle_stage": row.lifecycle_stage_key},
            )
    if row.owner_user_id != prev_owner and row.owner_user_id:
        emit_crm_event(
            db,
            organization_id=ctx.organization.id,
            business_id=row.business_id,
            event_type="crm.contact_assigned",
            facts={"contact_id": str(row.id), "owner_user_id": str(row.owner_user_id)},
        )
    emit_crm_event(
        db,
        organization_id=ctx.organization.id,
        business_id=row.business_id,
        event_type="contact.updated",
        facts={"contact_id": str(row.id), "lifecycle_stage": row.lifecycle_stage_key},
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:contact_updated",
        resource_type="crm_contact",
        resource_id=str(row.id),
    )
    await db.commit()
    await db.refresh(row)
    return row


async def detect_duplicate_contacts(
    db: AsyncSession, *, ctx: TenantContext, contact_id: uuid.UUID | None = None
) -> list[CrmDuplicateCandidateDTO]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    contacts = list(
        (
            await db.execute(
                select(CrmContact)
                .where(
                    CrmContact.organization_id == ctx.organization.id,
                    CrmContact.is_deleted.is_(False),
                    CrmContact.merged_into_contact_id.is_(None),
                )
                .order_by(asc(CrmContact.created_at))
                .limit(500)
            )
        )
        .scalars()
        .all()
    )
    candidates: list[CrmDuplicateCandidateDTO] = []
    seen_pairs: set[tuple[uuid.UUID, uuid.UUID]] = set()
    for i, base in enumerate(contacts):
        if contact_id and base.id != contact_id:
            continue
        for other in contacts[i + 1 :] if not contact_id else contacts:
            if other.id == base.id:
                continue
            pair = (min(base.id, other.id), max(base.id, other.id))
            if pair in seen_pairs:
                continue
            reasons: list[str] = []
            if base.email and other.email and base.email.lower() == other.email.lower():
                reasons.append("Exact email match")
            if base.phone_e164 and other.phone_e164 and base.phone_e164 == other.phone_e164:
                reasons.append("Exact phone match")
            if base.full_name.strip().lower() == other.full_name.strip().lower() and (
                base.company_name
                and other.company_name
                and base.company_name.lower() == other.company_name.lower()
            ):
                reasons.append("Same name & company (manual review required)")
            if reasons:
                seen_pairs.add(pair)
                confidence = "HIGH" if any("Exact" in r for r in reasons) else "MEDIUM"
                candidates.append(
                    CrmDuplicateCandidateDTO(
                        contact_id=base.id,
                        duplicate_contact_id=other.id,
                        full_name=base.full_name,
                        duplicate_full_name=other.full_name,
                        match_reasons=reasons,
                        confidence=confidence,
                    )
                )
    return candidates


async def merge_contacts(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    primary_contact_id: uuid.UUID,
    dto: CrmContactMergeRequestDTO,
) -> CrmContact:
    if not ctx.has_permission(Permission.CRM_CONTACTS_MERGE.value):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MERGE.value)
    if primary_contact_id == dto.duplicate_contact_id:
        raise ValidationException("Cannot merge a contact with itself.")
    primary = await _get_contact_or_404(db, ctx=ctx, contact_id=primary_contact_id)
    dup = await _get_contact_or_404(db, ctx=ctx, contact_id=dto.duplicate_contact_id)

    snapshot = {
        "full_name": dup.full_name,
        "email": dup.email,
        "phone_e164": dup.phone_e164,
        "company_name": dup.company_name,
        "lifecycle_stage_key": dup.lifecycle_stage_key,
    }

    # Merge secondary emails/phones & fill gaps
    sec_emails = set(primary.secondary_emails_json or [])
    if dup.email and dup.email != primary.email:
        if "email" in dto.prefer_duplicate_fields or not primary.email:
            if primary.email:
                sec_emails.add(primary.email)
            primary.email = dup.email
        else:
            sec_emails.add(dup.email)
    primary.secondary_emails_json = sorted(sec_emails)

    sec_phones = set(primary.secondary_phones_json or [])
    if dup.phone_e164 and dup.phone_e164 != primary.phone_e164:
        if "phone_e164" in dto.prefer_duplicate_fields or not primary.phone_e164:
            if primary.phone_e164:
                sec_phones.add(primary.phone_e164)
            primary.phone_e164 = dup.phone_e164
        else:
            sec_phones.add(dup.phone_e164)
    primary.secondary_phones_json = sorted(sec_phones)

    primary.tags_json = sorted(set(primary.tags_json or []) | set(dup.tags_json or []))
    if not primary.company_id and dup.company_id:
        primary.company_id = dup.company_id
    if not primary.inbox_contact_id and dup.inbox_contact_id:
        primary.inbox_contact_id = dup.inbox_contact_id
    if not primary.whatsapp_contact_id and dup.whatsapp_contact_id:
        primary.whatsapp_contact_id = dup.whatsapp_contact_id

    # Re-point related leads, opportunities, activities, consent records
    for model in (CrmLead, CrmOpportunity, CrmActivity, CrmConsentRecord):
        rows = list(
            (
                await db.execute(
                    select(model).where(
                        model.organization_id == ctx.organization.id,
                        model.contact_id == dup.id,
                    )
                )
            )
            .scalars()
            .all()
        )
        for item in rows:
            item.contact_id = primary.id

    dup.merged_into_contact_id = primary.id
    dup.is_archived = True
    dup.archived_at = datetime.now(timezone.utc)

    db.add(
        CrmMergeHistory(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            primary_contact_id=primary.id,
            merged_contact_id=dup.id,
            merged_snapshot_json=snapshot,
            actor_user_id=ctx.user.id,
            reason=dto.reason,
        )
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:contacts_merged",
        resource_type="crm_contact",
        resource_id=str(primary.id),
        details={"merged_contact_id": str(dup.id), "reason": dto.reason},
    )
    await db.commit()
    await db.refresh(primary)
    return primary


async def record_consent(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    contact_id: uuid.UUID,
    dto: CrmConsentRecordCreateDTO,
) -> CrmConsentRecord:
    if not ctx.has_permission(Permission.CRM_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_CONTACTS_MANAGE.value)
    contact = await _get_contact_or_404(db, ctx=ctx, contact_id=contact_id)
    rec = CrmConsentRecord(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        contact_id=contact.id,
        channel=dto.channel,
        status=dto.status,
        lawful_basis=dto.lawful_basis,
        source=dto.source,
        proof_reference=dto.proof_reference,
        recorded_by_user_id=ctx.user.id,
        expires_at=dto.expires_at,
    )
    db.add(rec)
    if dto.channel in {"MARKETING", "EMAIL", "WHATSAPP"}:
        contact.consent_status = dto.status
        prefs = dict(contact.communication_preferences_json or {})
        if dto.channel == "EMAIL":
            prefs["email"] = dto.status == "OPTED_IN"
        elif dto.channel == "WHATSAPP":
            prefs["whatsapp"] = dto.status == "OPTED_IN"
        contact.communication_preferences_json = prefs
        if dto.status in {"OPTED_OUT", "REVOKED"} and dto.channel == "MARKETING":
            contact.do_not_contact = True
        elif dto.status == "OPTED_IN":
            contact.do_not_contact = False

    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:consent_recorded",
        resource_type="crm_contact",
        resource_id=str(contact.id),
        details={"channel": dto.channel, "status": dto.status},
    )
    await db.commit()
    await db.refresh(rec)
    return rec


# ── Lead Sources, Assignment, Scoring Rules & Leads ───────────────────────────


async def create_lead_source(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmLeadSourceCreateDTO
) -> CrmLeadSource:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value) and not ctx.has_permission(
        Permission.CRM_LEADS_MANAGE.value
    ):
        raise PermissionDeniedException(Permission.CRM_LEADS_MANAGE.value)
    existing = (
        await db.execute(
            select(CrmLeadSource).where(
                CrmLeadSource.organization_id == ctx.organization.id,
                CrmLeadSource.source_key == dto.source_key.upper(),
                CrmLeadSource.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictException(f"Lead source '{dto.source_key}' already exists.")
    row = CrmLeadSource(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        name=dto.name.strip(),
        source_key=dto.source_key.upper(),
        channel_type=dto.channel_type,
        provider_key=dto.provider_key,
        external_form_id=dto.external_form_id,
        default_owner_user_id=dto.default_owner_user_id,
        default_score=dto.default_score,
        capability_status=source_capability_status(dto.channel_type),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_lead_sources(db: AsyncSession, *, ctx: TenantContext) -> list[CrmLeadSource]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    return list(
        (
            await db.execute(
                select(CrmLeadSource)
                .where(
                    CrmLeadSource.organization_id == ctx.organization.id,
                    CrmLeadSource.is_deleted.is_(False),
                )
                .order_by(CrmLeadSource.name.asc())
            )
        )
        .scalars()
        .all()
    )


async def create_assignment_rule(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmAssignmentRuleCreateDTO
) -> CrmLeadAssignmentRule:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SETTINGS_MANAGE.value)
    row = CrmLeadAssignmentRule(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        name=dto.name.strip(),
        priority=dto.priority,
        source_key=dto.source_key.upper() if dto.source_key else None,
        platform=dto.platform.lower() if dto.platform else None,
        region=dto.region,
        strategy=dto.strategy,
        target_user_id=dto.target_user_id,
        target_team_id=dto.target_team_id,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def _resolve_auto_owner(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    source_key: str,
    platform: str | None,
) -> uuid.UUID | None:
    rules = list(
        (
            await db.execute(
                select(CrmLeadAssignmentRule)
                .where(
                    CrmLeadAssignmentRule.organization_id == organization_id,
                    CrmLeadAssignmentRule.is_active.is_(True),
                    CrmLeadAssignmentRule.is_deleted.is_(False),
                )
                .order_by(CrmLeadAssignmentRule.priority.asc())
            )
        )
        .scalars()
        .all()
    )
    for rule in rules:
        if rule.business_id and business_id and rule.business_id != business_id:
            continue
        if rule.location_id and location_id and rule.location_id != location_id:
            continue
        if rule.source_key and rule.source_key.upper() != source_key.upper():
            continue
        if rule.platform and (platform or "").lower() != rule.platform.lower():
            continue
        if rule.strategy == "DIRECT_OWNER" and rule.target_user_id:
            return rule.target_user_id
        if rule.strategy in {"ROUND_ROBIN", "TEAM"} and rule.target_team_id:
            members = list(
                (
                    await db.execute(
                        select(TeamMembership.user_id)
                        .where(TeamMembership.team_id == rule.target_team_id)
                        .order_by(TeamMembership.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            if members:
                idx = rule.last_assigned_index % len(members)
                rule.last_assigned_index += 1
                return members[idx]
        if rule.target_user_id:
            return rule.target_user_id
    return None


async def create_scoring_rule(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmScoringRuleCreateDTO
) -> CrmScoringRule:
    if not ctx.has_permission(Permission.CRM_SETTINGS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SETTINGS_MANAGE.value)
    row = CrmScoringRule(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        name=dto.name.strip(),
        rule_type=dto.rule_type,
        field_key=dto.field_key.strip(),
        operator=dto.operator,
        expected_value=dto.expected_value,
        score_delta=dto.score_delta,
        priority=dto.priority,
        description=dto.description,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def list_scoring_rules(db: AsyncSession, *, ctx: TenantContext) -> list[CrmScoringRule]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    return list(
        (
            await db.execute(
                select(CrmScoringRule)
                .where(
                    CrmScoringRule.organization_id == ctx.organization.id,
                    CrmScoringRule.is_deleted.is_(False),
                )
                .order_by(CrmScoringRule.priority.asc())
            )
        )
        .scalars()
        .all()
    )


def serialize_lead(row: CrmLead, *, ctx: TenantContext) -> CrmLeadDTO:
    allow_pii = ctx.has_permission(Permission.CRM_CONTACTS_PII_VIEW.value)
    raw = CrmLeadDTO.model_validate(row).model_dump()
    redacted = redact_lead_pii(raw, allow_pii=allow_pii)
    return CrmLeadDTO(**redacted)


async def create_lead(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    dto: CrmLeadCreateDTO,
    idempotency_key: str | None = None,
    commit: bool = True,
) -> CrmLead:
    if not ctx.has_permission(Permission.CRM_LEADS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_LEADS_MANAGE.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.enabled")
    if dto.business_id:
        await authorize_business_access(
            db, ctx, dto.business_id, Permission.CRM_LEADS_MANAGE.value, dto.location_id
        )

    if idempotency_key:
        existing = (
            await db.execute(
                select(CrmLead).where(
                    CrmLead.organization_id == ctx.organization.id,
                    CrmLead.idempotency_key == idempotency_key,
                    CrmLead.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    email = normalize_email(dto.email)
    phone = normalize_phone_e164(dto.phone_e164)
    settings_row = await get_or_create_crm_settings(db, organization_id=ctx.organization.id)

    src = (
        await db.execute(
            select(CrmLeadSource).where(
                CrmLeadSource.organization_id == ctx.organization.id,
                CrmLeadSource.source_key == dto.source_key.upper(),
                CrmLeadSource.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()

    contact_id = dto.contact_id
    if not contact_id and dto.create_contact_if_missing:
        # Match existing contact conservatively by exact email or phone first
        matched = None
        if email:
            matched = (
                await db.execute(
                    select(CrmContact).where(
                        CrmContact.organization_id == ctx.organization.id,
                        CrmContact.email == email,
                        CrmContact.is_deleted.is_(False),
                        CrmContact.merged_into_contact_id.is_(None),
                    )
                )
            ).scalar_one_or_none()
        if matched is None and phone:
            matched = (
                await db.execute(
                    select(CrmContact).where(
                        CrmContact.organization_id == ctx.organization.id,
                        CrmContact.phone_e164 == phone,
                        CrmContact.is_deleted.is_(False),
                        CrmContact.merged_into_contact_id.is_(None),
                    )
                )
            ).scalar_one_or_none()
        if matched is None:
            if ctx.has_permission(Permission.CRM_CONTACTS_MANAGE.value):
                matched = await create_contact(
                    db,
                    ctx=ctx,
                    dto=CrmContactCreateDTO(
                        business_id=dto.business_id,
                        location_id=dto.location_id,
                        company_id=dto.company_id,
                        owner_user_id=dto.owner_user_id,
                        full_name=dto.full_name,
                        email=email,
                        phone_e164=phone,
                        company_name=dto.company_name,
                        contact_source=dto.source_key.upper(),
                        lifecycle_stage_key="LEAD",
                        consent_status=dto.consent_status,
                        communication_preferences_json=dto.communication_preferences_json,
                    ),
                    commit=False,
                )
        if matched is not None:
            contact_id = matched.id

    owner_id = dto.owner_user_id
    if not owner_id:
        owner_id = await _resolve_auto_owner(
            db,
            organization_id=ctx.organization.id,
            business_id=dto.business_id,
            location_id=dto.location_id,
            source_key=dto.source_key.upper(),
            platform=dto.platform,
        )
    if not owner_id and src and src.default_owner_user_id:
        owner_id = src.default_owner_user_id
    if not owner_id:
        owner_id = ctx.user.id

    lead = CrmLead(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        contact_id=contact_id,
        company_id=dto.company_id,
        lead_source_id=src.id if src else None,
        campaign_id=dto.campaign_id,
        inbox_conversation_id=dto.inbox_conversation_id,
        owner_user_id=owner_id,
        full_name=dto.full_name.strip(),
        email=email,
        phone_e164=phone,
        company_name=dto.company_name,
        source_key=dto.source_key.upper(),
        platform=dto.platform,
        status=dto.status,
        manual_score_override=dto.manual_score_override,
        consent_status=dto.consent_status,
        communication_preferences_json=dto.communication_preferences_json,
        last_activity_at=datetime.now(timezone.utc),
        notes=dto.notes,
        custom_fields_json=dto.custom_fields_json,
        idempotency_key=idempotency_key,
    )
    db.add(lead)
    await db.flush()

    score, breakdown = await compute_lead_score(db, lead=lead, settings_row=settings_row)
    lead.lead_score = score
    lead.score_breakdown_json = breakdown

    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:lead_created",
        resource_type="crm_lead",
        resource_id=str(lead.id),
        details={"source_key": lead.source_key, "lead_score": lead.lead_score},
    )
    emit_crm_event(
        db,
        organization_id=ctx.organization.id,
        business_id=lead.business_id,
        event_type="lead.created",
        facts={
            "lead_id": str(lead.id),
            "contact_id": str(lead.contact_id) if lead.contact_id else None,
            "lead_status": lead.status,
            "lead_score": lead.lead_score,
            "platform": lead.platform,
        },
    )
    if lead.status in {CrmLeadStatus.QUALIFIED.value, CrmLeadStatus.HIGH_PRIORITY.value}:
        emit_crm_event(
            db,
            organization_id=ctx.organization.id,
            business_id=lead.business_id,
            event_type="crm.lead_qualified",
            facts={
                "lead_id": str(lead.id),
                "lead_score": lead.lead_score,
                "lead_status": lead.status,
            },
        )
    if commit:
        await db.commit()
        await db.refresh(lead)
    return lead


async def list_leads(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    business_id: uuid.UUID | None = None,
    status: str | None = None,
    source_key: str | None = None,
    owner_user_id: uuid.UUID | None = None,
    min_score: int | None = None,
) -> tuple[list[CrmLeadDTO], PaginationMeta]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmLead).where(
        CrmLead.organization_id == ctx.organization.id,
        CrmLead.is_deleted.is_(False),
    )
    if business_id:
        await authorize_business_access(db, ctx, business_id, Permission.CRM_VIEW.value)
        stmt = stmt.where(CrmLead.business_id == business_id)
    if ctx.is_agency_delegate and ctx.restricted_business_ids:
        allowed_biz = [uuid.UUID(str(b)) for b in ctx.restricted_business_ids]
        stmt = stmt.where(or_(CrmLead.business_id.in_(allowed_biz), CrmLead.business_id.is_(None)))
    if status:
        stmt = stmt.where(CrmLead.status == status.upper())
    if source_key:
        stmt = stmt.where(CrmLead.source_key == source_key.upper())
    if owner_user_id:
        stmt = stmt.where(CrmLead.owner_user_id == owner_user_id)
    if min_score is not None:
        stmt = stmt.where(CrmLead.lead_score >= min_score)
    if query.search:
        pat = f"%{query.search.strip()}%"
        conds = [
            CrmLead.full_name.ilike(pat),
            CrmLead.company_name.ilike(pat),
            CrmLead.source_key.ilike(pat),
        ]
        if ctx.has_permission(Permission.CRM_CONTACTS_PII_VIEW.value):
            conds.extend([CrmLead.email.ilike(pat), CrmLead.phone_e164.ilike(pat)])
        stmt = stmt.where(or_(*conds))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        allowed_columns={
            "created_at": CrmLead.created_at,
            "lead_score": CrmLead.lead_score,
            "full_name": CrmLead.full_name,
            "status": CrmLead.status,
            "last_activity_at": CrmLead.last_activity_at,
        },
        default_sort=("created_at", "desc"),
    )
    rows = list(
        (await db.execute(stmt.order_by(*order_exprs).offset(query.offset).limit(query.page_size)))
        .scalars()
        .all()
    )
    meta = build_pagination_meta(
        page=query.page,
        page_size=query.page_size,
        total_items=total,
        sort_by=primary_sort,
        sort_order=primary_dir,
    )
    return [serialize_lead(r, ctx=ctx) for r in rows], meta


async def update_lead(
    db: AsyncSession, *, ctx: TenantContext, lead_id: uuid.UUID, dto: CrmLeadUpdateDTO
) -> CrmLead:
    if not ctx.has_permission(Permission.CRM_LEADS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_LEADS_MANAGE.value)
    lead = (
        await db.execute(
            select(CrmLead).where(
                CrmLead.id == lead_id,
                CrmLead.organization_id == ctx.organization.id,
                CrmLead.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if lead is None:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    if lead.business_id:
        await authorize_business_access(
            db, ctx, lead.business_id, Permission.CRM_LEADS_MANAGE.value
        )

    prev_status = lead.status
    prev_score = lead.lead_score
    data = dto.model_dump(exclude_unset=True)
    if "email" in data:
        data["email"] = normalize_email(data["email"])
    if "phone_e164" in data:
        data["phone_e164"] = normalize_phone_e164(data["phone_e164"])
    for k, v in data.items():
        setattr(lead, k, v)
    lead.last_activity_at = datetime.now(timezone.utc)

    settings_row = await get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    new_score, breakdown = await compute_lead_score(db, lead=lead, settings_row=settings_row)
    lead.lead_score = new_score
    lead.score_breakdown_json = breakdown

    if lead.status != prev_status and lead.status in {
        CrmLeadStatus.QUALIFIED.value,
        CrmLeadStatus.HIGH_PRIORITY.value,
    }:
        emit_crm_event(
            db,
            organization_id=ctx.organization.id,
            business_id=lead.business_id,
            event_type="crm.lead_qualified",
            facts={
                "lead_id": str(lead.id),
                "lead_score": lead.lead_score,
                "lead_status": lead.status,
            },
        )
    if lead.lead_score != prev_score:
        emit_crm_event(
            db,
            organization_id=ctx.organization.id,
            business_id=lead.business_id,
            event_type="crm.lead_score_changed",
            facts={"lead_id": str(lead.id), "lead_score": lead.lead_score},
        )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:lead_updated",
        resource_type="crm_lead",
        resource_id=str(lead.id),
    )
    await db.commit()
    await db.refresh(lead)
    return lead


async def convert_lead(
    db: AsyncSession, *, ctx: TenantContext, lead_id: uuid.UUID, dto: CrmLeadConvertRequestDTO
) -> dict[str, Any]:
    if not ctx.has_permission(Permission.CRM_LEADS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_LEADS_MANAGE.value)
    lead = (
        await db.execute(
            select(CrmLead).where(
                CrmLead.id == lead_id,
                CrmLead.organization_id == ctx.organization.id,
                CrmLead.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if lead is None:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    lead.status = CrmLeadStatus.CONVERTED.value
    lead.converted_at = datetime.now(timezone.utc)
    if lead.contact_id:
        contact = await _get_contact_or_404(db, ctx=ctx, contact_id=lead.contact_id)
        prev_stage = contact.lifecycle_stage_key
        contact.lifecycle_stage_key = "OPPORTUNITY" if dto.create_opportunity else "CUSTOMER"
        if not dto.create_opportunity:
            contact.customer_status = "CUSTOMER"
            contact.converted_to_customer_at = datetime.now(timezone.utc)
        db.add(
            CrmLifecycleHistory(
                id=uuid.uuid4(),
                organization_id=ctx.organization.id,
                contact_id=contact.id,
                from_stage_key=prev_stage,
                to_stage_key=contact.lifecycle_stage_key,
                actor_user_id=ctx.user.id,
                trigger_source="LEAD_CONVERTED",
            )
        )

    opportunity_id: uuid.UUID | None = None
    if dto.create_opportunity:
        from app.modules.crm.pipeline_service import create_opportunity
        from app.modules.crm.schemas import CrmOpportunityCreateDTO

        opp = await create_opportunity(
            db,
            ctx=ctx,
            dto=CrmOpportunityCreateDTO(
                business_id=lead.business_id,
                location_id=lead.location_id,
                pipeline_id=dto.pipeline_id,
                contact_id=lead.contact_id,
                company_id=lead.company_id,
                lead_id=lead.id,
                campaign_id=lead.campaign_id,
                owner_user_id=lead.owner_user_id,
                title=dto.opportunity_title or f"{lead.full_name} Opportunity",
                amount_cents=dto.amount_cents,
                currency=dto.currency,
                expected_close_date=dto.expected_close_date,
            ),
            commit=False,
        )
        opportunity_id = opp.id

    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:lead_converted",
        resource_type="crm_lead",
        resource_id=str(lead.id),
        details={"opportunity_id": str(opportunity_id) if opportunity_id else None},
    )
    await db.commit()
    await db.refresh(lead)
    return {
        "lead": serialize_lead(lead, ctx=ctx),
        "opportunity_id": str(opportunity_id) if opportunity_id else None,
    }


async def search_leads_summary(
    db: AsyncSession, *, ctx: TenantContext, q: str, limit: int = 5
) -> list[dict[str, str]]:
    """Return visible leads without exposing contact details in search."""
    scope = await search_business_scope(db, ctx, Permission.CRM_VIEW.value)
    rows = (
        await db.execute(
            select(CrmLead.id, CrmLead.full_name, CrmLead.status)
            .where(
                CrmLead.organization_id == ctx.organization.id,
                CrmLead.is_deleted.is_(False),
                search_scope_filter(scope, CrmLead.business_id, CrmLead.location_id),
                CrmLead.full_name.ilike(literal_search_pattern(q), escape="\\"),
            )
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "type": "lead",
            "title": row.full_name,
            "subtitle": f"Lead • {row.status}",
            "target_tab": "crm",
        }
        for row in rows
    ]
