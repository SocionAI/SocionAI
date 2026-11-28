"""
Deterministic Publishing Lifecycle State Machine & Aggregate Status Computation.
Prevents invalid status jumps and ensures per-target outcomes roll up accurately without erasing partial wins.
"""

from __future__ import annotations

from app.core.exceptions import ValidationException
from app.modules.publishing.models import PublishingLifecycleStatus

DRAFT = PublishingLifecycleStatus.DRAFT.value
PENDING_APPROVAL = PublishingLifecycleStatus.PENDING_APPROVAL.value
REVISION_REQUESTED = PublishingLifecycleStatus.REVISION_REQUESTED.value
SCHEDULED = PublishingLifecycleStatus.SCHEDULED.value
QUEUED = PublishingLifecycleStatus.QUEUED.value
PROCESSING = PublishingLifecycleStatus.PROCESSING.value
UPLOADING = PublishingLifecycleStatus.UPLOADING.value
PUBLISHING = PublishingLifecycleStatus.PUBLISHING.value
PUBLISHED = PublishingLifecycleStatus.PUBLISHED.value
PARTIALLY_PUBLISHED = PublishingLifecycleStatus.PARTIALLY_PUBLISHED.value
FAILED = PublishingLifecycleStatus.FAILED.value
CANCELLED = PublishingLifecycleStatus.CANCELLED.value
PAUSED = PublishingLifecycleStatus.PAUSED.value
REQUIRES_ATTENTION = PublishingLifecycleStatus.REQUIRES_ATTENTION.value

TERMINAL_TARGET_STATUSES: frozenset[str] = frozenset({PUBLISHED, CANCELLED})
RETRYABLE_TARGET_STATUSES: frozenset[str] = frozenset({FAILED, REQUIRES_ATTENTION})

ALLOWED_TARGET_TRANSITIONS: dict[str, frozenset[str]] = {
    DRAFT: frozenset(
        {
            DRAFT,
            PENDING_APPROVAL,
            REVISION_REQUESTED,
            SCHEDULED,
            QUEUED,
            PROCESSING,
            CANCELLED,
            PAUSED,
            REQUIRES_ATTENTION,
        }
    ),
    PENDING_APPROVAL: frozenset(
        {PENDING_APPROVAL, REVISION_REQUESTED, DRAFT, SCHEDULED, CANCELLED, PAUSED}
    ),
    REVISION_REQUESTED: frozenset(
        {REVISION_REQUESTED, PENDING_APPROVAL, DRAFT, SCHEDULED, CANCELLED}
    ),
    SCHEDULED: frozenset(
        {
            SCHEDULED,
            PENDING_APPROVAL,
            REVISION_REQUESTED,
            DRAFT,
            QUEUED,
            PROCESSING,
            PUBLISHED,
            CANCELLED,
            PAUSED,
            REQUIRES_ATTENTION,
        }
    ),
    QUEUED: frozenset(
        {
            QUEUED,
            PENDING_APPROVAL,
            PROCESSING,
            UPLOADING,
            PUBLISHING,
            SCHEDULED,
            PUBLISHED,
            CANCELLED,
            PAUSED,
            FAILED,
            REQUIRES_ATTENTION,
        }
    ),
    PROCESSING: frozenset(
        {
            PROCESSING,
            UPLOADING,
            PUBLISHING,
            PUBLISHED,
            FAILED,
            CANCELLED,
            PAUSED,
            REQUIRES_ATTENTION,
            SCHEDULED,
        }
    ),
    UPLOADING: frozenset({UPLOADING, PUBLISHING, PUBLISHED, FAILED, REQUIRES_ATTENTION}),
    PUBLISHING: frozenset(
        {PUBLISHING, UPLOADING, PUBLISHED, FAILED, REQUIRES_ATTENTION, SCHEDULED}
    ),
    FAILED: frozenset(
        {FAILED, SCHEDULED, QUEUED, PROCESSING, PUBLISHED, CANCELLED, PAUSED, REQUIRES_ATTENTION}
    ),
    REQUIRES_ATTENTION: frozenset(
        {REQUIRES_ATTENTION, SCHEDULED, QUEUED, PROCESSING, PUBLISHED, CANCELLED, PAUSED, FAILED}
    ),
    PAUSED: frozenset({PAUSED, SCHEDULED, QUEUED, PROCESSING, CANCELLED, DRAFT}),
    CANCELLED: frozenset({CANCELLED}),
    PUBLISHED: frozenset({PUBLISHED}),
}


def validate_target_transition(current_status: str, next_status: str) -> str:
    """Validates a target lifecycle transition and raises HTTP 422 if illegal."""
    cur = (current_status or DRAFT).upper().strip()
    nxt = next_status.upper().strip()
    allowed = ALLOWED_TARGET_TRANSITIONS.get(cur)
    if allowed is None or nxt not in allowed:
        raise ValidationException(
            f"Invalid publishing target state transition from '{cur}' to '{nxt}'.",
            details={"current_status": cur, "requested_status": nxt},
        )
    return nxt


def compute_aggregate_schedule_status(target_statuses: list[str]) -> str:
    """Computes parent ContentSchedule aggregate status preserving independent partial successes."""
    if not target_statuses:
        return DRAFT
    normalized = [s.upper().strip() for s in target_statuses]
    total = len(normalized)
    published_count = sum(1 for s in normalized if s == PUBLISHED)
    cancelled_count = sum(1 for s in normalized if s == CANCELLED)
    failed_count = sum(1 for s in normalized if s == FAILED)

    if published_count == total:
        return PUBLISHED
    if 0 < published_count < total:
        return PARTIALLY_PUBLISHED
    if cancelled_count == total:
        return CANCELLED
    if failed_count == total:
        return FAILED
    if any(s == REQUIRES_ATTENTION for s in normalized):
        return REQUIRES_ATTENTION
    if any(s == UPLOADING for s in normalized):
        return UPLOADING
    if any(s == PUBLISHING for s in normalized):
        return PUBLISHING
    if any(s == PROCESSING for s in normalized):
        return PROCESSING
    if any(s == QUEUED for s in normalized):
        return QUEUED
    if any(s == REVISION_REQUESTED for s in normalized):
        return REVISION_REQUESTED
    if any(s == PENDING_APPROVAL for s in normalized):
        return PENDING_APPROVAL
    if any(s == SCHEDULED for s in normalized):
        return SCHEDULED
    if any(s == PAUSED for s in normalized):
        return PAUSED
    return DRAFT
