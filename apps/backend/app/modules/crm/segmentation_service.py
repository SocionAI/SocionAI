"""Dynamic & Static Customer Segmentation Service (Prompt 35 §11)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import (
    ListQueryParams,
    PaginationMeta,
    build_pagination_meta,
    resolve_sort_expressions,
)
from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext
from app.modules.crm.models import (
    CrmContact,
    CrmLead,
    CrmOpportunity,
    CrmSegment,
    CrmSegmentMembershipHistory,
    CrmSegmentMode,
)
from app.modules.crm.schemas import CrmContactDTO, CrmSegmentCreateDTO, CrmSegmentDTO
from app.modules.crm.service import (
    emit_crm_event,
    ensure_crm_entitlement,
    record_crm_audit,
    serialize_contact,
)


def _matches_criteria(
    contact: CrmContact,
    criteria: dict[str, Any],
    *,
    lead_sources_by_contact: dict[uuid.UUID, set[str]],
    campaign_contacts: set[uuid.UUID],
    opp_statuses_by_contact: dict[uuid.UUID, set[str]],
) -> bool:
    if (
        criteria.get("country")
        and (contact.country or "").lower() != str(criteria["country"]).lower()
    ):
        return False
    if criteria.get("region") and (contact.region or "").lower() != str(criteria["region"]).lower():
        return False
    if (
        criteria.get("lifecycle_stage_key")
        and contact.lifecycle_stage_key != str(criteria["lifecycle_stage_key"]).upper()
    ):
        return False
    if (
        criteria.get("customer_status")
        and contact.customer_status != str(criteria["customer_status"]).upper()
    ):
        return False
    if (
        criteria.get("consent_status")
        and contact.consent_status != str(criteria["consent_status"]).upper()
    ):
        return False
    if criteria.get("tag"):
        if str(criteria["tag"]) not in (contact.tags_json or []):
            return False
    if criteria.get("lead_source"):
        src_set = lead_sources_by_contact.get(contact.id, set())
        if (
            str(criteria["lead_source"]).upper() not in src_set
            and contact.contact_source.upper() != str(criteria["lead_source"]).upper()
        ):
            return False
    if criteria.get("has_campaign") and contact.id not in campaign_contacts:
        return False
    if criteria.get("opportunity_status"):
        statuses = opp_statuses_by_contact.get(contact.id, set())
        if str(criteria["opportunity_status"]).upper() not in statuses:
            return False
    if criteria.get("inactive_days"):
        days = int(criteria["inactive_days"])
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        if contact.last_interaction_at and contact.last_interaction_at > cutoff:
            return False
    if criteria.get("custom_fields") and isinstance(criteria["custom_fields"], dict):
        cf = contact.custom_fields_json or {}
        for k, expected in criteria["custom_fields"].items():
            if cf.get(k) != expected:
                return False
    return True


async def evaluate_segment_contacts(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    segment_mode: str,
    criteria: dict[str, Any],
    static_contact_ids: list[str],
) -> list[CrmContact]:
    stmt = select(CrmContact).where(
        CrmContact.organization_id == organization_id,
        CrmContact.is_deleted.is_(False),
        CrmContact.is_archived.is_(False),
        CrmContact.merged_into_contact_id.is_(None),
    )
    if segment_mode == CrmSegmentMode.STATIC.value:
        allowed_ids = []
        for raw in static_contact_ids:
            try:
                allowed_ids.append(uuid.UUID(str(raw)))
            except ValueError:
                continue
        if not allowed_ids:
            return []
        stmt = stmt.where(CrmContact.id.in_(allowed_ids))
        return list((await db.execute(stmt)).scalars().all())

    contacts = list((await db.execute(stmt.limit(2000))).scalars().all())
    leads = list(
        (
            await db.execute(
                select(CrmLead).where(
                    CrmLead.organization_id == organization_id, CrmLead.is_deleted.is_(False)
                )
            )
        )
        .scalars()
        .all()
    )
    opps = list(
        (
            await db.execute(
                select(CrmOpportunity).where(
                    CrmOpportunity.organization_id == organization_id,
                    CrmOpportunity.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    lead_sources_by_contact: dict[uuid.UUID, set[str]] = {}
    campaign_contacts: set[uuid.UUID] = set()
    for ld in leads:
        if ld.contact_id:
            lead_sources_by_contact.setdefault(ld.contact_id, set()).add(ld.source_key.upper())
            if ld.campaign_id:
                campaign_contacts.add(ld.contact_id)
    opp_statuses_by_contact: dict[uuid.UUID, set[str]] = {}
    for op in opps:
        if op.contact_id:
            opp_statuses_by_contact.setdefault(op.contact_id, set()).add(op.status.upper())

    return [
        c
        for c in contacts
        if _matches_criteria(
            c,
            criteria,
            lead_sources_by_contact=lead_sources_by_contact,
            campaign_contacts=campaign_contacts,
            opp_statuses_by_contact=opp_statuses_by_contact,
        )
    ]


async def create_segment(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmSegmentCreateDTO
) -> CrmSegment:
    if not ctx.has_permission(Permission.CRM_SEGMENTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SEGMENTS_MANAGE.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.enabled")
    members = await evaluate_segment_contacts(
        db,
        organization_id=ctx.organization.id,
        segment_mode=dto.segment_mode,
        criteria=dto.criteria_json,
        static_contact_ids=dto.static_contact_ids_json,
    )
    seg = CrmSegment(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        created_by_user_id=ctx.user.id,
        name=dto.name.strip(),
        description=dto.description,
        segment_mode=dto.segment_mode,
        criteria_json=dto.criteria_json,
        static_contact_ids_json=dto.static_contact_ids_json,
        member_count=len(members),
        last_calculated_at=datetime.now(timezone.utc),
    )
    db.add(seg)
    await db.flush()
    for m in members[:500]:
        db.add(
            CrmSegmentMembershipHistory(
                id=uuid.uuid4(),
                organization_id=ctx.organization.id,
                segment_id=seg.id,
                contact_id=m.id,
                action="ADDED",
                reason="INITIAL_CALCULATION",
            )
        )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:segment_created",
        resource_type="crm_segment",
        resource_id=str(seg.id),
    )
    await db.commit()
    await db.refresh(seg)
    return seg


async def list_segments(
    db: AsyncSession, *, ctx: TenantContext, query: ListQueryParams
) -> tuple[list[CrmSegmentDTO], PaginationMeta]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmSegment).where(
        CrmSegment.organization_id == ctx.organization.id, CrmSegment.is_deleted.is_(False)
    )
    if query.search:
        stmt = stmt.where(CrmSegment.name.ilike(f"%{query.search.strip()}%"))
    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        allowed_columns={
            "created_at": CrmSegment.created_at,
            "name": CrmSegment.name,
            "member_count": CrmSegment.member_count,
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
    return [CrmSegmentDTO.model_validate(r) for r in rows], meta


async def recalculate_segment(
    db: AsyncSession, *, ctx: TenantContext, segment_id: uuid.UUID
) -> tuple[CrmSegment, list[CrmContactDTO]]:
    if not ctx.has_permission(Permission.CRM_SEGMENTS_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_SEGMENTS_MANAGE.value)
    seg = await db.get(CrmSegment, segment_id)
    if seg is None or seg.organization_id != ctx.organization.id or seg.is_deleted:
        raise ResourceNotFoundException("CrmSegment", str(segment_id))
    prev_count = seg.member_count
    members = await evaluate_segment_contacts(
        db,
        organization_id=ctx.organization.id,
        segment_mode=seg.segment_mode,
        criteria=seg.criteria_json,
        static_contact_ids=seg.static_contact_ids_json,
    )
    seg.member_count = len(members)
    seg.last_calculated_at = datetime.now(timezone.utc)
    if seg.member_count != prev_count:
        for m in members[:50]:
            db.add(
                CrmSegmentMembershipHistory(
                    id=uuid.uuid4(),
                    organization_id=ctx.organization.id,
                    segment_id=seg.id,
                    contact_id=m.id,
                    action="ADDED",
                    reason="RECALCULATED",
                )
            )
        emit_crm_event(
            db,
            organization_id=ctx.organization.id,
            business_id=seg.business_id,
            event_type="crm.segment_membership_changed",
            facts={"segment_id": str(seg.id), "member_count": seg.member_count},
        )
    await db.commit()
    await db.refresh(seg)
    return seg, [serialize_contact(m, ctx=ctx) for m in members[:100]]
