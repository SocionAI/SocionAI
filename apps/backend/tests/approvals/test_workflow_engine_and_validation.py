"""
Unit & Integration Tests for Approval Workflow Configuration, Validators, Templates,
Workflow Resolution Precedence, Condition Evaluation & Stage Completion Rules (Prompt 29).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import ValidationException
from app.modules.approvals.engine import (
    evaluate_stage_condition,
    evaluate_stage_outcome,
    select_applicable_workflow,
)
from app.modules.approvals.models import (
    ApprovalStageRule,
    ApprovalStageType,
    ApprovalTask,
    ApprovalTaskStatus,
    ApprovalWorkflow,
    ApprovalWorkflowStage,
    ApprovalWorkflowVersion,
)
from app.modules.approvals.schemas import (
    ApprovalWorkflowStageCreateDTO,
    ReviewerTargetSpecDTO,
    StageConditionSpecDTO,
)
from app.modules.approvals.state_machine import VALID_APPROVAL_TRANSITIONS
from app.modules.approvals.templates import get_workflow_template, list_workflow_templates
from app.modules.approvals.validators import validate_workflow_definition
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


def test_builtin_templates_and_state_machine_transitions() -> None:
    templates = list_workflow_templates()
    keys = {t.template_key for t in templates}
    assert {
        "quick_single_approver",
        "sequential_marketing_owner",
        "parallel_brand_and_final",
        "conditional_branch_compliance",
    }.issubset(keys)
    assert get_workflow_template("parallel_brand_and_final") is not None
    assert "APPROVED" in VALID_APPROVAL_TRANSITIONS["PENDING_APPROVAL"]
    assert "REVISION_REQUESTED" in VALID_APPROVAL_TRANSITIONS["IN_REVIEW"]
    assert "RESUBMITTED" in VALID_APPROVAL_TRANSITIONS["REVISION_REQUESTED"]
    assert VALID_APPROVAL_TRANSITIONS["REJECTED"] == set()
    assert VALID_APPROVAL_TRANSITIONS["WITHDRAWN"] == set()


@pytest.mark.asyncio
async def test_validator_rejects_contradictory_and_cross_tenant_workflows() -> None:
    db = create_mock_db_session()
    org_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    # 1. Non-contiguous stage order + optional marked mandatory + missing mandatory final approver + bad dates
    bad_stages = [
        ApprovalWorkflowStageCreateDTO(
            stage_order=2,
            stage_key="opt_stage",
            name="Bad Stage",
            stage_type=ApprovalStageType.OPTIONAL.value,
            is_mandatory=True,
            approval_rule=ApprovalStageRule.MANDATORY_FINAL.value,
            required_approvals_count=1,
            reviewer_targets=[],
            sla_hours=10,
            reminder_hours_before_due=12,
        )
    ]
    res = await validate_workflow_definition(
        db,
        organization_id=org_id,
        business_id=None,
        location_id=None,
        applicable_content_types=["SOCIAL_POST"],
        applicable_platforms=["linkedin"],
        effective_from=now,
        effective_to=now - timedelta(hours=1),
        rejection_behavior="STOP_WORKFLOW",
        revision_behavior="RESET_ALL_STAGES",
        stages=bad_stages,
        raise_on_error=False,
    )
    assert res.is_valid is False
    joined = " ".join(res.errors)
    assert "effective_to must be strictly after effective_from" in joined
    assert "Stage orders must be contiguous" in joined
    assert "cannot be stage_type='OPTIONAL' and is_mandatory=True" in joined
    assert "reminder_hours_before_due must be less than sla_hours" in joined
    assert "must specify at least one reviewer target" in joined
    assert "requires mandatory_final_approver_user_id" in joined

    # 2. Cross-tenant user target rejected with ValidationException when raise_on_error=True
    stranger_id = uuid.uuid4()
    db.execute = AsyncMock(side_effect=[create_mock_result(scalars=[])])  # active_members empty
    cross_tenant_stages = [
        ApprovalWorkflowStageCreateDTO(
            stage_order=1,
            stage_key="s1",
            name="Cross Tenant Reviewer",
            stage_type=ApprovalStageType.SINGLE.value,
            is_mandatory=True,
            approval_rule=ApprovalStageRule.ALL_REVIEWERS.value,
            required_approvals_count=1,
            reviewer_targets=[ReviewerTargetSpecDTO(target_type="USER", target_id=stranger_id)],
        )
    ]
    with pytest.raises(ValidationException, match="Invalid approval workflow configuration"):
        await validate_workflow_definition(
            db,
            organization_id=org_id,
            business_id=None,
            location_id=None,
            applicable_content_types=["*"],
            applicable_platforms=["*"],
            effective_from=None,
            effective_to=None,
            rejection_behavior="STOP_WORKFLOW",
            revision_behavior="RESET_ALL_STAGES",
            stages=cross_tenant_stages,
            raise_on_error=True,
        )


@pytest.mark.asyncio
async def test_workflow_resolution_precedence_and_effective_dates() -> None:
    org_id = uuid.uuid4()
    biz_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    wf_org_default = ApprovalWorkflow(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=None,
        location_id=None,
        name="Org Default",
        slug="org-default",
        applicable_content_types_json=["*"],
        applicable_platforms_json=["*"],
        is_active=True,
        is_default=True,
        priority=100,
    )
    wf_branch_specific = ApprovalWorkflow(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=biz_id,
        location_id=loc_id,
        name="Branch LinkedIn Gate",
        slug="branch-li",
        applicable_content_types_json=["SOCIAL_POST"],
        applicable_platforms_json=["linkedin"],
        is_active=True,
        is_default=False,
        priority=100,
        effective_from=now - timedelta(days=1),
        effective_to=now + timedelta(days=7),
        active_version_id=uuid.uuid4(),
    )
    wf_expired = ApprovalWorkflow(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=biz_id,
        location_id=loc_id,
        name="Expired Branch Rule",
        slug="expired-branch",
        applicable_content_types_json=["*"],
        applicable_platforms_json=["*"],
        is_active=True,
        is_default=True,
        priority=1,
        effective_from=now - timedelta(days=10),
        effective_to=now - timedelta(days=1),
    )
    ver_branch = ApprovalWorkflowVersion(
        id=wf_branch_specific.active_version_id,
        organization_id=org_id,
        workflow_id=wf_branch_specific.id,
        version_number=1,
        definition_snapshot_json={},
        is_published=True,
    )

    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[wf_org_default, wf_branch_specific, wf_expired]),
            create_mock_result(scalar=ver_branch),
        ]
    )
    picked = await select_applicable_workflow(
        db,
        organization_id=org_id,
        business_id=biz_id,
        location_id=loc_id,
        content_type="SOCIAL_POST",
        platforms=["linkedin"],
        at_time=now,
    )
    assert picked is not None
    assert picked[0].id == wf_branch_specific.id


def test_conditional_stage_and_stage_outcome_rules() -> None:
    st_cond = ApprovalWorkflowStage(
        stage_order=2,
        stage_key="legal_risk",
        name="Compliance Keyword Gate",
        stage_type=ApprovalStageType.CONDITIONAL.value,
        is_mandatory=True,
        approval_rule=ApprovalStageRule.ALL_REVIEWERS.value,
        condition_json=StageConditionSpecDTO(
            requires_keywords=["guarantee", "clinical"],
            platforms=["linkedin"],
        ).model_dump(),
    )
    assert (
        evaluate_stage_condition(
            st_cond,
            content_type="SOCIAL_POST",
            platforms=["linkedin"],
            body_text="Clinically backed offer with a guarantee!",
            title="New Launch",
            is_ai_generated=True,
            target_count=1,
            schedule_mode="SCHEDULED",
        )
        is True
    )
    assert (
        evaluate_stage_condition(
            st_cond,
            content_type="SOCIAL_POST",
            platforms=["facebook"],
            body_text="Simple morning greeting.",
            title="Morning Post",
            is_ai_generated=False,
            target_count=1,
            schedule_mode="SCHEDULED",
        )
        is False
    )

    # MIN_COUNT=2 vs Mandatory Final Reviewer vs Optional non-blocking
    st_min = ApprovalWorkflowStage(
        stage_order=1,
        stage_key="par",
        name="Parallel Review",
        stage_type=ApprovalStageType.PARALLEL.value,
        is_mandatory=True,
        approval_rule=ApprovalStageRule.MIN_COUNT.value,
        required_approvals_count=2,
    )
    t1 = ApprovalTask(stage_order=1, status=ApprovalTaskStatus.APPROVED.value)
    t2 = ApprovalTask(stage_order=1, status=ApprovalTaskStatus.PENDING.value)
    t3 = ApprovalTask(stage_order=1, status=ApprovalTaskStatus.APPROVED.value)
    assert evaluate_stage_outcome(st_min, [t1, t2]) == "PARTIALLY_APPROVED"
    assert evaluate_stage_outcome(st_min, [t1, t2, t3]) == "APPROVED"

    final_uid = uuid.uuid4()
    st_final = ApprovalWorkflowStage(
        stage_order=2,
        stage_key="final",
        name="Final Owner Sign-Off",
        stage_type=ApprovalStageType.SEQUENTIAL.value,
        is_mandatory=True,
        approval_rule=ApprovalStageRule.MANDATORY_FINAL.value,
        mandatory_final_approver_user_id=final_uid,
    )
    opt_rev = ApprovalTask(
        stage_order=2,
        assigned_user_id=uuid.uuid4(),
        is_mandatory_final=False,
        status=ApprovalTaskStatus.APPROVED.value,
    )
    mand_rev = ApprovalTask(
        stage_order=2,
        assigned_user_id=final_uid,
        is_mandatory_final=True,
        status=ApprovalTaskStatus.PENDING.value,
    )
    assert evaluate_stage_outcome(st_final, [opt_rev, mand_rev]) == "PARTIALLY_APPROVED"
    mand_rev.status = ApprovalTaskStatus.APPROVED.value
    assert evaluate_stage_outcome(st_final, [opt_rev, mand_rev]) == "APPROVED"

    st_opt = ApprovalWorkflowStage(
        stage_order=3,
        stage_key="fyi",
        name="Optional Executive Preview",
        stage_type=ApprovalStageType.OPTIONAL.value,
        is_mandatory=False,
        approval_rule=ApprovalStageRule.ANY_ONE.value,
    )
    assert evaluate_stage_outcome(st_opt, [t2]) == "OPTIONAL_NON_BLOCKING"
