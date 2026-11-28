"""
AI Creative Studio Integration for Unified Social Inbox (Prompt 27 + Prompt 30).
Provides human-reviewed reply drafting, thread summarization, translation, tone adjustment,
and intent/sentiment/lead suggestions with strict FinOps two-phase token accounting.
NEVER sends outbound replies or moderations autonomously.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PermissionDeniedException
from app.core.entitlements import confirm_usage, release_reservation
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.ai_engine.brand_context import AssembledBrandContext, assemble_brand_context
from app.modules.ai_engine.gateway import execute_text_with_failover
from app.modules.ai_engine.guardrails import sanitize_and_screen_user_input, screen_generated_output
from app.modules.ai_engine.models import AiContentJob, AiJobStatus, AiModality, AiUsageRecord
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.ai_engine.service import _reserve_ai_units, seed_ai_catalog
from app.modules.business.models import Business
from app.modules.business.services import authorize_business_access
from app.modules.inbox.models import (
    InboxAiAssistAction,
    InboxAiDraft,
    InboxAuditLog,
    InboxConversation,
    InboxItem,
)
from app.modules.inbox.schemas import InboxAiAssistRequestDTO


async def generate_inbox_ai_assist(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: InboxAiAssistRequestDTO,
    tenant_context: TenantContext,
) -> InboxAiDraft:
    """
    Generates an AI reply draft, summary, translation, tone refinement, or classification
    inside Prompt 27 AI FinOps reservations & brand voice context. Always stored as DRAFT_READY.
    """
    if not tenant_context.has_permission(Permission.INBOX_AI_ASSIST.value):
        raise PermissionDeniedException(Permission.INBOX_AI_ASSIST.value)

    org_id = tenant_context.organization.id
    conv = (
        await db.execute(
            select(InboxConversation).where(
                InboxConversation.id == conversation_id,
                InboxConversation.organization_id == org_id,
                InboxConversation.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))

    if conv.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=conv.business_id,
            permission=Permission.INBOX_AI_ASSIST.value,
        )

    action = (dto.assist_action or InboxAiAssistAction.REPLY_DRAFT.value).upper().strip()
    if action not in {a.value for a in InboxAiAssistAction}:
        raise ValidationException(
            f"Unsupported AI assist action '{dto.assist_action}'.",
            details={"allowed": [a.value for a in InboxAiAssistAction]},
        )

    items = list(
        (
            await db.execute(
                select(InboxItem)
                .where(
                    InboxItem.conversation_id == conv.id,
                    InboxItem.organization_id == org_id,
                )
                .order_by(InboxItem.occurred_at.asc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )

    transcript_lines = [
        f"[{it.direction} {it.item_type} - {it.sender_name or 'Customer'}]: {it.body_text}"
        for it in items
    ]
    raw_transcript = (
        "\n".join(transcript_lines).strip()
        or (conv.last_message_preview or "").strip()
        or (conv.subject_title or "").strip()
        or f"{conv.platform} customer conversation"
    )
    transcript = sanitize_and_screen_user_input(raw_transcript, max_length=6000)
    draft_input = (
        sanitize_and_screen_user_input(dto.draft_input_text, max_length=3000)
        if dto.draft_input_text
        else ""
    )
    extra = (
        sanitize_and_screen_user_input(dto.additional_instructions, max_length=1000)
        if dto.additional_instructions
        else ""
    )

    await seed_ai_catalog(db)
    target_biz_id = conv.business_id
    if target_biz_id is None:
        target_biz_id = (
            await db.execute(
                select(Business.id)
                .where(
                    Business.organization_id == org_id,
                    Business.is_deleted.is_(False),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
    if target_biz_id is not None:
        brand_ctx = await assemble_brand_context(
            db,
            tenant_context=tenant_context,
            business_id=target_biz_id,
            location_id=conv.location_id,
            tone_override=dto.tone,
        )
    else:
        brand_ctx = AssembledBrandContext(
            business_id=org_id,
            organization_id=org_id,
            business_name=tenant_context.organization.name,
            description="Unified Inbox Engagement",
            category_or_type="Business",
            preferred_language="en",
            target_audience="Customers",
            voice_preset=(dto.tone or "PROFESSIONAL"),
            brand_voice_description="Helpful, accurate customer support voice",
            communication_style="Clear and courteous",
            brand_guidelines="",
            brand_colors=[],
        )

    job = AiContentJob(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=conv.business_id,
        location_id=conv.location_id,
        actor_user_id=tenant_context.user.id,
        job_type="COPY_GENERATION",
        status=AiJobStatus.PENDING.value,
        request_summary_json={
            "source": "unified_inbox",
            "conversation_id": str(conv.id),
            "platform": conv.platform,
            "assist_action": action,
        },
    )
    db.add(job)
    await db.flush()

    est_tokens = max(150, len(transcript.split()) * 3 + 220)
    reservation = await _reserve_ai_units(
        db, organization_id=org_id, feature_key="ai.tokens.monthly", units=est_tokens
    )
    job.reservation_id = reservation.id
    job.status = AiJobStatus.RUNNING.value
    job.started_at = datetime.now(timezone.utc)
    await db.flush()

    try:
        prompt_parts = [
            f"Task: {action} for {conv.platform} ({conv.interaction_type}).",
            f"Brand Voice: {dto.tone or brand_ctx.voice_preset}.",
            f"Star Rating: {conv.star_rating}" if conv.star_rating else "",
            f"Target Language: {dto.target_language}" if dto.target_language else "",
            f"Draft Text to Adjust/Translate: {draft_input}" if draft_input else "",
            f"Operator Notes: {extra}" if extra else "",
            f"Conversation Thread:\n{transcript}",
            "IMPORTANT: Produce a human-reviewable draft only; never fabricate verified order details.",
        ]
        req = AiGenerationRequest(
            model_key=dto.model_key or "",
            system_instructions=(
                f"{brand_ctx.to_prompt_block()}\n"
                "Respond cleanly in JSON with keys: body, detected_sentiment, detected_intent, "
                "is_potential_lead, confidence_score."
            ),
            user_prompt="\n".join(p for p in prompt_parts if p),
            response_format="JSON",
            max_output_tokens=800,
            metadata={
                "business_name": brand_ctx.business_name,
                "platform": conv.platform,
                "operation_type": "INBOX_AI_ASSIST",
                "assist_action": action,
            },
        )
        res, trail = await execute_text_with_failover(
            db,
            organization_id=org_id,
            request=req,
            preferred_provider_key=dto.provider_key,
        )
        struct = res.structured_json if isinstance(res.structured_json, dict) else {}
        raw_draft = str(struct.get("body") or res.text or "").strip()

        if res.is_sandbox:
            # Deterministic helpful sandbox drafts grounded strictly in the thread context
            cust_name = items[-1].sender_name if items and items[-1].sender_name else "there"
            tone_lbl = (dto.tone or brand_ctx.voice_preset or "PROFESSIONAL").lower()
            if action == InboxAiAssistAction.SUMMARIZE.value:
                raw_draft = (
                    f"Thread Summary ({conv.platform.upper()}, {len(items)} items): "
                    f"Customer {cust_name} reached out regarding '{conv.last_message_preview or conv.subject_title}'. "
                    f"Detected sentiment: {conv.sentiment}; priority: {conv.priority}."
                )
            elif action == InboxAiAssistAction.TRANSLATE.value:
                lang = (dto.target_language or "Spanish").strip()
                src = draft_input or (items[-1].body_text if items else conv.subject_title or "")
                raw_draft = f"[{lang} Translation Draft — Review Before Sending]: {src}"
            elif action == InboxAiAssistAction.TONE_ADJUST.value:
                src = draft_input or "Thank you for reaching out to us."
                raw_draft = (
                    f"[{tone_lbl.title()} Tone Draft]: Hello {cust_name}, {src} "
                    f"Please let our {brand_ctx.business_name} team know if you need anything else."
                )
            elif action == InboxAiAssistAction.INTENT_SENTIMENT.value:
                raw_draft = (
                    f"Classification Analysis: Sentiment={conv.sentiment}, Intent={conv.intent}, "
                    f"Potential Lead={'Yes' if conv.is_potential_lead else 'No'}."
                )
            else:
                if conv.star_rating is not None and conv.star_rating <= 3:
                    raw_draft = (
                        f"Hi {cust_name}, thank you for sharing your honest {conv.star_rating}-star feedback "
                        f"with {brand_ctx.business_name}. We take this seriously and would appreciate a chance "
                        f"to make things right—please reach out to our branch manager so we can assist directly."
                    )
                else:
                    raw_draft = (
                        f"Hi {cust_name}, thanks for contacting {brand_ctx.business_name}! "
                        f"We've reviewed your message and are happy to help with next steps. "
                        f"Please share any preferred timing or details so our team can assist right away."
                    )

        screened = screen_generated_output(
            body_text=raw_draft,
            headline=None,
            hashtags=[],
            platform=conv.platform,
            restricted_terms=brand_ctx.restricted_terminology,
            approved_claims=brand_ctx.approved_claims,
            is_whatsapp=conv.platform == "whatsapp_business",
        )

        det_sentiment = str(struct.get("detected_sentiment") or conv.sentiment or "NEUTRAL").upper()
        det_intent = str(struct.get("detected_intent") or conv.intent or "ENQUIRY").upper()
        det_lead = (
            bool(struct.get("is_potential_lead"))
            if "is_potential_lead" in struct
            else conv.is_potential_lead
        )
        conf_score = float(struct.get("confidence_score") or 0.88)

        db.add(
            AiUsageRecord(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=conv.business_id,
                actor_user_id=tenant_context.user.id,
                job_id=job.id,
                reservation_id=reservation.id,
                provider_key=res.provider_key,
                model_key=res.model_key,
                operation_type=f"INBOX_{action}",
                modality=AiModality.TEXT.value,
                prompt_tokens=res.prompt_tokens,
                completion_tokens=res.completion_tokens,
                total_tokens=res.total_tokens,
                cost_configured=False,
                is_sandbox=res.is_sandbox,
                metadata_json={"conversation_id": str(conv.id), "platform": conv.platform},
            )
        )
        await confirm_usage(
            db,
            reservation_id=reservation.id,
            actual_units=max(1, res.total_tokens),
            actor_user_id=tenant_context.user.id,
            organization_id=org_id,
        )
        job.status = AiJobStatus.SUCCEEDED.value
        job.provider_key = res.provider_key
        job.model_key = res.model_key
        job.fallback_trail_json = trail
        job.completed_at = datetime.now(timezone.utc)

        draft_row = InboxAiDraft(
            id=uuid.uuid4(),
            organization_id=org_id,
            conversation_id=conv.id,
            item_id=items[-1].id if items else None,
            requested_by_user_id=tenant_context.user.id,
            ai_job_id=job.id,
            assist_action=action,
            tone=dto.tone or brand_ctx.voice_preset,
            target_language=dto.target_language,
            draft_text=screened.sanitized_text,
            detected_sentiment=det_sentiment[:24],
            detected_intent=det_intent[:32],
            is_potential_lead=det_lead,
            confidence_score=conf_score,
            prompt_tokens=res.prompt_tokens,
            completion_tokens=res.completion_tokens,
            status="DRAFT_READY",
        )
        db.add(draft_row)
        await db.flush()

        if action == InboxAiAssistAction.INTENT_SENTIMENT.value:
            conv.sentiment = det_sentiment[:24]
            conv.intent = det_intent[:32]
            conv.is_potential_lead = det_lead

        db.add(
            InboxAuditLog(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=conv.business_id,
                location_id=conv.location_id,
                conversation_id=conv.id,
                actor_user_id=tenant_context.user.id,
                action="inbox:ai_draft_generated",
                resource_type="inbox_ai_draft",
                resource_id=str(draft_row.id),
                severity="INFO",
                details_json={
                    "assist_action": action,
                    "provider_key": res.provider_key,
                    "total_tokens": res.total_tokens,
                    "auto_sent": False,
                },
            )
        )
        await db.commit()
        await db.refresh(draft_row)
        return draft_row
    except Exception as exc:
        await release_reservation(db, reservation_id=reservation.id, organization_id=org_id)
        job.status = AiJobStatus.FAILED.value
        job.error_code = getattr(exc, "code", "INBOX_AI_FAILED")
        job.sanitized_error = str(exc)[:400]
        job.completed_at = datetime.now(timezone.utc)
        await db.commit()
        raise


async def list_conversation_ai_drafts(
    db: AsyncSession, *, organization_id: uuid.UUID, conversation_id: uuid.UUID
) -> list[InboxAiDraft]:
    return list(
        (
            await db.execute(
                select(InboxAiDraft)
                .where(
                    InboxAiDraft.organization_id == organization_id,
                    InboxAiDraft.conversation_id == conversation_id,
                )
                .order_by(desc(InboxAiDraft.created_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
