"""
Celery Distributed Background Tasks for WhatsApp Business Platform (Cloud API v25.0):
- Scheduled consent-gated template campaign sweep ('publishing' queue, every 60s)
- WABA health, template approval, expiring 24h window alerts & pricing_analytics sync ('sync' queue, every 300s)
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.integrations.tasks import _with_tenant_async_session

logger = get_logger("socionai.integrations.whatsapp.tasks")


async def _find_orgs_with_due_campaigns() -> list[str]:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.whatsapp.models import (
                WhatsAppCampaign,
                WhatsAppCampaignStatus,
                WhatsAppDripEnrollment,
            )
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
            now = datetime.now(timezone.utc)
            due_orgs: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                exists = (
                    await db.execute(
                        select(WhatsAppCampaign.id)
                        .where(
                            WhatsAppCampaign.organization_id == oid,
                            WhatsAppCampaign.is_deleted.is_(False),
                            WhatsAppCampaign.status == WhatsAppCampaignStatus.SCHEDULED.value,
                            WhatsAppCampaign.scheduled_for.is_not(None),
                            WhatsAppCampaign.scheduled_for <= now,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                due_drip = (
                    await db.execute(
                        select(WhatsAppDripEnrollment.id)
                        .where(
                            WhatsAppDripEnrollment.organization_id == oid,
                            WhatsAppDripEnrollment.status == "ACTIVE",
                            WhatsAppDripEnrollment.next_run_at.is_not(None),
                            WhatsAppDripEnrollment.next_run_at <= now,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None or due_drip is not None:
                    due_orgs.append(str(oid))
            return due_orgs
    finally:
        await engine.dispose()


async def _find_orgs_with_due_whatsapp_sync() -> list[str]:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.integrations.whatsapp.models import WhatsAppAccount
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
            now = datetime.now(timezone.utc)
            due_orgs: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                exists = (
                    await db.execute(
                        select(WhatsAppAccount.id)
                        .where(
                            WhatsAppAccount.organization_id == oid,
                            WhatsAppAccount.is_deleted.is_(False),
                            or_(
                                WhatsAppAccount.next_sync_at.is_(None),
                                WhatsAppAccount.next_sync_at <= now,
                            ),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    due_orgs.append(str(oid))
            return due_orgs
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.integrations.whatsapp.tasks.dispatch_org_whatsapp_campaigns_task",
    bind=True,
)
def dispatch_org_whatsapp_campaigns_task(self, organization_id: str) -> dict[str, Any]:
    from app.modules.integrations.whatsapp import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        camp_res = await service.dispatch_due_campaigns_for_org(
            db, organization_id=uuid.UUID(organization_id)
        )
        # Also sweep due multi-day drip sequence enrollments for this tenant.
        from app.modules.integrations.whatsapp import phase2_service
        from app.modules.integrations.whatsapp.models import WhatsAppDripSequence

        org_uuid = uuid.UUID(organization_id)
        seq_ids = list(
            (
                await db.execute(
                    select(WhatsAppDripSequence.id).where(
                        WhatsAppDripSequence.organization_id == org_uuid,
                        WhatsAppDripSequence.is_active.is_(True),
                        WhatsAppDripSequence.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        drip_sent = 0
        if seq_ids:
            ctx = await service._build_system_tenant_context(db, organization_id=org_uuid)
            for sid in seq_ids:
                summary = await phase2_service.execute_due_drip_steps(
                    db, sequence_id=sid, tenant_context=ctx
                )
                drip_sent += summary.sent
        return {**camp_res, "drip_sent": drip_sent}

    logger.info(f"Running scheduled WhatsApp campaign dispatch for org={organization_id}")
    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.whatsapp.tasks.run_whatsapp_campaigns_sweep_task",
    bind=True,
)
def run_whatsapp_campaigns_sweep_task(self) -> dict[str, Any]:
    orgs = asyncio.run(_find_orgs_with_due_campaigns())
    for oid in orgs:
        dispatch_org_whatsapp_campaigns_task.apply_async(args=[oid], queue="publishing")
    return {"enqueued_orgs": len(orgs), "organization_ids": orgs}


@celery_app.task(
    name="app.modules.integrations.whatsapp.tasks.sync_org_whatsapp_accounts_task",
    bind=True,
)
def sync_org_whatsapp_accounts_task(self, organization_id: str) -> dict[str, Any]:
    from app.modules.integrations.whatsapp import service

    async def _run(db: AsyncSession) -> dict[str, Any]:
        return await service.sync_due_whatsapp_accounts_for_org(
            db, organization_id=uuid.UUID(organization_id)
        )

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.integrations.whatsapp.tasks.run_whatsapp_sync_sweep_task",
    bind=True,
)
def run_whatsapp_sync_sweep_task(self) -> dict[str, Any]:
    orgs = asyncio.run(_find_orgs_with_due_whatsapp_sync())
    for oid in orgs:
        sync_org_whatsapp_accounts_task.apply_async(args=[oid], queue="sync")
    return {"enqueued_orgs": len(orgs), "organization_ids": orgs}
