"""
Pydantic v2 Contracts for Authentication, Registration & Session Identity.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegisterDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=255)
    organization_name: str | None = Field(default=None, min_length=2, max_length=255)
    org_type: str = Field(default="STANDARD", max_length=50)


class UserLoginDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str | None = None


class UserOrganizationSummaryDTO(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    org_type: str
    role: str
    status: str


class UserResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    is_platform_admin: bool = False
    created_at: datetime | None = None


class AuthSessionResponseDTO(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponseDTO
    organizations: list[UserOrganizationSummaryDTO] = Field(default_factory=list)
    default_organization_id: uuid.UUID | None = None


class UserMeResponseDTO(BaseModel):
    user: UserResponseDTO
    organizations: list[UserOrganizationSummaryDTO] = Field(default_factory=list)
