"""
RESTful Endpoints for Organizations, Memberships, Invitations, Teams, and Agencies.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PermissionDeniedException
from app.core.database import get_db_session
from app.core.tenancy import (
    TenantContext,
    get_current_tenant_context,
    get_current_user,
    require_permission,
    require_platform_admin,
)
from app.modules.identity.models import User
from app.modules.tenancy import services
from app.modules.tenancy.schemas import (
    AgencyAccessRequestApproveDTO,
    AgencyAccessRequestCreateDTO,
    AgencyAccessRequestRejectDTO,
    AgencyAccessRequestResponseDTO,
    AgencyClientRelationshipResponseDTO,
    AgencyEmployeeAssignDTO,
    AgencyEmployeeAssignmentResponseDTO,
    AgencyProfileCreateDTO,
    AgencyProfileResponseDTO,
    AuditLogResponseDTO,
    InvitationCreatedResultDTO,
    InvitationCreateDTO,
    InvitationResponseDTO,
    MembershipResponseDTO,
    MembershipUpdateRoleDTO,
    OrganizationCreateDTO,
    OrganizationResponseDTO,
    OrganizationUpdateDTO,
    OwnershipTransferDTO,
    TeamCreateDTO,
    TeamMemberAssignDTO,
    TeamResponseDTO,
)

router = APIRouter(tags=["Multi-Tenant Organizations"])


# ── Organization Lifecycle Endpoints ──────────────────────────────────────────
@router.post(
    "/organizations",
    response_model=StandardResponseEnvelope[OrganizationResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Organization",
)
async def create_organization_endpoint(
    dto: OrganizationCreateDTO,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OrganizationResponseDTO]:
    """Creates a new organization tenant boundary and grants caller OWNER role."""
    org = await services.create_organization(db, dto, current_user)
    return StandardResponseEnvelope(
        data=OrganizationResponseDTO.model_validate(org),
        meta={"organization_id": str(org.id)},
    )


@router.get(
    "/organizations",
    response_model=StandardResponseEnvelope[list[OrganizationResponseDTO]],
    summary="List Accessible Organizations",
)
async def list_organizations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[OrganizationResponseDTO]]:
    """Lists all organizations where current user has an active membership."""
    orgs = await services.list_user_organizations(db, current_user.id)
    return StandardResponseEnvelope(
        data=[OrganizationResponseDTO.model_validate(o) for o in orgs],
        meta={"total": len(orgs)},
    )


@router.get(
    "/admin/organizations",
    response_model=StandardResponseEnvelope[list[OrganizationResponseDTO]],
    summary="List All Platform Organizations (Admin)",
)
async def list_admin_organizations_endpoint(
    admin_user: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    params: Annotated[ListQueryParams, Depends(get_list_query_params)],
) -> StandardResponseEnvelope[list[OrganizationResponseDTO]]:
    """Lists non-deleted organizations for platform governance (paginated, newest first)."""
    offset = (params.page - 1) * params.page_size
    orgs = await services.list_all_organizations(
        db,
        limit=params.page_size,
        offset=offset,
        search=params.search,
    )
    return StandardResponseEnvelope(
        data=[OrganizationResponseDTO.model_validate(o) for o in orgs],
        meta={
            "total": len(orgs),
            "page": params.page,
            "page_size": params.page_size,
            "actor_id": str(admin_user.id),
        },
    )


@router.get(
    "/organizations/{organization_id}",
    response_model=StandardResponseEnvelope[OrganizationResponseDTO],
    summary="Get Organization Details",
)
async def get_organization_endpoint(
    organization_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OrganizationResponseDTO]:
    """Retrieves organization details for authorized member."""
    org = await services.get_organization_by_id(db, organization_id)
    return StandardResponseEnvelope(
        data=OrganizationResponseDTO.model_validate(org),
    )


@router.patch(
    "/organizations/{organization_id}",
    response_model=StandardResponseEnvelope[OrganizationResponseDTO],
    summary="Update Organization Details",
)
async def update_organization_endpoint(
    organization_id: uuid.UUID,
    dto: OrganizationUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_UPDATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OrganizationResponseDTO]:
    """Updates organization profile settings."""
    org = await services.update_organization(db, organization_id, dto, tenant_context.user)
    return StandardResponseEnvelope(
        data=OrganizationResponseDTO.model_validate(org),
    )


@router.post(
    "/organizations/{organization_id}/suspend",
    response_model=StandardResponseEnvelope[OrganizationResponseDTO],
    summary="Suspend Organization",
)
async def suspend_organization_endpoint(
    organization_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OrganizationResponseDTO]:
    """Suspends an organization (callable by org OWNER or platform admin)."""
    await services.ensure_org_owner_or_platform_admin(db, organization_id, current_user)
    org = await services.suspend_organization(db, organization_id, current_user)
    return StandardResponseEnvelope(
        data=OrganizationResponseDTO.model_validate(org),
    )


@router.post(
    "/organizations/{organization_id}/reinstate",
    response_model=StandardResponseEnvelope[OrganizationResponseDTO],
    summary="Reinstate Organization",
)
async def reinstate_organization_endpoint(
    organization_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OrganizationResponseDTO]:
    """Reinstates a suspended organization (callable by org OWNER or platform admin)."""
    await services.ensure_org_owner_or_platform_admin(db, organization_id, current_user)
    org = await services.reinstate_organization(db, organization_id, current_user)
    return StandardResponseEnvelope(
        data=OrganizationResponseDTO.model_validate(org),
    )


@router.post(
    "/organizations/{organization_id}/transfer-ownership",
    response_model=StandardResponseEnvelope[OrganizationResponseDTO],
    summary="Transfer Organization Ownership",
)
async def transfer_ownership_endpoint(
    organization_id: uuid.UUID,
    dto: OwnershipTransferDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_TRANSFER_OWNERSHIP.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OrganizationResponseDTO]:
    """Transfers primary organization ownership to another active member."""
    org = await services.transfer_organization_ownership(
        db, organization_id, dto, tenant_context.user
    )
    return StandardResponseEnvelope(
        data=OrganizationResponseDTO.model_validate(org),
    )


@router.delete(
    "/organizations/{organization_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Soft Delete Organization",
)
async def delete_organization_endpoint(
    organization_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_DELETE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Soft deletes and archives an organization."""
    await services.soft_delete_organization(db, organization_id, tenant_context.user)
    return StandardResponseEnvelope(
        data={"message": f"Organization {organization_id} successfully archived."},
    )


