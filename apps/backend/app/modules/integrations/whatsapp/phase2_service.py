"""Domain services for WhatsApp Phase 2: 24/7 RAG AI Agent, Drip Sequences, and Lead Radar."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import (
    BasePlatformException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.tenancy import TenantContext
from app.modules.ai_engine import rag_marketplace
from app.modules.integrations.whatsapp.models import (
    WhatsAppContact,
    WhatsAppConversation,
    WhatsAppConversationStatus,
    WhatsAppDripEnrollment,
    WhatsAppDripSequence,
    WhatsAppMessage,
    WhatsAppMessageDirection,
    WhatsAppOptInStatus,
    WhatsAppPhoneNumber,
    WhatsAppTemplate,
    WhatsAppTemplateStatus,
)
from app.modules.integrations.whatsapp.phase2_schemas import (
    WhatsAppDripEnrollRequestDTO,
    WhatsAppDripExecuteSummaryDTO,
    WhatsAppDripSequenceCreateDTO,
    WhatsAppLeadRadarItemDTO,
    WhatsAppLeadRadarNudgeRequestDTO,
    WhatsAppLeadRadarResponseDTO,
    WhatsAppPhoneAiConfigDTO,
    WhatsAppPhoneAiConfigUpdateDTO,
    WhatsAppPhoneAiTestRequestDTO,
    WhatsAppPhoneAiTestResponseDTO,
)
from app.modules.integrations.whatsapp.schemas import WhatsAppSendMessageRequestDTO
from app.modules.integrations.whatsapp.validators import is_customer_service_window_open


def evaluate_ai_handoff(
    customer_message: str,
    *,
    handoff_keywords: list[str],
    top_confidence: float,
    confidence_threshold: float,
) -> tuple[bool, str | None]:
    """Determines whether an AI auto-reply should hand off to a human operator."""
    lower = (customer_message or "").lower()
    for kw in handoff_keywords:
        clean_kw = kw.strip().lower()
        if clean_kw and clean_kw in lower:
            return True, f"HANDOFF_KEYWORD_MATCH:{clean_kw}"
    if top_confidence < confidence_threshold:
        return True, f"LOW_CONFIDENCE:{round(top_confidence, 3)}<{round(confidence_threshold, 3)}"
    return False, None


def classify_lead_radar_urgency(idle_hours: float) -> str:
    if idle_hours >= 72:
        return "COLD"
    if idle_hours >= 36:
        return "COOLING"
    return "WARM"


async def get_phone_ai_config(
    db: AsyncSession,
    *,
    phone_db_id: uuid.UUID,
    tenant_context: TenantContext,
) -> WhatsAppPhoneAiConfigDTO:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == phone_db_id,
                WhatsAppPhoneNumber.organization_id == tenant_context.organization.id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(phone_db_id))
    return WhatsAppPhoneAiConfigDTO(
        phone_db_id=phone.id,
        display_phone_number=phone.display_phone_number,
        ai_auto_reply_enabled=bool(phone.ai_auto_reply_enabled),
        ai_mode=phone.ai_mode,
        ai_knowledge_base_id=phone.ai_knowledge_base_id,
        ai_confidence_threshold=float(phone.ai_confidence_threshold),
        ai_handoff_keywords_json=list(phone.ai_handoff_keywords_json or []),
    )


async def update_phone_ai_config(
    db: AsyncSession,
    *,
    phone_db_id: uuid.UUID,
    dto: WhatsAppPhoneAiConfigUpdateDTO,
    tenant_context: TenantContext,
) -> WhatsAppPhoneAiConfigDTO:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == phone_db_id,
                WhatsAppPhoneNumber.organization_id == tenant_context.organization.id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(phone_db_id))
    phone.ai_auto_reply_enabled = dto.ai_auto_reply_enabled
    phone.ai_mode = dto.ai_mode
    phone.ai_knowledge_base_id = dto.ai_knowledge_base_id
    phone.ai_confidence_threshold = dto.ai_confidence_threshold
    phone.ai_handoff_keywords_json = [
        k.strip().lower() for k in dto.ai_handoff_keywords if k.strip()
    ]
    await db.commit()
    await db.refresh(phone)
    return WhatsAppPhoneAiConfigDTO(
        phone_db_id=phone.id,
        display_phone_number=phone.display_phone_number,
        ai_auto_reply_enabled=bool(phone.ai_auto_reply_enabled),
        ai_mode=phone.ai_mode,
        ai_knowledge_base_id=phone.ai_knowledge_base_id,
        ai_confidence_threshold=float(phone.ai_confidence_threshold),
        ai_handoff_keywords_json=list(phone.ai_handoff_keywords_json or []),
    )


async def test_phone_ai_reply(
    db: AsyncSession,
    *,
    phone_db_id: uuid.UUID,
    dto: WhatsAppPhoneAiTestRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppPhoneAiTestResponseDTO:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == phone_db_id,
                WhatsAppPhoneNumber.organization_id == tenant_context.organization.id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(phone_db_id))

    citations: list[dict[str, Any]] = []
    confidence = 0.0
    suggested = "Thanks for reaching out! A team member will assist you shortly."
    if phone.ai_knowledge_base_id is not None:
        rag_res = await rag_marketplace.query_knowledge_base(
            db,
            tenant_context,
            kb_id=phone.ai_knowledge_base_id,
            query=dto.customer_message,
            top_k=3,
        )
        citations = list(rag_res.get("matches") or [])
        if citations:
            confidence = float(citations[0].get("score") or 0.0)
            suggested = str(rag_res.get("answer") or suggested)

    handoff, reason = evaluate_ai_handoff(
        dto.customer_message,
        handoff_keywords=list(phone.ai_handoff_keywords_json or []),
        top_confidence=confidence,
        confidence_threshold=float(phone.ai_confidence_threshold),
    )
    auto_send = bool(phone.ai_auto_reply_enabled and phone.ai_mode == "AUTONOMOUS" and not handoff)
    return WhatsAppPhoneAiTestResponseDTO(
        phone_db_id=phone.id,
        ai_mode=phone.ai_mode,
        confidence_score=round(confidence, 4),
        handoff_required=handoff,
        handoff_reason=reason,
        auto_send_allowed=auto_send,
        suggested_reply=suggested,
        citations=citations,
    )


async def create_drip_sequence(
    db: AsyncSession,
    *,
    dto: WhatsAppDripSequenceCreateDTO,
    tenant_context: TenantContext,
) -> WhatsAppDripSequence:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == dto.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(dto.whatsapp_phone_db_id))

    for step in dto.steps:
        tpl = (
            await db.execute(
                select(WhatsAppTemplate).where(
                    WhatsAppTemplate.id == step.template_db_id,
                    WhatsAppTemplate.organization_id == org_id,
                    WhatsAppTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if tpl is None:
            raise ResourceNotFoundException("WhatsAppTemplate", str(step.template_db_id))
        if tpl.status != WhatsAppTemplateStatus.APPROVED.value:
            raise ValidationException(
                f"Drip step {step.step_order} template '{tpl.name}' must be APPROVED."
            )

    ordered_steps = sorted(dto.steps, key=lambda s: s.step_order)
    seq = WhatsAppDripSequence(
        id=uuid.uuid4(),
        organization_id=org_id,
        whatsapp_phone_db_id=phone.id,
        name=dto.name.strip(),
        description=dto.description.strip() if dto.description else None,
        is_active=True,
        stop_on_reply=dto.stop_on_reply,
        stop_on_opt_out=dto.stop_on_opt_out,
        steps_json=[
            {
                "step_order": s.step_order,
                "delay_hours": s.delay_hours,
                "template_db_id": str(s.template_db_id),
                "variables_payload": dict(s.variables_payload),
            }
            for s in ordered_steps
        ],
    )
    db.add(seq)
    await db.commit()
    await db.refresh(seq)
    return seq


async def list_drip_sequences(
    db: AsyncSession, *, tenant_context: TenantContext
) -> list[WhatsAppDripSequence]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppDripSequence)
                .where(
                    WhatsAppDripSequence.organization_id == tenant_context.organization.id,
                    WhatsAppDripSequence.is_deleted.is_(False),
                )
                .order_by(WhatsAppDripSequence.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def toggle_drip_sequence(
    db: AsyncSession,
    *,
    sequence_id: uuid.UUID,
    is_active: bool,
    tenant_context: TenantContext,
) -> WhatsAppDripSequence:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    seq = (
        await db.execute(
            select(WhatsAppDripSequence).where(
                WhatsAppDripSequence.id == sequence_id,
                WhatsAppDripSequence.organization_id == tenant_context.organization.id,
                WhatsAppDripSequence.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if seq is None:
        raise ResourceNotFoundException("WhatsAppDripSequence", str(sequence_id))
    seq.is_active = is_active
    await db.commit()
    await db.refresh(seq)
    return seq


async def enroll_contacts_in_drip(
    db: AsyncSession,
    *,
    sequence_id: uuid.UUID,
    dto: WhatsAppDripEnrollRequestDTO,
    tenant_context: TenantContext,
) -> list[WhatsAppDripEnrollment]:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    seq = (
        await db.execute(
            select(WhatsAppDripSequence).where(
                WhatsAppDripSequence.id == sequence_id,
                WhatsAppDripSequence.organization_id == org_id,
                WhatsAppDripSequence.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if seq is None:
        raise ResourceNotFoundException("WhatsAppDripSequence", str(sequence_id))
    if not seq.steps_json:
        raise ValidationException("Sequence has no configured steps.")

    first_delay_hours = int(seq.steps_json[0].get("delay_hours", 0))
    now = datetime.now(timezone.utc)
    contacts = list(
        (
            await db.execute(
                select(WhatsAppContact).where(
                    WhatsAppContact.organization_id == org_id,
                    WhatsAppContact.id.in_(list(dict.fromkeys(dto.contact_ids))),
                    WhatsAppContact.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    created: list[WhatsAppDripEnrollment] = []
    for c in contacts:
        existing = (
            await db.execute(
                select(WhatsAppDripEnrollment).where(
                    WhatsAppDripEnrollment.organization_id == org_id,
                    WhatsAppDripEnrollment.sequence_id == seq.id,
                    WhatsAppDripEnrollment.contact_db_id == c.id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            continue
        is_opted_out = c.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value
        row = WhatsAppDripEnrollment(
            id=uuid.uuid4(),
            organization_id=org_id,
            sequence_id=seq.id,
            contact_db_id=c.id,
            current_step_index=0,
            status="EXITED_OPT_OUT" if is_opted_out else "ACTIVE",
            next_run_at=None if is_opted_out else now + timedelta(hours=first_delay_hours),
            exit_reason="OPTED_OUT_AT_ENROLLMENT" if is_opted_out else None,
        )
        db.add(row)
        created.append(row)
        seq.total_enrolled += 1
        if is_opted_out:
            seq.total_exited_opt_out += 1
    await db.commit()
    for row in created:
        await db.refresh(row)
    return created


async def list_drip_enrollments(
    db: AsyncSession, *, sequence_id: uuid.UUID, tenant_context: TenantContext
) -> list[WhatsAppDripEnrollment]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppDripEnrollment)
                .where(
                    WhatsAppDripEnrollment.organization_id == tenant_context.organization.id,
                    WhatsAppDripEnrollment.sequence_id == sequence_id,
                )
                .order_by(WhatsAppDripEnrollment.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def execute_due_drip_steps(
    db: AsyncSession,
    *,
    sequence_id: uuid.UUID,
    tenant_context: TenantContext,
) -> WhatsAppDripExecuteSummaryDTO:
    from app.modules.integrations.whatsapp import service as wa_service

    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    seq = (
        await db.execute(
            select(WhatsAppDripSequence).where(
                WhatsAppDripSequence.id == sequence_id,
                WhatsAppDripSequence.organization_id == org_id,
                WhatsAppDripSequence.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if seq is None:
        raise ResourceNotFoundException("WhatsAppDripSequence", str(sequence_id))
    now = datetime.now(timezone.utc)
    if not seq.is_active:
        return WhatsAppDripExecuteSummaryDTO(
            processed=0, sent=0, completed=0, exited_reply=0, exited_opt_out=0, failed=0
        )

    due = list(
        (
            await db.execute(
                select(WhatsAppDripEnrollment).where(
                    WhatsAppDripEnrollment.organization_id == org_id,
                    WhatsAppDripEnrollment.sequence_id == seq.id,
                    WhatsAppDripEnrollment.status == "ACTIVE",
                    WhatsAppDripEnrollment.next_run_at <= now,
                )
            )
        )
        .scalars()
        .all()
    )

    processed = sent = completed = exited_reply = exited_opt_out = failed = 0
    for enr in due:
        processed += 1
        contact = (
            await db.execute(
                select(WhatsAppContact).where(
                    WhatsAppContact.id == enr.contact_db_id,
                    WhatsAppContact.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if contact is None:
            enr.status = "FAILED"
            enr.exit_reason = "CONTACT_NOT_FOUND"
            failed += 1
            continue
        if seq.stop_on_opt_out and contact.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value:
            enr.status = "EXITED_OPT_OUT"
            enr.next_run_at = None
            enr.exit_reason = "CONTACT_OPTED_OUT"
            seq.total_exited_opt_out += 1
            exited_opt_out += 1
            continue
        if seq.stop_on_reply and enr.last_sent_at is not None:
            replied = (
                await db.execute(
                    select(WhatsAppMessage.id)
                    .where(
                        WhatsAppMessage.organization_id == org_id,
                        WhatsAppMessage.contact_db_id == contact.id,
                        WhatsAppMessage.direction == WhatsAppMessageDirection.INBOUND.value,
                        WhatsAppMessage.created_at > enr.last_sent_at,
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if replied is not None:
                enr.status = "EXITED_REPLY"
                enr.next_run_at = None
                enr.exit_reason = "CUSTOMER_REPLIED"
                seq.total_exited_reply += 1
                exited_reply += 1
                continue

        if enr.current_step_index >= len(seq.steps_json):
            enr.status = "COMPLETED"
            enr.next_run_at = None
            seq.total_completed += 1
            completed += 1
            continue

        step = seq.steps_json[enr.current_step_index]
        send_dto = WhatsAppSendMessageRequestDTO(
            whatsapp_phone_db_id=seq.whatsapp_phone_db_id,
            to_phone_e164=contact.phone_e164,
            message_type="template",
            template_id=uuid.UUID(str(step["template_db_id"])),
            template_variables=dict(step.get("variables_payload") or {}),
        )
        try:
            await wa_service.send_message(
                db,
                send_dto,
                tenant_context,
                idempotency_key=f"wa_drip_{seq.id}_{enr.id}_{enr.current_step_index}",
            )
            sent += 1
            enr.last_sent_at = now
            enr.current_step_index += 1
            if enr.current_step_index >= len(seq.steps_json):
                enr.status = "COMPLETED"
                enr.next_run_at = None
                seq.total_completed += 1
                completed += 1
            else:
                next_delay = int(seq.steps_json[enr.current_step_index].get("delay_hours", 24))
                enr.next_run_at = now + timedelta(hours=next_delay)
        except BasePlatformException as exc:
            enr.status = "FAILED"
            enr.exit_reason = str(exc.code)[:255]
            failed += 1

    await db.commit()
    return WhatsAppDripExecuteSummaryDTO(
        processed=processed,
        sent=sent,
        completed=completed,
        exited_reply=exited_reply,
        exited_opt_out=exited_opt_out,
        failed=failed,
    )


async def get_lead_radar_candidates(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    idle_hours: int = 24,
    limit: int = 50,
) -> WhatsAppLeadRadarResponseDTO:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    org_id = tenant_context.organization.id
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=max(idle_hours, 1))

    rows = (
        await db.execute(
            select(WhatsAppConversation, WhatsAppContact)
            .join(WhatsAppContact, WhatsAppConversation.contact_db_id == WhatsAppContact.id)
            .where(
                WhatsAppConversation.organization_id == org_id,
                WhatsAppConversation.status.in_(
                    [
                        WhatsAppConversationStatus.OPEN.value,
                        WhatsAppConversationStatus.PENDING.value,
                    ]
                ),
                WhatsAppContact.opt_in_status != WhatsAppOptInStatus.OPTED_OUT.value,
                WhatsAppConversation.updated_at <= cutoff,
            )
            .order_by(WhatsAppConversation.updated_at.asc())
            .limit(min(limit, 200))
        )
    ).all()

    items: list[WhatsAppLeadRadarItemDTO] = []
    warm = cooling = cold = 0
    for conv, contact in rows:
        last_ts = conv.last_outbound_at or conv.last_inbound_at or conv.updated_at
        if last_ts.tzinfo is None:
            last_ts = last_ts.replace(tzinfo=timezone.utc)
        idle_h = round(max((now - last_ts).total_seconds() / 3600.0, 0.0), 1)
        urgency = classify_lead_radar_urgency(idle_h)
        if urgency == "COLD":
            cold += 1
        elif urgency == "COOLING":
            cooling += 1
        else:
            warm += 1
        csw_open = is_customer_service_window_open(conv.last_inbound_at, now=now)
        items.append(
            WhatsAppLeadRadarItemDTO(
                conversation_id=conv.id,
                contact_id=contact.id,
                phone_e164=contact.phone_e164,
                profile_name=contact.profile_name,
                whatsapp_phone_db_id=conv.whatsapp_phone_db_id,
                last_activity_at=last_ts,
                idle_hours=idle_h,
                urgency=urgency,
                window_24h_open=csw_open,
                recommended_action="FREEFORM_NUDGE" if csw_open else "APPROVED_TEMPLATE",
                opt_in_status=contact.opt_in_status,
            )
        )

    return WhatsAppLeadRadarResponseDTO(
        idle_hours_threshold=idle_hours,
        total_cold_chats=len(items),
        warm_count=warm,
        cooling_count=cooling,
        cold_count=cold,
        items=items,
    )


async def send_lead_radar_nudge(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: WhatsAppLeadRadarNudgeRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    from app.modules.integrations.whatsapp import service as wa_service

    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(WhatsAppConversation).where(
                WhatsAppConversation.id == conversation_id,
                WhatsAppConversation.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("WhatsAppConversation", str(conversation_id))
    contact = (
        await db.execute(
            select(WhatsAppContact).where(
                WhatsAppContact.id == conv.contact_db_id,
                WhatsAppContact.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if contact is None:
        raise ResourceNotFoundException("WhatsAppContact", str(conv.contact_db_id))

    msg = await wa_service.send_message(
        db,
        WhatsAppSendMessageRequestDTO(
            whatsapp_phone_db_id=conv.whatsapp_phone_db_id,
            to_phone_e164=contact.phone_e164,
            message_type=dto.message_type,
            text_body=dto.text_body,
            template_id=dto.template_id,
            template_variables=dto.template_variables,
        ),
        tenant_context,
        idempotency_key=f"wa_radar_{conversation_id}_{int(datetime.now(timezone.utc).timestamp())}",
    )
    return {"message_id": str(msg.id), "conversation_id": str(conversation_id), "status": "SENT"}
