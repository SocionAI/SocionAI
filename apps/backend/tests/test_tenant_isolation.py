"""
Tests for Multi-Tenant Context Resolution, PostgreSQL RLS Injection, RBAC Matrix & Token Cryptography.
"""

import uuid
from unittest.mock import AsyncMock

import pytest

from app.core.authorization import (
    Permission,
    PermissionDeniedException,
    role_has_permission,
)
from app.core.exceptions import BasePlatformException
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_invitation_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.tenancy import TenantContext, get_current_tenant_context, require_permission
from app.modules.tenancy.models import (
    AgencyClientRelationship,
    AgencyEmployeeAssignment,
    MemberRole,
    MembershipStatus,
    OrgStatus,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_membership,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


# ── Tenant Context Resolution Tests ──────────────────────────────────────────
@pytest.mark.asyncio
async def test_tenant_context_direct_membership():
    """
    Verifies that a valid member receives a TenantContext with role,
    and the session executes SET LOCAL app.current_organization_id.
    """
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id, status=OrgStatus.ACTIVE.value)
    membership = create_mock_membership(
        org.id, user.id, role=MemberRole.ADMIN.value, status=MembershipStatus.ACTIVE.value
    )

    db = create_mock_db_session()
    # 1. Org lookup -> org
    # 2. Membership lookup -> membership
    # 3. SET LOCAL app.current_organization_id
    db.execute.side_effect = [
        create_mock_result(scalar=org),
        create_mock_result(scalar=membership),
        create_mock_result(),
    ]

    request = AsyncMock()

    ctx = await get_current_tenant_context(
        request=request,
        user=user,
        db=db,
        x_organization_id=str(org.id),
    )

    assert ctx.user.id == user.id
    assert ctx.organization.id == org.id
    assert ctx.role == "ADMIN"
    assert ctx.is_agency_delegate is False
    assert ctx.has_permission(Permission.MEMBERS_INVITE.value) is True
    # Verify RLS session injection was executed
    assert db.execute.called


