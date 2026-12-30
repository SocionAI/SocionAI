"""Phase 4 Models & Router: White-Labeling, Developer API Keys/Webhooks, Role Simulator & Compliance."""

from __future__ import annotations

import hashlib
import ipaddress
import secrets
import uuid
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Uuid, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import ROLE_PERMISSIONS, PlatformPermission
from app.core.database import get_db_session
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import (
    TenantContext,
    get_current_tenant_context,
    require_platform_permission,
)
from app.modules.identity.models import User


class WhiteLabelConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "white_label_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    brand_name: Mapped[str] = mapped_column(String(160), nullable=False)
    custom_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(32), default="#E32200", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(32), default="#100D08", nullable=False)
    support_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TenantApiKey(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_api_keys"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(24), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    scopes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class TenantWebhookSubscription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tenant_webhook_subscriptions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    target_url: Mapped[str] = mapped_column(String(500), nullable=False)
    events_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    signing_secret_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DataRetentionPolicy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "data_retention_policies"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False)
    archive_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class ComplianceExportJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "compliance_export_jobs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    export_type: Mapped[str] = mapped_column(String(64), default="GDPR_FULL", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


def _validate_public_https_url(url: str) -> str:
    from app.core.ssrf import validate_external_url_sync

    candidate = url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValidationException("Webhook URL must be a valid http/https URL.")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".local"):
        raise ValidationException("Webhook URL cannot target localhost or internal hostnames.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValidationException("Webhook URL cannot target private or link-local IP ranges.")
    except ValueError:
        pass
    try:
        validate_external_url_sync(candidate)
    except Exception as exc:
        raise ValidationException(
            "Webhook URL failed SSRF validation (must resolve to a public IP)."
        ) from exc
    return candidate


class WhiteLabelUpsertDTO(BaseModel):
    brand_name: str = Field(min_length=2, max_length=160)
    custom_domain: str | None = Field(default=None, max_length=255)
    logo_url: str | None = Field(default=None, max_length=500)
    primary_color: str = Field(default="#E32200", max_length=32)
    accent_color: str = Field(default="#100D08", max_length=32)
    support_email: str | None = Field(default=None, max_length=255)


class ApiKeyCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    scopes: list[str] = Field(default_factory=lambda: ["read:analytics", "write:posts"])


class WebhookCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    target_url: str = Field(min_length=8, max_length=500)
    events: list[str] = Field(default_factory=lambda: ["post.published", "lead.created"])


class RetentionPolicyCreateDTO(BaseModel):
    resource_type: str = Field(min_length=2, max_length=80)
    retention_days: int = Field(default=365, ge=30, le=3650)
    archive_enabled: bool = True


class ComplianceExportCreateDTO(BaseModel):
    export_type: str = Field(default="GDPR_FULL", max_length=64)


ecosystem_router = APIRouter(tags=["White-Label, Developer Ecosystem & Compliance"])


@ecosystem_router.get("/whitelabel", response_model=StandardResponseEnvelope[dict[str, Any] | None])
async def get_whitelabel_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any] | None]:
    row = (
        await db.execute(
            select(WhiteLabelConfig).where(WhiteLabelConfig.organization_id == ctx.organization.id)
        )
    ).scalar_one_or_none()
    if row is None:
        return StandardResponseEnvelope(data=None)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "brand_name": row.brand_name,
            "custom_domain": row.custom_domain,
            "logo_url": row.logo_url,
            "primary_color": row.primary_color,
            "accent_color": row.accent_color,
            "support_email": row.support_email,
            "is_active": row.is_active,
        }
    )


@ecosystem_router.put("/whitelabel", response_model=StandardResponseEnvelope[dict[str, Any]])
async def upsert_whitelabel_endpoint(
    dto: WhiteLabelUpsertDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = (
        await db.execute(
            select(WhiteLabelConfig).where(WhiteLabelConfig.organization_id == ctx.organization.id)
        )
    ).scalar_one_or_none()
    if row is None:
        row = WhiteLabelConfig(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            brand_name=dto.brand_name.strip(),
            custom_domain=dto.custom_domain,
            logo_url=dto.logo_url,
            primary_color=dto.primary_color,
            accent_color=dto.accent_color,
            support_email=dto.support_email,
        )
        db.add(row)
    else:
        row.brand_name = dto.brand_name.strip()
        row.custom_domain = dto.custom_domain
        row.logo_url = dto.logo_url
        row.primary_color = dto.primary_color
        row.accent_color = dto.accent_color
        row.support_email = dto.support_email
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "brand_name": row.brand_name,
            "custom_domain": row.custom_domain,
            "primary_color": row.primary_color,
            "accent_color": row.accent_color,
            "is_active": row.is_active,
        }
    )


