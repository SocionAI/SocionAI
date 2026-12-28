"""Consent-Gated 1:1 CRM Email & WhatsApp Communication Service (Prompt 35 §14)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService, render_notification_email
from app.core.authorization import Permission, PermissionDeniedException
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.crm.models import CrmCommunicationLog, CrmContact, CrmLead
from app.modules.crm.schemas import CrmCommunicationSendDTO
from app.modules.crm.service import record_crm_audit
from app.modules.integrations.whatsapp.models import (
    WhatsAppOptInStatus,
    WhatsAppTemplate,
    WhatsAppTemplateStatus,
)


async def send_crm_communication(
    db: AsyncSession, *, ctx: TenantContext, dto: CrmCommunicationSendDTO
) -> CrmCommunicationLog:
    """Dispatches consent-checked, human-approved 1:1 Email or WhatsApp template message."""
    if not ctx.has_permission(Permission.CRM_COMMUNICATE.value):
        raise PermissionDeniedException(Permission.CRM_COMMUNICATE.value)
    if not dto.human_approved:
        raise ValidationException(
            "Human approval confirmation is required before sending CRM communications."
        )

    contact = await db.get(CrmContact, dto.contact_id) if dto.contact_id else None
    lead = await db.get(CrmLead, dto.lead_id) if dto.lead_id else None
    if contact and contact.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("CrmContact", str(dto.contact_id))
    if lead and lead.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("CrmLead", str(dto.lead_id))
    if contact is None and lead is None:
        raise ValidationException("A target contact_id or lead_id is required.")

    consent = contact.consent_status if contact else (lead.consent_status if lead else "UNKNOWN")
    prefs = (
        contact.communication_preferences_json
        if contact
        else (lead.communication_preferences_json if lead else {})
    ) or {}
    do_not_contact = contact.do_not_contact if contact else False

    if do_not_contact or consent in {"OPTED_OUT", "REVOKED"}:
        log = CrmCommunicationLog(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            contact_id=contact.id if contact else None,
            lead_id=lead.id if lead else None,
            opportunity_id=dto.opportunity_id,
            channel=dto.channel,
            direction="OUTBOUND",
            subject=dto.subject,
            body_preview=dto.body[:1000],
            template_key=dto.template_key,
            status="BLOCKED_CONSENT",
            error_message="Recipient has opted out or is marked Do Not Contact.",
            sent_by_user_id=ctx.user.id,
        )
        db.add(log)
        await db.commit()
        raise ValidationException(
            "Communication blocked: recipient opted out or marked Do Not Contact."
        )

    if dto.channel == "EMAIL":
        to_email = (contact.email if contact else None) or (lead.email if lead else None)
        if not to_email:
            raise ValidationException("Recipient does not have a valid email address.")
        if prefs.get("email") is False or consent != "OPTED_IN":
            raise ValidationException("Email opt-in consent is required before sending CRM emails.")
        subject, text_body, html_body = render_notification_email(
            title=dto.subject or "Message from SocionAI CRM",
            message=dto.body,
            category="CRM_OUTREACH",
            severity="INFO",
        )
        send_res = await EmailService.send_email(
            db,
            EmailSendRequest(
                to_emails=[to_email],
                subject=dto.subject or subject,
                text_body=dto.body or text_body,
                html_body=html_body,
                category="CRM_OUTREACH",
                template_key=dto.template_key or "crm_1to1",
                organization_id=ctx.organization.id,
                user_id=ctx.user.id,
            ),
        )
        log = CrmCommunicationLog(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            contact_id=contact.id if contact else None,
            lead_id=lead.id if lead else None,
            opportunity_id=dto.opportunity_id,
            channel="EMAIL",
            direction="OUTBOUND",
            subject=dto.subject or subject,
            body_preview=dto.body[:1000],
            template_key=dto.template_key,
            status="SENT" if send_res.status in {"SENT", "SKIPPED_NOOP"} else "FAILED",
            external_reference=send_res.message_id,
            error_message=send_res.error_message,
            sent_by_user_id=ctx.user.id,
        )
        db.add(log)

    elif dto.channel == "WHATSAPP":
        phone = (contact.phone_e164 if contact else None) or (lead.phone_e164 if lead else None)
        if not phone:
            raise ValidationException("Recipient does not have a valid E.164 phone number.")
        if prefs.get("whatsapp") is False or consent != WhatsAppOptInStatus.OPTED_IN.value:
            raise ValidationException("WhatsApp opt-in consent is required before messaging.")
        if not dto.template_key:
            raise ValidationException(
                "WhatsApp CRM outreach requires a Meta-approved template_key."
            )
        tpl = (
            await db.execute(
                select(WhatsAppTemplate)
                .where(
                    WhatsAppTemplate.organization_id == ctx.organization.id,
                    WhatsAppTemplate.name == dto.template_key,
                    WhatsAppTemplate.status == WhatsAppTemplateStatus.APPROVED.value,
                    WhatsAppTemplate.is_deleted.is_(False),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if tpl is None:
            raise ValidationException(
                f"WhatsApp template '{dto.template_key}' is not approved for this organization."
            )
        log = CrmCommunicationLog(
            id=uuid.uuid4(),
            organization_id=ctx.organization.id,
            contact_id=contact.id if contact else None,
            lead_id=lead.id if lead else None,
            opportunity_id=dto.opportunity_id,
            channel="WHATSAPP",
            direction="OUTBOUND",
            subject=f"Template: {tpl.name}",
            body_preview=dto.body[:1000],
            template_key=tpl.name,
            status="QUEUED",
            external_reference=f"wa-tpl:{tpl.id}",
            sent_by_user_id=ctx.user.id,
        )
        db.add(log)
    else:
        raise ValidationException("Unsupported CRM communication channel.")

    now = datetime.now(timezone.utc)
    if contact:
        contact.last_interaction_at = now
    if lead:
        lead.last_activity_at = now
        if lead.first_response_at is None:
            lead.first_response_at = now

    record_crm_audit(
        db,
        organization_id=ctx.organization.id,
        actor_user_id=ctx.user.id,
        action="crm:communication_sent",
        resource_type="crm_communication",
        resource_id=str(log.id),
        details={"channel": dto.channel, "status": log.status},
    )
    await db.commit()
    await db.refresh(log)
    return log
