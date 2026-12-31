"""
Tenant Context Resolution, Multi-Tenant Session Injection & Scoped Guards.
"""

import uuid
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Header, Request, status
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    PermissionDeniedException,
    PlatformAdminRole,
    platform_role_has_permission,
    role_has_permission,
)
from app.core.database import bind_organization_context, get_db_session
from app.core.exceptions import BasePlatformException
from app.core.security import decode_access_token
from app.modules.identity.models import User
from app.modules.tenancy.models import (
    AgencyClientRelationship,
    AgencyEmployeeAssignment,
    MembershipStatus,
    Organization,
    OrganizationMembership,
    OrgType,
)


@dataclass
class TenantContext:
    """Resolved tenant context bound to the active request."""

    user: User
    organization: Organization
    membership: OrganizationMembership | None = None
    role: str = "VIEWER"
    is_agency_delegate: bool = False
    delegated_permissions: list[str] = field(default_factory=list)
    agency_org_id: uuid.UUID | None = None
    restricted_business_ids: list[str] = field(default_factory=list)

    def has_permission(self, permission: str) -> bool:
        """Evaluates whether the caller holds the requested permission in this tenant context."""
        if self.is_agency_delegate:
            return permission in self.delegated_permissions and role_has_permission(
                self.role, permission
            )
        return role_has_permission(self.role, permission)

    def allows_business(self, business_id: uuid.UUID) -> bool:
        """Checks whether an agency-client delegation allows access to the target business."""
        if self.is_agency_delegate and self.restricted_business_ids:
            return str(business_id) in {str(b) for b in self.restricted_business_ids}
        return True


def _extract_bearer_or_cookie_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header:
        if not auth_header.startswith("Bearer "):
            return None
        return auth_header.split(" ", 1)[1].strip()
    cookies = getattr(request, "cookies", None)
    if isinstance(cookies, dict):
        return cookies.get("access_token")
    return None


