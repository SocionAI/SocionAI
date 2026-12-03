"""
Pydantic v2 Contracts for Authentication, Registration & Session Identity.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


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
    platform_role: str | None = None
    force_password_reset: bool = False
    locked_until: datetime | None = None
    created_at: datetime | None = None

    @field_validator("force_password_reset", mode="before")
    @classmethod
    def _coerce_force_reset(cls, v: object) -> bool:
        return bool(v) if v is not None else False


class PlatformUserRoleUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_platform_admin: bool
    platform_role: str | None = Field(default=None, max_length=48)


class PlatformUserAdminSummaryDTO(UserResponseDTO):
    organizations_count: int = 0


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


class EmailVerificationSendResponseDTO(BaseModel):
    already_verified: bool = False
    challenge_id: uuid.UUID | None = None
    expires_in_seconds: int
    cooldown_seconds: int
    delivery_status: str
    masked_email: str


class EmailVerificationConfirmDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    otp_code: str = Field(min_length=6, max_length=6)


class PasswordResetRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class PasswordResetRequestResponseDTO(BaseModel):
    accepted: bool = True
    message: str


class PasswordResetConfirmDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    otp_code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetConfirmResponseDTO(BaseModel):
    reset: bool = True
    message: str


class EmailDeliveryLogDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    recipient_email: str
    category: str
    template_key: str
    subject: str
    provider_key: str
    external_message_id: str
    delivery_status: str
    sanitized_error: str | None = None
    sent_at: datetime | None = None
    created_at: datetime | None = None
