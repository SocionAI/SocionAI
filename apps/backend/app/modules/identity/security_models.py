"""
Identity Security Breadth Models: MFA, Password Policy/History, Sessions, External Identities.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MfaSecret(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-user TOTP MFA enrollment and hashed one-time recovery codes."""

    __tablename__ = "mfa_secrets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    secret_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recovery_codes_hashes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PasswordHistory(Base, UUIDPrimaryKeyMixin):
    """Stores recent password hashes per user to prevent password reuse."""

    __tablename__ = "password_histories"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PasswordPolicyConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tenant-scoped password policy overrides enforced by PostgreSQL RLS."""

    __tablename__ = "password_policy_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    min_length: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    require_uppercase: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_lowercase: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_digit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    require_special: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    history_count: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_age_days: Mapped[int | None] = mapped_column(Integer, nullable=True)


class UserSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks authenticated user sessions and devices for remote revocation."""

    __tablename__ = "user_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_token_hash: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    device_name: Mapped[str] = mapped_column(String(160), default="Web Browser", nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_active_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UserExternalIdentity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Links external IdP subjects (e.g. Apple Sign-In) to universal User accounts."""

    __tablename__ = "user_external_identities"
    __table_args__ = (
        UniqueConstraint("provider", "provider_subject", name="uq_external_identity_provider_sub"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    provider_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
