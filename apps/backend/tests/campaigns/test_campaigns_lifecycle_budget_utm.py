"""
Comprehensive Unit Tests for Campaign Management State Machine, Capabilities,
RBAC Permissions, UTM Sanitization, Budget Thresholds & Pagination Allowlisting.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.core.authorization import Permission, business_role_has_permission, role_has_permission
from app.core.exceptions import ValidationException
from app.modules.campaigns import service as camp_service
from app.modules.campaigns.models import Campaign, CampaignBudget, CampaignStatus
from app.modules.campaigns.schemas import (
    CampaignCreateDTO,
    CampaignTransitionDTO,
    CampaignUtmCreateDTO,
)
from app.modules.campaigns.state_machine import validate_campaign_transition


def test_campaign_state_machine_enforces_valid_transitions_and_approval_gates() -> None:
    # Cannot jump directly from DRAFT to ACTIVE without planning/approval
    with pytest.raises(ValidationException) as exc:
        validate_campaign_transition(
            current_status=CampaignStatus.DRAFT.value,
            target_status=CampaignStatus.ACTIVE.value,
            approval_required=False,
            approval_status="NONE",
            has_channels=True,
        )
    assert exc.value.details["code"] == "INVALID_CAMPAIGN_TRANSITION"

    # Cannot launch APPROVED campaign with zero attached channels
    with pytest.raises(ValidationException) as no_ch_exc:
        validate_campaign_transition(
            current_status=CampaignStatus.APPROVED.value,
            target_status=CampaignStatus.ACTIVE.value,
            approval_required=True,
            approval_status="APPROVED",
            has_channels=False,
        )
    assert no_ch_exc.value.details["code"] == "CAMPAIGN_NO_CHANNELS"

    # Cannot transition PLANNED -> ACTIVE while approval_required=True and approval_status!=APPROVED
    with pytest.raises(ValidationException) as appr_exc:
        validate_campaign_transition(
            current_status=CampaignStatus.PLANNED.value,
            target_status=CampaignStatus.ACTIVE.value,
            approval_required=True,
            approval_status="PENDING",
            has_channels=True,
        )
    assert appr_exc.value.details["code"] == "CAMPAIGN_APPROVAL_REQUIRED"

    # Legal chain succeeds
    validate_campaign_transition(
        current_status=CampaignStatus.DRAFT.value,
        target_status=CampaignStatus.PLANNED.value,
        approval_required=True,
        approval_status="NONE",
        has_channels=True,
    )
    validate_campaign_transition(
        current_status=CampaignStatus.APPROVED.value,
        target_status=CampaignStatus.SCHEDULED.value,
        approval_required=True,
        approval_status="APPROVED",
        has_channels=True,
    )
    validate_campaign_transition(
        current_status=CampaignStatus.SCHEDULED.value,
        target_status=CampaignStatus.ACTIVE.value,
        approval_required=True,
        approval_status="APPROVED",
        has_channels=True,
    )


def test_campaign_dto_and_utm_builder_reject_unsafe_urls() -> None:
    with pytest.raises(ValueError):
        CampaignCreateDTO(
            business_id=uuid.uuid4(),
            name="Bad Dates",
            start_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
            end_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )

    with pytest.raises(ValidationException) as bad_url:
        camp_service._build_validated_utm_url(
            CampaignUtmCreateDTO(
                label="XSS Trap",
                base_url="javascript:alert(1)",
                utm_source="linkedin",
                utm_medium="social",
                utm_campaign="q4_launch",
            )
        )
    assert bad_url.value.details["code"] == "INVALID_UTM_URL"

    clean_url = camp_service._build_validated_utm_url(
        CampaignUtmCreateDTO(
            label="LinkedIn Hero CTA",
            base_url="https://socionai.example.com/offer?ref=hero",
            utm_source="linkedin",
            utm_medium="organic_social",
            utm_campaign="spring_2026",
            utm_content="card_a",
        )
    )
    assert "utm_source=linkedin" in clean_url
    assert "utm_medium=organic_social" in clean_url
    assert "utm_campaign=spring_2026" in clean_url
    assert "ref=hero" in clean_url


def test_campaign_objectives_capabilities_and_rbac_matrix() -> None:
    catalog = camp_service.get_objectives_and_capabilities()
    assert len(catalog["objectives"]) == 12
    provider_keys = {c["provider_key"] for c in catalog["channels"]}
    assert {
        "google_business_profile",
        "meta_facebook",
        "meta_instagram",
        "linkedin",
        "x",
        "youtube",
        "pinterest",
        "whatsapp_business",
        "google_ads",
        "google_analytics",
    }.issubset(provider_keys)

    # RBAC separation
    assert role_has_permission("OWNER", Permission.CAMPAIGNS_BUDGET_MANAGE.value)
    assert role_has_permission("OWNER", Permission.CAMPAIGNS_EXPORT.value)
    assert not role_has_permission("COLLABORATOR", Permission.CAMPAIGNS_PUBLISH.value)
    assert not role_has_permission("VIEWER", Permission.CAMPAIGNS_MANAGE.value)
    assert role_has_permission("VIEWER", Permission.CAMPAIGNS_VIEW.value)
    assert business_role_has_permission("ANALYST", Permission.CAMPAIGNS_EXPORT.value)
    assert not business_role_has_permission("CONTENT_CREATOR", Permission.CAMPAIGNS_APPROVE.value)


@pytest.mark.asyncio
async def test_budget_threshold_alerts_emit_deduplicated_notifications(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org_id = uuid.uuid4()
    biz_id = uuid.uuid4()
    camp = Campaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=biz_id,
        owner_user_id=None,
        code="CMP-2026-ALERT1",
        name="Budget Alert Probe",
        status=CampaignStatus.ACTIVE.value,
    )
    budget = CampaignBudget(
        id=uuid.uuid4(),
        organization_id=org_id,
        campaign_id=camp.id,
        currency="USD",
        planned_budget_cents=10000,
        actual_spend_cents=8500,
        alert_threshold_pct=80,
    )

    emitted_calls: list[dict] = []

    async def _fake_emit(db, **kwargs):
        emitted_calls.append(kwargs)
        return None

    monkeypatch.setattr(camp_service, "emit_publishing_notification", _fake_emit)

    class _NoopDb:
        async def execute(self, stmt):
            class _R:
                def scalar_one_or_none(self):
                    return None

            return _R()

    first = await camp_service._emit_budget_threshold_alerts(
        _NoopDb(), campaign=camp, budget=budget
    )
    assert first is True
    assert budget.alert_80_triggered_at is not None
    assert budget.alert_100_triggered_at is None
    assert len(emitted_calls) == 1

    # Re-running at 85% does not duplicate notification
    second = await camp_service._emit_budget_threshold_alerts(
        _NoopDb(), campaign=camp, budget=budget
    )
    assert second is False
    assert len(emitted_calls) == 1

    # Pushing spend to 100% triggers exhaustion alert once
    budget.actual_spend_cents = 10500
    third = await camp_service._emit_budget_threshold_alerts(
        _NoopDb(), campaign=camp, budget=budget
    )
    assert third is True
    assert budget.alert_100_triggered_at is not None
    assert len(emitted_calls) == 2

    # Transition DTO validation
    dto = CampaignTransitionDTO(target_status="PAUSED", reason="Hold creatives")
    assert dto.target_status == "PAUSED"
