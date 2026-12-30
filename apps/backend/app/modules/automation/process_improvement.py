"""Process Improvement with Employee Feedback using AI & Baserow (n8n-8677)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.safe_http import create_safe_async_client
from app.core.ssrf import validate_external_url_sync
from app.core.tenancy import TenantContext
from app.modules.ai_engine.gateway import execute_text_with_failover
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.automation.schemas import Graph, ProcessImprovementPresetRequest
from app.modules.automation.sop_models import (
    SopBaserowConnection,
    SopImprovementSuggestion,
    SopProcedure,
    SopProcedureStep,
    SopTaskFeedback,
)
from app.modules.business.services import authorize_business_access
from app.modules.integrations.vault import TokenVaultService


def _baserow_aad(organization_id: uuid.UUID, business_id: uuid.UUID) -> bytes:
    return f"sop_baserow:{organization_id}:{business_id}".encode("utf-8")


def _mask_token(token: str) -> str:
    clean = token.strip()
    if len(clean) <= 8:
        return "****"
    return f"{clean[:4]}...{clean[-4:]}"


class BaserowClient:
    """SSRF-safe REST client for external Baserow table synchronization."""

    def __init__(self, base_url: str, api_token: str) -> None:
        self.base_url = validate_external_url_sync(base_url.rstrip("/"), require_https=True).rstrip(
            "/"
        )
        self._headers = {
            "Authorization": f"Token {api_token}",
            "Content-Type": "application/json",
        }

    async def list_rows(self, table_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        url = f"{self.base_url}/api/database/rows/table/{table_id}/?user_field_names=true&size={limit}"
        async with create_safe_async_client(timeout=15.0, require_https=True) as client:
            resp = await client.get(url, headers=self._headers)
            resp.raise_for_status()
            payload = resp.json()
            return list(payload.get("results") or [])

    async def create_row(self, table_id: str, data: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/api/database/rows/table/{table_id}/?user_field_names=true"
        async with create_safe_async_client(timeout=15.0, require_https=True) as client:
            resp = await client.post(url, headers=self._headers, json=data)
            resp.raise_for_status()
            return dict(resp.json())

    async def update_row(self, table_id: str, row_id: str, data: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/api/database/rows/table/{table_id}/{row_id}/?user_field_names=true"
        async with create_safe_async_client(timeout=15.0, require_https=True) as client:
            resp = await client.patch(url, headers=self._headers, json=data)
            resp.raise_for_status()
            return dict(resp.json())


async def upsert_baserow_connection(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    business_id: uuid.UUID,
    base_url: str,
    api_token: str,
    procedures_table_id: str | None = None,
    steps_table_id: str | None = None,
    tasks_table_id: str | None = None,
    suggestions_table_id: str | None = None,
    is_enabled: bool = True,
) -> dict[str, Any]:
    await authorize_business_access(db, ctx, business_id, "automation:manage")
    safe_url = validate_external_url_sync(base_url.strip(), require_https=True).rstrip("/")
    vault = TokenVaultService()
    enc_token, _ = vault.encrypt_secret(
        api_token.strip(), aad=_baserow_aad(ctx.organization.id, business_id)
    )
    hint = _mask_token(api_token)
    existing = (
        await db.execute(
            select(SopBaserowConnection).where(
                SopBaserowConnection.organization_id == ctx.organization.id,
                SopBaserowConnection.business_id == business_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        row = SopBaserowConnection(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            business_id=business_id,
            base_url=safe_url,
            api_token_encrypted=enc_token,
            api_token_hint=hint,
            procedures_table_id=procedures_table_id,
            steps_table_id=steps_table_id,
            tasks_table_id=tasks_table_id,
            suggestions_table_id=suggestions_table_id,
            is_enabled=is_enabled,
        )
        db.add(row)
        await db.flush()
        existing = row
    else:
        existing.base_url = safe_url
        existing.api_token_encrypted = enc_token
        existing.api_token_hint = hint
        existing.procedures_table_id = procedures_table_id
        existing.steps_table_id = steps_table_id
        existing.tasks_table_id = tasks_table_id
        existing.suggestions_table_id = suggestions_table_id
        existing.is_enabled = is_enabled
        await db.flush()
    return _serialize_baserow(existing)


async def get_baserow_connection_status(
    db: AsyncSession, ctx: TenantContext, business_id: uuid.UUID
) -> dict[str, Any] | None:
    await authorize_business_access(db, ctx, business_id, "automation:view")
    row = (
        await db.execute(
            select(SopBaserowConnection).where(
                SopBaserowConnection.organization_id == ctx.organization.id,
                SopBaserowConnection.business_id == business_id,
            )
        )
    ).scalar_one_or_none()
    return _serialize_baserow(row) if row else None


def _serialize_baserow(row: SopBaserowConnection) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "business_id": str(row.business_id),
        "base_url": row.base_url,
        "api_token_hint": row.api_token_hint,
        "procedures_table_id": row.procedures_table_id,
        "steps_table_id": row.steps_table_id,
        "tasks_table_id": row.tasks_table_id,
        "suggestions_table_id": row.suggestions_table_id,
        "is_enabled": row.is_enabled,
        "last_synced_at": row.last_synced_at.isoformat() if row.last_synced_at else None,
    }


async def _get_baserow_client(
    db: AsyncSession, organization_id: uuid.UUID, business_id: uuid.UUID
) -> tuple[BaserowClient, SopBaserowConnection] | None:
    settings = get_settings()
    if getattr(settings, "ENVIRONMENT", "dev").lower() in {"test", "sandbox"}:
        return None
    conn = (
        await db.execute(
            select(SopBaserowConnection).where(
                SopBaserowConnection.organization_id == organization_id,
                SopBaserowConnection.business_id == business_id,
                SopBaserowConnection.is_enabled.is_(True),
            )
        )
    ).scalar_one_or_none()
    if conn is None or not conn.api_token_encrypted:
        return None
    token, _ = TokenVaultService().decrypt_secret(
        conn.api_token_encrypted, aad=_baserow_aad(organization_id, business_id)
    )
    return BaserowClient(conn.base_url, token), conn


async def create_procedure(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    business_id: uuid.UUID,
    name: str,
    description: str = "",
    category: str = "Operations",
    steps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    await authorize_business_access(db, ctx, business_id, "automation:manage")
    proc = SopProcedure(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        business_id=business_id,
        name=name.strip(),
        description=description.strip(),
        category=category.strip() or "Operations",
        status="ACTIVE",
    )
    db.add(proc)
    await db.flush()
    created_steps: list[SopProcedureStep] = []
    for idx, step in enumerate(steps or [], start=1):
        s = SopProcedureStep(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            procedure_id=proc.id,
            step_order=int(step.get("step_order") or idx),
            title=str(step["title"]).strip(),
            description=str(step.get("description") or "").strip(),
        )
        db.add(s)
        created_steps.append(s)
    await db.flush()
    return _serialize_procedure(proc, created_steps)


async def list_procedures(
    db: AsyncSession, ctx: TenantContext, business_id: uuid.UUID
) -> list[dict[str, Any]]:
    await authorize_business_access(db, ctx, business_id, "automation:view")
    procs = list(
        (
            await db.execute(
                select(SopProcedure)
                .where(
                    SopProcedure.organization_id == ctx.organization.id,
                    SopProcedure.business_id == business_id,
                )
                .order_by(SopProcedure.created_at.desc())
            )
        ).scalars()
    )
    if not procs:
        return []
    proc_ids = [p.id for p in procs]
    steps = list(
        (
            await db.execute(
                select(SopProcedureStep)
                .where(
                    SopProcedureStep.organization_id == ctx.organization.id,
                    SopProcedureStep.procedure_id.in_(proc_ids),
                )
                .order_by(SopProcedureStep.step_order.asc())
            )
        ).scalars()
    )
    steps_by_proc: dict[uuid.UUID, list[SopProcedureStep]] = {}
    for s in steps:
        steps_by_proc.setdefault(s.procedure_id, []).append(s)
    return [_serialize_procedure(p, steps_by_proc.get(p.id, [])) for p in procs]


def _serialize_procedure(proc: SopProcedure, steps: list[SopProcedureStep]) -> dict[str, Any]:
    return {
        "id": str(proc.id),
        "business_id": str(proc.business_id),
        "name": proc.name,
        "description": proc.description,
        "category": proc.category,
        "status": proc.status,
        "created_at": proc.created_at.isoformat() if proc.created_at else None,
        "steps": [
            {
                "id": str(s.id),
                "procedure_id": str(s.procedure_id),
                "step_order": s.step_order,
                "title": s.title,
                "description": s.description,
            }
            for s in steps
        ],
    }


async def submit_feedback(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    business_id: uuid.UUID,
    procedure_id: uuid.UUID,
    step_id: uuid.UUID | None,
    feedback_text: str,
    employee_name: str | None = None,
) -> dict[str, Any]:
    await authorize_business_access(db, ctx, business_id, "automation:execute")
    proc = (
        await db.execute(
            select(SopProcedure).where(
                SopProcedure.organization_id == ctx.organization.id,
                SopProcedure.business_id == business_id,
                SopProcedure.id == procedure_id,
            )
        )
    ).scalar_one_or_none()
    if proc is None:
        raise ResourceNotFoundException("SopProcedure", "SOP procedure not found.")
    if step_id is not None:
        step = (
            await db.execute(
                select(SopProcedureStep).where(
                    SopProcedureStep.organization_id == ctx.organization.id,
                    SopProcedureStep.procedure_id == procedure_id,
                    SopProcedureStep.id == step_id,
                )
            )
        ).scalar_one_or_none()
        if step is None:
            raise ResourceNotFoundException("SopProcedureStep", "SOP procedure step not found.")
    fb = SopTaskFeedback(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        business_id=business_id,
        procedure_id=procedure_id,
        step_id=step_id,
        submitted_by_user_id=ctx.user.id,
        employee_name=(employee_name or ctx.user.email or "Team Member")[:120],
        feedback_text=feedback_text.strip(),
        processed=False,
    )
    db.add(fb)
    await db.flush()
    return _serialize_feedback(fb)


async def list_feedback(
    db: AsyncSession,
    ctx: TenantContext,
    business_id: uuid.UUID,
    *,
    processed: bool | None = None,
) -> list[dict[str, Any]]:
    await authorize_business_access(db, ctx, business_id, "automation:view")
    stmt = (
        select(SopTaskFeedback)
        .where(
            SopTaskFeedback.organization_id == ctx.organization.id,
            SopTaskFeedback.business_id == business_id,
        )
        .order_by(SopTaskFeedback.created_at.desc())
    )
    if processed is not None:
        stmt = stmt.where(SopTaskFeedback.processed.is_(processed))
    rows = list((await db.execute(stmt)).scalars())
    return [_serialize_feedback(r) for r in rows]


def _serialize_feedback(row: SopTaskFeedback) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "business_id": str(row.business_id),
        "procedure_id": str(row.procedure_id),
        "step_id": str(row.step_id) if row.step_id else None,
        "employee_name": row.employee_name,
        "feedback_text": row.feedback_text,
        "processed": row.processed,
        "processed_at": row.processed_at.isoformat() if row.processed_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


async def list_suggestions(
    db: AsyncSession,
    ctx: TenantContext,
    business_id: uuid.UUID,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    await authorize_business_access(db, ctx, business_id, "automation:view")
    stmt = (
        select(SopImprovementSuggestion)
        .where(
            SopImprovementSuggestion.organization_id == ctx.organization.id,
            SopImprovementSuggestion.business_id == business_id,
        )
        .order_by(SopImprovementSuggestion.created_at.desc())
    )
    if status:
        stmt = stmt.where(SopImprovementSuggestion.status == status)
    rows = list((await db.execute(stmt)).scalars())
    return [_serialize_suggestion(r) for r in rows]


def _serialize_suggestion(row: SopImprovementSuggestion) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "business_id": str(row.business_id),
        "procedure_id": str(row.procedure_id),
        "target_step_id": str(row.target_step_id) if row.target_step_id else None,
        "feedback_id": str(row.feedback_id) if row.feedback_id else None,
        "action_type": row.action_type,
        "proposed_title": row.proposed_title,
        "proposed_description": row.proposed_description,
        "rationale": row.rationale,
        "status": row.status,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
        "applied_at": row.applied_at.isoformat() if row.applied_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


async def review_suggestion(
    db: AsyncSession,
    ctx: TenantContext,
    *,
    suggestion_id: uuid.UUID,
    decision: str,
    apply_immediately: bool = False,
) -> dict[str, Any]:
    row = (
        await db.execute(
            select(SopImprovementSuggestion).where(
                SopImprovementSuggestion.organization_id == ctx.organization.id,
                SopImprovementSuggestion.id == suggestion_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException(
            "SopImprovementSuggestion", "Improvement suggestion not found."
        )
    await authorize_business_access(db, ctx, row.business_id, "automation:manage")
    if decision not in {"APPROVED", "REJECTED"}:
        raise ValidationException("Decision must be APPROVED or REJECTED.")
    now = datetime.now(timezone.utc)
    row.status = decision
    row.reviewed_by_user_id = ctx.user.id
    row.reviewed_at = now
    if decision == "APPROVED" and apply_immediately:
        await _apply_single_suggestion(db, ctx.organization.id, row, now)
    elif decision == "REJECTED" and row.feedback_id:
        fb = await db.get(SopTaskFeedback, row.feedback_id)
        if fb and fb.organization_id == ctx.organization.id and not fb.processed:
            fb.processed = True
            fb.processed_at = now
    await db.flush()
    return _serialize_suggestion(row)


async def _apply_single_suggestion(
    db: AsyncSession,
    organization_id: uuid.UUID,
    suggestion: SopImprovementSuggestion,
    now: datetime,
) -> None:
    if suggestion.status == "APPLIED":
        return
    if suggestion.action_type in {"UPDATE", "MERGE"} and suggestion.target_step_id:
        step = await db.get(SopProcedureStep, suggestion.target_step_id)
        if step and step.organization_id == organization_id:
            step.title = suggestion.proposed_title[:200]
            step.description = suggestion.proposed_description
    elif suggestion.action_type == "SPLIT" and suggestion.target_step_id:
        step = await db.get(SopProcedureStep, suggestion.target_step_id)
        if step and step.organization_id == organization_id:
            new_step = SopProcedureStep(
                organization_id=organization_id,
                tenant_id=organization_id,
                procedure_id=suggestion.procedure_id,
                step_order=step.step_order + 1,
                title=suggestion.proposed_title[:200],
                description=suggestion.proposed_description,
            )
            db.add(new_step)
    else:
        max_order = (
            await db.execute(
                select(func.coalesce(func.max(SopProcedureStep.step_order), 0)).where(
                    SopProcedureStep.organization_id == organization_id,
                    SopProcedureStep.procedure_id == suggestion.procedure_id,
                )
            )
        ).scalar_one()
        db.add(
            SopProcedureStep(
                organization_id=organization_id,
                tenant_id=organization_id,
                procedure_id=suggestion.procedure_id,
                step_order=int(max_order) + 1,
                title=suggestion.proposed_title[:200],
                description=suggestion.proposed_description,
            )
        )
    if suggestion.feedback_id:
        fb = await db.get(SopTaskFeedback, suggestion.feedback_id)
        if fb and fb.organization_id == organization_id:
            fb.processed = True
            fb.processed_at = now
    suggestion.status = "APPLIED"
    suggestion.applied_at = now


async def fetch_unprocessed_feedback(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    business_id: uuid.UUID,
    include_baserow: bool = True,
) -> dict[str, Any]:
    """Pull unprocessed employee feedback from internal SOP tables (and optional Baserow)."""
    await authorize_business_access(db, ctx, business_id, "automation:execute")
    baserow_pulled = 0
    if include_baserow:
        client_tuple = await _get_baserow_client(db, ctx.organization.id, business_id)
        if client_tuple is not None:
            client, conn = client_tuple
            if conn.tasks_table_id:
                rows = await client.list_rows(conn.tasks_table_id, limit=50)
                first_proc = (
                    await db.execute(
                        select(SopProcedure)
                        .where(
                            SopProcedure.organization_id == ctx.organization.id,
                            SopProcedure.business_id == business_id,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if first_proc is not None:
                    for item in rows:
                        fb_text = str(
                            item.get("Employee Feedback") or item.get("feedback") or ""
                        ).strip()
                        if not fb_text or bool(item.get("processed")):
                            continue
                        ext_id = str(item.get("id") or "")
                        exists = (
                            await db.execute(
                                select(SopTaskFeedback.id).where(
                                    SopTaskFeedback.organization_id == ctx.organization.id,
                                    SopTaskFeedback.external_baserow_row_id == ext_id,
                                )
                            )
                        ).scalar_one_or_none()
                        if exists is None:
                            db.add(
                                SopTaskFeedback(
                                    organization_id=ctx.organization.id,
                                    tenant_id=ctx.organization.id,
                                    business_id=business_id,
                                    procedure_id=first_proc.id,
                                    employee_name=str(item.get("Employee") or "Baserow User")[:120],
                                    feedback_text=fb_text,
                                    processed=False,
                                    external_baserow_row_id=ext_id or None,
                                )
                            )
                            baserow_pulled += 1
                    conn.last_synced_at = datetime.now(timezone.utc)
                    await db.flush()

    feedback_rows = list(
        (
            await db.execute(
                select(SopTaskFeedback)
                .where(
                    SopTaskFeedback.organization_id == ctx.organization.id,
                    SopTaskFeedback.business_id == business_id,
                    SopTaskFeedback.processed.is_(False),
                )
                .order_by(SopTaskFeedback.created_at.asc())
                .limit(25)
            )
        ).scalars()
    )
    items: list[dict[str, Any]] = []
    for fb in feedback_rows:
        proc = await db.get(SopProcedure, fb.procedure_id)
        step = await db.get(SopProcedureStep, fb.step_id) if fb.step_id else None
        items.append(
            {
                "feedback_id": str(fb.id),
                "procedure_id": str(fb.procedure_id),
                "procedure_name": proc.name if proc else "Unknown SOP",
                "step_id": str(fb.step_id) if fb.step_id else None,
                "step_title": step.title if step else None,
                "step_description": step.description if step else None,
                "employee_name": fb.employee_name,
                "feedback_text": fb.feedback_text,
            }
        )
    return {
        "count": len(items),
        "baserow_pulled": baserow_pulled,
        "feedback_items": items,
    }


async def analyze_process_feedback(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    business_id: uuid.UUID,
    feedback_items: list[dict[str, Any]] | None = None,
    provider_key: str = "openai",
    model_key: str = "gpt-4o",
) -> dict[str, Any]:
    """Analyze unprocessed employee feedback with AI and stage SOP improvement suggestions."""
    await authorize_business_access(db, ctx, business_id, "automation:execute")
    if not feedback_items:
        fetched = await fetch_unprocessed_feedback(
            db, ctx=ctx, business_id=business_id, include_baserow=False
        )
        feedback_items = list(fetched.get("feedback_items") or [])
    if not feedback_items:
        return {
            "suggestions_created": 0,
            "suggestion_ids": [],
            "summary": "No unprocessed feedback.",
        }

    prompt = (
        "Analyze the following employee feedback on Standard Operating Procedures (SOPs) and "
        "return JSON with key 'suggestions' (an array of objects, one per feedback item). "
        "Each object must have: feedback_id, action_type ('UPDATE'|'SPLIT'|'MERGE'|'APPEND'), "
        "proposed_title, proposed_description, rationale.\n\n"
        f"Feedback items:\n{json.dumps(feedback_items, ensure_ascii=True)[:6000]}"
    )
    ai_res, _trail = await execute_text_with_failover(
        db,
        organization_id=ctx.organization.id,
        preferred_provider_key=provider_key or "openai",
        request=AiGenerationRequest(
            model_key=model_key or "gpt-4o",
            system_instructions=(
                "You are an Operations Process Improvement AI Agent. Produce concise, actionable "
                "SOP improvements grounded strictly in employee feedback."
            ),
            user_prompt=prompt,
            temperature=0.2,
            max_output_tokens=1500,
            response_format="JSON",
        ),
    )
    parsed_list: list[dict[str, Any]] = []
    if isinstance(ai_res.structured_json, dict) and isinstance(
        ai_res.structured_json.get("suggestions"), list
    ):
        parsed_list = list(ai_res.structured_json["suggestions"])

    by_fb_id = {str(item["feedback_id"]): item for item in feedback_items}
    parsed_by_fb = {str(s.get("feedback_id") or ""): s for s in parsed_list if isinstance(s, dict)}

    created_ids: list[str] = []
    for fb_id_str, fb_item in by_fb_id.items():
        ai_item = parsed_by_fb.get(fb_id_str, {})
        action_type = str(ai_item.get("action_type") or "UPDATE").upper()
        if action_type not in {"UPDATE", "SPLIT", "MERGE", "APPEND"}:
            action_type = "UPDATE"
        proposed_title = str(
            ai_item.get("proposed_title")
            or f"Refine: {fb_item.get('step_title') or fb_item.get('procedure_name')}"
        )[:200]
        proposed_desc = str(
            ai_item.get("proposed_description")
            or f"Updated based on feedback from {fb_item.get('employee_name')}: {fb_item.get('feedback_text')}"
        )
        rationale = str(
            ai_item.get("rationale")
            or "Addresses operational friction reported during task execution."
        )
        suggestion = SopImprovementSuggestion(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            business_id=business_id,
            procedure_id=uuid.UUID(str(fb_item["procedure_id"])),
            target_step_id=uuid.UUID(str(fb_item["step_id"])) if fb_item.get("step_id") else None,
            feedback_id=uuid.UUID(fb_id_str),
            action_type=action_type,
            proposed_title=proposed_title,
            proposed_description=proposed_desc,
            rationale=rationale,
            status="PENDING",
        )
        db.add(suggestion)
        await db.flush()
        created_ids.append(str(suggestion.id))

    return {
        "suggestions_created": len(created_ids),
        "suggestion_ids": created_ids,
        "summary": f"Generated {len(created_ids)} SOP improvement suggestion(s) pending review.",
    }


async def apply_sop_improvements(
    db: AsyncSession,
    *,
    ctx: TenantContext,
    business_id: uuid.UUID,
    suggestion_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Apply approved/staged SOP improvement suggestions and mark source feedback processed."""
    await authorize_business_access(db, ctx, business_id, "automation:manage")
    stmt = select(SopImprovementSuggestion).where(
        SopImprovementSuggestion.organization_id == ctx.organization.id,
        SopImprovementSuggestion.business_id == business_id,
        SopImprovementSuggestion.status.in_(["APPROVED", "PENDING"]),
    )
    if suggestion_ids:
        uuids = [uuid.UUID(str(sid)) for sid in suggestion_ids]
        stmt = stmt.where(SopImprovementSuggestion.id.in_(uuids))
    rows = list((await db.execute(stmt)).scalars())
    now = datetime.now(timezone.utc)
    applied_count = 0
    for row in rows:
        await _apply_single_suggestion(db, ctx.organization.id, row, now)
        applied_count += 1
    await db.flush()
    return {
        "applied_count": applied_count,
        "summary": f"Applied {applied_count} SOP improvement(s) and marked feedback processed.",
    }


