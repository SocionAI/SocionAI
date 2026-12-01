"""Real restricted-role workflow execution, recovery and tenant isolation."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.common.events import DomainEvent, publish_business_event
from app.core.config import get_settings
from app.core.database import (
    OrganizationAsyncSession,
    assert_connection_role_safe,
    bind_organization_context,
)
from app.core.exceptions import ConflictException, ResourceNotFoundException
from app.core.tenancy import resolve_active_tenant_context
from app.modules.automation import runtime, service
from app.modules.automation.models import (
    AutomationCommand,
    AutomationRun,
    AutomationStep,
    AutomationVersion,
    AutomationWorkflow,
)
from app.modules.automation.schemas import Lifecycle, RunControl, WorkflowCreate, WorkflowUpdate
from app.modules.business.models import Business
from app.modules.identity.models import User
from app.modules.publishing.models import PublishingNotification
from app.modules.tenancy.models import Organization, OrganizationMembership


@asynccontextmanager
async def automation_test_sessions():
    assert os.environ.get("E2E_ISOLATED_INVOCATION"), (
        "Requires invocation-owned disposable services."
    )
    settings = get_settings()
    assert settings.ENABLE_SANDBOX_MODE and settings.ENVIRONMENT in {"testing", "development"}
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    factory = async_sessionmaker(
        engine, class_=OrganizationAsyncSession, expire_on_commit=False, autoflush=False
    )
    async with engine.connect() as connection:
        await assert_connection_role_safe(connection)
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest.fixture
async def sessions():
    async with automation_test_sessions() as factory:
        yield factory


async def create_tenant(sessions) -> tuple[UUID, UUID, UUID]:
    user_id, org_id, business_id = uuid4(), uuid4(), uuid4()
    async with sessions() as db:
        db.add(
            User(
                id=user_id,
                email=f"automation-{user_id}@example.com",
                password_hash="unusable-test-hash",
                full_name="Automation Owner",
                is_verified=True,
            )
        )
        await db.flush()
        db.add(
            Organization(
                id=org_id,
                name=f"Automation {org_id}",
                created_by=user_id,
                org_type="INTERNAL_ENTERPRISE",
            )
        )
        await db.flush()
        await bind_organization_context(db, org_id)
        db.add(
            OrganizationMembership(
                organization_id=org_id, user_id=user_id, role="OWNER", status="ACTIVE"
            )
        )
        db.add(
            Business(
                id=business_id,
                organization_id=org_id,
                name="Automation business",
                slug=f"automation-{business_id}",
            )
        )
        await db.commit()
    return org_id, user_id, business_id


@asynccontextmanager
async def tenant_session(sessions, tenant):
    org, user, _ = tenant
    async with sessions() as db:
        await bind_organization_context(db, org)
        ctx = await resolve_active_tenant_context(db, organization_id=org, user_id=user)
        yield db, ctx


def graph(
    *,
    action: dict | None = None,
    delay: int | None = None,
    trigger: str = "manual",
    scheduled_at: datetime | None = None,
) -> dict:
    steps = [{"id": "start", "type": "TRIGGER", "next": "action"}]
    if scheduled_at:
        steps[0]["config"] = {"scheduled_at": scheduled_at.isoformat()}
    if delay:
        steps[0]["next"] = "delay"
        steps.append(
            {"id": "delay", "type": "DELAY", "config": {"seconds": delay}, "next": "action"}
        )
    steps += [
        {
            "id": "action",
            "type": "ACTION",
            "config": action
            or {
                "action": "notification",
                "payload": {
                    "title": "Follow-up ready",
                    "message": "A workflow requested your attention.",
                },
            },
            "next": "done",
        },
        {"id": "done", "type": "COMPLETE"},
    ]
    return {"trigger": trigger, "nodes": steps}


async def activated(sessions, tenant, definition: dict | None = None) -> dict:
    async with tenant_session(sessions, tenant) as (db, ctx):
        row = await service.create_workflow(
            db,
            ctx,
            WorkflowCreate(
                business_id=tenant[2], name="Follow-up workflow", graph=definition or graph()
            ),
            uuid4(),
        )
        result = await service.lifecycle(
            db, ctx, UUID(row["id"]), Lifecycle(action="activate", expected_revision=1), uuid4()
        )
        await db.commit()
        return result


async def start(sessions, tenant, workflow: dict, key: UUID | None = None) -> dict:
    async with tenant_session(sessions, tenant) as (db, ctx):
        result = await service.create_run(
            db, ctx, UUID(workflow["id"]), {"rating": 2}, key or uuid4()
        )
        await db.commit()
        return result


async def detail(sessions, tenant, run: dict) -> dict:
    async with tenant_session(sessions, tenant) as (db, ctx):
        return await service.run_detail(db, ctx, UUID(run["id"]))


async def test_workflow_versions_and_idempotent_mutations(sessions) -> None:
    tenant = await create_tenant(sessions)
    key = uuid4()
    async with tenant_session(sessions, tenant) as (db, ctx):
        dto = WorkflowCreate(business_id=tenant[2], name="Versioned workflow", graph=graph())
        first = await service.create_workflow(db, ctx, dto, key)
        repeated = await service.create_workflow(db, ctx, dto, key)
        assert first == repeated
        with pytest.raises(ConflictException):
            await service.create_workflow(
                db, ctx, dto.model_copy(update={"name": "Different request"}), key
            )
        workflow_id = UUID(first["id"])
        active = await service.lifecycle(
            db, ctx, workflow_id, Lifecycle(action="activate", expected_revision=1), uuid4()
        )
        update = WorkflowUpdate(name="Edited draft", graph=graph(delay=30), expected_revision=1)
        edited = await service.update_workflow(db, ctx, workflow_id, update, uuid4())
        assert active["active_revision"] == edited["active_revision"] == 1
        assert edited["revision"] == 2
        version = (
            await db.execute(
                select(AutomationVersion).where(AutomationVersion.workflow_id == workflow_id)
            )
        ).scalar_one()
        assert len(version.graph["nodes"]) == 3 and len(edited["draft_graph"]["nodes"]) == 4
        duplicate_key = uuid4()
        duplicate = await service.lifecycle(
            db, ctx, workflow_id, Lifecycle(action="duplicate", expected_revision=2), duplicate_key
        )
        assert duplicate == await service.lifecycle(
            db, ctx, workflow_id, Lifecycle(action="duplicate", expected_revision=2), duplicate_key
        )
        assert duplicate["status"] == "DRAFT" and duplicate["id"] != first["id"]
        await db.commit()


async def test_real_notification_redelivery_and_overlapping_workers(sessions) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    key = uuid4()
    run = await start(sessions, tenant, workflow, key)
    assert run == await start(sessions, tenant, workflow, key)
    await asyncio.gather(
        runtime.process_organization(sessions, tenant[0]),
        runtime.process_organization(sessions, tenant[0]),
    )
    await runtime.process_organization(sessions, tenant[0])
    result = await detail(sessions, tenant, run)
    assert result["run"]["status"] == "COMPLETED"
    assert [s["status"] for s in result["steps"]] == ["COMPLETED"] * 3
    async with tenant_session(sessions, tenant) as (db, _):
        assert (
            await db.scalar(
                select(func.count())
                .select_from(PublishingNotification)
                .where(PublishingNotification.organization_id == tenant[0])
            )
            == 1
        )


async def test_delay_survives_worker_restart_and_run_pause(sessions) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant, graph(delay=60))
    run = await start(sessions, tenant, workflow)
    now = datetime.now(timezone.utc)
    await runtime.process_organization(sessions, tenant[0], now=now)
    assert (await detail(sessions, tenant, run))["run"]["status"] == "WAITING"
    async with tenant_session(sessions, tenant) as (db, ctx):
        await service.control_run(db, ctx, UUID(run["id"]), RunControl(action="pause"), uuid4())
        await db.commit()
    await runtime.process_organization(sessions, tenant[0], now=now + timedelta(seconds=90))
    assert (await detail(sessions, tenant, run))["run"]["status"] == "PAUSED"
    async with tenant_session(sessions, tenant) as (db, ctx):
        await service.control_run(db, ctx, UUID(run["id"]), RunControl(action="resume"), uuid4())
        await db.commit()
    await runtime.process_organization(sessions, tenant[0], now=now + timedelta(seconds=91))
    assert (await detail(sessions, tenant, run))["run"]["status"] == "COMPLETED"


async def test_retry_backoff_and_dead_letter_have_no_secret_errors(sessions, monkeypatch) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    run = await start(sessions, tenant, workflow)
    calls = 0

    async def unavailable(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise ConnectionError("secret-provider-key-must-never-be-stored")

    monkeypatch.setattr(runtime, "execute_action", unavailable)
    now = datetime.now(timezone.utc)
    await runtime.process_organization(sessions, tenant[0], now=now)
    assert (await detail(sessions, tenant, run))["run"]["status"] == "RETRYING"
    await runtime.process_organization(sessions, tenant[0], now=now + timedelta(seconds=14))
    assert calls == 1
    await runtime.process_organization(sessions, tenant[0], now=now + timedelta(seconds=16))
    await runtime.process_organization(sessions, tenant[0], now=now + timedelta(seconds=47))
    result = await detail(sessions, tenant, run)
    assert result["run"]["status"] == "DEAD_LETTER" and calls == 3
    assert "secret-provider" not in str(result)


async def test_actor_revocation_blocks_actions(sessions) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    run = await start(sessions, tenant, workflow)
    async with tenant_session(sessions, tenant) as (db, _):
        membership = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == tenant[0],
                    OrganizationMembership.user_id == tenant[1],
                )
            )
        ).scalar_one()
        membership.status = "REVOKED"
        await db.commit()
    await runtime.process_organization(sessions, tenant[0])
    async with sessions() as db:
        await bind_organization_context(db, tenant[0])
        row = await db.get(AutomationRun, UUID(run["id"]))
        assert row.status == "BLOCKED" and row.error_code == "ACTOR_ACCESS_REVOKED"
        assert (
            await db.scalar(
                select(func.count())
                .select_from(PublishingNotification)
                .where(PublishingNotification.organization_id == tenant[0])
            )
            == 0
        )


async def test_forced_rls_hides_every_automation_table_and_rejects_writes(sessions) -> None:
    tenant, other = await create_tenant(sessions), await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    await start(sessions, tenant, workflow)
    await runtime.process_organization(sessions, tenant[0])
    async with sessions() as db:
        for model in (
            AutomationWorkflow,
            AutomationVersion,
            AutomationRun,
            AutomationStep,
            AutomationCommand,
            DomainEvent,
        ):
            assert not list((await db.execute(select(model))).scalars())
        await bind_organization_context(db, other[0])
        for model in (
            AutomationWorkflow,
            AutomationVersion,
            AutomationRun,
            AutomationStep,
            AutomationCommand,
            DomainEvent,
        ):
            assert not list(
                (
                    await db.execute(select(model).where(model.organization_id == tenant[0]))
                ).scalars()
            )
        with pytest.raises(DBAPIError):
            await db.execute(
                text(
                    "INSERT INTO domain_events (id,organization_id,tenant_id,event_key,event_type,root_event_id,depth,payload,created_at,updated_at) VALUES (:id,:org,:tenant,'bad','manual',:id,0,'{}',now(),now())"
                ),
                {"id": uuid4(), "org": tenant[0], "tenant": other[0]},
            )
        await db.rollback()


async def test_event_lineage_prevents_campaign_feedback_loop(sessions) -> None:
    tenant = await create_tenant(sessions)
    definition = graph(
        trigger="campaign.created",
        action={
            "action": "create_campaign",
            "payload": {"business_id": str(tenant[2]), "name": "Automation-created campaign"},
        },
    )
    workflow = await activated(sessions, tenant, definition)
    async with tenant_session(sessions, tenant) as (db, _):
        await publish_business_event(
            db,
            organization_id=tenant[0],
            business_id=tenant[2],
            event_type="campaign.created",
            event_key="source-campaign",
            facts={"business_id": str(tenant[2]), "campaign_id": str(uuid4()), "status": "DRAFT"},
        )
        await db.commit()
    await runtime.process_organization(sessions, tenant[0])
    await runtime.process_organization(sessions, tenant[0])
    async with tenant_session(sessions, tenant) as (db, _):
        rows = list(
            (
                await db.execute(
                    select(AutomationRun).where(AutomationRun.workflow_id == UUID(workflow["id"]))
                )
            ).scalars()
        )
        assert len(rows) == 1 and rows[0].status == "COMPLETED"


async def test_schedule_dispatch_is_durable_and_once(sessions) -> None:
    tenant = await create_tenant(sessions)
    due = datetime.now(timezone.utc) + timedelta(hours=1)
    workflow = await activated(sessions, tenant, graph(trigger="schedule", scheduled_at=due))
    await runtime.process_organization(sessions, tenant[0], now=due - timedelta(seconds=1))
    async with tenant_session(sessions, tenant) as (db, _):
        assert (
            await db.scalar(
                select(func.count())
                .select_from(AutomationRun)
                .where(AutomationRun.workflow_id == UUID(workflow["id"]))
            )
            == 0
        )
    await asyncio.gather(
        runtime.process_organization(sessions, tenant[0], now=due),
        runtime.process_organization(sessions, tenant[0], now=due),
    )
    async with tenant_session(sessions, tenant) as (db, _):
        rows = list(
            (
                await db.execute(
                    select(AutomationRun).where(AutomationRun.workflow_id == UUID(workflow["id"]))
                )
            ).scalars()
        )
        assert len(rows) == 1 and rows[0].status == "COMPLETED"


async def test_quota_and_cross_business_creation_fail_closed(sessions, monkeypatch) -> None:
    tenant, other = await create_tenant(sessions), await create_tenant(sessions)
    async with tenant_session(sessions, tenant) as (db, ctx):
        with pytest.raises(ResourceNotFoundException):
            await service.create_workflow(
                db,
                ctx,
                WorkflowCreate(business_id=other[2], name="Cross-tenant", graph=graph()),
                uuid4(),
            )
    workflow = await activated(sessions, tenant)
    monkeypatch.setitem(service.LIMITS, "runs_per_day", 1)
    await start(sessions, tenant, workflow)
    with pytest.raises(ConflictException):
        await start(sessions, tenant, workflow)


async def test_published_versions_reject_database_mutation(sessions) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    async with tenant_session(sessions, tenant) as (db, _):
        with pytest.raises(DBAPIError):
            await db.execute(
                text("UPDATE automation_versions SET graph='{}' WHERE workflow_id=:workflow"),
                {"workflow": UUID(workflow["id"])},
            )
        await db.rollback()


@pytest.mark.parametrize("decision", ["APPROVE", "REJECT"])
async def test_existing_approval_system_resumes_or_rejects_workflow(
    sessions, decision: str
) -> None:
    from app.modules.approvals import service as approvals
    from app.modules.approvals.schemas import ApprovalActionRequestDTO, ApprovalWorkflowCreateDTO
    from app.modules.billing.models import (
        CustomerSubscription,
        FeatureCatalogue,
        PlanFeature,
        SubscriptionPlan,
    )

    tenant = await create_tenant(sessions)
    async with tenant_session(sessions, tenant) as (db, ctx):
        plan = SubscriptionPlan(code=f"automation-{uuid4()}", name="Isolated approval test plan")
        db.add(plan)
        await db.flush()
        for key in ("approvals.workflows.max", "approvals.submissions.monthly"):
            existing = (
                await db.execute(
                    select(FeatureCatalogue).where(FeatureCatalogue.feature_key == key)
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(FeatureCatalogue(feature_key=key, name=key))
                await db.flush()
            db.add(
                PlanFeature(
                    plan_id=plan.id,
                    feature_key=key,
                    is_enabled=True,
                    is_unlimited=True,
                    allowance=100,
                )
            )
        db.add(
            CustomerSubscription(
                organization_id=tenant[0],
                plan_id=plan.id,
                status="ACTIVE",
                current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )
        await db.commit()
        approval = await approvals.create_workflow(
            db,
            tenant_context=ctx,
            dto=ApprovalWorkflowCreateDTO.model_validate(
                {
                    "name": "Automation human decision",
                    "business_id": str(tenant[2]),
                    "allow_self_approval": True,
                    "stages": [
                        {
                            "stage_order": 1,
                            "stage_key": "human",
                            "name": "Human decision",
                            "reviewer_targets": [
                                {"target_type": "USER", "target_id": str(tenant[1])}
                            ],
                        }
                    ],
                }
            ),
        )
        await db.commit()
    definition = graph()
    definition["nodes"].insert(
        1,
        {
            "id": "approval",
            "type": "APPROVAL",
            "config": {"workflow_id": str(approval.id)},
            "next": "action",
        },
    )
    definition["nodes"][0]["next"] = "approval"
    workflow = await activated(sessions, tenant, definition)
    run = await start(sessions, tenant, workflow)
    now = datetime.now(timezone.utc)
    await runtime.process_organization(sessions, tenant[0], now=now)
    waiting = await detail(sessions, tenant, run)
    assert waiting["run"]["status"] == "WAITING_APPROVAL", waiting
    approval_step = next(s for s in waiting["steps"] if s["node_type"] == "APPROVAL")
    instance_id = UUID(approval_step["output"]["approval_instance_id"])
    async with tenant_session(sessions, tenant) as (db, ctx):
        await approvals.act_on_approval_instance(
            db,
            tenant_context=ctx,
            instance_id=instance_id,
            dto=ApprovalActionRequestDTO(
                action=decision, comment="Human decision in isolated test."
            ),
        )
        await db.commit()
        approval_event = (
            await db.execute(
                select(DomainEvent).where(
                    DomainEvent.organization_id == tenant[0],
                    DomainEvent.event_type
                    == ("approval.completed" if decision == "APPROVE" else "approval.rejected"),
                )
            )
        ).scalar_one()
        assert (
            str(approval_event.root_event_id) == run["root_event_id"] and approval_event.depth == 1
        )
    await runtime.process_organization(sessions, tenant[0], now=now + timedelta(seconds=31))
    result = await detail(sessions, tenant, run)
    assert result["run"]["status"] == ("COMPLETED" if decision == "APPROVE" else "FAILED"), result
    async with tenant_session(sessions, tenant) as (db, _):
        from app.modules.approvals.models import ApprovalInstance

        assert (
            await db.scalar(
                select(func.count())
                .select_from(ApprovalInstance)
                .where(
                    ApprovalInstance.organization_id == tenant[0],
                    ApprovalInstance.target_type == "AUTOMATION_STEP",
                )
            )
            == 1
        )


async def test_inbound_normalization_emits_once_without_message_content(sessions) -> None:
    from app.modules.inbox.normalizer import upsert_normalized_interaction

    tenant = await create_tenant(sessions)
    async with tenant_session(sessions, tenant) as (db, _):
        payload = dict(
            organization_id=tenant[0],
            business_id=tenant[2],
            location_id=None,
            connection_id=None,
            platform="google_business_profile",
            interaction_type="REVIEW",
            item_type="REVIEW",
            external_conversation_id="review-thread",
            external_interaction_id="review-item",
            direction="INBOUND",
            body_text="Private customer text must never enter event payload",
            occurred_at=datetime.now(timezone.utc),
            customer_external_id="reviewer",
            customer_display_name="Test Reviewer",
            star_rating=2,
        )
        await upsert_normalized_interaction(db, **payload)
        await upsert_normalized_interaction(db, **payload)
        await db.commit()
        events = list(
            (
                await db.execute(
                    select(DomainEvent).where(DomainEvent.organization_id == tenant[0])
                )
            ).scalars()
        )
        assert sum(e.event_type == "review.received" for e in events) == 1
        assert sum(e.event_type == "inbox.message_received" for e in events) == 1
        assert "Private customer text" not in str([e.payload for e in events])


async def test_api_permissions_validation_pagination_and_idempotency(sessions) -> None:
    from httpx import ASGITransport, AsyncClient

    from app.core.database import get_db_session
    from app.core.security import create_access_token
    from app.main import app

    tenant, other = await create_tenant(sessions), await create_tenant(sessions)

    async def database_override():
        async with sessions() as db:
            try:
                yield db
                await db.commit()
            except Exception:
                await db.rollback()
                raise

    app.dependency_overrides[get_db_session] = database_override
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            assert (await client.get("/api/v1/automations/workflows")).status_code == 401
            headers = {
                "Authorization": f"Bearer {create_access_token(tenant[1])}",
                "X-Organization-ID": str(tenant[0]),
                "Idempotency-Key": str(uuid4()),
            }
            payload = {"business_id": str(tenant[2]), "name": "API workflow", "graph": graph()}
            created = await client.post(
                "/api/v1/automations/workflows", headers=headers, json=payload
            )
            assert created.status_code == 201, created.text
            repeated = await client.post(
                "/api/v1/automations/workflows", headers=headers, json=payload
            )
            assert repeated.json()["data"]["id"] == created.json()["data"]["id"]
            listing = await client.get(
                "/api/v1/automations/workflows?page_size=10&sort_by=created_at:asc", headers=headers
            )
            assert (
                listing.status_code == 200
                and listing.json()["meta"]["pagination"]["total_items"] == 1
            )
            invalid = await client.get(
                "/api/v1/automations/workflows?sort_by=secret_column", headers=headers
            )
            assert invalid.status_code == 422
            cross = await client.get(
                f"/api/v1/automations/workflows/{created.json()['data']['id']}",
                headers={**headers, "X-Organization-ID": str(other[0])},
            )
            assert cross.status_code == 403
            assert (
                await client.get("/api/v1/automations/admin/overview", headers=headers)
            ).status_code == 403
    finally:
        app.dependency_overrides.pop(get_db_session, None)


async def test_crash_after_notification_commit_recovers_without_duplicate(sessions) -> None:
    from uuid import uuid5

    from app.modules.publishing.notifications import emit_publishing_notification

    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    run = await start(sessions, tenant, workflow)
    await runtime.process_organization(sessions, tenant[0], budget=1)
    async with tenant_session(sessions, tenant) as (db, _):
        operation_id = uuid5(UUID(run["id"]), "action")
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
        await emit_publishing_notification(
            db,
            organization_id=tenant[0],
            business_id=tenant[2],
            recipient_user_id=tenant[1],
            notification_type="AUTOMATION",
            title="Already delivered",
            message="The process ended after committing this effect.",
            dedup_key=f"automation:{operation_id}",
        )
        await db.commit()
    await runtime.process_organization(sessions, tenant[0])
    assert (await detail(sessions, tenant, run))["run"]["status"] == "COMPLETED"
    async with tenant_session(sessions, tenant) as (db, _):
        assert (
            await db.scalar(
                select(func.count())
                .select_from(PublishingNotification)
                .where(PublishingNotification.organization_id == tenant[0])
            )
            == 1
        )


async def test_uncertain_ai_request_is_held_and_manual_replay_refused(
    sessions, monkeypatch
) -> None:
    from uuid import uuid5

    tenant = await create_tenant(sessions)
    workflow = await activated(
        sessions,
        tenant,
        graph(
            action={
                "action": "generate_copy",
                "payload": {"business_id": str(tenant[2]), "topic": "A safe product introduction"},
            }
        ),
    )
    run = await start(sessions, tenant, workflow)
    await runtime.process_organization(sessions, tenant[0], budget=1)
    async with tenant_session(sessions, tenant) as (db, _):
        db.add(
            AutomationStep(
                id=uuid5(UUID(run["id"]), "action"),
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

    async def forbidden_dispatch(*args, **kwargs):
        pytest.fail("An uncertain AI request must never be sent again automatically.")

    monkeypatch.setattr(runtime, "execute_action", forbidden_dispatch)
    await runtime.process_organization(sessions, tenant[0])
    result = await detail(sessions, tenant, run)
    assert (
        result["run"]["status"] == "DEAD_LETTER"
        and result["run"]["error_code"] == "ACTION_OUTCOME_UNCERTAIN"
    )
    async with tenant_session(sessions, tenant) as (db, ctx):
        with pytest.raises(ConflictException):
            await service.control_run(db, ctx, UUID(run["id"]), RunControl(action="retry"), uuid4())


async def test_archiving_cancels_waiting_runs_and_preserves_history(sessions) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant, graph(delay=3600))
    run = await start(sessions, tenant, workflow)
    await runtime.process_organization(sessions, tenant[0])
    async with tenant_session(sessions, tenant) as (db, ctx):
        await service.lifecycle(
            db, ctx, UUID(workflow["id"]), Lifecycle(action="archive", expected_revision=1), uuid4()
        )
        await db.commit()
    result = await detail(sessions, tenant, run)
    assert result["run"]["status"] == "CANCELLED" and result["run"]["completed_at"]
    assert len(result["steps"]) == 2


@pytest.mark.parametrize("rating", [2, 5])
async def test_worker_conditions_take_only_the_selected_branch(sessions, rating: int) -> None:
    tenant = await create_tenant(sessions)
    definition = graph()
    definition["nodes"][0]["next"] = "condition"
    definition["nodes"].insert(
        1,
        {
            "id": "condition",
            "type": "CONDITION",
            "config": {"mode": "all", "rules": [{"field": "rating", "operator": "lt", "value": 3}]},
            "on_true": "action",
            "on_false": "failure",
        },
    )
    definition["nodes"].append({"id": "failure", "type": "FAIL"})
    workflow = await activated(sessions, tenant, definition)
    async with tenant_session(sessions, tenant) as (db, ctx):
        run = await service.create_run(db, ctx, UUID(workflow["id"]), {"rating": rating}, uuid4())
        await db.commit()
    await runtime.process_organization(sessions, tenant[0])
    result = await detail(sessions, tenant, run)
    assert result["run"]["status"] == ("COMPLETED" if rating == 2 else "FAILED")
    assert any(s["node_id"] == "action" for s in result["steps"]) is (rating == 2)


async def test_concurrent_run_quota_is_atomic(sessions, monkeypatch) -> None:
    tenant = await create_tenant(sessions)
    workflow = await activated(sessions, tenant)
    monkeypatch.setitem(service.LIMITS, "runs_per_day", 1)
    results = await asyncio.gather(
        start(sessions, tenant, workflow), start(sessions, tenant, workflow), return_exceptions=True
    )
    assert sum(isinstance(result, dict) for result in results) == 1
    assert sum(isinstance(result, ConflictException) for result in results) == 1


async def test_contact_binding_updates_the_triggering_contact(sessions) -> None:
    from app.modules.inbox.models import InboxContact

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
                display_name="Potential lead",
                lead_status="POTENTIAL_LEAD",
            )
        )
        await db.commit()
    workflow = await activated(
        sessions,
        tenant,
        graph(
            action={
                "action": "update_contact",
                "payload": {"contact_id": "$event.contact_id", "lead_status": "QUALIFIED_LEAD"},
            }
        ),
    )
    async with tenant_session(sessions, tenant) as (db, ctx):
        run = await service.create_run(
            db, ctx, UUID(workflow["id"]), {"contact_id": str(contact_id)}, uuid4()
        )
        await db.commit()
    await runtime.process_organization(sessions, tenant[0])
    assert (await detail(sessions, tenant, run))["run"]["status"] == "COMPLETED"
    async with tenant_session(sessions, tenant) as (db, _):
        assert (await db.get(InboxContact, contact_id)).lead_status == "QUALIFIED_LEAD"


async def test_task_action_reuses_service_with_stable_identity_and_member_guard(sessions) -> None:
    from app.core.exceptions import ValidationException
    from app.modules.campaigns.models import Campaign, CampaignTask
    from app.modules.campaigns.schemas import CampaignTaskCreateDTO
    from app.modules.campaigns.service import create_automation_task

    tenant, other = await create_tenant(sessions), await create_tenant(sessions)
    campaign_id, operation_id = uuid4(), uuid4()
    async with tenant_session(sessions, tenant) as (db, ctx):
        db.add(
            Campaign(
                id=campaign_id,
                organization_id=tenant[0],
                business_id=tenant[2],
                code=f"AUTO-{campaign_id}",
                name="Task target",
            )
        )
        await db.flush()
        dto = CampaignTaskCreateDTO(title="Follow up with lead", assignee_user_id=tenant[1])
        first = await create_automation_task(
            db,
            tenant_context=ctx,
            business_id=tenant[2],
            campaign_id=campaign_id,
            operation_id=operation_id,
            dto=dto,
        )
        repeated = await create_automation_task(
            db,
            tenant_context=ctx,
            business_id=tenant[2],
            campaign_id=campaign_id,
            operation_id=operation_id,
            dto=dto,
        )
        assert first.id == repeated.id == operation_id
        with pytest.raises(ValidationException):
            await create_automation_task(
                db,
                tenant_context=ctx,
                business_id=tenant[2],
                campaign_id=campaign_id,
                operation_id=uuid4(),
                dto=dto.model_copy(update={"assignee_user_id": other[1]}),
            )
        await db.commit()
        assert (
            await db.scalar(
                select(func.count())
                .select_from(CampaignTask)
                .where(CampaignTask.organization_id == tenant[0])
            )
            == 1
        )


async def test_commercial_entitlement_and_usage_share_run_transaction(
    sessions, monkeypatch
) -> None:
    from types import SimpleNamespace

    from app.core.exceptions import ForbiddenException
    from app.modules.billing.models import (
        CustomerSubscription,
        FeatureCatalogue,
        PlanFeature,
        SubscriptionPlan,
        UsageAggregate,
        UsageRecord,
    )

    tenant = await create_tenant(sessions)
    monkeypatch.setattr(service, "get_settings", lambda: SimpleNamespace(ENABLE_SANDBOX_MODE=False))
    async with tenant_session(sessions, tenant) as (db, ctx):
        ctx.organization.org_type = "STANDARD"
        await db.commit()
        draft = await service.create_workflow(
            db,
            ctx,
            WorkflowCreate(business_id=tenant[2], name="Metered workflow", graph=graph()),
            uuid4(),
        )
        with pytest.raises(ForbiddenException):
            await service.lifecycle(
                db,
                ctx,
                UUID(draft["id"]),
                Lifecycle(action="activate", expected_revision=1),
                uuid4(),
            )
        plan = SubscriptionPlan(code=f"automation-meter-{uuid4()}", name="Metered automation test")
        db.add(plan)
        await db.flush()
        key = "automation.runs.monthly"
        if (
            await db.execute(select(FeatureCatalogue).where(FeatureCatalogue.feature_key == key))
        ).scalar_one_or_none() is None:
            db.add(FeatureCatalogue(feature_key=key, name="Automation executions"))
            await db.flush()
        db.add(
            PlanFeature(
                plan_id=plan.id, feature_key=key, is_enabled=True, allowance=1, is_unlimited=False
            )
        )
        db.add(
            CustomerSubscription(
                organization_id=tenant[0],
                plan_id=plan.id,
                status="ACTIVE",
                current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )
        await db.commit()
        workflow = await service.lifecycle(
            db, ctx, UUID(draft["id"]), Lifecycle(action="activate", expected_revision=1), uuid4()
        )
        await db.commit()
    request_key = uuid4()
    run = await start(sessions, tenant, workflow, request_key)
    assert run == await start(sessions, tenant, workflow, request_key)
    with pytest.raises(ForbiddenException):
        await start(sessions, tenant, workflow)
    async with tenant_session(sessions, tenant) as (db, _):
        assert (
            await db.scalar(
                select(func.count())
                .select_from(UsageRecord)
                .where(
                    UsageRecord.organization_id == tenant[0],
                    UsageRecord.feature_key == "automation.runs.monthly",
                )
            )
            == 1
        )
        aggregate = (
            await db.execute(
                select(UsageAggregate).where(
                    UsageAggregate.organization_id == tenant[0],
                    UsageAggregate.feature_key == "automation.runs.monthly",
                )
            )
        ).scalar_one()
        assert aggregate.units_consumed == 1
    await runtime.process_organization(sessions, tenant[0])
    assert (await detail(sessions, tenant, run))["run"]["status"] == "COMPLETED"
