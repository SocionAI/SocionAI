"""
Celery Distributed Background Tasks for Consolidated Analytics Rollup Sync & Scheduled BI Reports (Prompt 34).
Uses bounded OrganizationAsyncSession scopes with explicit role verification & idempotency.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import (
    OrganizationAsyncSession,
    assert_connection_role_safe,
    bind_organization_context,
)
from app.core.logging import get_logger
from app.core.tenancy import TenantContext
from app.modules.analytics.aggregator import run_analytics_sync
from app.modules.analytics.date_utils import resolve_date_window
from app.modules.analytics.models import BiScheduledReport
from app.modules.analytics.reports_service import execute_scheduled_report_now
from app.modules.identity.models import User
from app.modules.tenancy.models import Organization

logger = get_logger("app.modules.analytics.tasks")


async def _sweep_analytics_sync_async() -> dict:
    from app.modules.tenancy.models import Organization, OrgStatus

    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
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
                            Organization.deleted_at.is_(None),
                            Organization.status == OrgStatus.ACTIVE.value,
                        )
                    )
                )
                .scalars()
                .all()
            )
        for oid in org_ids:
            run_org_analytics_rollup_task.delay(str(oid))
        return {"organizations_queued": len(org_ids)}
    finally:
        await engine.dispose()


async def _run_org_rollup_async(organization_id: uuid.UUID) -> dict:
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with engine.connect() as conn:
            await assert_connection_role_safe(conn)
        async with sessions() as db:
            await bind_organization_context(db, organization_id)
            window = resolve_date_window(preset="last_7d")
            runs = await run_analytics_sync(
                db,
                organization_id=organization_id,
                start_date=window.start_date,
                end_date=window.end_date,
                timezone_name="UTC",
            )
            await db.commit()
            return {"organization_id": str(organization_id), "runs_recorded": len(runs)}
    finally:
        await engine.dispose()


async def _sweep_scheduled_reports_async() -> dict:
    from app.modules.tenancy.models import OrgStatus

    engine = create_async_engine(get_settings().DATABASE_URL, pool_size=2, max_overflow=2)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    now = datetime.now(timezone.utc)
    processed = 0
    try:
        async with engine.connect() as conn:
            await assert_connection_role_safe(conn)
        async with sessions() as db:
            org_ids = list(
                (
                    await db.execute(
                        select(Organization.id).where(
                            Organization.deleted_at.is_(None),
                            Organization.status == OrgStatus.ACTIVE.value,
                        )
                    )
                )
                .scalars()
                .all()
            )
            due_org_ids: list[uuid.UUID] = []
            for org_id in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(org_id)},
                )
                has_due = (
                    await db.execute(
                        select(BiScheduledReport.id)
                        .where(
                            BiScheduledReport.is_active.is_(True),
                            BiScheduledReport.deleted_at.is_(None),
                            BiScheduledReport.next_run_at.is_not(None),
                            BiScheduledReport.next_run_at <= now + timedelta(seconds=30),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if has_due is not None:
                    due_org_ids.append(org_id)

        for org_id in due_org_ids:
            async with sessions() as db:
                await bind_organization_context(db, org_id)
                due = (
                    (
                        await db.execute(
                            select(BiScheduledReport).where(
                                BiScheduledReport.is_active.is_(True),
                                BiScheduledReport.deleted_at.is_(None),
                                BiScheduledReport.next_run_at.is_not(None),
                                BiScheduledReport.next_run_at <= now + timedelta(seconds=30),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if not due:
                    continue
                org_obj = (
                    await db.execute(select(Organization).where(Organization.id == org_id))
                ).scalar_one_or_none() or Organization(
                    id=org_id, name="Tenant", status="ACTIVE", created_by=org_id
                )
                for sched_row in due:
                    actor_id = sched_row.created_by_user_id or org_obj.created_by
                    actor_user = (
                        await db.execute(select(User).where(User.id == actor_id))
                    ).scalar_one_or_none() or User(
                        id=actor_id,
                        email="scheduler@socionai.internal",
                        full_name="Scheduled BI Runner",
                        password_hash="disabled",
                    )
                    ctx = TenantContext(
                        user=actor_user,
                        organization=org_obj,
                        role="OWNER",
                    )
                    await execute_scheduled_report_now(db, ctx=ctx, schedule_id=sched_row.id)
                    processed += 1
                await db.commit()
        return {"scheduled_reports_executed": processed}
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.analytics.tasks.run_analytics_rollup_sync_sweep_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=2,
)
def run_analytics_rollup_sync_sweep_task() -> dict:
    return asyncio.run(_sweep_analytics_sync_async())


@celery_app.task(
    name="app.modules.analytics.tasks.run_org_analytics_rollup_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def run_org_analytics_rollup_task(organization_id: str) -> dict:
    return asyncio.run(_run_org_rollup_async(uuid.UUID(organization_id)))


@celery_app.task(
    name="app.modules.analytics.tasks.run_bi_scheduled_reports_sweep_task",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def run_bi_scheduled_reports_sweep_task() -> dict:
    return asyncio.run(_sweep_scheduled_reports_async())
