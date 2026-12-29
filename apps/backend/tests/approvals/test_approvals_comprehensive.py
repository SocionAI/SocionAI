"""
Comprehensive Tests for Content Approvals, Collaboration, Publish Gatekeeper & Router Contracts (Prompt 29).
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.exceptions import ConflictException
from app.main import app
from app.modules.approvals import router as approvals_router
from app.modules.approvals.engine import (
    _content_type_specificity_score,
    _platform_specificity_score,
    evaluate_stage_condition,
    evaluate_stage_outcome,
    role_or_business_role_exists,
)
from app.modules.approvals.gatekeeper import compute_content_snapshot_hash
from app.modules.approvals.models import ApprovalStageRule, ApprovalStageType, ApprovalTaskStatus
from app.modules.approvals.state_machine import assert_valid_approval_transition
from app.modules.approvals.templates import get_workflow_template, list_workflow_templates
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_approvals_templates_specificity_engine_and_snapshot_hash() -> None:
    templates = list_workflow_templates()
    assert len(templates) >= 1
    first = templates[0]
    fetched = get_workflow_template(first.template_key)
    assert fetched is not None and fetched.template_key == first.template_key
    assert get_workflow_template("non_existent_template_xyz") is None

    assert _platform_specificity_score(["*"], ["linkedin"]) == 0
    assert _platform_specificity_score(["linkedin", "meta"], ["linkedin"]) == 10
    assert _content_type_specificity_score(["*"], "SOCIAL_POST") == 0
    assert _content_type_specificity_score(["SOCIAL_POST"], "SOCIAL_POST") == 10

    cond_stage = SimpleNamespace(
        stage_type=ApprovalStageType.CONDITIONAL.value,
        condition_json={
            "platforms": ["linkedin"],
            "requires_keywords": ["discount"],
            "min_targets": 1,
        },
    )
    assert (
        evaluate_stage_condition(
            cond_stage,  # type: ignore[arg-type]
            content_type="SOCIAL_POST",
            platforms=["linkedin"],
            body_text="Enjoy 20% discount today",
            title="Spring Promo",
            is_ai_generated=True,
            target_count=2,
            schedule_mode="SCHEDULED",
        )
        is True
    )
    assert (
        evaluate_stage_condition(
            cond_stage,  # type: ignore[arg-type]
            content_type="SOCIAL_POST",
            platforms=["youtube"],
            body_text="Regular update",
            title="Newsletter",
            is_ai_generated=False,
            target_count=1,
            schedule_mode="SCHEDULED",
        )
        is False
    )
    assert role_or_business_role_exists("OWNER") is True

    # Snapshot hash determinism & sensitivity
    h1 = compute_content_snapshot_hash(
        title="Launch",
        base_body="Body v1",
        link_url="https://socionai.example.com",
        hashtags=["ai"],
        media_asset_ids=["m1", "m2"],
        targets_payload=[{"provider_key": "linkedin", "external_account_ref_id": "urn:1"}],
    )
    h2 = compute_content_snapshot_hash(
        title="Launch",
        base_body="Body v1",
        link_url="https://socionai.example.com",
        hashtags=["#AI"],
        media_asset_ids=["m1", "m2"],
        targets_payload=[{"provider_key": "linkedin", "external_account_ref_id": "urn:1"}],
    )
    h3 = compute_content_snapshot_hash(
        title="Launch EDITED",
        base_body="Body v1",
        link_url="https://socionai.example.com",
        hashtags=["ai"],
        media_asset_ids=["m1", "m2"],
        targets_payload=[{"provider_key": "linkedin", "external_account_ref_id": "urn:1"}],
    )
    assert h1 == h2 and h1 != h3

    # Legal vs illegal approval transitions
    assert_valid_approval_transition("PENDING_APPROVAL", "IN_REVIEW")
    with pytest.raises(ConflictException):
        assert_valid_approval_transition("APPROVED", "PENDING_APPROVAL")

    all_stage = SimpleNamespace(
        is_mandatory=True,
        stage_type=ApprovalStageType.SEQUENTIAL.value,
        approval_rule=ApprovalStageRule.ALL_REVIEWERS.value,
        required_approvals_count=2,
        mandatory_final_approver_user_id=None,
    )
    t_ok = SimpleNamespace(
        status=ApprovalTaskStatus.APPROVED.value,
        is_mandatory_final=False,
        assigned_user_id=uuid.uuid4(),
        is_optional_reviewer=False,
    )
    t_pending = SimpleNamespace(
        status=ApprovalTaskStatus.PENDING.value,
        is_mandatory_final=False,
        assigned_user_id=uuid.uuid4(),
        is_optional_reviewer=False,
    )
    assert evaluate_stage_outcome(all_stage, [t_ok, t_ok]) == "APPROVED"  # type: ignore[arg-type]
    min_stage = SimpleNamespace(
        is_mandatory=True,
        stage_type=ApprovalStageType.SEQUENTIAL.value,
        approval_rule=ApprovalStageRule.MIN_COUNT.value,
        required_approvals_count=2,
        mandatory_final_approver_user_id=None,
    )
    assert evaluate_stage_outcome(min_stage, [t_ok, t_pending]) == "PARTIALLY_APPROVED"  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_approvals_router_auth_workflows_and_audit_export(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        for path in [
            "/api/v1/approvals/workflows",
            "/api/v1/approvals/tasks",
            "/api/v1/approvals/instances",
            "/api/v1/approvals/delegations",
            "/api/v1/approvals/metrics",
            "/api/v1/approvals/audit-logs",
        ]:
            assert (await anon.get(path)).status_code == 401

    user = create_mock_user(email="approver@socionai.com", full_name="Approver")
    user.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()

    monkeypatch.setattr(approvals_router.service, "list_workflows", AsyncMock(return_value=[]))
    monkeypatch.setattr(approvals_router.service, "list_delegations", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        approvals_router.service,
        "export_audit_logs_csv",
        AsyncMock(return_value="id,action\n1,APPROVED\n"),
    )

    with fastapi_dependency_overrides(app, user=user, org=org, mock_db=db):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            tpl = await client.get("/api/v1/approvals/workflows/templates")
            assert tpl.status_code == 200
            assert len(tpl.json()["data"]) >= 1

            wfs = await client.get("/api/v1/approvals/workflows")
            assert wfs.status_code == 200 and wfs.json()["data"] == []

            dels = await client.get("/api/v1/approvals/delegations")
            assert dels.status_code == 200

            csv_resp = await client.get("/api/v1/approvals/audit-logs/export")
            assert csv_resp.status_code == 200
            assert "APPROVED" in csv_resp.text
