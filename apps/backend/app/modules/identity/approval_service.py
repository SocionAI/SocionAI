"""
Account Approval Workflows, Authorized Role Assignment, Lifecycle Control & Verification Policy Service.

Security Guarantees:
- Users can NEVER assign themselves privileged roles or approve their own requests.
- Every role change writes an immutable RoleAssignmentAudit entry (who, what, when, reason).
- Suspending/deactivating a user increments token_version to revoke active JWT sessions.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import PermissionDeniedException, PlatformAdminRole
from app.core.exceptions import (
    BasePlatformException,
    ResourceNotFoundException,
    ValidationException,
)
from app.modules.identity.models import User
from app.modules.identity.verification_models import (
    AccountApprovalRequest,
    AccountLifecycleStatus,
    ApprovalStatus,
    RoleAssignmentAudit,
    VerificationPolicyConfig,
)
from app.modules.tenancy.models import MembershipStatus, MemberRole, OrganizationMembership

ALLOWED_TENANT_ROLES = {r.value for r in MemberRole}
ALLOWED_PLATFORM_ROLES = {r.value for r in PlatformAdminRole}


async def list_approval_requests(
    db: AsyncSession,
    *,
    status_filter: str | None = None,
    persona_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Lists account approval requests joined with sanitized user details."""
    stmt = select(AccountApprovalRequest, User).join(User, AccountApprovalRequest.user_id == User.id)
    count_stmt = select(func.count(AccountApprovalRequest.id))

    if status_filter:
        stmt = stmt.where(AccountApprovalRequest.status == status_filter.upper())
        count_stmt = count_stmt.where(AccountApprovalRequest.status == status_filter.upper())
    if persona_filter:
        stmt = stmt.where(AccountApprovalRequest.requested_persona == persona_filter.upper())
        count_stmt = count_stmt.where(
            AccountApprovalRequest.requested_persona == persona_filter.upper()
        )

    total = int((await db.execute(count_stmt)).scalar() or 0)
    rows = (
        await db.execute(
            stmt.order_by(desc(AccountApprovalRequest.submitted_at)).offset(offset).limit(limit)
        )
    ).all()

    items: list[dict[str, Any]] = []
    for req, usr in rows:
        items.append(
            {
                "id": str(req.id),
                "user_id": str(req.user_id),
                "user_email": usr.email,
                "user_full_name": usr.full_name,
                "user_account_status": usr.account_status,
                "email_verified": bool(usr.is_verified or usr.email_verified_at),
                "mobile_verified": bool(usr.phone_verified_at),
                "organization_id": str(req.organization_id) if req.organization_id else None,
                "requested_persona": req.requested_persona,
                "requested_role": req.requested_role,
                "approved_role": req.approved_role,
                "status": req.status,
                "submitted_at": req.submitted_at.isoformat() if req.submitted_at else None,
                "reviewed_by": str(req.reviewed_by) if req.reviewed_by else None,
                "reviewed_at": req.reviewed_at.isoformat() if req.reviewed_at else None,
                "review_notes": req.review_notes,
            }
        )
    return items, total


