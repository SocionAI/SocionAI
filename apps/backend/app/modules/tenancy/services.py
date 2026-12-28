"""
Tenancy Business Services: Organizations, Memberships, Invitations, Teams, Agencies & Audit.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.core.authorization import Permission, PermissionDeniedException
from app.core.database import bind_organization_context
from app.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from app.core.security import generate_invitation_token, hash_token
from app.modules.identity.models import User
from app.modules.tenancy.grant_policy import require_member_authority, require_role_grant
from app.modules.tenancy.models import (
    AccessRequestStatus,
    AgencyAccessRequest,
    AgencyClientRelationship,
    AgencyEmployeeAssignment,
    AgencyProfile,
    InvitationStatus,
    MemberRole,
    MembershipStatus,
    Organization,
    OrganizationAuditLog,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationOwnershipHistory,
    OrganizationSettings,
    OrgStatus,
    OrgType,
    RelationshipStatus,
    Team,
    TeamMembership,
)
from app.modules.tenancy.schemas import (
    AgencyAccessRequestApproveDTO,
    AgencyAccessRequestCreateDTO,
    AgencyAccessRequestRejectDTO,
    AgencyEmployeeAssignDTO,
    AgencyProfileCreateDTO,
    InvitationCreateDTO,
    OrganizationCreateDTO,
    OrganizationUpdateDTO,
    OwnershipTransferDTO,
    TeamCreateDTO,
    TeamUpdateDTO,
)


async def _bind_organization_transaction(db: AsyncSession, organization_id: uuid.UUID) -> None:
    """Bind a trusted organization for the current transaction and later session work."""
    await bind_organization_context(db, organization_id)


async def _lock_active_organization(db: AsyncSession, org_id: uuid.UUID) -> Organization:
    """Serialize grant writes on the organization before locking child rows.

    NO KEY UPDATE still allows ordinary foreign-key references to this organization.
    Refresh ORM state since authorization dependencies may have read it before the lock.
    """
    stmt = (
        select(Organization)
        .where(Organization.id == org_id, Organization.is_deleted.is_(False))
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    org = (await db.execute(stmt)).scalar_one_or_none()
    if org is None or org.status != OrgStatus.ACTIVE.value:
        raise ValidationException("Organization is no longer active.")
    return org


async def _lock_membership(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID
) -> OrganizationMembership | None:
    stmt = (
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == user_id,
        )
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def _lock_grantor(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID
) -> OrganizationMembership | None:
    # The recipient authenticates acceptance, but the issuer must still be an active user.
    # FOR SHARE prevents account-state updates until the grant commits.
    user_stmt = (
        select(User.id)
        .where(User.id == user_id, User.is_active.is_(True), User.is_deleted.is_(False))
        .with_for_update(read=True)
    )
    if (await db.execute(user_stmt)).scalar_one_or_none() is None:
        return None
    return await _lock_membership(db, org_id, user_id)


# ── Audit Service Helper ───────────────────────────────────────────────────────
async def record_audit_log(
    db: AsyncSession,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    payload: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> OrganizationAuditLog:
    """Creates an immutable audit log record for an administrative action."""
    log = OrganizationAuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=payload or {},
        ip_address=ip_address,
    )
    db.add(log)
    return log


# ── Organization Lifecycle Services ───────────────────────────────────────────
async def create_organization(
    db: AsyncSession,
    dto: OrganizationCreateDTO,
    creator: User,
    *,
    commit: bool = True,
) -> Organization:
    """Creates a new organization and assigns the creator as OWNER."""
    org = Organization(
        name=dto.name,
        legal_name=dto.legal_name,
        org_type=dto.org_type,
        tax_id=dto.tax_id,
        website=dto.website,
        primary_email=dto.primary_email,
        primary_phone=dto.primary_phone,
        country=dto.country,
        timezone=dto.timezone,
        default_language=dto.default_language,
        currency=dto.currency,
        address=dto.address,
        status=OrgStatus.ACTIVE.value,
        created_by=creator.id,
    )
    db.add(org)
    await db.flush()
    # This new boundary is server generated; public registration has no prior membership.
    await _bind_organization_transaction(db, org.id)

    # Create default settings
    settings = OrganizationSettings(
        organization_id=org.id,
        settings_data={},
    )
    db.add(settings)

    # Assign creator as OWNER
    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=creator.id,
        role=MemberRole.OWNER.value,
        status=MembershipStatus.ACTIVE.value,
    )
    db.add(membership)

    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=creator.id,
        action="organization:created",
        resource_type="organization",
        resource_id=str(org.id),
        payload={"name": org.name, "org_type": org.org_type},
    )

    if commit:
        await db.commit()
    else:
        await db.flush()
    await db.refresh(org)
    return org


async def get_organization_by_id(db: AsyncSession, org_id: uuid.UUID) -> Organization:
    """Retrieves active organization by UUID."""
    stmt = select(Organization).where(Organization.id == org_id, Organization.is_deleted.is_(False))
    result = await db.execute(stmt)
    org = result.scalar_one_or_none()
    if not org:
        raise ResourceNotFoundException(f"Organization {org_id} not found.")
    return org


async def update_organization(
    db: AsyncSession,
    org_id: uuid.UUID,
    dto: OrganizationUpdateDTO,
    actor: User,
) -> Organization:
    """Updates organization profile details."""
    org = await get_organization_by_id(db, org_id)

    update_dict = dto.model_dump(exclude_unset=True)
    for field_name, value in update_dict.items():
        setattr(org, field_name, value)

    org.updated_at = datetime.now(timezone.utc)
    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        action="organization:updated",
        resource_type="organization",
        resource_id=str(org.id),
        payload=update_dict,
    )
    await db.commit()
    await db.refresh(org)
    return org


async def list_user_organizations(db: AsyncSession, user_id: uuid.UUID) -> list[Organization]:
    """Lists all organizations where user has an active membership."""
    stmt = (
        select(Organization)
        .join(OrganizationMembership, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == MembershipStatus.ACTIVE.value,
            Organization.is_deleted.is_(False),
        )
        .order_by(Organization.name.asc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def suspend_organization(
    db: AsyncSession,
    org_id: uuid.UUID,
    actor: User,
    reason: str = "Administrative suspension",
) -> Organization:
    """Suspends an organization."""
    org = await get_organization_by_id(db, org_id)
    org.status = OrgStatus.SUSPENDED.value
    org.updated_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        action="organization:suspended",
        resource_type="organization",
        resource_id=str(org.id),
        payload={"reason": reason},
    )
    await db.commit()
    await db.refresh(org)
    return org


async def reinstate_organization(
    db: AsyncSession,
    org_id: uuid.UUID,
    actor: User,
) -> Organization:
    """Reinstates a suspended organization."""
    org = await get_organization_by_id(db, org_id)
    org.status = OrgStatus.ACTIVE.value
    org.updated_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        action="organization:reinstated",
        resource_type="organization",
        resource_id=str(org.id),
    )
    await db.commit()
    await db.refresh(org)
    return org


async def transfer_organization_ownership(
    db: AsyncSession,
    org_id: uuid.UUID,
    dto: OwnershipTransferDTO,
    current_owner: User,
) -> Organization:
    """Transfers organization primary ownership to another active member."""
    org = await _lock_active_organization(db, org_id)
    curr_mem = require_member_authority(
        await _lock_grantor(db, org_id, current_owner.id), Permission.ORG_TRANSFER_OWNERSHIP
    )
    if curr_mem.role != MemberRole.OWNER.value:
        raise PermissionDeniedException(Permission.ORG_TRANSFER_OWNERSHIP.value)
    target_mem = await _lock_membership(db, org_id, dto.new_owner_user_id)
    if target_mem is None or target_mem.status != MembershipStatus.ACTIVE.value:
        raise ValidationException("New owner must be an active member of this organization.")
    if target_mem.role not in {role.value for role in MemberRole if role != MemberRole.OWNER}:
        raise ValidationException("New owner must have a known non-owner organization role.")

    curr_mem.role = MemberRole.ADMIN.value
    target_mem.role = MemberRole.OWNER.value

    # Record the ownership swap in the same transaction.
    history = OrganizationOwnershipHistory(
        organization_id=org.id,
        previous_owner_id=current_owner.id,
        new_owner_id=dto.new_owner_user_id,
        reason=dto.reason,
    )
    db.add(history)

    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=current_owner.id,
        action="organization:ownership_transferred",
        resource_type="organization",
        resource_id=str(org.id),
        payload={"previous_owner": str(current_owner.id), "new_owner": str(dto.new_owner_user_id)},
    )
    await db.commit()
    await db.refresh(org)
    return org


async def soft_delete_organization(
    db: AsyncSession,
    org_id: uuid.UUID,
    actor: User,
) -> None:
    """Soft deletes an organization."""
    org = await get_organization_by_id(db, org_id)
    org.mark_deleted()
    org.status = OrgStatus.ARCHIVED.value

    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        action="organization:deleted",
        resource_type="organization",
        resource_id=str(org.id),
    )
    await db.commit()


# ── Membership Services ────────────────────────────────────────────────────────
async def list_organization_members(
    db: AsyncSession,
    org_id: uuid.UUID,
) -> list[tuple[OrganizationMembership, User]]:
    """Lists all memberships with user details."""
    stmt = (
        select(OrganizationMembership, User)
        .join(User, OrganizationMembership.user_id == User.id)
        .where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.status != MembershipStatus.REVOKED.value,
        )
        .order_by(OrganizationMembership.created_at.asc())
    )
    res = await db.execute(stmt)
    return list(res.all())


async def update_member_role(
    db: AsyncSession,
    org_id: uuid.UUID,
    target_user_id: uuid.UUID,
    new_role: str,
    actor: User,
) -> OrganizationMembership:
    """Updates the role of an organization member."""
    await _lock_active_organization(db, org_id)
    grantor = await _lock_grantor(db, org_id, actor.id)
    mem = await _lock_membership(db, org_id, target_user_id)
    require_role_grant(grantor, Permission.MEMBERS_MANAGE, new_role, target=mem)
    if mem is None:
        raise ResourceNotFoundException("Membership record not found.")

    old_role = mem.role
    mem.role = new_role
    mem.updated_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="membership:role_updated",
        resource_type="membership",
        resource_id=str(mem.id),
        payload={"target_user_id": str(target_user_id), "old_role": old_role, "new_role": new_role},
    )
    await db.commit()
    await db.refresh(mem)
    return mem


async def remove_member(
    db: AsyncSession,
    org_id: uuid.UUID,
    target_user_id: uuid.UUID,
    actor: User,
) -> None:
    """Removes a member from an organization."""
    await _lock_active_organization(db, org_id)
    require_member_authority(await _lock_grantor(db, org_id, actor.id), Permission.MEMBERS_REMOVE)
    mem = await _lock_membership(db, org_id, target_user_id)
    if not mem:
        raise ResourceNotFoundException("Membership not found.")

    if mem.role == MemberRole.OWNER.value:
        raise ValidationException("Organization owner cannot be removed. Transfer ownership first.")

    mem.status = MembershipStatus.REVOKED.value
    mem.updated_at = datetime.now(timezone.utc)

    # Removing a grantor invalidates outstanding grants even if they rejoin later.
    await db.execute(
        update(OrganizationInvitation)
        .where(
            OrganizationInvitation.organization_id == org_id,
            OrganizationInvitation.invited_by == target_user_id,
            OrganizationInvitation.status == InvitationStatus.PENDING.value,
        )
        .values(status=InvitationStatus.REVOKED.value, updated_at=mem.updated_at)
    )

    # Also remove from any teams within this organization
    team_del_stmt = delete(TeamMembership).where(
        TeamMembership.user_id == target_user_id,
        TeamMembership.team_id.in_(select(Team.id).where(Team.organization_id == org_id)),
    )
    await db.execute(team_del_stmt)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="membership:removed",
        resource_type="membership",
        resource_id=str(mem.id),
        payload={"removed_user_id": str(target_user_id)},
    )
    await db.commit()


# ── Invitation Services ────────────────────────────────────────────────────────
async def create_invitation(
    db: AsyncSession,
    org_id: uuid.UUID,
    dto: InvitationCreateDTO,
    actor: User,
) -> tuple[OrganizationInvitation, str]:
    """Generates a secure cryptographically hashed invitation."""
    await _lock_active_organization(db, org_id)
    grantor = await _lock_grantor(db, org_id, actor.id)
    require_role_grant(grantor, Permission.MEMBERS_INVITE, dto.role)
    email_clean = dto.email.lower().strip()

    # Check if user is already an active member
    check_user_stmt = select(User).where(User.email == email_clean)
    check_user_res = await db.execute(check_user_stmt)
    existing_user = check_user_res.scalar_one_or_none()

    if existing_user:
        target = await _lock_membership(db, org_id, existing_user.id)
        if target is not None and target.status == MembershipStatus.ACTIVE.value:
            raise ValidationException(
                f"User {email_clean} is already an active member of this organization."
            )
        require_role_grant(grantor, Permission.MEMBERS_INVITE, dto.role, target=target)

    # Check duplicate pending invitation
    pending_stmt = select(OrganizationInvitation).where(
        OrganizationInvitation.organization_id == org_id,
        OrganizationInvitation.email == email_clean,
        OrganizationInvitation.status == InvitationStatus.PENDING.value,
        OrganizationInvitation.expires_at > datetime.now(timezone.utc),
    )
    pending_res = await db.execute(pending_stmt)
    if pending_res.scalar_one_or_none():
        raise ValidationException(f"An active pending invitation already exists for {email_clean}.")

    raw_token, token_hash = generate_invitation_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=dto.expires_in_days)

    invite = OrganizationInvitation(
        organization_id=org_id,
        email=email_clean,
        role=dto.role,
        token_hash=token_hash,
        status=InvitationStatus.PENDING.value,
        expires_at=expires_at,
        invited_by=actor.id,
    )
    db.add(invite)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="invitation:created",
        resource_type="invitation",
        payload={"email": email_clean, "role": dto.role},
    )
    await db.commit()
    await db.refresh(invite)
    return invite, raw_token


async def list_pending_invitations(
    db: AsyncSession,
    org_id: uuid.UUID,
) -> list[OrganizationInvitation]:
    """Lists pending invitations for an organization."""
    stmt = (
        select(OrganizationInvitation)
        .where(
            OrganizationInvitation.organization_id == org_id,
            OrganizationInvitation.status == InvitationStatus.PENDING.value,
            OrganizationInvitation.expires_at > datetime.now(timezone.utc),
        )
        .order_by(OrganizationInvitation.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def accept_invitation(
    db: AsyncSession,
    raw_token: str,
    user: User,
) -> OrganizationMembership:
    """Accepts a single-use organization invitation using raw token."""
    token_match = OrganizationInvitation.token_hash == hash_token(raw_token)
    # Discover the tenant without taking a child lock before the organization lock.
    # Read scalar columns so this lookup cannot reuse a stale ORM invitation.
    discovery = select(
        OrganizationInvitation.id,
        OrganizationInvitation.organization_id,
        OrganizationInvitation.email,
        OrganizationInvitation.invited_by,
        OrganizationInvitation.role,
    ).where(token_match)
    original = (await db.execute(discovery)).one_or_none()
    if original is None:
        raise ResourceNotFoundException("Invalid invitation token.")
    invite_id, org_id, email, inviter_id, role = original
    if email.lower() != user.email.lower():
        raise ValidationException("Invitation was issued to a different email address.")

    await _lock_active_organization(db, org_id)
    invite = await _lock_invitation(
        db,
        token_match,
        OrganizationInvitation.id == invite_id,
        OrganizationInvitation.organization_id == org_id,
    )
    if invite is None or (invite.email, invite.invited_by, invite.role) != (
        email,
        inviter_id,
        role,
    ):
        raise ValidationException("Invitation changed. Request a new invitation.")
    if invite.status != InvitationStatus.PENDING.value:
        raise ValidationException(f"Invitation cannot be accepted. Current status: {invite.status}")
    # Only the locked pending invitation and its authenticated recipient establish this boundary.
    await _bind_organization_transaction(db, org_id)
    grantor = await _lock_grantor(db, org_id, inviter_id)
    mem = await _lock_membership(db, org_id, user.id)
    if invite.expires_at <= datetime.now(timezone.utc):
        invite.status = InvitationStatus.EXPIRED.value
        await db.commit()
        raise ValidationException("This invitation has expired.")

    require_role_grant(grantor, Permission.MEMBERS_INVITE, role, target=mem)
    if mem is not None and mem.status in (
        MembershipStatus.ACTIVE.value,
        MembershipStatus.SUSPENDED.value,
    ):
        raise ValidationException("An invitation cannot replace an active or suspended membership.")

    if mem:
        mem.status = MembershipStatus.ACTIVE.value
        mem.role = invite.role
        mem.updated_at = datetime.now(timezone.utc)
    else:
        mem = OrganizationMembership(
            organization_id=invite.organization_id,
            user_id=user.id,
            role=invite.role,
            status=MembershipStatus.ACTIVE.value,
        )
        db.add(mem)

    invite.status = InvitationStatus.ACCEPTED.value
    invite.updated_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=invite.organization_id,
        actor_user_id=user.id,
        action="invitation:accepted",
        resource_type="invitation",
        resource_id=str(invite.id),
        payload={"accepted_user_id": str(user.id)},
    )
    await db.commit()
    await db.refresh(mem)
    return mem


async def _lock_invitation(
    db: AsyncSession, *criteria: ColumnElement[bool]
) -> OrganizationInvitation | None:
    stmt = (
        select(OrganizationInvitation)
        .where(*criteria)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def reject_invitation(
    db: AsyncSession,
    raw_token: str,
    user: User,
) -> None:
    """Rejects an invitation."""
    # Only this invitation row is locked; rejection does not acquire parent locks.
    invite = await _lock_invitation(
        db,
        OrganizationInvitation.token_hash == hash_token(raw_token),
        func.lower(OrganizationInvitation.email) == user.email.lower(),
    )
    if invite is None or invite.status != InvitationStatus.PENDING.value:
        raise ResourceNotFoundException("Valid pending invitation not found.")

    invite.status = InvitationStatus.REJECTED.value
    invite.updated_at = datetime.now(timezone.utc)
    await db.commit()


async def revoke_invitation(
    db: AsyncSession,
    org_id: uuid.UUID,
    invite_id: uuid.UUID,
    actor: User,
) -> None:
    """Revokes a pending invitation."""
    await _lock_active_organization(db, org_id)
    require_member_authority(await _lock_grantor(db, org_id, actor.id), Permission.MEMBERS_INVITE)
    invite = await _lock_invitation(
        db, OrganizationInvitation.id == invite_id, OrganizationInvitation.organization_id == org_id
    )
    if invite is None:
        raise ResourceNotFoundException("Invitation not found.")
    if invite.status == InvitationStatus.REVOKED.value:
        return
    if invite.status != InvitationStatus.PENDING.value:
        raise ValidationException("Only pending invitations can be revoked.")

    invite.status = InvitationStatus.REVOKED.value
    invite.updated_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="invitation:revoked",
        resource_type="invitation",
        resource_id=str(invite.id),
    )
    await db.commit()


# ── Team & Department Services ─────────────────────────────────────────────────
async def create_team(
    db: AsyncSession,
    org_id: uuid.UUID,
    dto: TeamCreateDTO,
    actor: User,
) -> Team:
    """Creates a team scoped to an organization."""
    # Check duplicate team name in organization
    check_stmt = select(Team).where(
        Team.organization_id == org_id,
        Team.name == dto.name,
        Team.is_deleted.is_(False),
    )
    check_res = await db.execute(check_stmt)
    if check_res.scalar_one_or_none():
        raise ValidationException(f"Team named '{dto.name}' already exists in this organization.")

    team = Team(
        organization_id=org_id,
        name=dto.name,
        department=dto.department,
        description=dto.description,
        team_lead_id=dto.team_lead_id,
    )
    db.add(team)
    await db.flush()

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="team:created",
        resource_type="team",
        resource_id=str(team.id),
        payload={"name": team.name, "department": team.department},
    )
    await db.commit()
    await db.refresh(team)
    return team


async def list_organization_teams(
    db: AsyncSession,
    org_id: uuid.UUID,
) -> list[tuple[Team, int]]:
    """Lists teams with member counts for an organization."""
    stmt = (
        select(Team)
        .where(Team.organization_id == org_id, Team.is_deleted.is_(False))
        .options(selectinload(Team.members))
        .order_by(Team.name.asc())
    )
    res = await db.execute(stmt)
    teams = list(res.scalars().all())
    return [(t, len(t.members)) for t in teams]


async def get_team_by_id(db: AsyncSession, org_id: uuid.UUID, team_id: uuid.UUID) -> Team:
    """Retrieves team ensuring strict organization ownership."""
    stmt = select(Team).where(
        Team.id == team_id,
        Team.organization_id == org_id,
        Team.is_deleted.is_(False),
    )
    res = await db.execute(stmt)
    team = res.scalar_one_or_none()
    if not team:
        raise ResourceNotFoundException("Team not found in this organization.")
    return team


async def update_team(
    db: AsyncSession,
    org_id: uuid.UUID,
    team_id: uuid.UUID,
    dto: TeamUpdateDTO,
    actor: User,
) -> Team:
    """Updates team parameters."""
    team = await get_team_by_id(db, org_id, team_id)

    update_data = dto.model_dump(exclude_unset=True)
    for field_name, value in update_data.items():
        setattr(team, field_name, value)

    team.updated_at = datetime.now(timezone.utc)
    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="team:updated",
        resource_type="team",
        resource_id=str(team.id),
        payload=update_data,
    )
    await db.commit()
    await db.refresh(team)
    return team


async def delete_team(
    db: AsyncSession,
    org_id: uuid.UUID,
    team_id: uuid.UUID,
    actor: User,
) -> None:
    """Soft deletes a team."""
    team = await get_team_by_id(db, org_id, team_id)
    team.mark_deleted()

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="team:deleted",
        resource_type="team",
        resource_id=str(team.id),
    )
    await db.commit()


async def assign_team_member(
    db: AsyncSession,
    org_id: uuid.UUID,
    team_id: uuid.UUID,
    target_user_id: uuid.UUID,
    actor: User,
) -> TeamMembership:
    """
    Assigns a user to a team.
    Enforces strict rule: target user MUST belong to the same organization.
    """
    team = await get_team_by_id(db, org_id, team_id)

    # Validate target user is member of THIS organization
    mem_stmt = select(OrganizationMembership).where(
        OrganizationMembership.organization_id == org_id,
        OrganizationMembership.user_id == target_user_id,
        OrganizationMembership.status == MembershipStatus.ACTIVE.value,
    )
    mem_res = await db.execute(mem_stmt)
    if not mem_res.scalar_one_or_none():
        raise ValidationException(
            "Cannot assign user to team: user is not a member of this organization."
        )

    # Check existing team membership
    tm_stmt = select(TeamMembership).where(
        TeamMembership.team_id == team.id,
        TeamMembership.user_id == target_user_id,
    )
    tm_res = await db.execute(tm_stmt)
    if tm_res.scalar_one_or_none():
        raise ValidationException("User is already assigned to this team.")

    tm = TeamMembership(team_id=team.id, user_id=target_user_id)
    db.add(tm)

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="team:member_assigned",
        resource_type="team",
        resource_id=str(team.id),
        payload={"assigned_user_id": str(target_user_id)},
    )
    await db.commit()
    await db.refresh(tm)
    return tm


async def remove_team_member(
    db: AsyncSession,
    org_id: uuid.UUID,
    team_id: uuid.UUID,
    target_user_id: uuid.UUID,
    actor: User,
) -> None:
    """Removes a user from an organization team."""
    team = await get_team_by_id(db, org_id, team_id)

    stmt = delete(TeamMembership).where(
        TeamMembership.team_id == team.id,
        TeamMembership.user_id == target_user_id,
    )
    res = await db.execute(stmt)
    if res.rowcount == 0:
        raise ResourceNotFoundException("User is not a member of this team.")

    await record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        action="team:member_removed",
        resource_type="team",
        resource_id=str(team.id),
        payload={"removed_user_id": str(target_user_id)},
    )
    await db.commit()


# ── Agency & Client Relationship Services ──────────────────────────────────────
async def create_agency_profile(
    db: AsyncSession,
    dto: AgencyProfileCreateDTO,
    actor: User,
) -> AgencyProfile:
    """Registers an organization as an Agency."""
    org = await get_organization_by_id(db, dto.organization_id)
    org.org_type = OrgType.AGENCY.value

    check_stmt = select(AgencyProfile).where(AgencyProfile.organization_id == org.id)
    check_res = await db.execute(check_stmt)
    existing = check_res.scalar_one_or_none()
    if existing:
        return existing

    profile = AgencyProfile(
        organization_id=org.id,
        specialties=dto.specialties,
        is_verified=False,
    )
    db.add(profile)

    await record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        action="agency:profile_created",
        resource_type="agency_profile",
        resource_id=str(profile.id),
    )
    await db.commit()
    await db.refresh(profile)
    return profile


async def request_agency_access(
    db: AsyncSession,
    agency_org_id: uuid.UUID,
    dto: AgencyAccessRequestCreateDTO,
    actor: User,
) -> AgencyAccessRequest:
    """Agency requests permission-bounded access to a client organization."""
    if agency_org_id == dto.client_org_id:
        raise ValidationException("An agency cannot request access to itself.")

    # Verify agency org exists
    await get_organization_by_id(db, agency_org_id)
    # Verify client org exists
    await get_organization_by_id(db, dto.client_org_id)

    # Check pending request
    pending_stmt = select(AgencyAccessRequest).where(
        AgencyAccessRequest.agency_org_id == agency_org_id,
        AgencyAccessRequest.client_org_id == dto.client_org_id,
        AgencyAccessRequest.status == AccessRequestStatus.PENDING.value,
    )
    pending_res = await db.execute(pending_stmt)
    if pending_res.scalar_one_or_none():
        raise ValidationException(
            "A pending access request already exists for this client organization."
        )

    req = AgencyAccessRequest(
        agency_org_id=agency_org_id,
        client_org_id=dto.client_org_id,
        requested_by=actor.id,
        requested_permissions=dto.requested_permissions,
        status=AccessRequestStatus.PENDING.value,
    )
    db.add(req)

    await record_audit_log(
        db,
        organization_id=agency_org_id,
        actor_user_id=actor.id,
        action="agency:access_requested",
        resource_type="agency_access_request",
        payload={"client_org_id": str(dto.client_org_id), "permissions": dto.requested_permissions},
    )
    await db.commit()
    await db.refresh(req)
    return req


async def approve_agency_access_request(
    db: AsyncSession,
    client_org_id: uuid.UUID,
    request_id: uuid.UUID,
    dto: AgencyAccessRequestApproveDTO,
    actor: User,
) -> AgencyClientRelationship:
    """Client organization approves access request and defines exact granted permissions."""
    stmt = select(AgencyAccessRequest).where(
        AgencyAccessRequest.id == request_id,
        AgencyAccessRequest.client_org_id == client_org_id,
    )
    res = await db.execute(stmt)
    req = res.scalar_one_or_none()
    if not req or req.status != AccessRequestStatus.PENDING.value:
        raise ResourceNotFoundException("Valid pending access request not found.")

    req.status = AccessRequestStatus.APPROVED.value
    req.responded_by = actor.id
    req.responded_at = datetime.now(timezone.utc)

    # Establish or update active AgencyClientRelationship
    rel_stmt = select(AgencyClientRelationship).where(
        AgencyClientRelationship.agency_org_id == req.agency_org_id,
        AgencyClientRelationship.client_org_id == client_org_id,
    )
    rel_res = await db.execute(rel_stmt)
    rel = rel_res.scalar_one_or_none()

    if rel:
        rel.status = RelationshipStatus.ACTIVE.value
        rel.granted_permissions = dto.granted_permissions
        rel.restricted_business_ids = dto.restricted_business_ids
        rel.updated_at = datetime.now(timezone.utc)
    else:
        rel = AgencyClientRelationship(
            agency_org_id=req.agency_org_id,
            client_org_id=client_org_id,
            granted_permissions=dto.granted_permissions,
            restricted_business_ids=dto.restricted_business_ids,
            status=RelationshipStatus.ACTIVE.value,
        )
        db.add(rel)

    await record_audit_log(
        db,
        organization_id=client_org_id,
        actor_user_id=actor.id,
        action="agency:access_approved",
        resource_type="agency_client_relationship",
        payload={
            "agency_org_id": str(req.agency_org_id),
            "granted_permissions": dto.granted_permissions,
        },
    )
    await db.commit()
    await db.refresh(rel)
    return rel


async def reject_agency_access_request(
    db: AsyncSession,
    client_org_id: uuid.UUID,
    request_id: uuid.UUID,
    dto: AgencyAccessRequestRejectDTO,
    actor: User,
) -> AgencyAccessRequest:
    """Client organization rejects access request."""
    stmt = select(AgencyAccessRequest).where(
        AgencyAccessRequest.id == request_id,
        AgencyAccessRequest.client_org_id == client_org_id,
    )
    res = await db.execute(stmt)
    req = res.scalar_one_or_none()
    if not req or req.status != AccessRequestStatus.PENDING.value:
        raise ResourceNotFoundException("Valid pending access request not found.")

    req.status = AccessRequestStatus.REJECTED.value
    req.rejection_reason = dto.rejection_reason
    req.responded_by = actor.id
    req.responded_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=client_org_id,
        actor_user_id=actor.id,
        action="agency:access_rejected",
        resource_type="agency_access_request",
        resource_id=str(req.id),
        payload={"reason": dto.rejection_reason},
    )
    await db.commit()
    await db.refresh(req)
    return req


async def list_agency_clients(
    db: AsyncSession,
    agency_org_id: uuid.UUID,
) -> list[AgencyClientRelationship]:
    """Lists all active authorized client relationships for an agency."""
    stmt = (
        select(AgencyClientRelationship)
        .where(
            AgencyClientRelationship.agency_org_id == agency_org_id,
            AgencyClientRelationship.status == RelationshipStatus.ACTIVE.value,
        )
        .order_by(AgencyClientRelationship.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def assign_agency_employee(
    db: AsyncSession,
    agency_org_id: uuid.UUID,
    relationship_id: uuid.UUID,
    dto: AgencyEmployeeAssignDTO,
    actor: User,
) -> AgencyEmployeeAssignment:
    """Assigns an employee of the agency to a client relationship."""
    rel_stmt = select(AgencyClientRelationship).where(
        AgencyClientRelationship.id == relationship_id,
        AgencyClientRelationship.agency_org_id == agency_org_id,
        AgencyClientRelationship.status == RelationshipStatus.ACTIVE.value,
    )
    rel_res = await db.execute(rel_stmt)
    rel = rel_res.scalar_one_or_none()
    if not rel:
        raise ResourceNotFoundException("Active agency-client relationship not found.")

    # Verify assigned user is an active member of the agency
    agency_mem_stmt = select(OrganizationMembership).where(
        OrganizationMembership.organization_id == agency_org_id,
        OrganizationMembership.user_id == dto.agency_user_id,
        OrganizationMembership.status == MembershipStatus.ACTIVE.value,
    )
    agency_mem_res = await db.execute(agency_mem_stmt)
    if not agency_mem_res.scalar_one_or_none():
        raise ValidationException("Assigned user must be an active member of this agency.")

    # Check duplicate assignment
    assign_stmt = select(AgencyEmployeeAssignment).where(
        AgencyEmployeeAssignment.relationship_id == rel.id,
        AgencyEmployeeAssignment.agency_user_id == dto.agency_user_id,
    )
    assign_res = await db.execute(assign_stmt)
    assign = assign_res.scalar_one_or_none()
    if assign:
        assign.assigned_role = dto.assigned_role
        assign.updated_at = datetime.now(timezone.utc)
    else:
        assign = AgencyEmployeeAssignment(
            relationship_id=rel.id,
            agency_user_id=dto.agency_user_id,
            assigned_role=dto.assigned_role,
            assigned_by=actor.id,
        )
        db.add(assign)

    await record_audit_log(
        db,
        organization_id=agency_org_id,
        actor_user_id=actor.id,
        action="agency:employee_assigned",
        resource_type="agency_employee_assignment",
        payload={
            "client_org_id": str(rel.client_org_id),
            "agency_user_id": str(dto.agency_user_id),
        },
    )
    await db.commit()
    await db.refresh(assign)
    return assign


async def revoke_agency_client_relationship(
    db: AsyncSession,
    client_org_id: uuid.UUID,
    agency_org_id: uuid.UUID,
    actor: User,
) -> None:
    """Client organization revokes agency access."""
    stmt = select(AgencyClientRelationship).where(
        AgencyClientRelationship.client_org_id == client_org_id,
        AgencyClientRelationship.agency_org_id == agency_org_id,
    )
    res = await db.execute(stmt)
    rel = res.scalar_one_or_none()
    if not rel:
        raise ResourceNotFoundException("Agency-client relationship not found.")

    rel.status = RelationshipStatus.REVOKED.value
    rel.updated_at = datetime.now(timezone.utc)

    await record_audit_log(
        db,
        organization_id=client_org_id,
        actor_user_id=actor.id,
        action="agency:relationship_revoked",
        resource_type="agency_client_relationship",
        resource_id=str(rel.id),
        payload={"agency_org_id": str(agency_org_id)},
    )
    await db.commit()


async def list_all_organizations(
    db: AsyncSession,
    *,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> list[Organization]:
    """Lists non-deleted organizations across the platform for admin governance (newest first)."""
    stmt = select(Organization).where(Organization.is_deleted.is_(False))
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where((Organization.name.ilike(term)) | (Organization.slug.ilike(term)))
    stmt = stmt.order_by(Organization.created_at.desc()).limit(limit).offset(offset)
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def list_organization_audit_logs(
    db: AsyncSession,
    organization_id: uuid.UUID,
    limit: int = 50,
) -> list[OrganizationAuditLog]:
    """Lists recent immutable audit log events for an organization."""
    stmt = (
        select(OrganizationAuditLog)
        .where(OrganizationAuditLog.organization_id == organization_id)
        .order_by(OrganizationAuditLog.created_at.desc())
        .limit(limit)
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def list_agency_access_requests_for_org(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> list[AgencyAccessRequest]:
    """Lists agency access requests where the organization is client or agency."""
    stmt = (
        select(AgencyAccessRequest)
        .where(
            (AgencyAccessRequest.client_org_id == organization_id)
            | (AgencyAccessRequest.agency_org_id == organization_id)
        )
        .order_by(AgencyAccessRequest.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def list_user_pending_invitations(
    db: AsyncSession,
    email: str,
) -> list[OrganizationInvitation]:
    """Lists active pending invitations matching the authenticated user's email."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(OrganizationInvitation)
        .where(
            OrganizationInvitation.email == email.strip().lower(),
            OrganizationInvitation.status == InvitationStatus.PENDING.value,
            OrganizationInvitation.expires_at >= now,
        )
        .order_by(OrganizationInvitation.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def ensure_org_owner_or_platform_admin(
    db: AsyncSession,
    organization_id: uuid.UUID,
    actor: User,
) -> None:
    """Verifies actor is a platform admin or active OWNER of organization (works even when suspended)."""
    if getattr(actor, "is_platform_admin", False):
        await _bind_organization_transaction(db, organization_id)
        return
    stmt = select(OrganizationMembership).where(
        OrganizationMembership.organization_id == organization_id,
        OrganizationMembership.user_id == actor.id,
        OrganizationMembership.role == MemberRole.OWNER.value,
        OrganizationMembership.status == MembershipStatus.ACTIVE.value,
    )
    mem = (await db.execute(stmt)).scalar_one_or_none()
    if not mem:
        raise PermissionDeniedException("org:suspend")
    await _bind_organization_transaction(db, organization_id)


async def get_admin_tenancy_summary(db: AsyncSession) -> dict[str, Any]:
    """Aggregated organization, agency, team, and membership counts for Admin Overview."""
    orgs_total = int(
        (
            await db.execute(
                select(func.count(Organization.id)).where(Organization.is_deleted.is_(False))
            )
        ).scalar()
        or 0
    )
    active_orgs = int(
        (
            await db.execute(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.status == OrgStatus.ACTIVE.value,
                )
            )
        ).scalar()
        or 0
    )
    agency_orgs = int(
        (
            await db.execute(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.org_type == OrgType.AGENCY.value,
                )
            )
        ).scalar()
        or 0
    )
    active_links = int(
        (
            await db.execute(
                select(func.count(AgencyClientRelationship.id)).where(
                    AgencyClientRelationship.status == "ACTIVE"
                )
            )
        ).scalar()
        or 0
    )
    return {
        "total_organizations": orgs_total,
        "active_organizations": active_orgs,
        "agency_organizations": agency_orgs,
        "active_agency_client_links": active_links,
    }


async def require_active_organization_member(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    """Public assignment guard for domain services; no cross-module membership queries."""
    member = (
        await db.execute(
            select(OrganizationMembership.id)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == "ACTIVE",
                User.is_active.is_(True),
                User.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if member is None:
        raise ValidationException("The assigned person must be an active member of this workspace.")
