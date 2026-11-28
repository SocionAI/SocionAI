"""
Strict Approval Workflow State Machine & Valid Status Transitions.
"""

from __future__ import annotations

from app.core.exceptions import ConflictException
from app.modules.approvals.models import ApprovalLifecycleStatus, ApprovalTaskStatus

_S = ApprovalLifecycleStatus

VALID_APPROVAL_TRANSITIONS: dict[str, set[str]] = {
    _S.DRAFT.value: {
        _S.SUBMITTED_FOR_REVIEW.value,
        _S.PENDING_APPROVAL.value,
        _S.CANCELLED.value,
    },
    _S.SUBMITTED_FOR_REVIEW.value: {
        _S.PENDING_APPROVAL.value,
        _S.IN_REVIEW.value,
        _S.PARTIALLY_APPROVED.value,
        _S.APPROVED.value,
        _S.REJECTED.value,
        _S.REVISION_REQUESTED.value,
        _S.WITHDRAWN.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.PENDING_APPROVAL.value: {
        _S.IN_REVIEW.value,
        _S.PARTIALLY_APPROVED.value,
        _S.APPROVED.value,
        _S.REJECTED.value,
        _S.REVISION_REQUESTED.value,
        _S.WITHDRAWN.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.IN_REVIEW.value: {
        _S.PENDING_APPROVAL.value,
        _S.PARTIALLY_APPROVED.value,
        _S.APPROVED.value,
        _S.REJECTED.value,
        _S.REVISION_REQUESTED.value,
        _S.WITHDRAWN.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.PARTIALLY_APPROVED.value: {
        _S.PENDING_APPROVAL.value,
        _S.IN_REVIEW.value,
        _S.APPROVED.value,
        _S.REJECTED.value,
        _S.REVISION_REQUESTED.value,
        _S.WITHDRAWN.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.REVISION_REQUESTED.value: {
        _S.RESUBMITTED.value,
        _S.SUBMITTED_FOR_REVIEW.value,
        _S.PENDING_APPROVAL.value,
        _S.WITHDRAWN.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.RESUBMITTED.value: {
        _S.PENDING_APPROVAL.value,
        _S.IN_REVIEW.value,
        _S.PARTIALLY_APPROVED.value,
        _S.APPROVED.value,
        _S.REJECTED.value,
        _S.REVISION_REQUESTED.value,
        _S.WITHDRAWN.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.APPROVED.value: {
        _S.REVISION_REQUESTED.value,
        _S.CANCELLED.value,
        _S.EXPIRED.value,
    },
    _S.REJECTED.value: set(),
    _S.WITHDRAWN.value: set(),
    _S.CANCELLED.value: set(),
    _S.EXPIRED.value: set(),
}

ACTIVE_INSTANCE_STATUSES: set[str] = {
    _S.SUBMITTED_FOR_REVIEW.value,
    _S.PENDING_APPROVAL.value,
    _S.IN_REVIEW.value,
    _S.PARTIALLY_APPROVED.value,
    _S.REVISION_REQUESTED.value,
    _S.RESUBMITTED.value,
}

TERMINAL_INSTANCE_STATUSES: set[str] = {
    _S.REJECTED.value,
    _S.WITHDRAWN.value,
    _S.CANCELLED.value,
    _S.EXPIRED.value,
}

ACTIONABLE_TASK_STATUSES: set[str] = {
    ApprovalTaskStatus.PENDING.value,
    ApprovalTaskStatus.IN_REVIEW.value,
}


def assert_valid_approval_transition(current_status: str, next_status: str) -> None:
    """Enforces strict approval lifecycle transitions."""
    if current_status == next_status:
        return
    allowed = VALID_APPROVAL_TRANSITIONS.get(current_status, set())
    if next_status not in allowed:
        raise ConflictException(
            f"Invalid approval status transition from '{current_status}' to '{next_status}'.",
            details={
                "current_status": current_status,
                "next_status": next_status,
                "allowed_transitions": sorted(allowed),
            },
        )
