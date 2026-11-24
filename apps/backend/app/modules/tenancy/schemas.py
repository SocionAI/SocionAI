"""
Pydantic v2 Contracts & Schemas for Tenancy, Memberships, Teams, and Agencies.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ── Organization Schemas ───────────────────────────────────────────────────────
class OrganizationCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=255)
    legal_name: str | None = Field(default=None, max_length=255)
    org_type: str = Field(default="STANDARD", max_length=50)
    tax_id: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=255)
    primary_email: EmailStr | None = None
    primary_phone: str | None = Field(default=None, max_length=50)
    country: str = Field(default="US", min_length=2, max_length=2)
    timezone: str = Field(default="UTC", max_length=50)
    default_language: str = Field(default="en", max_length=10)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    address: str | None = Field(default=None, max_length=500)


class OrganizationUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=255)
    legal_name: str | None = Field(default=None, max_length=255)
    tax_id: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=255)
    primary_email: EmailStr | None = None
    primary_phone: str | None = Field(default=None, max_length=50)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    timezone: str | None = Field(default=None, max_length=50)
    default_language: str | None = Field(default=None, max_length=10)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    address: str | None = Field(default=None, max_length=500)


class OrganizationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    legal_name: str | None
    org_type: str
    tax_id: str | None
    website: str | None
    primary_email: str | None
    primary_phone: str | None
    country: str
    timezone: str
    default_language: str
    currency: str
    address: str | None
    status: str
    is_verified: bool = False
    created_by: uuid.UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None


class OwnershipTransferDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_owner_user_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=255)


class OrganizationSettingsUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settings_data: dict[str, Any]


# ── Membership Schemas ─────────────────────────────────────────────────────────
class MembershipResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID
    user_email: str | None = None
    user_full_name: str | None = None
    role: str
    status: str
    created_at: datetime


class MembershipUpdateRoleDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(min_length=2, max_length=50)


# ── Invitation Schemas ─────────────────────────────────────────────────────────
class InvitationCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    role: str = Field(default="MEMBER", max_length=50)
    expires_in_days: int = Field(default=7, ge=1, le=30)


class InvitationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    role: str
    status: str
    expires_at: datetime
    invited_by: uuid.UUID
    created_at: datetime


class InvitationCreatedResultDTO(BaseModel):
    invitation: InvitationResponseDTO
    invitation_token: str  # Only returned once upon creation


# ── Team Schemas ───────────────────────────────────────────────────────────────
class TeamCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    department: str = Field(default="Marketing", max_length=100)
    description: str | None = Field(default=None, max_length=500)
    team_lead_id: uuid.UUID | None = None


class TeamUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    department: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    team_lead_id: uuid.UUID | None = None


class TeamMemberAssignDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID


class TeamResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    department: str
    description: str | None = None
    team_lead_id: uuid.UUID | None = None
    created_at: datetime | None = None
    member_count: int = 0


# ── Agency Schemas ─────────────────────────────────────────────────────────────
class AgencyProfileCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: uuid.UUID
    specialties: list[str] = Field(default_factory=list)


class AgencyProfileResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    specialties: list[str]
    is_verified: bool = False
    created_at: datetime | None = None


class AgencyAccessRequestCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_org_id: uuid.UUID
    requested_permissions: list[str] = Field(default_factory=list)


class AgencyAccessRequestApproveDTO(BaseModel):
    model_config = ConfigDict(strict=False)

    granted_permissions: list[str] = Field(default_factory=list)
    restricted_business_ids: list[str | uuid.UUID] = Field(default_factory=list)


class AgencyAccessRequestRejectDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rejection_reason: str | None = Field(default=None, max_length=255)


class AgencyAccessRequestResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agency_org_id: uuid.UUID
    client_org_id: uuid.UUID
    requested_by: uuid.UUID
    requested_permissions: list[str]
    status: str
    rejection_reason: str | None = None
    responded_by: uuid.UUID | None = None
    responded_at: datetime | None = None
    created_at: datetime | None = None


class AgencyClientRelationshipResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agency_org_id: uuid.UUID
    client_org_id: uuid.UUID
    granted_permissions: list[str]
    restricted_business_ids: list[Any] | None = Field(default_factory=list)
    status: str
    created_at: datetime | None = None


class AgencyEmployeeAssignDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agency_user_id: uuid.UUID
    assigned_role: str = Field(default="COLLABORATOR", max_length=50)


class AgencyEmployeeAssignmentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    relationship_id: uuid.UUID
    agency_user_id: uuid.UUID
    assigned_role: str
    assigned_by: uuid.UUID
    created_at: datetime


class AuditLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    ip_address: str | None = None
    created_at: datetime
