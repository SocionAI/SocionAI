"""Independent-review regressions for business permissions and committed effects."""

from uuid import UUID, uuid4, uuid5

import pytest
from sqlalchemy import select

from app.common.events import DomainEvent
from app.core.exceptions import ForbiddenException
from app.modules.automation import runtime, service
from app.modules.automation.actions import execute_action
from app.modules.automation.models import AutomationStep
from app.modules.automation.schemas import Lifecycle, RunControl
from app.modules.business.models import BusinessMemberAssignment
from app.modules.identity.models import User
from app.modules.inbox.models import InboxContact
from app.modules.tenancy.models import OrganizationMembership
from tests.e2e.test_e2e_automation import (
    activated,
    automation_test_sessions,
    create_tenant,
    detail,
    graph,
    start,
    tenant_session,
)


@pytest.fixture(name="sessions")
async def database_sessions():
    async with automation_test_sessions() as factory:
        yield factory


@pytest.mark.parametrize("initial_status", ["POTENTIAL_LEAD", "QUALIFIED_LEAD"])
async def test_contact_effect_receipt_preserves_later_human_change(
    sessions, initial_status: str
) -> None:
    tenant = await create_tenant(sessions)
    contact_id = uuid4()
    async with tenant_session(sessions, tenant) as (db, _):
        db.add(
            InboxContact(
                id=contact_id,
                organization_id=tenant[0],
                business_id=tenant[2],
                platform="google_business_profile",
                external_user_id=str(contact_id),
                display_name="Contact recovery",
                lead_status=initial_status,
            )
        )
        await db.commit()
    payload = {"contact_id": str(contact_id), "lead_status": "QUALIFIED_LEAD"}
    workflow = await activated(
        sessions,
        tenant,
        graph(action={"action": "update_contact", "payload": payload}),
    )
    run = await start(sessions, tenant, workflow)
    await runtime.process_organization(sessions, tenant[0], budget=1)
    operation_id = uuid5(UUID(run["id"]), "action")
    async with tenant_session(sessions, tenant) as (db, ctx):
        db.add(
            AutomationStep(
                id=operation_id,
                organization_id=tenant[0],
                tenant_id=tenant[0],
                run_id=UUID(run["id"]),
                node_id="action",
                node_type="ACTION",
                status="RUNNING",
                attempts=1,
            )
        )
        await db.commit()
        await execute_action(
            db,
            tenant_context=ctx,
            business_id=tenant[2],
            action="update_contact",
            payload=payload,
            operation_id=operation_id,
        )
        await db.commit()
        # The human edit occurs after the effect commits, before its step checkpoint.
        contact = await db.get(InboxContact, contact_id)
        contact.lead_status = "CONVERTED"
        await db.commit()
    await runtime.process_organization(sessions, tenant[0])
    assert (await detail(sessions, tenant, run))["run"]["status"] == "COMPLETED"
    async with tenant_session(sessions, tenant) as (db, _):
        assert (await db.get(InboxContact, contact_id)).lead_status == "CONVERTED"
        receipts = list(
            (
                await db.execute(
                    select(DomainEvent).where(
                        DomainEvent.organization_id == tenant[0],
                        DomainEvent.event_type == "automation.effect_recorded",
                    )
                )
            ).scalars()
        )
        assert len(receipts) == 1 and receipts[0].dispatched_at is not None


async def test_business_viewer_cannot_mutate_or_execute_owner_workflow(sessions) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    run = await start(sessions, tenant, workflow)
    viewer_id = uuid4()
    async with tenant_session(sessions, tenant) as (db, _):
        db.add(
            User(
                id=viewer_id,
                email=f"automation-viewer-{viewer_id}@example.com",
                full_name="Business viewer",
                password_hash="unusable-test-hash",
                is_verified=True,
            )
        )
        await db.flush()
        db.add(
            OrganizationMembership(
                organization_id=tenant[0], user_id=viewer_id, role="MEMBER", status="ACTIVE"
            )
        )
        db.add(
            BusinessMemberAssignment(
                business_id=tenant[2], user_id=viewer_id, role="VIEWER", is_active=True
            )
        )
        await db.commit()
    async with tenant_session(sessions, (tenant[0], viewer_id, tenant[2])) as (db, ctx):
        assert ctx.has_permission("automation:manage") and ctx.has_permission("automation:execute")
        assert (await service.get_workflow(db, ctx, UUID(workflow["id"]))).status == "ACTIVE"
        for action in ("activate", "pause", "archive", "duplicate"):
            with pytest.raises(ForbiddenException):
                await service.lifecycle(
                    db,
                    ctx,
                    UUID(workflow["id"]),
                    Lifecycle(action=action, expected_revision=1),
                    uuid4(),
                )
        with pytest.raises(ForbiddenException):
            await service.create_run(db, ctx, UUID(workflow["id"]), {}, uuid4())
        for action in ("pause", "resume", "cancel", "retry"):
            with pytest.raises(ForbiddenException):
                await service.control_run(
                    db, ctx, UUID(run["id"]), RunControl(action=action), uuid4()
                )
        assert (await service.get_workflow(db, ctx, UUID(workflow["id"]))).status == "ACTIVE"
        assert (await service.get_run(db, ctx, UUID(run["id"]))).status == "QUEUED"


