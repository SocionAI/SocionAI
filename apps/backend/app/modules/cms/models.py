"""SQLAlchemy 2.0 models for Dynamic CMS Pages & Versioned Content Sections."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CmsPage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Managed public/onboarding/legal/announcement page."""

    __tablename__ = "cms_pages"

    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    page_type: Mapped[str] = mapped_column(String(50), nullable=False, default="MARKETING")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PUBLISHED", index=True)
    seo_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    og_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    published_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    versions: Mapped[list["CmsPageVersion"]] = relationship(
        "CmsPageVersion", back_populates="page", cascade="all, delete-orphan"
    )


class CmsPageVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable version snapshot of ordered CMS page sections."""

    __tablename__ = "cms_page_versions"
    __table_args__ = (UniqueConstraint("page_id", "version", name="uq_cms_page_version"),)

    page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cms_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    change_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    page: Mapped["CmsPage"] = relationship("CmsPage", back_populates="versions")
