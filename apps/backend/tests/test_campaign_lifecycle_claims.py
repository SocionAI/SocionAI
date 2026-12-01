"""Transaction ownership and audit contracts for campaign lifecycle claims."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from app.modules.campaigns.models import (
    Campaign,
    CampaignActivity,
    CampaignStatus,
    CampaignStatusHistory,
)
from app.modules.campaigns.tasks import process_org_campaigns_lifecycle
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


async def test_lifecycle_claims_lock_only_owned_rows_until_caller_commit() -> None:
    organization_id = uuid4()
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result()

    assert await process_org_campaigns_lifecycle(db, organization_id=organization_id) == {
        "activated": 0,
        "completed": 0,
        "budget_alerts": 0,
    }

    for index, call in enumerate(db.execute.await_args_list):
        statement = call.args[0]
        sql = str(statement.compile(dialect=postgresql.dialect()))
        table = "campaigns" if index < 2 else "campaign_budgets"
        assert f"FOR UPDATE OF {table} SKIP LOCKED" in sql
        assert "campaigns.organization_id =" in sql
        assert organization_id in statement.compile().params.values()
        if index == 2:
            # Earlier select-in eager loads must not hide another worker's committed alert flag.
            assert statement.get_execution_options().get("populate_existing") is True
    assert db.execute.await_count == 3
    db.commit.assert_not_awaited()
    db.rollback.assert_not_awaited()


@pytest.mark.parametrize(
    ("initial_status", "final_status", "timestamp_field", "count_field"),
    [
        (CampaignStatus.SCHEDULED, CampaignStatus.ACTIVE, "activated_at", "activated"),
        (CampaignStatus.ACTIVE, CampaignStatus.COMPLETED, "completed_at", "completed"),
    ],
)
async def test_claim_records_one_transition_and_preserves_first_timestamp(
    initial_status: CampaignStatus,
    final_status: CampaignStatus,
    timestamp_field: str,
    count_field: str,
) -> None:
    organization_id = uuid4()
    now = datetime.now(timezone.utc)
    first_timestamp = now - timedelta(minutes=5)
    campaign = Campaign(
        id=uuid4(),
        organization_id=organization_id,
        business_id=uuid4(),
        code="CLAIM",
        name="Claimed campaign",
        status=initial_status.value,
        start_at=first_timestamp,
        end_at=first_timestamp,
        approval_required=True,
        approval_status="APPROVED",
        **{timestamp_field: first_timestamp},
    )
    db = create_mock_db_session()
    rows = [campaign]
    db.execute.side_effect = [
        create_mock_result(scalars=rows if initial_status == CampaignStatus.SCHEDULED else []),
        create_mock_result(scalars=rows if initial_status == CampaignStatus.ACTIVE else []),
        create_mock_result(),
    ]

    result = await process_org_campaigns_lifecycle(db, organization_id=organization_id, now=now)

    assert result[count_field] == 1
    assert sum(result.values()) == 1
    assert campaign.status == final_status.value
    assert getattr(campaign, timestamp_field) == first_timestamp
    added = [call.args[0] for call in db.add.call_args_list]
    history = [row for row in added if isinstance(row, CampaignStatusHistory)]
    activities = [row for row in added if isinstance(row, CampaignActivity)]
    assert len(history) == len(activities) == 1
    assert history[0].from_status == initial_status.value
    assert history[0].to_status == final_status.value
    assert history[0].organization_id == activities[0].organization_id == organization_id
    assert history[0].campaign_id == activities[0].campaign_id == campaign.id
    db.commit.assert_not_awaited()
