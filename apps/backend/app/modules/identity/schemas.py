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
    phone_e164: str | None = Field(default=None, max_length=24)
    organization_name: str | None = Field(default=None, min_length=2, max_length=255)
    org_type: str = Field(default="STANDARD", max_length=50)
    requested_persona: str = Field(default="CUSTOMER", max_length=24)
    terms_accepted: bool = Field(default=False)
    privacy_accepted: bool = Field(default=False)
    consent_version: str = Field(default="2026-12-01", max_length=32)
    source_app: str | None = Field(default=None, max_length=64)
    captcha_token: str | None = Field(default=None, max_length=1024)


class UserLoginDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr | None = None
    identifier: str | None = Field(default=None, min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    mfa_code: str | None = Field(default=None, max_length=32)
    captcha_token: str | None = Field(default=None, max_length=1024)


class RefreshTokenDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str | None = None


class UserOrganizationSummaryDTO(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    org_type: str
    role: str
    status: str
    effective_permissions: list[str] = Field(default_factory=list)


class UserResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    is_platform_admin: bool = False
    platform_role: str | None = None
    phone_e164: str | None = None
    email_verified_at: datetime | None = None
    phone_verified_at: datetime | None = None
    account_status: str = "REGISTERED"
    requested_persona: str = "CUSTOMER"
    force_password_reset: bool = False
    mfa_enabled: bool = False
    locked_until: datetime | None = None
    created_at: datetime | None = None

    @field_validator("force_password_reset", "mfa_enabled", "is_platform_admin", mode="before")
    @classmethod
    def _coerce_bool_flags(cls, v: object) -> bool:
        return bool(v) if v is not None else False

    @field_validator("phone_e164", mode="after")
    @classmethod
    def _mask_phone_output(cls, v: str | None) -> str | None:
        if not v:
            return None
        from app.common.sms import mask_phone_e164

        return mask_phone_e164(v)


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


class AuthChallengeResponseDTO(BaseModel):
    """Returned by /login and /register before mandatory OTP verification completes (zero JWT issued)."""

    otp_required: bool = True
    challenge_token: str
    challenge_purpose: str
    required_channels: list[str] = Field(default_factory=list)
    email_verified: bool = False
    mobile_verified: bool = False
    masked_email: str
    masked_phone: str | None = None
    expires_in_seconds: int = 300
    cooldown_seconds: int = 60
    delivery_status: str = "SENT"
    account_status: str = "EMAIL_VERIFICATION_PENDING"


class AuthChallengeStatusDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_token: str = Field(min_length=16, max_length=256)


class AuthChallengeSendOtpDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_token: str = Field(min_length=16, max_length=256)
    channel: str = Field(pattern="^(email|mobile)$")
    phone_e164: str | None = Field(default=None, max_length=24)


class AuthChallengeVerifyOtpDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_token: str = Field(min_length=16, max_length=256)
    channel: str = Field(pattern="^(email|mobile)$")
    otp_code: str = Field(min_length=6, max_length=6)


class UserMeResponseDTO(BaseModel):
    user: UserResponseDTO
    organizations: list[UserOrganizationSummaryDTO] = Field(default_factory=list)


class AuthSessionCheckDTO(BaseModel):
    authenticated: bool
    user: UserResponseDTO | None = None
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
    captcha_token: str | None = Field(default=None, max_length=1024)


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


class MfaStatusResponseDTO(BaseModel):
    is_enabled: bool
    verified_at: datetime | None = None
    remaining_recovery_codes: int = 0


class MfaEnrollResponseDTO(BaseModel):
    secret: str
    otpauth_uri: str
    recovery_codes: list[str]


class MfaCodeDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=32)


class PasswordPolicyDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    min_length: int = Field(default=8, ge=6, le=64)
    require_uppercase: bool = True
    require_lowercase: bool = True
    require_digit: bool = True
    require_special: bool = False
    history_count: int = Field(default=5, ge=0, le=24)
    max_age_days: int | None = Field(default=None, ge=7, le=365)


class ChangePasswordDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserSessionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_name: str
    ip_address: str | None = None
    user_agent: str | None = None
    is_revoked: bool
    revoked_at: datetime | None = None
    last_active_at: datetime
    expires_at: datetime
    created_at: datetime | None = None


class CaptchaChallengeRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    previous_token: str | None = Field(default=None, max_length=1024)


class CaptchaChallengeResponseDTO(BaseModel):
    challenge_id: str
    svg: str
    prompt: str
    token: str
    expires_in_seconds: int = 300


class CaptchaVerifyDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=8, max_length=1024)
    answer: str = Field(min_length=1, max_length=64)


class CaptchaVerifyResponseDTO(BaseModel):
    valid: bool
    verified_token: str


class AppleSignInDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_token: str = Field(min_length=8, max_length=4096)
    full_name: str | None = Field(default=None, max_length=255)
    organization_name: str | None = Field(default=None, max_length=255)


class RoleSimulatorRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: str = Field(default="tenant", pattern="^(tenant|platform|business)$")
    role: str = Field(min_length=2, max_length=64)
    permissions: list[str] = Field(default_factory=list)


class RoleSimulatorEntryDTO(BaseModel):
    permission: str
    allowed: bool


class RoleSimulatorResponseDTO(BaseModel):
    scope: str
    role: str
    granted_count: int
    total_evaluated: int
    results: list[RoleSimulatorEntryDTO]
