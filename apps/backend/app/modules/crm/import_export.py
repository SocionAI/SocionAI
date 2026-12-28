"""Secure CSV/XLSX CRM Import & Permissioned Export Service (Prompt 35 §17)."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.storage import get_object_range, put_and_get_object
from app.core.tenancy import TenantContext
from app.modules.analytics.exporters import render_csv_bytes, render_xlsx_bytes
from app.modules.crm.models import (
    CrmContact,
    CrmExportJob,
    CrmImportJob,
    CrmJobStatus,
    CrmLead,
    CrmOpportunity,
)
from app.modules.crm.schemas import (
    CrmContactCreateDTO,
    CrmExportRequestDTO,
    CrmImportPreviewRequestDTO,
    CrmLeadCreateDTO,
)
from app.modules.crm.segmentation_service import evaluate_segment_contacts
from app.modules.crm.service import (
    create_contact,
    create_lead,
    ensure_crm_entitlement,
    get_or_create_crm_settings,
    record_crm_audit,
)
from app.modules.crm.validators import mask_email, mask_phone, normalize_email, normalize_phone_e164

_EPHEMERAL_CRM_STORE: dict[str, bytes] = {}

PII_FIELDS = {"email", "phone_e164", "address_line1", "postal_code"}


async def _store_private_bytes(key: str, data: bytes, content_type: str) -> None:
    _EPHEMERAL_CRM_STORE[key] = data
    try:
        status_code, _ = await put_and_get_object(key, data, content_type=content_type)
        if status_code == 200:
            return
    except Exception:
        pass


async def _load_private_bytes(key: str, expected_size: int) -> bytes | None:
    if key in _EPHEMERAL_CRM_STORE:
        return _EPHEMERAL_CRM_STORE[key]
    try:
        end_byte = max(expected_size - 1, 0)
        status_code, content = await get_object_range(key, start_byte=0, end_byte=end_byte)
        if status_code in (200, 206):
            return content
    except Exception:
        pass
    return None


def parse_tabular_bytes(raw_bytes: bytes, file_format: str) -> list[dict[str, str]]:
    """Parses CSV or minimal OOXML XLSX without external spreadsheet libraries."""
    fmt = file_format.upper()
    if fmt == "CSV":
        text = raw_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [
            {str(k).strip(): (str(v).strip() if v is not None else "") for k, v in row.items() if k}
            for row in reader
        ]
    if fmt == "XLSX":
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                shared: list[str] = []
                if "xl/sharedStrings.xml" in zf.namelist():
                    sst_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                    for si in sst_root.iter():
                        if si.tag.endswith("}t") or si.tag == "t":
                            shared.append(si.text or "")
                sheet_name = next(
                    (
                        n
                        for n in zf.namelist()
                        if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
                    ),
                    None,
                )
                if not sheet_name:
                    raise ValidationException("XLSX archive contains no worksheet.")
                ws_root = ET.fromstring(zf.read(sheet_name))
                table_rows: list[list[str]] = []
                for row_el in ws_root.iter():
                    if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                        continue
                    row_vals: list[str] = []
                    for c_el in row_el:
                        cell_type = c_el.attrib.get("t", "")
                        val_text = ""
                        for child in c_el:
                            if child.tag.endswith("}v") or child.tag == "v":
                                val_text = child.text or ""
                            elif child.tag.endswith("}is") or child.tag == "is":
                                val_text = "".join(
                                    t.text or ""
                                    for t in child.iter()
                                    if t.tag.endswith("}t") or t.tag == "t"
                                )
                        if cell_type == "s" and val_text.isdigit():
                            idx = int(val_text)
                            val_text = shared[idx] if 0 <= idx < len(shared) else ""
                        row_vals.append(val_text.strip())
                    if any(row_vals):
                        table_rows.append(row_vals)
                if not table_rows:
                    return []
                headers = [h.strip() for h in table_rows[0]]
                records: list[dict[str, str]] = []
                for r in table_rows[1:]:
                    rec = {
                        headers[i]: (r[i] if i < len(r) else "")
                        for i in range(len(headers))
                        if headers[i]
                    }
                    records.append(rec)
                return records
        except zipfile.BadZipFile as exc:
            raise ValidationException("Invalid XLSX file.") from exc
    raise ValidationException("Unsupported import format. Use CSV or XLSX.")


def _map_row(row: dict[str, str], mapping: dict[str, str]) -> dict[str, str]:
    if not mapping:
        return {k.lower().replace(" ", "_"): v for k, v in row.items()}
    mapped: dict[str, str] = {}
    for src_col, target_field in mapping.items():
        if src_col in row:
            mapped[target_field] = row[src_col]
    return mapped


async def preview_import(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    dto: CrmImportPreviewRequestDTO,
    idempotency_key: str | None = None,
) -> CrmImportJob:
    if not ctx.has_permission(Permission.CRM_IMPORT.value):
        raise PermissionDeniedException(Permission.CRM_IMPORT.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.import_export.enabled")

    if idempotency_key:
        existing = (
            await db.execute(
                select(CrmImportJob).where(
                    CrmImportJob.organization_id == ctx.organization.id,
                    CrmImportJob.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    try:
        raw_bytes = base64.b64decode(dto.content_base64)
    except Exception as exc:
        raise ValidationException("Invalid base64 import payload.") from exc

    settings_row = await get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    rows = parse_tabular_bytes(raw_bytes, dto.file_format)
    if len(rows) > settings_row.import_max_rows:
        raise ValidationException(
            f"Import exceeds maximum allowed rows ({settings_row.import_max_rows})."
        )

    errors: list[dict[str, Any]] = []
    preview: list[dict[str, Any]] = []
    valid_count = 0
    duplicate_count = 0

    existing_emails = set(
        (
            await db.execute(
                select(CrmContact.email).where(
                    CrmContact.organization_id == ctx.organization.id,
                    CrmContact.email.is_not(None),
                    CrmContact.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    existing_phones = set(
        (
            await db.execute(
                select(CrmContact.phone_e164).where(
                    CrmContact.organization_id == ctx.organization.id,
                    CrmContact.phone_e164.is_not(None),
                    CrmContact.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )

    for idx, raw_row in enumerate(rows, start=1):
        mapped = _map_row(raw_row, dto.column_mapping_json)
        name = (mapped.get("full_name") or mapped.get("name") or "").strip()
        if not name:
            errors.append({"row": idx, "error": "Missing required full_name/name."})
            continue
        try:
            email = normalize_email(mapped.get("email"))
            phone = normalize_phone_e164(mapped.get("phone_e164") or mapped.get("phone"))
        except ValidationException as exc:
            errors.append({"row": idx, "error": exc.message})
            continue

        is_dup = bool((email and email in existing_emails) or (phone and phone in existing_phones))
        if is_dup:
            duplicate_count += 1
        valid_count += 1
        if len(preview) < 10:
            preview.append(
                {
                    "row": idx,
                    "full_name": name,
                    "email": email,
                    "phone_e164": phone,
                    "is_duplicate": is_dup,
                }
            )

    s3_key = f"tenants/{ctx.organization.id}/crm/imports/{uuid.uuid4()}-{dto.filename}"
    await _store_private_bytes(s3_key, raw_bytes, "application/octet-stream")

    job = CrmImportJob(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=dto.business_id,
        entity_type=dto.entity_type,
        filename=dto.filename,
        file_format=dto.file_format,
        status=CrmJobStatus.VALIDATED.value,
        column_mapping_json=dto.column_mapping_json,
        duplicate_policy=dto.duplicate_policy,
        total_rows=len(rows),
        valid_rows=valid_count,
        duplicate_count=duplicate_count,
        error_count=len(errors),
        errors_json=errors[:200],
        preview_json=preview,
        s3_key=s3_key,
        idempotency_key=idempotency_key,
        created_by_user_id=ctx.user.id,
    )
    db.add(job)
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:import_previewed",
        resource_type="crm_import_job",
        resource_id=str(job.id),
        details={"total_rows": len(rows), "valid_rows": valid_count, "error_count": len(errors)},
    )
    await db.commit()
    await db.refresh(job)
    return job


async def execute_import_job(
    db: AsyncSession, *, ctx: TenantContext, import_job_id: uuid.UUID
) -> CrmImportJob:
    if not ctx.has_permission(Permission.CRM_IMPORT.value):
        raise PermissionDeniedException(Permission.CRM_IMPORT.value)
    job = await db.get(CrmImportJob, import_job_id)
    if job is None or job.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("CrmImportJob", str(import_job_id))
    if job.status in {CrmJobStatus.COMPLETED.value, CrmJobStatus.COMPLETED_WITH_ERRORS.value}:
        return job

    raw_bytes = await _load_private_bytes(job.s3_key or "", 10_000_000)
    if raw_bytes is None:
        job.status = CrmJobStatus.FAILED.value
        await db.commit()
        raise ValidationException("Import source file could not be loaded.")

    rows = parse_tabular_bytes(raw_bytes, job.file_format)
    created = 0
    updated = 0
    skipped = 0
    errors = list(job.errors_json or [])

    for _idx, raw_row in enumerate(rows, start=1):
        mapped = _map_row(raw_row, job.column_mapping_json)
        name = (mapped.get("full_name") or mapped.get("name") or "").strip()
        if not name:
            continue
        try:
            email = normalize_email(mapped.get("email"))
            phone = normalize_phone_e164(mapped.get("phone_e164") or mapped.get("phone"))
        except ValidationException:
            continue

        dup_contact = None
        if email:
            dup_contact = (
                await db.execute(
                    select(CrmContact).where(
                        CrmContact.organization_id == ctx.organization.id,
                        CrmContact.email == email,
                        CrmContact.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
        if dup_contact is None and phone:
            dup_contact = (
                await db.execute(
                    select(CrmContact).where(
                        CrmContact.organization_id == ctx.organization.id,
                        CrmContact.phone_e164 == phone,
                        CrmContact.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()

        if dup_contact is not None:
            if job.duplicate_policy == "SKIP":
                skipped += 1
                continue
            if job.duplicate_policy == "UPDATE":
                dup_contact.full_name = name
                if mapped.get("company_name"):
                    dup_contact.company_name = mapped["company_name"]
                if mapped.get("job_title"):
                    dup_contact.job_title = mapped["job_title"]
                updated += 1
                if job.entity_type == "CONTACT":
                    continue

        if job.entity_type == "LEAD":
            await create_lead(
                db,
                ctx=ctx,
                dto=CrmLeadCreateDTO(
                    business_id=job.business_id,
                    contact_id=dup_contact.id if dup_contact else None,
                    full_name=name,
                    email=email,
                    phone_e164=phone,
                    company_name=mapped.get("company_name") or None,
                    source_key="CSV_IMPORT",
                    create_contact_if_missing=(dup_contact is None),
                ),
                commit=False,
            )
            created += 1
        else:
            await create_contact(
                db,
                ctx=ctx,
                dto=CrmContactCreateDTO(
                    business_id=job.business_id,
                    full_name=name,
                    email=email,
                    phone_e164=phone,
                    company_name=mapped.get("company_name") or None,
                    job_title=mapped.get("job_title") or None,
                    country=mapped.get("country") or None,
                    region=mapped.get("region") or None,
                    contact_source="CSV_IMPORT",
                ),
                commit=False,
            )
            created += 1

    job.created_count = created
    job.updated_count = updated
    job.skipped_count = skipped
    job.completed_at = datetime.now(timezone.utc)
    job.status = (
        CrmJobStatus.COMPLETED_WITH_ERRORS.value if errors else CrmJobStatus.COMPLETED.value
    )
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:import_executed",
        resource_type="crm_import_job",
        resource_id=str(job.id),
        details={"created": created, "updated": updated, "skipped": skipped},
    )
    await db.commit()
    await db.refresh(job)
    return job


async def create_export_job(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmExportRequestDTO
) -> CrmExportJob:
    if not ctx.has_permission(Permission.CRM_EXPORT.value):
        raise PermissionDeniedException(Permission.CRM_EXPORT.value)
    await ensure_crm_entitlement(db, ctx.organization.id, "crm.import_export.enabled")
    settings_row = await get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    # Export carries personal data only for roles explicitly cleared for PII egress;
    # viewing PII on screen (`crm:contacts_pii_view`) never implies it in a file.
    allow_pii = ctx.has_permission(Permission.CRM_EXPORT_PII.value)

    default_fields = {
        "CONTACT": [
            "id",
            "full_name",
            "email",
            "phone_e164",
            "company_name",
            "lifecycle_stage_key",
            "customer_status",
            "consent_status",
            "country",
        ],
        "LEAD": [
            "id",
            "full_name",
            "email",
            "phone_e164",
            "company_name",
            "source_key",
            "status",
            "lead_score",
            "consent_status",
        ],
        "OPPORTUNITY": [
            "id",
            "title",
            "amount_cents",
            "currency",
            "probability",
            "status",
            "expected_close_date",
        ],
        "SEGMENT": [
            "id",
            "full_name",
            "email",
            "phone_e164",
            "lifecycle_stage_key",
            "customer_status",
        ],
    }[dto.entity_type]

    selected_fields = dto.selected_fields_json or default_fields
    records: list[dict[str, Any]] = []

    if dto.entity_type == "CONTACT":
        stmt = select(CrmContact).where(
            CrmContact.organization_id == ctx.organization.id,
            CrmContact.is_deleted.is_(False),
            CrmContact.merged_into_contact_id.is_(None),
        )
        if dto.filters_json.get("lifecycle_stage_key"):
            stmt = stmt.where(
                CrmContact.lifecycle_stage_key
                == str(dto.filters_json["lifecycle_stage_key"]).upper()
            )
        for c in (
            (await db.execute(stmt.order_by(desc(CrmContact.created_at)).limit(5000)))
            .scalars()
            .all()
        ):
            records.append(
                {
                    "id": str(c.id),
                    "full_name": c.full_name,
                    "email": c.email if allow_pii else mask_email(c.email),
                    "phone_e164": c.phone_e164 if allow_pii else mask_phone(c.phone_e164),
                    "company_name": c.company_name,
                    "lifecycle_stage_key": c.lifecycle_stage_key,
                    "customer_status": c.customer_status,
                    "consent_status": c.consent_status,
                    "country": c.country,
                }
            )
    elif dto.entity_type == "LEAD":
        stmt = select(CrmLead).where(
            CrmLead.organization_id == ctx.organization.id, CrmLead.is_deleted.is_(False)
        )
        if dto.filters_json.get("status"):
            stmt = stmt.where(CrmLead.status == str(dto.filters_json["status"]).upper())
        for ld in (
            (await db.execute(stmt.order_by(desc(CrmLead.created_at)).limit(5000))).scalars().all()
        ):
            records.append(
                {
                    "id": str(ld.id),
                    "full_name": ld.full_name,
                    "email": ld.email if allow_pii else mask_email(ld.email),
                    "phone_e164": ld.phone_e164 if allow_pii else mask_phone(ld.phone_e164),
                    "company_name": ld.company_name,
                    "source_key": ld.source_key,
                    "status": ld.status,
                    "lead_score": ld.lead_score,
                    "consent_status": ld.consent_status,
                }
            )
    elif dto.entity_type == "OPPORTUNITY":
        stmt = select(CrmOpportunity).where(
            CrmOpportunity.organization_id == ctx.organization.id,
            CrmOpportunity.is_deleted.is_(False),
        )
        for op in (
            (await db.execute(stmt.order_by(desc(CrmOpportunity.created_at)).limit(5000)))
            .scalars()
            .all()
        ):
            records.append(
                {
                    "id": str(op.id),
                    "title": op.title,
                    "amount_cents": op.amount_cents,
                    "currency": op.currency,
                    "probability": op.probability,
                    "status": op.status,
                    "expected_close_date": op.expected_close_date.isoformat()
                    if op.expected_close_date
                    else "",
                }
            )
    elif dto.entity_type == "SEGMENT":
        seg_id = dto.filters_json.get("segment_id")
        if not seg_id:
            raise ValidationException("filters_json.segment_id is required for SEGMENT export.")
        from app.modules.crm.models import CrmSegment

        seg = await db.get(CrmSegment, uuid.UUID(str(seg_id)))
        if seg is None or seg.organization_id != ctx.organization.id or seg.is_deleted:
            raise ResourceNotFoundException("CrmSegment", str(seg_id))
        members = await evaluate_segment_contacts(
            db,
            organization_id=ctx.organization.id,
            segment_mode=seg.segment_mode,
            criteria=seg.criteria_json,
            static_contact_ids=seg.static_contact_ids_json,
        )
        for c in members:
            records.append(
                {
                    "id": str(c.id),
                    "full_name": c.full_name,
                    "email": c.email if allow_pii else mask_email(c.email),
                    "phone_e164": c.phone_e164 if allow_pii else mask_phone(c.phone_e164),
                    "lifecycle_stage_key": c.lifecycle_stage_key,
                    "customer_status": c.customer_status,
                }
            )

    rows = [[r.get(f, "") for f in selected_fields] for r in records]
    title = f"SocionAI CRM {dto.entity_type} Export"
    subtitle = f"Organization {ctx.organization.name} | PII Redacted: {not allow_pii}"
    if dto.export_format == "XLSX":
        data = render_xlsx_bytes(title=title, subtitle=subtitle, headers=selected_fields, rows=rows)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    else:
        data = render_csv_bytes(title=title, subtitle=subtitle, headers=selected_fields, rows=rows)
        mime = "text/csv; charset=utf-8"
        ext = "csv"

    job_id = uuid.uuid4()
    filename = f"crm-{dto.entity_type.lower()}-{job_id}.{ext}"
    s3_key = f"tenants/{ctx.organization.id}/crm/exports/{filename}"
    await _store_private_bytes(s3_key, data, mime)

    now = datetime.now(timezone.utc)
    job = CrmExportJob(
        id=job_id,
        organization_id=ctx.organization.id,
        entity_type=dto.entity_type,
        export_format=dto.export_format,
        selected_fields_json=selected_fields,
        filters_json=dto.filters_json,
        status=CrmJobStatus.COMPLETED.value,
        row_count=len(rows),
        s3_key=s3_key,
        filename=filename,
        file_size_bytes=len(data),
        checksum_sha256=hashlib.sha256(data).hexdigest(),
        expires_at=now + timedelta(hours=settings_row.export_expiry_hours),
        created_by_user_id=ctx.user.id,
        completed_at=now,
    )
    db.add(job)
    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:export_generated",
        resource_type="crm_export_job",
        resource_id=str(job.id),
        details={
            "entity_type": dto.entity_type,
            "row_count": len(rows),
            "pii_redacted": not allow_pii,
        },
    )
    await db.commit()
    await db.refresh(job)
    return job


async def download_export_job(
    db: AsyncSession, *, ctx: TenantContext, export_job_id: uuid.UUID
) -> tuple[CrmExportJob, bytes]:
    if not ctx.has_permission(Permission.CRM_EXPORT.value):
        raise PermissionDeniedException(Permission.CRM_EXPORT.value)
    job = await db.get(CrmExportJob, export_job_id)
    if job is None or job.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("CrmExportJob", str(export_job_id))
    if job.expires_at and job.expires_at < datetime.now(timezone.utc):
        raise ValidationException("Export download link has expired. Generate a fresh export.")
    content = await _load_private_bytes(job.s3_key or "", job.file_size_bytes)
    if content is None:
        raise ResourceNotFoundException("CrmExportArtifact", job.filename)
    return job, content
