"""
Admin Endpoints for Account Approvals, Role Assignments, Audit Trails & Verification Policy Config.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import require_platform_permission
from app.modules.identity import approval_service
from app.modules.identity.models import User

router = APIRouter(prefix="/admin", tags=["Identity Approvals & RBAC Governance"])


class ApprovalDecisionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved_role: str | None = Field(default=None, max_length=48)
    review_notes: str | None = Field(default=None, max_length=1000)


class AssignRoleDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: str = Field(pattern="^(tenant|platform)$")
    role: str = Field(min_length=2, max_length=48)
    organization_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=500)


class UpdateAccountStatusDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=3, max_length=40)
    reason: str | None = Field(default=None, max_length=500)


class VerificationPolicyUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    require_email_verification: bool | None = None
    require_mobile_verification: bool | None = None
    require_mobile_before_trial: bool | None = None
    require_mfa: bool | None = None
    require_admin_approval: bool | None = None
    otp_expiry_minutes: int | None = Field(default=None, ge=1, le=60)
    otp_resend_cooldown_seconds: int | None = Field(default=None, ge=15, le=600)
    otp_max_attempts: int | None = Field(default=None, ge=1, le=10)
    otp_max_sends_per_window: int | None = Field(default=None, ge=1, le=20)
    otp_window_minutes: int | None = Field(default=None, ge=5, le=120)


@router.get(
    "/approvals",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Account & Role Approval Requests",
)
async def list_approvals_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: str | None = Query(default=None, alias="status"),
    persona: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    items, total = await approval_service.list_approval_requests(
        db, status_filter=status_filter, persona_filter=persona, limit=limit, offset=offset
    )
    return StandardResponseEnvelope(data=items, meta={"total": total, "limit": limit, "offset": offset})


@router.post(
    "/approvals/{request_id}/approve",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Approve Pending Account Request & Assign Role",
)
async def approve_request_endpoint(
    request_id: uuid.UUID,
    dto: ApprovalDecisionDTO,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await approval_service.approve_account_request(
        db,
        request_id=request_id,
        actor=actor,
        approved_role=dto.approved_role,
        review_notes=dto.review_notes,
    )
    return StandardResponseEnvelope(data=result)


@router.post(
    "/approvals/{request_id}/reject",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Reject Pending Account Request",
)
async def reject_request_endpoint(
    request_id: uuid.UUID,
    dto: ApprovalDecisionDTO,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await approval_service.reject_account_request(
        db,
        request_id=request_id,
        actor=actor,
        review_notes=dto.review_notes,
    )
    return StandardResponseEnvelope(data=result)


@router.post(
    "/users/{user_id}/roles",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Assign Authorized Tenant or Platform Role",
)
async def assign_role_endpoint(
    user_id: uuid.UUID,
    dto: AssignRoleDTO,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await approval_service.assign_user_role(
        db,
        target_user_id=user_id,
        actor=actor,
        scope=dto.scope,
        role=dto.role,
        organization_id=dto.organization_id,
        reason=dto.reason,
    )
    return StandardResponseEnvelope(data=result)


@router.post(
    "/users/{user_id}/status",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Update Account Lifecycle Status (Suspend/Reactivate/Deactivate)",
)
async def update_user_status_endpoint(
    user_id: uuid.UUID,
    dto: UpdateAccountStatusDTO,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await approval_service.update_user_account_status(
        db,
        target_user_id=user_id,
        actor=actor,
        new_status=dto.status,
        reason=dto.reason,
    )
    return StandardResponseEnvelope(data=result)


@router.get(
    "/users/{user_id}/role-audits",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Role Assignment Audit Trail for User",
)
async def get_role_audits_endpoint(
    user_id: uuid.UUID,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    items = await approval_service.list_role_assignment_audits(db, target_user_id=user_id)
    return StandardResponseEnvelope(data=items, meta={"total": len(items)})


@router.get(
    "/verification-policies",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Persona Verification & OTP Policies",
)
async def list_verification_policies_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    items = await approval_service.list_verification_policies(db)
    return StandardResponseEnvelope(data=items, meta={"total": len(items)})


@router.put(
    "/verification-policies/{persona}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Update Persona Verification & OTP Policy",
)
async def update_verification_policy_endpoint(
    persona: str,
    dto: VerificationPolicyUpdateDTO,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await approval_service.upsert_verification_policy(
        db,
        persona=persona,
        payload=dto.model_dump(exclude_none=True),
        actor=actor,
    )
    return StandardResponseEnvelope(data=result)
