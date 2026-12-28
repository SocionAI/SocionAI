"""Authorization for direct organization role grants, not delegated scopes."""

from app.core.authorization import Permission, PermissionDeniedException, role_has_permission
from app.core.exceptions import ValidationException
from app.modules.tenancy.models import MemberRole, MembershipStatus, OrganizationMembership

_ROLE_RANK = {
    MemberRole.VIEWER.value: 0,
    MemberRole.COLLABORATOR.value: 1,
    MemberRole.MEMBER.value: 2,
    MemberRole.ADMIN.value: 3,
    MemberRole.OWNER.value: 4,
}


def require_member_authority(
    grantor: OrganizationMembership | None, permission: Permission
) -> OrganizationMembership:
    if (
        grantor is None
        or grantor.status != MembershipStatus.ACTIVE.value
        or grantor.role not in _ROLE_RANK
        or not role_has_permission(grantor.role, permission.value)
    ):
        raise PermissionDeniedException(permission.value)
    return grantor


def require_role_grant(
    grantor: OrganizationMembership | None,
    permission: Permission,
    requested_role: str,
    *,
    target: OrganizationMembership | None = None,
) -> None:
    """Allow grants up to the grantor's role, but only over strictly lower roles."""
    grantor = require_member_authority(grantor, permission)
    if requested_role not in _ROLE_RANK:
        raise ValidationException("Unknown organization role.")
    if requested_role == MemberRole.OWNER.value:
        raise ValidationException("Use ownership transfer to assign the organization owner role.")
    if target is not None and target.role == MemberRole.OWNER.value:
        raise ValidationException("Use ownership transfer to change the organization owner role.")
    if _ROLE_RANK[requested_role] > _ROLE_RANK[grantor.role] or (
        target is not None
        and (target.role not in _ROLE_RANK or _ROLE_RANK[target.role] >= _ROLE_RANK[grantor.role])
    ):
        raise PermissionDeniedException(permission.value)
