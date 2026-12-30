"""FastAPI Router for Pluggable WebRTC Softphone, Call Logs, Live Status & DID Routing."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission
from app.core.database import get_db_session
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import TenantContext, get_current_tenant_context, require_permission
from app.modules.telephony.adapters import resolve_telephony_adapter
from app.modules.telephony.models import AgentPresenceState, DIDRouteConfig, TelephonyCallLog

router = APIRouter(prefix="/telephony", tags=["Pluggable Telephony & Softphone"])


def mask_phone(num: str) -> str:
    digits = "".join(c for c in num if c.isdigit())
    if len(digits) <= 4:
        return "XXXX"
    return f"{'X' * (len(digits) - 4)}{digits[-4:]}"


class CallInitiateDTO(BaseModel):
    to_number: str = Field(min_length=4, max_length=40)
    caller_name: str | None = None
    dial_mode: Literal["MANUAL", "PROGRESSIVE", "PREDICTIVE", "OBD"] = "MANUAL"
    did_number: str | None = None
    lead_id: uuid.UUID | None = None
    provider_code: str = "sandbox"


class CallDispositionDTO(BaseModel):
    disposition: str = Field(min_length=2, max_length=80)
    sub_disposition: str | None = Field(default=None, max_length=80)
    notes: str | None = None
    duration_sec: int = Field(default=30, ge=0)
    follow_up_at: datetime | None = None


class CallTransferDTO(BaseModel):
    mode: Literal["CONFERENCE", "ATTENDED", "BLIND"]
    target: str = Field(min_length=2, max_length=80)


class PresenceUpdateDTO(BaseModel):
    status: Literal["ONLINE", "PAUSE", "BREAK", "OFFLINE", "ACW"]
    reason: str | None = Field(default=None, max_length=120)
    vpn_active: bool = True
    auto_answer: bool = False


class DIDRouteUpsertDTO(BaseModel):
    country_code: str = "+91"
    did_number: str = Field(min_length=4, max_length=40)
    route_type: Literal["USER_GROUP", "IVR", "VOICEMAIL", "MISSED_CALL", "WEBHOOK", "AI_BOT"] = (
        "USER_GROUP"
    )
    target_ref: str | None = None
    sticky_mode: Literal["LOOSELY_BIND", "STRICTLY_BIND", "FULLY_BIND"] = "LOOSELY_BIND"
    ring_strategy: Literal["PARALLEL", "SEQUENCE", "ROUND_ROBIN"] = "ROUND_ROBIN"


@router.post("/calls/initiate")
async def initiate_call(
    payload: CallInitiateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    adapter = resolve_telephony_adapter(payload.provider_code)
    result = await adapter.initiate_call(
        to_number=payload.to_number,
        from_did=payload.did_number,
        dial_mode=payload.dial_mode,
        metadata={"tenant_id": str(ctx.organization.id)},
    )
    row = TelephonyCallLog(
        tenant_id=ctx.organization.id,
        agent_user_id=ctx.user.id,
        provider_code=adapter.provider_code,
        direction="OUTBOUND",
        dial_mode=payload.dial_mode,
        did_number=payload.did_number or result.get("from_did"),
        caller_number=payload.to_number,
        caller_name=payload.caller_name,
        status="IN_PROGRESS",
        lead_id=payload.lead_id,
    )
    db.add(row)
    await db.flush()
    return StandardResponseEnvelope(
        success=True,
        data={
            "id": str(row.id),
            "masked_number": mask_phone(row.caller_number),
            "status": row.status,
            "provider": row.provider_code,
        },
    )


@router.post("/calls/{call_id}/dispose")
async def dispose_call(
    call_id: uuid.UUID,
    payload: CallDispositionDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = (
        await db.execute(
            select(TelephonyCallLog).where(
                TelephonyCallLog.id == call_id,
                TelephonyCallLog.tenant_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("Telephony call log not found.")
    row.status = "COMPLETED"
    row.disposition = payload.disposition
    row.sub_disposition = payload.sub_disposition
    row.notes = payload.notes
    row.duration_sec = payload.duration_sec
    row.talktime_sec = payload.duration_sec
    row.follow_up_at = payload.follow_up_at
    row.sentiment_label = "POSITIVE" if "interested" in payload.disposition.lower() else "NEUTRAL"
    row.sentiment_score = 82 if row.sentiment_label == "POSITIVE" else 55
    await db.flush()
    return StandardResponseEnvelope(
        success=True,
        data={"id": str(row.id), "disposition": row.disposition, "sentiment": row.sentiment_label},
    )


@router.post("/calls/{call_id}/transfer")
async def transfer_call(
    call_id: uuid.UUID,
    payload: CallTransferDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    adapter = resolve_telephony_adapter("sandbox")
    res = await adapter.transfer_call(call_id=call_id, mode=payload.mode, target=payload.target)
    return StandardResponseEnvelope(success=True, data=res)


@router.get("/calls")
async def list_call_logs(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(TelephonyCallLog)
                .where(TelephonyCallLog.tenant_id == ctx.organization.id)
                .order_by(desc(TelephonyCallLog.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        success=True,
        data=[
            {
                "id": str(r.id),
                "direction": r.direction,
                "dial_mode": r.dial_mode,
                "did_number": r.did_number,
                "masked_number": mask_phone(r.caller_number),
                "caller_name": r.caller_name,
                "status": r.status,
                "duration_sec": r.duration_sec,
                "disposition": r.disposition,
                "sentiment_label": r.sentiment_label,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    )


@router.put("/presence")
async def update_agent_presence(
    payload: PresenceUpdateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = AgentPresenceState(
        tenant_id=ctx.organization.id,
        user_id=ctx.user.id,
        status=payload.status,
        reason=payload.reason,
        vpn_active=payload.vpn_active,
        auto_answer=payload.auto_answer,
        acw_active=payload.status == "ACW",
    )
    db.add(row)
    await db.flush()
    return StandardResponseEnvelope(
        success=True, data={"user_id": str(ctx.user.id), "status": row.status, "reason": row.reason}
    )


@router.get("/live-status")
async def get_live_status(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(AgentPresenceState)
                .where(AgentPresenceState.tenant_id == ctx.organization.id)
                .order_by(desc(AgentPresenceState.created_at))
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        success=True,
        data=[
            {
                "id": str(r.id),
                "user_id": str(r.user_id),
                "status": r.status,
                "reason": r.reason,
                "vpn_active": r.vpn_active,
                "auto_answer": r.auto_answer,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ],
    )


@router.get("/did-routes")
async def list_did_routes(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        (
            await db.execute(
                select(DIDRouteConfig).where(DIDRouteConfig.tenant_id == ctx.organization.id)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        success=True,
        data=[
            {
                "id": str(r.id),
                "country_code": r.country_code,
                "did_number": r.did_number,
                "route_type": r.route_type,
                "target_ref": r.target_ref,
                "sticky_mode": r.sticky_mode,
                "ring_strategy": r.ring_strategy,
            }
            for r in rows
        ],
    )


@router.post("/did-routes")
async def create_did_route(
    payload: DIDRouteUpsertDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = DIDRouteConfig(
        tenant_id=ctx.organization.id,
        country_code=payload.country_code,
        did_number=payload.did_number,
        route_type=payload.route_type,
        target_ref=payload.target_ref,
        sticky_mode=payload.sticky_mode,
        ring_strategy=payload.ring_strategy,
    )
    db.add(row)
    await db.flush()
    return StandardResponseEnvelope(
        success=True, data={"id": str(row.id), "did_number": row.did_number}
    )