async def get_current_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> User:
    """Extracts and verifies the current authenticated user from Bearer header or HttpOnly cookie."""
    token = _extract_bearer_or_cookie_token(request)
    if not token:
        raise BasePlatformException(
            message="Missing or malformed Authorization credentials.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise BasePlatformException(
            message="Invalid or expired access token.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError as err:
        raise BasePlatformException(
            message="Malformed subject identifier in token.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from err

    stmt = select(User).where(User.id == user_id, User.is_deleted.is_(False))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise BasePlatformException(
            message="User account is inactive or no longer exists.",
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    token_version = payload.get("tv")
    if token_version is not None and int(token_version) != int(
        getattr(user, "token_version", 1) or 1
    ):
        raise BasePlatformException(
            message="Session has been revoked. Please sign in again.",
            code="SESSION_REVOKED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    return user


async def get_current_tenant_context(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_organization_id: Annotated[str | None, Header(alias="X-Organization-ID")] = None,
) -> TenantContext:
    """
    Derives the active tenant context from authenticated identity and validated membership.
    Never trusts tenant IDs supplied by client without membership or agency grant validation.
    """
    target_org_id: uuid.UUID | None = None

    path_params = getattr(request, "path_params", None)
    path_org_raw: str | None = None
    if isinstance(path_params, dict):
        path_org_raw = path_params.get("organization_id") or path_params.get("agency_org_id")

    if x_organization_id:
        try:
            target_org_id = uuid.UUID(x_organization_id)
        except ValueError as err:
            raise BasePlatformException(
                message="Invalid X-Organization-ID header format. Must be a valid UUID.",
                code="INVALID_TENANT_HEADER",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from err

        if path_org_raw:
            try:
                path_org_uuid = uuid.UUID(str(path_org_raw))
            except ValueError as err:
                raise BasePlatformException(
                    message="Invalid organization path identifier.",
                    code="INVALID_TENANT_PATH",
                    status_code=status.HTTP_400_BAD_REQUEST,
                ) from err
            if path_org_uuid != target_org_id:
                raise BasePlatformException(
                    message="Cross-tenant access denied: organization header does not match target resource.",
                    code="CROSS_TENANT_ACCESS_DENIED",
                    status_code=status.HTTP_403_FORBIDDEN,
                )
    elif path_org_raw:
        try:
            target_org_id = uuid.UUID(str(path_org_raw))
        except ValueError as err:
            raise BasePlatformException(
                message="Invalid organization path identifier.",
                code="INVALID_TENANT_PATH",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from err
    else:
        mem_stmt = (
            select(OrganizationMembership.organization_id)
            .where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.status == "ACTIVE",
            )
            .limit(1)
        )
        mem_res = await db.execute(mem_stmt)
        target_org_id = mem_res.scalar_one_or_none()

        if not target_org_id:
            raise BasePlatformException(
                message="User does not belong to any active organization.",
                code="TENANT_NOT_FOUND",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    return await resolve_tenant_context_for_user(db, user=user, target_org_id=target_org_id)


async def resolve_active_tenant_context(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
) -> TenantContext:
    """Resolve a worker actor from current identity and membership; never cache grants."""
    user = (
        await db.execute(
            select(User).where(
                User.id == user_id,
                User.is_deleted.is_(False),
                User.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if user is None:
        raise PermissionDeniedException("automation:active_actor")
    return await resolve_tenant_context_for_user(db, user=user, target_org_id=organization_id)


async def resolve_tenant_context_for_user(
    db: AsyncSession,
    *,
    user: User,
    target_org_id: uuid.UUID,
) -> TenantContext:
    """Shared authorization for verified API identities and freshly resolved worker actors."""
    # 1. Fetch organization record
    org_stmt = select(Organization).where(
        Organization.id == target_org_id,
        Organization.is_deleted.is_(False),
    )
    org_res = await db.execute(org_stmt)
    org = org_res.scalar_one_or_none()

    if not org or org.status != "ACTIVE":
        raise BasePlatformException(
            message="Organization does not exist or is inactive/suspended.",
            code="ORGANIZATION_INACTIVE",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    # 2. Check direct active organization membership
    direct_stmt = select(OrganizationMembership).where(
        OrganizationMembership.organization_id == target_org_id,
        OrganizationMembership.user_id == user.id,
        OrganizationMembership.status == "ACTIVE",
    )
    direct_res = await db.execute(direct_stmt)
    # Enforce strict lifecycle gating: pending/suspended/rejected/deactivated users
    # never obtain active tenant permissions even if a stale membership row exists.
    acct_status = str(getattr(user, "account_status", None) or "ACTIVE").upper()
    if acct_status in {"APPROVAL_PENDING", "REJECTED", "SUSPENDED", "DEACTIVATED"}:
        raise BasePlatformException(
            message=f"Account access is restricted ({acct_status}). Only authorized read-only onboarding actions are permitted.",
            code="ACCOUNT_ACCESS_RESTRICTED",
            status_code=status.HTTP_403_FORBIDDEN,
            details={"account_status": acct_status},
        )

    membership = direct_res.scalar_one_or_none()

    if membership:
        await bind_organization_context(db, target_org_id)
        return TenantContext(
            user=user,
            organization=org,
            membership=membership,
            role=membership.role,
            is_agency_delegate=False,
        )

    # 3. Check agency-client delegation
    agency_stmt = (
        select(AgencyEmployeeAssignment, AgencyClientRelationship)
        .join(
            AgencyClientRelationship,
            AgencyEmployeeAssignment.relationship_id == AgencyClientRelationship.id,
        )
        .join(
            OrganizationMembership,
            and_(
                OrganizationMembership.organization_id == AgencyClientRelationship.agency_org_id,
                OrganizationMembership.user_id == AgencyEmployeeAssignment.agency_user_id,
                OrganizationMembership.status == MembershipStatus.ACTIVE.value,
            ),
        )
        .where(
            AgencyClientRelationship.client_org_id == target_org_id,
            AgencyClientRelationship.status == "ACTIVE",
            AgencyEmployeeAssignment.agency_user_id == user.id,
        )
    )
    agency_res = await db.execute(agency_stmt)
    agency_row = agency_res.first()

    if agency_row:
        assignment, relationship = agency_row
        await bind_organization_context(db, target_org_id)
        return TenantContext(
            user=user,
            organization=org,
            role=assignment.assigned_role,
            is_agency_delegate=True,
            delegated_permissions=list(relationship.granted_permissions or []),
            agency_org_id=relationship.agency_org_id,
            restricted_business_ids=list(relationship.restricted_business_ids or []),
        )

    raise BasePlatformException(
        message="Cross-tenant access denied: you are not a member of this organization.",
        code="CROSS_TENANT_ACCESS_DENIED",
        status_code=status.HTTP_403_FORBIDDEN,
    )


def require_verified_account(*, require_email: bool = True, require_mobile: bool = False):
    """Dependency enforcing verified email/mobile and non-restricted account lifecycle."""

    async def _guard(user: User = Depends(get_current_user)) -> User:
        acct_status = str(getattr(user, "account_status", None) or "ACTIVE").upper()
        if acct_status in {"APPROVAL_PENDING", "REJECTED", "SUSPENDED", "DEACTIVATED"}:
            raise BasePlatformException(
                message=f"Account is not eligible for this action ({acct_status}).",
                code="ACCOUNT_ACCESS_RESTRICTED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if require_email and not (user.is_verified or getattr(user, "email_verified_at", None)):
            raise BasePlatformException(
                message="Email verification is required before completing this action.",
                code="EMAIL_VERIFICATION_REQUIRED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if require_mobile and not getattr(user, "phone_verified_at", None):
            raise BasePlatformException(
                message="Mobile number verification is required before completing this action.",
                code="MOBILE_VERIFICATION_REQUIRED",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return _guard


def require_permission(permission: str):
    """FastAPI dependency factory enforcing tenant-scoped RBAC."""

    async def _permission_guard(
        tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    ) -> TenantContext:
        if not tenant_context.has_permission(permission):
            raise PermissionDeniedException(permission)
        return tenant_context

    return _permission_guard


async def require_partner_context(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> TenantContext:
    """
    Guard for partner-only (agency) workspace APIs.

    The caller must be a member of an organization that operates as a partner
    (``OrgType.AGENCY``). Customer tenants and agency delegates acting on a client
    tenant are refused so partner workspaces (KYC documents, settlement payouts)
    never leak into the customer experience. Platform administrators keep read and
    support access through their platform role, independently of tenant membership.
    """
    if getattr(tenant_context.user, "is_platform_admin", False):
        return tenant_context

    if tenant_context.is_agency_delegate or (
        tenant_context.organization.org_type != OrgType.AGENCY.value
    ):
        raise BasePlatformException(
            message=(
                "Partner access denied: this workspace is restricted to partner "
                "(agency) organizations."
            ),
            code="PARTNER_ACCESS_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return tenant_context


async def require_platform_admin(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """FastAPI dependency ensuring caller has platform-wide administrator privileges."""
    if not getattr(user, "is_platform_admin", False) or getattr(
        user, "platform_role", None
    ) not in {role.value for role in PlatformAdminRole}:
        raise PermissionDeniedException("platform:admin")
    return user


def require_platform_permission(permission: str):
    """FastAPI dependency factory enforcing granular platform admin role permissions."""

    async def _platform_perm_guard(
        user: Annotated[User, Depends(require_platform_admin)],
    ) -> User:
        role = getattr(user, "platform_role", None)
        if not platform_role_has_permission(role, permission):
            raise PermissionDeniedException(permission)
        return user

    return _platform_perm_guard
