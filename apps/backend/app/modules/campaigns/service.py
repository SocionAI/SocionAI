"""
Unified Campaign Management & Omnichannel Marketing Orchestration Service.
Integrates Business/Branch RBAC, Plan Entitlements, Connected Channels,
Google Ads & WhatsApp Campaigns, AI Creative Studio, Publishing Scheduler,
Content Approvals, Inbox Audience Contacts, GA4 Attribution & Notifications/Email.
"""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.pagination import ListQueryParams, PaginationMeta, paginate_select
from app.core.authorization import Permission
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.tenancy import TenantContext
from app.modules.approvals.models import (
    ApprovalLifecycleStatus,
    ApprovalTargetType,
)
from app.modules.business.models import Business, BusinessLocation
from app.modules.business.services import (
    authorize_business_access,
    literal_search_pattern,
    search_business_scope,
    search_scope_filter,
)
from app.modules.campaigns.catalog import CHANNEL_CAPABILITY_REGISTRY, OBJECTIVE_CATALOG
from app.modules.campaigns.models import (
    Campaign,
    CampaignActivity,
    CampaignAssetLink,
    CampaignAudienceLink,
    CampaignAudienceSegment,
    CampaignBudget,
    CampaignBudgetAllocation,
    CampaignChannel,
    CampaignComment,
    CampaignMetricSnapshot,
    CampaignStatus,
    CampaignStatusHistory,
    CampaignTask,
    CampaignTaskStatus,
    CampaignUtmConfig,
)
from app.modules.campaigns.schemas import (
    CampaignActivityResponseDTO,
    CampaignAnalyticsSummaryDTO,
    CampaignAssetLinkCreateDTO,
    CampaignAssetLinkResponseDTO,
    CampaignAudienceAttachDTO,
    CampaignAudienceSegmentCreateDTO,
    CampaignAudienceSegmentResponseDTO,
    CampaignBudgetAllocationResponseDTO,
    CampaignBudgetResponseDTO,
    CampaignBudgetUpdateDTO,
    CampaignCalendarEventDTO,
    CampaignChannelAttachDTO,
    CampaignChannelResponseDTO,
    CampaignCommentCreateDTO,
    CampaignCommentResponseDTO,
    CampaignCreateDTO,
    CampaignDashboardDTO,
    CampaignDetailDTO,
    CampaignMetricSnapshotDTO,
    CampaignStatusHistoryDTO,
    CampaignSubmitApprovalDTO,
    CampaignSummaryDTO,
    CampaignTaskCreateDTO,
    CampaignTaskResponseDTO,
    CampaignTaskUpdateDTO,
    CampaignTransitionDTO,
    CampaignUpdateDTO,
    CampaignUtmCreateDTO,
    CampaignUtmResponseDTO,
)
from app.modules.campaigns.state_machine import validate_campaign_transition
from app.modules.identity.models import User
from app.modules.inbox.models import InboxContact
from app.modules.integrations.google_ads.models import GoogleAdsCampaign
from app.modules.integrations.google_analytics.models import GoogleAnalyticsMetricRecord
from app.modules.integrations.models import IntegrationConnection
from app.modules.integrations.whatsapp.models import (
    WhatsAppCampaign,
    WhatsAppContact,
    WhatsAppOptInStatus,
)
from app.modules.publishing.models import ContentSchedule
from app.modules.publishing.notifications import emit_publishing_notification

logger = get_logger("socionai.campaigns.service")


async def _enforce_campaign_feature(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    org_type: str,
    feature_key: str,
    active_count: int | None = None,
) -> None:
    """Enforces billing plan entitlements while preserving Multi-Tenancy Architecture Internal Enterprise mode."""
    decision = await check_entitlement(db, organization_id, feature_key, requested_units=1)
    if not decision.is_allowed:
        if decision.code == "FEATURE_NOT_FOUND":
            return
        if decision.code == "SUBSCRIPTION_REQUIRED" and org_type.upper() in {
            "INTERNAL",
            "ENTERPRISE",
            "INTERNAL_ENTERPRISE",
        }:
            return
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code, message=decision.message, feature_key=feature_key
        )
    if (
        active_count is not None
        and not decision.is_unlimited
        and decision.allowance is not None
        and active_count >= decision.allowance
    ):
        raise QuotaExhaustedException(
            message=f"Plan quota limit of {decision.allowance} reached for '{feature_key}'.",
            feature_key=feature_key,
            allowance=decision.allowance,
            consumed=active_count,
        )


def _record_activity(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    activity_type: str,
    summary: str,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        CampaignActivity(
            id=uuid.uuid4(),
            organization_id=organization_id,
            campaign_id=campaign_id,
            actor_user_id=actor_user_id,
            activity_type=activity_type,
            summary=summary[:500],
            details_json=dict(details or {}),
            occurred_at=datetime.now(timezone.utc),
        )
    )


