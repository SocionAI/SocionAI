"""
Celery Background Scheduler Sweep & Per-Org Lifecycle Execution for Campaigns.
Transitions due SCHEDULED approved campaigns -> ACTIVE, completes expired ACTIVE
campaigns -> COMPLETED, and checks budget alert thresholds using pooled async sessions.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.integrations.tasks import _with_tenant_async_session

logger = get_logger("socionai.campaigns.tasks")


async def process_org_campaigns_lifecycle(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    now: datetime | None = None,
) -> dict[str, int]:
    """Executes due scheduled activations, end-date completions, and budget threshold alerts."""
    from app.modules.campaigns.models import (
        Campaign,
        CampaignActivity,
        CampaignBudget,
        CampaignStatus,
        CampaignStatusHistory,
    )
    from app.modules.campaigns.service import _emit_budget_threshold_alerts

    current_time = now or datetime.now(timezone.utc)
    activated = 0
    completed = 0
    budget_alerts = 0

    due_scheduled = list(
        (
            await db.execute(
                select(Campaign)
                .where(
                    Campaign.organization_id == organization_id,
                    Campaign.is_deleted.is_(False),
                    Campaign.status == CampaignStatus.SCHEDULED.value,
                    Campaign.start_at.is_not(None),
                    Campaign.start_at <= current_time,
                )
                .with_for_update(of=Campaign, skip_locked=True)
            )
        )
        .scalars()
        .all()
    )

    for camp in due_scheduled:
        if camp.approval_required and camp.approval_status.upper() != "APPROVED":
            continue
        prev = camp.status
        camp.status = CampaignStatus.ACTIVE.value
        camp.activated_at = camp.activated_at or current_time
        activated += 1
        db.add(
            CampaignStatusHistory(
                id=uuid.uuid4(),
                organization_id=organization_id,
                campaign_id=camp.id,
                from_status=prev,
                to_status=CampaignStatus.ACTIVE.value,
                reason="Scheduled campaign start window reached via lifecycle scheduler.",
            )
        )
        db.add(
            CampaignActivity(
                id=uuid.uuid4(),
                organization_id=organization_id,
                campaign_id=camp.id,
                activity_type="CAMPAIGN_AUTO_ACTIVATED",
                summary=f"Campaign '{camp.name}' activated on schedule.",
                details_json={
                    "scheduled_start_at": camp.start_at.isoformat() if camp.start_at else None
                },
            )
        )

    due_complete = list(
        (
            await db.execute(
                select(Campaign)
                .where(
                    Campaign.organization_id == organization_id,
                    Campaign.is_deleted.is_(False),
                    Campaign.status == CampaignStatus.ACTIVE.value,
                    Campaign.end_at.is_not(None),
                    Campaign.end_at <= current_time,
                )
                .with_for_update(of=Campaign, skip_locked=True)
            )
        )
        .scalars()
        .all()
    )
    for camp in due_complete:
        prev = camp.status
        camp.status = CampaignStatus.COMPLETED.value
        camp.completed_at = camp.completed_at or current_time
        completed += 1
        db.add(
            CampaignStatusHistory(
                id=uuid.uuid4(),
                organization_id=organization_id,
                campaign_id=camp.id,
                from_status=prev,
                to_status=CampaignStatus.COMPLETED.value,
                reason="Campaign end date reached.",
            )
        )
        db.add(
            CampaignActivity(
                id=uuid.uuid4(),
                organization_id=organization_id,
                campaign_id=camp.id,
                activity_type="CAMPAIGN_AUTO_COMPLETED",
                summary=f"Campaign '{camp.name}' completed at scheduled end date.",
            )
        )

    active_budgets = list(
        (
            await db.execute(
                select(CampaignBudget)
                .join(Campaign, Campaign.id == CampaignBudget.campaign_id)
                .where(
                    Campaign.organization_id == organization_id,
                    Campaign.is_deleted.is_(False),
                    Campaign.status.in_([CampaignStatus.ACTIVE.value, CampaignStatus.PAUSED.value]),
                    CampaignBudget.planned_budget_cents > 0,
                )
                .with_for_update(of=CampaignBudget, skip_locked=True)
                .execution_options(populate_existing=True)
            )
        )
        .scalars()
        .all()
    )
    for bgt in active_budgets:
        camp = await db.get(Campaign, bgt.campaign_id)
        if camp is not None:
            emitted = await _emit_budget_threshold_alerts(db, campaign=camp, budget=bgt)
            if emitted:
                budget_alerts += 1

    await db.flush()
    return {
        "activated": activated,
        "completed": completed,
        "budget_alerts": budget_alerts,
    }


async def _find_orgs_with_due_campaigns() -> list[str]:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.campaigns.models import Campaign, CampaignStatus
            from app.modules.tenancy.models import Organization

            org_ids = list(
                (
                    await db.execute(
                        select(Organization.id).where(Organization.is_deleted.is_(False))
                    )
                )
                .scalars()
                .all()
            )
            matched: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                found = (
                    await db.execute(
                        select(Campaign.id)
                        .where(
                            Campaign.organization_id == oid,
                            Campaign.is_deleted.is_(False),
                            Campaign.status.in_(
                                [CampaignStatus.SCHEDULED.value, CampaignStatus.ACTIVE.value]
                            ),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if found is not None:
                    matched.append(str(oid))
            return matched
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.campaigns.tasks.process_org_campaigns_lifecycle_task",
    bind=True,
)
def process_org_campaigns_lifecycle_task(self, organization_id: str) -> dict[str, Any]:
    async def _run(db: AsyncSession) -> dict[str, Any]:
        res = await process_org_campaigns_lifecycle(db, organization_id=uuid.UUID(organization_id))
        await db.commit()
        return res

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.campaigns.tasks.run_campaigns_lifecycle_sweep_task",
    bind=True,
)
def run_campaigns_lifecycle_sweep_task(self) -> dict[str, Any]:
    org_ids = asyncio.run(_find_orgs_with_due_campaigns())
    for oid in org_ids:
        process_org_campaigns_lifecycle_task.delay(oid)
    return {"dispatched_orgs": len(org_ids)}
