"""
Authoritative Server-Side Publishing Gatekeeper & Canonical Content Snapshot Hashing.
Guarantees zero publish bypass across immediate publishing, scheduling, retries, calendar actions,
background Celery workers, and legacy native channel publishing services.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException
from app.modules.approvals.engine import select_applicable_workflow
from app.modules.approvals.models import (
    ApprovalAuditLog,
    ApprovalInstance,
    ApprovalLifecycleStatus,
)


def compute_content_snapshot_hash(
    *,
    title: str,
    base_body: str,
    link_url: str | None = None,
    hashtags: list[str] | None = None,
    media_asset_ids: list[str] | None = None,
    targets_payload: list[dict[str, Any]] | None = None,
    ai_content_version_number: int | None = None,
) -> str:
    """Computes a deterministic SHA-256 digest representing exact publishable content."""
    canonical = {
        "title": (title or "").strip(),
        "base_body": (base_body or "").strip(),
        "link_url": (link_url or "").strip() or None,
        "hashtags": sorted(
            str(h).lstrip("#").strip().lower() for h in (hashtags or []) if str(h).strip()
        ),
        "media_asset_ids": [str(m) for m in (media_asset_ids or [])],
        "targets": sorted(
            [
                {
                    "provider_key": str(t.get("provider_key", "")),
                    "external_account_ref_id": str(t.get("external_account_ref_id", "")),
                    "platform_variant_payload": t.get("platform_variant_payload", {}),
                    "media_asset_ids": [str(x) for x in t.get("media_asset_ids", [])],
                }
                for t in (targets_payload or [])
            ],
            key=lambda x: (x["provider_key"], x["external_account_ref_id"]),
        ),
        "ai_content_version_number": ai_content_version_number,
    }
    encoded = json.dumps(
        canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass
class PublishGateDecision:
    allowed: bool
    approval_required: bool
    reason_code: str
    message: str
    workflow_id: uuid.UUID | None = None
    approval_instance_id: uuid.UUID | None = None
    approved_version_number: int | None = None


EXPLICIT_BLOCKED_APPROVAL_STATES: set[str] = {
    ApprovalLifecycleStatus.SUBMITTED_FOR_REVIEW.value,
    ApprovalLifecycleStatus.PENDING_APPROVAL.value,
    ApprovalLifecycleStatus.IN_REVIEW.value,
    ApprovalLifecycleStatus.PARTIALLY_APPROVED.value,
    ApprovalLifecycleStatus.REVISION_REQUESTED.value,
    ApprovalLifecycleStatus.RESUBMITTED.value,
    ApprovalLifecycleStatus.REJECTED.value,
    ApprovalLifecycleStatus.WITHDRAWN.value,
    ApprovalLifecycleStatus.CANCELLED.value,
    ApprovalLifecycleStatus.EXPIRED.value,
    "INVALIDATED",
}


async def check_publish_readiness(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None = None,
    content_type: str = "SOCIAL_POST",
    platforms: list[str] | None = None,
    content_schedule_id: uuid.UUID | None = None,
    ai_content_id: uuid.UUID | None = None,
    channel_provider_key: str | None = None,
    channel_entity_id: uuid.UUID | None = None,
    current_version_number: int = 1,
    current_snapshot_hash: str | None = None,
    explicit_approval_status: str | None = None,
    schedule_obj: Any = None,
    ai_content_obj: Any = None,
) -> PublishGateDecision:
    """
    Evaluates all 7 publishing enforcement conditions:
      1. Is approval required (active workflow or explicit approval history/status)?
      2. Is an active approval workflow applicable?
      3. Has the required workflow completed?
      4. Are all mandatory stage approvals granted?
      5. Does approved version match the exact version scheduled/published?
      6. Has content changed since approval?
      7. Has the approval been withdrawn, rejected, cancelled, expired, or invalidated?
    """
    plat_list = list(platforms or [])
    if channel_provider_key and channel_provider_key not in plat_list:
        plat_list.append(channel_provider_key)

    wf_pair = await select_applicable_workflow(
        db,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        content_type=content_type,
        platforms=plat_list,
    )

    latest_instance: ApprovalInstance | None = None
    if content_schedule_id is not None:
        latest_instance = (
            await db.execute(
                select(ApprovalInstance)
                .where(
                    ApprovalInstance.organization_id == organization_id,
                    ApprovalInstance.content_schedule_id == content_schedule_id,
                    ApprovalInstance.is_deleted.is_(False),
                )
                .order_by(ApprovalInstance.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if (
            latest_instance is None
            and schedule_obj is not None
            and getattr(schedule_obj, "active_approval_instance_id", None) is not None
        ):
            latest_instance = (
                await db.execute(
                    select(ApprovalInstance).where(
                        ApprovalInstance.organization_id == organization_id,
                        ApprovalInstance.id == schedule_obj.active_approval_instance_id,
                        ApprovalInstance.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
    if latest_instance is None and channel_entity_id is not None:
        latest_instance = (
            await db.execute(
                select(ApprovalInstance)
                .where(
                    ApprovalInstance.organization_id == organization_id,
                    ApprovalInstance.channel_entity_id == channel_entity_id,
                    ApprovalInstance.is_deleted.is_(False),
                )
                .order_by(ApprovalInstance.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
    if latest_instance is None and ai_content_id is not None:
        latest_instance = (
            await db.execute(
                select(ApprovalInstance)
                .where(
                    ApprovalInstance.organization_id == organization_id,
                    ApprovalInstance.ai_content_id == ai_content_id,
                    ApprovalInstance.is_deleted.is_(False),
                )
                .order_by(ApprovalInstance.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    explicit_upper = (explicit_approval_status or "").upper()
    approval_required = bool(
        wf_pair is not None
        or latest_instance is not None
        or explicit_upper in EXPLICIT_BLOCKED_APPROVAL_STATES
    )

    if not approval_required:
        return PublishGateDecision(
            allowed=True,
            approval_required=False,
            reason_code="NO_WORKFLOW_REQUIRED",
            message="No active approval workflow applies to this business/channel scope.",
        )

    wf_id = wf_pair[0].id if wf_pair else (latest_instance.workflow_id if latest_instance else None)

    if explicit_upper in {"INVALIDATED"}:
        return PublishGateDecision(
            allowed=False,
            approval_required=True,
            reason_code="CONTENT_CHANGED_REAPPROVAL_REQUIRED",
            message="Content was modified after submission/approval and must be re-submitted for approval.",
            workflow_id=wf_id,
            approval_instance_id=latest_instance.id if latest_instance else None,
        )

    if explicit_upper in EXPLICIT_BLOCKED_APPROVAL_STATES and latest_instance is None:
        return PublishGateDecision(
            allowed=False,
            approval_required=True,
            reason_code=f"APPROVAL_{explicit_upper}",
            message=f"Publishing blocked: content status is '{explicit_upper}' and has not completed mandatory approval.",
            workflow_id=wf_id,
        )

    if latest_instance is None:
        return PublishGateDecision(
            allowed=False,
            approval_required=True,
            reason_code="APPROVAL_REQUIRED",
            message=(
                f"Active approval workflow '{wf_pair[0].name if wf_pair else 'Configured Workflow'}' requires submission and approval before scheduling or publishing."
            ),
            workflow_id=wf_id,
        )

    if latest_instance.invalidated_reason:
        return PublishGateDecision(
            allowed=False,
            approval_required=True,
            reason_code="CONTENT_CHANGED_REAPPROVAL_REQUIRED",
            message=f"Approval invalidated: {latest_instance.invalidated_reason}",
            workflow_id=wf_id,
            approval_instance_id=latest_instance.id,
        )

    if latest_instance.status != ApprovalLifecycleStatus.APPROVED.value:
        return PublishGateDecision(
            allowed=False,
            approval_required=True,
            reason_code=f"APPROVAL_{latest_instance.status}",
            message=f"Publishing blocked: approval workflow status is '{latest_instance.status}'.",
            workflow_id=wf_id,
            approval_instance_id=latest_instance.id,
        )

    # Check approved version matches current schedule/content version
    if latest_instance.target_type == "AI_CONTENT" and content_schedule_id is not None:
        if ai_content_obj is not None:
            ai_ver = int(getattr(ai_content_obj, "current_version_number", 1) or 1)
            if latest_instance.approved_version_number != ai_ver:
                return PublishGateDecision(
                    allowed=False,
                    approval_required=True,
                    reason_code="AI_CONTENT_VERSION_CHANGED",
                    message=f"Linked AI draft updated (v{ai_ver}) since approval (v{latest_instance.approved_version_number}).",
                    workflow_id=wf_id,
                    approval_instance_id=latest_instance.id,
                )
    else:
        if latest_instance.approved_version_number != current_version_number:
            return PublishGateDecision(
                allowed=False,
                approval_required=True,
                reason_code="CONTENT_CHANGED_REAPPROVAL_REQUIRED",
                message=(
                    f"Version mismatch: approval covers v{latest_instance.approved_version_number}, but current content is v{current_version_number}."
                ),
                workflow_id=wf_id,
                approval_instance_id=latest_instance.id,
                approved_version_number=latest_instance.approved_version_number,
            )

        if (
            current_snapshot_hash is not None
            and latest_instance.content_snapshot_hash
            and latest_instance.content_snapshot_hash != current_snapshot_hash
        ):
            return PublishGateDecision(
                allowed=False,
                approval_required=True,
                reason_code="CONTENT_CHANGED_REAPPROVAL_REQUIRED",
                message="Content payload digest changed after approval; resubmission and re-approval are required.",
                workflow_id=wf_id,
                approval_instance_id=latest_instance.id,
                approved_version_number=latest_instance.approved_version_number,
            )

    # Cross-verify linked AI draft has not drifted to an unapproved version
    if ai_content_obj is not None:
        ai_ver = int(getattr(ai_content_obj, "current_version_number", 1) or 1)
        ai_appr_status = str(getattr(ai_content_obj, "approval_status", "NONE") or "NONE").upper()
        ai_appr_ver = getattr(ai_content_obj, "approved_version_number", None)
        if ai_appr_status in EXPLICIT_BLOCKED_APPROVAL_STATES:
            return PublishGateDecision(
                allowed=False,
                approval_required=True,
                reason_code=f"AI_CONTENT_{ai_appr_status}",
                message=f"Linked AI draft has approval_status='{ai_appr_status}'.",
                workflow_id=wf_id,
                approval_instance_id=latest_instance.id,
            )
        if ai_appr_status == "APPROVED" and ai_appr_ver is not None and ai_appr_ver != ai_ver:
            return PublishGateDecision(
                allowed=False,
                approval_required=True,
                reason_code="AI_CONTENT_VERSION_CHANGED",
                message=f"Linked AI draft was modified (v{ai_ver}) after approval (v{ai_appr_ver}).",
                workflow_id=wf_id,
                approval_instance_id=latest_instance.id,
            )

    # Check if schedule itself explicitly denies publish (e.g., pending invalidation)
    if schedule_obj is not None:
        sched_appr_status = str(getattr(schedule_obj, "approval_status", "NONE") or "NONE").upper()
        sched_appr_ver = getattr(schedule_obj, "approved_version_number", None)
        if sched_appr_status != ApprovalLifecycleStatus.APPROVED.value:
            return PublishGateDecision(
                allowed=False,
                approval_required=True,
                reason_code=f"SCHEDULE_APPROVAL_{sched_appr_status}",
                message=f"Schedule approval_status is '{sched_appr_status}'.",
                workflow_id=wf_id,
                approval_instance_id=latest_instance.id,
            )
        if sched_appr_ver is not None and sched_appr_ver != current_version_number:
            return PublishGateDecision(
                allowed=False,
                approval_required=True,
                reason_code="CONTENT_CHANGED_REAPPROVAL_REQUIRED",
                message=f"Schedule modified (v{current_version_number}) since approval (v{sched_appr_ver}).",
                workflow_id=wf_id,
                approval_instance_id=latest_instance.id,
            )

    return PublishGateDecision(
        allowed=True,
        approval_required=True,
        reason_code="APPROVED_VERSION_VERIFIED",
        message="All mandatory approvals are satisfied for the exact current content version.",
        workflow_id=wf_id,
        approval_instance_id=latest_instance.id,
        approved_version_number=latest_instance.approved_version_number,
    )


async def assert_publishable(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    content_type: str = "SOCIAL_POST",
    platforms: list[str] | None = None,
    content_schedule_id: uuid.UUID | None = None,
    ai_content_id: uuid.UUID | None = None,
    channel_provider_key: str | None = None,
    channel_entity_id: uuid.UUID | None = None,
    current_version_number: int = 1,
    current_snapshot_hash: str | None = None,
    explicit_approval_status: str | None = None,
    schedule_obj: Any = None,
    ai_content_obj: Any = None,
    operation_name: str = "publish",
) -> PublishGateDecision:
    """
    Asserts publish readiness; logs an immutable audit event and raises ConflictException if blocked.
    """
    decision = await check_publish_readiness(
        db,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        content_type=content_type,
        platforms=platforms,
        content_schedule_id=content_schedule_id,
        ai_content_id=ai_content_id,
        channel_provider_key=channel_provider_key,
        channel_entity_id=channel_entity_id,
        current_version_number=current_version_number,
        current_snapshot_hash=current_snapshot_hash,
        explicit_approval_status=explicit_approval_status,
        schedule_obj=schedule_obj,
        ai_content_obj=ai_content_obj,
    )
    if not decision.allowed:
        db.add(
            ApprovalAuditLog(
                organization_id=organization_id,
                business_id=business_id,
                location_id=location_id,
                actor_user_id=actor_user_id,
                instance_id=decision.approval_instance_id,
                workflow_id=decision.workflow_id,
                action="PUBLISHING_BLOCKED_BY_APPROVAL_GATE",
                resource_type=(
                    "content_schedule"
                    if content_schedule_id
                    else ("channel_post" if channel_entity_id else "ai_content")
                ),
                resource_id=str(content_schedule_id or channel_entity_id or ai_content_id or ""),
                severity="WARNING",
                details_json={
                    "operation": operation_name,
                    "reason_code": decision.reason_code,
                    "message": decision.message,
                    "current_version_number": current_version_number,
                    "channel_provider_key": channel_provider_key,
                },
            )
        )
        await db.flush()
        raise ConflictException(
            decision.message,
            details={
                "code": decision.reason_code,
                "approval_required": decision.approval_required,
                "workflow_id": str(decision.workflow_id) if decision.workflow_id else None,
                "approval_instance_id": (
                    str(decision.approval_instance_id) if decision.approval_instance_id else None
                ),
            },
        )
    return decision


async def enforce_channel_publish_gate(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None = None,
    provider_key: str,
    entity_id: uuid.UUID,
    explicit_status: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    operation_name: str = "channel_publish",
) -> PublishGateDecision:
    """Shared publishing approval gate for legacy channel publishing & worker sweeps."""
    mapped_explicit = (
        explicit_status
        if (explicit_status or "").upper() in EXPLICIT_BLOCKED_APPROVAL_STATES
        else None
    )
    return await assert_publishable(
        db,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        actor_user_id=actor_user_id,
        content_type="SOCIAL_POST",
        platforms=[provider_key],
        channel_provider_key=provider_key,
        channel_entity_id=entity_id,
        current_version_number=1,
        explicit_approval_status=mapped_explicit,
        operation_name=operation_name,
    )


async def enforce_legacy_channel_approve_gate(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None = None,
    provider_key: str,
    entity_id: uuid.UUID,
) -> None:
    """Blocks single-click legacy channel approve endpoints when an approval workflow governs the scope."""
    wf_pair = await select_applicable_workflow(
        db,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        content_type="SOCIAL_POST",
        platforms=[provider_key],
    )
    inst = (
        await db.execute(
            select(ApprovalInstance)
            .where(
                ApprovalInstance.organization_id == organization_id,
                ApprovalInstance.channel_entity_id == entity_id,
                ApprovalInstance.is_deleted.is_(False),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if wf_pair is not None or inst is not None:
        raise ConflictException(
            "An active Content Approval Workflow governs this channel scope. Submit and approve via /api/v1/approvals instead.",
            details={
                "code": "USE_APPROVAL_WORKFLOW",
                "workflow_id": str(wf_pair[0].id) if wf_pair else None,
                "approval_instance_id": str(inst.id) if inst else None,
            },
        )
