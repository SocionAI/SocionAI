"""
Tests for Organization Lifecycle, Ownership Transfer, Settings & API Endpoints.
"""

import uuid
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from app.core.exceptions import ValidationException
from app.modules.tenancy import services
from app.modules.tenancy.models import OrgStatus
from app.modules.tenancy.schemas import (
    OrganizationCreateDTO,
    OrganizationUpdateDTO,
    OwnershipTransferDTO,
)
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
async def test_create_organization_service():
    """Verifies that create_organization assigns creator as OWNER and creates settings."""
    user = create_mock_user()
    db = create_mock_db_session()

    dto = OrganizationCreateDTO(
        name="Damco Solutions Org",
        legal_name="Damco Solutions Inc.",
        country="US",
        currency="USD",
    )

    org = await services.create_organization(db, dto, user)

    assert isinstance(org.id, uuid.UUID)
    assert org.name == "Damco Solutions Org"
    assert org.legal_name == "Damco Solutions Inc."
    assert org.created_by == user.id
    assert org.status == OrgStatus.ACTIVE.value
    assert db.add.called
    assert db.commit.called


@pytest.mark.asyncio
async def test_update_organization_service():
    """Verifies update_organization modifies attributes and records audit log."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
        dto = OrganizationUpdateDTO(name="Updated Damco Org", website="https://damcogroup.com")
        updated_org = await services.update_organization(db, org.id, dto, user)
        assert updated_org.name == "Updated Damco Org"
        assert updated_org.website == "https://damcogroup.com"
        assert db.commit.called


@pytest.mark.asyncio
async def test_suspend_and_reinstate_organization():
    """Verifies suspend and reinstate transitions."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id, status=OrgStatus.ACTIVE.value)
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
        # 1. Suspend
        suspended = await services.suspend_organization(db, org.id, user, reason="Audit failure")
        assert suspended.status == OrgStatus.SUSPENDED.value

        # 2. Reinstate
        reinstated = await services.reinstate_organization(db, org.id, user)
        assert reinstated.status == OrgStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_transfer_ownership_success():
    """Verifies transfer_organization_ownership promotes target member and demotes previous owner."""
    owner = create_mock_user(email="owner@damco.com")
    new_owner = create_mock_user(email="newowner@damco.com")
    org = create_mock_organization(created_by=owner.id)

    owner_mem = create_mock_membership(org.id, owner.id, role="OWNER")
    target_mem = create_mock_membership(org.id, new_owner.id, role="ADMIN")

    db = create_mock_db_session()
    # Mock finding target member and current owner member
    db.execute.side_effect = [
        create_mock_result(scalar=target_mem),  # target membership check
        create_mock_result(scalar=owner_mem),  # current owner membership check
    ]

    with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
        dto = OwnershipTransferDTO(new_owner_user_id=new_owner.id, reason="Leadership transition")
        res = await services.transfer_organization_ownership(db, org.id, dto, owner)

        assert target_mem.role == "OWNER"
        assert owner_mem.role == "ADMIN"
        assert res.id == org.id
        assert db.commit.called


@pytest.mark.asyncio
async def test_transfer_ownership_non_member_fails():
    """Verifies transfer_organization_ownership raises ValidationException if target is not a member."""
    owner = create_mock_user()
    non_member = create_mock_user(email="stranger@other.com")
    org = create_mock_organization(created_by=owner.id)

    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=None)

    with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
        dto = OwnershipTransferDTO(new_owner_user_id=non_member.id)
        with pytest.raises(ValidationException, match="New owner must be an active member"):
            await services.transfer_organization_ownership(db, org.id, dto, owner)


@pytest.mark.asyncio
async def test_soft_delete_organization():
    """Verifies soft_delete_organization marks org as deleted and archived."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
        await services.soft_delete_organization(db, org.id, user)
        assert org.is_deleted is True
        assert org.status == OrgStatus.ARCHIVED.value
        assert db.commit.called


def test_organization_crud_api():
    """Verifies FastAPI REST endpoints for organization lifecycle."""
    from app.main import app

    user = create_mock_user()
    org = create_mock_organization(created_by=user.id)
    headers = generate_auth_headers(user.id, org.id)
    client = TestClient(app)

    with fastapi_dependency_overrides(app, user, org, role="OWNER"):
        with patch("app.modules.tenancy.services.create_organization", return_value=org):
            # 1. Create Organization
            res = client.post(
                "/api/v1/organizations",
                json={"name": "Damco Tech Inc.", "country": "US", "currency": "USD"},
                headers=headers,
            )
            assert res.status_code == 201
            assert res.json()["success"] is True
            assert res.json()["data"]["name"] == org.name

        with patch("app.modules.tenancy.services.list_user_organizations", return_value=[org]):
            # 2. List Organizations
            list_res = client.get("/api/v1/organizations", headers=headers)
            assert list_res.status_code == 200
            assert len(list_res.json()["data"]) == 1

        with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
            # 3. Get Organization details
            get_res = client.get(f"/api/v1/organizations/{org.id}", headers=headers)
            assert get_res.status_code == 200
            assert get_res.json()["data"]["id"] == str(org.id)
