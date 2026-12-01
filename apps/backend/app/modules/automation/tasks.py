"""Isolated async sessions for bounded Celery automation sweeps."""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import OrganizationAsyncSession, assert_connection_role_safe
from app.modules.automation.runtime import process_organization


async def sweep_automations() -> dict:
    from app.modules.tenancy.services import list_all_organizations

    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    try:
        async with engine.connect() as connection:
            await assert_connection_role_safe(connection)
        async with sessions() as db:
            organization_ids = []
            offset = 0
            while True:
                organizations = await list_all_organizations(db, limit=100, offset=offset)
                organization_ids.extend(org.id for org in organizations if org.status == "ACTIVE")
                if len(organizations) < 100:
                    break
                offset += 100
        for organization_id in organization_ids:
            dispatch_organization_task.delay(str(organization_id))
        return {"organizations_dispatched": len(organization_ids)}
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