# ── Membership Endpoints ───────────────────────────────────────────────────────
@router.get(
    "/organizations/{organization_id}/members",
    response_model=StandardResponseEnvelope[list[MembershipResponseDTO]],
    summary="List Organization Members",
)
async def list_members_endpoint(
    organization_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.MEMBERS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[MembershipResponseDTO]]:
    """Lists all members and their roles within an organization."""
    members = await services.list_organization_members(db, organization_id)
    dto_list = [
        MembershipResponseDTO(
            id=mem.id,
            organization_id=mem.organization_id,
            user_id=u.id,
            user_email=u.email,
            user_full_name=u.full_name,
            role=mem.role,
            status=mem.status,
            created_at=mem.created_at,
        )
        for mem, u in members
    ]
    return StandardResponseEnvelope(data=dto_list, meta={"total": len(dto_list)})


@router.patch(
    "/organizations/{organization_id}/members/{user_id}",
    response_model=StandardResponseEnvelope[MembershipResponseDTO],
    summary="Update Member Role",
)
async def update_member_role_endpoint(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    dto: MembershipUpdateRoleDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.MEMBERS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MembershipResponseDTO]:
    """Updates member role within the organization."""
    mem = await services.update_member_role(
        db, organization_id, user_id, dto.role, tenant_context.user
    )
    return StandardResponseEnvelope(
        data=MembershipResponseDTO(
            id=mem.id,
            organization_id=mem.organization_id,
            user_id=mem.user_id,
            role=mem.role,
            status=mem.status,
            created_at=mem.created_at,
        ),
    )


