"""
Identity Domain: User Model & Universal Identity.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.modules.tenancy.models import OrganizationMembership


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Global Universal Identity entity."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone_e164: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    phone_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    account_status: Mapped[str] = mapped_column(
        String(40), default="REGISTERED", index=True, nullable=False
    )
    requested_persona: Mapped[str] = mapped_column(String(24), default="CUSTOMER", nullable=False)
    terms_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    privacy_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    platform_role: Mapped[str | None] = mapped_column(String(48), nullable=True)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    force_password_reset: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    memberships: Mapped[list["OrganizationMembership"]] = relationship(
        "OrganizationMembership",
        back_populates="user",
        cascade="all, delete-orphan",
    )


from app.modules.identity.email_models import (  # noqa: E402, F401
    EmailDeliveryLog,
    EmailOtpChallenge,
    EmailOtpPurpose,
)
from app.modules.identity.security_models import (  # noqa: E402, F401
    MfaSecret,
    PasswordHistory,
    PasswordPolicyConfig,
    UserExternalIdentity,
    UserSession,
)
from app.modules.identity.verification_models import (  # noqa: E402, F401
    AccountApprovalRequest,
    AccountLifecycleStatus,
    ApprovalStatus,
    MobileOtpChallenge,
    MobileOtpPurpose,
    RoleAssignmentAudit,
    SmsDeliveryLog,
    UserConsent,
    VerificationPolicyConfig,
)
