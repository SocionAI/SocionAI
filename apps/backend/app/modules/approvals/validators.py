"""
Strict Workflow Configuration Validator Preventing Contradictory or Unsafe Approval Definitions.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import BUSINESS_ROLE_PERMISSIONS, ROLE_PERMISSIONS
from app.core.exceptions import ValidationException
from app.modules.approvals.models import (
    ApprovalStageRule,
    ApprovalStageType,
    RejectionBehavior,
    ReviewerTargetType,
    RevisionBehavior,
)
from app.modules.approvals.schemas import (
    ApprovalWorkflowStageCreateDTO,
    WorkflowValidationResultDTO,
)
from app.modules.business.models import Business, BusinessLocation
from app.modules.tenancy.models import MembershipStatus, OrganizationMembership, Team

VALID_STAGE_TYPES = {e.value for e in ApprovalStageType}
VALID_STAGE_RULES = {e.value for e in ApprovalStageRule}
VALID_TARGET_TYPES = {e.value for e in ReviewerTargetType}
VALID_REJECTION_BEHAVIORS = {e.value for e in RejectionBehavior}
VALID_REVISION_BEHAVIORS = {e.value for e in RevisionBehavior}


async def validate_workflow_definition(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    applicable_content_types: list[str],
    applicable_platforms: list[str],
    effective_from: datetime | None,
    effective_to: datetime | None,
    rejection_behavior: str,
    revision_behavior: str,
    stages: list[ApprovalWorkflowStageCreateDTO],
    raise_on_error: bool = True,
) -> WorkflowValidationResultDTO:
    """Validates structural, tenant, role, and rule consistency of a workflow graph."""
    errors: list[str] = []
    warnings: list[str] = []

    if effective_from and effective_to and effective_to <= effective_from:
        errors.append("effective_to must be strictly after effective_from.")

    if not applicable_content_types:
        errors.append("applicable_content_types must include at least one entry (or '*').")
    if not applicable_platforms:
        errors.append("applicable_platforms must include at least one entry (or '*').")

    if rejection_behavior not in VALID_REJECTION_BEHAVIORS:
        errors.append(
            f"Unsupported rejection_behavior '{rejection_behavior}'. Valid: {sorted(VALID_REJECTION_BEHAVIORS)}."
        )
    if revision_behavior not in VALID_REVISION_BEHAVIORS:
        errors.append(
            f"Unsupported revision_behavior '{revision_behavior}'. Valid: {sorted(VALID_REVISION_BEHAVIORS)}."
        )

    if location_id is not None and business_id is None:
        errors.append("location_id requires business_id to be specified.")

    if business_id is not None:
        biz = (
            await db.execute(
                select(Business).where(
                    Business.id == business_id,
                    Business.organization_id == organization_id,
                    Business.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if not biz:
            errors.append(
                f"Business {business_id} does not belong to organization {organization_id}."
            )
        elif location_id is not None:
            loc = (
                await db.execute(
                    select(BusinessLocation).where(
                        BusinessLocation.id == location_id,
                        BusinessLocation.business_id == business_id,
                        BusinessLocation.organization_id == organization_id,
                        BusinessLocation.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
            if not loc:
                errors.append(f"Location {location_id} does not belong to business {business_id}.")

    if not stages:
        errors.append("Workflow must define at least one approval stage.")
    else:
        ordered = sorted(stages, key=lambda s: s.stage_order)
        expected_orders = list(range(1, len(ordered) + 1))
        actual_orders = [s.stage_order for s in ordered]
        if actual_orders != expected_orders:
            errors.append(
                f"Stage orders must be contiguous starting at 1 (got {actual_orders}, expected {expected_orders})."
            )

        seen_keys: set[str] = set()
        referenced_user_ids: set[uuid.UUID] = set()
        referenced_team_ids: set[uuid.UUID] = set()
        has_any_mandatory = False

        for st in ordered:
            if st.stage_key in seen_keys:
                errors.append(f"Duplicate stage_key '{st.stage_key}'.")
            seen_keys.add(st.stage_key)

            if st.stage_type not in VALID_STAGE_TYPES:
                errors.append(f"Stage '{st.name}' has invalid stage_type '{st.stage_type}'.")
            if st.approval_rule not in VALID_STAGE_RULES:
                errors.append(f"Stage '{st.name}' has invalid approval_rule '{st.approval_rule}'.")
            if st.stage_type == ApprovalStageType.OPTIONAL.value and st.is_mandatory:
                errors.append(
                    f"Stage '{st.name}' cannot be stage_type='OPTIONAL' and is_mandatory=True simultaneously."
                )
            if st.is_mandatory:
                has_any_mandatory = True

            if (
                st.sla_hours is not None
                and st.reminder_hours_before_due is not None
                and st.reminder_hours_before_due >= st.sla_hours
            ):
                errors.append(
                    f"Stage '{st.name}' reminder_hours_before_due must be less than sla_hours."
                )

            if not st.reviewer_targets:
                errors.append(f"Stage '{st.name}' must specify at least one reviewer target.")

            has_mandatory_final_target = st.mandatory_final_approver_user_id is not None
            if st.mandatory_final_approver_user_id is not None:
                referenced_user_ids.add(st.mandatory_final_approver_user_id)

            fixed_user_count = 0
            has_dynamic_pool = False
            for tgt in st.reviewer_targets:
                if tgt.target_type not in VALID_TARGET_TYPES:
                    errors.append(
                        f"Stage '{st.name}' has unsupported reviewer target_type '{tgt.target_type}'."
                    )
                if tgt.target_type == ReviewerTargetType.USER.value:
                    if not tgt.target_id:
                        errors.append(f"Stage '{st.name}' USER reviewer target requires target_id.")
                    else:
                        referenced_user_ids.add(tgt.target_id)
                        fixed_user_count += 1
                        if tgt.is_mandatory_final:
                            has_mandatory_final_target = True
                elif tgt.target_type == ReviewerTargetType.TEAM.value:
                    has_dynamic_pool = True
                    if not tgt.target_id:
                        errors.append(f"Stage '{st.name}' TEAM reviewer target requires target_id.")
                    else:
                        referenced_team_ids.add(tgt.target_id)
                elif tgt.target_type == ReviewerTargetType.ROLE.value:
                    has_dynamic_pool = True
                    role_val = (tgt.role or "").strip().upper()
                    if not role_val or (
                        role_val not in ROLE_PERMISSIONS
                        and role_val not in BUSINESS_ROLE_PERMISSIONS
                    ):
                        errors.append(
                            f"Stage '{st.name}' ROLE target specifies unknown role '{tgt.role}'."
                        )
                else:
                    has_dynamic_pool = True

            if (
                st.approval_rule
                in {
                    ApprovalStageRule.SPECIFIC_REVIEWER.value,
                    ApprovalStageRule.MANDATORY_FINAL.value,
                }
                and not has_mandatory_final_target
            ):
                errors.append(
                    f"Stage '{st.name}' with rule '{st.approval_rule}' requires mandatory_final_approver_user_id or a USER target marked is_mandatory_final=True."
                )

            if (
                st.approval_rule == ApprovalStageRule.MIN_COUNT.value
                and not has_dynamic_pool
                and st.required_approvals_count > fixed_user_count
            ):
                errors.append(
                    f"Stage '{st.name}' requires {st.required_approvals_count} approvals, but only {fixed_user_count} reviewer(s) are assigned."
                )

            if st.stage_type == ApprovalStageType.CONDITIONAL.value and not any(
                [
                    st.condition.platforms,
                    st.condition.content_types,
                    st.condition.ai_generated_only is not None,
                    st.condition.requires_keywords,
                    st.condition.min_targets is not None,
                    st.condition.schedule_mode,
                ]
            ):
                errors.append(
                    f"Conditional stage '{st.name}' must define at least one condition predicate."
                )

        if not has_any_mandatory:
            warnings.append(
                "No mandatory stage is defined; content matching this workflow will only have optional review."
            )

        if referenced_user_ids:
            active_members = set(
                (
                    await db.execute(
                        select(OrganizationMembership.user_id).where(
                            OrganizationMembership.organization_id == organization_id,
                            OrganizationMembership.user_id.in_(list(referenced_user_ids)),
                            OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                        )
                    )
                )
                .scalars()
                .all()
            )
            missing_users = referenced_user_ids - active_members
            if missing_users:
                errors.append(
                    "One or more configured reviewer user IDs are not active members of this organization: "
                    + ", ".join(str(uid) for uid in sorted(missing_users))
                )

        if referenced_team_ids:
            org_teams = set(
                (
                    await db.execute(
                        select(Team.id).where(
                            Team.organization_id == organization_id,
                            Team.id.in_(list(referenced_team_ids)),
                        )
                    )
                )
                .scalars()
                .all()
            )
            missing_teams = referenced_team_ids - org_teams
            if missing_teams:
                errors.append(
                    "One or more configured team IDs do not belong to this organization: "
                    + ", ".join(str(tid) for tid in sorted(missing_teams))
                )

    result = WorkflowValidationResultDTO(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )
    if raise_on_error and not result.is_valid:
        raise ValidationException(
            "Invalid approval workflow configuration.",
            details={"errors": errors, "warnings": warnings},
        )
    return result
