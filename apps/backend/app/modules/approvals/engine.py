"""
Approval Workflow Engine: Workflow Resolution, Condition Evaluation, Reviewer Pool Resolution,
and Sequential / Parallel / Optional Stage Progression Logic.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import BUSINESS_ROLE_PERMISSIONS, ROLE_PERMISSIONS
from app.modules.approvals.models import (
    ApprovalStageRule,
    ApprovalStageType,
    ApprovalTask,
    ApprovalTaskStatus,
    ApprovalWorkflow,
    ApprovalWorkflowStage,
    ApprovalWorkflowVersion,
    ReviewerTargetType,
)
from app.modules.business.models import BusinessMemberAssignment
from app.modules.tenancy.models import (
    AgencyClientRelationship,
    AgencyEmployeeAssignment,
    MembershipStatus,
    OrganizationMembership,
    Team,
    TeamMembership,
)


def _normalize_list(items: list[str] | None) -> list[str]:
    return [str(x).strip().lower() for x in (items or []) if str(x).strip()]


def _matches_wildcard_or_item(configured: list[str], target: str) -> bool:
    norm_cfg = _normalize_list(configured)
    if not norm_cfg or "*" in norm_cfg or "all" in norm_cfg:
        return True
    return target.strip().lower() in norm_cfg


def _matches_platforms(configured: list[str], platforms: list[str]) -> bool:
    norm_cfg = _normalize_list(configured)
    if not norm_cfg or "*" in norm_cfg or "all" in norm_cfg:
        return True
    norm_platforms = _normalize_list(platforms)
    if not norm_platforms:
        return True
    return any(p in norm_cfg for p in norm_platforms)


def _platform_specificity_score(configured: list[str], platforms: list[str]) -> int:
    norm_cfg = _normalize_list(configured)
    if "*" in norm_cfg or not norm_cfg:
        return 0
    return 10 if _matches_platforms(configured, platforms) else -1000


def _content_type_specificity_score(configured: list[str], content_type: str) -> int:
    norm_cfg = _normalize_list(configured)
    if "*" in norm_cfg or not norm_cfg:
        return 0
    return 10 if content_type.strip().lower() in norm_cfg else -1000


async def select_applicable_workflow(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None = None,
    content_type: str = "SOCIAL_POST",
    platforms: list[str] | None = None,
    workflow_id: uuid.UUID | None = None,
    at_time: datetime | None = None,
) -> tuple[ApprovalWorkflow, ApprovalWorkflowVersion] | None:
    """
    Deterministically selects the highest-precedence active workflow matching
    organization/business/branch scope, content type, platforms, and effective dates.
    """
    now = at_time or datetime.now(timezone.utc)
    stmt = select(ApprovalWorkflow).where(
        ApprovalWorkflow.organization_id == organization_id,
        ApprovalWorkflow.is_deleted.is_(False),
        ApprovalWorkflow.is_active.is_(True),
    )
    if workflow_id is not None:
        stmt = stmt.where(ApprovalWorkflow.id == workflow_id)

    candidates = list((await db.execute(stmt)).scalars().all())
    scored: list[tuple[tuple[int, int, int, int, int], ApprovalWorkflow]] = []

    for wf in candidates:
        if wf.effective_from and now < wf.effective_from:
            continue
        if wf.effective_to and now > wf.effective_to:
            continue

        # Scope match check
        if wf.business_id is not None and business_id != wf.business_id:
            continue
        if wf.location_id is not None and location_id != wf.location_id:
            continue

        if not _matches_wildcard_or_item(wf.applicable_content_types_json, content_type):
            continue
        if not _matches_platforms(wf.applicable_platforms_json, platforms or []):
            continue

        loc_score = 100 if (wf.location_id is not None and wf.location_id == location_id) else 0
        biz_score = 50 if (wf.business_id is not None and wf.business_id == business_id) else 0
        ct_score = _content_type_specificity_score(wf.applicable_content_types_json, content_type)
        plat_score = _platform_specificity_score(wf.applicable_platforms_json, platforms or [])
        default_score = 5 if wf.is_default else 0
        # Higher tuple wins; priority breaks ties with smaller priority value preferred
        rank = (loc_score + biz_score, ct_score + plat_score, default_score, -wf.priority, 1)
        scored.append((rank, wf))

    if not scored:
        return None

    scored.sort(key=lambda item: item[0], reverse=True)
    best_wf = scored[0][1]

    ver_stmt = select(ApprovalWorkflowVersion).where(
        ApprovalWorkflowVersion.workflow_id == best_wf.id
    )
    if best_wf.active_version_id:
        ver_stmt = ver_stmt.where(ApprovalWorkflowVersion.id == best_wf.active_version_id)
    else:
        ver_stmt = ver_stmt.order_by(ApprovalWorkflowVersion.version_number.desc()).limit(1)
    ver = (await db.execute(ver_stmt)).scalar_one_or_none()
    if ver is None:
        return None
    return best_wf, ver


def evaluate_stage_condition(
    stage: ApprovalWorkflowStage,
    *,
    content_type: str,
    platforms: list[str],
    body_text: str,
    title: str,
    is_ai_generated: bool,
    target_count: int,
    schedule_mode: str,
) -> bool:
    """Evaluates whether a CONDITIONAL stage applies to the submitted content payload."""
    if stage.stage_type != ApprovalStageType.CONDITIONAL.value:
        return True

    cond: dict[str, Any] = stage.condition_json or {}
    req_platforms = _normalize_list(cond.get("platforms"))
    if req_platforms and "*" not in req_platforms:
        norm_p = _normalize_list(platforms)
        if not any(p in req_platforms for p in norm_p):
            return False

    req_types = _normalize_list(cond.get("content_types"))
    if req_types and "*" not in req_types and content_type.strip().lower() not in req_types:
        return False

    if cond.get("ai_generated_only") is True and not is_ai_generated:
        return False

    req_keywords = [
        str(k).strip().lower() for k in cond.get("requires_keywords", []) if str(k).strip()
    ]
    if req_keywords:
        haystack = f"{title}\n{body_text}".lower()
        if not any(kw in haystack for kw in req_keywords):
            return False

    min_targets = cond.get("min_targets")
    if min_targets is not None and target_count < int(min_targets):
        return False

    req_mode = cond.get("schedule_mode")
    if req_mode and str(req_mode).upper() != schedule_mode.upper():
        return False

    return True


@dataclass
class ResolvedReviewerAssignment:
    assignment_type: str
    assigned_user_id: uuid.UUID | None
    assigned_role: str | None
    assigned_team_id: uuid.UUID | None
    is_optional: bool
    is_mandatory_final: bool


async def _user_allowed_for_business(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    business_id: uuid.UUID,
) -> bool:
    """Verifies that an agency employee isn't blocked from accessing a target client business."""
    rel_rows = (
        (
            await db.execute(
                select(AgencyClientRelationship)
                .join(
                    AgencyEmployeeAssignment,
                    AgencyEmployeeAssignment.relationship_id == AgencyClientRelationship.id,
                )
                .where(
                    AgencyEmployeeAssignment.agency_user_id == user_id,
                    AgencyClientRelationship.client_org_id == organization_id,
                    AgencyClientRelationship.status == "ACTIVE",
                )
            )
        )
        .scalars()
        .all()
    )
    if not rel_rows:
        return True
    # Direct active organization membership always grants org access
    mem = (
        await db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == MembershipStatus.ACTIVE.value,
            )
        )
    ).scalar_one_or_none()
    if mem is not None:
        return True
    for rel in rel_rows:
        restricted = rel.restricted_business_ids or []
        if not restricted or str(business_id) in [str(x) for x in restricted]:
            return True
    return False


