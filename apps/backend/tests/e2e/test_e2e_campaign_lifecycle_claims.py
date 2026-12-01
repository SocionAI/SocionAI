"""Real restricted-role overlapping campaign workers and task redelivery."""

import asyncio
import os
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.database import (
    OrganizationAsyncSession,
    assert_connection_role_safe,
    bind_organization_context,
)
from app.modules.business.models import Business
from app.modules.campaigns.models import (
    Campaign,
    CampaignActivity,
    CampaignBudget,
    CampaignStatus,
    CampaignStatusHistory,
)
from app.modules.campaigns.tasks import process_org_campaigns_lifecycle
from app.modules.publishing.models import PublishingNotification
from tests.e2e.conftest import EvidenceRecorder, TrackedClient


@pytest.mark.parametrize("claim", ["activation", "completion", "budget"])
async def test_campaign_worker_overlap_and_redelivery(
    claim: str,
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # This creates disposable rows only in the service helper's isolated DEV database.
    assert os.environ.get("E2E_ISOLATED_INVOCATION")
    settings = get_settings()
    assert settings.ENVIRONMENT in {"development", "testing", "sandbox"}
    assert settings.ENABLE_SANDBOX_MODE
    name = f"test_campaign_worker_overlap_and_redelivery[{claim}]"
    registered = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=name,
        summary=f"Create isolated organization for overlapping campaign {claim}",
        json_body={
            "email": f"campaign-claim-{claim}-{run_id}@example.com",
            "password": f"CampaignClaim!{run_id}",
            "full_name": "Campaign Claim Owner",
            "organization_name": f"Campaign claim {claim} {run_id}",
        },
    )
    assert registered.status_code == 201
    organization_id = UUID(registered.json()["data"]["default_organization_id"])
    campaign_id = uuid4()
    business_id = uuid4()
    now = datetime.now(timezone.utc)
    initial = CampaignStatus.SCHEDULED if claim == "activation" else CampaignStatus.ACTIVE
    final = CampaignStatus.COMPLETED if claim == "completion" else CampaignStatus.ACTIVE
    expected_key = {
        "activation": "activated",
        "completion": "completed",
        "budget": "budget_alerts",
    }[claim]
    expected = {"activated": 0, "completed": 0, "budget_alerts": 0}
    expected[expected_key] = 1
    empty = {"activated": 0, "completed": 0, "budget_alerts": 0}
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(
        engine,
        class_=OrganizationAsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        async with engine.connect() as connection:
            await assert_connection_role_safe(connection)
        async with sessions() as setup:
            await bind_organization_context(setup, organization_id)
            setup.add(
                Business(
                    id=business_id,
                    organization_id=organization_id,
                    name="Campaign claim business",
                    slug=f"campaign-claim-{claim}-{run_id}",
                )
            )
            await setup.flush()
            setup.add(
                Campaign(
                    id=campaign_id,
                    organization_id=organization_id,
                    business_id=business_id,
                    code=f"CLAIM-{run_id}",
                    name=f"Overlapping {claim}",
                    status=initial.value,
                    approval_required=True,
                    approval_status="APPROVED",
                    start_at=now - timedelta(minutes=1),
                    end_at=now + timedelta(days=1)
                    if claim != "completion"
                    else now - timedelta(seconds=1),
                )
            )
            await setup.flush()
            if claim == "budget":
                setup.add(
                    CampaignBudget(
                        organization_id=organization_id,
                        campaign_id=campaign_id,
                        planned_budget_cents=10000,
                        actual_spend_cents=8500,
                        alert_threshold_pct=80,
                    )
                )
            await setup.commit()

        selected = asyncio.Event()
        release = asyncio.Event()
        async with sessions() as first, sessions() as second:
            await bind_organization_context(first, organization_id)
            await bind_organization_context(second, organization_id)
            execute = first.execute

            async def pause_after_selection(statement: Any, *args: Any, **kwargs: Any) -> Any:
                result = await execute(statement, *args, **kwargs)
                if isinstance(statement, Select) and not selected.is_set():
                    entity = statement.column_descriptions[0].get("entity")
                    matching_campaign = (
                        entity is Campaign and initial.value in statement.compile().params.values()
                    )
                    if (claim == "budget" and entity is CampaignBudget) or (
                        claim != "budget" and matching_campaign
                    ):
                        # Hold a real selected row before the first worker mutates it.
                        selected.set()
                        await release.wait()
                return result

            monkeypatch.setattr(first, "execute", pause_after_selection)
            task = asyncio.create_task(
                process_org_campaigns_lifecycle(first, organization_id=organization_id, now=now)
            )
            try:
                await asyncio.wait_for(selected.wait(), timeout=10)
                second_result = await asyncio.wait_for(
                    process_org_campaigns_lifecycle(
                        second, organization_id=organization_id, now=now
                    ),
                    timeout=10,
                )
                await second.commit()
            finally:
                release.set()
                try:
                    first_result = await asyncio.wait_for(task, timeout=10)
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
            await first.commit()
        assert first_result == expected
        assert second_result == empty

        async with sessions() as redelivery:
            await bind_organization_context(redelivery, organization_id)
            assert (
                await process_org_campaigns_lifecycle(
                    redelivery, organization_id=organization_id, now=now
                )
                == empty
            )
            await redelivery.commit()
            campaign = await redelivery.get(Campaign, campaign_id)
            assert campaign is not None and campaign.status == final.value
            for model in (CampaignStatusHistory, CampaignActivity):
                count = (
                    await redelivery.execute(
                        select(func.count(model.id)).where(model.campaign_id == campaign_id)
                    )
                ).scalar_one()
                assert count == (0 if claim == "budget" else 1)
            if claim == "budget":
                assert campaign.budget is not None
                assert campaign.budget.alert_80_triggered_at is not None
                count = (
                    await redelivery.execute(
                        select(func.count(PublishingNotification.id)).where(
                            PublishingNotification.dedup_key == f"camp_bgt_thresh_80:{campaign_id}"
                        )
                    )
                ).scalar_one()
                assert count == 1
        evidence.record_infra(
            f"Campaign {claim}: overlapping workers and redelivery",
            "PASSED",
            "Two restricted-role transactions claimed work once; redelivery added no duplicate rows.",
        )
    finally:
        await engine.dispose()
