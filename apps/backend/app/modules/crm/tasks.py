"""Celery Background Tasks & Sweeps for Enterprise CRM (Prompt 35)."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import exists, or_, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import (
    OrganizationAsyncSession,
    assert_connection_role_safe,
    bind_organization_context,
)
from app.modules.crm.models import (
    CrmActivity,
    CrmActivityStatus,
    CrmContact,
    CrmLifecycleHistory,
    CrmSettings,
)
from app.modules.crm.service import emit_crm_event
from app.modules.crm.timeline_service import notify_overdue_activities_for_org
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.tenancy.models import Organization, OrgStatus


async def _run_crm_overdue_and_retention_sweep() -> dict[str, int]:
    notified_total = 0
    inactive_total = 0
    now = datetime.now(timezone.utc)
    engine = create_async_engine(get_settings().DATABASE_URL, pool_size=2, max_overflow=2)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with engine.connect() as conn:
            await assert_connection_role_safe(conn)
        async with sessions() as db:
            org_ids = list(
                (
                    await db.execute(
                        select(Organization.id).where(
                            Organization.status == OrgStatus.ACTIVE.value,
                            Organization.is_deleted.is_(False),
                        )
                    )
                )
                .scalars()
                .all()
            )
            candidate_org_ids: list[uuid.UUID] = []
            for org_id in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(org_id)},
                )
                has_work = (
                    await db.execute(
                        select(
                            or_(
                                exists(
                                    select(CrmActivity.id).where(
                                        CrmActivity.organization_id == org_id,
                                        CrmActivity.is_deleted.is_(False),
                                        CrmActivity.status.in_(
                                            [
                                                CrmActivityStatus.OPEN.value,
                                                CrmActivityStatus.IN_PROGRESS.value,
                                            ]
                                        ),
                                        CrmActivity.due_at.is_not(None),
                                        CrmActivity.due_at < now,
                                        CrmActivity.overdue_notified_at.is_(None),
                                    )
                                ),
                                exists(
                                    select(CrmContact.id).where(
                                        CrmContact.organization_id == org_id,
                                        CrmContact.is_deleted.is_(False),
                                        CrmContact.lifecycle_stage_key.in_(
                                            ["CUSTOMER", "ACTIVE_CUSTOMER"]
                                        ),
                                        CrmContact.last_interaction_at.is_not(None),
                                    )
                                ),
                            )
                        )
                    )
                ).scalar_one()
                if has_work:
                    candidate_org_ids.append(org_id)

        for org_id in candidate_org_ids:
            async with sessions() as db:
                await bind_organization_context(db, org_id)
                notified_total += await notify_overdue_activities_for_org(
                    db, organization_id=org_id
                )
                settings_row = (
                    await db.execute(
                        select(CrmSettings).where(CrmSettings.organization_id == org_id)
                    )
                ).scalar_one_or_none()
                inactive_days = settings_row.inactive_customer_days if settings_row else 60
                cutoff = now - timedelta(days=inactive_days)
                stale_customers = list(
                    (
                        await db.execute(
                            select(CrmContact)
                            .where(
                                CrmContact.organization_id == org_id,
                                CrmContact.is_deleted.is_(False),
                                CrmContact.lifecycle_stage_key.in_(["CUSTOMER", "ACTIVE_CUSTOMER"]),
                                CrmContact.last_interaction_at.is_not(None),
                                CrmContact.last_interaction_at < cutoff,
                            )
                            .limit(50)
                        )
                    )
                    .scalars()
                    .all()
                )
                for ct in stale_customers:
                    prev = ct.lifecycle_stage_key
                    ct.lifecycle_stage_key = "INACTIVE"
                    ct.customer_status = "INACTIVE"
                    db.add(
                        CrmLifecycleHistory(
                            id=uuid.uuid4(),
                            organization_id=org_id,
                            contact_id=ct.id,
                            from_stage_key=prev,
                            to_stage_key="INACTIVE",
                            trigger_source="INACTIVITY_SWEEP",
                            reason=f"No interaction for {inactive_days} days",
                        )
                    )
                    await emit_publishing_notification(
                        db,
                        organization_id=org_id,
                        business_id=ct.business_id,
                        recipient_user_id=ct.owner_user_id,
                        notification_type="CRM_CUSTOMER_INACTIVE",
                        severity="INFO",
                        title=f"Customer marked Inactive: {ct.full_name}",
                        message=f"No recorded interaction in the last {inactive_days} days.",
                        dedup_key=f"crm-inactive:{ct.id}:{cutoff.date().isoformat()}",
                    )
                    emit_crm_event(
                        db,
                        organization_id=org_id,
                        business_id=ct.business_id,
                        event_type="crm.customer_inactive",
                        facts={"contact_id": str(ct.id), "lifecycle_stage": "INACTIVE"},
                    )
                    inactive_total += 1
                await db.commit()
    finally:
        await engine.dispose()
    return {"overdue_notified": notified_total, "customers_marked_inactive": inactive_total}


@celery_app.task(name="app.modules.crm.tasks.run_crm_overdue_and_retention_sweep_task")
def run_crm_overdue_and_retention_sweep_task() -> dict[str, int]:
    return asyncio.run(_run_crm_overdue_and_retention_sweep())
