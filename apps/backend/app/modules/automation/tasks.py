"""Isolated async sessions for bounded Celery automation sweeps."""

import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy import exists, or_, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.common.events import DomainEvent
from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import OrganizationAsyncSession, assert_connection_role_safe
from app.modules.automation.models import AutomationRun, AutomationWorkflow
from app.modules.automation.runtime import process_organization


async def sweep_automations() -> dict:
    from app.modules.tenancy.services import list_all_organizations

    engine = create_async_engine(get_settings().DATABASE_URL, pool_size=2, max_overflow=2)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    now = datetime.now(timezone.utc)
    due_statuses = ("QUEUED", "RUNNING", "WAITING", "WAITING_APPROVAL", "RETRYING")
    try:
        async with engine.connect() as connection:
            await assert_connection_role_safe(connection)
        async with sessions() as db:
            organization_ids: list[uuid.UUID] = []
            offset = 0
            while True:
                organizations = await list_all_organizations(db, limit=100, offset=offset)
                organization_ids.extend(org.id for org in organizations if org.status == "ACTIVE")
                if len(organizations) < 100:
                    break
                offset += 100

            due_organization_ids: list[uuid.UUID] = []
            for oid in organization_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                has_work = (
                    await db.execute(
                        select(
                            or_(
                                exists(
                                    select(DomainEvent.id).where(
                                        DomainEvent.organization_id == oid,
                                        DomainEvent.dispatched_at.is_(None),
                                    )
                                ),
                                exists(
                                    select(AutomationWorkflow.id).where(
                                        AutomationWorkflow.organization_id == oid,
                                        AutomationWorkflow.status == "ACTIVE",
                                        AutomationWorkflow.next_scheduled_at.is_not(None),
                                        AutomationWorkflow.next_scheduled_at <= now,
                                    )
                                ),
                                exists(
                                    select(AutomationRun.id).where(
                                        AutomationRun.organization_id == oid,
                                        AutomationRun.status.in_(due_statuses),
                                        or_(
                                            AutomationRun.wake_at.is_(None),
                                            AutomationRun.wake_at <= now,
                                        ),
                                        or_(
                                            AutomationRun.lease_until.is_(None),
                                            AutomationRun.lease_until <= now,
                                        ),
                                    )
                                ),
                            )
                        )
                    )
                ).scalar_one()
                if has_work:
                    due_organization_ids.append(oid)

        for organization_id in due_organization_ids:
            dispatch_organization_task.delay(str(organization_id))
        return {"organizations_dispatched": len(due_organization_ids)}
    finally:
        await engine.dispose()


async def run_organization(organization_id: uuid.UUID) -> dict:
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with engine.connect() as connection:
            await assert_connection_role_safe(connection)
        return await process_organization(sessions, organization_id)
    finally:
        await engine.dispose()


@celery_app.task(name="app.modules.automation.tasks.run_automation_sweep_task")
def run_automation_sweep_task() -> dict:
    return asyncio.run(sweep_automations())


@celery_app.task(name="app.modules.automation.tasks.dispatch_organization_task")
def dispatch_organization_task(organization_id: str) -> dict:
    return asyncio.run(run_organization(uuid.UUID(organization_id)))


async def _execute_queued_viral_video(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    payload: dict,
) -> dict:
    from app.core.tenancy import build_system_tenant_context
    from app.modules.automation.viral_video_pipeline import (
        ViralVideoRunRequestDTO,
        execute_queued_viral_video_run,
    )

    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with sessions() as db:
            ctx = await build_system_tenant_context(
                db, organization_id=organization_id, user_id=user_id
            )
            run = await execute_queued_viral_video_run(
                db,
                tenant_context=ctx,
                run_id=run_id,
                dto=ViralVideoRunRequestDTO.model_validate(payload),
            )
            await db.commit()
            return {"run_id": str(run.id), "status": run.status}
    finally:
        await engine.dispose()


@celery_app.task(name="app.modules.automation.tasks.run_viral_video_pipeline_task")
def run_viral_video_pipeline_task(
    organization_id: str,
    user_id: str,
    run_id: str,
    payload: dict,
) -> dict:
    return asyncio.run(
        _execute_queued_viral_video(
            uuid.UUID(organization_id),
            uuid.UUID(user_id),
            uuid.UUID(run_id),
            payload,
        )
    )
