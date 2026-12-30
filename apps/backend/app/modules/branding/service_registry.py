"""Dynamic Admin-Configurable Pluggable Service Registry (Telephony, AI, Payments, Social, Messaging)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, String, Text, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import require_platform_admin
from app.modules.identity.models import User


class PlatformServiceConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Dynamic registry of pluggable external & internal services controlled from Admin."""

    __tablename__ = "pluggable_service_registry"

    service_key: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_code: Mapped[str] = mapped_column(String(60), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    encrypted_secret_ref: Mapped[str | None] = mapped_column(Text, nullable=True)


DEFAULT_SERVICE_CATALOG: list[dict[str, Any]] = [
    {
        "service_key": "telephony.sandbox",
        "category": "telephony",
        "display_name": "Sandbox WebRTC Dialer",
        "provider_code": "sandbox",
        "is_enabled": True,
        "is_default": True,
        "public_settings": {"supports_auto_dialer": True, "supports_whisper_barge": True},
    },
    {
        "service_key": "telephony.twilio",
        "category": "telephony",
        "display_name": "Twilio Voice & WebRTC",
        "provider_code": "twilio",
        "is_enabled": False,
        "is_default": False,
        "public_settings": {"region": "us1"},
    },
    {
        "service_key": "telephony.exotel",
        "category": "telephony",
        "display_name": "Exotel Cloud Telephony (India)",
        "provider_code": "exotel",
        "is_enabled": False,
        "is_default": False,
        "public_settings": {"region": "in"},
    },
    {
        "service_key": "telephony.plivo",
        "category": "telephony",
        "display_name": "Plivo Voice API",
        "provider_code": "plivo",
        "is_enabled": False,
        "is_default": False,
        "public_settings": {},
    },
    {
        "service_key": "ai.gemini",
        "category": "ai",
        "display_name": "Google Gemini",
        "provider_code": "gemini",
        "is_enabled": True,
        "is_default": True,
        "public_settings": {"model": "gemini-2.5-flash"},
    },
    {
        "service_key": "ai.openai",
        "category": "ai",
        "display_name": "OpenAI GPT",
        "provider_code": "openai",
        "is_enabled": True,
        "is_default": False,
        "public_settings": {"model": "gpt-4o"},
    },
    {
        "service_key": "ai.claude",
        "category": "ai",
        "display_name": "Anthropic Claude",
        "provider_code": "claude",
        "is_enabled": True,
        "is_default": False,
        "public_settings": {"model": "claude-sonnet-4"},
    },
    {
        "service_key": "payment.stripe",
        "category": "payment",
        "display_name": "Stripe Billing",
        "provider_code": "stripe",
        "is_enabled": True,
        "is_default": True,
        "public_settings": {"currencies": ["USD", "EUR", "GBP"]},
    },
    {
        "service_key": "payment.razorpay",
        "category": "payment",
        "display_name": "Razorpay (India/INR)",
        "provider_code": "razorpay",
        "is_enabled": True,
        "is_default": False,
        "public_settings": {"currencies": ["INR"]},
    },
    {
        "service_key": "payment.paytm",
        "category": "payment",
        "display_name": "Paytm Payment Links",
        "provider_code": "paytm",
        "is_enabled": False,
        "is_default": False,
        "public_settings": {"currencies": ["INR"]},
    },
    {
        "service_key": "messaging.whatsapp",
        "category": "messaging",
        "display_name": "WhatsApp Business Cloud API",
        "provider_code": "whatsapp",
        "is_enabled": True,
        "is_default": True,
        "public_settings": {"csw_hours": 24},
    },
    {
        "service_key": "messaging.wati",
        "category": "messaging",
        "display_name": "Wati WhatsApp Sync",
        "provider_code": "wati",
        "is_enabled": False,
        "is_default": False,
        "public_settings": {},
    },
    {
        "service_key": "messaging.sms_dlt",
        "category": "messaging",
        "display_name": "DLT SMS Gateway",
        "provider_code": "dlt_sms",
        "is_enabled": True,
        "is_default": True,
        "public_settings": {"requires_entity_id": True},
    },
]


class ServiceConfigUpdateDTO(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    is_enabled: bool | None = None
    is_default: bool | None = None
    public_settings: dict[str, Any] | None = None


class ServiceConfigDTO(BaseModel):
    id: uuid.UUID
    service_key: str
    category: str
    display_name: str
    provider_code: str
    is_enabled: bool
    is_default: bool
    public_settings: dict[str, Any]

    model_config = {"from_attributes": True}


registry_router = APIRouter(tags=["Dynamic Service Registry"])


async def _ensure_catalog(db: AsyncSession) -> list[PlatformServiceConfig]:
    existing = {
        r.service_key: r for r in (await db.execute(select(PlatformServiceConfig))).scalars().all()
    }
    for item in DEFAULT_SERVICE_CATALOG:
        if item["service_key"] not in existing:
            row = PlatformServiceConfig(**item)
            db.add(row)
            existing[item["service_key"]] = row
    await db.flush()
    return sorted(existing.values(), key=lambda x: (x.category, x.service_key))


@registry_router.get(
    "/public/enabled-services",
    response_model=StandardResponseEnvelope[list[ServiceConfigDTO]],
    summary="List currently enabled pluggable services across all categories",
)
async def list_enabled_services(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ServiceConfigDTO]]:
    all_rows = await _ensure_catalog(db)
    enabled = [ServiceConfigDTO.model_validate(r) for r in all_rows if r.is_enabled]
    return StandardResponseEnvelope(success=True, data=enabled)


@registry_router.get(
    "/platform/services/registry",
    response_model=StandardResponseEnvelope[list[ServiceConfigDTO]],
    summary="List all pluggable service adapters for Super Admin configuration",
)
async def admin_list_service_registry(
    _admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ServiceConfigDTO]]:
    all_rows = await _ensure_catalog(db)
    return StandardResponseEnvelope(
        success=True,
        data=[ServiceConfigDTO.model_validate(r) for r in all_rows],
    )


@registry_router.put(
    "/platform/services/registry/{service_key}",
    response_model=StandardResponseEnvelope[ServiceConfigDTO],
    summary="Enable, disable, set default, or configure a pluggable service adapter",
)
async def admin_update_service_registry(
    service_key: str,
    payload: ServiceConfigUpdateDTO,
    _admin: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ServiceConfigDTO]:
    all_rows = await _ensure_catalog(db)
    target = next((r for r in all_rows if r.service_key == service_key), None)
    if target is None:
        target = PlatformServiceConfig(
            service_key=service_key,
            category=service_key.split(".")[0] if "." in service_key else "custom",
            display_name=payload.display_name or service_key,
            provider_code=service_key.split(".")[-1],
            is_enabled=payload.is_enabled if payload.is_enabled is not None else True,
            is_default=bool(payload.is_default),
            public_settings=payload.public_settings or {},
        )
        db.add(target)
    else:
        if payload.display_name is not None:
            target.display_name = payload.display_name
        if payload.is_enabled is not None:
            target.is_enabled = payload.is_enabled
        if payload.is_default is not None:
            if payload.is_default:
                for other in all_rows:
                    if other.category == target.category:
                        other.is_default = False
            target.is_default = payload.is_default
        if payload.public_settings is not None:
            target.public_settings = payload.public_settings
    await db.flush()
    return StandardResponseEnvelope(success=True, data=ServiceConfigDTO.model_validate(target))
