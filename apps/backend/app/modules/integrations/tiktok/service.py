"""TikTok Integration Service Layer (Accounts, Mappings, Video Publishing)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.ssrf import validate_external_url
from app.core.tenancy import TenantContext
from app.modules.integrations.models import IntegrationConnection
from app.modules.integrations.tiktok.adapter import TikTokAdapter
from app.modules.integrations.tiktok.models import (
    TikTokAccount,
    TikTokBusinessMapping,
    TikTokVideo,
    TikTokVideoLifecycleStatus,
)
from app.modules.integrations.tiktok.schemas import (
    TikTokMappingRequestDTO,
    TikTokVideoCreateRequestDTO,
)
from app.modules.integrations.vault import TokenVaultService


def _get_adapter() -> TikTokAdapter:
    return TikTokAdapter()


async def list_tiktok_accounts(
    db: AsyncSession, tenant_context: TenantContext
) -> list[TikTokAccount]:
    stmt = (
        select(TikTokAccount)
        .where(
            TikTokAccount.organization_id == tenant_context.organization.id,
            TikTokAccount.deleted_at.is_(None),
        )
        .order_by(TikTokAccount.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_tiktok_mappings(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
) -> list[TikTokBusinessMapping]:
    stmt = select(TikTokBusinessMapping).where(
        TikTokBusinessMapping.organization_id == tenant_context.organization.id,
        TikTokBusinessMapping.deleted_at.is_(None),
    )
    if business_id is not None:
        stmt = stmt.where(TikTokBusinessMapping.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


async def map_tiktok_account_to_business(
    db: AsyncSession,
    tenant_context: TenantContext,
    dto: TikTokMappingRequestDTO,
) -> TikTokBusinessMapping:
    acct = (
        await db.execute(
            select(TikTokAccount).where(
                TikTokAccount.id == dto.tiktok_account_db_id,
                TikTokAccount.organization_id == tenant_context.organization.id,
                TikTokAccount.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if acct is None:
        raise ResourceNotFoundException("TikTokAccount", str(dto.tiktok_account_db_id))

    existing = (
        await db.execute(
            select(TikTokBusinessMapping).where(
                TikTokBusinessMapping.organization_id == tenant_context.organization.id,
                TikTokBusinessMapping.tiktok_account_db_id == dto.tiktok_account_db_id,
                TikTokBusinessMapping.business_id == dto.business_id,
                TikTokBusinessMapping.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.location_id = dto.location_id
        existing.is_default = dto.is_default
        await db.flush()
        return existing

    mapping = TikTokBusinessMapping(
        organization_id=tenant_context.organization.id,
        tiktok_account_db_id=dto.tiktok_account_db_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        is_default=dto.is_default,
    )
    db.add(mapping)
    await db.flush()
    return mapping


async def list_tiktok_videos(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
) -> list[TikTokVideo]:
    stmt = (
        select(TikTokVideo)
        .where(
            TikTokVideo.organization_id == tenant_context.organization.id,
            TikTokVideo.deleted_at.is_(None),
        )
        .order_by(TikTokVideo.created_at.desc())
    )
    if business_id is not None:
        stmt = stmt.where(TikTokVideo.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


async def get_tiktok_video(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    video_id: uuid.UUID,
) -> TikTokVideo:
    row = (
        await db.execute(
            select(TikTokVideo).where(
                TikTokVideo.id == video_id,
                TikTokVideo.organization_id == tenant_context.organization.id,
                TikTokVideo.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("TikTokVideo", str(video_id))
    return row


async def create_tiktok_video(
    db: AsyncSession,
    *,
    dto: TikTokVideoCreateRequestDTO,
    tenant_context: TenantContext,
    idempotency_key: str | None = None,
) -> TikTokVideo:
    org_id = tenant_context.organization.id
    if idempotency_key:
        existing = (
            await db.execute(
                select(TikTokVideo).where(
                    TikTokVideo.organization_id == org_id,
                    TikTokVideo.idempotency_key == idempotency_key,
                    TikTokVideo.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    acct = (
        await db.execute(
            select(TikTokAccount).where(
                TikTokAccount.id == dto.tiktok_account_db_id,
                TikTokAccount.organization_id == org_id,
                TikTokAccount.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if acct is None:
        raise ResourceNotFoundException("TikTokAccount", str(dto.tiktok_account_db_id))

    if not dto.source_video_url and not dto.source_s3_key:
        raise ValidationException(
            "Either source_video_url or source_s3_key is required for TikTok."
        )

    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == acct.connection_id,
                IntegrationConnection.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()

    access_token = ""
    if conn is not None:
        try:
            vault = TokenVaultService()
            creds = await vault.get_decrypted_credentials(
                db, organization_id=org_id, connection_id=conn.id
            )
            access_token = creds.access_token or ""
        except Exception:
            access_token = ""

    if dto.source_s3_key is not None:
        normalized_key = dto.source_s3_key.lstrip("/")
        expected_prefix = f"tenants/{org_id}/"
        if ".." in normalized_key or not normalized_key.startswith(expected_prefix):
            raise ValidationException(
                "source_s3_key must reside within the caller organization's tenant storage prefix."
            )

    if dto.source_video_url is not None:
        validated_url = await validate_external_url(dto.source_video_url, require_https=True)
        video_url = validated_url
    else:
        normalized_key = str(dto.source_s3_key or "").lstrip("/")
        video_url = f"s3://{settings.S3_BUCKET_NAME}/{normalized_key}"
    adapter = _get_adapter()
    row = TikTokVideo(
        organization_id=org_id,
        tiktok_account_db_id=acct.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        title=dto.title,
        caption=dto.caption or dto.title,
        privacy_level=dto.privacy_level,
        disable_duet=dto.disable_duet,
        disable_comment=dto.disable_comment,
        disable_stitch=dto.disable_stitch,
        source_s3_key=dto.source_s3_key,
        source_video_url=video_url,
        duration_seconds=dto.duration_seconds,
        lifecycle_status=TikTokVideoLifecycleStatus.UPLOADING.value,
        idempotency_key=idempotency_key,
    )
    db.add(row)
    await db.flush()

    try:
        res = await adapter.publish_video_by_url(
            access_token=access_token,
            title=dto.caption or dto.title,
            video_url=video_url,
            privacy_level=dto.privacy_level,
            disable_duet=dto.disable_duet,
            disable_comment=dto.disable_comment,
            disable_stitch=dto.disable_stitch,
        )
        row.publish_id = res.get("publish_id")
        row.tiktok_video_id = res.get("tiktok_video_id")
        row.share_url = res.get("share_url")
        row.lifecycle_status = str(
            res.get("lifecycle_status") or TikTokVideoLifecycleStatus.PROCESSING.value
        )
        if row.lifecycle_status == TikTokVideoLifecycleStatus.PUBLISHED.value:
            row.published_at = datetime.now(timezone.utc)
    except Exception as exc:
        row.lifecycle_status = TikTokVideoLifecycleStatus.FAILED.value
        row.last_error = str(exc)[:500]
    await db.flush()
    return row


async def cancel_tiktok_video(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    video_id: uuid.UUID,
) -> TikTokVideo:
    row = await get_tiktok_video(db, tenant_context, video_id=video_id)
    if row.lifecycle_status in {
        TikTokVideoLifecycleStatus.DRAFT.value,
        TikTokVideoLifecycleStatus.UPLOADING.value,
        TikTokVideoLifecycleStatus.PROCESSING.value,
    }:
        row.lifecycle_status = TikTokVideoLifecycleStatus.CANCELLED.value
        await db.flush()
    return row


async def sync_sandbox_tiktok_account(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    connection_id: uuid.UUID,
    open_id: str,
    display_name: str,
    username: str | None = None,
    scopes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> TikTokAccount:
    org_id = tenant_context.organization.id
    existing = (
        await db.execute(
            select(TikTokAccount).where(
                TikTokAccount.organization_id == org_id,
                TikTokAccount.open_id == open_id,
                TikTokAccount.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if existing is not None:
        existing.display_name = display_name
        existing.username = username
        existing.granted_scopes_json = list(scopes or existing.granted_scopes_json)
        existing.metadata_json = dict(metadata or existing.metadata_json)
        existing.last_synced_at = now
        await db.flush()
        return existing

    acct = TikTokAccount(
        organization_id=org_id,
        connection_id=connection_id,
        open_id=open_id,
        username=username,
        display_name=display_name,
        granted_scopes_json=list(scopes or []),
        metadata_json=dict(metadata or {}),
        last_synced_at=now,
    )
    db.add(acct)
    await db.flush()
    return acct
