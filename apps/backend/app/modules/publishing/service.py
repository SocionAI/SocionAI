"""
Omnichannel Content Calendar & Publishing Scheduler Domain Service (Prompt 28).
Coordinates RBAC, Tenant/Agency/Business/Branch isolation, Timezone/DST safety,
Pre-flight Channel Validation, AI Creative Studio Reuse, S3 Media Staging,
Atomic Quota Reservation/Release, Distributed Worker Locking & Reconciliation,
Notifications, Queue Controls, and Immutable Audit Logging.
"""

from __future__ import annotations

import secrets
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, func, or_, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
    confirm_usage,
    release_reservation,
    reserve_quota,
)
from app.core.exceptions import ConflictException, ResourceNotFoundException, ValidationException
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.core.storage import build_presigned_media_url, head_object
from app.core.tenancy import TenantContext
from app.modules.ai_engine import service as ai_service
from app.modules.business import services as business_service
from app.modules.business.services import authorize_business_access
from app.modules.integrations import services as int_services
from app.modules.publishing.channel_adapters import PublishingAdapterRegistry
from app.modules.publishing.models import (
    ContentSchedule,
    PublishingAttempt,
    PublishingAttemptStatus,
    PublishingAuditLog,
    PublishingLifecycleStatus,
    PublishingMediaAsset,
    PublishingMediaState,
    PublishingNotificationType,
    PublishingTarget,
)
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.publishing.ports import ConnectedDestinationAccount, PublishingDispatchRequest
from app.modules.publishing.schemas import (
    CalendarItemDTO,
    CalendarQueryResponseDTO,
    ContentScheduleDTO,
    DestinationAccountDTO,
    DuplicateScheduleRequestDTO,
    ImportAiMediaRequestDTO,
    MediaPresignRequestDTO,
    MediaPresignResponseDTO,
    PreflightValidationResponseDTO,
    PublishingHistoryResponseDTO,
    PublishingHistorySummaryDTO,
    PublishingMediaAssetDTO,
    PublishingQueueResponseDTO,
    PublishingTargetDTO,
    RescheduleRequestDTO,
    ScheduleCreateRequestDTO,
    ScheduleUpdateRequestDTO,
    TargetValidateRequestDTO,
    TargetValidationItemDTO,
)
from app.modules.publishing.state_machine import (
    CANCELLED,
    DRAFT,
    FAILED,
    PAUSED,
    PENDING_APPROVAL,
    PROCESSING,
    PUBLISHED,
    PUBLISHING,
    QUEUED,
    REQUIRES_ATTENTION,
    REVISION_REQUESTED,
    SCHEDULED,
    UPLOADING,
    compute_aggregate_schedule_status,
    validate_target_transition,
)
from app.modules.publishing.timezone_utils import (
    build_calendar_range_bounds,
    format_utc_in_timezone,
    resolve_default_timezone,
    resolve_schedule_datetime,
    validate_timezone_name,
)
from app.modules.publishing.validators import (
    SUPPORTED_CONTENT_TYPES,
    validate_presign_media_descriptor,
    validate_safe_link_url,
    validate_target_content_and_media,
)
from app.modules.tenancy import services as tenancy_service

logger = get_logger("socionai.publishing.service")

_LOCK_RELEASE_LUA = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('del', KEYS[1]) else return 0 end"
)


def _require_perm(tenant_context: TenantContext, permission: str) -> None:
    if not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)


async def _record_audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    schedule_id: uuid.UUID | None = None,
    target_id: uuid.UUID | None = None,
    severity: str = "INFO",
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        PublishingAuditLog(
            id=uuid.uuid4(),
            organization_id=organization_id,
            business_id=business_id,
            location_id=location_id,
            actor_user_id=actor_user_id,
            schedule_id=schedule_id,
            target_id=target_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            severity=severity,
            details_json=dict(details or {}),
        )
    )
    await db.flush()


async def _build_worker_tenant_context(
    db: AsyncSession, organization_id: uuid.UUID
) -> TenantContext:
    """Constructs a tenant-bound context via public Tenancy services (never bypasses RLS)."""
    org = await tenancy_service.get_organization_by_id(db, organization_id)
    members = await tenancy_service.list_organization_members(db, organization_id)
    chosen = next(
        ((m, u) for m, u in members if str(m.role).upper() == "OWNER"),
        members[0] if members else None,
    )
    if chosen is None:
        raise ResourceNotFoundException("OrganizationMember", str(organization_id))
    membership, user = chosen
    return TenantContext(
        user=user,
        organization=org,
        membership=membership,
        role="OWNER",
    )


async def _resolve_business_and_branch_timezone(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID,
    location_id: uuid.UUID | None,
    requested_timezone: str | None,
) -> str:
    biz = await business_service.get_business(db, business_id, organization_id)
    loc_tz: str | None = None
    if location_id is not None:
        loc = await business_service.get_location(db, location_id, business_id, organization_id)
        loc_tz = getattr(loc, "timezone", None)
    biz_tz = getattr(biz, "timezone", None)
    return resolve_default_timezone(
        requested_timezone=requested_timezone,
        location_timezone=loc_tz,
        business_timezone=biz_tz,
        organization_timezone="UTC",
    )


async def _validate_assigned_user(
    db: AsyncSession, *, organization_id: uuid.UUID, assigned_user_id: uuid.UUID | None
) -> None:
    if assigned_user_id is None:
        return
    members = await tenancy_service.list_organization_members(db, organization_id)
    valid_ids = {u.id for _, u in members}
    if assigned_user_id not in valid_ids:
        raise ValidationException(
            "Assigned user is not an active member of the current organization.",
            details={"assigned_user_id": str(assigned_user_id)},
        )


