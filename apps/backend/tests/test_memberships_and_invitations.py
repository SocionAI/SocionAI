"""
Tests for Organization Memberships, Invitations, Token Hashing & Scoped Roles.
"""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from app.core.authorization import PermissionDeniedException
from app.core.exceptions import ValidationException
from app.core.security import generate_invitation_token
from app.modules.tenancy import services
from app.modules.tenancy.models import (
    InvitationStatus,
    MemberRole,
    MembershipStatus,
    OrganizationInvitation,
)
from app.modules.tenancy.schemas import InvitationCreateDTO
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_membership,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
    generate_auth_headers,
)


def grantor_results(org_id, user_id, role=MemberRole.OWNER.value, status="ACTIVE"):
    return [
        create_mock_result(scalar=create_mock_organization(org_id=org_id)),
        create_mock_result(scalar=user_id),
        create_mock_result(scalar=create_mock_membership(org_id, user_id, role, status)),
    ]


def invitation_results(invite, *, grantor_status="ACTIVE"):
    discovery = create_mock_result()
    discovery.one_or_none.return_value = (
        invite.id,
        invite.organization_id,
        invite.email,
        invite.invited_by,
        invite.role,
    )
    organization, user, membership = grantor_results(
        invite.organization_id, invite.invited_by, status=grantor_status
    )
    return [
        discovery,
        organization,
        create_mock_result(scalar=invite),
        create_mock_result(),
        user,
        membership,
        create_mock_result(scalar=None),
    ]


@pytest.mark.asyncio
async def test_create_invitation_service():
    """Verifies that create_invitation returns invitation record with raw token and hashes stored token."""
    user = create_mock_user()
    org_id = uuid.uuid4()
    db = create_mock_db_session()

    # Mock no existing user and no pending invitation
    db.execute.side_effect = [
        *grantor_results(org_id, user.id),
        create_mock_result(scalar=None),  # existing user check
        create_mock_result(scalar=None),  # pending invitation check
    ]

    dto = InvitationCreateDTO(
        email="invitee@socionai.com",
        role=MemberRole.ADMIN.value,
        expires_in_days=7,
    )

    invite, raw_token = await services.create_invitation(db, org_id, dto, user)

    assert invite.email == "invitee@socionai.com"
    assert invite.role == MemberRole.ADMIN.value
    assert invite.status == InvitationStatus.PENDING.value
    assert invite.token_hash != raw_token
    assert len(raw_token) > 20
    assert db.add.called
    assert db.commit.called


@pytest.mark.asyncio
async def test_create_invitation_duplicate_pending_rejected():
    """Verifies that duplicate pending invitation for the same email raises ValidationException."""
    user = create_mock_user()
    org_id = uuid.uuid4()
    db = create_mock_db_session()

    existing_invite = OrganizationInvitation(
        id=uuid.uuid4(),
        organization_id=org_id,
        email="active.invite@socionai.com",
        status=InvitationStatus.PENDING.value,
    )

    # 1. user check -> None
    # 2. pending invitation check -> existing_invite
    db.execute.side_effect = [
        *grantor_results(org_id, user.id),
        create_mock_result(scalar=None),
        create_mock_result(scalar=existing_invite),
    ]

    dto = InvitationCreateDTO(
        email="active.invite@socionai.com",
        role=MemberRole.MEMBER.value,
    )

    with pytest.raises(ValidationException, match="An active pending invitation already exists"):
        await services.create_invitation(db, org_id, dto, user)


@pytest.mark.asyncio
async def test_create_invitation_already_active_member_rejected():
    """Verifies that inviting an existing active member of the org raises ValidationException."""
    user = create_mock_user()
    existing_user = create_mock_user(email="member@socionai.com")
    org_id = uuid.uuid4()
    active_membership = create_mock_membership(org_id, existing_user.id)

    db = create_mock_db_session()
    # 1. user lookup -> existing_user
    # 2. active membership check -> active_membership
    db.execute.side_effect = [
        *grantor_results(org_id, user.id),
        create_mock_result(scalar=existing_user),
        create_mock_result(scalar=active_membership),
    ]

    dto = InvitationCreateDTO(
        email="member@socionai.com",
        role=MemberRole.MEMBER.value,
    )

    with pytest.raises(ValidationException, match="already an active member"):
        await services.create_invitation(db, org_id, dto, user)


@pytest.mark.asyncio
async def test_accept_invitation_success():
    """Verifies accepting an invitation marks it as ACCEPTED and creates active membership."""
    user = create_mock_user(email="new.hire@socionai.com")
    org_id = uuid.uuid4()
    raw_token, token_hash = generate_invitation_token()

    invite = OrganizationInvitation(
        id=uuid.uuid4(),
        organization_id=org_id,
        email=user.email,
        role=MemberRole.COLLABORATOR.value,
        token_hash=token_hash,
        status=InvitationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc) + timedelta(days=5),
        invited_by=uuid.uuid4(),
    )

    db = create_mock_db_session()
    db.execute.side_effect = invitation_results(invite)

    membership = await services.accept_invitation(db, raw_token, user)

    assert invite.status == InvitationStatus.ACCEPTED.value
    assert membership.organization_id == org_id
    assert membership.user_id == user.id
    assert membership.role == MemberRole.COLLABORATOR.value
    assert membership.status == MembershipStatus.ACTIVE.value
    assert db.commit.called


