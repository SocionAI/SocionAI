"""Unit & contract tests for LinkedIn AI Autopilot recurring workflows and step chaining."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.core.exceptions import ValidationException
from app.modules.automation.actions import resolve_action_payload, validate_action
from app.modules.automation.schemas import (
    LinkedInAutopilotPresetRequest,
    ScheduleRecurrence,
    compute_next_scheduled_at,
)
from app.modules.automation.service import build_linkedin_autopilot_graph


def test_daily_and_weekly_recurrence_computation() -> None:
    after = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)
    next_daily = compute_next_scheduled_at(
        {"recurrence": {"cadence": "daily", "timezone": "UTC", "hour": 9, "minute": 30}},
        after=after,
    )
    assert next_daily == datetime(2026, 12, 18, 9, 30, tzinfo=timezone.utc)

    # 2026-12-17 is Thursday (weekday=3); next Monday is 2026-12-21 (weekday=0)
    next_weekly = compute_next_scheduled_at(
        {
            "recurrence": {
                "cadence": "weekly",
                "timezone": "UTC",
                "hour": 14,
                "minute": 0,
                "days_of_week": [0],
            }
        },
        after=after,
    )
    assert next_weekly == datetime(2026, 12, 21, 14, 0, tzinfo=timezone.utc)


def test_weekly_recurrence_requires_days() -> None:
    with pytest.raises(ValueError, match="at least one day"):
        ScheduleRecurrence(cadence="weekly", timezone="UTC", hour=9, minute=0, days_of_week=[])


def test_build_linkedin_autopilot_graph_with_and_without_approval() -> None:
    biz_id = uuid.uuid4()
    dest_id = uuid.uuid4()
    with_approval = build_linkedin_autopilot_graph(
        LinkedInAutopilotPresetRequest(
            business_id=biz_id,
            destination_ref_id=dest_id,
            destination_label="SocionAI Official",
            require_approval=True,
        )
    )
    node_ids = [n.id for n in with_approval.nodes]
    assert node_ids == ["trigger", "research", "copy", "image", "approval", "schedule", "complete"]

    without_approval = build_linkedin_autopilot_graph(
        LinkedInAutopilotPresetRequest(
            business_id=biz_id,
            destination_ref_id=dest_id,
            destination_label="SocionAI Official",
            require_approval=False,
        )
    )
    node_ids_no_appr = [n.id for n in without_approval.nodes]
    assert node_ids_no_appr == ["trigger", "research", "copy", "image", "schedule", "complete"]


def test_step_output_chaining_validation_and_resolution() -> None:
    biz_id = uuid.uuid4()
    dest_id = uuid.uuid4()
    payload = {
        "business_id": str(biz_id),
        "ai_content_id": "$steps.copy.ai_content_id",
        "title": "$steps.copy.title",
        "base_body": "$steps.copy.body",
        "hashtags": "$steps.research.hashtags",
        "media_asset_ids": ["$steps.image.publishing_media_asset_id"],
        "scheduled_at": "$run.next_publish_at",
        "targets": [
            {
                "provider_key": "linkedin",
                "external_account_ref_id": str(dest_id),
                "destination_label": "SocionAI Official",
                "target_type": "ORGANIZATION",
            }
        ],
    }
    validate_action("schedule_content", payload)

    content_id = str(uuid.uuid4())
    media_id = str(uuid.uuid4())
    resolved = resolve_action_payload(
        payload,
        {},
        step_outputs={
            "research": {"hashtags": ["AI", "B2B"]},
            "copy": {"ai_content_id": content_id, "title": "AI Scale", "body": "Post body"},
            "image": {"publishing_media_asset_id": media_id},
        },
    )
    assert resolved["ai_content_id"] == content_id
    assert resolved["title"] == "AI Scale"
    assert resolved["base_body"] == "Post body"
    assert resolved["hashtags"] == ["AI", "B2B"]
    assert resolved["media_asset_ids"] == [media_id]
    assert resolved["scheduled_at"] != "$run.next_publish_at"


def test_step_output_chaining_rejects_unknown_field_and_missing_output() -> None:
    with pytest.raises(ValueError, match="Unsupported step output field"):
        validate_action(
            "generate_image",
            {"business_id": str(uuid.uuid4()), "prompt": "$steps.research.secret_key"},
        )

    with pytest.raises(ValidationException, match="unavailable"):
        resolve_action_payload(
            {"business_id": str(uuid.uuid4()), "prompt": "$steps.research.image_prompt"},
            {},
            step_outputs={},
        )