async def resolve_stage_reviewers(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID,
    location_id: uuid.UUID | None,
    stage: ApprovalWorkflowStage,
) -> list[ResolvedReviewerAssignment]:
    """
    Resolves reviewer specifications (Users, Roles, Teams, Business Managers, Branch Managers)
    into actionable assignments backed strictly by existing Org/Business RBAC & Team tables.
    """
    assignments: list[ResolvedReviewerAssignment] = []
    seen_users: set[uuid.UUID] = set()
    seen_roles: set[str] = set()
    seen_teams: set[uuid.UUID] = set()

    targets = list(stage.reviewer_targets_json or [])
    if stage.mandatory_final_approver_user_id is not None:
        already_listed = any(
            str(t.get("target_id")) == str(stage.mandatory_final_approver_user_id)
            and t.get("target_type") == ReviewerTargetType.USER.value
            for t in targets
        )
        if not already_listed:
            targets.append(
                {
                    "target_type": ReviewerTargetType.USER.value,
                    "target_id": str(stage.mandatory_final_approver_user_id),
                    "is_optional": False,
                    "is_mandatory_final": True,
                }
            )

    for raw in targets:
        ttype = str(raw.get("target_type", "USER")).upper()
        is_opt = bool(raw.get("is_optional", stage.stage_type == ApprovalStageType.OPTIONAL.value))
        is_mand_final = bool(raw.get("is_mandatory_final", False))

        if ttype == ReviewerTargetType.USER.value and raw.get("target_id"):
            uid = uuid.UUID(str(raw["target_id"]))
            if uid not in seen_users and await _user_allowed_for_business(
                db, organization_id=organization_id, user_id=uid, business_id=business_id
            ):
                seen_users.add(uid)
                assignments.append(
                    ResolvedReviewerAssignment(
                        assignment_type=ReviewerTargetType.USER.value,
                        assigned_user_id=uid,
                        assigned_role=None,
                        assigned_team_id=None,
                        is_optional=is_opt,
                        is_mandatory_final=is_mand_final
                        or uid == stage.mandatory_final_approver_user_id,
                    )
                )

        elif ttype == ReviewerTargetType.TEAM.value and raw.get("target_id"):
            tid = uuid.UUID(str(raw["target_id"]))
            if tid not in seen_teams:
                seen_teams.add(tid)
                team_user_ids = list(
                    (
                        await db.execute(
                            select(TeamMembership.user_id)
                            .join(Team, TeamMembership.team_id == Team.id)
                            .where(
                                Team.organization_id == organization_id,
                                TeamMembership.team_id == tid,
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                # Always preserve team reference; if rule requires ALL/MIN_COUNT across concrete users, expand members when present
                if team_user_ids and stage.approval_rule in {
                    ApprovalStageRule.ALL_REVIEWERS.value,
                    ApprovalStageRule.MIN_COUNT.value,
                }:
                    for uid in team_user_ids:
                        if uid not in seen_users:
                            seen_users.add(uid)
                            assignments.append(
                                ResolvedReviewerAssignment(
                                    assignment_type=ReviewerTargetType.TEAM.value,
                                    assigned_user_id=uid,
                                    assigned_role=None,
                                    assigned_team_id=tid,
                                    is_optional=is_opt,
                                    is_mandatory_final=False,
                                )
                            )
                else:
                    assignments.append(
                        ResolvedReviewerAssignment(
                            assignment_type=ReviewerTargetType.TEAM.value,
                            assigned_user_id=None,
                            assigned_role=None,
                            assigned_team_id=tid,
                            is_optional=is_opt,
                            is_mandatory_final=False,
                        )
                    )

        elif ttype == ReviewerTargetType.ROLE.value and raw.get("role"):
            role_key = str(raw["role"]).strip().upper()
            if role_key not in seen_roles:
                seen_roles.add(role_key)
                if role_key in ROLE_PERMISSIONS and stage.approval_rule in {
                    ApprovalStageRule.ALL_REVIEWERS.value,
                    ApprovalStageRule.MIN_COUNT.value,
                }:
                    role_users = list(
                        (
                            await db.execute(
                                select(OrganizationMembership.user_id).where(
                                    OrganizationMembership.organization_id == organization_id,
                                    OrganizationMembership.role == role_key,
                                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                                )
                            )
                        )
                        .scalars()
                        .all()
                    )
                    for uid in role_users:
                        if uid not in seen_users:
                            seen_users.add(uid)
                            assignments.append(
                                ResolvedReviewerAssignment(
                                    assignment_type=ReviewerTargetType.ROLE.value,
                                    assigned_user_id=uid,
                                    assigned_role=role_key,
                                    assigned_team_id=None,
                                    is_optional=is_opt,
                                    is_mandatory_final=False,
                                )
                            )
                    if not role_users:
                        assignments.append(
                            ResolvedReviewerAssignment(
                                assignment_type=ReviewerTargetType.ROLE.value,
                                assigned_user_id=None,
                                assigned_role=role_key,
                                assigned_team_id=None,
                                is_optional=is_opt,
                                is_mandatory_final=False,
                            )
                        )
                else:
                    assignments.append(
                        ResolvedReviewerAssignment(
                            assignment_type=ReviewerTargetType.ROLE.value,
                            assigned_user_id=None,
                            assigned_role=role_key,
                            assigned_team_id=None,
                            is_optional=is_opt,
                            is_mandatory_final=False,
                        )
                    )

        elif ttype in {
            ReviewerTargetType.BUSINESS_MANAGER.value,
            ReviewerTargetType.BRANCH_MANAGER.value,
        }:
            stmt = select(BusinessMemberAssignment.user_id).where(
                BusinessMemberAssignment.business_id == business_id,
                BusinessMemberAssignment.is_active.is_(True),
            )
            if ttype == ReviewerTargetType.BUSINESS_MANAGER.value:
                stmt = stmt.where(
                    BusinessMemberAssignment.role.in_(
                        ["BUSINESS_OWNER", "BUSINESS_ADMIN", "BUSINESS_MANAGER"]
                    ),
                    BusinessMemberAssignment.location_id.is_(None),
                )
            else:
                if location_id is not None:
                    stmt = stmt.where(
                        (BusinessMemberAssignment.location_id == location_id)
                        | (BusinessMemberAssignment.location_id.is_(None))
                    )
                stmt = stmt.where(
                    BusinessMemberAssignment.role.in_(
                        ["BRANCH_MANAGER", "BUSINESS_MANAGER", "BUSINESS_ADMIN", "BUSINESS_OWNER"]
                    )
                )
            mgr_users = list((await db.execute(stmt)).scalars().all())
            if mgr_users and stage.approval_rule in {
                ApprovalStageRule.ALL_REVIEWERS.value,
                ApprovalStageRule.MIN_COUNT.value,
            }:
                for uid in mgr_users:
                    if uid not in seen_users:
                        seen_users.add(uid)
                        assignments.append(
                            ResolvedReviewerAssignment(
                                assignment_type=ttype,
                                assigned_user_id=uid,
                                assigned_role=ttype,
                                assigned_team_id=None,
                                is_optional=is_opt,
                                is_mandatory_final=False,
                            )
                        )
            else:
                assignments.append(
                    ResolvedReviewerAssignment(
                        assignment_type=ttype,
                        assigned_user_id=None,
                        assigned_role=ttype,
                        assigned_team_id=None,
                        is_optional=is_opt,
                        is_mandatory_final=False,
                    )
                )

    return assignments


def evaluate_stage_outcome(
    stage: ApprovalWorkflowStage,
    stage_tasks: list[ApprovalTask],
) -> str:
    """
    Evaluates current completion outcome of a stage's tasks:
    returns 'APPROVED', 'REJECTED', 'REVISION_REQUESTED', 'PARTIALLY_APPROVED', or 'PENDING'.
    """
    active_tasks = [
        t
        for t in stage_tasks
        if t.status
        not in {
            ApprovalTaskStatus.REASSIGNED.value,
            ApprovalTaskStatus.CANCELLED.value,
            ApprovalTaskStatus.SKIPPED.value,
        }
    ]
    if not active_tasks:
        return "APPROVED" if not stage.is_mandatory else "PENDING"

    if any(t.status == ApprovalTaskStatus.REJECTED.value for t in active_tasks):
        return "REJECTED"
    if any(t.status == ApprovalTaskStatus.REVISION_REQUESTED.value for t in active_tasks):
        return "REVISION_REQUESTED"

    approved_tasks = [t for t in active_tasks if t.status == ApprovalTaskStatus.APPROVED.value]
    approved_count = len(approved_tasks)

    # Non-mandatory OPTIONAL stages never stall publishing once entered unless rejected/revision-requested
    if not stage.is_mandatory or stage.stage_type == ApprovalStageType.OPTIONAL.value:
        return "APPROVED" if approved_count > 0 else "OPTIONAL_NON_BLOCKING"

    rule = stage.approval_rule
    if rule in {ApprovalStageRule.SPECIFIC_REVIEWER.value, ApprovalStageRule.MANDATORY_FINAL.value}:
        mand_user_id = stage.mandatory_final_approver_user_id
        mand_tasks = [
            t
            for t in active_tasks
            if t.is_mandatory_final
            or (mand_user_id is not None and t.assigned_user_id == mand_user_id)
        ]
        if mand_tasks and all(t.status == ApprovalTaskStatus.APPROVED.value for t in mand_tasks):
            return "APPROVED"
        return "PARTIALLY_APPROVED" if approved_count > 0 else "PENDING"

    if rule == ApprovalStageRule.ANY_ONE.value:
        if approved_count >= 1:
            return "APPROVED"
        return "PENDING"

    if rule == ApprovalStageRule.MIN_COUNT.value:
        needed = max(1, stage.required_approvals_count)
        if approved_count >= needed:
            return "APPROVED"
        return "PARTIALLY_APPROVED" if approved_count > 0 else "PENDING"

    # Default: ALL_REVIEWERS (only non-optional reviewers count as required)
    mandatory_tasks = [t for t in active_tasks if not t.is_optional_reviewer]
    target_pool = mandatory_tasks if mandatory_tasks else active_tasks
    if target_pool and all(t.status == ApprovalTaskStatus.APPROVED.value for t in target_pool):
        return "APPROVED"
    return "PARTIALLY_APPROVED" if approved_count > 0 else "PENDING"


def role_or_business_role_exists(role_name: str) -> bool:
    return role_name in ROLE_PERMISSIONS or role_name in BUSINESS_ROLE_PERMISSIONS