async def test_expired_locked_effect_still_consumes_tenant_concurrency(
    sessions, monkeypatch
) -> None:
    from datetime import datetime, timedelta, timezone

    from app.modules.automation.models import AutomationRun

    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    first = await start(sessions, tenant, workflow)
    await start(sessions, tenant, workflow)
    monkeypatch.setitem(service.LIMITS, "concurrent_runs", 1)
    now = datetime.now(timezone.utc)
    async with tenant_session(sessions, tenant) as (db, _):
        run = await db.get(AutomationRun, UUID(first["id"]))
        run.status, run.lease_until = "RUNNING", now - timedelta(seconds=1)
        await db.commit()
    async with tenant_session(sessions, tenant) as (controller, _):
        await controller.execute(
            select(AutomationRun).where(AutomationRun.id == UUID(first["id"])).with_for_update()
        )
        async with tenant_session(sessions, tenant) as (claimant, _):
            assert await runtime.claim_run(claimant, tenant[0], now=now) is None
    async with tenant_session(sessions, tenant) as (db, _):
        recovered = await runtime.claim_run(db, tenant[0], now=now)
        assert recovered is not None and recovered[0] == UUID(first["id"])


async def test_slow_effect_backoff_uses_completion_clock(sessions, monkeypatch) -> None:
    from datetime import datetime, timedelta, timezone

    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    run = await start(sessions, tenant, workflow)
    current = datetime.now(timezone.utc)

    class RuntimeClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return current

    async def slow_unavailable(*args, **kwargs):
        nonlocal current
        current += timedelta(minutes=5)
        raise ConnectionError("Simulated provider timeout.")

    monkeypatch.setattr(runtime, "datetime", RuntimeClock)
    monkeypatch.setattr(runtime, "execute_action", slow_unavailable)
    await runtime.process_organization(sessions, tenant[0], budget=2)
    result = await detail(sessions, tenant, run)
    assert result["run"]["status"] == "RETRYING"
    assert datetime.fromisoformat(result["run"]["wake_at"]) == current + timedelta(seconds=15)


async def test_partial_event_fanout_survives_a_full_tenant_allowance(sessions, monkeypatch) -> None:
    from sqlalchemy import func

    from app.common.events import publish_business_event
    from app.modules.automation.models import AutomationRun

    tenant = await create_tenant(sessions)
    for _ in range(3):
        await activated(sessions, tenant, graph(trigger="campaign.created"))
    async with tenant_session(sessions, tenant) as (db, _):
        event_id = await publish_business_event(
            db,
            organization_id=tenant[0],
            business_id=tenant[2],
            event_type="campaign.created",
            event_key="fanout-capacity",
            facts={"business_id": str(tenant[2]), "campaign_id": str(uuid4())},
        )
        await db.commit()
    monkeypatch.setitem(service.LIMITS, "runs_per_day", 2)
    await runtime.process_organization(sessions, tenant[0], budget=0)
    async with tenant_session(sessions, tenant) as (db, _):
        assert (
            await db.scalar(
                select(func.count())
                .select_from(AutomationRun)
                .where(AutomationRun.organization_id == tenant[0])
            )
            == 2
        )
        assert (await db.get(DomainEvent, event_id)).dispatched_at is None
    monkeypatch.setitem(service.LIMITS, "runs_per_day", 3)
    await runtime.process_organization(sessions, tenant[0])
    async with tenant_session(sessions, tenant) as (db, _):
        assert (
            await db.scalar(
                select(func.count())
                .select_from(AutomationRun)
                .where(AutomationRun.organization_id == tenant[0])
            )
            == 3
        )
        assert (await db.get(DomainEvent, event_id)).dispatched_at is not None
