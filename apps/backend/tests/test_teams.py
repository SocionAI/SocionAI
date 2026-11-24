"""
Tests for Teams & Departments Management, Cross-Tenant Assignment Prevention & APIs.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from app.core.exceptions import ValidationException
from app.modules.tenancy import services
from app.modules.tenancy.models import Team
from app.modules.tenancy.schemas import TeamCreateDTO, TeamUpdateDTO
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_membership,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
    generate_auth_headers,
)


@pytest.mark.asyncio
async def test_create_team_service():
    """Verifies team creation within an organization."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    db = create_mock_db_session()

    # Mock no existing duplicate team
    db.execute.return_value = create_mock_result(scalar=None)

    dto = TeamCreateDTO(
        name="Performance Marketing",
        department="Growth",
        description="Handles paid media and acquisition.",
    )

    team = await services.create_team(db, org.id, dto, user)

    assert team.name == "Performance Marketing"
    assert team.department == "Growth"
    assert team.organization_id == org.id
    assert db.add.called
    assert db.commit.called


@pytest.mark.asyncio
async def test_create_team_duplicate_name_rejected():
    """Verifies duplicate team name within the same org is rejected."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    db = create_mock_db_session()

    existing_team = Team(organization_id=org.id, name="Marketing")
    db.execute.return_value = create_mock_result(scalar=existing_team)

    dto = TeamCreateDTO(name="Marketing")

    with pytest.raises(ValidationException, match="already exists"):
        await services.create_team(db, org.id, dto, user)


@pytest.mark.asyncio
async def test_get_and_update_team():
    """Verifies team retrieval and parameter update."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    team = Team(id=uuid.uuid4(), organization_id=org.id, name="SEO Team")
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=team)

    dto = TeamUpdateDTO(description="Updated description")
    updated = await services.update_team(db, org.id, team.id, dto, user)

    assert updated.description == "Updated description"
    assert db.commit.called


@pytest.mark.asyncio
async def test_delete_team():
    """Verifies team soft-deletion."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    team = Team(id=uuid.uuid4(), organization_id=org.id, name="PR Team")
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=team)

    await services.delete_team(db, org.id, team.id, user)
    assert team.is_deleted is True
    assert db.commit.called


@pytest.mark.asyncio
async def test_assign_team_member_cross_tenant_rejected():
    """
    CRITICAL MULTI-TENANT RULE:
    Assigning a user who is NOT a member of the organization must raise ValidationException.
    """
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    foreign_user_id = uuid.uuid4()
    team = Team(id=uuid.uuid4(), organization_id=org.id, name="DevOps")
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_team_by_id", return_value=team):
        # Mock organization membership lookup returning None (user does NOT belong to this org)
        db.execute.return_value = create_mock_result(scalar=None)

        with pytest.raises(ValidationException, match="not a member of this organization"):
            await services.assign_team_member(db, org.id, team.id, foreign_user_id, user)


@pytest.mark.asyncio
async def test_assign_team_member_success():
    """Verifies valid assignment of an active org member to a team."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    member_user_id = uuid.uuid4()
    membership = create_mock_membership(org.id, member_user_id)
    team = Team(id=uuid.uuid4(), organization_id=org.id, name="Analytics Team")
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_team_by_id", return_value=team):
        # 1st query: membership lookup -> returns active membership
        # 2nd query: team membership check -> returns None (not yet in team)
        db.execute.side_effect = [
            create_mock_result(scalar=membership),
            create_mock_result(scalar=None),
        ]

        tm = await services.assign_team_member(db, org.id, team.id, member_user_id, user)
        assert tm.team_id == team.id
        assert tm.user_id == member_user_id
        assert db.add.called
        assert db.commit.called


@pytest.mark.asyncio
async def test_remove_team_member_success():
    """Verifies removing a member from a team."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    target_user_id = uuid.uuid4()
    team = Team(id=uuid.uuid4(), organization_id=org.id, name="Support")
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_team_by_id", return_value=team):
        db.execute.return_value = create_mock_result(rowcount=1)

        await services.remove_team_member(db, org.id, team.id, target_user_id, user)
        assert db.commit.called


def test_team_api_endpoints():
    """Verifies HTTP endpoints for creating, listing, and assigning teams."""
    from app.main import app

    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    headers = generate_auth_headers(user.id, org.id)

    mock_team = Team(
        id=uuid.uuid4(),
        organization_id=org.id,
        name="Content Studio",
        department="Creative",
        description="Design and copywriting squad",
    )
    mock_team.created_at = datetime.now(timezone.utc)

    client = TestClient(app)

    with fastapi_dependency_overrides(app, user, org, role="OWNER"):
        # 1. Create Team API
        with patch("app.modules.tenancy.services.create_team", return_value=mock_team):
            res = client.post(
                f"/api/v1/organizations/{org.id}/teams",
                json={"name": "Content Studio", "department": "Creative"},
                headers=headers,
            )
            assert res.status_code == 201
            body = res.json()
            assert body["success"] is True
            assert body["data"]["name"] == "Content Studio"

        # 2. List Teams API
        with patch(
            "app.modules.tenancy.services.list_organization_teams",
            return_value=[(mock_team, 3)],
        ):
            res = client.get(
                f"/api/v1/organizations/{org.id}/teams",
                headers=headers,
            )
            assert res.status_code == 200
            body = res.json()
            assert body["success"] is True
            assert len(body["data"]) == 1
            assert body["data"][0]["member_count"] == 3

        # 3. Assign Member API
        target_user_id = str(uuid.uuid4())
        with patch("app.modules.tenancy.services.assign_team_member") as mock_assign:
            res = client.post(
                f"/api/v1/organizations/{org.id}/teams/{mock_team.id}/members",
                json={"user_id": target_user_id},
                headers=headers,
            )
            assert res.status_code == 200
            assert res.json()["success"] is True
            assert mock_assign.called

        # 4. Remove Member API
        with patch("app.modules.tenancy.services.remove_team_member") as mock_rm:
            res = client.delete(
                f"/api/v1/organizations/{org.id}/teams/{mock_team.id}/members/{target_user_id}",
                headers=headers,
            )
            assert res.status_code == 200
            assert res.json()["success"] is True
            assert mock_rm.called
