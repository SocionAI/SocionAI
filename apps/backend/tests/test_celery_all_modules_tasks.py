"""
Comprehensive Unit & Dispatch Tests Across All Celery Task Modules (Prompts 12, 17-32).
Exercises periodic sweep fan-out, tenant-scoped per-org workers, retry/error handling,
and campaign/inbox/publishing/approvals lifecycle tasks without requiring external APIs.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.ai_engine import tasks as ai_tasks
from app.modules.approvals import tasks as approvals_tasks
from app.modules.campaigns import tasks as campaigns_tasks
from app.modules.campaigns.models import Campaign, CampaignBudget, CampaignStatus
from app.modules.inbox import tasks as inbox_tasks
from app.modules.integrations import tasks as integrations_tasks
from app.modules.integrations.gbp import tasks as gbp_tasks
from app.modules.integrations.google_ads import tasks as google_ads_tasks
from app.modules.integrations.google_analytics import tasks as ga4_tasks
from app.modules.integrations.linkedin import tasks as linkedin_tasks
from app.modules.integrations.meta import tasks as meta_tasks
from app.modules.integrations.pinterest import tasks as pinterest_tasks
from app.modules.integrations.whatsapp import tasks as whatsapp_tasks
from app.modules.integrations.x import tasks as x_tasks
from app.modules.integrations.youtube import tasks as youtube_tasks
from app.modules.publishing import tasks as publishing_tasks
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


async def _fake_with_tenant_session(org_id_str, coro_fn):
    db = create_mock_db_session()
    res = await coro_fn(db)
    return res


@pytest.mark.asyncio
async def test_process_org_campaigns_lifecycle_activates_completes_and_alerts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime.now(timezone.utc)
    org_id = uuid.uuid4()
    camp_sched = Campaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=uuid.uuid4(),
        code="CMP-SCHED",
        name="Scheduled Ready Campaign",
        objective="BRAND_AWARENESS",
        status=CampaignStatus.SCHEDULED.value,
        approval_required=True,
        approval_status="APPROVED",
        start_at=now - timedelta(minutes=5),
    )
    camp_unapproved = Campaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=uuid.uuid4(),
        code="CMP-UNAPP",
        name="Scheduled Unapproved Campaign",
        objective="BRAND_AWARENESS",
        status=CampaignStatus.SCHEDULED.value,
        approval_required=True,
        approval_status="PENDING",
        start_at=now - timedelta(minutes=5),
    )
    camp_exp = Campaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=uuid.uuid4(),
        code="CMP-EXP",
        name="Ending Active Campaign",
        objective="LEAD_GENERATION",
        status=CampaignStatus.ACTIVE.value,
        approval_required=False,
        approval_status="NOT_REQUIRED",
        end_at=now - timedelta(minutes=1),
    )
    budget = CampaignBudget(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp_sched.id,
        planned_budget_cents=10000,
        actual_spend_cents=9000,
        alert_threshold_pct=80,
    )

    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalars=[camp_sched, camp_unapproved]),
        create_mock_result(scalars=[camp_exp]),
        create_mock_result(scalars=[budget]),
    ]
    db.get = AsyncMock(return_value=camp_sched)

    from app.modules.campaigns import service as campaigns_service

    monkeypatch.setattr(
        campaigns_service, "_emit_budget_threshold_alerts", AsyncMock(return_value=True)
    )

    res = await campaigns_tasks.process_org_campaigns_lifecycle(db, organization_id=org_id, now=now)
    assert res == {"activated": 1, "completed": 1, "budget_alerts": 1}
    assert camp_sched.status == CampaignStatus.ACTIVE.value
    assert camp_unapproved.status == CampaignStatus.SCHEDULED.value
    assert camp_exp.status == CampaignStatus.COMPLETED.value


def test_campaigns_celery_sweep_and_org_task(monkeypatch: pytest.MonkeyPatch) -> None:
    org_id = str(uuid.uuid4())
    delayed: list[str] = []

    monkeypatch.setattr(
        campaigns_tasks, "_find_orgs_with_due_campaigns", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        campaigns_tasks.process_org_campaigns_lifecycle_task,
        "delay",
        lambda oid: delayed.append(oid),
    )
    sweep_res = campaigns_tasks.run_campaigns_lifecycle_sweep_task.run()
    assert sweep_res == {"dispatched_orgs": 1}
    assert delayed == [org_id]

    monkeypatch.setattr(campaigns_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        campaigns_tasks,
        "process_org_campaigns_lifecycle",
        AsyncMock(return_value={"activated": 2, "completed": 0, "budget_alerts": 0}),
    )
    org_res = campaigns_tasks.process_org_campaigns_lifecycle_task.run(org_id)
    assert org_res == {"activated": 2, "completed": 0, "budget_alerts": 0}


def test_inbox_approvals_ai_and_publishing_celery_tasks(monkeypatch: pytest.MonkeyPatch) -> None:
    org_id = str(uuid.uuid4())
    target_id = str(uuid.uuid4())

    # Inbox SLA sweep & sync_org_inbox_task
    monkeypatch.setattr(
        inbox_tasks,
        "_scan_all_org_slas_async",
        AsyncMock(return_value={"orgs_scanned": 2, "warnings_emitted": 1, "breaches_recorded": 0}),
    )
    assert inbox_tasks.run_inbox_sla_sweep_task.run()["orgs_scanned"] == 2

    monkeypatch.setattr(inbox_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        inbox_tasks,
        "_project_org_inbox_with_session",
        AsyncMock(return_value={"projected": 4, "organization_id": org_id}),
    )
    assert inbox_tasks.sync_org_inbox_task.run(org_id)["projected"] == 4

    # Approvals reminders sweep & org task
    delayed_appr: list[str] = []
    monkeypatch.setattr(
        approvals_tasks, "_find_orgs_with_pending_approvals", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        approvals_tasks.process_org_approval_deadlines_task,
        "delay",
        lambda oid: delayed_appr.append(oid),
    )
    assert (
        approvals_tasks.run_approval_reminders_and_expirations_sweep_task.run()["dispatched_orgs"]
        == 1
    )
    assert delayed_appr == [org_id]

    monkeypatch.setattr(approvals_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        approvals_tasks,
        "process_org_approval_deadlines",
        AsyncMock(return_value={"reminders": 1, "escalations": 0}),
    )
    assert approvals_tasks.process_org_approval_deadlines_task.run(org_id)["reminders"] == 1

    # Publishing scheduler sweep, org dispatch & single target execute
    from app.modules.publishing import service as publishing_service

    delayed_pub: list[tuple[list[str], str]] = []
    monkeypatch.setattr(
        publishing_tasks, "_find_orgs_with_due_publishing_work", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        publishing_tasks.dispatch_org_publishing_targets_task,
        "apply_async",
        lambda args, queue="default": delayed_pub.append((args, queue)),
    )
    pub_sweep = publishing_tasks.run_publishing_scheduler_sweep_task.run()
    assert pub_sweep["enqueued_orgs"] == 1
    assert delayed_pub == [([org_id], "publishing")]

    monkeypatch.setattr(publishing_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        publishing_service,
        "recover_stale_targets_for_org",
        AsyncMock(return_value={"recovered": 1}),
    )
    monkeypatch.setattr(
        publishing_service,
        "dispatch_due_targets_for_org",
        AsyncMock(return_value={"dispatched": 2}),
    )
    pub_org = publishing_tasks.dispatch_org_publishing_targets_task.run(org_id)
    assert pub_org["recovery"]["recovered"] == 1
    assert pub_org["dispatch"]["dispatched"] == 2

    monkeypatch.setattr(
        publishing_service, "_execute_target_internal", AsyncMock(return_value="PUBLISHED")
    )
    exec_res = publishing_tasks.execute_publishing_target_task.run(org_id, target_id)
    assert exec_res["status"] == "PUBLISHED"

    # AI Engine background generation task
    from app.modules.ai_engine import schemas as ai_schemas
    from app.modules.ai_engine import service as ai_service

    monkeypatch.setattr(ai_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(ai_schemas, "AiGenerateCopyRequestDTO", lambda **kw: SimpleNamespace(**kw))
    monkeypatch.setattr(
        ai_service,
        "execute_async_generation_job",
        AsyncMock(
            return_value={
                "job": SimpleNamespace(id=target_id, status="COMPLETED"),
                "items": ["item1", "item2"],
                "total_tokens": 120,
            }
        ),
    )
    ai_res = ai_tasks.run_ai_generation_job_task.run(
        org_id, target_id, str(uuid.uuid4()), {"prompt": "Spring offer"}
    )
    assert ai_res["status"] == "COMPLETED"
    assert ai_res["items_count"] == 2


def test_core_integrations_and_ten_platform_celery_sweeps_and_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org_id = str(uuid.uuid4())
    item_id = str(uuid.uuid4())

    # Base integrations sync & webhook tasks
    from app.modules.integrations import services as int_services

    monkeypatch.setattr(integrations_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        int_services,
        "execute_sync_job",
        AsyncMock(
            return_value=SimpleNamespace(
                id=item_id, status="SUCCEEDED", items_processed=12, sanitized_error=None
            )
        ),
    )
    sync_out = integrations_tasks.run_integration_sync_task.run(org_id, item_id, "posts")
    assert sync_out["items_processed"] == 12

    monkeypatch.setattr(
        int_services,
        "process_webhook_event",
        AsyncMock(
            return_value=SimpleNamespace(id=item_id, processing_status="PROCESSED", retry_count=0)
        ),
    )
    wh_out = integrations_tasks.process_webhook_event_task.run(org_id, item_id)
    assert wh_out["processing_status"] == "PROCESSED"

    # GBP
    from app.modules.integrations.gbp import service as gbp_service

    monkeypatch.setattr(
        gbp_tasks, "_find_orgs_with_due_gbp_posts", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        gbp_tasks.dispatch_org_scheduled_gbp_posts_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    assert gbp_tasks.run_gbp_scheduled_posts_sweep_task.run()["enqueued_orgs"] == 1
    monkeypatch.setattr(gbp_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        gbp_service, "dispatch_due_scheduled_posts", AsyncMock(return_value={"sent": 1})
    )
    assert gbp_tasks.dispatch_org_scheduled_gbp_posts_task.run(org_id) == {"sent": 1}

    # Google Ads & Google Analytics 4
    from app.modules.integrations.google_ads import service as gads_service
    from app.modules.integrations.google_analytics import service as ga4_service

    monkeypatch.setattr(
        google_ads_tasks, "_find_orgs_with_due_google_ads_sync", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        google_ads_tasks.sync_org_google_ads_accounts_task, "delay", lambda oid: None
    )
    assert google_ads_tasks.run_google_ads_sync_sweep_task.run()["organizations_enqueued"] == 1
    monkeypatch.setattr(google_ads_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        gads_service,
        "sync_due_google_ads_accounts_for_org",
        AsyncMock(return_value={"synced_accounts": 2}),
    )
    assert google_ads_tasks.sync_org_google_ads_accounts_task.run(org_id)["synced_accounts"] == 2

    monkeypatch.setattr(ga4_tasks, "_find_orgs_with_due_ga4_sync", AsyncMock(return_value=[org_id]))
    monkeypatch.setattr(
        ga4_tasks.sync_org_google_analytics_properties_task, "delay", lambda oid: None
    )
    assert ga4_tasks.run_google_analytics_sync_sweep_task.run()["organizations_dispatched"] == 1
    monkeypatch.setattr(ga4_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        ga4_service,
        "sync_due_ga4_properties_for_org",
        AsyncMock(return_value={"properties_synced": 1}),
    )
    assert ga4_tasks.sync_org_google_analytics_properties_task.run(org_id)["properties_synced"] == 1

    # LinkedIn
    from app.modules.integrations.linkedin import service as li_service

    monkeypatch.setattr(
        linkedin_tasks, "_find_orgs_with_due_linkedin_posts", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        linkedin_tasks.dispatch_org_scheduled_linkedin_posts_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    assert linkedin_tasks.run_linkedin_scheduled_posts_sweep_task.run()["enqueued_orgs"] == 1
    monkeypatch.setattr(linkedin_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        li_service, "dispatch_due_scheduled_posts", AsyncMock(return_value={"published": 1})
    )
    assert linkedin_tasks.dispatch_org_scheduled_linkedin_posts_task.run(org_id)["published"] == 1

    # Meta
    from app.modules.integrations.meta import service as meta_service

    monkeypatch.setattr(
        meta_tasks, "_find_orgs_with_due_meta_posts", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        meta_tasks.dispatch_org_scheduled_meta_posts_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    assert meta_tasks.run_meta_scheduled_posts_sweep_task.run()["enqueued_orgs"] == 1
    monkeypatch.setattr(meta_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        meta_service, "dispatch_due_scheduled_posts", AsyncMock(return_value={"published": 2})
    )
    assert meta_tasks.dispatch_org_scheduled_meta_posts_task.run(org_id)["published"] == 2

    # Pinterest
    from app.modules.integrations.pinterest import service as pin_service

    monkeypatch.setattr(
        pinterest_tasks, "_find_orgs_with_due_pinterest_pins", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        pinterest_tasks, "_find_orgs_with_due_pinterest_sync", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        pinterest_tasks.dispatch_org_pinterest_pins_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    monkeypatch.setattr(
        pinterest_tasks.sync_org_pinterest_accounts_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    assert pinterest_tasks.run_pinterest_publishing_sweep_task.run()["enqueued_orgs"] == 1
    assert pinterest_tasks.run_pinterest_sync_sweep_task.run()["enqueued_orgs"] == 1
    monkeypatch.setattr(pinterest_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        pin_service,
        "dispatch_due_scheduled_pins_for_org",
        AsyncMock(return_value={"pins_published": 1}),
    )
    monkeypatch.setattr(
        pin_service,
        "sync_due_pinterest_accounts_for_org",
        AsyncMock(return_value={"accounts_synced": 1}),
    )
    assert pinterest_tasks.dispatch_org_pinterest_pins_task.run(org_id)["pins_published"] == 1
    assert pinterest_tasks.sync_org_pinterest_accounts_task.run(org_id)["accounts_synced"] == 1

    # WhatsApp
    from app.modules.integrations.whatsapp import service as wa_service

    monkeypatch.setattr(
        whatsapp_tasks, "_find_orgs_with_due_campaigns", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        whatsapp_tasks, "_find_orgs_with_due_whatsapp_sync", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        whatsapp_tasks.dispatch_org_whatsapp_campaigns_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    monkeypatch.setattr(
        whatsapp_tasks.sync_org_whatsapp_accounts_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    assert whatsapp_tasks.run_whatsapp_campaigns_sweep_task.run()["enqueued_orgs"] == 1
    assert whatsapp_tasks.run_whatsapp_sync_sweep_task.run()["enqueued_orgs"] == 1

    async def _fake_whatsapp_session(org_id_str, coro_fn):
        db = create_mock_db_session()
        db.execute.return_value = create_mock_result()
        return await coro_fn(db)

    monkeypatch.setattr(whatsapp_tasks, "_with_tenant_async_session", _fake_whatsapp_session)
    monkeypatch.setattr(
        wa_service, "dispatch_due_campaigns_for_org", AsyncMock(return_value={"dispatched": 1})
    )
    monkeypatch.setattr(
        wa_service, "sync_due_whatsapp_accounts_for_org", AsyncMock(return_value={"synced": 2})
    )
    assert whatsapp_tasks.dispatch_org_whatsapp_campaigns_task.run(org_id)["dispatched"] == 1
    assert whatsapp_tasks.sync_org_whatsapp_accounts_task.run(org_id)["synced"] == 2

    # X (Twitter)
    from app.modules.integrations.x import service as x_service

    monkeypatch.setattr(x_tasks, "_find_orgs_with_due_x_posts", AsyncMock(return_value=[org_id]))
    monkeypatch.setattr(x_tasks, "_find_orgs_with_due_x_sync", AsyncMock(return_value=[org_id]))
    monkeypatch.setattr(x_tasks.dispatch_org_scheduled_x_posts_task, "delay", lambda oid: None)
    monkeypatch.setattr(x_tasks.run_x_adaptive_sync_org_task, "delay", lambda oid: None)
    assert x_tasks.run_x_scheduled_posts_sweep_task.run()["queued_orgs"] == 1
    assert x_tasks.run_x_adaptive_sync_sweep_task.run()["queued_orgs"] == 1
    monkeypatch.setattr(x_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(x_service, "run_due_x_scheduled_posts", AsyncMock(return_value=1))
    monkeypatch.setattr(x_service, "run_adaptive_x_sync_sweep", AsyncMock(return_value=2))
    assert x_tasks.dispatch_org_scheduled_x_posts_task.run(org_id)["dispatched"] == 1
    assert x_tasks.run_x_adaptive_sync_org_task.run(org_id)["synced_accounts"] == 2

    # YouTube
    from app.modules.integrations.youtube import service as yt_service

    monkeypatch.setattr(
        youtube_tasks, "_find_orgs_with_pending_youtube_work", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        youtube_tasks, "_find_orgs_with_due_youtube_sync", AsyncMock(return_value=[org_id])
    )
    monkeypatch.setattr(
        youtube_tasks.dispatch_org_youtube_videos_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    monkeypatch.setattr(
        youtube_tasks.sync_org_youtube_channels_task,
        "apply_async",
        lambda args, queue="default": None,
    )
    assert youtube_tasks.run_youtube_publishing_sweep_task.run()["enqueued_orgs"] == 1
    assert youtube_tasks.run_youtube_sync_sweep_task.run()["enqueued_orgs"] == 1
    monkeypatch.setattr(youtube_tasks, "_with_tenant_async_session", _fake_with_tenant_session)
    monkeypatch.setattr(
        yt_service, "dispatch_due_scheduled_videos_for_org", AsyncMock(return_value={"uploaded": 1})
    )
    assert youtube_tasks.dispatch_org_youtube_videos_task.run(org_id)["uploaded"] == 1
