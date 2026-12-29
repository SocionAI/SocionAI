"""Lead Generation Agent pipeline (n8n #7423 parity) for SocionAI.

Implements the 7-stage automated B2B lead generation workflow:
1. Form / preset parameters (industry, location, max_leads, email_tone, value_proposition)
2. Business discovery (Apify API with AES-256-GCM BYOK token or SandboxMockAdapter)
3. SSRF-hardened website fetch + AI (Gemini) contact email extraction
4. Deduplicated CRM persistence (CrmCompany, CrmLead, CrmLeadSource)
5. AI (OpenAI/Gemini) personalized cold email drafting
6. Approval-gated or auto-send email dispatch via EmailService
7. Lead & communication status tracking in CRM + Automation Run output
"""

from __future__ import annotations

import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService, render_notification_email
from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException
from app.core.safe_http import create_safe_async_client
from app.core.security import decrypt_aes_256_gcm, derive_aes_256_key, encrypt_aes_256_gcm
from app.core.ssrf import SSRFBlockedException, validate_external_url
from app.core.tenancy import TenantContext
from app.modules.ai_engine.ports import AiGenerationRequest
from app.modules.ai_engine.service import (
    assemble_brand_context,
    execute_text_with_failover,
    seed_ai_catalog,
)
from app.modules.crm.models import (
    CrmCommunicationLog,
    CrmCompany,
    CrmLead,
    CrmLeadSource,
)
from app.modules.tenancy.models import OrganizationSettings

logger = logging.getLogger(__name__)

EmailTone = Literal["professional", "friendly", "simple", "direct"]
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IGNORED_EMAIL_PREFIXES = ("noreply@", "no-reply@", "donotreply@", "support@wix", "example@")


class LeadGenRunRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    industry: str = Field(min_length=2, max_length=160)
    location: str = Field(min_length=2, max_length=160)
    max_leads: int = Field(default=10, ge=1, le=50)
    email_tone: EmailTone = "professional"
    value_proposition: str | None = Field(default=None, max_length=1000)
    auto_send: bool = False
    apify_actor_id: str = Field(default="compass/crawler-google-places", max_length=120)


class LeadGenPresetRequestDTO(LeadGenRunRequestDTO):
    name: str = Field(default="Lead Generation Agent", min_length=2, max_length=160)
    cadence: Literal["once", "daily", "weekly"] = "once"
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    hour: int = Field(default=9, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)
    days_of_week: list[int] = Field(default_factory=list, max_length=7)
    activate_immediately: bool = True


class ApifyTokenUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    apify_api_token: str = Field(min_length=8, max_length=512)


class LeadGenApproveOutreachDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    communication_log_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class DiscoveredBusiness(BaseModel):
    company_name: str
    website: str | None = None
    phone: str | None = None
    address: str | None = None
    category: str | None = None
    raw_email: str | None = None
    contact_name: str | None = None
    contact_role: str | None = None
    site_snippet: str | None = None


def _is_sandbox_mode() -> bool:
    settings = get_settings()
    return bool(
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )


