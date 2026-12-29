"""
Tests for Agency Profiles, Client Invitations, Access Delegation & Revocation.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from app.core.exceptions import ValidationException
from app.modules.tenancy import services
from app.modules.tenancy.models import (
    AccessRequestStatus,
    AgencyAccessRequest,
    AgencyClientRelationship,
    AgencyProfile,
    OrgType,
    RelationshipStatus,
)
from app.modules.tenancy.schemas import (
    AgencyAccessRequestApproveDTO,
    AgencyAccessRequestCreateDTO,
    AgencyAccessRequestRejectDTO,
    AgencyEmployeeAssignDTO,
    AgencyProfileCreateDTO,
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
async def test_create_agency_profile_service():
    """Verifies that create_agency_profile updates org type and creates profile."""
    user = create_mock_user()
    org = create_mock_organization(created_by=user.id, org_type=OrgType.STANDARD.value)
    db = create_mock_db_session()

    with patch("app.modules.tenancy.services.get_organization_by_id", return_value=org):
        db.execute.return_value = create_mock_result(scalar=None)

        dto = AgencyProfileCreateDTO(
            organization_id=org.id,
            specialties=["Omnichannel Marketing", "Reputation Management"],
        )

        profile = await services.create_agency_profile(db, dto, user)

        assert org.org_type == OrgType.AGENCY.value
        assert profile.organization_id == org.id
        assert "Omnichannel Marketing" in profile.specialties
        assert db.add.called
        assert db.commit.called


@pytest.mark.asyncio
async def test_request_agency_access_self_request_rejected():
    """Verifies that an agency cannot request access to its own organization."""
    user = create_mock_user()
    agency_org_id = uuid.uuid4()
    db = create_mock_db_session()

    dto = AgencyAccessRequestCreateDTO(
        client_org_id=agency_org_id,
        requested_permissions=["posts:publish"],
    )

    with pytest.raises(ValidationException, match="cannot request access to itself"):
        await services.request_agency_access(db, agency_org_id, dto, user)


@pytest.mark.asyncio
async def test_request_agency_access_success():
    """Verifies agency submitting access request to client organization."""
    user = create_mock_user()
    agency_org = create_mock_organization(name="SocionAI Agency")
    client_org = create_mock_organization(name="Acme Corp Client")
    db = create_mock_db_session()

    with patch(
        "app.modules.tenancy.services.get_organization_by_id", side_effect=[agency_org, client_org]
    ):
        db.execute.return_value = create_mock_result(scalar=None)

        dto = AgencyAccessRequestCreateDTO(
            client_org_id=client_org.id,
            requested_permissions=["posts:publish", "analytics:view"],
        )

        req = await services.request_agency_access(db, agency_org.id, dto, user)

        assert req.agency_org_id == agency_org.id
        assert req.client_org_id == client_org.id
        assert req.status == AccessRequestStatus.PENDING.value
        assert "posts:publish" in req.requested_permissions
        assert db.add.called
        assert db.commit.called


@pytest.mark.asyncio
async def test_approve_agency_access_request_establishes_relationship():
    """
    Verifies that client approval of an access request establishes
    an explicit, permission-bounded AgencyClientRelationship.
    """
    user = create_mock_user()
    agency_org_id = uuid.uuid4()
    client_org_id = uuid.uuid4()
    request_id = uuid.uuid4()
    restricted_biz_id = uuid.uuid4()

    access_request = AgencyAccessRequest(
        id=request_id,
        agency_org_id=agency_org_id,
        client_org_id=client_org_id,
        requested_by=uuid.uuid4(),
        status=AccessRequestStatus.PENDING.value,
        requested_permissions=["posts:publish", "billing:view"],
    )

    db = create_mock_db_session()

    # 1st query: find access request
    # 2nd query: find existing relationship -> None
    db.execute.side_effect = [
        create_mock_result(scalar=access_request),
        create_mock_result(scalar=None),
    ]

    dto = AgencyAccessRequestApproveDTO(
        granted_permissions=["posts:publish"],  # Note: billing:view withheld by client
        restricted_business_ids=[restricted_biz_id],
    )

    rel = await services.approve_agency_access_request(db, client_org_id, request_id, dto, user)

    assert access_request.status == AccessRequestStatus.APPROVED.value
    assert access_request.responded_by == user.id
    assert rel.agency_org_id == agency_org_id
    assert rel.client_org_id == client_org_id
    assert rel.status == RelationshipStatus.ACTIVE.value
    assert rel.granted_permissions == ["posts:publish"]
    assert restricted_biz_id in rel.restricted_business_ids
    assert db.add.called
    assert db.commit.called


@pytest.mark.asyncio
async def test_reject_agency_access_request():
    """Verifies client rejection of an agency access request."""
    user = create_mock_user()
    client_org_id = uuid.uuid4()
    request_id = uuid.uuid4()

    access_request = AgencyAccessRequest(
        id=request_id,
        agency_org_id=uuid.uuid4(),
        client_org_id=client_org_id,
        requested_by=uuid.uuid4(),
        status=AccessRequestStatus.PENDING.value,
    )

    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=access_request)

    dto = AgencyAccessRequestRejectDTO(rejection_reason="Duplicate request")
    rejected_req = await services.reject_agency_access_request(
        db, client_org_id, request_id, dto, user
    )

    assert rejected_req.status == AccessRequestStatus.REJECTED.value
    assert rejected_req.rejection_reason == "Duplicate request"
    assert db.commit.called


@pytest.mark.asyncio
async def test_assign_agency_employee_success():
    """Verifies assigning an agency employee to an active client relationship."""
    agency_admin = create_mock_user()
    employee_user_id = uuid.uuid4()
    agency_org_id = uuid.uuid4()
    client_org_id = uuid.uuid4()
    rel_id = uuid.uuid4()

    relationship = AgencyClientRelationship(
        id=rel_id,
        agency_org_id=agency_org_id,
        client_org_id=client_org_id,
        status=RelationshipStatus.ACTIVE.value,
        granted_permissions=["posts:publish"],
    )

    agency_membership = create_mock_membership(agency_org_id, employee_user_id)

    db = create_mock_db_session()
    # 1st query: find relationship
    # 2nd query: verify employee belongs to agency
    # 3rd query: check duplicate assignment -> None
    db.execute.side_effect = [
        create_mock_result(scalar=relationship),
        create_mock_result(scalar=agency_membership),
        create_mock_result(scalar=None),
    ]

    dto = AgencyEmployeeAssignDTO(
        agency_user_id=employee_user_id,
        assigned_role="COLLABORATOR",
    )

    assign = await services.assign_agency_employee(db, agency_org_id, rel_id, dto, agency_admin)

    assert assign.relationship_id == rel_id
    assert assign.agency_user_id == employee_user_id
    assert assign.assigned_role == "COLLABORATOR"
    assert assign.assigned_by == agency_admin.id
    assert db.add.called
    assert db.commit.called


@pytest.mark.asyncio
async def test_assign_agency_employee_not_in_agency_rejected():
    """Verifies that assigning a non-agency user to a client relationship is rejected."""
    agency_admin = create_mock_user()
    foreign_user_id = uuid.uuid4()
    agency_org_id = uuid.uuid4()
    rel_id = uuid.uuid4()

    relationship = AgencyClientRelationship(
        id=rel_id,
        agency_org_id=agency_org_id,
        client_org_id=uuid.uuid4(),
        status=RelationshipStatus.ACTIVE.value,
    )

    db = create_mock_db_session()
    # 1st query: find relationship
    # 2nd query: verify membership in agency -> None
    db.execute.side_effect = [
        create_mock_result(scalar=relationship),
        create_mock_result(scalar=None),
    ]

    dto = AgencyEmployeeAssignDTO(agency_user_id=foreign_user_id)

    with pytest.raises(ValidationException, match="must be an active member of this agency"):
        await services.assign_agency_employee(db, agency_org_id, rel_id, dto, agency_admin)


@pytest.mark.asyncio
async def test_revoke_agency_client_relationship():
    """Verifies client revocation of agency access."""
    user = create_mock_user()
    client_org_id = uuid.uuid4()
    agency_org_id = uuid.uuid4()

    relationship = AgencyClientRelationship(
        id=uuid.uuid4(),
        agency_org_id=agency_org_id,
        client_org_id=client_org_id,
        status=RelationshipStatus.ACTIVE.value,
    )

    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=relationship)

    await services.revoke_agency_client_relationship(db, client_org_id, agency_org_id, user)

    assert relationship.status == RelationshipStatus.REVOKED.value
    assert db.commit.called


def test_agency_api_endpoints():
    """Verifies HTTP endpoints for agency lifecycle and delegation."""
    from app.main import app

    user = create_mock_user()
    agency_org = create_mock_organization(
        name="Digital Agency Partner",
        created_by=user.id,
        org_type=OrgType.AGENCY.value,
    )
    client_org = create_mock_organization(name="Client Store Inc.")
    headers = generate_auth_headers(user.id, agency_org.id)

    client = TestClient(app)

    with fastapi_dependency_overrides(app, user, agency_org, role="OWNER"):
        # 1. Register Agency Profile
        mock_profile = AgencyProfile(
            id=uuid.uuid4(),
            organization_id=agency_org.id,
            specialties=["Performance", "SEO"],
        )
        mock_profile.is_verified = True
        mock_profile.created_at = datetime.now(timezone.utc)
        with patch("app.modules.tenancy.services.create_agency_profile", return_value=mock_profile):
            res = client.post(
                "/api/v1/agencies",
                json={"organization_id": str(agency_org.id), "specialties": ["Performance", "SEO"]},
                headers=headers,
            )
            assert res.status_code == 201
            body = res.json()
            assert body["success"] is True
            assert body["data"]["organization_id"] == str(agency_org.id)

        # 2. Request Client Access
        mock_req = AgencyAccessRequest(
            id=uuid.uuid4(),
            agency_org_id=agency_org.id,
            client_org_id=client_org.id,
            requested_by=user.id,
            requested_permissions=["posts:publish"],
            status=AccessRequestStatus.PENDING.value,
        )
        mock_req.created_at = datetime.now(timezone.utc)
        with patch("app.modules.tenancy.services.request_agency_access", return_value=mock_req):
            res = client.post(
                f"/api/v1/agencies/{agency_org.id}/access-requests",
                json={
                    "client_org_id": str(client_org.id),
                    "requested_permissions": ["posts:publish"],
                },
                headers=headers,
            )
            assert res.status_code == 201
            assert res.json()["success"] is True

        # 3. Client Approves Access
        mock_rel = AgencyClientRelationship(
            id=uuid.uuid4(),
            agency_org_id=agency_org.id,
            client_org_id=client_org.id,
            granted_permissions=["posts:publish"],
            status=RelationshipStatus.ACTIVE.value,
        )
        mock_rel.restricted_business_ids = []
        mock_rel.created_at = datetime.now(timezone.utc)
        with patch(
            "app.modules.tenancy.services.approve_agency_access_request", return_value=mock_rel
        ):
            res = client.post(
                f"/api/v1/organizations/{client_org.id}/agency-requests/{mock_req.id}/approve",
                json={"granted_permissions": ["posts:publish"]},
                headers=headers,
            )
            assert res.status_code == 200
            assert res.json()["success"] is True
            assert res.json()["data"]["status"] == "ACTIVE"

        # 4. Client Revokes Agency Relationship
        with patch("app.modules.tenancy.services.revoke_agency_client_relationship") as mock_revoke:
            res = client.delete(
                f"/api/v1/organizations/{client_org.id}/agencies/{agency_org.id}",
                headers=headers,
            )
            assert res.status_code == 200
            assert res.json()["success"] is True
            assert mock_revoke.called
