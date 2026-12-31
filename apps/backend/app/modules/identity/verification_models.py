"""
Identity Verification, Mobile OTP, Account Approval, Role Audit & Consent SQLAlchemy Models.

Security Guarantees:
- MobileOtpChallenge stores only salted HMAC-SHA256 digests (never plaintext OTPs).
- SmsDeliveryLog stores only masked phone numbers and sanitized metadata.
- RoleAssignmentAudit & UserConsent provide immutable compliance/audit history.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AccountLifecycleStatus(str, enum.Enum):
    REGISTERED = "REGISTERED"
    EMAIL_VERIFICATION_PENDING = "EMAIL_VERIFICATION_PENDING"
    MOBILE_VERIFICATION_PENDING = "MOBILE_VERIFICATION_PENDING"
    VERIFICATION_COMPLETED = "VERIFICATION_COMPLETED"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    ROLE_ASSIGNED = "ROLE_ASSIGNED"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REJECTED = "REJECTED"
    DEACTIVATED = "DEACTIVATED"


class MobileOtpPurpose(str, enum.Enum):
    MOBILE_VERIFICATION = "MOBILE_VERIFICATION"
    LOGIN_VERIFICATION = "LOGIN_VERIFICATION"
    PASSWORD_RESET = "PASSWORD_RESET"
    LOGIN_2FA = "LOGIN_2FA"


class ApprovalStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class MobileOtpChallenge(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Single-use, time-bounded, attempt-capped salted HMAC-SHA256 Mobile OTP challenge."""

    __tablename__ = "mobile_otp_challenges"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    phone_e164: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    resend_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_mobile_otp_phone_purpose_created", "phone_e164", "purpose", "created_at"),
        Index("ix_mobile_otp_user_purpose_created", "user_id", "purpose", "created_at"),
    )


class SmsDeliveryLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Sanitized SMS delivery audit trail (masked phone only, never plaintext OTP)."""

    __tablename__ = "sms_delivery_logs"

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recipient_phone_masked: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    category: Mapped[str] = mapped_column(
        String(48), nullable=False, default="OTP_MOBILE_VERIFICATION", index=True
    )
    template_key: Mapped[str] = mapped_column(String(64), nullable=False, default="otp_mobile")
    provider_key: Mapped[str] = mapped_column(String(32), nullable=False)
    external_message_id: Mapped[str] = mapped_column(String(255), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_sms_delivery_org_created", "organization_id", "created_at"),)


class VerificationPolicyConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Admin-managed verification, OTP expiration, cooldown & approval policy per persona."""

    __tablename__ = "verification_policy_configs"
    __table_args__ = (UniqueConstraint("persona", name="uq_verification_policy_persona"),)

    persona: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    require_email_verification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_mobile_verification: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    require_mobile_before_trial: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    require_mfa: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    require_admin_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    otp_expiry_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    otp_resend_cooldown_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    otp_max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    otp_max_sends_per_window: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    otp_window_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class AccountApprovalRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks account & role approval workflows (Partner onboarding, Admin privileges, invited)."""

    __tablename__ = "account_approval_requests"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    requested_persona: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    requested_role: Mapped[str] = mapped_column(String(48), nullable=False)
    approved_role: Mapped[str | None] = mapped_column(String(48), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default=ApprovalStatus.PENDING.value, nullable=False, index=True
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    __table_args__ = (
        Index("ix_account_approvals_org_created", "organization_id", "created_at"),
        Index("ix_account_approvals_status_persona", "status", "requested_persona"),
    )


class RoleAssignmentAudit(Base, UUIDPrimaryKeyMixin):
    """Immutable audit ledger recording who assigned or approved every role change and when."""

    __tablename__ = "role_assignment_audits"

    target_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    scope: Mapped[str] = mapped_column(String(24), nullable=False)  # tenant | platform
    previous_role: Mapped[str | None] = mapped_column(String(48), nullable=True)
    new_role: Mapped[str | None] = mapped_column(String(48), nullable=True)
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        Index("ix_role_assignment_target_assigned", "target_user_id", "assigned_at"),
        Index("ix_role_assignment_org_assigned", "organization_id", "assigned_at"),
    )


class UserConsent(Base, UUIDPrimaryKeyMixin):
    """Auditable record of Terms, Privacy, Marketing & Recurring Payment consents."""

    __tablename__ = "user_consents"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    consent_type: Mapped[str] = mapped_column(
        String(48), nullable=False, index=True
    )  # TERMS | PRIVACY | MARKETING | RECURRING_MANDATE
    document_version: Mapped[str] = mapped_column(String(32), nullable=False, default="2026-12-01")
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_app: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