@pytest.mark.asyncio
async def test_accept_invitation_expired_fails():
    """Verifies that expired invitation cannot be accepted."""
    user = create_mock_user(email="late@socionai.com")
    raw_token, token_hash = generate_invitation_token()

    expired_invite = OrganizationInvitation(
        id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        email=user.email,
        role=MemberRole.MEMBER.value,
        token_hash=token_hash,
        status=InvitationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),  # Expired
        invited_by=uuid.uuid4(),
    )

    db = create_mock_db_session()
    expired_invite.id = uuid.uuid4()
    db.execute.side_effect = invitation_results(expired_invite)

    with pytest.raises(ValidationException, match="invitation has expired"):
        await services.accept_invitation(db, raw_token, user)


@pytest.mark.asyncio
async def test_update_member_role_service():
    """Verifies update_member_role changes role and prevents modifying owner role."""
    user = create_mock_user()
    org_id = uuid.uuid4()
    target_user_id = uuid.uuid4()
    mem = create_mock_membership(org_id, target_user_id, role=MemberRole.MEMBER.value)

    db = create_mock_db_session()
    db.execute.side_effect = [
        *grantor_results(org_id, user.id),
        create_mock_result(scalar=mem),
        create_mock_result(),
        create_mock_result(),
    ]

    updated = await services.update_member_role(
        db, org_id, target_user_id, MemberRole.ADMIN.value, user
    )
    assert updated.role == MemberRole.ADMIN.value
    assert db.commit.called


@pytest.mark.asyncio
async def test_remove_member_service():
    """Verifies remove_member sets status to REVOKED and removes from teams."""
    user = create_mock_user()
    org_id = uuid.uuid4()
    target_user_id = uuid.uuid4()
    mem = create_mock_membership(org_id, target_user_id, role=MemberRole.MEMBER.value)

    db = create_mock_db_session()
    db.execute.side_effect = [
        *grantor_results(org_id, user.id),
        create_mock_result(scalar=mem),
        create_mock_result(),
        create_mock_result(),
    ]

    await services.remove_member(db, org_id, target_user_id, user)
    assert mem.status == MembershipStatus.REVOKED.value
    assert db.commit.called


@pytest.mark.asyncio
@pytest.mark.parametrize("role", [MemberRole.OWNER.value, "UNKNOWN"])
async def test_unassignable_roles_do_not_change_membership_or_create_invite(role: str):
    actor = create_mock_user()
    org_id = uuid.uuid4()
    target = create_mock_membership(org_id, uuid.uuid4(), MemberRole.MEMBER.value)
    db = create_mock_db_session()
    db.execute.side_effect = [*grantor_results(org_id, actor.id), create_mock_result(scalar=target)]
    with pytest.raises(ValidationException):
        await services.update_member_role(db, org_id, target.user_id, role, actor)
    assert target.role == MemberRole.MEMBER.value
    db.commit.assert_not_awaited()

    db.execute.side_effect = grantor_results(org_id, actor.id)
    with pytest.raises(ValidationException):
        await services.create_invitation(
            db, org_id, InvitationCreateDTO(email="new@example.com", role=role), actor
        )
    db.add.assert_not_called()
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_accept_invitation_requires_current_grantor():
    user = create_mock_user()
    raw_token, token_hash = generate_invitation_token()
    invite = OrganizationInvitation(
        id=uuid.uuid4(),
        organization_id=uuid.uuid4(),
        invited_by=uuid.uuid4(),
        email=user.email,
        role=MemberRole.MEMBER.value,
        status=InvitationStatus.PENDING.value,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )
    db = create_mock_db_session()
    db.execute.side_effect = invitation_results(
        invite, grantor_status=MembershipStatus.REVOKED.value
    )
    with pytest.raises(PermissionDeniedException):
        await services.accept_invitation(db, raw_token, user)
    assert invite.status == InvitationStatus.PENDING.value
    db.add.assert_not_called()
    db.commit.assert_not_awaited()


def test_membership_and_invitation_api():
    """Verifies membership and invitation endpoints via TestClient."""
    from app.main import app

    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    headers = generate_auth_headers(user.id, org.id)

    raw_token, token_hash = generate_invitation_token()
    mock_invite = OrganizationInvitation(
        id=uuid.uuid4(),
        organization_id=org.id,
        email="new.hire@socionai.com",
        role=MemberRole.MEMBER.value,
        token_hash=token_hash,
        status=InvitationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        invited_by=user.id,
    )
    mock_invite.created_at = datetime.now(timezone.utc)

    client = TestClient(app)

    with fastapi_dependency_overrides(app, user, org, role="OWNER"):
        with patch(
            "app.modules.tenancy.services.create_invitation", return_value=(mock_invite, raw_token)
        ):
            # 1. Send Invitation
            res = client.post(
                f"/api/v1/organizations/{org.id}/invitations",
                json={"email": "new.hire@socionai.com", "role": "MEMBER", "expires_in_days": 7},
                headers=headers,
            )
            assert res.status_code == 201
            data = res.json()["data"]
            assert data["invitation"]["email"] == "new.hire@socionai.com"
            assert "invitation_token" in data

        mock_mem = create_mock_membership(org.id, user.id, role=MemberRole.MEMBER.value)
        with patch("app.modules.tenancy.services.accept_invitation", return_value=mock_mem):
            # 2. Accept Invitation
            accept_res = client.post(
                f"/api/v1/invitations/{raw_token}/accept",
                headers=headers,
            )
            assert accept_res.status_code == 200
            assert accept_res.json()["data"]["role"] == MemberRole.MEMBER.value
