"""
Authoritative 11-State Campaign Lifecycle State Machine & Launch Safety Gates.
Prevents invalid state skips, auto-activation on creation, and unapproved live dispatch.
"""

from __future__ import annotations

from app.core.exceptions import ValidationException
from app.modules.campaigns.models import CampaignStatus

ALLOWED_CAMPAIGN_TRANSITIONS: dict[str, set[str]] = {
    CampaignStatus.DRAFT.value: {
        CampaignStatus.PLANNED.value,
        CampaignStatus.PENDING_APPROVAL.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.ARCHIVED.value,
    },
    CampaignStatus.PLANNED.value: {
        CampaignStatus.DRAFT.value,
        CampaignStatus.PENDING_APPROVAL.value,
        CampaignStatus.APPROVED.value,
        CampaignStatus.SCHEDULED.value,
        CampaignStatus.ACTIVE.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.ARCHIVED.value,
    },
    CampaignStatus.PENDING_APPROVAL.value: {
        CampaignStatus.APPROVED.value,
        CampaignStatus.PLANNED.value,
        CampaignStatus.DRAFT.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.FAILED.value,
    },
    CampaignStatus.APPROVED.value: {
        CampaignStatus.SCHEDULED.value,
        CampaignStatus.ACTIVE.value,
        CampaignStatus.PLANNED.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.ARCHIVED.value,
    },
    CampaignStatus.SCHEDULED.value: {
        CampaignStatus.ACTIVE.value,
        CampaignStatus.PAUSED.value,
        CampaignStatus.PLANNED.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.FAILED.value,
    },
    CampaignStatus.ACTIVE.value: {
        CampaignStatus.PAUSED.value,
        CampaignStatus.COMPLETED.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.FAILED.value,
    },
    CampaignStatus.PAUSED.value: {
        CampaignStatus.ACTIVE.value,
        CampaignStatus.COMPLETED.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.ARCHIVED.value,
    },
    CampaignStatus.COMPLETED.value: {
        CampaignStatus.ARCHIVED.value,
    },
    CampaignStatus.CANCELLED.value: {
        CampaignStatus.ARCHIVED.value,
        CampaignStatus.DRAFT.value,
    },
    CampaignStatus.FAILED.value: {
        CampaignStatus.PLANNED.value,
        CampaignStatus.DRAFT.value,
        CampaignStatus.CANCELLED.value,
        CampaignStatus.ARCHIVED.value,
    },
    CampaignStatus.ARCHIVED.value: set(),
}


def validate_campaign_transition(
    *,
    current_status: str,
    target_status: str,
    approval_required: bool,
    approval_status: str,
    has_channels: bool = True,
) -> None:
    """Enforces legal state transitions and mandatory pre-launch approval/channel checks."""
    if current_status == target_status:
        return

    allowed = ALLOWED_CAMPAIGN_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise ValidationException(
            f"Illegal campaign state transition from '{current_status}' to '{target_status}'.",
            details={
                "code": "INVALID_CAMPAIGN_TRANSITION",
                "from_status": current_status,
                "to_status": target_status,
                "allowed_targets": sorted(allowed),
            },
        )

    launch_targets = {CampaignStatus.SCHEDULED.value, CampaignStatus.ACTIVE.value}
    if target_status in launch_targets:
        if not has_channels:
            raise ValidationException(
                "Attach at least one target channel before scheduling or launching this campaign.",
                details={"code": "CAMPAIGN_NO_CHANNELS"},
            )
        if approval_required and approval_status.upper() != "APPROVED":
            raise ValidationException(
                f"Campaign approval is required before transitioning to '{target_status}' "
                f"(current approval status: '{approval_status}').",
                details={"code": "CAMPAIGN_APPROVAL_REQUIRED"},
            )