def build_process_improvement_graph(dto: ProcessImprovementPresetRequest) -> Graph:
    """Build a 7-node n8n-8677-compatible Process Improvement workflow graph."""
    trigger_config: dict[str, Any] = {}
    if dto.cadence in ("daily", "weekly"):
        tz = ZoneInfo(dto.timezone)
        now_local = datetime.now(tz)
        candidate = now_local.replace(hour=dto.hour, minute=dto.minute, second=0, microsecond=0)
        if candidate <= now_local:
            candidate += timedelta(days=1)
        trigger_config["scheduled_at"] = candidate.isoformat()

    nodes: list[dict[str, Any]] = [
        {
            "id": "trigger",
            "type": "TRIGGER",
            "label": "SOP Feedback Schedule Trigger",
            "config": trigger_config,
            "next": "fetch",
        },
        {
            "id": "fetch",
            "type": "ACTION",
            "label": "Fetch Unprocessed Employee Feedback",
            "config": {
                "action": "fetch_unprocessed_feedback",
                "payload": {
                    "business_id": str(dto.business_id),
                    "include_baserow": dto.include_baserow,
                },
            },
            "next": "analyze",
        },
        {
            "id": "analyze",
            "type": "ACTION",
            "label": "Analyze Feedback with AI Agent",
            "config": {
                "action": "analyze_process_feedback",
                "payload": {
                    "business_id": str(dto.business_id),
                    "feedback_items": "$steps.fetch.feedback_items",
                    "provider_key": dto.provider_key,
                    "model_key": dto.model_key,
                },
            },
            "next": "review",
        },
        {
            "id": "review",
            "type": "APPROVAL",
            "label": "Manager Review & Approve SOP Changes",
            "config": {},
            "next": "apply",
        },
        {
            "id": "apply",
            "type": "ACTION",
            "label": "Apply SOP Improvements & Mark Processed",
            "config": {
                "action": "apply_sop_improvements",
                "payload": {
                    "business_id": str(dto.business_id),
                    "suggestion_ids": "$steps.analyze.suggestion_ids",
                },
            },
            "next": "notify",
        },
        {
            "id": "notify",
            "type": "ACTION",
            "label": "Send Process Improvement Notification",
            "config": {
                "action": "notification",
                "payload": {
                    "title": "SOP Process Improvement Applied",
                    "message": "$steps.apply.summary",
                },
            },
            "next": "done",
        },
        {
            "id": "done",
            "type": "COMPLETE",
            "label": "Complete",
            "config": {},
        },
    ]
    trigger_type = "schedule" if dto.cadence in ("daily", "weekly") else "manual"
    return Graph.model_validate({"trigger": trigger_type, "nodes": nodes})