async def approve_account_request(
    db: AsyncSession,
    *,
    request_id: uuid.UUID,
    actor: User,
    approved_role: str | None = None,
    review_notes: str | None = None,
) -> dict[str, Any]:
    """Approves a pending approval request, assigns the authorized role, and logs audit."""
    req = (
        await db.execute(
            select(AccountApprovalRequest).where(AccountApprovalRequest.id == request_id)
        )
    ).scalar_one_or_none()
    if req is None:
        raise ResourceNotFoundException("AccountApprovalRequest", str(request_id))
    if req.user_id == actor.id:
        raise BasePlatformException(
            "Administrators cannot approve their own account requests.",
            code="SELF_APPROVAL_FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if req.status != ApprovalStatus.PENDING.value:
        raise ValidationException(f"Request has already been processed ({req.status}).")

    target_user = (
        await db.execute(select(User).where(User.id == req.user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if target_user is None:
        raise ResourceNotFoundException("User", str(req.user_id))

    role_to_assign = (approved_role or req.requested_role).upper()
    now = datetime.now(timezone.utc)
    previous_status = target_user.account_status
    previous_role: str | None = None
    scope = "platform" if req.requested_persona == "ADMIN" else "tenant"

    if scope == "platform":
        if role_to_assign not in ALLOWED_PLATFORM_ROLES:
            raise ValidationException(f"Invalid platform role '{role_to_assign}'.")
        if actor.platform_role != PlatformAdminRole.SUPER_ADMIN.value:
            raise PermissionDeniedException("platform:super_admin_required")
        previous_role = target_user.platform_role
        target_user.is_platform_admin = True
        target_user.platform_role = role_to_assign
        target_user.account_status = AccountLifecycleStatus.ROLE_ASSIGNED.value
        if target_user.mfa_enabled:
            target_user.account_status = AccountLifecycleStatus.ACTIVE.value
    else:
        if role_to_assign not in ALLOWED_TENANT_ROLES:
            raise ValidationException(f"Invalid tenant role '{role_to_assign}'.")
        if req.organization_id is not None:
            membership = (
                await db.execute(
                    select(OrganizationMembership).where(
                        OrganizationMembership.organization_id == req.organization_id,
                        OrganizationMembership.user_id == target_user.id,
                    )
                )
            ).scalar_one_or_none()
            if membership is not None:
                previous_role = membership.role
                membership.role = role_to_assign
                membership.status = MembershipStatus.ACTIVE.value
            else:
                membership = OrganizationMembership(
                    organization_id=req.organization_id,
                    user_id=target_user.id,
                    role=role_to_assign,
                    status=MembershipStatus.ACTIVE.value,
                )
                db.add(membership)
        target_user.account_status = AccountLifecycleStatus.ACTIVE.value

    req.status = ApprovalStatus.APPROVED.value
    req.approved_role = role_to_assign
    req.reviewed_by = actor.id
    req.reviewed_at = now
    req.review_notes = review_notes

    audit = RoleAssignmentAudit(
        id=uuid.uuid4(),
        target_user_id=target_user.id,
        organization_id=req.organization_id,
        scope=scope,
        previous_role=previous_role,
        new_role=role_to_assign,
        previous_status=previous_status,
        new_status=target_user.account_status,
        assigned_by=actor.id,
        approved_by=actor.id,
        reason=review_notes or f"Approved {req.requested_persona} request {req.id}",
        assigned_at=now,
    )
    db.add(audit)
    await db.commit()

    return {
        "request_id": str(req.id),
        "status": req.status,
        "approved_role": role_to_assign,
        "target_user_id": str(target_user.id),
        "account_status": target_user.account_status,
        "audit_id": str(audit.id),
    }


async def reject_account_request(
    db: AsyncSession,
    *,
    request_id: uuid.UUID,
    actor: User,
    review_notes: str | None = None,
) -> dict[str, Any]:
    req = (
        await db.execute(
            select(AccountApprovalRequest).where(AccountApprovalRequest.id == request_id)
        )
    ).scalar_one_or_none()
    if req is None:
        raise ResourceNotFoundException("AccountApprovalRequest", str(request_id))
    if req.user_id == actor.id:
        raise BasePlatformException(
            "Administrators cannot reject their own account requests.",
            code="SELF_APPROVAL_FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if req.status != ApprovalStatus.PENDING.value:
        raise ValidationException(f"Request has already been processed ({req.status}).")

    target_user = (
        await db.execute(select(User).where(User.id == req.user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    previous_status = target_user.account_status if target_user else None

    req.status = ApprovalStatus.REJECTED.value
    req.reviewed_by = actor.id
    req.reviewed_at = now
    req.review_notes = review_notes

    if target_user is not None:
        target_user.account_status = AccountLifecycleStatus.REJECTED.value
        db.add(
            RoleAssignmentAudit(
                id=uuid.uuid4(),
                target_user_id=target_user.id,
                organization_id=req.organization_id,
                scope="platform" if req.requested_persona == "ADMIN" else "tenant",
                previous_role=target_user.platform_role,
                new_role=None,
                previous_status=previous_status,
                new_status=AccountLifecycleStatus.REJECTED.value,
                assigned_by=actor.id,
                approved_by=actor.id,
                reason=review_notes or "Account approval rejected",
                assigned_at=now,
            )
        )

    await db.commit()
    return {
        "request_id": str(req.id),
        "status": req.status,
        "target_user_id": str(req.user_id),
    }


async def assign_user_role(
    db: AsyncSession,
    *,
    target_user_id: uuid.UUID,
    actor: User,
    scope: str,
    role: str,
    organization_id: uuid.UUID | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """Authorized role assignment with self-escalation guard & immutable audit trail."""
    if target_user_id == actor.id:
        raise BasePlatformException(
            "You cannot modify your own role or permissions.",
            code="SELF_PRIVILEGE_MODIFICATION_FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    target = (
        await db.execute(select(User).where(User.id == target_user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if target is None:
        raise ResourceNotFoundException("User", str(target_user_id))

    norm_scope = scope.lower()
    norm_role = role.upper()
    previous_status = target.account_status
    previous_role: str | None = None
    now = datetime.now(timezone.utc)

    if norm_scope == "platform":
        if actor.platform_role != PlatformAdminRole.SUPER_ADMIN.value:
            raise PermissionDeniedException("platform:super_admin_required")
        if norm_role not in ALLOWED_PLATFORM_ROLES:
            raise ValidationException(f"Unsupported platform role '{norm_role}'.")
        previous_role = target.platform_role
        target.is_platform_admin = True
        target.platform_role = norm_role
        target.account_status = (
            AccountLifecycleStatus.ACTIVE.value
            if target.mfa_enabled
            else AccountLifecycleStatus.ROLE_ASSIGNED.value
        )
        target.token_version = int(getattr(target, "token_version", 1) or 1) + 1
    elif norm_scope == "tenant":
        if organization_id is None:
            raise ValidationException("organization_id is required for tenant role assignment.")
        if norm_role not in ALLOWED_TENANT_ROLES:
            raise ValidationException(f"Unsupported tenant role '{norm_role}'.")
        membership = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.user_id == target.id,
                )
            )
        ).scalar_one_or_none()
        if membership is not None:
            previous_role = membership.role
            membership.role = norm_role
            membership.status = MembershipStatus.ACTIVE.value
        else:
            membership = OrganizationMembership(
                organization_id=organization_id,
                user_id=target.id,
                role=norm_role,
                status=MembershipStatus.ACTIVE.value,
            )
            db.add(membership)
        target.account_status = AccountLifecycleStatus.ACTIVE.value
    else:
        raise ValidationException("scope must be 'tenant' or 'platform'.")

    audit = RoleAssignmentAudit(
        id=uuid.uuid4(),
        target_user_id=target.id,
        organization_id=organization_id,
        scope=norm_scope,
        previous_role=previous_role,
        new_role=norm_role,
        previous_status=previous_status,
        new_status=target.account_status,
        assigned_by=actor.id,
        approved_by=actor.id,
        reason=reason,
        assigned_at=now,
    )
    db.add(audit)
    await db.commit()
    return {
        "target_user_id": str(target.id),
        "scope": norm_scope,
        "previous_role": previous_role,
        "new_role": norm_role,
        "account_status": target.account_status,
        "audit_id": str(audit.id),
    }


async def update_user_account_status(
    db: AsyncSession,
    *,
    target_user_id: uuid.UUID,
    actor: User,
    new_status: str,
    reason: str | None = None,
) -> dict[str, Any]:
    """Suspends, reactivates, or deactivates a user and immediately revokes live sessions."""
    if target_user_id == actor.id:
        raise BasePlatformException(
            "You cannot suspend or deactivate your own administrator account.",
            code="SELF_STATUS_CHANGE_FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    allowed = {
        AccountLifecycleStatus.ACTIVE.value,
        AccountLifecycleStatus.SUSPENDED.value,
        AccountLifecycleStatus.DEACTIVATED.value,
    }
    norm = new_status.upper()
    if norm not in allowed:
        raise ValidationException(f"Status must be one of {sorted(allowed)}.")

    target = (
        await db.execute(select(User).where(User.id == target_user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if target is None:
        raise ResourceNotFoundException("User", str(target_user_id))

    prev_status = target.account_status
    target.account_status = norm
    target.is_active = norm == AccountLifecycleStatus.ACTIVE.value
    if not target.is_active:
        target.token_version = int(getattr(target, "token_version", 1) or 1) + 1

    db.add(
        RoleAssignmentAudit(
            id=uuid.uuid4(),
            target_user_id=target.id,
            organization_id=None,
            scope="platform" if target.is_platform_admin else "tenant",
            previous_role=target.platform_role,
            new_role=target.platform_role,
            previous_status=prev_status,
            new_status=norm,
            assigned_by=actor.id,
            approved_by=actor.id,
            reason=reason,
            assigned_at=datetime.now(timezone.utc),
        )
    )
    await db.commit()
    return {
        "target_user_id": str(target.id),
        "previous_status": prev_status,
        "account_status": target.account_status,
        "is_active": target.is_active,
    }


async def list_role_assignment_audits(
    db: AsyncSession, *, target_user_id: uuid.UUID, limit: int = 50
) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(RoleAssignmentAudit)
            .where(RoleAssignmentAudit.target_user_id == target_user_id)
            .order_by(desc(RoleAssignmentAudit.assigned_at))
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "target_user_id": str(r.target_user_id),
            "organization_id": str(r.organization_id) if r.organization_id else None,
            "scope": r.scope,
            "previous_role": r.previous_role,
            "new_role": r.new_role,
            "previous_status": r.previous_status,
            "new_status": r.new_status,
            "assigned_by": str(r.assigned_by) if r.assigned_by else None,
            "approved_by": str(r.approved_by) if r.approved_by else None,
            "reason": r.reason,
            "assigned_at": r.assigned_at.isoformat() if r.assigned_at else None,
        }
        for r in rows
    ]


async def list_verification_policies(db: AsyncSession) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(VerificationPolicyConfig).order_by(VerificationPolicyConfig.persona.asc())
        )
    ).scalars().all()
    return [
        {
            "persona": r.persona,
            "require_email_verification": r.require_email_verification,
            "require_mobile_verification": r.require_mobile_verification,
            "require_mobile_before_trial": r.require_mobile_before_trial,
            "require_mfa": r.require_mfa,
            "require_admin_approval": r.require_admin_approval,
            "otp_expiry_minutes": r.otp_expiry_minutes,
            "otp_resend_cooldown_seconds": r.otp_resend_cooldown_seconds,
            "otp_max_attempts": r.otp_max_attempts,
            "otp_max_sends_per_window": r.otp_max_sends_per_window,
            "otp_window_minutes": r.otp_window_minutes,
        }
        for r in rows
    ]


async def upsert_verification_policy(
    db: AsyncSession,
    *,
    persona: str,
    payload: dict[str, Any],
    actor: User,
) -> dict[str, Any]:
    norm = persona.upper()
    if norm not in {"CUSTOMER", "PARTNER", "ADMIN"}:
        raise ValidationException("persona must be CUSTOMER, PARTNER, or ADMIN.")

    row = (
        await db.execute(
            select(VerificationPolicyConfig).where(VerificationPolicyConfig.persona == norm)
        )
    ).scalar_one_or_none()
    if row is None:
        row = VerificationPolicyConfig(id=uuid.uuid4(), persona=norm)
        db.add(row)

    # Admin accounts cannot disable MFA or admin approval.
    if norm == "ADMIN":
        if payload.get("require_mfa") is False:
            raise ValidationException("MFA cannot be disabled for ADMIN accounts.")
        if payload.get("require_admin_approval") is False:
            raise ValidationException("Approval requirement cannot be disabled for ADMIN accounts.")

    for field_name in (
        "require_email_verification",
        "require_mobile_verification",
        "require_mobile_before_trial",
        "require_mfa",
        "require_admin_approval",
        "otp_expiry_minutes",
        "otp_resend_cooldown_seconds",
        "otp_max_attempts",
        "otp_max_sends_per_window",
        "otp_window_minutes",
    ):
        if field_name in payload and payload[field_name] is not None:
            setattr(row, field_name, payload[field_name])

    row.updated_by = actor.id
    await db.commit()
    await db.refresh(row)
    return {
        "persona": row.persona,
        "require_email_verification": row.require_email_verification,
        "require_mobile_verification": row.require_mobile_verification,
        "require_mobile_before_trial": row.require_mobile_before_trial,
        "require_mfa": row.require_mfa,
        "require_admin_approval": row.require_admin_approval,
        "otp_expiry_minutes": row.otp_expiry_minutes,
        "otp_resend_cooldown_seconds": row.otp_resend_cooldown_seconds,
        "otp_max_attempts": row.otp_max_attempts,
        "otp_max_sends_per_window": row.otp_max_sends_per_window,
        "otp_window_minutes": row.otp_window_minutes,
    }