@ecosystem_router.get(
    "/developer/api-keys", response_model=StandardResponseEnvelope[list[dict[str, Any]]]
)
async def list_api_keys_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(TenantApiKey)
                .where(TenantApiKey.organization_id == ctx.organization.id)
                .order_by(desc(TenantApiKey.created_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "name": r.name,
                "key_prefix": r.key_prefix,
                "scopes": r.scopes_json,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    )


@ecosystem_router.post(
    "/developer/api-keys",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_api_key_endpoint(
    dto: ApiKeyCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    raw_secret = f"socionai_live_{secrets.token_urlsafe(24)}"
    key_prefix = raw_secret[:14]
    key_hash = hashlib.sha256(raw_secret.encode("utf-8")).hexdigest()
    row = TenantApiKey(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        name=dto.name.strip(),
        key_prefix=key_prefix,
        key_hash=key_hash,
        scopes_json=dto.scopes,
        status="ACTIVE",
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "name": row.name,
            "key_prefix": row.key_prefix,
            "plain_secret_once": raw_secret,
            "scopes": row.scopes_json,
        }
    )


@ecosystem_router.delete(
    "/developer/api-keys/{key_id}", response_model=StandardResponseEnvelope[dict[str, Any]]
)
async def revoke_api_key_endpoint(
    key_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = (
        await db.execute(
            select(TenantApiKey).where(
                TenantApiKey.id == key_id,
                TenantApiKey.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("API key not found.")
    await db.delete(row)
    await db.commit()
    return StandardResponseEnvelope(data={"id": str(key_id), "revoked": True})


@ecosystem_router.get(
    "/developer/webhooks", response_model=StandardResponseEnvelope[list[dict[str, Any]]]
)
async def list_webhooks_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(TenantWebhookSubscription)
                .where(TenantWebhookSubscription.organization_id == ctx.organization.id)
                .order_by(desc(TenantWebhookSubscription.created_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "name": r.name,
                "target_url": r.target_url,
                "events": r.events_json,
                "is_active": r.is_active,
            }
            for r in rows
        ]
    )


@ecosystem_router.post(
    "/developer/webhooks",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_webhook_endpoint(
    dto: WebhookCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    safe_url = _validate_public_https_url(dto.target_url)
    secret = secrets.token_hex(24)
    row = TenantWebhookSubscription(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        name=dto.name.strip(),
        target_url=safe_url,
        events_json=dto.events,
        signing_secret_hash=hashlib.sha256(secret.encode("utf-8")).hexdigest(),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "name": row.name,
            "target_url": row.target_url,
            "signing_secret_once": secret,
        }
    )


@ecosystem_router.get(
    "/admin/role-simulator", response_model=StandardResponseEnvelope[dict[str, Any]]
)
async def simulate_role_permissions_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_READ.value))
    ],
    role: str = Query(default="ORG_ADMIN"),
) -> StandardResponseEnvelope[dict[str, Any]]:
    matched = None
    for role_key, perms in ROLE_PERMISSIONS.items():
        key_str = role_key.value if hasattr(role_key, "value") else str(role_key)
        if key_str.upper() == role.upper():
            matched = (key_str, sorted(p.value if hasattr(p, "value") else str(p) for p in perms))
            break
    if matched is None:
        available = [k.value if hasattr(k, "value") else str(k) for k in ROLE_PERMISSIONS]
        return StandardResponseEnvelope(
            data={"role": role, "found": False, "permissions": [], "available_roles": available}
        )
    return StandardResponseEnvelope(
        data={
            "role": matched[0],
            "found": True,
            "permissions": matched[1],
            "permission_count": len(matched[1]),
        }
    )


@ecosystem_router.get(
    "/compliance/retention", response_model=StandardResponseEnvelope[list[dict[str, Any]]]
)
async def list_retention_policies_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(DataRetentionPolicy)
                .where(DataRetentionPolicy.organization_id == ctx.organization.id)
                .order_by(desc(DataRetentionPolicy.created_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "resource_type": r.resource_type,
                "retention_days": r.retention_days,
                "archive_enabled": r.archive_enabled,
                "status": r.status,
            }
            for r in rows
        ]
    )


@ecosystem_router.post(
    "/compliance/retention",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_retention_policy_endpoint(
    dto: RetentionPolicyCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = DataRetentionPolicy(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        resource_type=dto.resource_type.strip().upper(),
        retention_days=dto.retention_days,
        archive_enabled=dto.archive_enabled,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "resource_type": row.resource_type,
            "retention_days": row.retention_days,
            "status": row.status,
        }
    )


@ecosystem_router.get(
    "/compliance/exports", response_model=StandardResponseEnvelope[list[dict[str, Any]]]
)
async def list_compliance_exports_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(ComplianceExportJob)
                .where(ComplianceExportJob.organization_id == ctx.organization.id)
                .order_by(desc(ComplianceExportJob.created_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "export_type": r.export_type,
                "status": r.status,
                "record_count": r.record_count,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    )


@ecosystem_router.post(
    "/compliance/exports",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
)
async def create_compliance_export_endpoint(
    dto: ComplianceExportCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = ComplianceExportJob(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        export_type=dto.export_type.strip().upper(),
        status="COMPLETED",
        requested_by_user_id=ctx.user.id,
        record_count=1,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return StandardResponseEnvelope(
        data={
            "id": str(row.id),
            "export_type": row.export_type,
            "status": row.status,
            "created_at": row.created_at.isoformat(),
        }
    )
