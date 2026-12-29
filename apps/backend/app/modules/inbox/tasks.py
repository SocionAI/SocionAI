"""
Celery Distributed Tasks for Unified Social Inbox (Prompt 30).
Runs periodic channel projection synchronization and business-hours SLA escalation scans
inside isolated PostgreSQL RLS transactions without hitting live APIs in Sandbox Mode.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import OrganizationAsyncSession, assert_connection_role_safe
from app.core.logging import get_logger
from app.modules.inbox.models import InboxConversation, InboxSlaStatus
from app.modules.inbox.sla import TERMINAL_OR_RESOLVED_STATUSES, scan_and_escalate_slas
from app.modules.integrations.tasks import _with_tenant_async_session
from app.modules.tenancy.models import Organization

logger = get_logger("socionai.inbox.tasks")


async def _list_active_organization_ids() -> list[uuid.UUID]:
    settings = get_settings()
    task_engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(
        bind=task_engine, class_=OrganizationAsyncSession, expire_on_commit=False
    )
    try:
        async with task_engine.connect() as conn:
            await assert_connection_role_safe(conn)
        async with session_factory() as db:
            return list(
                (
                    await db.execute(
                        select(Organization.id).where(Organization.is_deleted.is_(False))
                    )
                )
                .scalars()
                .all()
            )
    finally:
        await task_engine.dispose()


async def _scan_all_org_slas_async() -> dict[str, int]:
    summary = {"orgs_scanned": 0, "warnings_emitted": 0, "breaches_recorded": 0}
    settings = get_settings()
    task_engine = create_async_engine(settings.DATABASE_URL, pool_size=2, max_overflow=2)
    session_factory = async_sessionmaker(
        bind=task_engine,
        class_=OrganizationAsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    terminal_statuses = list(TERMINAL_OR_RESOLVED_STATUSES)
    active_sla_statuses = [InboxSlaStatus.ON_TRACK.value, InboxSlaStatus.AT_RISK.value]
    try:
        async with task_engine.connect() as conn:
            await assert_connection_role_safe(conn)
        async with session_factory() as db:
            org_ids = list(
                (
                    await db.execute(
                        select(Organization.id).where(Organization.is_deleted.is_(False))
                    )
                )
                .scalars()
                .all()
            )
            candidate_org_ids: list[uuid.UUID] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                has_open = (
                    await db.execute(
                        select(InboxConversation.id)
                        .where(
                            InboxConversation.organization_id == oid,
                            InboxConversation.is_deleted.is_(False),
                            InboxConversation.sla_policy_id.is_not(None),
                            InboxConversation.status.notin_(terminal_statuses),
                            InboxConversation.sla_status.in_(active_sla_statuses),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if has_open is not None:
                    candidate_org_ids.append(oid)

        for oid in candidate_org_ids:
            try:
                async with session_factory() as db:
                    await db.execute(
                        text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                        {"org_id": str(oid)},
                    )
                    res = await scan_and_escalate_slas(db, organization_id=oid)
                    if res.get("warnings_emitted") or res.get("breaches_recorded"):
                        await db.commit()
                    else:
                        await db.rollback()
                    summary["orgs_scanned"] += 1
                    summary["warnings_emitted"] += int(res.get("warnings_emitted", 0))
                    summary["breaches_recorded"] += int(res.get("breaches_recorded", 0))
            except Exception as exc:
                logger.warning(f"SLA scan failed for org {oid}: {type(exc).__name__}")
    finally:
        await task_engine.dispose()
    return summary


async def _project_org_inbox_with_session(db: AsyncSession, org_uuid: uuid.UUID) -> dict[str, Any]:
    from app.modules.inbox.normalizer import (
        project_gbp_review,
        project_linkedin_comment,
        project_meta_comment,
        project_whatsapp_message,
        project_x_mention,
        project_youtube_comment,
    )
    from app.modules.integrations.gbp.models import GoogleBusinessReview
    from app.modules.integrations.linkedin.models import LinkedInComment
    from app.modules.integrations.meta.models import MetaSocialComment
    from app.modules.integrations.whatsapp.models import WhatsAppMessage
    from app.modules.integrations.x.models import XMentionAndReply
    from app.modules.integrations.youtube.models import YouTubeComment

    count = 0
    for row in (
        await db.execute(
            select(GoogleBusinessReview).where(GoogleBusinessReview.organization_id == org_uuid)
        )
    ).scalars():
        await project_gbp_review(db, review=row)
        count += 1
    for row in (
        await db.execute(
            select(MetaSocialComment).where(MetaSocialComment.organization_id == org_uuid)
        )
    ).scalars():
        await project_meta_comment(db, comment=row)
        count += 1
    for row in (
        await db.execute(select(LinkedInComment).where(LinkedInComment.organization_id == org_uuid))
    ).scalars():
        await project_linkedin_comment(db, comment=row)
        count += 1
    for row in (
        await db.execute(
            select(XMentionAndReply).where(XMentionAndReply.organization_id == org_uuid)
        )
    ).scalars():
        await project_x_mention(db, mention=row)
        count += 1
    for row in (
        await db.execute(select(YouTubeComment).where(YouTubeComment.organization_id == org_uuid))
    ).scalars():
        await project_youtube_comment(db, comment=row)
        count += 1
    for row in (
        await db.execute(
            select(WhatsAppMessage)
            .where(WhatsAppMessage.organization_id == org_uuid)
            .order_by(WhatsAppMessage.sent_at.asc())
        )
    ).scalars():
        await project_whatsapp_message(db, message=row)
        count += 1
    return {"organization_id": str(org_uuid), "projected_items": count}


@celery_app.task(name="app.modules.inbox.tasks.run_inbox_sla_sweep_task")
def run_inbox_sla_sweep_task() -> dict[str, int]:
    """Periodic Celery Beat task evaluating SLA warnings & breach escalations across tenants."""
    return asyncio.run(_scan_all_org_slas_async())


@celery_app.task(name="app.modules.inbox.tasks.sync_org_inbox_task")
def sync_org_inbox_task(organization_id: str) -> dict[str, Any]:
    """Asynchronous Celery task projecting newly synced channel interactions into Unified Inbox."""
    org_uuid = uuid.UUID(organization_id)
    return asyncio.run(
        _with_tenant_async_session(
            organization_id,
            lambda db: _project_org_inbox_with_session(db, org_uuid),
        )
    )