@router.delete(
    "/organizations/{organization_id}/members/{user_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Remove Organization Member",
)
async def remove_member_endpoint(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.MEMBERS_REMOVE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Removes a member from an organization."""
    await services.remove_member(db, organization_id, user_id, tenant_context.user)
    return StandardResponseEnvelope(
        data={"message": f"User {user_id} removed from organization."},
    )


# ── Invitation Endpoints ───────────────────────────────────────────────────────
@router.post(
    "/organizations/{organization_id}/invitations",
    response_model=StandardResponseEnvelope[InvitationCreatedResultDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Invite User to Organization",
)
async def invite_user_endpoint(
    organization_id: uuid.UUID,
    dto: InvitationCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.MEMBERS_INVITE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InvitationCreatedResultDTO]:
    """Creates a cryptographically secure hashed invitation token."""
    invite, raw_token = await services.create_invitation(
        db, organization_id, dto, tenant_context.user
    )
    return StandardResponseEnvelope(
        data=InvitationCreatedResultDTO(
            invitation=InvitationResponseDTO.model_validate(invite),
            invitation_token=raw_token,
        ),
    )


@router.get(
    "/organizations/{organization_id}/invitations",
    response_model=StandardResponseEnvelope[list[InvitationResponseDTO]],
    summary="List Pending Invitations",
)
async def list_invitations_endpoint(
    organization_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.MEMBERS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InvitationResponseDTO]]:
    """Lists pending invitations for an organization."""
    invites = await services.list_pending_invitations(db, organization_id)
    return StandardResponseEnvelope(
        data=[InvitationResponseDTO.model_validate(i) for i in invites],
        meta={"total": len(invites)},
    )


@router.post(
    "/invitations/{token}/accept",
    response_model=StandardResponseEnvelope[MembershipResponseDTO],
    summary="Accept Organization Invitation",
)
async def accept_invitation_endpoint(
    token: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MembershipResponseDTO]:
    """Accepts single-use invitation token and activates membership."""
    mem = await services.accept_invitation(db, token, current_user)
    return StandardResponseEnvelope(
        data=MembershipResponseDTO(
            id=mem.id,
            organization_id=mem.organization_id,
            user_id=mem.user_id,
            role=mem.role,
            status=mem.status,
            created_at=mem.created_at,
        ),
    )


@router.post(
    "/invitations/{token}/reject",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Reject Organization Invitation",
)
async def reject_invitation_endpoint(
    token: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Rejects an invitation."""
    await services.reject_invitation(db, token, current_user)
    return StandardResponseEnvelope(data={"message": "Invitation rejected."})


@router.post(
    "/organizations/{organization_id}/invitations/{invite_id}/revoke",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Revoke Pending Invitation",
)
async def revoke_invitation_endpoint(
    organization_id: uuid.UUID,
    invite_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.MEMBERS_INVITE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Revokes a pending invitation."""
    await services.revoke_invitation(db, organization_id, invite_id, tenant_context.user)
    return StandardResponseEnvelope(data={"message": "Invitation revoked."})


# ── Team Endpoints ─────────────────────────────────────────────────────────────
@router.post(
    "/organizations/{organization_id}/teams",
    response_model=StandardResponseEnvelope[TeamResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Team / Department",
)
async def create_team_endpoint(
    organization_id: uuid.UUID,
    dto: TeamCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.TEAMS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TeamResponseDTO]:
    """Creates a team scoped to an organization."""
    team = await services.create_team(db, organization_id, dto, tenant_context.user)
    return StandardResponseEnvelope(
        data=TeamResponseDTO.model_validate(team),
    )


@router.get(
    "/organizations/{organization_id}/teams",
    response_model=StandardResponseEnvelope[list[TeamResponseDTO]],
    summary="List Organization Teams",
)
async def list_teams_endpoint(
    organization_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.TEAMS_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[TeamResponseDTO]]:
    """Lists all teams with member counts."""
    team_tuples = await services.list_organization_teams(db, organization_id)
    dto_list = [
        TeamResponseDTO(
            id=t.id,
            organization_id=t.organization_id,
            name=t.name,
            department=t.department,
            description=t.description,
            team_lead_id=t.team_lead_id,
            created_at=t.created_at,
            member_count=count,
        )
        for t, count in team_tuples
    ]
    return StandardResponseEnvelope(data=dto_list, meta={"total": len(dto_list)})


@router.post(
    "/organizations/{organization_id}/teams/{team_id}/members",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Assign Team Member",
)
async def assign_team_member_endpoint(
    organization_id: uuid.UUID,
    team_id: uuid.UUID,
    dto: TeamMemberAssignDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.TEAMS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Assigns an active organization member to a team. Cross-organization assignment is strictly blocked."""
    await services.assign_team_member(
        db, organization_id, team_id, dto.user_id, tenant_context.user
    )
    return StandardResponseEnvelope(
        data={"message": f"User {dto.user_id} assigned to team {team_id}."}
    )


@router.delete(
    "/organizations/{organization_id}/teams/{team_id}/members/{user_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Remove Team Member",
)
async def remove_team_member_endpoint(
    organization_id: uuid.UUID,
    team_id: uuid.UUID,
    user_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.TEAMS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Removes a user from a team."""
    await services.remove_team_member(db, organization_id, team_id, user_id, tenant_context.user)
    return StandardResponseEnvelope(
        data={"message": f"User {user_id} removed from team {team_id}."}
    )


# ── Agency & Client Relationship Endpoints ─────────────────────────────────────
@router.post(
    "/agencies",
    response_model=StandardResponseEnvelope[AgencyProfileResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Register Agency Profile",
)
async def create_agency_profile_endpoint(
    dto: AgencyProfileCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_UPDATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AgencyProfileResponseDTO]:
    """Registers organization as an Agency."""
    profile = await services.create_agency_profile(db, dto, tenant_context.user)
    return StandardResponseEnvelope(data=AgencyProfileResponseDTO.model_validate(profile))


@router.post(
    "/agencies/{agency_org_id}/access-requests",
    response_model=StandardResponseEnvelope[AgencyAccessRequestResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Agency Requests Client Access",
)
async def request_agency_access_endpoint(
    agency_org_id: uuid.UUID,
    dto: AgencyAccessRequestCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AGENCY_REQUEST.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AgencyAccessRequestResponseDTO]:
    """Submits request from agency to manage a client organization."""
    req = await services.request_agency_access(db, agency_org_id, dto, tenant_context.user)
    return StandardResponseEnvelope(data=AgencyAccessRequestResponseDTO.model_validate(req))


@router.post(
    "/organizations/{organization_id}/agency-requests/{request_id}/approve",
    response_model=StandardResponseEnvelope[AgencyClientRelationshipResponseDTO],
    summary="Client Approves Agency Access",
)
async def approve_agency_request_endpoint(
    organization_id: uuid.UUID,
    request_id: uuid.UUID,
    dto: AgencyAccessRequestApproveDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AGENCY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AgencyClientRelationshipResponseDTO]:
    """Client organization approves access request and grants scoped permissions."""
    rel = await services.approve_agency_access_request(
        db, organization_id, request_id, dto, tenant_context.user
    )
    return StandardResponseEnvelope(data=AgencyClientRelationshipResponseDTO.model_validate(rel))


@router.post(
    "/organizations/{organization_id}/agency-requests/{request_id}/reject",
    response_model=StandardResponseEnvelope[AgencyAccessRequestResponseDTO],
    summary="Client Rejects Agency Access",
)
async def reject_agency_request_endpoint(
    organization_id: uuid.UUID,
    request_id: uuid.UUID,
    dto: AgencyAccessRequestRejectDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AGENCY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AgencyAccessRequestResponseDTO]:
    """Client organization rejects access request."""
    req = await services.reject_agency_access_request(
        db, organization_id, request_id, dto, tenant_context.user
    )
    return StandardResponseEnvelope(data=AgencyAccessRequestResponseDTO.model_validate(req))


@router.get(
    "/agencies/{agency_org_id}/clients",
    response_model=StandardResponseEnvelope[list[AgencyClientRelationshipResponseDTO]],
    summary="Agency Lists Client Organizations",
)
async def list_agency_clients_endpoint(
    agency_org_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[AgencyClientRelationshipResponseDTO]]:
    """Agency lists all authorized client relationships."""
    relationships = await services.list_agency_clients(db, agency_org_id)
    return StandardResponseEnvelope(
        data=[AgencyClientRelationshipResponseDTO.model_validate(r) for r in relationships],
        meta={"total": len(relationships)},
    )


@router.post(
    "/agencies/{agency_org_id}/clients/{relationship_id}/employees",
    response_model=StandardResponseEnvelope[AgencyEmployeeAssignmentResponseDTO],
    summary="Assign Agency Employee to Client Org",
)
async def assign_agency_employee_endpoint(
    agency_org_id: uuid.UUID,
    relationship_id: uuid.UUID,
    dto: AgencyEmployeeAssignDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AGENCY_ASSIGN.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[AgencyEmployeeAssignmentResponseDTO]:
    """Assigns an agency staff member to work on an authorized client account."""
    assign = await services.assign_agency_employee(
        db, agency_org_id, relationship_id, dto, tenant_context.user
    )
    return StandardResponseEnvelope(
        data=AgencyEmployeeAssignmentResponseDTO.model_validate(assign),
    )


@router.delete(
    "/organizations/{organization_id}/agencies/{agency_org_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Client Revokes Agency Relationship",
)
async def revoke_agency_relationship_endpoint(
    organization_id: uuid.UUID,
    agency_org_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.AGENCY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Client revokes agency access."""
    await services.revoke_agency_client_relationship(
        db, organization_id, agency_org_id, tenant_context.user
    )
    return StandardResponseEnvelope(
        data={"message": f"Access for agency {agency_org_id} has been revoked."},
    )


@router.get(
    "/organizations/{organization_id}/agency-requests",
    response_model=StandardResponseEnvelope[list[AgencyAccessRequestResponseDTO]],
    summary="List Organization Agency Access Requests",
)
async def list_agency_requests_endpoint(
    organization_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.ORG_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[AgencyAccessRequestResponseDTO]]:
    """Lists incoming and outgoing agency access requests for an organization."""
    requests = await services.list_agency_access_requests_for_org(db, organization_id)
    return StandardResponseEnvelope(
        data=[AgencyAccessRequestResponseDTO.model_validate(r) for r in requests],
        meta={"total": len(requests)},
    )


@router.get(
    "/organizations/{organization_id}/audit-logs",
    response_model=StandardResponseEnvelope[list[AuditLogResponseDTO]],
    summary="List Organization Audit Logs",
)
async def list_audit_logs_endpoint(
    organization_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_organization_id: Annotated[str | None, Header(alias="X-Organization-ID")] = None,
) -> StandardResponseEnvelope[list[AuditLogResponseDTO]]:
    """Lists immutable audit logs for the organization (org AUDIT_READ member or platform admin)."""
    if getattr(current_user, "is_platform_admin", False):
        await services.get_organization_by_id(db, organization_id)
        await db.execute(
            text("SELECT set_config('app.current_organization_id', :org_id, true);"),
            {"org_id": str(organization_id)},
        )
    else:
        tenant_context = await get_current_tenant_context(
            request=request,
            user=current_user,
            db=db,
            x_organization_id=x_organization_id,
        )
        if not tenant_context.has_permission(Permission.AUDIT_READ.value):
            raise PermissionDeniedException(Permission.AUDIT_READ.value)

    logs = await services.list_organization_audit_logs(db, organization_id)
    return StandardResponseEnvelope(
        data=[AuditLogResponseDTO.model_validate(entry) for entry in logs],
        meta={"total": len(logs)},
    )


@router.get(
    "/invitations/me",
    response_model=StandardResponseEnvelope[list[InvitationResponseDTO]],
    summary="List Pending Invitations for Current User",
)
async def list_my_invitations_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InvitationResponseDTO]]:
    """Lists active pending invitations addressed to the caller's email."""
    invites = await services.list_user_pending_invitations(db, current_user.email)
    return StandardResponseEnvelope(
        data=[InvitationResponseDTO.model_validate(i) for i in invites],
        meta={"total": len(invites)},
    )
