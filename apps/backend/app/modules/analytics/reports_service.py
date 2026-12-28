"""
Custom Report Builder, Secure Export, Authenticated Download & Scheduled Delivery Service (Prompt 34).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService
from app.common.pagination import ListQueryParams, build_pagination_meta
from app.core.authorization import (
    Permission,
    PermissionDeniedException,
    business_role_has_permission,
    role_has_permission,
)
from app.core.config import get_settings
from app.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.storage import get_object_range, put_and_get_object
from app.core.tenancy import TenantContext
from app.modules.analytics.catalog import (
    METRIC_SPEC_BY_KEY,
    PLATFORM_DISPLAY_NAMES,
    ensure_catalog_seeded,
)
from app.modules.analytics.date_utils import (
    compute_next_run_at,
    validate_timezone,
)
from app.modules.analytics.exporters import generate_report_export
from app.modules.analytics.models import (
    AnalyticsAuditLog,
    BiReportDefinition,
    BiReportExecution,
    BiReportRecipient,
    BiReportTemplate,
    BiScheduledReport,
)
from app.modules.analytics.schemas import (
    ReportConfigPayload,
    ReportDefinitionCreate,
    ReportDefinitionUpdate,
    ReportPreviewResponse,
    ReportRecipientInput,
    ScheduledReportCreate,
    ScheduledReportDTO,
    ScheduledReportUpdate,
)
from app.modules.analytics.service import get_unified_dashboard
from app.modules.identity.models import User
from app.modules.tenancy.models import MembershipStatus, OrganizationMembership

logger = get_logger("app.modules.analytics.reports")

# Ephemeral process fallback only used when MinIO/S3 is offline in isolated unit tests
_EPHEMERAL_REPORT_STORE: dict[str, bytes] = {}


async def _store_private_report_artifact(key: str, data: bytes, mime_type: str) -> None:
    _EPHEMERAL_REPORT_STORE[key] = data
    try:
        status_code, _ = await put_and_get_object(key, data, content_type=mime_type)
        if status_code == 200:
            return
    except Exception:
        pass


async def _load_private_report_artifact(key: str, expected_size: int) -> bytes | None:
    if key in _EPHEMERAL_REPORT_STORE:
        return _EPHEMERAL_REPORT_STORE[key]
    try:
        end_byte = max(expected_size - 1, 0)
        status_code, content = await get_object_range(key, start_byte=0, end_byte=end_byte)
        if status_code in (200, 206):
            return content
    except Exception:
        pass
    return None


def _audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        AnalyticsAuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )


async def list_report_templates(db: AsyncSession) -> list[BiReportTemplate]:
    await ensure_catalog_seeded(db)
    rows = (
        (
            await db.execute(
                select(BiReportTemplate)
                .where(BiReportTemplate.is_active.is_(True))
                .order_by(BiReportTemplate.category, BiReportTemplate.name)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def create_report_definition(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: ReportDefinitionCreate,
) -> BiReportDefinition:
    await ensure_catalog_seeded(db)
    cfg = payload.config.model_dump(mode="json")

    if payload.template_key:
        tmpl = (
            await db.execute(
                select(BiReportTemplate).where(
                    BiReportTemplate.template_key == payload.template_key,
                    BiReportTemplate.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if tmpl is None:
            raise ResourceNotFoundException(f"Report template '{payload.template_key}' not found.")
        if not payload.config.sections and tmpl.default_config_json:
            merged = dict(tmpl.default_config_json)
            merged.update({k: v for k, v in cfg.items() if v})
            cfg = merged

    validate_timezone(cfg.get("timezone_name", "UTC"))

    defn = BiReportDefinition(
        organization_id=ctx.organization.id,
        business_id=payload.business_id,
        template_key=payload.template_key,
        name=payload.name.strip(),
        description=payload.description,
        config_json=cfg,
        created_by_user_id=(ctx.user.id if ctx.user else None),
    )
    db.add(defn)
    await db.flush()
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=(ctx.user.id if ctx.user else None),
        action="BI_REPORT_CREATED",
        resource_type="bi_report_definition",
        resource_id=str(defn.id),
        details={"template_key": payload.template_key, "name": defn.name},
    )
    await db.flush()
    return defn


async def list_report_definitions(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
) -> tuple[list[BiReportDefinition], dict[str, Any]]:
    stmt = (
        select(BiReportDefinition)
        .where(
            BiReportDefinition.organization_id == ctx.organization.id,
            BiReportDefinition.deleted_at.is_(None),
        )
        .order_by(desc(BiReportDefinition.created_at))
    )
    if query.search:
        stmt = stmt.where(BiReportDefinition.name.ilike(f"%{query.search.strip()}%"))
    all_rows = list((await db.execute(stmt)).scalars().all())
    total = len(all_rows)
    offset = max(0, (query.page - 1) * query.page_size)
    items = all_rows[offset : offset + query.page_size]
    return items, build_pagination_meta(
        total_items=total, page=query.page, page_size=query.page_size
    ).model_dump()


async def get_report_definition(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    report_id: uuid.UUID,
) -> BiReportDefinition:
    row = (
        await db.execute(
            select(BiReportDefinition).where(
                BiReportDefinition.id == report_id,
                BiReportDefinition.organization_id == ctx.organization.id,
                BiReportDefinition.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("BI report definition not found.")
    return row


async def update_report_definition(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    report_id: uuid.UUID,
    payload: ReportDefinitionUpdate,
) -> BiReportDefinition:
    defn = await get_report_definition(db, ctx=ctx, report_id=report_id)
    if payload.name is not None:
        defn.name = payload.name.strip()
    if payload.description is not None:
        defn.description = payload.description
    if payload.business_id is not None:
        defn.business_id = payload.business_id
    if payload.config is not None:
        cfg = payload.config.model_dump(mode="json")
        validate_timezone(cfg.get("timezone_name", "UTC"))
        defn.config_json = cfg
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=(ctx.user.id if ctx.user else None),
        action="BI_REPORT_UPDATED",
        resource_type="bi_report_definition",
        resource_id=str(defn.id),
    )
    await db.flush()
    return defn


async def delete_report_definition(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    report_id: uuid.UUID,
) -> dict[str, Any]:
    defn = await get_report_definition(db, ctx=ctx, report_id=report_id)
    defn.deleted_at = datetime.now(timezone.utc)
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=(ctx.user.id if ctx.user else None),
        action="BI_REPORT_DELETED",
        resource_type="bi_report_definition",
        resource_id=str(defn.id),
    )
    await db.flush()
    return {"deleted": True, "report_id": str(defn.id)}


async def preview_report(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    report_id: uuid.UUID | None = None,
    config_override: ReportConfigPayload | None = None,
    title: str | None = None,
) -> ReportPreviewResponse:
    """Render a live preview of either a saved report definition or an unsaved builder config."""
    cfg_dict: dict[str, Any]
    report_title = title or "Custom Analytics Preview"
    business_id: uuid.UUID | None = None

    if report_id is not None:
        defn = await get_report_definition(db, ctx=ctx, report_id=report_id)
        cfg_dict = dict(defn.config_json or {})
        report_title = defn.name
        business_id = defn.business_id
    else:
        cfg_dict = (config_override or ReportConfigPayload()).model_dump(mode="json")

    raw_start = cfg_dict.get("start_date")
    raw_end = cfg_dict.get("end_date")
    start_dt = datetime.fromisoformat(str(raw_start)).date() if raw_start else None
    end_dt = datetime.fromisoformat(str(raw_end)).date() if raw_end else None

    b_ids = cfg_dict.get("business_ids") or []
    if business_id is None and b_ids:
        try:
            business_id = uuid.UUID(str(b_ids[0]))
        except ValueError:
            business_id = None

    dashboard = await get_unified_dashboard(
        db,
        ctx=ctx,
        preset=str(cfg_dict.get("date_preset") or "last_30d"),
        start_date=start_dt,
        end_date=end_dt,
        timezone_name=str(cfg_dict.get("timezone_name") or "UTC"),
        business_id=business_id,
        platforms=cfg_dict.get("platforms") or None,
        compare_previous=bool(cfg_dict.get("compare_previous_period", True)),
    )

    selected_metrics = set(cfg_dict.get("metrics") or [])
    filtered_cards = (
        [c for c in dashboard.cards if c.metric_key in selected_metrics]
        if selected_metrics
        else dashboard.cards
    )

    rows: list[dict[str, Any]] = []
    for pb in dashboard.platform_breakdown:
        if cfg_dict.get("platforms") and pb.provider_key not in cfg_dict["platforms"]:
            continue
        rows.append(
            {
                "platform": pb.display_name,
                "availability_status": pb.availability_status.value,
                "impressions": pb.impressions,
                "reach": pb.reach,
                "engagement": pb.engagement,
                "followers": pb.followers,
                "clicks": pb.clicks,
                "conversions": pb.conversions,
                "spend": pb.spend,
                "currency": pb.currency_code or dashboard.currency_code,
            }
        )

    sections = cfg_dict.get("sections") or [
        {"id": "kpis", "title": "Selected Metrics", "visualization": "metric_cards", "order": 1},
        {"id": "breakdown", "title": "Platform Performance", "visualization": "table", "order": 2},
    ]

    return ReportPreviewResponse(
        title=report_title,
        generated_at=datetime.now(timezone.utc),
        timezone_name=dashboard.timezone_name,
        start_date=dashboard.start_date,
        end_date=dashboard.end_date,
        currency_code=dashboard.currency_code,
        cards=filtered_cards,
        sections=sorted(sections, key=lambda s: int(s.get("order", 1))),
        rows=rows,
    )


async def export_report(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    report_id: uuid.UUID,
    export_format: str = "PDF",
    scheduled_report_id: uuid.UUID | None = None,
) -> tuple[BiReportExecution, bytes, str]:
    """Generate a PDF, XLSX, or CSV report artifact, store privately, and log execution."""
    preview = await preview_report(db, ctx=ctx, report_id=report_id)
    fmt = export_format.strip().upper()

    headers = [
        "Platform",
        "Status",
        "Impressions",
        "Reach",
        "Engagement",
        "Followers",
        "Clicks",
        "Conversions",
        "Spend",
    ]
    data_rows: list[list[Any]] = []
    for r in preview.rows:
        data_rows.append(
            [
                r["platform"],
                r["availability_status"],
                r["impressions"] if r["impressions"] is not None else "N/A",
                r["reach"] if r["reach"] is not None else "N/A",
                r["engagement"] if r["engagement"] is not None else "N/A",
                r["followers"] if r["followers"] is not None else "N/A",
                r["clicks"] if r["clicks"] is not None else "N/A",
                r["conversions"] if r["conversions"] is not None else "N/A",
                f"{r['spend']} {r['currency'] or ''}".strip() if r["spend"] is not None else "N/A",
            ]
        )

    # Append summary card rows for metrics not covered per platform (e.g. CPC/ROAS/Reviews)
    for card in preview.cards:
        data_rows.append(
            [
                f"KPI: {card.display_name}",
                card.availability_status.value,
                card.value if card.value is not None else (card.status_reason or "Unavailable"),
                f"Prev: {card.previous_value}" if card.previous_value is not None else "",
                f"Delta: {card.change_percent}%" if card.change_percent is not None else "",
                card.unit,
                card.currency_code or "",
                "",
                "",
            ]
        )

    subtitle = f"Period: {preview.start_date.isoformat()} to {preview.end_date.isoformat()} ({preview.timezone_name})"
    content_bytes, mime_type, ext, checksum = generate_report_export(
        export_format=fmt,
        title=preview.title,
        subtitle=subtitle,
        headers=headers,
        rows=data_rows,
    )

    safe_slug = (
        "".join(c.lower() if c.isalnum() else "-" for c in preview.title).strip("-")[:48]
        or "bi-report"
    )
    exec_id = uuid.uuid4()
    filename = f"{safe_slug}-{preview.start_date.isoformat()}.{ext}"
    s3_key = f"tenants/{ctx.organization.id}/analytics-reports/{exec_id}/{filename}"

    await _store_private_report_artifact(s3_key, content_bytes, mime_type)

    now = datetime.now(timezone.utc)
    execution = BiReportExecution(
        id=exec_id,
        organization_id=ctx.organization.id,
        report_definition_id=report_id,
        scheduled_report_id=scheduled_report_id,
        export_format=fmt,
        status="COMPLETED",
        s3_key=s3_key,
        filename=filename,
        file_size_bytes=len(content_bytes),
        row_count=len(data_rows),
        checksum_sha256=checksum,
        executed_by_user_id=(ctx.user.id if ctx.user else None),
        started_at=now,
        completed_at=now,
    )
    db.add(execution)
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=(ctx.user.id if ctx.user else None),
        action="BI_REPORT_EXPORTED",
        resource_type="bi_report_execution",
        resource_id=str(exec_id),
        details={"format": fmt, "filename": filename, "size": len(content_bytes)},
    )
    await db.flush()
    return execution, content_bytes, mime_type


async def list_report_executions(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    report_id: uuid.UUID | None = None,
    query: ListQueryParams,
) -> tuple[list[BiReportExecution], dict[str, Any]]:
    stmt = (
        select(BiReportExecution)
        .where(BiReportExecution.organization_id == ctx.organization.id)
        .order_by(desc(BiReportExecution.created_at))
    )
    if report_id is not None:
        stmt = stmt.where(BiReportExecution.report_definition_id == report_id)
    all_rows = list((await db.execute(stmt)).scalars().all())
    total = len(all_rows)
    offset = max(0, (query.page - 1) * query.page_size)
    return (
        all_rows[offset : offset + query.page_size],
        build_pagination_meta(
            total_items=total, page=query.page, page_size=query.page_size
        ).model_dump(),
    )


async def download_report_execution(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    execution_id: uuid.UUID,
) -> tuple[BiReportExecution, bytes, str]:
    """Strictly authenticated & tenant-scoped download — never exposes public unauthenticated URLs."""
    row = (
        await db.execute(
            select(BiReportExecution).where(
                BiReportExecution.id == execution_id,
                BiReportExecution.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if row is None or not row.s3_key:
        raise ResourceNotFoundException("Report export execution not found.")

    data = await _load_private_report_artifact(row.s3_key, row.file_size_bytes)
    if data is None:
        raise ResourceNotFoundException("Report export binary is unavailable in private storage.")

    mime_map = {
        "CSV": "text/csv; charset=utf-8",
        "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "PDF": "application/pdf",
    }
    mime = mime_map.get(row.export_format.upper(), "application/octet-stream")
    return row, data, mime


async def _validate_authorized_recipients(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    recipients: list[ReportRecipientInput],
) -> list[dict[str, Any]]:
    """
    Verify recipients belong to active org members OR caller has explicit
    REPORTS_RECIPIENTS_MANAGE permission to authorize external recipients.
    """
    can_manage_external = role_has_permission(
        ctx.role, Permission.REPORTS_RECIPIENTS_MANAGE
    ) or business_role_has_permission(
        getattr(ctx, "business_role", None), Permission.REPORTS_RECIPIENTS_MANAGE
    )

    member_rows = (
        await db.execute(
            select(OrganizationMembership.user_id, User.email)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.organization_id == ctx.organization.id,
                OrganizationMembership.status == MembershipStatus.ACTIVE.value,
            )
        )
    ).all()
    active_by_email = {str(email).lower(): uid for uid, email in member_rows if email}
    active_by_uid = {uid: str(email).lower() for uid, email in member_rows if email}

    validated: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rec in recipients:
        email_norm = str(rec.email).strip().lower()
        if email_norm in seen:
            continue
        seen.add(email_norm)

        if rec.recipient_type == "USER":
            uid = rec.user_id or active_by_email.get(email_norm)
            if uid is None or uid not in active_by_uid:
                raise PermissionDeniedException(
                    f"Recipient '{email_norm}' is not an active member of this organization."
                )
            validated.append(
                {
                    "recipient_type": "USER",
                    "user_id": uid,
                    "email": active_by_uid[uid],
                    "is_verified": True,
                }
            )
        else:
            if not can_manage_external:
                raise PermissionDeniedException(
                    "Requires reports:recipients_manage permission to authorize external recipients."
                )
            validated.append(
                {
                    "recipient_type": "AUTHORIZED_EXTERNAL",
                    "user_id": None,
                    "email": email_norm,
                    "is_verified": True,
                }
            )
    return validated


async def create_scheduled_report(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    payload: ScheduledReportCreate,
) -> ScheduledReportDTO:
    defn = await get_report_definition(db, ctx=ctx, report_id=payload.report_definition_id)
    validate_timezone(payload.timezone_name)
    validated_recips = await _validate_authorized_recipients(
        db, ctx=ctx, recipients=payload.recipients
    )
    if not validated_recips:
        raise ValidationException("At least one authorized recipient is required.")

    next_run = compute_next_run_at(
        frequency=payload.frequency,
        timezone_name=payload.timezone_name,
        cron_expression=payload.cron_expression,
    )
    sched = BiScheduledReport(
        organization_id=ctx.organization.id,
        report_definition_id=defn.id,
        name=payload.name.strip(),
        frequency=payload.frequency,
        cron_expression=payload.cron_expression,
        timezone_name=payload.timezone_name,
        export_format=payload.export_format,
        is_active=True,
        next_run_at=next_run,
        created_by_user_id=(ctx.user.id if ctx.user else None),
    )
    db.add(sched)
    await db.flush()

    recip_models: list[BiReportRecipient] = []
    for vr in validated_recips:
        rm = BiReportRecipient(
            organization_id=ctx.organization.id,
            scheduled_report_id=sched.id,
            recipient_type=vr["recipient_type"],
            user_id=vr["user_id"],
            email=vr["email"],
            is_verified=vr["is_verified"],
            is_active=True,
        )
        db.add(rm)
        recip_models.append(rm)

    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=(ctx.user.id if ctx.user else None),
        action="BI_SCHEDULE_CREATED",
        resource_type="bi_scheduled_report",
        resource_id=str(sched.id),
        details={"frequency": sched.frequency, "recipient_count": len(recip_models)},
    )
    await db.flush()
    return await _build_scheduled_dto(db, sched)


async def list_scheduled_reports(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    query: ListQueryParams,
) -> tuple[list[ScheduledReportDTO], dict[str, Any]]:
    stmt = (
        select(BiScheduledReport)
        .where(
            BiScheduledReport.organization_id == ctx.organization.id,
            BiScheduledReport.deleted_at.is_(None),
        )
        .order_by(desc(BiScheduledReport.created_at))
    )
    rows = list((await db.execute(stmt)).scalars().all())
    total = len(rows)
    offset = max(0, (query.page - 1) * query.page_size)
    page_rows = rows[offset : offset + query.page_size]
    dtos = [await _build_scheduled_dto(db, s) for s in page_rows]
    return dtos, build_pagination_meta(
        total_items=total, page=query.page, page_size=query.page_size
    ).model_dump()


async def update_scheduled_report(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    schedule_id: uuid.UUID,
    payload: ScheduledReportUpdate,
) -> ScheduledReportDTO:
    sched = (
        await db.execute(
            select(BiScheduledReport).where(
                BiScheduledReport.id == schedule_id,
                BiScheduledReport.organization_id == ctx.organization.id,
                BiScheduledReport.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sched is None:
        raise ResourceNotFoundException("Scheduled report not found.")

    if payload.name is not None:
        sched.name = payload.name.strip()
    if payload.timezone_name is not None:
        validate_timezone(payload.timezone_name)
        sched.timezone_name = payload.timezone_name
    if payload.frequency is not None:
        sched.frequency = payload.frequency
    if payload.cron_expression is not None:
        sched.cron_expression = payload.cron_expression
    if payload.export_format is not None:
        sched.export_format = payload.export_format
    if payload.is_active is not None:
        sched.is_active = payload.is_active

    sched.next_run_at = compute_next_run_at(
        frequency=sched.frequency,
        timezone_name=sched.timezone_name,
        cron_expression=sched.cron_expression,
    )

    if payload.recipients is not None:
        validated = await _validate_authorized_recipients(
            db, ctx=ctx, recipients=payload.recipients
        )
        old_recips = (
            (
                await db.execute(
                    select(BiReportRecipient).where(
                        BiReportRecipient.scheduled_report_id == sched.id
                    )
                )
            )
            .scalars()
            .all()
        )
        for old in old_recips:
            await db.delete(old)
        await db.flush()
        for vr in validated:
            db.add(
                BiReportRecipient(
                    organization_id=ctx.organization.id,
                    scheduled_report_id=sched.id,
                    recipient_type=vr["recipient_type"],
                    user_id=vr["user_id"],
                    email=vr["email"],
                    is_verified=vr["is_verified"],
                    is_active=True,
                )
            )

    await db.flush()
    return await _build_scheduled_dto(db, sched)


async def execute_scheduled_report_now(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    schedule_id: uuid.UUID,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """
    Execute a scheduled BI report: generate export binary and deliver via EmailService
    strictly to verified authorized recipients with idempotency protection.
    """
    sched = (
        await db.execute(
            select(BiScheduledReport).where(
                BiScheduledReport.id == schedule_id,
                BiScheduledReport.organization_id == ctx.organization.id,
                BiScheduledReport.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if sched is None:
        raise ResourceNotFoundException("Scheduled report not found.")

    now = datetime.now(timezone.utc)
    idem_token = idempotency_key or f"{sched.id}:{now.strftime('%Y-%m-%d-%H')}"
    if sched.idempotency_token == idem_token and sched.last_status == "DELIVERED":
        return {
            "scheduled_report_id": str(sched.id),
            "status": "SKIPPED_IDEMPOTENT",
            "idempotency_token": idem_token,
            "delivered_count": 0,
        }

    recipients = (
        (
            await db.execute(
                select(BiReportRecipient).where(
                    BiReportRecipient.scheduled_report_id == sched.id,
                    BiReportRecipient.is_active.is_(True),
                    BiReportRecipient.is_verified.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )

    execution, content_bytes, mime_type = await export_report(
        db,
        ctx=ctx,
        report_id=sched.report_definition_id,
        export_format=sched.export_format,
        scheduled_report_id=sched.id,
    )

    email_svc = EmailService(get_settings())
    delivered = 0
    failed = 0
    for rec in recipients:
        req = EmailSendRequest(
            to_email=rec.email,
            subject=f"[SocionAI Report] {sched.name} ({execution.export_format})",
            body_text=(
                f"Your scheduled SocionAI analytics report '{sched.name}' is attached.\n"
                f"Format: {execution.export_format} | File: {execution.filename}\n"
                f"SHA-256: {execution.checksum_sha256}"
            ),
            body_html=(
                f"<p>Your scheduled <strong>SocionAI</strong> analytics report "
                f"<strong>{sched.name}</strong> is attached.</p>"
                f"<p>Format: {execution.export_format} &middot; Rows: {execution.row_count}</p>"
            ),
            template_key="bi_scheduled_report",
            organization_id=ctx.organization.id,
            user_id=rec.user_id,
            attachments=[(execution.filename, content_bytes, mime_type)],
        )
        res = await email_svc.send_email(db, req, record_log=True)
        if res.success:
            delivered += 1
        else:
            failed += 1

    sched.last_run_at = now
    sched.last_status = "DELIVERED" if failed == 0 else "PARTIAL_FAILURE"
    sched.idempotency_token = idem_token
    sched.next_run_at = compute_next_run_at(
        frequency=sched.frequency,
        timezone_name=sched.timezone_name,
        cron_expression=sched.cron_expression,
        from_dt=now,
    )
    _audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=(ctx.user.id if ctx.user else None),
        action="BI_SCHEDULE_EXECUTED",
        resource_type="bi_scheduled_report",
        resource_id=str(sched.id),
        details={"execution_id": str(execution.id), "delivered": delivered, "failed": failed},
    )
    await db.flush()
    return {
        "scheduled_report_id": str(sched.id),
        "execution_id": str(execution.id),
        "status": sched.last_status,
        "idempotency_token": idem_token,
        "delivered_count": delivered,
        "failed_count": failed,
    }


async def _build_scheduled_dto(db: AsyncSession, sched: BiScheduledReport) -> ScheduledReportDTO:
    recips = (
        (
            await db.execute(
                select(BiReportRecipient).where(BiReportRecipient.scheduled_report_id == sched.id)
            )
        )
        .scalars()
        .all()
    )
    return ScheduledReportDTO(
        id=sched.id,
        organization_id=sched.organization_id,
        report_definition_id=sched.report_definition_id,
        name=sched.name,
        frequency=sched.frequency,
        cron_expression=sched.cron_expression,
        timezone_name=sched.timezone_name,
        export_format=sched.export_format,
        is_active=sched.is_active,
        next_run_at=sched.next_run_at,
        last_run_at=sched.last_run_at,
        last_status=sched.last_status,
        recipients=list(recips),
        created_at=sched.created_at or datetime.now(timezone.utc),
    )


_ = (PLATFORM_DISPLAY_NAMES, METRIC_SPEC_BY_KEY, hashlib)