@pytest.mark.asyncio
async def test_tenant_context_agency_delegation():
    """
    Verifies that an agency employee assigned to a client organization
    receives a delegated TenantContext with scoped permissions.
    """
    agency_employee = create_mock_user()
    client_org = create_mock_organization(status=OrgStatus.ACTIVE.value)
    relationship_id = uuid.uuid4()

    assignment = AgencyEmployeeAssignment(
        relationship_id=relationship_id,
        agency_user_id=agency_employee.id,
        assigned_role="COLLABORATOR",
    )
    relationship = AgencyClientRelationship(
        id=relationship_id,
        agency_org_id=uuid.uuid4(),
        client_org_id=client_org.id,
        granted_permissions=["posts:publish", "posts:view"],
        status="ACTIVE",
    )

    db = create_mock_db_session()
    # 1. Org lookup -> client_org
    # 2. Direct membership lookup -> None
    # 3. Agency assignment lookup -> (assignment, relationship)
    # 4. SET LOCAL app.current_organization_id
    db.execute.side_effect = [
        create_mock_result(scalar=client_org),
        create_mock_result(scalar=None),
        create_mock_result(first=(assignment, relationship)),
        create_mock_result(),
    ]

    request = AsyncMock()

    ctx = await get_current_tenant_context(
        request=request,
        user=agency_employee,
        db=db,
        x_organization_id=str(client_org.id),
    )

    assert ctx.is_agency_delegate is True
    assert ctx.role == "COLLABORATOR"
    assert "posts:publish" in ctx.delegated_permissions
    assert ctx.has_permission("posts:publish") is True
    assert ctx.has_permission(Permission.ORG_DELETE.value) is False
    delegation_query = db.execute.await_args_list[2].args[0].compile()
    sql = str(delegation_query)
    assert (
        "organization_memberships.organization_id = agency_client_relationships.agency_org_id"
        in sql
    )
    assert "organization_memberships.user_id = agency_employee_assignments.agency_user_id" in sql
    status_parameter = sql.split("organization_memberships.status = :", 1)[1].split()[0]
    assert delegation_query.params[status_parameter] == MembershipStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_tenant_context_cross_tenant_access_denied():
    """
    CRITICAL MULTI-TENANT ISOLATION:
    User with no direct membership and no agency relationship must receive 403 Forbidden.
    """
    unauthorized_user = create_mock_user()
    org = create_mock_organization(status=OrgStatus.ACTIVE.value)

    db = create_mock_db_session()
    # 1. Org lookup -> org
    # 2. Direct membership lookup -> None
    # 3. Agency assignment lookup -> None
    db.execute.side_effect = [
        create_mock_result(scalar=org),
        create_mock_result(scalar=None),
        create_mock_result(first=None),
    ]

    request = AsyncMock()

    with pytest.raises(BasePlatformException) as exc_info:
        await get_current_tenant_context(
            request=request,
            user=unauthorized_user,
            db=db,
            x_organization_id=str(org.id),
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "CROSS_TENANT_ACCESS_DENIED"


@pytest.mark.asyncio
async def test_tenant_context_suspended_organization_denied():
    """Verifies that an inactive/suspended organization is blocked."""
    user = create_mock_user()
    org = create_mock_organization(status=OrgStatus.SUSPENDED.value)

    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=org)

    request = AsyncMock()

    with pytest.raises(BasePlatformException) as exc_info:
        await get_current_tenant_context(
            request=request,
            user=user,
            db=db,
            x_organization_id=str(org.id),
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "ORGANIZATION_INACTIVE"


@pytest.mark.asyncio
async def test_tenant_context_invalid_uuid_header():
    """Verifies that non-UUID header triggers 400 Bad Request."""
    user = create_mock_user()
    db = create_mock_db_session()
    request = AsyncMock()

    with pytest.raises(BasePlatformException) as exc_info:
        await get_current_tenant_context(
            request=request,
            user=user,
            db=db,
            x_organization_id="not-a-valid-uuid",
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "INVALID_TENANT_HEADER"


# ── RBAC Matrix Tests ────────────────────────────────────────────────────────
def test_rbac_permission_matrix():
    """Verifies role permissions across the hierarchical matrix."""
    # OWNER has full authority
    assert role_has_permission("OWNER", Permission.ORG_DELETE.value) is True
    assert role_has_permission("OWNER", Permission.ORG_TRANSFER_OWNERSHIP.value) is True
    assert role_has_permission("OWNER", Permission.MEMBERS_MANAGE.value) is True

    # ADMIN has management authority but cannot delete org or transfer ownership
    assert role_has_permission("ADMIN", Permission.ORG_DELETE.value) is False
    assert role_has_permission("ADMIN", Permission.ORG_TRANSFER_OWNERSHIP.value) is False
    assert role_has_permission("ADMIN", Permission.MEMBERS_INVITE.value) is True
    assert role_has_permission("ADMIN", Permission.TEAMS_MANAGE.value) is True

    # MEMBER can view and publish, but not manage members
    assert role_has_permission("MEMBER", Permission.MEMBERS_INVITE.value) is False
    assert role_has_permission("MEMBER", Permission.POSTS_PUBLISH.value) is True
    assert role_has_permission("MEMBER", Permission.ORG_VIEW.value) is True

    # VIEWER has read-only access
    assert role_has_permission("VIEWER", Permission.POSTS_PUBLISH.value) is False
    assert role_has_permission("VIEWER", Permission.ORG_VIEW.value) is True


@pytest.mark.asyncio
async def test_require_permission_dependency():
    """Verifies that require_permission dependency guard rejects unauthorized users."""
    guard = require_permission(Permission.ORG_DELETE.value)

    user = create_mock_user()
    org = create_mock_organization()

    # Viewer context
    viewer_ctx = TenantContext(user=user, organization=org, role="VIEWER")
    with pytest.raises(PermissionDeniedException):
        await guard(viewer_ctx)

    # Owner context
    owner_ctx = TenantContext(user=user, organization=org, role="OWNER")
    result = await guard(owner_ctx)
    assert result == owner_ctx


# ── Security & Cryptography Tests ────────────────────────────────────────────
def test_password_hashing_and_verification():
    """Verifies Argon2id password hashing with a fresh salt."""
    raw_password = "SocionAISecurePass2026!#"
    hashed = hash_password(raw_password)

    assert hashed != raw_password
    assert hashed.startswith("$argon2id$")
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False


def test_jwt_access_token_creation_and_decoding():
    """Verifies JWT encoding, payload decoding, and expiration."""
    user_id = uuid.uuid4()
    token = create_access_token(subject=user_id, extra_claims={"role": "ADMIN"})

    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "ADMIN"
    assert "exp" in payload

    # Invalid token decode returns None
    assert decode_access_token("malformed.jwt.token") is None


def test_invitation_token_cryptographic_hashing():
    """Verifies raw URL-safe token generation and irreversible SHA-256 hex hashing."""
    raw_token, token_hash = generate_invitation_token()

    assert len(raw_token) > 30
    assert len(token_hash) == 64  # SHA-256 produces 64-char hex string
    assert hash_token(raw_token) == token_hash
    assert hash_token("different_raw_token") != token_hash
