"""
Celery Distributed Tasks & Beat Sweeps for Enterprise SEO & SMO (Prompt 36).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import (
    OrganizationAsyncSession,
    assert_connection_role_safe,
    bind_organization_context,
)
from app.core.logging import get_logger
from app.modules.seo.models import SeoAuditJob, SeoAuditJobStatus, SeoAuditSchedule, SeoWebsite
from app.modules.seo.schemas import SeoAuditRunRequestDTO
from app.modules.seo.service_core import execute_website_audit
from app.modules.tenancy.models import Organization

logger = get_logger("app.modules.seo.tasks")


@asynccontextmanager
async def _worker_session() -> AsyncIterator[AsyncSession]:
    """Task-scoped NullPool session safe across repeated asyncio.run() calls."""
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with engine.connect() as conn:
            await assert_connection_role_safe(conn)
        async with sessions() as db:
            yield db
    finally:
        await engine.dispose()


async def _run_audit_job_async(organization_id: str, audit_job_id: str) -> dict[str, str]:
    org_uuid = uuid.UUID(organization_id)
    job_uuid = uuid.UUID(audit_job_id)
    async with _worker_session() as db:
        await bind_organization_context(db, org_uuid)
        job = (
            await db.execute(
                select(SeoAuditJob).where(
                    SeoAuditJob.id == job_uuid,
                    SeoAuditJob.organization_id == org_uuid,
                )
            )
        ).scalar_one_or_none()
        if job is None or job.status not in (
            SeoAuditJobStatus.QUEUED.value,
            SeoAuditJobStatus.RUNNING.value,
        ):
            return {"status": "SKIPPED", "job_id": audit_job_id}
        org = (
            await db.execute(select(Organization).where(Organization.id == org_uuid))
        ).scalar_one_or_none()
        if org is None:
            return {"status": "ORG_NOT_FOUND"}
        from app.core.tenancy import TenantContext

        ctx = TenantContext(user=None, organization=org, membership=None, role="ADMIN")
        executed = await execute_website_audit(
            db,
            ctx=ctx,
            payload=SeoAuditRunRequestDTO(
                website_id=job.website_id,
                max_pages=job.max_pages,
                max_depth=job.max_depth,
                respect_robots_txt=job.respect_robots_txt,
                run_async=False,
            ),
            schedule_id=job.schedule_id,
            trigger_type=job.trigger_type,
            existing_job_id=job.id,
        )
        await db.commit()
        return {"status": executed.status, "job_id": str(executed.id)}


async def _run_scheduled_audits_sweep_async() -> dict[str, int]:
    now = datetime.now(timezone.utc)
    dispatched = 0
    async with _worker_session() as db:
        due = list(
            (
                await db.execute(
                    select(SeoAuditSchedule).where(
                        SeoAuditSchedule.is_active.is_(True),
                        SeoAuditSchedule.is_deleted.is_(False),
                        SeoAuditSchedule.next_run_at <= now,
                    )
                )
            )
            .scalars()
            .all()
        )
        days_map = {"DAILY": 1, "WEEKLY": 7, "BIWEEKLY": 14, "MONTHLY": 30}
        for sched in due:
            await bind_organization_context(db, sched.organization_id)
            site = (
                await db.execute(
                    select(SeoWebsite).where(
                        SeoWebsite.id == sched.website_id,
                        SeoWebsite.organization_id == sched.organization_id,
                    )
                )
            ).scalar_one_or_none()
            if site is not None:
                org = (
                    await db.execute(
                        select(Organization).where(Organization.id == sched.organization_id)
                    )
                ).scalar_one_or_none()
                if org is not None:
                    from app.core.tenancy import TenantContext

                    ctx = TenantContext(user=None, organization=org, membership=None, role="ADMIN")
                    await execute_website_audit(
                        db,
                        ctx=ctx,
                        payload=SeoAuditRunRequestDTO(
                            website_id=site.id,
                            max_pages=sched.max_pages,
                            max_depth=sched.max_depth,
                            respect_robots_txt=sched.respect_robots_txt,
                            run_async=False,
                        ),
                        schedule_id=sched.id,
                        trigger_type="SCHEDULED",
                    )
                    dispatched += 1
            sched.last_run_at = now
            sched.next_run_at = now + timedelta(days=days_map.get(sched.frequency, 7))
        await db.commit()
    return {"dispatched": dispatched}


@celery_app.task(name="app.modules.seo.tasks.run_seo_audit_job_task")
def run_seo_audit_job_task(organization_id: str, audit_job_id: str) -> dict[str, str]:
    return asyncio.run(_run_audit_job_async(organization_id, audit_job_id))


@celery_app.task(name="app.modules.seo.tasks.run_scheduled_seo_audits_sweep_task")
def run_scheduled_seo_audits_sweep_task() -> dict[str, int]:
    return asyncio.run(_run_scheduled_audits_sweep_async())
