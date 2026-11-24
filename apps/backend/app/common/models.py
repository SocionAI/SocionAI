"""
SQLAlchemy 2.0 Declarative Base & Reusable Model Mixins.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Universal Declarative Base for all platform models."""

    pass


class UUIDPrimaryKeyMixin:
    """Mixin adding an indexed UUID primary key."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
        nullable=False,
    )


class TimestampMixin:
    """Mixin adding UTC timezone-aware created_at and updated_at tracking."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class SoftDeleteMixin:
    """Mixin adding enterprise soft-delete capability."""

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    def mark_deleted(self) -> None:
        """Marks the entity as soft-deleted."""
        self.is_deleted = True
        self.deleted_at = datetime.now(timezone.utc)


class SystemHealthAudit(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Foundational infrastructure connectivity validation table."""

    __tablename__ = "system_health_audit"

    component: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