async def _get_or_create_org_settings(
    db: AsyncSession, organization_id: uuid.UUID
) -> OrganizationSettings:
    row = (
        await db.execute(
            select(OrganizationSettings).where(
                OrganizationSettings.organization_id == organization_id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = OrganizationSettings(organization_id=organization_id, settings_data={})
        db.add(row)
        await db.flush()
    return row


async def save_apify_token(db: AsyncSession, ctx: TenantContext, token: str) -> dict[str, Any]:
    """Encrypt and store the organization's BYOK Apify API token using AES-256-GCM."""
    if not ctx.has_permission(Permission.AUTOMATION_MANAGE.value):
        raise PermissionDeniedException(Permission.AUTOMATION_MANAGE.value)
    settings = get_settings()
    key = derive_aes_256_key(settings.AES_SECRET_KEY)
    aad = f"{ctx.organization.id}:lead_gen_apify".encode("utf-8")
    row = await _get_or_create_org_settings(db, ctx.organization.id)
    data = dict(row.settings_data or {})
    lead_cfg = dict(data.get("lead_gen_agent") or {})
    lead_cfg["apify_token_encrypted"] = encrypt_aes_256_gcm(
        token.strip(), key, key_version=settings.AES_KEY_VERSION, aad=aad
    )
    lead_cfg["apify_token_updated_at"] = datetime.now(timezone.utc).isoformat()
    data["lead_gen_agent"] = lead_cfg
    row.settings_data = data
    await db.commit()
    return {"configured": True, "updated_at": lead_cfg["apify_token_updated_at"]}


async def get_apify_token_status(db: AsyncSession, organization_id: uuid.UUID) -> dict[str, Any]:
    """Return whether a BYOK or environment Apify token is configured (never returns secret)."""
    row = (
        await db.execute(
            select(OrganizationSettings).where(
                OrganizationSettings.organization_id == organization_id
            )
        )
    ).scalar_one_or_none()
    lead_cfg = ((row.settings_data or {}) if row else {}).get("lead_gen_agent") or {}
    has_byok = bool(lead_cfg.get("apify_token_encrypted"))
    has_env = bool(os.getenv("APIFY_API_TOKEN", "").strip())
    return {
        "apify_configured": has_byok or has_env,
        "source": "byok" if has_byok else ("env" if has_env else "sandbox_mock"),
        "sandbox_mode": _is_sandbox_mode(),
        "updated_at": lead_cfg.get("apify_token_updated_at"),
    }


async def _resolve_apify_token(db: AsyncSession, organization_id: uuid.UUID) -> str | None:
    row = (
        await db.execute(
            select(OrganizationSettings).where(
                OrganizationSettings.organization_id == organization_id
            )
        )
    ).scalar_one_or_none()
    lead_cfg = ((row.settings_data or {}) if row else {}).get("lead_gen_agent") or {}
    enc = lead_cfg.get("apify_token_encrypted")
    if isinstance(enc, str) and enc:
        try:
            settings = get_settings()
            keys_by_ver = {settings.AES_KEY_VERSION: derive_aes_256_key(settings.AES_SECRET_KEY)}
            for ver, raw in (settings.AES_ROTATION_KEYS or {}).items():
                keys_by_ver[ver] = derive_aes_256_key(raw)
            aad = f"{organization_id}:lead_gen_apify".encode("utf-8")
            plaintext, _ = decrypt_aes_256_gcm(enc, keys_by_ver, aad=aad)
            return plaintext
        except Exception:
            logger.warning("Failed to decrypt Apify BYOK token for org %s", organization_id)
    env_tok = os.getenv("APIFY_API_TOKEN", "").strip()
    return env_tok or None


def _build_sandbox_leads(industry: str, location: str, max_leads: int) -> list[DiscoveredBusiness]:
    """Generate deterministic, realistic B2B leads for DEV/Sandbox/Test environments."""
    slug_ind = re.sub(r"[^a-z0-9]+", "-", industry.lower()).strip("-") or "business"
    slug_loc = re.sub(r"[^a-z0-9]+", "", location.lower().split(",")[0]) or "local"
    templates = [
        ("Apex", "Partners", "hello"),
        ("Summit", "Group", "contact"),
        ("Vanguard", "Solutions", "growth"),
        ("Horizon", "Associates", "info"),
        ("Pinnacle", "Studio", "team"),
        ("Meridian", "Collective", "partners"),
        ("Northstar", "Labs", "hello"),
        ("Catalyst", "Works", "office"),
    ]
    results: list[DiscoveredBusiness] = []
    for idx in range(max_leads):
        prefix, suffix, mail_user = templates[idx % len(templates)]
        num = "" if idx < len(templates) else f" {idx + 1}"
        company = f"{prefix} {industry.title()} {suffix}{num}".strip()
        domain = f"{prefix.lower()}-{slug_ind[:16]}-{slug_loc[:10]}{idx + 1}.example.com"
        email = f"{mail_user}@{domain}"
        results.append(
            DiscoveredBusiness(
                company_name=company,
                website=f"https://{domain}",
                phone=f"+1512555{1000 + idx:04d}",
                address=f"{100 + idx * 12} Main St, {location}",
                category=industry,
                raw_email=None,
                site_snippet=(
                    f"Welcome to {company} in {location}. Reach our leadership team at {email} "
                    f"for {industry.lower()} inquiries and partnerships."
                ),
            )
        )
    return results


async def discover_businesses(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    industry: str,
    location: str,
    max_leads: int,
    apify_actor_id: str = "compass/crawler-google-places",
) -> dict[str, Any]:
    """Stage 1: Discover target businesses via Apify API (prod) or SandboxMockAdapter."""
    token = await _resolve_apify_token(db, organization_id)
    if _is_sandbox_mode() or not token:
        leads = _build_sandbox_leads(industry, location, max_leads)
        return {
            "source_mode": "sandbox_mock",
            "businesses": [item.model_dump() for item in leads],
            "discovered_count": len(leads),
        }

    actor_slug = apify_actor_id.replace("/", "~").strip()
    if not re.fullmatch(r"[A-Za-z0-9._~-]+", actor_slug):
        raise ValueError("Invalid Apify actor identifier.")
    url = f"https://api.apify.com/v2/acts/{actor_slug}/run-sync-get-dataset-items"
    await validate_external_url(url)
    payload = {
        "searchStringsArray": [f"{industry} in {location}"],
        "maxCrawledPlacesPerSearch": max_leads,
        "language": "en",
    }
    async with create_safe_async_client(timeout=60.0, require_https=True) as client:
        resp = await client.post(
            url,
            json=payload,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {token}",
            },
        )
        resp.raise_for_status()
        raw_items = resp.json() if isinstance(resp.json(), list) else []

    businesses: list[dict[str, Any]] = []
    for item in raw_items[:max_leads]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("name") or "").strip()
        if not title:
            continue
        businesses.append(
            DiscoveredBusiness(
                company_name=title[:240],
                website=str(item.get("website") or "").strip() or None,
                phone=str(item.get("phone") or item.get("phoneUnformatted") or "").strip() or None,
                address=str(item.get("address") or "").strip() or None,
                category=str(item.get("categoryName") or industry).strip()[:120],
                raw_email=str(item.get("email") or "").strip() or None,
            ).model_dump()
        )
    return {
        "source_mode": "apify_live",
        "businesses": businesses,
        "discovered_count": len(businesses),
    }


async def _fetch_website_text(url: str) -> str:
    """SSRF-hardened bounded website text fetch for contact email extraction."""
    try:
        await validate_external_url(url)
    except SSRFBlockedException:
        return ""
    try:
        async with create_safe_async_client(timeout=10.0, require_https=True) as client:
            resp = await client.get(url, headers={"User-Agent": "SocionAI-LeadGenBot/1.0"})
            if resp.status_code >= 400:
                return ""
            raw = resp.text[:40000]
            return re.sub(r"<[^>]+>", " ", raw)
    except Exception:
        return ""


def _pick_best_regex_email(text: str) -> str | None:
    for match in _EMAIL_RE.findall(text or ""):
        lowered = match.lower()
        if not any(lowered.startswith(prefix) for prefix in _IGNORED_EMAIL_PREFIXES):
            return lowered
    return None


async def extract_lead_contacts(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    businesses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Stage 2: Extract best contact email from business websites using SSRF guard + Gemini."""
    await seed_ai_catalog(db)
    enriched: list[dict[str, Any]] = []
    extracted_count = 0

    for raw in businesses:
        biz = DiscoveredBusiness.model_validate(raw)
        email = biz.raw_email
        contact_name = biz.contact_name
        contact_role = biz.contact_role

        if not email:
            text = biz.site_snippet or ""
            if not text and biz.website and not _is_sandbox_mode():
                text = await _fetch_website_text(biz.website)

            if text:
                # Use Gemini via ai_engine for intelligent contact extraction when available,
                # with deterministic regex fallback.
                try:
                    ai_res, _ = await execute_text_with_failover(
                        db,
                        organization_id=tenant_context.organization.id,
                        request=AiGenerationRequest(
                            model_key="",
                            system_prompt=(
                                "Extract the best B2B contact email, contact_name, and contact_role "
                                "from the business website snippet. Return strict JSON with keys: "
                                "email (string or null), contact_name (string or null), contact_role (string or null)."
                            ),
                            user_prompt=f"Company: {biz.company_name}\nWebsite: {biz.website}\nText:\n{text[:3000]}",
                            temperature=0.1,
                            max_tokens=180,
                            response_mime_type="application/json",
                            metadata={"feature": "lead_gen_extract_contact"},
                        ),
                        preferred_provider_key="gemini",
                    )
                    struct = (
                        ai_res.structured_json if isinstance(ai_res.structured_json, dict) else {}
                    )
                    candidate = str(struct.get("email") or "").strip().lower()
                    if candidate and _EMAIL_RE.fullmatch(candidate):
                        email = candidate
                    contact_name = str(struct.get("contact_name") or "").strip() or None
                    contact_role = str(struct.get("contact_role") or "").strip() or None
                except Exception:
                    pass

                if not email:
                    email = _pick_best_regex_email(text)

        if email:
            extracted_count += 1
        enriched.append(
            {
                **biz.model_dump(),
                "email": email,
                "contact_name": contact_name or f"{biz.company_name} Team",
                "contact_role": contact_role,
            }
        )

    return {
        "leads": enriched,
        "emails_extracted_count": extracted_count,
    }


async def _get_or_create_lead_source(db: AsyncSession, organization_id: uuid.UUID) -> CrmLeadSource:
    row = (
        await db.execute(
            select(CrmLeadSource).where(
                CrmLeadSource.organization_id == organization_id,
                CrmLeadSource.name == "Lead Generation Agent",
                CrmLeadSource.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = CrmLeadSource(
            id=uuid.uuid4(),
            organization_id=organization_id,
            name="Lead Generation Agent",
            channel="OTHER",
            description="Automated B2B Lead Generation Agent (n8n #7423 workflow parity)",
            is_active=True,
        )
        db.add(row)
        await db.flush()
    return row


async def upsert_crm_leads(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    industry: str,
    location: str,
    source_mode: str,
    leads: list[dict[str, Any]],
) -> dict[str, Any]:
    """Stage 3: Persist discovered businesses and contacts into RLS-enforced CRM tables."""
    org_id = tenant_context.organization.id
    lead_source = await _get_or_create_lead_source(db, org_id)
    upserted: list[dict[str, Any]] = []

    for item in leads:
        company_name = str(item.get("company_name") or "").strip()[:240]
        if not company_name:
            continue
        email = str(item.get("email") or "").strip().lower() or None
        website = str(item.get("website") or "").strip()[:512] or None
        phone = str(item.get("phone") or "").strip()[:32] or None
        address = str(item.get("address") or "").strip()[:255] or None

        company = (
            await db.execute(
                select(CrmCompany).where(
                    CrmCompany.organization_id == org_id,
                    CrmCompany.name == company_name,
                    CrmCompany.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if company is None:
            company = CrmCompany(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=business_id,
                owner_user_id=tenant_context.user.id,
                name=company_name,
                industry=industry[:120],
                website=website,
                phone=phone,
                email=email,
                address_line1=address,
                tags_json=["lead-gen-agent"],
            )
            db.add(company)
            await db.flush()

        idemp_seed = f"lead_gen:{org_id}:{email or company_name.lower()}"
        idemp_key = str(uuid.uuid5(uuid.NAMESPACE_URL, idemp_seed))
        lead = (
            await db.execute(
                select(CrmLead).where(
                    CrmLead.organization_id == org_id,
                    CrmLead.idempotency_key == idemp_key,
                    CrmLead.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if lead is None:
            lead = CrmLead(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=business_id,
                company_id=company.id,
                lead_source_id=lead_source.id,
                owner_user_id=tenant_context.user.id,
                full_name=str(item.get("contact_name") or f"{company_name} Team")[:240],
                email=email,
                phone_e164=phone,
                company_name=company_name,
                source_key="LEAD_GEN_AGENT",
                status="NEW",
                lead_score=70 if email else 45,
                idempotency_key=idemp_key,
                custom_fields_json={
                    "industry": industry,
                    "location": location,
                    "website": website,
                    "address": address,
                    "source_mode": source_mode,
                },
            )
            db.add(lead)
            await db.flush()
        else:
            if email and not lead.email:
                lead.email = email
            if phone and not lead.phone_e164:
                lead.phone_e164 = phone

        upserted.append(
            {
                "lead_id": str(lead.id),
                "company_id": str(company.id),
                "company_name": company_name,
                "contact_name": lead.full_name,
                "email": lead.email,
                "phone": lead.phone_e164,
                "website": website,
                "address": address,
            }
        )

    await db.flush()
    return {"crm_leads": upserted, "crm_leads_upserted_count": len(upserted)}


async def draft_outreach_emails(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    email_tone: EmailTone,
    value_proposition: str | None,
    crm_leads: list[dict[str, Any]],
) -> dict[str, Any]:
    """Stage 4: Draft personalized B2B cold outreach emails via ai_engine."""
    brand_ctx = await assemble_brand_context(
        db, tenant_context=tenant_context, business_id=business_id
    )
    pitch = (
        value_proposition
        or brand_ctx.description
        or f"AI-powered growth & marketing automation from {brand_ctx.business_name}"
    ).strip()

    drafts: list[dict[str, Any]] = []
    for lead in crm_leads:
        company_name = lead["company_name"]
        email = lead.get("email")
        if not email:
            drafts.append(
                {**lead, "subject": None, "body": None, "draft_status": "SKIPPED_NO_EMAIL"}
            )
            continue

        subject = f"Quick idea for {company_name}"
        body = (
            f"Hi {lead.get('contact_name') or company_name} team,\n\n"
            f"I came across {company_name} and wanted to share how {brand_ctx.business_name} "
            f"helps teams with {pitch}.\n\n"
            f"Would you be open to a brief 10-minute chat this week?\n\n"
            f"Best regards,\n{brand_ctx.business_name}"
        )
        try:
            ai_res, _ = await execute_text_with_failover(
                db,
                organization_id=tenant_context.organization.id,
                request=AiGenerationRequest(
                    model_key="",
                    system_prompt=(
                        f"Write a concise, personalized B2B cold outreach email in a {email_tone} tone "
                        f"on behalf of {brand_ctx.business_name}. "
                        "Return strict JSON with keys: subject (under 80 chars), body (under 160 words)."
                    ),
                    user_prompt=(
                        f"Target Company: {company_name}\n"
                        f"Website: {lead.get('website') or 'N/A'}\n"
                        f"Our Value Proposition: {pitch}"
                    ),
                    temperature=0.6,
                    max_tokens=320,
                    response_mime_type="application/json",
                    metadata={"feature": "lead_gen_draft_email"},
                ),
                preferred_provider_key="openai",
            )
            struct = ai_res.structured_json if isinstance(ai_res.structured_json, dict) else {}
            if struct.get("subject"):
                subject = str(struct["subject"]).strip()[:160]
            if struct.get("body"):
                body = str(struct["body"]).strip()[:2000]
        except Exception:
            pass

        drafts.append(
            {
                **lead,
                "subject": subject,
                "body": body,
                "draft_status": "DRAFTED",
            }
        )

    return {
        "drafts": drafts,
        "drafted_count": sum(1 for d in drafts if d["draft_status"] == "DRAFTED"),
    }


async def dispatch_or_queue_outreach(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    drafts: list[dict[str, Any]],
    auto_send: bool,
) -> dict[str, Any]:
    """Stage 5: Queue for human approval (default) or dispatch via EmailService and update CRM."""
    org_id = tenant_context.organization.id
    results: list[dict[str, Any]] = []
    sent_count = 0
    pending_count = 0

    for item in drafts:
        lead_id = uuid.UUID(str(item["lead_id"]))
        email = item.get("email")
        subject = item.get("subject")
        body = item.get("body")
        if not email or not subject or not body:
            results.append(
                {**item, "outreach_status": "SKIPPED_NO_EMAIL", "communication_log_id": None}
            )
            continue

        lead_row = await db.get(CrmLead, lead_id)
        if auto_send:
            _subj, _txt, html_body = render_notification_email(
                title=subject,
                message=body,
                category="LEAD_GEN_OUTREACH",
                severity="INFO",
            )
            send_res = await EmailService.send_email(
                db,
                EmailSendRequest(
                    to_emails=[email],
                    subject=subject,
                    text_body=body,
                    html_body=html_body,
                    category="LEAD_GEN_OUTREACH",
                    template_key="lead_gen_cold_outreach",
                    organization_id=org_id,
                    user_id=tenant_context.user.id,
                ),
            )
            status = "SENT" if send_res.status == "SENT" else "FAILED"
            if status == "SENT":
                sent_count += 1
                if lead_row is not None:
                    lead_row.status = "NURTURING"
                    lead_row.last_contacted_at = datetime.now(timezone.utc)
        else:
            status = "PENDING_APPROVAL"
            pending_count += 1

        log = CrmCommunicationLog(
            id=uuid.uuid4(),
            organization_id=org_id,
            lead_id=lead_id,
            channel="EMAIL",
            direction="OUTBOUND",
            subject=subject,
            body_preview=body[:1000],
            template_key="lead_gen_cold_outreach",
            status=status,
            sent_by_user_id=tenant_context.user.id,
            metadata_json={"recipient_email": email, "full_body": body},
        )
        db.add(log)
        await db.flush()
        results.append({**item, "outreach_status": status, "communication_log_id": str(log.id)})

    await db.commit()
    return {
        "results": results,
        "sent_count": sent_count,
        "pending_approval_count": pending_count,
    }


async def approve_and_send_lead_outreach(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    communication_log_ids: list[uuid.UUID],
) -> dict[str, Any]:
    """Approve and send queued Lead Gen outreach emails."""
    if not tenant_context.has_permission(Permission.CRM_COMMUNICATE.value):
        raise PermissionDeniedException(Permission.CRM_COMMUNICATE.value)
    org_id = tenant_context.organization.id
    sent = 0
    failed = 0

    for log_id in communication_log_ids:
        log = await db.get(CrmCommunicationLog, log_id)
        if log is None or log.organization_id != org_id:
            raise ResourceNotFoundException("CrmCommunicationLog", str(log_id))
        if log.status == "SENT":
            continue
        lead = await db.get(CrmLead, log.lead_id) if log.lead_id else None
        meta = dict(log.metadata_json or {})
        to_email = str(meta.get("recipient_email") or (lead.email if lead else "") or "").strip()
        if not to_email:
            log.status = "FAILED"
            log.error_message = "Missing recipient email."
            failed += 1
            continue
        body = str(meta.get("full_body") or log.body_preview or "")
        subject = log.subject or "Partnership inquiry"
        _subj, _txt, html_body = render_notification_email(
            title=subject,
            message=body,
            category="LEAD_GEN_OUTREACH",
            severity="INFO",
        )
        send_res = await EmailService.send_email(
            db,
            EmailSendRequest(
                to_emails=[to_email],
                subject=subject,
                text_body=body,
                html_body=html_body,
                category="LEAD_GEN_OUTREACH",
                template_key="lead_gen_cold_outreach",
                organization_id=org_id,
                user_id=tenant_context.user.id,
            ),
        )
        if send_res.status == "SENT":
            log.status = "SENT"
            sent += 1
            if lead is not None:
                lead.status = "NURTURING"
                lead.last_contacted_at = datetime.now(timezone.utc)
        else:
            log.status = "FAILED"
            log.error_message = send_res.error_message
            failed += 1

    await db.commit()
    return {"sent_count": sent, "failed_count": failed}


async def run_lead_generation_pipeline(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: LeadGenRunRequestDTO,
) -> dict[str, Any]:
    """Execute the complete 5-stage Lead Generation Agent pipeline end-to-end."""
    if not tenant_context.has_permission(Permission.AUTOMATION_EXECUTE.value):
        raise PermissionDeniedException(Permission.AUTOMATION_EXECUTE.value)

    from app.modules.business.services import authorize_business_access, get_business

    await get_business(db, dto.business_id, organization_id=tenant_context.organization.id)
    await authorize_business_access(
        db, tenant_context, dto.business_id, Permission.AUTOMATION_EXECUTE.value
    )

    stage1 = await discover_businesses(
        db,
        organization_id=tenant_context.organization.id,
        industry=dto.industry,
        location=dto.location,
        max_leads=dto.max_leads,
        apify_actor_id=dto.apify_actor_id,
    )
    stage2 = await extract_lead_contacts(
        db,
        tenant_context=tenant_context,
        businesses=stage1["businesses"],
    )
    stage3 = await upsert_crm_leads(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        industry=dto.industry,
        location=dto.location,
        source_mode=stage1["source_mode"],
        leads=stage2["leads"],
    )
    stage4 = await draft_outreach_emails(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        email_tone=dto.email_tone,
        value_proposition=dto.value_proposition,
        crm_leads=stage3["crm_leads"],
    )
    stage5 = await dispatch_or_queue_outreach(
        db,
        tenant_context=tenant_context,
        drafts=stage4["drafts"],
        auto_send=dto.auto_send,
    )
    return {
        "industry": dto.industry,
        "location": dto.location,
        "email_tone": dto.email_tone,
        "auto_send": dto.auto_send,
        "source_mode": stage1["source_mode"],
        "discovered_count": stage1["discovered_count"],
        "emails_extracted_count": stage2["emails_extracted_count"],
        "crm_leads_upserted_count": stage3["crm_leads_upserted_count"],
        "drafted_count": stage4["drafted_count"],
        "sent_count": stage5["sent_count"],
        "pending_approval_count": stage5["pending_approval_count"],
        "leads": stage5["results"],
    }


def build_lead_generation_agent_graph(dto: LeadGenPresetRequestDTO) -> Any:
    """Build the validated Lead Generation Agent workflow graph (n8n #7423 parity)."""
    from app.modules.automation.schemas import Graph

    nodes: list[dict[str, Any]] = [
        {
            "id": "trigger",
            "type": "TRIGGER",
            "label": f"{dto.cadence.title()} Lead Gen Trigger",
            "config": {
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
            "next": "lead_gen",
        },
        {
            "id": "lead_gen",
            "type": "ACTION",
            "label": "Discover Businesses, Extract Emails, Upsert CRM & Draft Outreach",
            "config": {
                "action": "lead_gen_run",
                "payload": {
                    "business_id": str(dto.business_id),
                    "industry": dto.industry,
                    "location": dto.location,
                    "max_leads": dto.max_leads,
                    "email_tone": dto.email_tone,
                    "value_proposition": dto.value_proposition,
                    "auto_send": dto.auto_send,
                    "apify_actor_id": dto.apify_actor_id,
                },
            },
            "next": "complete",
        },
        {
            "id": "complete",
            "type": "COMPLETE",
            "label": "Lead Generation Cycle Complete",
            "config": {},
        },
    ]
    return Graph.model_validate({"trigger": "schedule", "nodes": nodes})
