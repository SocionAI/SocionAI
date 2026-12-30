"""SQLAlchemy 2.0 models for Platform Brand, Navigation & Tenant White-Label Overrides."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PlatformBrandConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Versioned platform-wide brand, visual appearance & navigation configuration."""

    __tablename__ = "platform_brand_configs"

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT", index=True)

    # Brand Identity
    product_name: Mapped[str] = mapped_column(String(120), nullable=False, default="SocionAI")
    short_name: Mapped[str] = mapped_column(String(60), nullable=False, default="Socion")
    tagline: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="Enterprise Agentic AI for Social Marketing & Revenue Growth",
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default=(
            "Autonomous multi-agent social marketing, omnichannel CRM, cloud telephony, "
            "and revenue operations platform."
        ),
    )
    logo_light_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    logo_dark_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    favicon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    app_icon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    login_banner_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    support_email: Mapped[str] = mapped_column(
        String(180), nullable=False, default="support@socionai.example.com"
    )

    # Visual Appearance & Navigation JSONB
    palette_tokens: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    typography_tokens: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    component_styles: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    navigation_schema: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    third_party_licenses: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    custom_css: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Governance
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    change_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)


class TenantBrandOverride(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Organization-level white-label branding & custom domain overrides (RLS-enforced)."""

    __tablename__ = "tenant_brand_overrides"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    custom_domain: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    domain_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    product_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    short_name: Mapped[str | None] = mapped_column(String(60), nullable=True)
    tagline: Mapped[str | None] = mapped_column(String(255), nullable=True)
    logo_light_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    logo_dark_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    favicon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    palette_tokens: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    typography_tokens: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    navigation_overrides: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
