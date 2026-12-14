"""Sales Pipelines, Stages, Opportunities & Pipeline Analytics Service (Prompt 35 §7)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import (
    ListQueryParams,
    PaginationMeta,
    build_pagination_meta,
    resolve_sort_expressions,
)
from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.business.services import authorize_business_access
from app.modules.crm.models import (
    DEFAULT_PIPELINE_STAGES,
    CrmContact,
    CrmLifecycleHistory,
    CrmOpportunity,
    CrmOpportunityProduct,
    CrmOpportunityStageHistory,
    CrmPipeline,
    CrmPipelineStage,
    CrmPipelineStageType,
)
from app.modules.crm.schemas import (
    CrmOpportunityCreateDTO,
    CrmOpportunityDTO,
    CrmOpportunityMoveStageDTO,
    CrmOpportunityUpdateDTO,
    CrmPipelineCreateDTO,
)
from app.modules.crm.service import emit_crm_event, ensure_crm_entitlement, record_crm_audit


async def ensure_default_pipeline(db: AsyncSession, *, organization_id: uuid.UUID) -> CrmPipeline:
    existing = (
        (
            await db.execute(
                select(CrmPipeline)
                .where(
                    CrmPipeline.organization_id == organization_id,
                    CrmPipeline.is_deleted.is_(False),
                )
                .order_by(CrmPipeline.is_default.desc(), CrmPipeline.created_at.asc())
            )
        )
        .scalars()
        .first()
    )
    if existing is not None:
        return existing

    pipeline = CrmPipeline(
        id=uuid.uuid4(),
        organization_id=organization_id,
        name="Standard Sales Pipeline",
        description="Default multi-stage sales pipeline",
        currency="USD",
        is_default=True,
        is_active=True,
    )
    db.add(pipeline)
    await db.flush()
    for key, name, order, prob, stype, color in DEFAULT_PIPELINE_STAGES:
        db.add(
            CrmPipelineStage(
                id=uuid.uuid4(),
                organization_id=organization_id,
                pipeline_id=pipeline.id,
                name=name,
                stage_key=key,
                display_order=order,
                default_probability=prob,
                stage_type=stype,
                color_hex=color,
                is_active=True,
            )
        )
    await db.flush()
    await db.refresh(pipeline)
    return pipeline


async def create_pipeline(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmPipelineCreateDTO
) -> CrmPipeline:
    if not ctx.has_permission(Permission.CRM_PIPELINES_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_PIPELINES_MANAGE.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.enabled")
    if dto.business_id:
        await authorize_business_access(
            db, ctx, dto.business_id, Permission.CRM_PIPELINES_MANAGE.value
        )
    if dto.is_default:
        existing_defaults = list(
            (
                await db.execute(
                    select(CrmPipeline).where(
                        CrmPipeline.organization_id == ctx.organization.id,
                        CrmPipeline.is_default.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for p in existing_defaults:
            p.is_default = False

    pipeline = CrmPipeline(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        name=dto.name.strip(),
        description=dto.description,
        currency=dto.currency.upper(),
        is_default=dto.is_default,
        is_active=True,
    )
    db.add(pipeline)
    await db.flush()

    if dto.stages:
        for st in dto.stages:
            db.add(
                CrmPipelineStage(
                    id=uuid.uuid4(),
                    organization_id=ctx.organization.id,
                    pipeline_id=pipeline.id,
                    name=st.name.strip(),
                    stage_key=st.stage_key,
                    display_order=st.display_order,
                    default_probability=st.default_probability,
                    stage_type=st.stage_type,
                    color_hex=st.color_hex,
                )
            )
    else:
        for key, name, order, prob, stype, color in DEFAULT_PIPELINE_STAGES:
            db.add(
                CrmPipelineStage(
                    id=uuid.uuid4(),
                    organization_id=ctx.organization.id,
                    pipeline_id=pipeline.id,
                    name=name,
                    stage_key=key,
                    display_order=order,
                    default_probability=prob,
                    stage_type=stype,
                    color_hex=color,
                )
            )

    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:pipeline_created",
        resource_type="crm_pipeline",
        resource_id=str(pipeline.id),
    )
    await db.commit()
    await db.refresh(pipeline)
    return pipeline


async def list_pipelines(db: AsyncSession, *, ctx: TenantContext) -> list[CrmPipeline]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    await ensure_default_pipeline(db, organization_id=ctx.organization.id)
    await db.commit()
    return list(
        (
            await db.execute(
                select(CrmPipeline)
                .where(
                    CrmPipeline.organization_id == ctx.organization.id,
                    CrmPipeline.is_deleted.is_(False),
                )
                .order_by(CrmPipeline.is_default.desc(), CrmPipeline.created_at.asc())
            )
        )
        .scalars()
        .all()
    )


async def create_opportunity(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    dto: CrmOpportunityCreateDTO,
    idempotency_key: str | None = None,
    commit: bool = True,
) -> CrmOpportunity:
    if not ctx.has_permission(Permission.CRM_OPPORTUNITIES_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_OPPORTUNITIES_MANAGE.value)
    if dto.business_id:
        await authorize_business_access(
            db, ctx, dto.business_id, Permission.CRM_OPPORTUNITIES_MANAGE.value, dto.location_id
        )

    if idempotency_key:
        existing = (
            await db.execute(
                select(CrmOpportunity).where(
                    CrmOpportunity.organization_id == ctx.organization.id,
                    CrmOpportunity.idempotency_key == idempotency_key,
                    CrmOpportunity.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    pipeline = (
        await db.get(CrmPipeline, dto.pipeline_id)
        if dto.pipeline_id
        else await ensure_default_pipeline(db, organization_id=ctx.organization.id)
    )
    if pipeline is None or pipeline.organization_id != ctx.organization.id or pipeline.is_deleted:
        raise ResourceNotFoundException("CrmPipeline", str(dto.pipeline_id))

    stage = None
    if dto.stage_id:
        stage = await db.get(CrmPipelineStage, dto.stage_id)
        if stage is None or stage.pipeline_id != pipeline.id:
            raise ValidationException("Selected stage does not belong to the target pipeline.")
    else:
        stage = (
            (
                await db.execute(
                    select(CrmPipelineStage)
                    .where(
                        CrmPipelineStage.pipeline_id == pipeline.id,
                        CrmPipelineStage.is_active.is_(True),
                    )
                    .order_by(CrmPipelineStage.display_order.asc())
                )
            )
            .scalars()
            .first()
        )
    if stage is None:
        raise ValidationException("Pipeline has no active stages.")

    opp_status = "OPEN"
    closed_at = None
    if stage.stage_type == CrmPipelineStageType.WON.value:
        opp_status = "WON"
        closed_at = datetime.now(timezone.utc)
    elif stage.stage_type == CrmPipelineStageType.LOST.value:
        opp_status = "LOST"
        closed_at = datetime.now(timezone.utc)

    products_total = 0
    for item in dto.products:
        line_total = max(0, item.quantity * item.unit_price_cents - item.discount_cents)
        products_total += line_total
    amount_cents = dto.amount_cents if dto.amount_cents > 0 else products_total

    opp = CrmOpportunity(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        pipeline_id=pipeline.id,
        stage_id=stage.id,
        contact_id=dto.contact_id,
        company_id=dto.company_id,
        lead_id=dto.lead_id,
        campaign_id=dto.campaign_id,
        owner_user_id=dto.owner_user_id or ctx.user.id,
        title=dto.title.strip(),
        amount_cents=amount_cents,
        currency=dto.currency.upper(),
        probability=dto.probability if dto.probability is not None else stage.default_probability,
        expected_close_date=dto.expected_close_date,
        status=opp_status,
        closed_at=closed_at,
        notes=dto.notes,
        tags_json=dto.tags_json,
        custom_fields_json=dto.custom_fields_json,
        idempotency_key=idempotency_key,
    )
    db.add(opp)
    await db.flush()

    for item in dto.products:
        line_total = max(0, item.quantity * item.unit_price_cents - item.discount_cents)
        db.add(
            CrmOpportunityProduct(
                id=uuid.uuid4(),
                organization_id=ctx.organization.id,
                opportunity_id=opp.id,
                product_service_id=item.product_service_id,
                name=item.name.strip(),
                quantity=item.quantity,
                unit_price_cents=item.unit_price_cents,
                discount_cents=item.discount_cents,
                total_cents=line_total,
                currency=opp.currency,
            )
        )

    db.add(
        CrmOpportunityStageHistory(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            opportunity_id=opp.id,
            to_pipeline_id=pipeline.id,
            to_stage_id=stage.id,
            from_status=None,
            to_status=opp.status,
            to_amount_cents=opp.amount_cents,
            actor_user_id=ctx.user.id,
            reason="CREATED",
        )
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:opportunity_created",
        resource_type="crm_opportunity",
        resource_id=str(opp.id),
    )
    emit_crm_event(
        db,
        organization_id=ctx.organization.id,
        business_id=opp.business_id,
        event_type="crm.opportunity_created",
        facts={
            "opportunity_id": str(opp.id),
            "status": opp.status,
            "amount_cents": opp.amount_cents,
        },
    )
    if commit:
        await db.commit()
        await db.refresh(opp)
    return opp


async def list_opportunities(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
    pipeline_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
    status: str | None = None,
    owner_user_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
) -> tuple[list[CrmOpportunityDTO], PaginationMeta]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    stmt = select(CrmOpportunity).where(
        CrmOpportunity.organization_id == ctx.organization.id,
        CrmOpportunity.is_deleted.is_(False),
    )
    if business_id:
        await authorize_business_access(db, ctx, business_id, Permission.CRM_VIEW.value)
        stmt = stmt.where(CrmOpportunity.business_id == business_id)
    if ctx.is_agency_delegate and ctx.restricted_business_ids:
        allowed_biz = [uuid.UUID(str(b)) for b in ctx.restricted_business_ids]
        stmt = stmt.where(
            or_(CrmOpportunity.business_id.in_(allowed_biz), CrmOpportunity.business_id.is_(None))
        )
    if pipeline_id:
        stmt = stmt.where(CrmOpportunity.pipeline_id == pipeline_id)
    if stage_id:
        stmt = stmt.where(CrmOpportunity.stage_id == stage_id)
    if status:
        stmt = stmt.where(CrmOpportunity.status == status.upper())
    if owner_user_id:
        stmt = stmt.where(CrmOpportunity.owner_user_id == owner_user_id)
    if query.search:
        stmt = stmt.where(CrmOpportunity.title.ilike(f"%{query.search.strip()}%"))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
    order_exprs, primary_sort, primary_dir = resolve_sort_expressions(
        sort_by=query.sort_by,
        sort_order=query.sort_order,
        allowed_columns={
            "created_at": CrmOpportunity.created_at,
            "amount_cents": CrmOpportunity.amount_cents,
            "expected_close_date": CrmOpportunity.expected_close_date,
            "probability": CrmOpportunity.probability,
            "title": CrmOpportunity.title,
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
    return [CrmOpportunityDTO.model_validate(r) for r in rows], meta


async def update_opportunity(
    db: AsyncSession, *, ctx: TenantContext, opportunity_id: uuid.UUID, dto: CrmOpportunityUpdateDTO
) -> CrmOpportunity:
    if not ctx.has_permission(Permission.CRM_OPPORTUNITIES_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_OPPORTUNITIES_MANAGE.value)
    opp = await db.get(CrmOpportunity, opportunity_id)
    if opp is None or opp.organization_id != ctx.organization.id or opp.is_deleted:
        raise ResourceNotFoundException("CrmOpportunity", str(opportunity_id))
    prev_amount = opp.amount_cents
    for k, v in dto.model_dump(exclude_unset=True).items():
        setattr(opp, k, v)
    if opp.amount_cents != prev_amount:
        db.add(
            CrmOpportunityStageHistory(
                id=uuid.uuid4(),
                organization_id=ctx.organization.id,
                opportunity_id=opp.id,
                from_pipeline_id=opp.pipeline_id,
                to_pipeline_id=opp.pipeline_id,
                from_stage_id=opp.stage_id,
                to_stage_id=opp.stage_id,
                from_status=opp.status,
                to_status=opp.status,
                from_amount_cents=prev_amount,
                to_amount_cents=opp.amount_cents,
                actor_user_id=ctx.user.id,
                reason="VALUE_UPDATED",
            )
        )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:opportunity_updated",
        resource_type="crm_opportunity",
        resource_id=str(opp.id),
    )
    await db.commit()
    await db.refresh(opp)
    return opp


async def move_opportunity_stage(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    opportunity_id: uuid.UUID,
    dto: CrmOpportunityMoveStageDTO,
) -> CrmOpportunity:
    if not ctx.has_permission(Permission.CRM_OPPORTUNITIES_MANAGE.value):
        raise PermissionDeniedException(Permission.CRM_OPPORTUNITIES_MANAGE.value)
    opp = await db.get(CrmOpportunity, opportunity_id)
    if opp is None or opp.organization_id != ctx.organization.id or opp.is_deleted:
        raise ResourceNotFoundException("CrmOpportunity", str(opportunity_id))
    target_stage = await db.get(CrmPipelineStage, dto.stage_id)
    if target_stage is None or target_stage.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("CrmPipelineStage", str(dto.stage_id))
    if target_stage.pipeline_id != opp.pipeline_id:
        raise ValidationException("Target stage must belong to the opportunity's pipeline.")

    prev_stage_id = opp.stage_id
    prev_status = opp.status
    opp.stage_id = target_stage.id
    opp.probability = target_stage.default_probability
    if target_stage.stage_type == CrmPipelineStageType.WON.value:
        opp.status = "WON"
        opp.closed_at = datetime.now(timezone.utc)
        opp.win_loss_reason = dto.win_loss_reason or opp.win_loss_reason
        if opp.contact_id:
            ct = await db.get(CrmContact, opp.contact_id)
            if ct is not None:
                prev_life = ct.lifecycle_stage_key
                ct.lifecycle_stage_key = "CUSTOMER"
                ct.customer_status = "CUSTOMER"
                ct.converted_to_customer_at = ct.converted_to_customer_at or datetime.now(
                    timezone.utc
                )
                db.add(
                    CrmLifecycleHistory(
                        id=uuid.uuid4(),
                        organization_id=ctx.organization.id,
                        contact_id=ct.id,
                        from_stage_key=prev_life,
                        to_stage_key="CUSTOMER",
                        actor_user_id=ctx.user.id,
                        trigger_source="OPPORTUNITY_WON",
                    )
                )
    elif target_stage.stage_type == CrmPipelineStageType.LOST.value:
        opp.status = "LOST"
        opp.closed_at = datetime.now(timezone.utc)
        opp.win_loss_reason = dto.win_loss_reason or opp.win_loss_reason
    else:
        opp.status = "OPEN"
        opp.closed_at = None

    db.add(
        CrmOpportunityStageHistory(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            opportunity_id=opp.id,
            from_pipeline_id=opp.pipeline_id,
            to_pipeline_id=opp.pipeline_id,
            from_stage_id=prev_stage_id,
            to_stage_id=target_stage.id,
            from_status=prev_status,
            to_status=opp.status,
            from_amount_cents=opp.amount_cents,
            to_amount_cents=opp.amount_cents,
            actor_user_id=ctx.user.id,
            reason=dto.win_loss_reason or "STAGE_MOVED",
        )
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:opportunity_stage_moved",
        resource_type="crm_opportunity",
        resource_id=str(opp.id),
        details={
            "from_stage_id": str(prev_stage_id),
            "to_stage_id": str(target_stage.id),
            "status": opp.status,
        },
    )
    emit_crm_event(
        db,
        organization_id=ctx.organization.id,
        business_id=opp.business_id,
        event_type="crm.opportunity_won"
        if opp.status == "WON"
        else ("crm.opportunity_lost" if opp.status == "LOST" else "crm.opportunity_stage_changed"),
        facts={
            "opportunity_id": str(opp.id),
            "status": opp.status,
            "amount_cents": opp.amount_cents,
        },
    )
    await db.commit()
    await db.refresh(opp)
    return opp


async def get_pipeline_summary(
    db: AsyncSession, *, ctx: TenantContext, pipeline_id: uuid.UUID | None = None
) -> dict[str, Any]:
    if not ctx.has_permission(Permission.CRM_VIEW.value):
        raise PermissionDeniedException(Permission.CRM_VIEW.value)
    pipeline = (
        await db.get(CrmPipeline, pipeline_id)
        if pipeline_id
        else await ensure_default_pipeline(db, organization_id=ctx.organization.id)
    )
    if pipeline is None or pipeline.organization_id != ctx.organization.id or pipeline.is_deleted:
        raise ResourceNotFoundException("CrmPipeline", str(pipeline_id))
    await db.commit()

    opps = list(
        (
            await db.execute(
                select(CrmOpportunity).where(
                    CrmOpportunity.organization_id == ctx.organization.id,
                    CrmOpportunity.pipeline_id == pipeline.id,
                    CrmOpportunity.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    stage_summaries: list[dict[str, Any]] = []
    for st in sorted(pipeline.stages, key=lambda s: s.display_order):
        st_opps = [o for o in opps if o.stage_id == st.id]
        stage_summaries.append(
            {
                "stage_id": str(st.id),
                "name": st.name,
                "stage_key": st.stage_key,
                "stage_type": st.stage_type,
                "color_hex": st.color_hex,
                "count": len(st_opps),
                "total_amount_cents": sum(o.amount_cents for o in st_opps),
                "weighted_amount_cents": sum(
                    int(o.amount_cents * o.probability / 100) for o in st_opps
                ),
            }
        )

    open_opps = [o for o in opps if o.status == "OPEN"]
    won_opps = [o for o in opps if o.status == "WON"]
    lost_opps = [o for o in opps if o.status == "LOST"]
    return {
        "pipeline_id": str(pipeline.id),
        "pipeline_name": pipeline.name,
        "currency": pipeline.currency,
        "total_opportunities": len(opps),
        "open_count": len(open_opps),
        "won_count": len(won_opps),
        "lost_count": len(lost_opps),
        "expected_revenue_cents": sum(int(o.amount_cents * o.probability / 100) for o in open_opps),
        "open_pipeline_value_cents": sum(o.amount_cents for o in open_opps),
        "won_revenue_cents": sum(o.amount_cents for o in won_opps),
        "lost_value_cents": sum(o.amount_cents for o in lost_opps),
        "win_rate_pct": round((len(won_opps) / max(1, len(won_opps) + len(lost_opps))) * 100, 1)
        if (won_opps or lost_opps)
        else 0.0,
        "stages": stage_summaries,
    }