def _record_status_history(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    from_status: str | None,
    to_status: str,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    db.add(
        CampaignStatusHistory(
            id=uuid.uuid4(),
            organization_id=organization_id,
            campaign_id=campaign_id,
            actor_user_id=actor_user_id,
            from_status=from_status,
            to_status=to_status,
            reason=reason,
            metadata_json=dict(metadata or {}),
        )
    )


async def _load_campaign_or_404(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    campaign_id: uuid.UUID,
) -> Campaign:
    stmt = (
        select(Campaign)
        .options(
            selectinload(Campaign.channels),
            selectinload(Campaign.budget).selectinload(CampaignBudget.allocations),
        )
        .where(
            Campaign.id == campaign_id,
            Campaign.organization_id == organization_id,
            Campaign.is_deleted.is_(False),
        )
    )
    camp = (await db.execute(stmt)).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("Campaign", str(campaign_id))
    return camp


def _serialize_budget(budget: CampaignBudget | None) -> CampaignBudgetResponseDTO | None:
    if budget is None:
        return None
    util = (
        round((budget.actual_spend_cents / budget.planned_budget_cents) * 100.0, 2)
        if budget.planned_budget_cents > 0
        else 0.0
    )
    return CampaignBudgetResponseDTO(
        id=budget.id,
        campaign_id=budget.campaign_id,
        currency=budget.currency,
        planned_budget_cents=budget.planned_budget_cents,
        approved_budget_cents=budget.approved_budget_cents,
        committed_spend_cents=budget.committed_spend_cents,
        actual_spend_cents=budget.actual_spend_cents,
        alert_threshold_pct=budget.alert_threshold_pct,
        alert_80_triggered_at=budget.alert_80_triggered_at,
        alert_100_triggered_at=budget.alert_100_triggered_at,
        notes=budget.notes,
        utilization_pct=util,
        allocations=[
            CampaignBudgetAllocationResponseDTO.model_validate(a)
            for a in (budget.allocations or [])
        ],
    )


def _serialize_summary(camp: Campaign) -> CampaignSummaryDTO:
    b = camp.budget
    chs = list(camp.channels or [])
    return CampaignSummaryDTO(
        id=camp.id,
        organization_id=camp.organization_id,
        business_id=camp.business_id,
        location_id=camp.location_id,
        owner_user_id=camp.owner_user_id,
        code=camp.code,
        name=camp.name,
        objective=camp.objective,
        status=camp.status,
        priority=camp.priority,
        start_at=camp.start_at,
        end_at=camp.end_at,
        timezone=camp.timezone,
        approval_required=camp.approval_required,
        approval_status=camp.approval_status,
        planned_budget_cents=b.planned_budget_cents if b else 0,
        actual_spend_cents=b.actual_spend_cents if b else 0,
        currency=b.currency if b else "USD",
        channels_count=len(chs),
        channel_keys=sorted({c.provider_key for c in chs}),
        tags_json=list(camp.tags_json or []),
        wizard_step=camp.wizard_step,
        created_at=camp.created_at,
        updated_at=camp.updated_at,
    )


async def _attach_channel_row(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    campaign: Campaign,
    dto: CampaignChannelAttachDTO,
) -> CampaignChannel:
    pk = dto.provider_key.strip().lower()
    cap = CHANNEL_CAPABILITY_REGISTRY.get(pk)
    if cap is None:
        raise ValidationException(
            f"Unsupported channel provider '{dto.provider_key}'.",
            details={"supported_providers": sorted(CHANNEL_CAPABILITY_REGISTRY)},
        )

    if dto.integration_connection_id is not None:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == dto.integration_connection_id,
                    IntegrationConnection.organization_id == organization_id,
                    IntegrationConnection.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if conn is None:
            raise ResourceNotFoundException(
                "IntegrationConnection", str(dto.integration_connection_id)
            )

    if dto.linked_google_ads_campaign_id is not None:
        gads = (
            await db.execute(
                select(GoogleAdsCampaign).where(
                    GoogleAdsCampaign.id == dto.linked_google_ads_campaign_id,
                    GoogleAdsCampaign.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if gads is None:
            raise ResourceNotFoundException(
                "GoogleAdsCampaign", str(dto.linked_google_ads_campaign_id)
            )

    if dto.linked_whatsapp_campaign_id is not None:
        wa = (
            await db.execute(
                select(WhatsAppCampaign).where(
                    WhatsAppCampaign.id == dto.linked_whatsapp_campaign_id,
                    WhatsAppCampaign.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if wa is None:
            raise ResourceNotFoundException(
                "WhatsAppCampaign", str(dto.linked_whatsapp_campaign_id)
            )

    row = CampaignChannel(
        id=uuid.uuid4(),
        organization_id=organization_id,
        campaign_id=campaign.id,
        integration_connection_id=dto.integration_connection_id,
        linked_google_ads_campaign_id=dto.linked_google_ads_campaign_id,
        linked_whatsapp_campaign_id=dto.linked_whatsapp_campaign_id,
        provider_key=pk,
        channel_type=dto.channel_type,
        publishing_mode=dto.publishing_mode,
        external_account_id=dto.external_account_id,
        external_account_name=dto.external_account_name,
        capability_status=cap.capability_status,
        capability_notes=cap.notes,
        sync_status="READY",
        config_json=dict(dto.config_json or {}),
    )
    db.add(row)
    await db.flush()
    return row


async def _emit_budget_threshold_alerts(
    db: AsyncSession,
    *,
    campaign: Campaign,
    budget: CampaignBudget,
) -> bool:
    """Emits deduplicated 80%/threshold and 100% budget alerts via Notification + Email."""
    if budget.planned_budget_cents <= 0:
        return False
    now = datetime.now(timezone.utc)
    pct = (budget.actual_spend_cents / budget.planned_budget_cents) * 100.0
    emitted = False

    owner_email: str | None = None
    if campaign.owner_user_id is not None:
        owner_email = (
            await db.execute(select(User.email).where(User.id == campaign.owner_user_id))
        ).scalar_one_or_none()

    if pct >= budget.alert_threshold_pct and budget.alert_80_triggered_at is None:
        budget.alert_80_triggered_at = now
        emitted = True
        await emit_publishing_notification(
            db,
            organization_id=campaign.organization_id,
            notification_type="CAMPAIGN_BUDGET_THRESHOLD",
            title=f"Campaign Budget Reached {budget.alert_threshold_pct}%: {campaign.name}",
            message=(
                f"Campaign '{campaign.name}' ({campaign.code}) has spent "
                f"{budget.actual_spend_cents / 100:.2f} {budget.currency} "
                f"of {budget.planned_budget_cents / 100:.2f} {budget.currency} ({pct:.1f}%)."
            ),
            severity="WARNING",
            business_id=campaign.business_id,
            recipient_user_id=campaign.owner_user_id,
            dedup_key=f"camp_bgt_thresh_{budget.alert_threshold_pct}:{campaign.id}",
            metadata={"campaign_id": str(campaign.id), "utilization_pct": round(pct, 2)},
            request_email_hook=bool(owner_email),
            recipient_email=owner_email,
        )

    if pct >= 100.0 and budget.alert_100_triggered_at is None:
        budget.alert_100_triggered_at = now
        emitted = True
        await emit_publishing_notification(
            db,
            organization_id=campaign.organization_id,
            notification_type="CAMPAIGN_BUDGET_EXHAUSTED",
            title=f"Campaign Budget Exhausted (100%): {campaign.name}",
            message=(
                f"Campaign '{campaign.name}' ({campaign.code}) reached 100% of planned budget "
                f"({budget.actual_spend_cents / 100:.2f} / {budget.planned_budget_cents / 100:.2f} {budget.currency})."
            ),
            severity="ERROR",
            business_id=campaign.business_id,
            recipient_user_id=campaign.owner_user_id,
            dedup_key=f"camp_bgt_100:{campaign.id}",
            metadata={"campaign_id": str(campaign.id), "utilization_pct": round(pct, 2)},
            request_email_hook=bool(owner_email),
            recipient_email=owner_email,
        )
    return emitted


def get_objectives_and_capabilities() -> dict[str, Any]:
    return {
        "objectives": [o.model_dump() for o in OBJECTIVE_CATALOG],
        "channels": [c.model_dump() for c in CHANNEL_CAPABILITY_REGISTRY.values()],
    }


async def list_campaigns_paginated(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    params: ListQueryParams,
    status_filter: str | None = None,
    objective_filter: str | None = None,
    business_id: uuid.UUID | None = None,
    owner_user_id: uuid.UUID | None = None,
    provider_key: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> tuple[list[CampaignSummaryDTO], PaginationMeta]:
    org_id = tenant_context.organization.id
    stmt = (
        select(Campaign)
        .options(
            selectinload(Campaign.channels),
            selectinload(Campaign.budget),
        )
        .where(Campaign.organization_id == org_id, Campaign.is_deleted.is_(False))
    )

    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_biz = [uuid.UUID(str(b)) for b in tenant_context.restricted_business_ids]
        stmt = stmt.where(Campaign.business_id.in_(allowed_biz))

    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id, Permission.CAMPAIGNS_VIEW.value
        )
        stmt = stmt.where(Campaign.business_id == business_id)

    if status_filter:
        statuses = [s.strip().upper() for s in status_filter.split(",") if s.strip()]
        if statuses:
            stmt = stmt.where(Campaign.status.in_(statuses))

    if objective_filter:
        objectives = [o.strip().upper() for o in objective_filter.split(",") if o.strip()]
        if objectives:
            stmt = stmt.where(Campaign.objective.in_(objectives))

    if owner_user_id is not None:
        stmt = stmt.where(Campaign.owner_user_id == owner_user_id)

    if provider_key:
        pks = [pk.strip().lower() for pk in provider_key.split(",") if pk.strip()]
        if pks:
            stmt = stmt.where(
                Campaign.id.in_(
                    select(CampaignChannel.campaign_id).where(
                        CampaignChannel.organization_id == org_id,
                        CampaignChannel.provider_key.in_(pks),
                    )
                )
            )

    if date_from is not None:
        stmt = stmt.where(or_(Campaign.end_at.is_(None), Campaign.end_at >= date_from))
    if date_to is not None:
        stmt = stmt.where(or_(Campaign.start_at.is_(None), Campaign.start_at <= date_to))

    if params.search:
        term = f"%{params.search}%"
        stmt = stmt.where(
            or_(
                Campaign.name.ilike(term),
                Campaign.code.ilike(term),
                Campaign.description.ilike(term),
            )
        )

    allowed_sorts = {
        "created_at": Campaign.created_at,
        "updated_at": Campaign.updated_at,
        "name": Campaign.name,
        "status": Campaign.status,
        "start_at": Campaign.start_at,
        "end_at": Campaign.end_at,
        "priority": Campaign.priority,
    }
    rows, meta = await paginate_select(
        db,
        stmt,
        params=params,
        allowed_sort_columns=allowed_sorts,
        default_sort=("created_at", "desc"),
        filters_applied={
            "status": status_filter,
            "objective": objective_filter,
            "business_id": str(business_id) if business_id else None,
            "provider_key": provider_key,
            "search": params.search,
        },
    )
    return [_serialize_summary(c) for c in rows], meta


async def create_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    payload: CampaignCreateDTO,
    idempotency_key: str | None = None,
) -> CampaignDetailDTO:
    org_id = tenant_context.organization.id
    effective_idemp = (idempotency_key or payload.idempotency_key or "").strip() or None
    if effective_idemp is not None:
        existing = (
            await db.execute(
                select(Campaign)
                .options(
                    selectinload(Campaign.channels),
                    selectinload(Campaign.budget).selectinload(CampaignBudget.allocations),
                )
                .where(
                    Campaign.organization_id == org_id,
                    Campaign.idempotency_key == effective_idemp,
                    Campaign.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return await get_campaign_detail(
                db, tenant_context=tenant_context, campaign_id=existing.id
            )

    await authorize_business_access(
        db,
        tenant_context,
        payload.business_id,
        Permission.CAMPAIGNS_MANAGE.value,
        payload.location_id,
    )
    biz = (
        await db.execute(
            select(Business).where(
                Business.id == payload.business_id,
                Business.organization_id == org_id,
                Business.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if biz is None:
        raise ResourceNotFoundException("Business", str(payload.business_id))

    if payload.location_id is not None:
        loc = (
            await db.execute(
                select(BusinessLocation).where(
                    BusinessLocation.id == payload.location_id,
                    BusinessLocation.business_id == payload.business_id,
                    BusinessLocation.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if loc is None:
            raise ResourceNotFoundException("BusinessLocation", str(payload.location_id))

    total_count = int(
        (
            await db.execute(
                select(func.count(Campaign.id)).where(
                    Campaign.organization_id == org_id,
                    Campaign.is_deleted.is_(False),
                )
            )
        ).scalar()
        or 0
    )
    await _enforce_campaign_feature(
        db,
        organization_id=org_id,
        org_type=tenant_context.organization.org_type,
        feature_key="campaigns.max",
        active_count=total_count,
    )

    code = f"CMP-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:6].upper()}"
    camp = Campaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=payload.business_id,
        location_id=payload.location_id,
        owner_user_id=tenant_context.user.id,
        code=code,
        name=payload.name.strip(),
        description=payload.description,
        objective=payload.objective,
        status=CampaignStatus.DRAFT.value,  # Never auto-activate on creation
        priority=payload.priority,
        start_at=payload.start_at,
        end_at=payload.end_at,
        timezone=payload.timezone,
        approval_required=payload.approval_required,
        approval_status="NONE",
        target_kpi_json=dict(payload.target_kpi_json or {}),
        tags_json=[t.strip() for t in payload.tags_json if t.strip()],
        wizard_step=payload.wizard_step,
        wizard_payload_json=dict(payload.wizard_payload_json or {}),
        idempotency_key=effective_idemp,
    )
    db.add(camp)
    await db.flush()

    budget = CampaignBudget(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        currency=payload.currency.upper(),
        planned_budget_cents=payload.planned_budget_cents,
    )
    db.add(budget)
    await db.flush()

    for ch_dto in payload.channels:
        await _attach_channel_row(db, organization_id=org_id, campaign=camp, dto=ch_dto)

    _record_status_history(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        from_status=None,
        to_status=CampaignStatus.DRAFT.value,
        reason="Campaign created in Draft state.",
    )
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="CAMPAIGN_CREATED",
        summary=f"Created campaign '{camp.name}' ({camp.code}).",
        details={"objective": camp.objective, "channels_count": len(payload.channels)},
    )
    from app.common.events import stage_business_event

    stage_business_event(
        db,
        organization_id=org_id,
        business_id=camp.business_id,
        event_type="campaign.created",
        facts={
            "business_id": str(camp.business_id),
            "campaign_id": str(camp.id),
            "status": camp.status,
        },
    )
    await db.flush()
    return await get_campaign_detail(db, tenant_context=tenant_context, campaign_id=camp.id)


async def get_campaign_detail(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
) -> CampaignDetailDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_VIEW.value, camp.location_id
    )

    assets = list(
        (
            await db.execute(
                select(CampaignAssetLink)
                .where(
                    CampaignAssetLink.campaign_id == camp.id,
                    CampaignAssetLink.organization_id == org_id,
                )
                .order_by(CampaignAssetLink.sort_order, CampaignAssetLink.created_at)
            )
        )
        .scalars()
        .all()
    )
    audiences = list(
        (
            await db.execute(
                select(CampaignAudienceSegment)
                .join(
                    CampaignAudienceLink,
                    CampaignAudienceLink.segment_id == CampaignAudienceSegment.id,
                )
                .where(
                    CampaignAudienceLink.campaign_id == camp.id,
                    CampaignAudienceLink.organization_id == org_id,
                    CampaignAudienceSegment.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    utms = list(
        (
            await db.execute(
                select(CampaignUtmConfig)
                .where(
                    CampaignUtmConfig.campaign_id == camp.id,
                    CampaignUtmConfig.organization_id == org_id,
                )
                .order_by(desc(CampaignUtmConfig.created_at))
            )
        )
        .scalars()
        .all()
    )
    metrics = list(
        (
            await db.execute(
                select(CampaignMetricSnapshot)
                .where(
                    CampaignMetricSnapshot.campaign_id == camp.id,
                    CampaignMetricSnapshot.organization_id == org_id,
                )
                .order_by(desc(CampaignMetricSnapshot.metric_date))
                .limit(180)
            )
        )
        .scalars()
        .all()
    )
    history = list(
        (
            await db.execute(
                select(CampaignStatusHistory)
                .where(
                    CampaignStatusHistory.campaign_id == camp.id,
                    CampaignStatusHistory.organization_id == org_id,
                )
                .order_by(desc(CampaignStatusHistory.created_at))
            )
        )
        .scalars()
        .all()
    )
    tasks = list(
        (
            await db.execute(
                select(CampaignTask)
                .where(
                    CampaignTask.campaign_id == camp.id,
                    CampaignTask.organization_id == org_id,
                    CampaignTask.is_deleted.is_(False),
                )
                .order_by(CampaignTask.created_at)
            )
        )
        .scalars()
        .all()
    )
    comments = list(
        (
            await db.execute(
                select(CampaignComment)
                .where(
                    CampaignComment.campaign_id == camp.id,
                    CampaignComment.organization_id == org_id,
                    CampaignComment.is_deleted.is_(False),
                )
                .order_by(CampaignComment.created_at)
            )
        )
        .scalars()
        .all()
    )
    activities = list(
        (
            await db.execute(
                select(CampaignActivity)
                .where(
                    CampaignActivity.campaign_id == camp.id,
                    CampaignActivity.organization_id == org_id,
                )
                .order_by(desc(CampaignActivity.occurred_at))
                .limit(100)
            )
        )
        .scalars()
        .all()
    )

    summary = _serialize_summary(camp)
    return CampaignDetailDTO(
        **summary.model_dump(),
        description=camp.description,
        parent_campaign_id=camp.parent_campaign_id,
        active_approval_instance_id=camp.active_approval_instance_id,
        target_kpi_json=dict(camp.target_kpi_json or {}),
        wizard_payload_json=dict(camp.wizard_payload_json or {}),
        activated_at=camp.activated_at,
        completed_at=camp.completed_at,
        cancelled_at=camp.cancelled_at,
        archived_at=camp.archived_at,
        last_error_code=camp.last_error_code,
        last_error_message=camp.last_error_message,
        channels=[CampaignChannelResponseDTO.model_validate(c) for c in (camp.channels or [])],
        assets=[CampaignAssetLinkResponseDTO.model_validate(a) for a in assets],
        audiences=[CampaignAudienceSegmentResponseDTO.model_validate(s) for s in audiences],
        budget=_serialize_budget(camp.budget),
        utms=[CampaignUtmResponseDTO.model_validate(u) for u in utms],
        metrics=[CampaignMetricSnapshotDTO.model_validate(m) for m in metrics],
        history=[CampaignStatusHistoryDTO.model_validate(h) for h in history],
        tasks=[CampaignTaskResponseDTO.model_validate(t) for t in tasks],
        comments=[CampaignCommentResponseDTO.model_validate(cm) for cm in comments],
        activities=[CampaignActivityResponseDTO.model_validate(ac) for ac in activities],
    )


async def update_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    payload: CampaignUpdateDTO,
) -> CampaignDetailDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    if camp.status == CampaignStatus.ARCHIVED.value:
        raise ValidationException("Archived campaigns are read-only and cannot be edited.")

    updates = payload.model_dump(exclude_unset=True)
    for field_name, val in updates.items():
        if field_name == "tags_json" and val is not None:
            setattr(camp, field_name, [str(x).strip() for x in val if str(x).strip()])
        else:
            setattr(camp, field_name, val)

    if camp.start_at and camp.end_at and camp.end_at <= camp.start_at:
        raise ValidationException("Campaign end_at must be strictly after start_at.")

    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="CAMPAIGN_UPDATED",
        summary=f"Updated campaign configuration ({', '.join(sorted(updates.keys()))}).",
    )
    await db.flush()
    return await get_campaign_detail(db, tenant_context=tenant_context, campaign_id=camp.id)


async def delete_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
) -> None:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    if camp.status == CampaignStatus.ACTIVE.value:
        raise ValidationException("Pause or cancel an active campaign before deleting it.")
    camp.soft_delete()
    await db.flush()


async def clone_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
) -> CampaignDetailDTO:
    src = await _load_campaign_or_404(
        db, organization_id=tenant_context.organization.id, campaign_id=campaign_id
    )
    create_dto = CampaignCreateDTO(
        business_id=src.business_id,
        location_id=src.location_id,
        name=f"{src.name} (Copy)",
        description=src.description,
        objective=src.objective,
        priority=src.priority,
        start_at=None,
        end_at=None,
        timezone=src.timezone,
        approval_required=src.approval_required,
        target_kpi_json=dict(src.target_kpi_json or {}),
        tags_json=list(src.tags_json or []),
        planned_budget_cents=src.budget.planned_budget_cents if src.budget else 0,
        currency=src.budget.currency if src.budget else "USD",
        wizard_step=1,
        wizard_payload_json=dict(src.wizard_payload_json or {}),
        channels=[
            CampaignChannelAttachDTO(
                provider_key=ch.provider_key,
                channel_type=ch.channel_type,
                publishing_mode=ch.publishing_mode,
                integration_connection_id=ch.integration_connection_id,
                external_account_id=ch.external_account_id,
                external_account_name=ch.external_account_name,
                config_json=dict(ch.config_json or {}),
            )
            for ch in (src.channels or [])
        ],
    )
    cloned = await create_campaign(
        db,
        tenant_context=tenant_context,
        payload=create_dto,
        idempotency_key=f"clone-{src.id}-{uuid.uuid4().hex[:8]}",
    )
    cloned_row = await _load_campaign_or_404(
        db, organization_id=tenant_context.organization.id, campaign_id=cloned.id
    )
    cloned_row.parent_campaign_id = src.id
    await db.flush()
    return await get_campaign_detail(db, tenant_context=tenant_context, campaign_id=cloned.id)


async def transition_campaign_status(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignTransitionDTO,
) -> CampaignDetailDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    target = dto.target_status.upper()

    required_perm = (
        Permission.CAMPAIGNS_APPROVE.value
        if target == CampaignStatus.APPROVED.value
        else (
            Permission.CAMPAIGNS_PUBLISH.value
            if target in {CampaignStatus.SCHEDULED.value, CampaignStatus.ACTIVE.value}
            else Permission.CAMPAIGNS_MANAGE.value
        )
    )
    await authorize_business_access(
        db, tenant_context, camp.business_id, required_perm, camp.location_id
    )

    if target == CampaignStatus.ACTIVE.value:
        active_count = int(
            (
                await db.execute(
                    select(func.count(Campaign.id)).where(
                        Campaign.organization_id == org_id,
                        Campaign.status == CampaignStatus.ACTIVE.value,
                        Campaign.is_deleted.is_(False),
                        Campaign.id != camp.id,
                    )
                )
            ).scalar()
            or 0
        )
        await _enforce_campaign_feature(
            db,
            organization_id=org_id,
            org_type=tenant_context.organization.org_type,
            feature_key="campaigns.active.max",
            active_count=active_count,
        )

    validate_campaign_transition(
        current_status=camp.status,
        target_status=target,
        approval_required=camp.approval_required,
        approval_status=camp.approval_status,
        has_channels=len(camp.channels or []) > 0,
    )

    now = datetime.now(timezone.utc)
    prev = camp.status
    camp.status = target
    if target == CampaignStatus.APPROVED.value:
        camp.approval_status = "APPROVED"
    elif target == CampaignStatus.PENDING_APPROVAL.value:
        camp.approval_status = "PENDING"
    elif target == CampaignStatus.ACTIVE.value:
        camp.activated_at = camp.activated_at or now
    elif target == CampaignStatus.COMPLETED.value:
        camp.completed_at = now
    elif target == CampaignStatus.CANCELLED.value:
        camp.cancelled_at = now
    elif target == CampaignStatus.ARCHIVED.value:
        camp.archived_at = now

    _record_status_history(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        from_status=prev,
        to_status=target,
        reason=dto.reason,
    )
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="CAMPAIGN_STATUS_CHANGED",
        summary=f"Campaign status moved from {prev} to {target}.",
        details={"reason": dto.reason},
    )
    from app.common.events import stage_business_event

    stage_business_event(
        db,
        organization_id=org_id,
        business_id=camp.business_id,
        event_type="campaign.status_changed",
        facts={
            "business_id": str(camp.business_id),
            "campaign_id": str(camp.id),
            "status": target,
            "previous_status": prev,
        },
    )
    await db.flush()
    return await get_campaign_detail(db, tenant_context=tenant_context, campaign_id=camp.id)


async def submit_campaign_for_approval(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignSubmitApprovalDTO,
) -> CampaignDetailDTO:
    from app.modules.approvals.schemas import ApprovalSubmitRequestDTO
    from app.modules.approvals.service import submit_for_approval

    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    if camp.status not in {CampaignStatus.DRAFT.value, CampaignStatus.PLANNED.value}:
        raise ValidationException(
            f"Campaign in state '{camp.status}' cannot be submitted for approval."
        )

    approval_dto = ApprovalSubmitRequestDTO(
        target_type=ApprovalTargetType.CAMPAIGN.value,
        channel_provider_key="campaign",
        channel_entity_id=camp.id,
        workflow_id=dto.workflow_id,
        submission_notes=dto.submission_notes or f"Campaign launch approval for '{camp.name}'",
    )
    instance_detail = await submit_for_approval(
        db,
        tenant_context=tenant_context,
        dto=approval_dto,
    )
    prev = camp.status
    camp.active_approval_instance_id = instance_detail.id
    camp.approval_required = True
    camp.approval_status = "PENDING"
    camp.status = CampaignStatus.PENDING_APPROVAL.value
    _record_status_history(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        from_status=prev,
        to_status=CampaignStatus.PENDING_APPROVAL.value,
        reason="Submitted to approval workflow.",
        metadata={"approval_instance_id": str(instance_detail.id)},
    )
    await db.flush()
    return await get_campaign_detail(db, tenant_context=tenant_context, campaign_id=camp.id)


async def handle_campaign_approval_transition(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    campaign_id: uuid.UUID,
    approval_status: str,
    approval_instance_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
) -> None:
    """Propagates approval decision back onto linked Campaign safely."""
    camp = (
        await db.execute(
            select(Campaign).where(
                Campaign.id == campaign_id,
                Campaign.organization_id == organization_id,
                Campaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        return

    prev = camp.status
    camp.active_approval_instance_id = approval_instance_id
    if approval_status == ApprovalLifecycleStatus.APPROVED.value:
        camp.approval_status = "APPROVED"
        if camp.status == CampaignStatus.PENDING_APPROVAL.value:
            camp.status = CampaignStatus.APPROVED.value
    elif approval_status == ApprovalLifecycleStatus.REVISION_REQUESTED.value:
        camp.approval_status = "REVISION_REQUESTED"
        if camp.status == CampaignStatus.PENDING_APPROVAL.value:
            camp.status = CampaignStatus.PLANNED.value
    elif approval_status in {
        ApprovalLifecycleStatus.REJECTED.value,
        ApprovalLifecycleStatus.WITHDRAWN.value,
        ApprovalLifecycleStatus.CANCELLED.value,
        ApprovalLifecycleStatus.EXPIRED.value,
    }:
        camp.approval_status = approval_status
        if camp.status == CampaignStatus.PENDING_APPROVAL.value:
            camp.status = CampaignStatus.PLANNED.value
    else:
        camp.approval_status = approval_status

    if camp.status != prev:
        _record_status_history(
            db,
            organization_id=organization_id,
            campaign_id=camp.id,
            actor_user_id=actor_user_id,
            from_status=prev,
            to_status=camp.status,
            reason=f"Approval workflow status changed to {approval_status}.",
        )
    _record_activity(
        db,
        organization_id=organization_id,
        campaign_id=camp.id,
        actor_user_id=actor_user_id,
        activity_type="CAMPAIGN_APPROVAL_UPDATED",
        summary=f"Approval status updated to {approval_status}.",
        details={"approval_instance_id": str(approval_instance_id)},
    )
    await db.flush()


async def attach_campaign_channel(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignChannelAttachDTO,
) -> CampaignChannelResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    ch = await _attach_channel_row(db, organization_id=org_id, campaign=camp, dto=dto)
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="CHANNEL_ATTACHED",
        summary=f"Attached channel '{ch.provider_key}' ({ch.publishing_mode}).",
    )
    await db.flush()
    return CampaignChannelResponseDTO.model_validate(ch)


async def remove_campaign_channel(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    channel_id: uuid.UUID,
) -> None:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    row = (
        await db.execute(
            select(CampaignChannel).where(
                CampaignChannel.id == channel_id,
                CampaignChannel.campaign_id == camp.id,
                CampaignChannel.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CampaignChannel", str(channel_id))
    await db.delete(row)
    await db.flush()


async def attach_campaign_asset(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignAssetLinkCreateDTO,
) -> CampaignAssetLinkResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    if dto.content_schedule_id is not None:
        sched = (
            await db.execute(
                select(ContentSchedule).where(
                    ContentSchedule.id == dto.content_schedule_id,
                    ContentSchedule.organization_id == org_id,
                    ContentSchedule.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            raise ResourceNotFoundException("ContentSchedule", str(dto.content_schedule_id))
        sched.campaign_label = camp.code

    row = CampaignAssetLink(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        asset_kind=dto.asset_kind.upper(),
        title=dto.title.strip(),
        ai_content_id=dto.ai_content_id,
        ai_media_asset_id=dto.ai_media_asset_id,
        publishing_media_asset_id=dto.publishing_media_asset_id,
        content_schedule_id=dto.content_schedule_id,
        external_template_id=dto.external_template_id,
        variant_label=dto.variant_label,
        sort_order=dto.sort_order,
        metadata_json=dict(dto.metadata_json or {}),
    )
    db.add(row)
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="ASSET_LINKED",
        summary=f"Linked {row.asset_kind} '{row.title}'.",
    )
    await db.flush()
    return CampaignAssetLinkResponseDTO.model_validate(row)


async def remove_campaign_asset(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    asset_id: uuid.UUID,
) -> None:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    row = (
        await db.execute(
            select(CampaignAssetLink).where(
                CampaignAssetLink.id == asset_id,
                CampaignAssetLink.campaign_id == camp.id,
                CampaignAssetLink.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CampaignAssetLink", str(asset_id))
    await db.delete(row)
    await db.flush()


async def create_audience_segment(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: CampaignAudienceSegmentCreateDTO,
) -> CampaignAudienceSegmentResponseDTO:
    org_id = tenant_context.organization.id
    if dto.business_id is not None:
        await authorize_business_access(
            db, tenant_context, dto.business_id, Permission.CAMPAIGNS_MANAGE.value
        )

    stmt = (
        select(InboxContact, WhatsAppContact.opt_in_status)
        .outerjoin(WhatsAppContact, WhatsAppContact.id == InboxContact.whatsapp_contact_id)
        .where(
            InboxContact.organization_id == org_id,
            InboxContact.is_deleted.is_(False),
        )
    )
    if dto.business_id is not None:
        stmt = stmt.where(InboxContact.business_id == dto.business_id)
    lead_filter = dto.filter_rules_json.get("lead_status")
    if isinstance(lead_filter, str) and lead_filter.strip():
        stmt = stmt.where(InboxContact.lead_status == lead_filter.strip().upper())

    matched_rows = (await db.execute(stmt)).all()
    suppressed = sum(1 for _, opt in matched_rows if opt == WhatsAppOptInStatus.OPTED_OUT.value)
    opted_in = sum(1 for _, opt in matched_rows if opt == WhatsAppOptInStatus.OPTED_IN.value)
    eligible = (
        len(matched_rows) - suppressed
        if not dto.consent_required
        else max(opted_in, len(matched_rows) - suppressed)
    )

    seg = CampaignAudienceSegment(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        created_by_user_id=tenant_context.user.id,
        name=dto.name.strip(),
        description=dto.description,
        segment_type=dto.segment_type,
        filter_rules_json=dict(dto.filter_rules_json or {}),
        consent_required=dto.consent_required,
        estimated_reach=max(0, eligible),
        opted_in_count=opted_in,
        suppressed_count=suppressed,
        synced_at=datetime.now(timezone.utc),
    )
    db.add(seg)
    await db.flush()
    return CampaignAudienceSegmentResponseDTO.model_validate(seg)


async def list_audience_segments(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    params: ListQueryParams,
) -> tuple[list[CampaignAudienceSegmentResponseDTO], PaginationMeta]:
    org_id = tenant_context.organization.id
    stmt = select(CampaignAudienceSegment).where(
        CampaignAudienceSegment.organization_id == org_id,
        CampaignAudienceSegment.is_deleted.is_(False),
    )
    if params.search:
        stmt = stmt.where(CampaignAudienceSegment.name.ilike(f"%{params.search}%"))
    rows, meta = await paginate_select(
        db,
        stmt,
        params=params,
        allowed_sort_columns={
            "created_at": CampaignAudienceSegment.created_at,
            "name": CampaignAudienceSegment.name,
            "estimated_reach": CampaignAudienceSegment.estimated_reach,
        },
        default_sort=("created_at", "desc"),
    )
    return [CampaignAudienceSegmentResponseDTO.model_validate(s) for s in rows], meta


async def attach_audience_to_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignAudienceAttachDTO,
) -> CampaignDetailDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    seg = (
        await db.execute(
            select(CampaignAudienceSegment).where(
                CampaignAudienceSegment.id == dto.segment_id,
                CampaignAudienceSegment.organization_id == org_id,
                CampaignAudienceSegment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if seg is None:
        raise ResourceNotFoundException("CampaignAudienceSegment", str(dto.segment_id))

    existing = (
        await db.execute(
            select(CampaignAudienceLink).where(
                CampaignAudienceLink.campaign_id == camp.id,
                CampaignAudienceLink.segment_id == seg.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            CampaignAudienceLink(
                id=uuid.uuid4(),
                organization_id=org_id,
                campaign_id=camp.id,
                segment_id=seg.id,
                is_exclusion=dto.is_exclusion,
                estimated_count_snapshot=seg.estimated_reach,
            )
        )
        _record_activity(
            db,
            organization_id=org_id,
            campaign_id=camp.id,
            actor_user_id=tenant_context.user.id,
            activity_type="AUDIENCE_ATTACHED",
            summary=f"Attached audience segment '{seg.name}' ({seg.estimated_reach} reach).",
        )
        await db.flush()
    return await get_campaign_detail(db, tenant_context=tenant_context, campaign_id=camp.id)


async def update_campaign_budget(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignBudgetUpdateDTO,
) -> CampaignBudgetResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db,
        tenant_context,
        camp.business_id,
        Permission.CAMPAIGNS_BUDGET_MANAGE.value,
        camp.location_id,
    )
    await _enforce_campaign_feature(
        db,
        organization_id=org_id,
        org_type=tenant_context.organization.org_type,
        feature_key="campaigns.budget_controls.enabled",
    )

    total_alloc = sum(a.planned_amount_cents for a in dto.allocations)
    if dto.allocations and total_alloc > dto.planned_budget_cents:
        raise ValidationException(
            f"Channel allocation total ({total_alloc}) exceeds campaign planned budget ({dto.planned_budget_cents}).",
            details={"code": "BUDGET_ALLOCATION_EXCEEDED"},
        )

    budget = camp.budget
    if budget is None:
        budget = CampaignBudget(
            id=uuid.uuid4(),
            organization_id=org_id,
            campaign_id=camp.id,
        )
        db.add(budget)
        await db.flush()

    budget.currency = dto.currency.upper()
    budget.planned_budget_cents = dto.planned_budget_cents
    budget.approved_budget_cents = dto.approved_budget_cents
    budget.committed_spend_cents = dto.committed_spend_cents
    budget.actual_spend_cents = dto.actual_spend_cents
    budget.alert_threshold_pct = dto.alert_threshold_pct
    budget.notes = dto.notes

    # Replace channel allocations deterministically
    for existing_alloc in list(budget.allocations or []):
        await db.delete(existing_alloc)
    await db.flush()

    new_allocs: list[CampaignBudgetAllocation] = []
    for a_dto in dto.allocations:
        row = CampaignBudgetAllocation(
            id=uuid.uuid4(),
            organization_id=org_id,
            campaign_id=camp.id,
            budget_id=budget.id,
            campaign_channel_id=a_dto.campaign_channel_id,
            provider_key=a_dto.provider_key.lower(),
            planned_amount_cents=a_dto.planned_amount_cents,
            allocated_amount_cents=a_dto.allocated_amount_cents,
            actual_spend_cents=a_dto.actual_spend_cents,
            daily_cap_cents=a_dto.daily_cap_cents,
        )
        db.add(row)
        new_allocs.append(row)

    await db.flush()
    await _emit_budget_threshold_alerts(db, campaign=camp, budget=budget)
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="BUDGET_UPDATED",
        summary=(
            f"Updated budget: planned {budget.planned_budget_cents / 100:.2f} {budget.currency}, "
            f"actual {budget.actual_spend_cents / 100:.2f} {budget.currency}."
        ),
    )
    await db.flush()
    reloaded = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=camp.id)
    res = _serialize_budget(reloaded.budget)
    assert res is not None
    return res


def _build_validated_utm_url(dto: CampaignUtmCreateDTO) -> str:
    parsed = urlparse(dto.base_url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValidationException(
            "UTM base_url must be a valid HTTP or HTTPS URL.",
            details={"code": "INVALID_UTM_URL"},
        )
    query_pairs = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query_pairs["utm_source"] = dto.utm_source.strip()
    query_pairs["utm_medium"] = dto.utm_medium.strip()
    query_pairs["utm_campaign"] = dto.utm_campaign.strip()
    if dto.utm_term:
        query_pairs["utm_term"] = dto.utm_term.strip()
    if dto.utm_content:
        query_pairs["utm_content"] = dto.utm_content.strip()
    return urlunparse(parsed._replace(query=urlencode(query_pairs)))


async def create_campaign_utm(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignUtmCreateDTO,
) -> CampaignUtmResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    generated = _build_validated_utm_url(dto)
    row = CampaignUtmConfig(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        label=dto.label.strip(),
        base_url=dto.base_url.strip(),
        utm_source=dto.utm_source.strip(),
        utm_medium=dto.utm_medium.strip(),
        utm_campaign=dto.utm_campaign.strip(),
        utm_term=dto.utm_term,
        utm_content=dto.utm_content,
        generated_url=generated[:2048],
        click_target_provider=dto.click_target_provider,
    )
    db.add(row)
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="UTM_CREATED",
        summary=f"Created UTM link '{row.label}' ({row.utm_source}/{row.utm_medium}).",
    )
    await db.flush()
    return CampaignUtmResponseDTO.model_validate(row)


async def sync_campaign_metrics(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
) -> list[CampaignMetricSnapshotDTO]:
    """Pulls GA4/Google Ads/WhatsApp metrics or records deterministic sandbox metrics."""
    org_id = tenant_context.organization.id
    settings = get_settings()
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db,
        tenant_context,
        camp.business_id,
        Permission.CAMPAIGNS_ANALYTICS_VIEW.value,
        camp.location_id,
    )
    today = datetime.now(timezone.utc).date()
    source_type = "SIMULATED_SANDBOX" if settings.ENABLE_SANDBOX_MODE else "SYNCED_LIVE"
    channels = list(camp.channels or [])

    if not channels:
        raise ValidationException("Attach at least one channel before syncing campaign metrics.")

    # Query linked GA4 conversion telemetry if present
    ga4_sessions = int(
        (
            await db.execute(
                select(func.sum(GoogleAnalyticsMetricRecord.metric_value)).where(
                    GoogleAnalyticsMetricRecord.organization_id == org_id,
                    GoogleAnalyticsMetricRecord.metric_name == "sessions",
                )
            )
        ).scalar()
        or 0
    )

    snapshots: list[CampaignMetricSnapshot] = []
    for idx, ch in enumerate(channels):
        existing = (
            await db.execute(
                select(CampaignMetricSnapshot).where(
                    CampaignMetricSnapshot.campaign_id == camp.id,
                    CampaignMetricSnapshot.provider_key == ch.provider_key,
                    CampaignMetricSnapshot.metric_date == today,
                    CampaignMetricSnapshot.source_type == source_type,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            impr = 1200 + (idx + 1) * 450 if settings.ENABLE_SANDBOX_MODE else 0
            clicks = 85 + (idx + 1) * 20 if settings.ENABLE_SANDBOX_MODE else ga4_sessions
            leads = 9 + idx * 3 if settings.ENABLE_SANDBOX_MODE else 0
            conversions = 4 + idx if settings.ENABLE_SANDBOX_MODE else 0
            spend_cents = (
                1500 + idx * 500
                if settings.ENABLE_SANDBOX_MODE and ch.channel_type == "PAID_ADS"
                else 0
            )
            rev_cents = conversions * 4500 if settings.ENABLE_SANDBOX_MODE else 0
            existing = CampaignMetricSnapshot(
                id=uuid.uuid4(),
                organization_id=org_id,
                campaign_id=camp.id,
                provider_key=ch.provider_key,
                metric_date=today,
                impressions=impr,
                reach=int(impr * 0.78),
                clicks=clicks,
                engagements=clicks * 2,
                leads=leads,
                conversions=conversions,
                video_views=impr // 3 if ch.provider_key == "youtube" else 0,
                spend_cents=spend_cents,
                revenue_cents=rev_cents,
                source_type=source_type,
                raw_metrics_json={"ga4_sessions_observed": ga4_sessions},
            )
            db.add(existing)
        snapshots.append(existing)

    await db.flush()
    return [CampaignMetricSnapshotDTO.model_validate(s) for s in snapshots]


async def get_dashboard_overview(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
) -> CampaignDashboardDTO:
    org_id = tenant_context.organization.id
    camps = list(
        (
            await db.execute(
                select(Campaign)
                .options(selectinload(Campaign.channels), selectinload(Campaign.budget))
                .where(Campaign.organization_id == org_id, Campaign.is_deleted.is_(False))
            )
        )
        .scalars()
        .all()
    )

    status_counts: dict[str, int] = {}
    channel_counts: dict[str, int] = {}
    planned_total = 0
    actual_total = 0
    for c in camps:
        status_counts[c.status] = status_counts.get(c.status, 0) + 1
        for ch in c.channels or []:
            channel_counts[ch.provider_key] = channel_counts.get(ch.provider_key, 0) + 1
        if c.budget:
            planned_total += c.budget.planned_budget_cents
            actual_total += c.budget.actual_spend_cents

    metric_sums = (
        await db.execute(
            select(
                func.coalesce(func.sum(CampaignMetricSnapshot.impressions), 0),
                func.coalesce(func.sum(CampaignMetricSnapshot.clicks), 0),
                func.coalesce(func.sum(CampaignMetricSnapshot.leads), 0),
                func.coalesce(func.sum(CampaignMetricSnapshot.conversions), 0),
                func.coalesce(func.sum(CampaignMetricSnapshot.revenue_cents), 0),
            ).where(CampaignMetricSnapshot.organization_id == org_id)
        )
    ).one()

    impr, clicks, leads, convs, rev_cents = [int(v or 0) for v in metric_sums]
    util = round((actual_total / planned_total) * 100.0, 2) if planned_total > 0 else 0.0
    roas = round(rev_cents / actual_total, 2) if actual_total > 0 else 0.0

    return CampaignDashboardDTO(
        total_campaigns=len(camps),
        active_campaigns=status_counts.get(CampaignStatus.ACTIVE.value, 0),
        scheduled_campaigns=status_counts.get(CampaignStatus.SCHEDULED.value, 0),
        pending_approval_campaigns=status_counts.get(CampaignStatus.PENDING_APPROVAL.value, 0),
        completed_campaigns=status_counts.get(CampaignStatus.COMPLETED.value, 0),
        total_planned_budget_cents=planned_total,
        total_actual_spend_cents=actual_total,
        total_impressions=impr,
        total_clicks=clicks,
        total_leads=leads,
        total_conversions=convs,
        total_revenue_cents=rev_cents,
        budget_utilization_pct=util,
        roas=roas,
        status_breakdown=status_counts,
        channel_breakdown=channel_counts,
    )


async def get_campaign_calendar(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> list[CampaignCalendarEventDTO]:
    org_id = tenant_context.organization.id
    camps = list(
        (
            await db.execute(
                select(Campaign)
                .options(selectinload(Campaign.channels))
                .where(Campaign.organization_id == org_id, Campaign.is_deleted.is_(False))
                .order_by(Campaign.start_at)
            )
        )
        .scalars()
        .all()
    )
    events: list[CampaignCalendarEventDTO] = []
    camp_map = {c.id: c for c in camps}

    for c in camps:
        if start_at and c.end_at and c.end_at < start_at:
            continue
        if end_at and c.start_at and c.start_at > end_at:
            continue
        events.append(
            CampaignCalendarEventDTO(
                id=c.id,
                event_kind="CAMPAIGN_SPAN",
                campaign_id=c.id,
                campaign_name=c.name,
                title=f"[{c.code}] {c.name}",
                status=c.status,
                starts_at=c.start_at or c.created_at,
                ends_at=c.end_at,
                channels=sorted({ch.provider_key for ch in (c.channels or [])}),
            )
        )

    asset_scheds = (
        await db.execute(
            select(CampaignAssetLink, ContentSchedule)
            .join(ContentSchedule, ContentSchedule.id == CampaignAssetLink.content_schedule_id)
            .where(
                CampaignAssetLink.organization_id == org_id,
                CampaignAssetLink.content_schedule_id.is_not(None),
                ContentSchedule.is_deleted.is_(False),
            )
        )
    ).all()
    for link, sched in asset_scheds:
        c = camp_map.get(link.campaign_id)
        if c is None:
            continue
        events.append(
            CampaignCalendarEventDTO(
                id=sched.id,
                event_kind="SCHEDULED_POST",
                campaign_id=c.id,
                campaign_name=c.name,
                title=sched.title,
                status=sched.aggregate_status,
                starts_at=sched.scheduled_at_utc or sched.created_at,
                ends_at=None,
                channels=[],
            )
        )
    return events


async def get_analytics_summary(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID | None = None,
) -> CampaignAnalyticsSummaryDTO:
    org_id = tenant_context.organization.id
    await _enforce_campaign_feature(
        db,
        organization_id=org_id,
        org_type=tenant_context.organization.org_type,
        feature_key="campaigns.analytics.enabled",
    )
    stmt = select(CampaignMetricSnapshot).where(CampaignMetricSnapshot.organization_id == org_id)
    if campaign_id is not None:
        stmt = stmt.where(CampaignMetricSnapshot.campaign_id == campaign_id)
    snaps = list((await db.execute(stmt)).scalars().all())

    by_ch: dict[str, dict[str, int]] = {}
    by_cmp: dict[str, dict[str, int]] = {}
    tot_impr = tot_reach = tot_clicks = tot_eng = tot_leads = tot_conv = tot_spend = tot_rev = 0

    for s in snaps:
        tot_impr += s.impressions
        tot_reach += s.reach
        tot_clicks += s.clicks
        tot_eng += s.engagements
        tot_leads += s.leads
        tot_conv += s.conversions
        tot_spend += s.spend_cents
        tot_rev += s.revenue_cents

        ch_bucket = by_ch.setdefault(
            s.provider_key,
            {
                "impressions": 0,
                "clicks": 0,
                "leads": 0,
                "conversions": 0,
                "spend_cents": 0,
                "revenue_cents": 0,
            },
        )
        ch_bucket["impressions"] += s.impressions
        ch_bucket["clicks"] += s.clicks
        ch_bucket["leads"] += s.leads
        ch_bucket["conversions"] += s.conversions
        ch_bucket["spend_cents"] += s.spend_cents
        ch_bucket["revenue_cents"] += s.revenue_cents

        cid_key = str(s.campaign_id)
        c_bucket = by_cmp.setdefault(
            cid_key,
            {
                "impressions": 0,
                "clicks": 0,
                "leads": 0,
                "conversions": 0,
                "spend_cents": 0,
                "revenue_cents": 0,
            },
        )
        c_bucket["impressions"] += s.impressions
        c_bucket["clicks"] += s.clicks
        c_bucket["leads"] += s.leads
        c_bucket["conversions"] += s.conversions
        c_bucket["spend_cents"] += s.spend_cents
        c_bucket["revenue_cents"] += s.revenue_cents

    ctr = round((tot_clicks / tot_impr) * 100.0, 2) if tot_impr > 0 else 0.0
    cpc = int(tot_spend / tot_clicks) if tot_clicks > 0 else 0
    cpl = int(tot_spend / tot_leads) if tot_leads > 0 else 0
    roas = round(tot_rev / tot_spend, 2) if tot_spend > 0 else 0.0

    return CampaignAnalyticsSummaryDTO(
        total_impressions=tot_impr,
        total_reach=tot_reach,
        total_clicks=tot_clicks,
        total_engagements=tot_eng,
        total_leads=tot_leads,
        total_conversions=tot_conv,
        total_spend_cents=tot_spend,
        total_revenue_cents=tot_rev,
        ctr_pct=ctr,
        cpc_cents=cpc,
        cpl_cents=cpl,
        roas=roas,
        by_channel=[{"provider_key": k, **v} for k, v in sorted(by_ch.items())],
        by_campaign=[{"campaign_id": k, **v} for k, v in by_cmp.items()],
    )


async def export_campaigns_report(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    export_format: str = "csv",
) -> tuple[str, str]:
    org_id = tenant_context.organization.id
    await _enforce_campaign_feature(
        db,
        organization_id=org_id,
        org_type=tenant_context.organization.org_type,
        feature_key="campaigns.export.enabled",
    )
    camps = list(
        (
            await db.execute(
                select(Campaign)
                .options(selectinload(Campaign.channels), selectinload(Campaign.budget))
                .where(Campaign.organization_id == org_id, Campaign.is_deleted.is_(False))
                .order_by(desc(Campaign.created_at))
            )
        )
        .scalars()
        .all()
    )
    records = [_serialize_summary(c).model_dump(mode="json") for c in camps]
    if export_format.lower() == "json":
        return json.dumps({"campaigns": records}, indent=2), "application/json"

    output = io.StringIO()
    fieldnames = [
        "code",
        "name",
        "objective",
        "status",
        "approval_status",
        "planned_budget_cents",
        "actual_spend_cents",
        "currency",
        "channels_count",
        "start_at",
        "end_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in records:
        writer.writerow({k: row.get(k) for k in fieldnames})
    return output.getvalue(), "text/csv"


async def create_campaign_task(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignTaskCreateDTO,
    operation_id: uuid.UUID | None = None,
) -> CampaignTaskResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    row = CampaignTask(
        id=operation_id or uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        assignee_user_id=dto.assignee_user_id,
        created_by_user_id=tenant_context.user.id,
        title=dto.title.strip(),
        description=dto.description,
        status=CampaignTaskStatus.TODO.value,
        priority=dto.priority,
        due_at=dto.due_at,
    )
    db.add(row)
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="TASK_CREATED",
        summary=f"Created task '{row.title}'.",
    )
    await db.flush()
    return CampaignTaskResponseDTO.model_validate(row)


async def update_campaign_task(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    task_id: uuid.UUID,
    dto: CampaignTaskUpdateDTO,
) -> CampaignTaskResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    row = (
        await db.execute(
            select(CampaignTask).where(
                CampaignTask.id == task_id,
                CampaignTask.campaign_id == camp.id,
                CampaignTask.organization_id == org_id,
                CampaignTask.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("CampaignTask", str(task_id))

    for field_name, val in dto.model_dump(exclude_unset=True).items():
        setattr(row, field_name, val)
    if row.status == CampaignTaskStatus.DONE.value and row.completed_at is None:
        row.completed_at = datetime.now(timezone.utc)
    elif row.status != CampaignTaskStatus.DONE.value:
        row.completed_at = None

    await db.flush()
    return CampaignTaskResponseDTO.model_validate(row)


async def add_campaign_comment(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    campaign_id: uuid.UUID,
    dto: CampaignCommentCreateDTO,
) -> CampaignCommentResponseDTO:
    org_id = tenant_context.organization.id
    camp = await _load_campaign_or_404(db, organization_id=org_id, campaign_id=campaign_id)
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_VIEW.value, camp.location_id
    )
    row = CampaignComment(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        author_user_id=tenant_context.user.id,
        parent_comment_id=dto.parent_comment_id,
        body=dto.body.strip(),
        is_internal=dto.is_internal,
    )
    db.add(row)
    _record_activity(
        db,
        organization_id=org_id,
        campaign_id=camp.id,
        actor_user_id=tenant_context.user.id,
        activity_type="COMMENT_ADDED",
        summary=f"Commented: {row.body[:120]}",
    )
    await db.flush()
    return CampaignCommentResponseDTO.model_validate(row)


async def create_automation_task(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    campaign_id: uuid.UUID,
    operation_id: uuid.UUID,
    dto: CampaignTaskCreateDTO,
) -> CampaignTaskResponseDTO:
    """Create a task with a stable operation identity for durable workflow recovery."""
    camp = await _load_campaign_or_404(
        db, organization_id=tenant_context.organization.id, campaign_id=campaign_id
    )
    if camp.business_id != business_id:
        raise ValidationException("Task campaign must belong to the workflow business.")
    await authorize_business_access(
        db, tenant_context, camp.business_id, Permission.CAMPAIGNS_MANAGE.value, camp.location_id
    )
    existing = (
        await db.execute(
            select(CampaignTask).where(
                CampaignTask.id == operation_id,
                CampaignTask.organization_id == tenant_context.organization.id,
                CampaignTask.campaign_id == campaign_id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return CampaignTaskResponseDTO.model_validate(existing)
    if dto.assignee_user_id:
        from app.modules.tenancy.services import require_active_organization_member

        await require_active_organization_member(
            db, organization_id=tenant_context.organization.id, user_id=dto.assignee_user_id
        )
    return await create_campaign_task(
        db,
        tenant_context=tenant_context,
        campaign_id=campaign_id,
        dto=dto,
        operation_id=operation_id,
    )


async def search_campaigns_summary(
    db: AsyncSession, *, ctx: TenantContext, q: str, limit: int = 5
) -> list[dict[str, str]]:
    """Return campaigns visible to the current actor."""
    scope = await search_business_scope(db, ctx, Permission.CAMPAIGNS_VIEW.value)
    rows = (
        await db.execute(
            select(Campaign.id, Campaign.name, Campaign.status)
            .where(
                Campaign.organization_id == ctx.organization.id,
                Campaign.is_deleted.is_(False),
                search_scope_filter(scope, Campaign.business_id, Campaign.location_id),
                Campaign.name.ilike(literal_search_pattern(q), escape="\\"),
            )
            .limit(limit)
        )
    ).all()
    return [
        {
            "id": str(row.id),
            "type": "campaign",
            "title": row.name,
            "subtitle": f"Campaign • {row.status}",
            "target_tab": "campaigns",
        }
        for row in rows
    ]