async def _load_media_assets_map(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    media_ids: list[uuid.UUID] | list[str],
    require_ready: bool = True,
) -> dict[str, dict[str, Any]]:
    if not media_ids:
        return {}
    uuids: list[uuid.UUID] = []
    for raw in media_ids:
        uuids.append(raw if isinstance(raw, uuid.UUID) else uuid.UUID(str(raw)))
    rows = list(
        (
            await db.execute(
                select(PublishingMediaAsset).where(
                    PublishingMediaAsset.organization_id == organization_id,
                    PublishingMediaAsset.id.in_(uuids),
                    PublishingMediaAsset.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    by_id = {str(r.id): r for r in rows}
    missing = [str(u) for u in uuids if str(u) not in by_id]
    if missing:
        raise ResourceNotFoundException("PublishingMediaAsset", ", ".join(missing))

    out: dict[str, dict[str, Any]] = {}
    for uid_str, row in by_id.items():
        if require_ready and row.upload_state != PublishingMediaState.READY.value:
            raise ValidationException(
                f"Media asset '{row.filename}' is in state '{row.upload_state}'; complete upload before scheduling."
            )
        out[uid_str] = {
            "id": str(row.id),
            "media_kind": row.media_kind,
            "filename": row.filename,
            "mime_type": row.mime_type,
            "byte_length": int(row.byte_length),
            "width": row.width,
            "height": row.height,
            "duration_seconds": row.duration_seconds,
            "aspect_ratio": row.aspect_ratio,
            "s3_key": row.s3_key,
            "media_ref_token": row.media_ref_token,
            "source_url": (row.metadata_json or {}).get("source_url"),
        }
    return out


def _serialize_media_dto(row: PublishingMediaAsset) -> PublishingMediaAssetDTO:
    preview: str | None = None
    if row.s3_key and row.upload_state == PublishingMediaState.READY.value:
        try:
            preview = build_presigned_media_url(row.s3_key, expires_in_seconds=900, method="GET")
        except Exception:
            preview = None
    return PublishingMediaAssetDTO(
        id=row.id,
        organization_id=row.organization_id,
        business_id=row.business_id,
        location_id=row.location_id,
        ai_media_asset_id=row.ai_media_asset_id,
        media_kind=row.media_kind,
        filename=row.filename,
        mime_type=row.mime_type,
        byte_length=row.byte_length,
        width=row.width,
        height=row.height,
        duration_seconds=row.duration_seconds,
        aspect_ratio=row.aspect_ratio,
        media_ref_token=row.media_ref_token,
        upload_state=row.upload_state,
        is_ai_generated=row.is_ai_generated,
        preview_url=preview,
        created_at=row.created_at,
    )


def _serialize_target_dto(t: PublishingTarget) -> PublishingTargetDTO:
    return PublishingTargetDTO(
        id=t.id,
        schedule_id=t.schedule_id,
        business_id=t.business_id,
        location_id=t.location_id,
        provider_key=t.provider_key,
        external_account_ref_id=t.external_account_ref_id,
        destination_label=t.destination_label,
        account_type=t.account_type,
        platform_variant_payload_json=dict(t.platform_variant_payload_json or {}),
        media_asset_ids_json=list(t.media_asset_ids_json or []),
        warning_flags_json=list(t.warning_flags_json or []),
        status=t.status,
        timezone=t.timezone,
        scheduled_at_utc=t.scheduled_at_utc,
        scheduled_local_iso=format_utc_in_timezone(t.scheduled_at_utc, t.timezone),
        queued_at=t.queued_at,
        started_at=t.started_at,
        published_at=t.published_at,
        external_post_id=t.external_post_id,
        external_post_url=t.external_post_url,
        downstream_entity_type=t.downstream_entity_type,
        downstream_entity_id=t.downstream_entity_id,
        attempt_count=t.attempt_count,
        max_attempts=t.max_attempts,
        next_retry_at=t.next_retry_at,
        last_error_code=t.last_error_code,
        last_error_message=t.last_error_message,
        ambiguous_provider_state=t.ambiguous_provider_state,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


def _serialize_schedule_dto(
    sched: ContentSchedule, *, extra_warnings: list[str] | None = None
) -> ContentScheduleDTO:
    meta = dict(sched.metadata_json or {})
    stored_warnings = list(meta.get("warnings") or [])
    if extra_warnings:
        for w in extra_warnings:
            if w not in stored_warnings:
                stored_warnings.append(w)
    return ContentScheduleDTO(
        id=sched.id,
        organization_id=sched.organization_id,
        business_id=sched.business_id,
        location_id=sched.location_id,
        ai_content_id=sched.ai_content_id,
        assigned_user_id=sched.assigned_user_id,
        created_by_user_id=sched.created_by_user_id,
        title=sched.title,
        base_body=sched.base_body,
        link_url=sched.link_url,
        hashtags_json=list(sched.hashtags_json or []),
        media_asset_ids_json=list(sched.media_asset_ids_json or []),
        content_type=sched.content_type,
        content_category=sched.content_category,
        campaign_label=sched.campaign_label,
        timezone=sched.timezone,
        scheduled_at_utc=sched.scheduled_at_utc,
        scheduled_local_iso=sched.scheduled_local_iso
        or format_utc_in_timezone(sched.scheduled_at_utc, sched.timezone),
        is_immediate=sched.is_immediate,
        aggregate_status=sched.aggregate_status,
        source_mode=sched.source_mode,
        current_version_number=int(getattr(sched, "current_version_number", 1) or 1),
        approval_status=str(getattr(sched, "approval_status", "NONE") or "NONE"),
        active_approval_instance_id=getattr(sched, "active_approval_instance_id", None),
        approved_version_number=getattr(sched, "approved_version_number", None),
        approved_at=getattr(sched, "approved_at", None),
        reserved_publish_at=getattr(sched, "reserved_publish_at", None),
        created_at=sched.created_at,
        updated_at=sched.updated_at,
        targets=[_serialize_target_dto(t) for t in (sched.targets or []) if not t.is_deleted],
        warnings=stored_warnings,
    )


async def _enforce_schedule_approval_gate(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    sched: ContentSchedule,
    actor_user_id: uuid.UUID | None,
    operation_name: str,
) -> Any:
    """Authoritative schedule approval check using centralized Approvals Gatekeeper."""
    from app.modules.ai_engine.models import AiGeneratedContent
    from app.modules.approvals.gatekeeper import (
        assert_publishable,
        compute_content_snapshot_hash,
    )

    sched_state = sa_inspect(sched)
    if sched_state.session is not None and "targets" in sched_state.unloaded:
        loaded_targets = list(
            (
                await db.execute(
                    select(PublishingTarget).where(
                        PublishingTarget.schedule_id == sched.id,
                        PublishingTarget.organization_id == organization_id,
                        PublishingTarget.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
    else:
        loaded_targets = [t for t in (sched.targets or []) if not t.is_deleted]

    tgts_snap = [
        {
            "provider_key": t.provider_key,
            "external_account_ref_id": t.external_account_ref_id,
            "platform_variant_payload": dict(t.platform_variant_payload_json or {}),
            "media_asset_ids": list(t.media_asset_ids_json or []),
        }
        for t in loaded_targets
    ]
    snap_hash = compute_content_snapshot_hash(
        title=sched.title,
        base_body=sched.base_body,
        link_url=sched.link_url,
        hashtags=sched.hashtags_json,
        media_asset_ids=sched.media_asset_ids_json,
        targets_payload=tgts_snap,
    )
    ai_obj = (
        (
            await db.execute(
                select(AiGeneratedContent).where(
                    AiGeneratedContent.id == sched.ai_content_id,
                    AiGeneratedContent.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if getattr(sched, "ai_content_id", None) is not None
        else None
    )
    return await assert_publishable(
        db,
        organization_id=organization_id,
        business_id=sched.business_id,
        location_id=sched.location_id,
        actor_user_id=actor_user_id,
        content_type=sched.content_type,
        platforms=[t.provider_key for t in loaded_targets],
        content_schedule_id=sched.id,
        ai_content_id=sched.ai_content_id,
        current_version_number=int(getattr(sched, "current_version_number", 1) or 1),
        current_snapshot_hash=snap_hash,
        explicit_approval_status=str(getattr(sched, "approval_status", "NONE") or "NONE"),
        schedule_obj=sched,
        ai_content_obj=ai_obj,
        operation_name=operation_name,
    )


async def _enforce_scheduled_quota(
    db: AsyncSession, *, organization_id: uuid.UUID, ttl_minutes: int
) -> uuid.UUID:
    decision = await check_entitlement(
        db, organization_id, "publishing.scheduled.max", requested_units=1
    )
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key="publishing.scheduled.max",
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code, message=decision.message, feature_key="publishing.scheduled.max"
        )

    if not decision.is_unlimited and decision.allowance is not None:
        active_scheduled_cnt = int(
            (
                await db.execute(
                    select(func.count(ContentSchedule.id)).where(
                        ContentSchedule.organization_id == organization_id,
                        ContentSchedule.is_deleted.is_(False),
                        ContentSchedule.aggregate_status.in_(
                            [SCHEDULED, QUEUED, PROCESSING, UPLOADING, PUBLISHING, PAUSED]
                        ),
                    )
                )
            ).scalar_one()
            or 0
        )
        if active_scheduled_cnt >= decision.allowance:
            raise QuotaExhaustedException(
                message=(
                    f"Active scheduled posts quota reached ({active_scheduled_cnt}/{decision.allowance})."
                ),
                feature_key="publishing.scheduled.max",
                allowance=decision.allowance,
                consumed=active_scheduled_cnt,
            )

    reservation = await reserve_quota(
        db,
        organization_id=organization_id,
        feature_key="publishing.scheduled.max",
        units=1,
        ttl_minutes=max(60, ttl_minutes),
    )
    return reservation.id


async def _release_schedule_reservation_if_complete(
    db: AsyncSession, *, schedule: ContentSchedule
) -> None:
    if schedule.reservation_id is None:
        return
    active_states = {SCHEDULED, QUEUED, PROCESSING, UPLOADING, PUBLISHING, PAUSED}
    has_pending = any(
        (not t.is_deleted) and (t.status in active_states) for t in (schedule.targets or [])
    )
    if has_pending:
        return
    try:
        await release_reservation(
            db,
            reservation_id=schedule.reservation_id,
            organization_id=schedule.organization_id,
        )
    except Exception:
        pass
    schedule.reservation_id = None


# ── Connected Destinations & Pre-Flight Validation ────────────────────────────


async def list_publishable_destinations(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    provider_key: str | None = None,
) -> list[DestinationAccountDTO]:
    _require_perm(tenant_context, Permission.POSTS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=business_id,
            permission=Permission.POSTS_VIEW.value,
        )

    provider_keys = (
        [provider_key.lower().strip()]
        if provider_key
        else PublishingAdapterRegistry.supported_providers()
    )
    items: list[DestinationAccountDTO] = []
    for pkey in provider_keys:
        adapter = PublishingAdapterRegistry.get_adapter(pkey)
        dests = await adapter.list_publishable_destinations(
            db, tenant_context=tenant_context, business_id=business_id
        )
        for d in dests:
            if d.business_id is not None and not tenant_context.allows_business(d.business_id):
                continue
            items.append(
                DestinationAccountDTO(
                    provider_key=d.provider_key,
                    external_account_ref_id=d.external_account_ref_id,
                    integration_connection_id=d.integration_connection_id,
                    destination_label=d.destination_label,
                    account_type=d.account_type,
                    connection_status=d.connection_status,
                    business_id=d.business_id,
                    location_id=d.location_id,
                    is_eligible_to_publish=d.is_eligible_to_publish,
                    ineligible_reason=d.ineligible_reason,
                    granted_scopes=d.granted_scopes,
                    metadata=d.metadata,
                )
            )
    return items


async def _validate_targets_internal(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    title: str,
    base_body: str,
    link_url: str | None,
    hashtags: list[str],
    media_asset_ids: list[uuid.UUID],
    content_type: str,
    targets: list[Any],
    require_ready_media: bool = True,
) -> tuple[list[TargetValidationItemDTO], dict[str, ConnectedDestinationAccount]]:
    org_id = tenant_context.organization.id
    all_media_ids: list[uuid.UUID] = list(media_asset_ids)
    for t in targets:
        if t.media_asset_ids:
            all_media_ids.extend(t.media_asset_ids)
    media_map = await _load_media_assets_map(
        db, organization_id=org_id, media_ids=all_media_ids, require_ready=require_ready_media
    )

    resolved_dests: dict[str, ConnectedDestinationAccount] = {}
    results: list[TargetValidationItemDTO] = []

    for tgt in targets:
        pkey = tgt.provider_key.lower().strip()
        adapter = PublishingAdapterRegistry.get_adapter(pkey)
        dest_key = f"{pkey}:{tgt.external_account_ref_id}"
        is_eligible = True
        dest_errors: list[str] = []
        dest_label = tgt.destination_label
        acct_meta: dict[str, Any] = {}

        try:
            dest = await adapter.validate_destination_eligibility(
                db,
                tenant_context=tenant_context,
                external_account_ref_id=tgt.external_account_ref_id,
            )
            if dest.business_id is not None and dest.business_id != business_id:
                dest_errors.append(
                    f"Destination '{dest.destination_label}' is mapped to a different Business ID."
                )
                is_eligible = False
            if not dest.is_eligible_to_publish:
                dest_errors.append(
                    dest.ineligible_reason
                    or f"Destination '{dest.destination_label}' is not eligible for publishing."
                )
                is_eligible = False
            dest_label = dest.destination_label
            acct_meta = dict(dest.metadata or {})
            resolved_dests[dest_key] = dest
        except ResourceNotFoundException:
            is_eligible = False
            dest_errors.append(
                f"Connected destination '{tgt.external_account_ref_id}' for '{pkey}' was not found."
            )

        tgt_media_ids = tgt.media_asset_ids if tgt.media_asset_ids is not None else media_asset_ids
        tgt_media = [media_map[str(mid)] for mid in tgt_media_ids if str(mid) in media_map]

        res = validate_target_content_and_media(
            provider_key=pkey,
            base_title=title,
            base_body=base_body,
            link_url=link_url,
            hashtags=hashtags,
            content_type=content_type.upper(),
            variant_payload=dict(tgt.variant_payload or {}),
            media_assets=tgt_media,
            account_metadata=acct_meta,
        )

        combined_errors = dest_errors + res.errors
        # Verify WhatsApp template + opt-in if WhatsApp target
        if pkey == "whatsapp_business" and is_eligible and tgt.variant_payload:
            tpl_id = str(tgt.variant_payload.get("whatsapp_template_db_id") or "")
            contact_id = str(tgt.variant_payload.get("whatsapp_contact_db_id") or "")
            approved_ids = {t["id"] for t in acct_meta.get("approved_templates", [])}
            opted_ids = {c["id"] for c in acct_meta.get("opted_in_contacts", [])}
            if tpl_id and tpl_id not in approved_ids:
                combined_errors.append(
                    f"WhatsApp template '{tpl_id}' is not APPROVED for this WhatsApp Business phone."
                )
            if contact_id and contact_id not in opted_ids:
                combined_errors.append(
                    f"WhatsApp contact '{contact_id}' is missing explicit OPTED_IN consent."
                )

        results.append(
            TargetValidationItemDTO(
                provider_key=pkey,
                external_account_ref_id=tgt.external_account_ref_id,
                destination_label=dest_label,
                is_valid=len(combined_errors) == 0,
                is_eligible=is_eligible,
                errors=combined_errors,
                warnings=res.warnings,
                character_count=res.character_count,
                character_limit=res.character_limit,
            )
        )
    return results, resolved_dests


async def preflight_validate_targets(
    db: AsyncSession, *, tenant_context: TenantContext, dto: TargetValidateRequestDTO
) -> PreflightValidationResponseDTO:
    _require_perm(tenant_context, Permission.POSTS_VIEW.value)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_VIEW.value,
    )
    items, _ = await _validate_targets_internal(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        title=dto.title,
        base_body=dto.base_body,
        link_url=dto.link_url,
        hashtags=dto.hashtags,
        media_asset_ids=dto.media_asset_ids,
        content_type=dto.content_type,
        targets=dto.targets,
        require_ready_media=False,
    )
    return PreflightValidationResponseDTO(
        is_valid=all(i.is_valid and i.is_eligible for i in items),
        results=items,
    )


# ── Media Staging & AI Creative Studio Asset Import ───────────────────────────


async def presign_media_upload(
    db: AsyncSession, *, tenant_context: TenantContext, dto: MediaPresignRequestDTO
) -> MediaPresignResponseDTO:
    _require_perm(tenant_context, Permission.POSTS_SCHEDULE.value)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_SCHEDULE.value,
    )
    kind, canonical_mime = validate_presign_media_descriptor(
        media_kind=dto.media_kind,
        mime_type=dto.mime_type,
        byte_length=dto.byte_length,
    )
    org_id = tenant_context.organization.id
    size_mb = max(1, (dto.byte_length + 1048575) // 1048576)
    res = await reserve_quota(
        db, organization_id=org_id, feature_key="publishing.media.mb", units=size_mb, ttl_minutes=30
    )

    asset_id = uuid.uuid4()
    token = f"pubm_{secrets.token_urlsafe(16)}"
    safe_name = "".join(c if (c.isalnum() or c in {".", "-", "_"}) else "_" for c in dto.filename)[
        :120
    ]
    s3_key = f"tenants/{org_id}/publishing/{asset_id}/{safe_name}"
    presigned = build_presigned_media_url(s3_key, expires_in_seconds=900, method="PUT")

    aspect = (
        round(dto.width / dto.height, 4) if dto.width and dto.height and dto.height > 0 else None
    )
    row = PublishingMediaAsset(
        id=asset_id,
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        uploaded_by_user_id=tenant_context.user.id,
        media_kind=kind,
        filename=dto.filename[:255],
        mime_type=canonical_mime,
        byte_length=dto.byte_length,
        width=dto.width,
        height=dto.height,
        duration_seconds=dto.duration_seconds,
        aspect_ratio=aspect,
        s3_key=s3_key,
        media_ref_token=token,
        upload_state=PublishingMediaState.PRESIGNED.value,
        is_ai_generated=False,
        metadata_json={"reservation_id": str(res.id), "size_mb": size_mb},
    )
    db.add(row)
    await db.commit()
    return MediaPresignResponseDTO(
        media_asset_id=row.id,
        media_ref_token=row.media_ref_token,
        presigned_upload_url=presigned,
        upload_state=row.upload_state,
        expires_in_seconds=900,
    )


async def complete_media_upload(
    db: AsyncSession, *, tenant_context: TenantContext, media_asset_id: uuid.UUID
) -> PublishingMediaAssetDTO:
    _require_perm(tenant_context, Permission.POSTS_SCHEDULE.value)
    org_id = tenant_context.organization.id
    row = (
        await db.execute(
            select(PublishingMediaAsset).where(
                PublishingMediaAsset.id == media_asset_id,
                PublishingMediaAsset.organization_id == org_id,
                PublishingMediaAsset.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("PublishingMediaAsset", str(media_asset_id))

    await authorize_business_access(
        db,
        tenant_context,
        business_id=row.business_id,
        location_id=row.location_id,
        permission=Permission.POSTS_SCHEDULE.value,
    )
    settings = get_settings()
    if not settings.ENABLE_SANDBOX_MODE and row.s3_key:
        exists, remote_size, _ = await head_object(row.s3_key)
        if not exists or (remote_size or 0) <= 0:
            raise ValidationException("Media object is not yet present in S3 storage.")
        row.byte_length = int(remote_size or row.byte_length)

    row.upload_state = PublishingMediaState.READY.value
    res_id = (row.metadata_json or {}).get("reservation_id")
    if res_id:
        try:
            await confirm_usage(
                db,
                reservation_id=uuid.UUID(str(res_id)),
                actual_units=int((row.metadata_json or {}).get("size_mb") or 1),
                actor_user_id=tenant_context.user.id,
                organization_id=org_id,
            )
        except Exception:
            pass
    await db.commit()
    await db.refresh(row)
    return _serialize_media_dto(row)


async def import_ai_media_asset(
    db: AsyncSession, *, tenant_context: TenantContext, dto: ImportAiMediaRequestDTO
) -> PublishingMediaAssetDTO:
    _require_perm(tenant_context, Permission.POSTS_SCHEDULE.value)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.POSTS_SCHEDULE.value,
    )
    org_id = tenant_context.organization.id
    ai_media = await ai_service.get_media_asset_for_publishing(
        db, organization_id=org_id, media_asset_id=dto.ai_media_asset_id
    )
    existing = (
        await db.execute(
            select(PublishingMediaAsset).where(
                PublishingMediaAsset.organization_id == org_id,
                PublishingMediaAsset.ai_media_asset_id == dto.ai_media_asset_id,
                PublishingMediaAsset.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return _serialize_media_dto(existing)

    byte_len = int(ai_media.get("file_size_bytes") or 65536)
    size_mb = max(1, (byte_len + 1048575) // 1048576)
    res = await reserve_quota(
        db, organization_id=org_id, feature_key="publishing.media.mb", units=size_mb, ttl_minutes=15
    )

    width = ai_media.get("width")
    height = ai_media.get("height")
    row = PublishingMediaAsset(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        ai_media_asset_id=dto.ai_media_asset_id,
        uploaded_by_user_id=tenant_context.user.id,
        media_kind=str(ai_media.get("media_type") or "IMAGE").upper(),
        filename=f"{ai_media.get('title') or 'ai_asset'}.png"[:255],
        mime_type=str(ai_media.get("mime_type") or "image/png"),
        byte_length=byte_len,
        width=width,
        height=height,
        aspect_ratio=round(width / height, 4) if width and height else None,
        s3_key=str(ai_media.get("storage_key") or ""),
        media_ref_token=f"pubai_{secrets.token_urlsafe(14)}",
        upload_state=PublishingMediaState.READY.value,
        is_ai_generated=True,
        metadata_json={"c2pa": ai_media.get("c2pa_provenance_json") or {}},
    )
    db.add(row)
    await db.flush()
    await confirm_usage(
        db,
        reservation_id=res.id,
        actual_units=size_mb,
        actor_user_id=tenant_context.user.id,
        organization_id=org_id,
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_media_dto(row)


async def list_media_assets(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[PublishingMediaAssetDTO]:
    _require_perm(tenant_context, Permission.POSTS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.POSTS_VIEW.value
        )
    stmt = select(PublishingMediaAsset).where(
        PublishingMediaAsset.organization_id == tenant_context.organization.id,
        PublishingMediaAsset.is_deleted.is_(False),
    )
    if business_id is not None:
        stmt = stmt.where(PublishingMediaAsset.business_id == business_id)
    rows = list(
        (await db.execute(stmt.order_by(desc(PublishingMediaAsset.created_at)).limit(limit)))
        .scalars()
        .all()
    )
    return [_serialize_media_dto(r) for r in rows]


# ── Schedule Creation, Rescheduling, Duplicate, Cancel, Pause & Resume ────────


async def create_schedule(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ScheduleCreateRequestDTO,
    idempotency_key: str | None = None,
) -> ContentScheduleDTO:
    required_perm = (
        Permission.POSTS_PUBLISH.value
        if dto.publish_now
        else (
            Permission.POSTS_SCHEDULE.value
            if dto.save_as_draft
            else Permission.POSTS_SCHEDULE.value
        )
    )
    _require_perm(tenant_context, required_perm)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=required_perm,
    )

    org_id = tenant_context.organization.id
    if idempotency_key:
        existing = (
            await db.execute(
                select(ContentSchedule).where(
                    ContentSchedule.organization_id == org_id,
                    ContentSchedule.idempotency_key == idempotency_key[:128],
                    ContentSchedule.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return _serialize_schedule_dto(existing)

    await _validate_assigned_user(db, organization_id=org_id, assigned_user_id=dto.assigned_user_id)

    title = dto.title.strip()
    base_body = dto.base_body
    hashtags = list(dto.hashtags or [])
    source_mode = "MANUAL"

    if dto.ai_content_id is not None:
        ai_doc = await ai_service.get_content_for_publishing(
            db, organization_id=org_id, content_id=dto.ai_content_id
        )
        source_mode = "AI_STUDIO"
        if not title:
            title = str(ai_doc.get("title") or "AI Generated Post")[:300]
        if not base_body:
            base_body = str(ai_doc.get("body_text") or "")
        if not hashtags and ai_doc.get("hashtags"):
            hashtags = list(ai_doc["hashtags"])
    else:
        ai_doc = None

    ctype = dto.content_type.upper().strip()
    if ctype not in SUPPORTED_CONTENT_TYPES:
        raise ValidationException(
            f"Unsupported content_type '{dto.content_type}'. Allowed: {', '.join(sorted(SUPPORTED_CONTENT_TYPES))}."
        )
    safe_link = validate_safe_link_url(dto.link_url)

    resolved_tz = await _resolve_business_and_branch_timezone(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        requested_timezone=dto.timezone,
    )

    now_utc = datetime.now(timezone.utc)
    sched_warnings: list[str] = []
    if dto.publish_now:
        ts_res = resolve_schedule_datetime(
            dto.scheduled_at or now_utc,
            timezone_name=resolved_tz,
            dst_fold=dto.dst_fold,
            min_lead_seconds=0,
            allow_past_for_immediate=True,
        )
        initial_status = QUEUED
    elif dto.save_as_draft:
        if dto.scheduled_at is not None:
            ts_res = resolve_schedule_datetime(
                dto.scheduled_at,
                timezone_name=resolved_tz,
                dst_fold=dto.dst_fold,
                min_lead_seconds=0,
                allow_past_for_immediate=True,
            )
            sched_warnings.extend(ts_res.warnings)
        else:
            ts_res = None
        initial_status = DRAFT
    else:
        if dto.scheduled_at is None:
            raise ValidationException(
                "Scheduled publishing requires `scheduled_at` unless saving as draft or publishing immediately."
            )
        ts_res = resolve_schedule_datetime(
            dto.scheduled_at,
            timezone_name=resolved_tz,
            dst_fold=dto.dst_fold,
            min_lead_seconds=30,
            allow_past_for_immediate=False,
        )
        sched_warnings.extend(ts_res.warnings)
        initial_status = SCHEDULED

    from app.modules.approvals.engine import select_applicable_workflow
    from app.modules.approvals.gatekeeper import EXPLICIT_BLOCKED_APPROVAL_STATES
    from app.modules.approvals.models import ApprovalInstance, ApprovalLifecycleStatus

    wf_pair = await select_applicable_workflow(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        content_type=ctype,
        platforms=[t.provider_key for t in dto.targets],
        workflow_id=dto.approval_workflow_id,
    )
    ai_preapproved_inst: ApprovalInstance | None = None
    ai_blocked = False
    if dto.ai_content_id is not None and ai_doc is not None:
        ai_appr_status = str(ai_doc.get("approval_status") or "NONE").upper()
        ai_ver_num = int(ai_doc.get("current_version_number") or 1)
        ai_appr_ver = ai_doc.get("approved_version_number")
        if ai_appr_status in EXPLICIT_BLOCKED_APPROVAL_STATES:
            ai_blocked = True
        elif (
            ai_appr_status == ApprovalLifecycleStatus.APPROVED.value
            and ai_appr_ver == ai_ver_num
            and title == str(ai_doc.get("title") or "")[:300]
            and base_body == str(ai_doc.get("body_text") or "")
        ):
            ai_preapproved_inst = (
                await db.execute(
                    select(ApprovalInstance)
                    .where(
                        ApprovalInstance.organization_id == org_id,
                        ApprovalInstance.ai_content_id == dto.ai_content_id,
                        ApprovalInstance.status == ApprovalLifecycleStatus.APPROVED.value,
                        ApprovalInstance.is_deleted.is_(False),
                    )
                    .order_by(ApprovalInstance.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()

    requires_approval = bool(wf_pair is not None or dto.submit_for_approval or ai_blocked)
    reserved_publish_at: datetime | None = None
    sched_approval_status = "NONE"
    active_appr_inst_id: uuid.UUID | None = None
    sched_approved_ver: int | None = None
    sched_approved_at: datetime | None = None

    if not dto.save_as_draft:
        if dto.publish_now and requires_approval and ai_preapproved_inst is None:
            raise ConflictException(
                "Content requires workflow approval before immediate publishing. Save as draft and submit for approval first.",
                details={
                    "code": "APPROVAL_REQUIRED",
                    "workflow_id": str(wf_pair[0].id) if wf_pair else None,
                },
            )
        if not dto.publish_now and dto.submit_for_approval:
            initial_status = PENDING_APPROVAL
            sched_approval_status = ApprovalLifecycleStatus.PENDING_APPROVAL.value
            reserved_publish_at = ts_res.scheduled_at_utc if ts_res else None
        elif not dto.publish_now and requires_approval and ai_preapproved_inst is None:
            raise ConflictException(
                "Active approval workflow requires approval before scheduling. Save as draft or pass submit_for_approval=true to reserve a publishing slot.",
                details={
                    "code": "APPROVAL_REQUIRED",
                    "workflow_id": str(wf_pair[0].id) if wf_pair else None,
                },
            )

    if ai_preapproved_inst is not None and not dto.submit_for_approval:
        sched_approval_status = ApprovalLifecycleStatus.APPROVED.value
        active_appr_inst_id = ai_preapproved_inst.id
        sched_approved_ver = 1
        sched_approved_at = ai_preapproved_inst.completed_at or now_utc

    validation_items, resolved_dests = await _validate_targets_internal(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        title=title,
        base_body=base_body,
        link_url=safe_link,
        hashtags=hashtags,
        media_asset_ids=dto.media_asset_ids,
        content_type=ctype,
        targets=dto.targets,
        require_ready_media=not dto.save_as_draft,
    )
    failing = [item for item in validation_items if not item.is_valid or not item.is_eligible]
    if failing and not dto.save_as_draft:
        raise ValidationException(
            "Pre-flight validation failed for one or more selected publishing destinations.",
            details={"targets": [f.model_dump() for f in failing]},
        )

    reservation_id: uuid.UUID | None = None
    if initial_status == SCHEDULED and ts_res is not None:
        ttl_mins = max(60, int((ts_res.scheduled_at_utc - now_utc).total_seconds() // 60) + 1440)
        reservation_id = await _enforce_scheduled_quota(
            db, organization_id=org_id, ttl_minutes=ttl_mins
        )
    elif dto.publish_now:
        decision = await check_entitlement(
            db, org_id, "publishing.posts.monthly", requested_units=len(dto.targets)
        )
        if not decision.is_allowed:
            if decision.code == "QUOTA_EXHAUSTED":
                raise QuotaExhaustedException(
                    message=decision.message,
                    feature_key="publishing.posts.monthly",
                    allowance=decision.allowance or 0,
                    consumed=decision.consumed,
                )
            raise EntitlementDeniedException(
                code=decision.code, message=decision.message, feature_key="publishing.posts.monthly"
            )

    sched_id = uuid.uuid4()
    sched = ContentSchedule(
        id=sched_id,
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        ai_content_id=dto.ai_content_id,
        assigned_user_id=dto.assigned_user_id,
        created_by_user_id=tenant_context.user.id,
        updated_by_user_id=tenant_context.user.id,
        title=title[:300],
        base_body=base_body,
        link_url=safe_link,
        hashtags_json=[h.lstrip("#").strip() for h in hashtags if h.strip()],
        media_asset_ids_json=[str(mid) for mid in dto.media_asset_ids],
        content_type=ctype,
        content_category=dto.content_category.upper().strip(),
        campaign_label=dto.campaign_label.strip()[:120] if dto.campaign_label else None,
        timezone=resolved_tz,
        scheduled_at_utc=ts_res.scheduled_at_utc if ts_res else None,
        scheduled_local_iso=ts_res.scheduled_local_iso if ts_res else None,
        is_immediate=dto.publish_now,
        aggregate_status=initial_status,
        source_mode=source_mode,
        idempotency_key=idempotency_key[:128] if idempotency_key else None,
        reservation_id=reservation_id,
        current_version_number=1,
        approval_status=sched_approval_status,
        active_approval_instance_id=active_appr_inst_id,
        approved_version_number=sched_approved_ver,
        approved_at=sched_approved_at,
        reserved_publish_at=reserved_publish_at,
        metadata_json={"warnings": sched_warnings},
    )
    db.add(sched)
    await db.flush()

    created_targets: list[PublishingTarget] = []
    for idx, tgt in enumerate(dto.targets):
        pkey = tgt.provider_key.lower().strip()
        dest_key = f"{pkey}:{tgt.external_account_ref_id}"
        dest = resolved_dests.get(dest_key)
        tgt_media_list = (
            [str(m) for m in tgt.media_asset_ids]
            if tgt.media_asset_ids is not None
            else [str(m) for m in dto.media_asset_ids]
        )
        v_item = validation_items[idx]
        target_row = PublishingTarget(
            id=uuid.uuid4(),
            organization_id=org_id,
            schedule_id=sched.id,
            business_id=dto.business_id,
            location_id=tgt.location_id or (dest.location_id if dest else dto.location_id),
            integration_connection_id=dest.integration_connection_id if dest else None,
            provider_key=pkey,
            external_account_ref_id=tgt.external_account_ref_id,
            destination_label=(dest.destination_label if dest else tgt.destination_label)
            or tgt.external_account_ref_id,
            account_type=dest.account_type if dest else None,
            platform_variant_payload_json=dict(tgt.variant_payload or {}),
            media_asset_ids_json=tgt_media_list,
            warning_flags_json=list(v_item.warnings or []),
            status=initial_status,
            timezone=resolved_tz,
            scheduled_at_utc=ts_res.scheduled_at_utc if ts_res else None,
            queued_at=now_utc if initial_status == QUEUED else None,
        )
        db.add(target_row)
        created_targets.append(target_row)

    await db.flush()
    from app.modules.approvals import service as approvals_service
    from app.modules.approvals.schemas import ApprovalSubmitRequestDTO

    await approvals_service.record_schedule_revision(
        db,
        schedule=sched,
        edit_action="CREATED",
        actor_user_id=tenant_context.user.id,
        change_summary="Initial schedule created",
        ai_content_version_number=int(ai_doc.get("current_version_number") or 1)
        if ai_doc
        else None,
        targets=created_targets,
    )
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_SCHEDULE_CREATED",
        resource_type="ContentSchedule",
        resource_id=str(sched.id),
        business_id=dto.business_id,
        location_id=dto.location_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=sched.id,
        details={
            "aggregate_status": initial_status,
            "target_count": len(created_targets),
            "timezone": resolved_tz,
        },
    )
    await db.commit()

    if dto.submit_for_approval:
        await approvals_service.submit_for_approval(
            db,
            tenant_context=tenant_context,
            dto=ApprovalSubmitRequestDTO(
                target_type="CONTENT_SCHEDULE",
                content_schedule_id=sched.id,
                workflow_id=dto.approval_workflow_id,
                reserve_scheduled_slot=True,
            ),
        )
    elif dto.publish_now:
        for tgt in created_targets:
            await _execute_target_internal(
                db,
                organization_id=org_id,
                target_id=tgt.id,
                tenant_context=tenant_context,
                execution_mode="IMMEDIATE",
            )

    refreshed = await get_schedule(db, tenant_context=tenant_context, schedule_id=sched.id)
    return refreshed


async def _load_schedule_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID, schedule_id: uuid.UUID
) -> ContentSchedule:
    row = (
        await db.execute(
            select(ContentSchedule)
            .options(selectinload(ContentSchedule.targets))
            .where(
                ContentSchedule.id == schedule_id,
                ContentSchedule.organization_id == organization_id,
                ContentSchedule.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("ContentSchedule", str(schedule_id))
    return row


async def _load_target_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID, target_id: uuid.UUID
) -> PublishingTarget:
    row = (
        await db.execute(
            select(PublishingTarget).where(
                PublishingTarget.id == target_id,
                PublishingTarget.organization_id == organization_id,
                PublishingTarget.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("PublishingTarget", str(target_id))
    return row


async def get_schedule(
    db: AsyncSession, *, tenant_context: TenantContext, schedule_id: uuid.UUID
) -> ContentScheduleDTO:
    _require_perm(tenant_context, Permission.POSTS_VIEW.value)
    sched = await _load_schedule_for_org(
        db, organization_id=tenant_context.organization.id, schedule_id=schedule_id
    )
    await authorize_business_access(
        db,
        tenant_context,
        business_id=sched.business_id,
        location_id=sched.location_id,
        permission=Permission.POSTS_VIEW.value,
    )
    return _serialize_schedule_dto(sched)


async def update_schedule(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    schedule_id: uuid.UUID,
    dto: ScheduleUpdateRequestDTO,
) -> ContentScheduleDTO:
    _require_perm(tenant_context, Permission.POSTS_SCHEDULE.value)
    org_id = tenant_context.organization.id
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=schedule_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=sched.business_id,
        location_id=sched.location_id,
        permission=Permission.POSTS_SCHEDULE.value,
    )
    if sched.aggregate_status == PUBLISHED:
        raise ConflictException("Published schedule items cannot be edited.")

    content_mutated = any(
        x is not None
        for x in (
            dto.title,
            dto.base_body,
            dto.link_url,
            dto.hashtags,
            dto.media_asset_ids,
            dto.targets,
        )
    )
    if dto.assigned_user_id is not None:
        await _validate_assigned_user(
            db, organization_id=org_id, assigned_user_id=dto.assigned_user_id
        )
        sched.assigned_user_id = dto.assigned_user_id
    if dto.title is not None:
        sched.title = dto.title.strip()[:300]
    if dto.base_body is not None:
        sched.base_body = dto.base_body
    if dto.link_url is not None:
        sched.link_url = validate_safe_link_url(dto.link_url)
    if dto.hashtags is not None:
        sched.hashtags_json = [h.lstrip("#").strip() for h in dto.hashtags if h.strip()]
    if dto.media_asset_ids is not None:
        sched.media_asset_ids_json = [str(m) for m in dto.media_asset_ids]
    if dto.content_category is not None:
        sched.content_category = dto.content_category.upper().strip()
    if dto.campaign_label is not None:
        sched.campaign_label = dto.campaign_label.strip()[:120] or None

    tz = validate_timezone_name(dto.timezone or sched.timezone)
    sched.timezone = tz
    warnings: list[str] = []
    if dto.scheduled_at is not None:
        ts_res = resolve_schedule_datetime(
            dto.scheduled_at,
            timezone_name=tz,
            dst_fold=dto.dst_fold,
            min_lead_seconds=30,
        )
        sched.scheduled_at_utc = ts_res.scheduled_at_utc
        sched.scheduled_local_iso = ts_res.scheduled_local_iso
        warnings.extend(ts_res.warnings)

    for tgt in sched.targets:
        if tgt.is_deleted or tgt.status in {PUBLISHED, CANCELLED}:
            continue
        tgt.timezone = tz
        if dto.scheduled_at is not None:
            tgt.scheduled_at_utc = sched.scheduled_at_utc
        if dto.media_asset_ids is not None:
            tgt.media_asset_ids_json = list(sched.media_asset_ids_json)

    sched.updated_by_user_id = tenant_context.user.id
    if warnings:
        meta = dict(sched.metadata_json or {})
        meta["warnings"] = warnings
        sched.metadata_json = meta

    if content_mutated:
        from app.modules.approvals import service as approvals_service

        sched.current_version_number = int(getattr(sched, "current_version_number", 1) or 1) + 1
        await approvals_service.record_schedule_revision(
            db,
            schedule=sched,
            edit_action="MANUAL_EDIT",
            actor_user_id=tenant_context.user.id,
            change_summary="Schedule content updated",
        )
        await approvals_service.handle_content_mutated(
            db,
            organization_id=org_id,
            schedule=sched,
            actor_user_id=tenant_context.user.id,
            reason=f"Schedule edited to v{sched.current_version_number}",
        )

    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_SCHEDULE_UPDATED",
        resource_type="ContentSchedule",
        resource_id=str(sched.id),
        business_id=sched.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=sched.id,
    )
    await db.commit()
    return await get_schedule(db, tenant_context=tenant_context, schedule_id=sched.id)


async def reschedule_schedule(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    schedule_id: uuid.UUID,
    dto: RescheduleRequestDTO,
) -> ContentScheduleDTO:
    _require_perm(tenant_context, Permission.POSTS_SCHEDULE.value)
    org_id = tenant_context.organization.id
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=schedule_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=sched.business_id,
        location_id=sched.location_id,
        permission=Permission.POSTS_SCHEDULE.value,
    )
    if sched.aggregate_status in {PUBLISHED, CANCELLED}:
        raise ConflictException(
            f"Schedule in status '{sched.aggregate_status}' cannot be rescheduled."
        )

    tz = validate_timezone_name(dto.timezone or sched.timezone)
    ts_res = resolve_schedule_datetime(
        dto.scheduled_at, timezone_name=tz, dst_fold=dto.dst_fold, min_lead_seconds=30
    )

    if sched.reservation_id is None and sched.aggregate_status == DRAFT:
        ttl_mins = max(
            60,
            int((ts_res.scheduled_at_utc - datetime.now(timezone.utc)).total_seconds() // 60)
            + 1440,
        )
        sched.reservation_id = await _enforce_scheduled_quota(
            db, organization_id=org_id, ttl_minutes=ttl_mins
        )

    sched.timezone = tz
    sched.scheduled_at_utc = ts_res.scheduled_at_utc
    sched.scheduled_local_iso = ts_res.scheduled_local_iso
    sched.updated_by_user_id = tenant_context.user.id
    meta = dict(sched.metadata_json or {})
    meta["warnings"] = ts_res.warnings
    sched.metadata_json = meta

    if sched.aggregate_status in {PENDING_APPROVAL, REVISION_REQUESTED}:
        sched.reserved_publish_at = ts_res.scheduled_at_utc
        for tgt in sched.targets:
            if not tgt.is_deleted and tgt.status not in {PUBLISHED, CANCELLED}:
                tgt.timezone = tz
                tgt.scheduled_at_utc = ts_res.scheduled_at_utc
                tgt.next_retry_at = None
    else:
        await _enforce_schedule_approval_gate(
            db,
            organization_id=org_id,
            sched=sched,
            actor_user_id=tenant_context.user.id,
            operation_name="reschedule_schedule",
        )
        active_statuses: list[str] = []
        for tgt in sched.targets:
            if tgt.is_deleted:
                continue
            if tgt.status in {DRAFT, SCHEDULED, PAUSED, FAILED, REQUIRES_ATTENTION}:
                tgt.status = validate_target_transition(tgt.status, SCHEDULED)
                tgt.timezone = tz
                tgt.scheduled_at_utc = ts_res.scheduled_at_utc
                tgt.next_retry_at = None
            active_statuses.append(tgt.status)

        sched.aggregate_status = compute_aggregate_schedule_status(active_statuses)
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_SCHEDULE_RESCHEDULED",
        resource_type="ContentSchedule",
        resource_id=str(sched.id),
        business_id=sched.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=sched.id,
        details={"timezone": tz, "scheduled_at_utc": ts_res.scheduled_at_utc.isoformat()},
    )
    await db.commit()
    return await get_schedule(db, tenant_context=tenant_context, schedule_id=sched.id)


async def duplicate_schedule(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    schedule_id: uuid.UUID,
    dto: DuplicateScheduleRequestDTO,
) -> ContentScheduleDTO:
    _require_perm(tenant_context, Permission.POSTS_SCHEDULE.value)
    org_id = tenant_context.organization.id
    src = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=schedule_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=src.business_id,
        location_id=src.location_id,
        permission=Permission.POSTS_SCHEDULE.value,
    )
    tz = validate_timezone_name(dto.timezone or src.timezone)
    target_inputs = [
        {
            "provider_key": t.provider_key,
            "external_account_ref_id": t.external_account_ref_id,
            "destination_label": t.destination_label,
            "location_id": t.location_id,
            "variant_payload": dict(t.platform_variant_payload_json or {}),
            "media_asset_ids": [uuid.UUID(m) for m in (t.media_asset_ids_json or [])],
        }
        for t in (src.targets or [])
        if not t.is_deleted
    ]
    from app.modules.publishing.schemas import PublishingTargetInputDTO

    clone_req = ScheduleCreateRequestDTO(
        business_id=src.business_id,
        location_id=src.location_id,
        ai_content_id=src.ai_content_id,
        assigned_user_id=src.assigned_user_id,
        title=f"{src.title} (Copy)"[:300],
        base_body=src.base_body,
        link_url=src.link_url,
        hashtags=list(src.hashtags_json or []),
        media_asset_ids=[uuid.UUID(m) for m in (src.media_asset_ids_json or [])],
        content_type=src.content_type,
        content_category=src.content_category,
        campaign_label=src.campaign_label,
        timezone=tz,
        scheduled_at=dto.scheduled_at,
        publish_now=False,
        save_as_draft=dto.save_as_draft or dto.scheduled_at is None,
        targets=[PublishingTargetInputDTO(**ti) for ti in target_inputs],
    )
    return await create_schedule(db, tenant_context=tenant_context, dto=clone_req)


async def cancel_schedule(
    db: AsyncSession, *, tenant_context: TenantContext, schedule_id: uuid.UUID
) -> ContentScheduleDTO:
    _require_perm(tenant_context, Permission.POSTS_CANCEL.value)
    org_id = tenant_context.organization.id
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=schedule_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=sched.business_id,
        location_id=sched.location_id,
        permission=Permission.POSTS_CANCEL.value,
    )

    statuses: list[str] = []
    for tgt in sched.targets:
        if tgt.is_deleted:
            continue
        if tgt.status == PUBLISHED:
            statuses.append(tgt.status)
            continue
        if tgt.status in {DRAFT, SCHEDULED, QUEUED, PAUSED, FAILED, REQUIRES_ATTENTION}:
            adapter = PublishingAdapterRegistry.get_adapter(tgt.provider_key)
            await adapter.cancel_remote_if_supported(
                db, tenant_context=tenant_context, downstream_entity_id=tgt.downstream_entity_id
            )
            tgt.status = validate_target_transition(tgt.status, CANCELLED)
            tgt.next_retry_at = None
        statuses.append(tgt.status)

    sched.aggregate_status = compute_aggregate_schedule_status(statuses)
    sched.updated_by_user_id = tenant_context.user.id
    await _release_schedule_reservation_if_complete(db, schedule=sched)
    await emit_publishing_notification(
        db,
        organization_id=org_id,
        business_id=sched.business_id,
        schedule_id=sched.id,
        notification_type=PublishingNotificationType.POST_CANCELLED.value,
        title=f"Scheduled post cancelled: {sched.title[:100]}",
        message="Pending publishing targets were cancelled and reserved schedule quota was released.",
        severity="INFO",
        dedup_key=f"sched_cancelled:{sched.id}",
    )
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_SCHEDULE_CANCELLED",
        resource_type="ContentSchedule",
        resource_id=str(sched.id),
        business_id=sched.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=sched.id,
    )
    await db.commit()
    return await get_schedule(db, tenant_context=tenant_context, schedule_id=sched.id)


async def _set_schedule_pause_state(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    schedule_id: uuid.UUID,
    pause: bool,
) -> ContentScheduleDTO:
    _require_perm(tenant_context, Permission.PUBLISHING_QUEUE_MANAGE.value)
    org_id = tenant_context.organization.id
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=schedule_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=sched.business_id,
        location_id=sched.location_id,
        permission=Permission.PUBLISHING_QUEUE_MANAGE.value,
    )
    if not pause:
        await _enforce_schedule_approval_gate(
            db,
            organization_id=org_id,
            sched=sched,
            actor_user_id=tenant_context.user.id,
            operation_name="resume_schedule",
        )
    statuses: list[str] = []
    for tgt in sched.targets:
        if tgt.is_deleted:
            continue
        if pause and tgt.status in {SCHEDULED, QUEUED}:
            tgt.status = validate_target_transition(tgt.status, PAUSED)
        elif not pause and tgt.status == PAUSED:
            tgt.status = validate_target_transition(tgt.status, SCHEDULED)
        statuses.append(tgt.status)

    sched.aggregate_status = compute_aggregate_schedule_status(statuses)
    sched.updated_by_user_id = tenant_context.user.id
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_SCHEDULE_PAUSED" if pause else "PUBLISHING_SCHEDULE_RESUMED",
        resource_type="ContentSchedule",
        resource_id=str(sched.id),
        business_id=sched.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=sched.id,
    )
    await db.commit()
    return await get_schedule(db, tenant_context=tenant_context, schedule_id=sched.id)


async def pause_schedule(
    db: AsyncSession, *, tenant_context: TenantContext, schedule_id: uuid.UUID
) -> ContentScheduleDTO:
    return await _set_schedule_pause_state(
        db, tenant_context=tenant_context, schedule_id=schedule_id, pause=True
    )


async def resume_schedule(
    db: AsyncSession, *, tenant_context: TenantContext, schedule_id: uuid.UUID
) -> ContentScheduleDTO:
    return await _set_schedule_pause_state(
        db, tenant_context=tenant_context, schedule_id=schedule_id, pause=False
    )


async def pause_target(
    db: AsyncSession, *, tenant_context: TenantContext, target_id: uuid.UUID
) -> PublishingTargetDTO:
    _require_perm(tenant_context, Permission.PUBLISHING_QUEUE_MANAGE.value)
    org_id = tenant_context.organization.id
    tgt = await _load_target_for_org(db, organization_id=org_id, target_id=target_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=tgt.business_id,
        location_id=tgt.location_id,
        permission=Permission.PUBLISHING_QUEUE_MANAGE.value,
    )
    tgt.status = validate_target_transition(tgt.status, PAUSED)
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=tgt.schedule_id)
    sched.aggregate_status = compute_aggregate_schedule_status(
        [t.status for t in sched.targets if not t.is_deleted]
    )
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_TARGET_PAUSED",
        resource_type="PublishingTarget",
        resource_id=str(tgt.id),
        business_id=tgt.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=tgt.schedule_id,
        target_id=tgt.id,
    )
    await db.commit()
    await db.refresh(tgt)
    return _serialize_target_dto(tgt)


async def resume_target(
    db: AsyncSession, *, tenant_context: TenantContext, target_id: uuid.UUID
) -> PublishingTargetDTO:
    _require_perm(tenant_context, Permission.PUBLISHING_QUEUE_MANAGE.value)
    org_id = tenant_context.organization.id
    tgt = await _load_target_for_org(db, organization_id=org_id, target_id=target_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=tgt.business_id,
        location_id=tgt.location_id,
        permission=Permission.PUBLISHING_QUEUE_MANAGE.value,
    )
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=tgt.schedule_id)
    await _enforce_schedule_approval_gate(
        db,
        organization_id=org_id,
        sched=sched,
        actor_user_id=tenant_context.user.id,
        operation_name="resume_target",
    )
    tgt.status = validate_target_transition(tgt.status, SCHEDULED)
    sched.aggregate_status = compute_aggregate_schedule_status(
        [t.status for t in sched.targets if not t.is_deleted]
    )
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_TARGET_RESUMED",
        resource_type="PublishingTarget",
        resource_id=str(tgt.id),
        business_id=tgt.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=tgt.schedule_id,
        target_id=tgt.id,
    )
    await db.commit()
    await db.refresh(tgt)
    return _serialize_target_dto(tgt)


async def cancel_target(
    db: AsyncSession, *, tenant_context: TenantContext, target_id: uuid.UUID
) -> PublishingTargetDTO:
    _require_perm(tenant_context, Permission.POSTS_CANCEL.value)
    org_id = tenant_context.organization.id
    tgt = await _load_target_for_org(db, organization_id=org_id, target_id=target_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=tgt.business_id,
        location_id=tgt.location_id,
        permission=Permission.POSTS_CANCEL.value,
    )
    if tgt.status == PUBLISHED:
        raise ConflictException("Cannot cancel an already published target.")
    adapter = PublishingAdapterRegistry.get_adapter(tgt.provider_key)
    await adapter.cancel_remote_if_supported(
        db, tenant_context=tenant_context, downstream_entity_id=tgt.downstream_entity_id
    )
    tgt.status = validate_target_transition(tgt.status, CANCELLED)
    tgt.next_retry_at = None
    sched = await _load_schedule_for_org(db, organization_id=org_id, schedule_id=tgt.schedule_id)
    sched.aggregate_status = compute_aggregate_schedule_status(
        [t.status for t in sched.targets if not t.is_deleted]
    )
    await _release_schedule_reservation_if_complete(db, schedule=sched)
    await _record_audit(
        db,
        organization_id=org_id,
        action="PUBLISHING_TARGET_CANCELLED",
        resource_type="PublishingTarget",
        resource_id=str(tgt.id),
        business_id=tgt.business_id,
        actor_user_id=tenant_context.user.id,
        schedule_id=tgt.schedule_id,
        target_id=tgt.id,
    )
    await db.commit()
    await db.refresh(tgt)
    return _serialize_target_dto(tgt)


async def retry_target(
    db: AsyncSession, *, tenant_context: TenantContext, target_id: uuid.UUID
) -> PublishingTargetDTO:
    _require_perm(tenant_context, Permission.POSTS_RETRY.value)
    org_id = tenant_context.organization.id
    tgt = await _load_target_for_org(db, organization_id=org_id, target_id=target_id)
    await authorize_business_access(
        db,
        tenant_context,
        business_id=tgt.business_id,
        location_id=tgt.location_id,
        permission=Permission.POSTS_RETRY.value,
    )
    if tgt.status not in {FAILED, REQUIRES_ATTENTION}:
        raise ValidationException(
            f"Only FAILED or REQUIRES_ATTENTION targets can be retried (current: {tgt.status})."
        )
    sched_check = await _load_schedule_for_org(
        db, organization_id=org_id, schedule_id=tgt.schedule_id
    )
    await _enforce_schedule_approval_gate(
        db,
        organization_id=org_id,
        sched=sched_check,
        actor_user_id=tenant_context.user.id,
        operation_name="retry_target",
    )
    adapter = PublishingAdapterRegistry.get_adapter(tgt.provider_key)
    dest = await adapter.validate_destination_eligibility(
        db, tenant_context=tenant_context, external_account_ref_id=tgt.external_account_ref_id
    )
    if not dest.is_eligible_to_publish:
        raise ValidationException(
            dest.ineligible_reason or "Destination account requires reconnection before retry."
        )

    tgt.status = validate_target_transition(tgt.status, QUEUED)
    tgt.next_retry_at = None
    if tgt.attempt_count >= tgt.max_attempts:
        tgt.max_attempts = tgt.attempt_count + 1
    await db.commit()

    await _execute_target_internal(
        db,
        organization_id=org_id,
        target_id=tgt.id,
        tenant_context=tenant_context,
        execution_mode="MANUAL_RETRY",
    )
    refreshed = await _load_target_for_org(db, organization_id=org_id, target_id=tgt.id)
    return _serialize_target_dto(refreshed)


# ── Worker Execution Engine, Locking, Backoff & Reconciliation ────────────────


async def _acquire_target_lock(target_id: uuid.UUID, lock_token: str) -> bool:
    try:
        redis_client = get_redis_client()
        acquired = await redis_client.set(
            f"pub:lock:target:{target_id}", lock_token, nx=True, px=120000
        )
        return bool(acquired)
    except Exception as exc:
        logger.warning(f"Redis lock fallback activated for target {target_id}: {exc}")
        return True


async def _release_target_lock(target_id: uuid.UUID, lock_token: str) -> None:
    try:
        redis_client = get_redis_client()
        await redis_client.eval(_LOCK_RELEASE_LUA, 1, f"pub:lock:target:{target_id}", lock_token)
    except Exception:
        pass


async def _execute_target_internal(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    target_id: uuid.UUID,
    tenant_context: TenantContext | None = None,
    execution_mode: str = "SCHEDULED_WORKER",
    celery_task_id: str | None = None,
) -> str:
    lock_token = secrets.token_hex(12)
    if not await _acquire_target_lock(target_id, lock_token):
        return "LOCKED_BY_OTHER_WORKER"

    try:
        stmt = (
            select(PublishingTarget)
            .where(
                PublishingTarget.id == target_id,
                PublishingTarget.organization_id == organization_id,
                PublishingTarget.is_deleted.is_(False),
            )
            .with_for_update(skip_locked=True)
        )
        tgt = (await db.execute(stmt)).scalar_one_or_none()
        if tgt is None:
            return "SKIPPED_LOCK_OR_MISSING"

        if tgt.status in {PUBLISHED, CANCELLED, PAUSED, PENDING_APPROVAL, REVISION_REQUESTED}:
            return f"SKIPPED_STATUS_{tgt.status}"

        sched = await _load_schedule_for_org(
            db, organization_id=organization_id, schedule_id=tgt.schedule_id
        )
        # Critical Business Rule: Content requiring approval must NEVER execute/publish in workers
        try:
            await _enforce_schedule_approval_gate(
                db,
                organization_id=organization_id,
                sched=sched,
                actor_user_id=tenant_context.user.id if tenant_context else None,
                operation_name=f"worker_{execution_mode.lower()}",
            )
        except ConflictException as gate_exc:
            if tgt.status in {DRAFT, SCHEDULED, QUEUED, FAILED, REQUIRES_ATTENTION}:
                tgt.status = validate_target_transition(tgt.status, PENDING_APPROVAL)
            tgt.last_error_code = "APPROVAL_REQUIRED"
            tgt.last_error_message = gate_exc.message[:500]
            tgt.next_retry_at = None
            sched.aggregate_status = compute_aggregate_schedule_status(
                [t.status for t in sched.targets if not t.is_deleted]
            )
            await emit_publishing_notification(
                db,
                organization_id=organization_id,
                business_id=tgt.business_id,
                schedule_id=sched.id,
                target_id=tgt.id,
                notification_type=PublishingNotificationType.PUBLISHING_BLOCKED_APPROVAL.value,
                title=f"Publishing Blocked Pending Approval: {tgt.destination_label}",
                message=gate_exc.message,
                severity="WARNING",
                dedup_key=f"pub_blk:{tgt.id}:v{int(getattr(sched, 'current_version_number', 1) or 1)}",
            )
            await db.commit()
            return "BLOCKED_APPROVAL_REQUIRED"

        ctx = tenant_context or await _build_worker_tenant_context(db, organization_id)
        adapter = PublishingAdapterRegistry.get_adapter(tgt.provider_key)
        media_map = await _load_media_assets_map(
            db,
            organization_id=organization_id,
            media_ids=list(tgt.media_asset_ids_json or sched.media_asset_ids_json or []),
            require_ready=True,
        )
        ordered_media = [
            media_map[str(mid)]
            for mid in (tgt.media_asset_ids_json or sched.media_asset_ids_json or [])
            if str(mid) in media_map
        ]

        dispatch_req = PublishingDispatchRequest(
            organization_id=organization_id,
            schedule_id=sched.id,
            target_id=tgt.id,
            business_id=tgt.business_id,
            location_id=tgt.location_id,
            provider_key=tgt.provider_key,
            external_account_ref_id=tgt.external_account_ref_id,
            integration_connection_id=tgt.integration_connection_id,
            title=sched.title,
            body_text=sched.base_body,
            link_url=sched.link_url,
            hashtags=list(sched.hashtags_json or []),
            content_type=sched.content_type,
            variant_payload=dict(tgt.platform_variant_payload_json or {}),
            media_assets=ordered_media,
            idempotency_key=f"pubtgt_{tgt.id}",
        )

        # Ambiguous state reconciliation BEFORE dispatching a fresh external API call
        if tgt.ambiguous_provider_state or (tgt.status == UPLOADING and tgt.downstream_entity_id):
            reconciled = await adapter.reconcile(
                db,
                tenant_context=ctx,
                req=dispatch_req,
                downstream_entity_id=tgt.downstream_entity_id,
                external_post_id=tgt.external_post_id,
            )
            if reconciled is not None and reconciled.status == PUBLISHED:
                now = datetime.now(timezone.utc)
                tgt.status = validate_target_transition(tgt.status, PUBLISHED)
                tgt.published_at = now
                tgt.external_post_id = reconciled.external_post_id
                tgt.external_post_url = reconciled.external_post_url
                tgt.downstream_entity_type = reconciled.downstream_entity_type
                tgt.downstream_entity_id = reconciled.downstream_entity_id
                tgt.ambiguous_provider_state = False
                tgt.next_retry_at = None
                tgt.last_error_code = None
                tgt.last_error_message = None
                db.add(
                    PublishingAttempt(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        target_id=tgt.id,
                        schedule_id=sched.id,
                        attempt_number=tgt.attempt_count + 1,
                        execution_mode="RECONCILE",
                        celery_task_id=celery_task_id,
                        worker_lock_token=lock_token,
                        status=PublishingAttemptStatus.RECONCILED_PUBLISHED.value,
                        external_post_id=reconciled.external_post_id,
                        external_post_url=reconciled.external_post_url,
                        completed_at=now,
                    )
                )
                await _finalize_schedule_rollup_and_notifications(db, sched=sched, tgt=tgt)
                await db.commit()
                return PUBLISHED

        # Monthly publish quota reservation right before hitting upstream channel
        quota_res_id: uuid.UUID | None = None
        try:
            q_res = await reserve_quota(
                db,
                organization_id=organization_id,
                feature_key="publishing.posts.monthly",
                units=1,
                ttl_minutes=15,
            )
            quota_res_id = q_res.id
        except (QuotaExhaustedException, EntitlementDeniedException) as q_exc:
            tgt.status = validate_target_transition(tgt.status, REQUIRES_ATTENTION)
            tgt.last_error_code = getattr(q_exc, "code", "QUOTA_EXHAUSTED")
            tgt.last_error_message = q_exc.message
            tgt.next_retry_at = None
            await emit_publishing_notification(
                db,
                organization_id=organization_id,
                business_id=tgt.business_id,
                schedule_id=sched.id,
                target_id=tgt.id,
                notification_type=PublishingNotificationType.POST_FAILED.value,
                title=f"Publishing blocked by quota: {tgt.destination_label}",
                message=q_exc.message,
                severity="ERROR",
                dedup_key=f"quota_err:{tgt.id}:{tgt.attempt_count}",
            )
            sched.aggregate_status = compute_aggregate_schedule_status(
                [t.status for t in sched.targets if not t.is_deleted]
            )
            await _release_schedule_reservation_if_complete(db, schedule=sched)
            await db.commit()
            return REQUIRES_ATTENTION

        now = datetime.now(timezone.utc)
        if tgt.status in {DRAFT, SCHEDULED, FAILED, REQUIRES_ATTENTION}:
            tgt.status = validate_target_transition(tgt.status, QUEUED)
        tgt.status = validate_target_transition(tgt.status, PUBLISHING)
        tgt.started_at = tgt.started_at or now
        tgt.attempt_count += 1
        attempt_row = PublishingAttempt(
            id=uuid.uuid4(),
            organization_id=organization_id,
            target_id=tgt.id,
            schedule_id=sched.id,
            attempt_number=tgt.attempt_count,
            execution_mode=execution_mode,
            celery_task_id=celery_task_id,
            worker_lock_token=lock_token,
            status=PublishingAttemptStatus.RUNNING.value,
            request_summary_json={
                "provider_key": tgt.provider_key,
                "destination_label": tgt.destination_label,
                "idempotency_key": dispatch_req.idempotency_key,
            },
            started_at=now,
        )
        db.add(attempt_row)
        await db.flush()

        outcome = await adapter.publish(db, tenant_context=ctx, req=dispatch_req)
        finished_at = datetime.now(timezone.utc)
        attempt_row.completed_at = finished_at
        attempt_row.provider_response_json = dict(outcome.provider_response or {})
        attempt_row.external_post_id = outcome.external_post_id
        attempt_row.external_post_url = outcome.external_post_url
        attempt_row.error_code = outcome.error_code
        attempt_row.error_category = outcome.error_category
        attempt_row.sanitized_error = outcome.error_message

        if outcome.downstream_entity_id:
            tgt.downstream_entity_type = outcome.downstream_entity_type
            tgt.downstream_entity_id = outcome.downstream_entity_id

        if outcome.status == PUBLISHED:
            tgt.status = validate_target_transition(tgt.status, PUBLISHED)
            tgt.published_at = finished_at
            tgt.external_post_id = outcome.external_post_id
            tgt.external_post_url = outcome.external_post_url
            tgt.next_retry_at = None
            tgt.last_error_code = None
            tgt.last_error_message = None
            tgt.ambiguous_provider_state = False
            tgt.provider_response_json = dict(outcome.provider_response or {})
            attempt_row.status = PublishingAttemptStatus.SUCCEEDED.value
            if quota_res_id is not None:
                await confirm_usage(
                    db,
                    reservation_id=quota_res_id,
                    actual_units=1,
                    actor_user_id=ctx.user.id,
                    organization_id=organization_id,
                )
        elif outcome.status == UPLOADING:
            tgt.status = validate_target_transition(tgt.status, UPLOADING)
            tgt.next_retry_at = finished_at + timedelta(seconds=30)
            attempt_row.status = PublishingAttemptStatus.RETRY_SCHEDULED.value
            if quota_res_id is not None:
                await confirm_usage(
                    db,
                    reservation_id=quota_res_id,
                    actual_units=1,
                    actor_user_id=ctx.user.id,
                    organization_id=organization_id,
                )
        else:
            if quota_res_id is not None:
                try:
                    await release_reservation(
                        db, reservation_id=quota_res_id, organization_id=organization_id
                    )
                except Exception:
                    pass
            tgt.last_error_code = outcome.error_code
            tgt.last_error_message = outcome.error_message
            tgt.ambiguous_provider_state = outcome.ambiguous_provider_state

            if outcome.requires_reauth:
                tgt.status = validate_target_transition(tgt.status, REQUIRES_ATTENTION)
                tgt.next_retry_at = None
                attempt_row.status = PublishingAttemptStatus.FAILED.value
                await emit_publishing_notification(
                    db,
                    organization_id=organization_id,
                    business_id=tgt.business_id,
                    schedule_id=sched.id,
                    target_id=tgt.id,
                    notification_type=PublishingNotificationType.ACCOUNT_REAUTH_REQUIRED.value,
                    title=f"Reconnection required for {tgt.destination_label} ({tgt.provider_key})",
                    message=outcome.error_message
                    or "Authorization expired or missing permissions; automated retries halted.",
                    severity="WARNING",
                    dedup_key=f"reauth:{tgt.id}:{tgt.attempt_count}",
                    request_email_hook=True,
                )
            elif outcome.is_retryable and tgt.attempt_count < tgt.max_attempts:
                delay_sec = min(900, 30 * (2 ** (tgt.attempt_count - 1)))
                tgt.status = validate_target_transition(tgt.status, FAILED)
                tgt.next_retry_at = finished_at + timedelta(seconds=delay_sec)
                attempt_row.status = PublishingAttemptStatus.RETRY_SCHEDULED.value
            else:
                tgt.status = validate_target_transition(tgt.status, FAILED)
                tgt.next_retry_at = None
                attempt_row.status = PublishingAttemptStatus.FAILED.value
                await emit_publishing_notification(
                    db,
                    organization_id=organization_id,
                    business_id=tgt.business_id,
                    schedule_id=sched.id,
                    target_id=tgt.id,
                    notification_type=PublishingNotificationType.POST_FAILED.value,
                    title=f"Publishing failed on {tgt.destination_label} ({tgt.provider_key})",
                    message=outcome.error_message or "Publishing target failed after retries.",
                    severity="ERROR",
                    dedup_key=f"failed:{tgt.id}:{tgt.attempt_count}",
                    request_email_hook=True,
                )

        await _finalize_schedule_rollup_and_notifications(db, sched=sched, tgt=tgt)
        await _record_audit(
            db,
            organization_id=organization_id,
            action=f"PUBLISHING_TARGET_{tgt.status}",
            resource_type="PublishingTarget",
            resource_id=str(tgt.id),
            business_id=tgt.business_id,
            actor_user_id=ctx.user.id,
            schedule_id=sched.id,
            target_id=tgt.id,
            severity="ERROR" if tgt.status in {FAILED, REQUIRES_ATTENTION} else "INFO",
            details={
                "attempt_number": tgt.attempt_count,
                "external_post_id": tgt.external_post_id,
                "error_code": tgt.last_error_code,
            },
        )
        await db.commit()
        return tgt.status
    finally:
        await _release_target_lock(target_id, lock_token)


async def _finalize_schedule_rollup_and_notifications(
    db: AsyncSession, *, sched: ContentSchedule, tgt: PublishingTarget
) -> None:
    statuses = [t.status for t in sched.targets if not t.is_deleted]
    sched.aggregate_status = compute_aggregate_schedule_status(statuses)
    await _release_schedule_reservation_if_complete(db, schedule=sched)

    if sched.aggregate_status == PUBLISHED:
        await emit_publishing_notification(
            db,
            organization_id=sched.organization_id,
            business_id=sched.business_id,
            schedule_id=sched.id,
            target_id=tgt.id,
            notification_type=PublishingNotificationType.POST_PUBLISHED.value,
            title=f"Published successfully: {sched.title[:100]}",
            message=f"All {len(statuses)} publishing destinations completed.",
            severity="INFO",
            dedup_key=f"sched_pub:{sched.id}",
        )
    elif sched.aggregate_status == PublishingLifecycleStatus.PARTIALLY_PUBLISHED.value:
        await emit_publishing_notification(
            db,
            organization_id=sched.organization_id,
            business_id=sched.business_id,
            schedule_id=sched.id,
            target_id=tgt.id,
            notification_type=PublishingNotificationType.POST_PARTIALLY_PUBLISHED.value,
            title=f"Partially published: {sched.title[:100]}",
            message="One or more targets succeeded while another target requires retry or attention.",
            severity="WARNING",
            dedup_key=f"sched_partial:{sched.id}:{len([s for s in statuses if s == PUBLISHED])}",
            request_email_hook=True,
        )


async def dispatch_due_targets_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID, limit: int = 25
) -> dict[str, Any]:
    """Sweeps due SCHEDULED targets, due retryable FAILED targets, and UPLOADING reconciliations."""
    now = datetime.now(timezone.utc)
    due_rows = list(
        (
            await db.execute(
                select(PublishingTarget.id)
                .where(
                    PublishingTarget.organization_id == organization_id,
                    PublishingTarget.is_deleted.is_(False),
                    or_(
                        (
                            (PublishingTarget.status == SCHEDULED)
                            & PublishingTarget.scheduled_at_utc.is_not(None)
                            & (PublishingTarget.scheduled_at_utc <= now)
                        ),
                        (PublishingTarget.status == QUEUED),
                        (
                            (PublishingTarget.status == FAILED)
                            & PublishingTarget.next_retry_at.is_not(None)
                            & (PublishingTarget.next_retry_at <= now)
                            & (PublishingTarget.attempt_count < PublishingTarget.max_attempts)
                        ),
                        (
                            (PublishingTarget.status == UPLOADING)
                            & PublishingTarget.next_retry_at.is_not(None)
                            & (PublishingTarget.next_retry_at <= now)
                        ),
                    ),
                )
                .order_by(PublishingTarget.scheduled_at_utc.asc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    outcomes: dict[str, int] = defaultdict(int)
    for tid in due_rows:
        res = await _execute_target_internal(
            db, organization_id=organization_id, target_id=tid, execution_mode="SCHEDULED_WORKER"
        )
        outcomes[res] += 1
    return {"processed": len(due_rows), "outcomes": dict(outcomes)}


async def recover_stale_targets_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID, stale_minutes: int = 15
) -> dict[str, Any]:
    """Recovers targets stuck in PROCESSING/PUBLISHING after a simulated or real worker crash."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=stale_minutes)
    stale_rows = list(
        (
            await db.execute(
                select(PublishingTarget).where(
                    PublishingTarget.organization_id == organization_id,
                    PublishingTarget.is_deleted.is_(False),
                    PublishingTarget.status.in_([PROCESSING, PUBLISHING]),
                    PublishingTarget.started_at.is_not(None),
                    PublishingTarget.started_at <= cutoff,
                )
            )
        )
        .scalars()
        .all()
    )
    recovered: list[str] = []
    for tgt in stale_rows:
        tgt.ambiguous_provider_state = True
        tgt.status = SCHEDULED
        tgt.scheduled_at_utc = datetime.now(timezone.utc)
        tgt.next_retry_at = None
        recovered.append(str(tgt.id))
    if recovered:
        await _record_audit(
            db,
            organization_id=organization_id,
            action="PUBLISHING_STALE_TARGETS_RECOVERED",
            resource_type="PublishingTarget",
            details={"recovered_target_ids": recovered},
            severity="WARNING",
        )
        await db.commit()
    return {"recovered_count": len(recovered), "recovered_target_ids": recovered}


# ── Calendar Views, Publishing Queue & History/Analytics ──────────────────────


async def get_calendar_view(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    view_mode: str = "month",
    anchor_date: date | None = None,
    timezone_name: str = "UTC",
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    provider_key: str | None = None,
    external_account_ref_id: str | None = None,
    content_type: str | None = None,
    status_filter: str | None = None,
    assigned_user_id: uuid.UUID | None = None,
    content_category: str | None = None,
    campaign_label: str | None = None,
    search: str | None = None,
) -> CalendarQueryResponseDTO:
    _require_perm(tenant_context, Permission.POSTS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=business_id,
            location_id=location_id,
            permission=Permission.POSTS_VIEW.value,
        )

    tz_clean = validate_timezone_name(timezone_name)
    effective_anchor = anchor_date or datetime.now(timezone.utc).date()
    range_start_utc, range_end_utc = build_calendar_range_bounds(
        view_mode=view_mode, anchor_date=effective_anchor, timezone_name=tz_clean
    )

    org_id = tenant_context.organization.id
    stmt = select(ContentSchedule).where(
        ContentSchedule.organization_id == org_id,
        ContentSchedule.is_deleted.is_(False),
    )
    if business_id is not None:
        stmt = stmt.where(ContentSchedule.business_id == business_id)
    if location_id is not None:
        stmt = stmt.where(ContentSchedule.location_id == location_id)
    if content_type:
        stmt = stmt.where(ContentSchedule.content_type == content_type.upper().strip())
    if assigned_user_id is not None:
        stmt = stmt.where(ContentSchedule.assigned_user_id == assigned_user_id)
    if content_category:
        stmt = stmt.where(ContentSchedule.content_category == content_category.upper().strip())
    if campaign_label:
        stmt = stmt.where(ContentSchedule.campaign_label.ilike(f"%{campaign_label.strip()}%"))
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(ContentSchedule.title.ilike(pat), ContentSchedule.base_body.ilike(pat))
        )

    if mode_l := (view_mode or "month").lower().strip():
        if mode_l in {"month", "week", "day"}:
            stmt = stmt.where(
                or_(
                    (
                        ContentSchedule.scheduled_at_utc.is_not(None)
                        & (ContentSchedule.scheduled_at_utc >= range_start_utc)
                        & (ContentSchedule.scheduled_at_utc <= range_end_utc)
                    ),
                    (
                        ContentSchedule.scheduled_at_utc.is_(None)
                        & (ContentSchedule.created_at >= range_start_utc)
                        & (ContentSchedule.created_at <= range_end_utc)
                    ),
                )
            )

    rows = list(
        (await db.execute(stmt.order_by(ContentSchedule.scheduled_at_utc.asc().nullslast())))
        .scalars()
        .all()
    )

    items: list[CalendarItemDTO] = []
    schedule_dtos: list[ContentScheduleDTO] = []
    known_downstream_ids: set[str] = set()

    for sched in rows:
        if not tenant_context.allows_business(sched.business_id):
            continue
        matching_targets: list[PublishingTarget] = []
        for t in sched.targets or []:
            if t.is_deleted:
                continue
            if t.downstream_entity_id:
                known_downstream_ids.add(t.downstream_entity_id)
            if provider_key and t.provider_key != provider_key.lower().strip():
                continue
            if external_account_ref_id and t.external_account_ref_id != external_account_ref_id:
                continue
            if status_filter and t.status != status_filter.upper().strip():
                continue
            matching_targets.append(t)

        if not matching_targets and (provider_key or external_account_ref_id or status_filter):
            continue

        schedule_dtos.append(_serialize_schedule_dto(sched))
        for t in matching_targets:
            ref_ts = t.scheduled_at_utc or sched.scheduled_at_utc or t.created_at
            items.append(
                CalendarItemDTO(
                    id=f"tgt:{t.id}",
                    source_origin="PUBLISHING_SCHEDULER",
                    schedule_id=sched.id,
                    target_id=t.id,
                    provider=t.provider_key,
                    entity_type=t.downstream_entity_type or sched.content_type,
                    business_id=sched.business_id,
                    location_id=t.location_id or sched.location_id,
                    title=sched.title,
                    text_preview=sched.base_body[:240],
                    status=t.status,
                    destination_label=t.destination_label,
                    content_type=sched.content_type,
                    content_category=sched.content_category,
                    campaign_label=sched.campaign_label,
                    assigned_user_id=sched.assigned_user_id,
                    timezone=t.timezone or sched.timezone,
                    scheduled_at=t.scheduled_at_utc or sched.scheduled_at_utc,
                    scheduled_local_iso=format_utc_in_timezone(ref_ts, tz_clean),
                    published_at=t.published_at,
                    external_id=t.external_post_id,
                    permalink=t.external_post_url,
                    attempt_count=t.attempt_count,
                    max_attempts=t.max_attempts,
                    last_error=t.last_error_message,
                    created_at=t.created_at,
                )
            )

    # Also merge native provider posts created directly via channel modules without duplication
    if (
        not assigned_user_id
        and not content_category
        and not campaign_label
        and not external_account_ref_id
        and not content_type
    ):
        legacy = await int_services.list_unified_content_calendar(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            platform=provider_key,
            status_filter=status_filter,
            start_at=range_start_utc,
            end_at=range_end_utc,
            limit=100,
        )
        for row_dict in legacy:
            raw_id = str(row_dict.get("id") or "")
            if raw_id in known_downstream_ids:
                continue
            row_title = str(row_dict.get("title") or "")
            row_summary = str(row_dict.get("summary") or "")
            if search and search.strip():
                q = search.strip().lower()
                if q not in row_title.lower() and q not in row_summary.lower():
                    continue
            sched_dt = row_dict.get("scheduled_at")
            items.append(
                CalendarItemDTO(
                    id=f"legacy:{raw_id}",
                    source_origin="CHANNEL_MODULE",
                    provider=str(
                        row_dict.get("provider_key") or row_dict.get("platform") or "unknown"
                    ).lower(),
                    entity_type=str(row_dict.get("post_type") or "POST"),
                    business_id=row_dict.get("business_id"),
                    location_id=row_dict.get("location_id"),
                    title=row_title or None,
                    text_preview=row_summary[:240],
                    status=str(row_dict.get("status") or "PUBLISHED").upper(),
                    destination_label=str(row_dict.get("target_label") or ""),
                    timezone=tz_clean,
                    scheduled_at=sched_dt,
                    scheduled_local_iso=format_utc_in_timezone(
                        sched_dt or row_dict.get("created_at"), tz_clean
                    ),
                    published_at=row_dict.get("published_at"),
                    external_id=row_dict.get("external_id"),
                    permalink=row_dict.get("permalink"),
                    created_at=row_dict.get("created_at") or datetime.now(timezone.utc),
                )
            )

    items.sort(key=lambda i: i.scheduled_at or i.published_at or i.created_at, reverse=False)
    return CalendarQueryResponseDTO(
        view_mode=view_mode,
        anchor_date=effective_anchor,
        timezone=tz_clean,
        range_start_utc=range_start_utc,
        range_end_utc=range_end_utc,
        total=len(items),
        items=items,
        schedules=schedule_dtos,
    )


async def list_publishing_queue(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    provider_key: str | None = None,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> PublishingQueueResponseDTO:
    _require_perm(tenant_context, Permission.POSTS_VIEW.value)
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id=business_id, permission=Permission.POSTS_VIEW.value
        )
    org_id = tenant_context.organization.id
    base = select(PublishingTarget).where(
        PublishingTarget.organization_id == org_id,
        PublishingTarget.is_deleted.is_(False),
    )
    if business_id is not None:
        base = base.where(PublishingTarget.business_id == business_id)
    if provider_key:
        base = base.where(PublishingTarget.provider_key == provider_key.lower().strip())

    all_rows = list((await db.execute(base)).scalars().all())
    counts: dict[str, int] = defaultdict(int)
    filtered: list[PublishingTarget] = []
    for r in all_rows:
        if not tenant_context.allows_business(r.business_id):
            continue
        counts[r.status] += 1
        if status_filter and r.status != status_filter.upper().strip():
            continue
        filtered.append(r)

    filtered.sort(
        key=lambda r: r.scheduled_at_utc or r.created_at,
        reverse=False,
    )
    page = filtered[offset : offset + limit]
    return PublishingQueueResponseDTO(
        total=len(filtered),
        counts_by_status=dict(counts),
        targets=[_serialize_target_dto(t) for t in page],
    )


async def get_publishing_history(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    provider_key: str | None = None,
    status_filter: str | None = None,
    days: int = 30,
    limit: int = 50,
) -> PublishingHistoryResponseDTO:
    _require_perm(tenant_context, Permission.PUBLISHING_HISTORY_READ.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=business_id,
            permission=Permission.PUBLISHING_HISTORY_READ.value,
        )
    org_id = tenant_context.organization.id
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    t_stmt = select(PublishingTarget).where(
        PublishingTarget.organization_id == org_id,
        PublishingTarget.is_deleted.is_(False),
        PublishingTarget.created_at >= cutoff,
    )
    if business_id is not None:
        t_stmt = t_stmt.where(PublishingTarget.business_id == business_id)
    if provider_key:
        t_stmt = t_stmt.where(PublishingTarget.provider_key == provider_key.lower().strip())
    if status_filter:
        t_stmt = t_stmt.where(PublishingTarget.status == status_filter.upper().strip())

    targets = list(
        (await db.execute(t_stmt.order_by(desc(PublishingTarget.updated_at)).limit(200)))
        .scalars()
        .all()
    )
    visible_targets = [t for t in targets if tenant_context.allows_business(t.business_id)]

    published_cnt = 0
    failed_cnt = 0
    cancelled_cnt = 0
    attn_cnt = 0
    by_provider: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    by_day: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for t in visible_targets:
        by_provider[t.provider_key][t.status] += 1
        day_key = (t.published_at or t.updated_at or t.created_at).date().isoformat()
        by_day[day_key][t.status] += 1
        if t.status == PUBLISHED:
            published_cnt += 1
        elif t.status == FAILED:
            failed_cnt += 1
        elif t.status == CANCELLED:
            cancelled_cnt += 1
        elif t.status == REQUIRES_ATTENTION:
            attn_cnt += 1

    attempt_rows = list(
        (
            await db.execute(
                select(PublishingAttempt)
                .where(
                    PublishingAttempt.organization_id == org_id,
                    PublishingAttempt.started_at >= cutoff,
                )
                .order_by(desc(PublishingAttempt.started_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    denom = max(1, published_cnt + failed_cnt + attn_cnt)
    fail_rate = round(((failed_cnt + attn_cnt) / denom) * 100.0, 2)

    from app.modules.publishing.schemas import PublishingAttemptDTO

    return PublishingHistoryResponseDTO(
        summary=PublishingHistorySummaryDTO(
            total_attempts=len(attempt_rows),
            published_count=published_cnt,
            failed_count=failed_cnt,
            cancelled_count=cancelled_cnt,
            requires_attention_count=attn_cnt,
            failure_rate_percent=fail_rate,
            by_provider={k: dict(v) for k, v in by_provider.items()},
            daily_trend=[{"date": dk, **dict(dv)} for dk, dv in sorted(by_day.items())],
        ),
        targets=[_serialize_target_dto(t) for t in visible_targets[:limit]],
        recent_attempts=[PublishingAttemptDTO.model_validate(a) for a in attempt_rows],
    )


async def list_publishing_audit_logs(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    schedule_id: uuid.UUID | None = None,
    limit: int = 50,
) -> list[PublishingAuditLog]:
    _require_perm(tenant_context, Permission.PUBLISHING_HISTORY_READ.value)
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=business_id,
            permission=Permission.PUBLISHING_HISTORY_READ.value,
        )
    stmt = select(PublishingAuditLog).where(
        PublishingAuditLog.organization_id == tenant_context.organization.id
    )
    if business_id is not None:
        stmt = stmt.where(PublishingAuditLog.business_id == business_id)
    if schedule_id is not None:
        stmt = stmt.where(PublishingAuditLog.schedule_id == schedule_id)
    return list(
        (await db.execute(stmt.order_by(desc(PublishingAuditLog.created_at)).limit(limit)))
        .scalars()
        .all()
    )


async def get_admin_publishing_summary(db: AsyncSession) -> dict[str, Any]:
    """Aggregated publishing scheduler & failure telemetry for Admin Control Center."""
    target_rows = (
        await db.execute(
            select(PublishingTarget.status, func.count(PublishingTarget.id)).group_by(
                PublishingTarget.status
            )
        )
    ).all()
    by_status = {str(st): int(cnt) for st, cnt in target_rows}
    sched_total = int((await db.execute(select(func.count(ContentSchedule.id)))).scalar() or 0)
    return {
        "total_schedules": sched_total,
        "total_targets": sum(by_status.values()),
        "published_targets": by_status.get(PublishingLifecycleStatus.PUBLISHED.value, 0),
        "scheduled_targets": by_status.get(PublishingLifecycleStatus.SCHEDULED.value, 0)
        + by_status.get(PublishingLifecycleStatus.QUEUED.value, 0),
        "failed_targets": by_status.get(PublishingLifecycleStatus.FAILED.value, 0)
        + by_status.get(PublishingLifecycleStatus.REQUIRES_ATTENTION.value, 0),
        "pending_approval_targets": by_status.get(
            PublishingLifecycleStatus.PENDING_APPROVAL.value, 0
        ),
        "by_status": by_status,
    }


async def get_org_publishing_dashboard_metrics(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    """Organization-scoped publishing counters for Customer/Agency Dashboards."""
    target_rows = (
        await db.execute(
            select(PublishingTarget.status, func.count(PublishingTarget.id))
            .where(PublishingTarget.organization_id == organization_id)
            .group_by(PublishingTarget.status)
        )
    ).all()
    by_status = {str(st): int(cnt) for st, cnt in target_rows}

    upcoming = list(
        (
            await db.execute(
                select(ContentSchedule)
                .where(
                    ContentSchedule.organization_id == organization_id,
                    ContentSchedule.aggregate_status.in_(
                        [
                            PublishingLifecycleStatus.SCHEDULED.value,
                            PublishingLifecycleStatus.PENDING_APPROVAL.value,
                            PublishingLifecycleStatus.QUEUED.value,
                        ]
                    ),
                )
                .order_by(ContentSchedule.scheduled_at_utc.asc().nulls_last())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )

    recent_failures = list(
        (
            await db.execute(
                select(PublishingTarget)
                .where(
                    PublishingTarget.organization_id == organization_id,
                    PublishingTarget.status.in_(
                        [
                            PublishingLifecycleStatus.FAILED.value,
                            PublishingLifecycleStatus.REQUIRES_ATTENTION.value,
                        ]
                    ),
                )
                .order_by(desc(PublishingTarget.updated_at))
                .limit(5)
            )
        )
        .scalars()
        .all()
    )

    return {
        "scheduled_count": by_status.get(PublishingLifecycleStatus.SCHEDULED.value, 0)
        + by_status.get(PublishingLifecycleStatus.QUEUED.value, 0),
        "published_count": by_status.get(PublishingLifecycleStatus.PUBLISHED.value, 0),
        "failed_count": by_status.get(PublishingLifecycleStatus.FAILED.value, 0)
        + by_status.get(PublishingLifecycleStatus.REQUIRES_ATTENTION.value, 0),
        "pending_approval_count": by_status.get(
            PublishingLifecycleStatus.PENDING_APPROVAL.value, 0
        ),
        "upcoming_schedules": [
            {
                "id": str(s.id),
                "title": s.title or (s.base_body[:60] if s.base_body else "Scheduled Post"),
                "status": s.aggregate_status,
                "scheduled_at_utc": s.scheduled_at_utc.isoformat() if s.scheduled_at_utc else None,
                "timezone_name": s.timezone,
            }
            for s in upcoming
        ],
        "recent_failures": [
            {
                "id": str(t.id),
                "provider_key": t.provider_key,
                "status": t.status,
                "last_error": t.last_error_message,
                "updated_at": t.updated_at.isoformat() if t.updated_at else None,
            }
            for t in recent_failures
        ],
    }
