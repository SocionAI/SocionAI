"""CRM Analytics & BI Integration Service (Prompt 35 §16)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.database import bind_organization_context
from app.core.tenancy import TenantContext
from app.modules.campaigns.models import CampaignBudget
from app.modules.crm.models import (
    CrmContact,
    CrmExportJob,
    CrmImportJob,
    CrmLead,
    CrmOpportunity,
    CrmPipeline,
    CrmSegment,
    CrmSettings,
)
from app.modules.tenancy.models import Organization


async def get_crm_analytics(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    start_date: date | None = None,
    end_date: date | None = None,
    owner_user_id: uuid.UUID | None = None,
    source_key: str | None = None,
    campaign_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    pipeline_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    if not ctx.has_permission(Permission.CRM_ANALYTICS_VIEW.value) and not ctx.has_permission(
        Permission.ANALYTICS_VIEW.value
    ):
        raise PermissionDeniedException(Permission.CRM_ANALYTICS_VIEW.value)

    org_id = ctx.organization.id
    start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc) if start_date else None
    end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc) if end_date else None

    contacts_stmt = select(CrmContact).where(
        CrmContact.organization_id == org_id,
        CrmContact.is_deleted.is_(False),
        CrmContact.merged_into_contact_id.is_(None),
    )
    leads_stmt = select(CrmLead).where(
        CrmLead.organization_id == org_id, CrmLead.is_deleted.is_(False)
    )
    opps_stmt = select(CrmOpportunity).where(
        CrmOpportunity.organization_id == org_id, CrmOpportunity.is_deleted.is_(False)
    )

    if owner_user_id:
        contacts_stmt = contacts_stmt.where(CrmContact.owner_user_id == owner_user_id)
        leads_stmt = leads_stmt.where(CrmLead.owner_user_id == owner_user_id)
        opps_stmt = opps_stmt.where(CrmOpportunity.owner_user_id == owner_user_id)
    if location_id:
        contacts_stmt = contacts_stmt.where(CrmContact.location_id == location_id)
        leads_stmt = leads_stmt.where(CrmLead.location_id == location_id)
        opps_stmt = opps_stmt.where(CrmOpportunity.location_id == location_id)
    if source_key:
        leads_stmt = leads_stmt.where(CrmLead.source_key == source_key.upper())
    if campaign_id:
        leads_stmt = leads_stmt.where(CrmLead.campaign_id == campaign_id)
        opps_stmt = opps_stmt.where(CrmOpportunity.campaign_id == campaign_id)
    if pipeline_id:
        opps_stmt = opps_stmt.where(CrmOpportunity.pipeline_id == pipeline_id)
    if start_dt:
        leads_stmt = leads_stmt.where(CrmLead.created_at >= start_dt)
        opps_stmt = opps_stmt.where(CrmOpportunity.created_at >= start_dt)
    if end_dt:
        leads_stmt = leads_stmt.where(CrmLead.created_at <= end_dt)
        opps_stmt = opps_stmt.where(CrmOpportunity.created_at <= end_dt)

    contacts = list((await db.execute(contacts_stmt)).scalars().all())
    leads = list((await db.execute(leads_stmt)).scalars().all())
    opps = list((await db.execute(opps_stmt)).scalars().all())

    # Leads metrics & trends
    new_leads_by_day: dict[str, int] = defaultdict(int)
    source_perf: dict[str, dict[str, Any]] = {}
    qualified_count = 0
    converted_count = 0
    response_seconds: list[float] = []

    for ld in leads:
        day_str = ld.created_at.date().isoformat()
        new_leads_by_day[day_str] += 1
        src = source_perf.setdefault(
            ld.source_key, {"source_key": ld.source_key, "total": 0, "qualified": 0, "converted": 0}
        )
        src["total"] += 1
        if ld.status in {"QUALIFIED", "HIGH_PRIORITY", "CONVERTED"}:
            qualified_count += 1
            src["qualified"] += 1
        if ld.status == "CONVERTED":
            converted_count += 1
            src["converted"] += 1
        if ld.first_response_at and ld.first_response_at >= ld.created_at:
            response_seconds.append((ld.first_response_at - ld.created_at).total_seconds())

    total_leads = len(leads)
    qualification_rate = round((qualified_count / total_leads) * 100, 1) if total_leads else 0.0
    conversion_rate = round((converted_count / total_leads) * 100, 1) if total_leads else 0.0
    avg_response_hours = (
        round((sum(response_seconds) / len(response_seconds)) / 3600.0, 2)
        if response_seconds
        else None
    )

    # Opportunity & pipeline metrics
    open_opps = [o for o in opps if o.status == "OPEN"]
    won_opps = [o for o in opps if o.status == "WON"]
    lost_opps = [o for o in opps if o.status == "LOST"]
    pipeline_value_cents = sum(o.amount_cents for o in open_opps)
    won_revenue_cents = sum(o.amount_cents for o in won_opps)
    closed_total = len(won_opps) + len(lost_opps)
    win_rate = round((len(won_opps) / closed_total) * 100, 1) if closed_total else 0.0
    sales_cycle_days = [
        max(0.0, (o.closed_at - o.created_at).total_seconds() / 86400.0)
        for o in won_opps
        if o.closed_at is not None
    ]
    avg_sales_cycle_days = (
        round(sum(sales_cycle_days) / len(sales_cycle_days), 1) if sales_cycle_days else None
    )

    # Lifecycle, retention & churn
    lifecycle_dist: dict[str, int] = defaultdict(int)
    customers_total = 0
    retained_customers = 0
    churned_customers = 0
    for c in contacts:
        lifecycle_dist[c.lifecycle_stage_key] += 1
        if c.lifecycle_stage_key in {
            "CUSTOMER",
            "ACTIVE_CUSTOMER",
            "REPEAT_CUSTOMER",
            "AT_RISK",
            "INACTIVE",
            "CHURNED",
        }:
            customers_total += 1
            if c.lifecycle_stage_key == "CHURNED":
                churned_customers += 1
            elif c.lifecycle_stage_key in {"CUSTOMER", "ACTIVE_CUSTOMER", "REPEAT_CUSTOMER"}:
                retained_customers += 1

    retention_rate = (
        round((retained_customers / customers_total) * 100, 1) if customers_total else None
    )
    churn_rate = round((churned_customers / customers_total) * 100, 1) if customers_total else None

    # Team performance
    team_perf: dict[str, dict[str, Any]] = {}
    for ld in leads:
        uid = str(ld.owner_user_id) if ld.owner_user_id else "unassigned"
        entry = team_perf.setdefault(
            uid, {"owner_user_id": uid, "leads": 0, "opportunities_won": 0, "won_revenue_cents": 0}
        )
        entry["leads"] += 1
    for op in won_opps:
        uid = str(op.owner_user_id) if op.owner_user_id else "unassigned"
        entry = team_perf.setdefault(
            uid, {"owner_user_id": uid, "leads": 0, "opportunities_won": 0, "won_revenue_cents": 0}
        )
        entry["opportunities_won"] += 1
        entry["won_revenue_cents"] += op.amount_cents

    # Honest CAC & Revenue Attribution check
    attributed_won = [o for o in won_opps if o.campaign_id is not None]
    attributed_revenue_cents = sum(o.amount_cents for o in attributed_won)
    campaign_spend_cents = 0
    if attributed_won:
        camp_ids = {o.campaign_id for o in attributed_won if o.campaign_id}
        budgets = list(
            (
                await db.execute(
                    select(CampaignBudget).where(
                        CampaignBudget.organization_id == org_id,
                        CampaignBudget.campaign_id.in_(camp_ids),
                    )
                )
            )
            .scalars()
            .all()
        )
        campaign_spend_cents = sum(b.actual_spend_cents for b in budgets)

    cac_cents = (
        int(campaign_spend_cents / customers_total)
        if campaign_spend_cents > 0 and customers_total > 0
        else None
    )

    data_limitations: list[str] = []
    if not response_seconds:
        data_limitations.append(
            "Average lead response time unavailable until outbound activities or responses are logged."
        )
    if cac_cents is None:
        data_limitations.append(
            "Customer Acquisition Cost (CAC) requires verified campaign actual_spend_cents > 0 and converted customers."
        )
    if not attributed_won:
        data_limitations.append(
            "Campaign revenue attribution reflects only won opportunities explicitly linked to a campaign_id."
        )

    return {
        "total_contacts": len(contacts),
        "total_leads": total_leads,
        "new_leads_over_time": [
            {"date": d, "count": cnt} for d, cnt in sorted(new_leads_by_day.items())
        ],
        "lead_source_performance": list(source_perf.values()),
        "lead_conversion_rate_pct": conversion_rate,
        "lead_qualification_rate_pct": qualification_rate,
        "average_lead_response_hours": avg_response_hours,
        "pipeline_value_cents": pipeline_value_cents,
        "won_revenue_cents": won_revenue_cents,
        "attributed_revenue_cents": attributed_revenue_cents,
        "opportunity_win_rate_pct": win_rate,
        "average_sales_cycle_days": avg_sales_cycle_days,
        "won_opportunities_count": len(won_opps),
        "lost_opportunities_count": len(lost_opps),
        "customer_acquisition_cost_cents": cac_cents,
        "customer_retention_rate_pct": retention_rate,
        "customer_churn_rate_pct": churn_rate,
        "lifecycle_distribution": [
            {"stage_key": k, "count": v} for k, v in sorted(lifecycle_dist.items())
        ],
        "team_performance": list(team_perf.values()),
        "data_limitations": data_limitations,
    }


async def get_admin_crm_overview(db: AsyncSession) -> dict[str, Any]:
    """Cross-tenant aggregate CRM adoption & operational metrics (zero raw PII)."""
    org_ids = list(
        (await db.execute(select(Organization.id).where(Organization.deleted_at.is_(None))))
        .scalars()
        .all()
    )
    totals: dict[str, Any] = {
        "organizations_total": len(org_ids),
        "crm_enabled_organizations": 0,
        "total_contacts": 0,
        "total_leads": 0,
        "qualified_leads": 0,
        "converted_leads": 0,
        "total_opportunities": 0,
        "won_opportunities": 0,
        "active_pipelines": 0,
        "active_segments": 0,
        "import_jobs_total": 0,
        "export_jobs_total": 0,
        "privacy_notice": "Aggregated non-PII CRM governance counts across active organizations.",
    }
    for org_id in org_ids:
        await bind_organization_context(db, org_id)
        settings_exists = (
            await db.execute(
                select(func.count(CrmSettings.id)).where(CrmSettings.organization_id == org_id)
            )
        ).scalar()
        if int(settings_exists or 0) > 0:
            totals["crm_enabled_organizations"] += 1

        totals["total_contacts"] += int(
            (
                await db.execute(
                    select(func.count(CrmContact.id)).where(
                        CrmContact.organization_id == org_id,
                        CrmContact.is_deleted.is_(False),
                    )
                )
            ).scalar()
            or 0
        )
        lead_rows = (
            await db.execute(
                select(CrmLead.status, func.count(CrmLead.id))
                .where(
                    CrmLead.organization_id == org_id,
                    CrmLead.is_deleted.is_(False),
                )
                .group_by(CrmLead.status)
            )
        ).all()
        for lead_status, cnt in lead_rows:
            cnt_int = int(cnt or 0)
            totals["total_leads"] += cnt_int
            if str(lead_status).upper() in {"QUALIFIED", "HIGH_PRIORITY"}:
                totals["qualified_leads"] += cnt_int
            if str(lead_status).upper() == "CONVERTED":
                totals["converted_leads"] += cnt_int

        opp_rows = (
            await db.execute(
                select(CrmOpportunity.status, func.count(CrmOpportunity.id))
                .where(
                    CrmOpportunity.organization_id == org_id,
                    CrmOpportunity.is_deleted.is_(False),
                )
                .group_by(CrmOpportunity.status)
            )
        ).all()
        for opp_status, cnt in opp_rows:
            cnt_int = int(cnt or 0)
            totals["total_opportunities"] += cnt_int
            if str(opp_status).upper() == "WON":
                totals["won_opportunities"] += cnt_int

        totals["active_pipelines"] += int(
            (
                await db.execute(
                    select(func.count(CrmPipeline.id)).where(
                        CrmPipeline.organization_id == org_id,
                        CrmPipeline.is_active.is_(True),
                    )
                )
            ).scalar()
            or 0
        )
        totals["active_segments"] += int(
            (
                await db.execute(
                    select(func.count(CrmSegment.id)).where(
                        CrmSegment.organization_id == org_id,
                        CrmSegment.is_active.is_(True),
                    )
                )
            ).scalar()
            or 0
        )
        totals["import_jobs_total"] += int(
            (
                await db.execute(
                    select(func.count(CrmImportJob.id)).where(
                        CrmImportJob.organization_id == org_id
                    )
                )
            ).scalar()
            or 0
        )
        totals["export_jobs_total"] += int(
            (
                await db.execute(
                    select(func.count(CrmExportJob.id)).where(
                        CrmExportJob.organization_id == org_id
                    )
                )
            ).scalar()
            or 0
        )

    db.info.pop("_authorized_organization_id", None)
    await db.execute(text("SELECT set_config('app.current_organization_id', '', true);"))
    return totals
