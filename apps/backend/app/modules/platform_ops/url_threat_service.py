"""
Automated URL Phishing & Threat Analysis SOAR Service (NixGuard AI + Native SocionAI Hybrid).

Mirrors n8n workflow #5937 ("Automated URL phishing & threat analysis with NixGuard AI"):
1. Trigger / Ingestion: Manual SOC scan, tenant check, or HMAC-signed SOAR webhook.
2. Inspection & Enrichment: SSRF-hardened redirect tracing, DNS/IOC extraction, lexical
   phishing heuristics, and NixGuard AI / Native SocionAI threat summarization.
3. Severity Routing & SOAR Actions: Records PlatformSecurityEvent, auto-escalates
   HIGH/CRITICAL threats to PlatformIncident, and dispatches Slack + Email alerts.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import socket
import time
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService
from app.common.pagination import ListQueryParams, PaginationMeta, paginate_select
from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.logging import get_logger
from app.core.safe_http import create_safe_async_client
from app.core.ssrf import SSRFBlockedException, validate_external_url
from app.modules.identity.models import User
from app.modules.platform_ops import incidents_service, security_audit_service
from app.modules.platform_ops.models import (
    IncidentCategory,
    IncidentSeverity,
    UrlThreatAnalysis,
)
from app.modules.platform_ops.telemetry_collector import redact_sensitive_dict

logger = get_logger("socionai.url_threat")

_SUSPICIOUS_TLDS = frozenset(
    {
        "tk",
        "ml",
        "ga",
        "cf",
        "gq",
        "xyz",
        "top",
        "click",
        "zip",
        "mov",
        "work",
        "rest",
        "cfd",
        "sbs",
    }
)
_URL_SHORTENERS = frozenset(
    {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "rb.gy", "cutt.ly"}
)
_PHISHING_PATH_KEYWORDS = (
    "login",
    "signin",
    "verify",
    "verification",
    "update-billing",
    "secure-account",
    "account-suspended",
    "confirm-identity",
    "password-reset",
    "webscr",
    "wallet-connect",
)
_BRAND_KEYWORDS = (
    "paypal",
    "microsoft",
    "office365",
    "apple",
    "icloud",
    "google",
    "amazon",
    "netflix",
    "meta",
    "facebook",
    "instagram",
    "linkedin",
    "whatsapp",
    "stripe",
    "okta",
    "chase",
    "bankofamerica",
)
_OFFICIAL_DOMAINS = frozenset(
    {
        "paypal.com",
        "microsoft.com",
        "live.com",
        "office.com",
        "apple.com",
        "icloud.com",
        "google.com",
        "amazon.com",
        "netflix.com",
        "meta.com",
        "facebook.com",
        "instagram.com",
        "linkedin.com",
        "whatsapp.com",
        "stripe.com",
        "okta.com",
        "chase.com",
        "bankofamerica.com",
    }
)


def _secret_str(value: Any) -> str:
    if hasattr(value, "get_secret_value"):
        return str(value.get_secret_value() or "").strip()
    return str(value or "").strip()


_SEEN_WEBHOOK_SIGNATURES: dict[str, int] = {}
_MAX_SEEN_WEBHOOK_SIGNATURES = 10_000


def verify_url_threat_webhook_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    timestamp_header: str | None,
) -> None:
    """Verifies HMAC-SHA256 signature, 5-minute window, and replay dedup for inbound SOAR webhooks."""
    settings = get_settings()
    secret = _secret_str(getattr(settings, "URL_THREAT_WEBHOOK_SECRET", ""))
    if not secret:
        if settings.ENVIRONMENT in {"development", "testing", "sandbox"}:
            return
        raise ValidationException("URL_THREAT_WEBHOOK_SECRET is not configured.")

    if not signature_header or not timestamp_header:
        raise ValidationException("Missing webhook signature or timestamp header.")

    try:
        ts = int(timestamp_header)
    except ValueError as exc:
        raise ValidationException("Invalid webhook timestamp header.") from exc

    now_ts = int(time.time())
    window = settings.WEBHOOK_REPLAY_WINDOW_SECONDS
    if abs(now_ts - ts) > window:
        raise ValidationException("Webhook timestamp outside allowed replay window.")

    signed_payload = f"{ts}.".encode() + raw_body
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    provided = signature_header.removeprefix("sha256=").strip()
    if not hmac.compare_digest(expected, provided):
        raise ValidationException("Invalid webhook HMAC signature.")

    replay_key = hashlib.sha256(f"{ts}:{provided}".encode("utf-8")).hexdigest()
    expired = [k for k, exp in _SEEN_WEBHOOK_SIGNATURES.items() if exp < now_ts]
    for k in expired:
        _SEEN_WEBHOOK_SIGNATURES.pop(k, None)
    if replay_key in _SEEN_WEBHOOK_SIGNATURES:
        raise ValidationException("Duplicate webhook delivery rejected (replay detected).")
    if len(_SEEN_WEBHOOK_SIGNATURES) >= _MAX_SEEN_WEBHOOK_SIGNATURES:
        oldest_key = min(_SEEN_WEBHOOK_SIGNATURES, key=_SEEN_WEBHOOK_SIGNATURES.get)
        _SEEN_WEBHOOK_SIGNATURES.pop(oldest_key, None)
    _SEEN_WEBHOOK_SIGNATURES[replay_key] = now_ts + window


def _compute_heuristic_signals(url: str, redirect_chain: list[dict[str, Any]]) -> dict[str, Any]:
    """Extracts lexical, domain, and redirect-chain phishing/malware indicators."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    path_and_query = f"{parsed.path}?{parsed.query}".lower()
    indicators: list[str] = []
    score = 0

    if parsed.scheme == "http":
        score += 10
        indicators.append("Insecure HTTP scheme (no TLS)")

    if parsed.username or parsed.password or "@" in parsed.netloc:
        score += 30
        indicators.append("URL contains embedded userinfo (@) obfuscation")

    try:
        ipaddress.ip_address(host)
        score += 35
        indicators.append(f"Direct IP literal host ({host})")
    except ValueError:
        pass

    if "xn--" in host:
        score += 25
        indicators.append("Punycode / IDN homograph domain detected")

    labels = [part for part in host.split(".") if part]
    if len(labels) >= 4:
        score += 15
        indicators.append(f"Excessive subdomain depth ({len(labels)} labels)")

    tld = labels[-1] if labels else ""
    if tld in _SUSPICIOUS_TLDS:
        score += 20
        indicators.append(f"High-abuse TLD (.{tld})")

    if host in _URL_SHORTENERS:
        score += 15
        indicators.append(f"URL shortener obscures final destination ({host})")

    matched_paths = [kw for kw in _PHISHING_PATH_KEYWORDS if kw in path_and_query]
    if matched_paths:
        score += min(25, 10 * len(matched_paths))
        indicators.append(f"Credential/phishing path keywords: {', '.join(matched_paths[:4])}")

    root_domain = ".".join(labels[-2:]) if len(labels) >= 2 else host
    for brand in _BRAND_KEYWORDS:
        if brand in host and root_domain not in _OFFICIAL_DOMAINS:
            score += 35
            indicators.append(f"Potential brand impersonation ('{brand}' on {root_domain})")
            break

    if len(redirect_chain) >= 3:
        score += 15
        indicators.append(f"Multi-hop redirect chain ({len(redirect_chain)} hops)")

    if any(hop.get("ssrf_blocked") for hop in redirect_chain):
        score += 50
        indicators.append("Redirect chain attempts to reach private/reserved network (SSRF)")

    return {
        "heuristic_score": min(100, score),
        "indicators": indicators,
        "host": host,
        "root_domain": root_domain,
    }


async def _trace_url_and_extract_iocs(
    url: str, *, probe_live: bool = True
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    """SSRF-validates seed URL and redirect hops while extracting domain/IP IOCs."""
    settings = get_settings()
    redirect_chain: list[dict[str, Any]] = []
    domains: list[str] = []
    resolved_ips: list[str] = []

    current_url = url
    parsed = urlparse(current_url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if host:
        domains.append(host)
        try:
            infos = await asyncio.to_thread(
                socket.getaddrinfo,
                host,
                parsed.port or (443 if parsed.scheme == "https" else 80),
            )
            for item in infos:
                ip_val = str(item[4][0])
                if ip_val not in resolved_ips:
                    resolved_ips.append(ip_val)
        except OSError:
            pass

    if not probe_live or settings.ENVIRONMENT == "testing":
        return current_url, redirect_chain, {"domains": domains, "resolved_ips": resolved_ips}

    max_hops = max(1, int(getattr(settings, "URL_THREAT_MAX_REDIRECT_HOPS", 8)))
    try:
        async with create_safe_async_client(timeout=5.0) as client:
            for hop_idx in range(max_hops):
                try:
                    await validate_external_url(current_url, require_https=False)
                except SSRFBlockedException as exc:
                    redirect_chain.append(
                        {
                            "hop": hop_idx + 1,
                            "url": current_url,
                            "status_code": None,
                            "ssrf_blocked": True,
                            "reason": exc.message,
                        }
                    )
                    break

                resp = await client.head(current_url)
                hop_entry: dict[str, Any] = {
                    "hop": hop_idx + 1,
                    "url": current_url,
                    "status_code": resp.status_code,
                    "ssrf_blocked": False,
                }
                location = resp.headers.get("location")
                if resp.status_code in {301, 302, 303, 307, 308} and location:
                    next_url = urljoin(current_url, location)
                    hop_entry["location"] = next_url
                    redirect_chain.append(hop_entry)
                    next_host = (urlparse(next_url).hostname or "").lower().rstrip(".")
                    if next_host and next_host not in domains:
                        domains.append(next_host)
                    current_url = next_url
                else:
                    redirect_chain.append(hop_entry)
                    break
    except Exception as exc:
        logger.warning("URL live probe skipped/failed", extra={"url": url, "error": str(exc)})

    return current_url, redirect_chain, {"domains": domains, "resolved_ips": resolved_ips}


async def _query_nixguard_ai(
    *,
    url: str,
    final_url: str,
    iocs: dict[str, Any],
    indicators: list[str],
) -> dict[str, Any] | None:
    """Calls external NixGuard AI RAG/Threat endpoint when configured."""
    settings = get_settings()
    api_url = str(getattr(settings, "NIXGUARD_API_URL", "") or "").strip()
    api_key = _secret_str(getattr(settings, "NIXGUARD_API_KEY", ""))
    if not api_url or not api_key or settings.ENVIRONMENT == "testing":
        return None

    try:
        await validate_external_url(api_url, require_https=True)
        async with create_safe_async_client(timeout=12.0, require_https=True) as client:
            resp = await client.post(
                api_url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "url": url,
                    "final_url": final_url,
                    "iocs": iocs,
                    "indicators": indicators,
                },
            )
            if resp.status_code >= 400:
                logger.warning(
                    "NixGuard AI returned HTTP error", extra={"status": resp.status_code}
                )
                return None
            payload = resp.json()
            if isinstance(payload, dict):
                return {
                    "engine_used": "nixguard_ai",
                    "risk_score": int(payload.get("risk_score", 0)),
                    "verdict": str(payload.get("verdict", "SUSPICIOUS")).upper(),
                    "ai_summary": str(payload.get("summary") or payload.get("analysis") or ""),
                }
    except Exception as exc:
        logger.warning(
            "NixGuard AI enrichment failed; falling back to native AI", extra={"error": str(exc)}
        )
    return None


def _synthesize_native_verdict(
    *,
    url: str,
    final_url: str,
    heuristic_score: int,
    indicators: list[str],
    iocs: dict[str, Any],
) -> dict[str, Any]:
    """Deterministic native SocionAI threat synthesis from IOCs and heuristics."""
    if heuristic_score >= 75:
        verdict = "PHISHING"
        if any("malware" in ind.lower() or "ssrf" in ind.lower() for ind in indicators):
            verdict = "MALWARE" if heuristic_score >= 85 else "PHISHING"
    elif heuristic_score >= 40:
        verdict = "SUSPICIOUS"
    else:
        verdict = "SAFE"

    domains_str = ", ".join(iocs.get("domains", [])[:5]) or "none"
    ips_str = ", ".join(iocs.get("resolved_ips", [])[:5]) or "unresolved"
    if indicators:
        reasons = "; ".join(indicators[:4])
        summary = (
            f"Verdict: {verdict} (score {heuristic_score}/100). "
            f"Detected signals: {reasons}. "
            f"Final URL: {final_url}. Domains: {domains_str}. IPs: {ips_str}."
        )
    else:
        summary = (
            f"Verdict: SAFE (score {heuristic_score}/100). No phishing, brand-impersonation, "
            f"or suspicious redirect indicators detected for {url}. Domains: {domains_str}."
        )

    return {
        "engine_used": "socionai_native",
        "risk_score": heuristic_score,
        "verdict": verdict,
        "ai_summary": summary,
    }


def _score_to_severity(risk_score: int, verdict: str) -> str:
    if risk_score >= 85 or verdict in {"MALWARE"}:
        return "CRITICAL"
    if risk_score >= 65 or verdict in {"PHISHING"}:
        return "HIGH"
    if risk_score >= 35 or verdict == "SUSPICIOUS":
        return "MEDIUM"
    return "LOW"


async def _dispatch_soar_notifications(
    db: AsyncSession,
    *,
    analysis: UrlThreatAnalysis,
    actor: User | None,
    auto_escalate: bool,
) -> list[str]:
    """Routes HIGH/CRITICAL threats to SOC Events, Incidents, Slack, and Email."""
    settings = get_settings()
    notified: list[str] = []

    if analysis.severity not in {"HIGH", "CRITICAL"}:
        return notified

    sec_event = await security_audit_service.record_security_event(
        db,
        environment_key=analysis.environment_key,
        event_type="URL_THREAT_DETECTED",
        severity=analysis.severity,
        actor_user_id=actor.id if actor else None,
        organization_id=analysis.organization_id,
        details_json={
            "analysis_id": str(analysis.id),
            "submitted_url": analysis.submitted_url,
            "final_url": analysis.final_url,
            "verdict": analysis.verdict,
            "risk_score": analysis.risk_score,
            "engine_used": analysis.engine_used,
        },
    )
    analysis.security_event_id = sec_event.id
    notified.append("soc_security_event")

    threshold = int(getattr(settings, "URL_THREAT_AUTO_ESCALATE_MIN_SCORE", 75))
    if auto_escalate or analysis.risk_score >= threshold or analysis.severity == "CRITICAL":
        sev_enum = (
            IncidentSeverity.SEV1_CRITICAL.value
            if analysis.severity == "CRITICAL"
            else IncidentSeverity.SEV2_HIGH.value
        )
        inc, _ = await incidents_service.create_incident(
            db,
            dto_data={
                "environment_key": analysis.environment_key,
                "title": f"[{analysis.verdict}] Malicious URL detected ({analysis.risk_score}/100)",
                "summary": analysis.ai_summary[:2000],
                "severity": sev_enum,
                "category": IncidentCategory.SECURITY.value,
                "affected_service": "url_threat_soar",
                "dedup_key": f"url-threat:{analysis.normalized_url[:100]}",
                "is_public": False,
            },
            actor=actor,
        )
        analysis.related_incident_id = inc.id
        notified.append("platform_incident")

    slack_url = _secret_str(getattr(settings, "SOC_SLACK_WEBHOOK_URL", ""))
    if slack_url and settings.ENVIRONMENT != "testing":
        try:
            await validate_external_url(slack_url, require_https=True)
            async with create_safe_async_client(timeout=5.0, require_https=True) as client:
                await client.post(
                    slack_url,
                    json={
                        "text": (
                            f":rotating_light: *SocionAI SOC URL Threat Alert* ({analysis.severity})\n"
                            f"*Verdict:* {analysis.verdict} ({analysis.risk_score}/100)\n"
                            f"*URL:* `{analysis.submitted_url}`\n"
                            f"*Summary:* {analysis.ai_summary}"
                        )
                    },
                )
            notified.append("slack")
        except Exception as exc:
            logger.warning("Slack SOC webhook dispatch failed", extra={"error": str(exc)})

    alert_emails = [
        e.strip()
        for e in str(getattr(settings, "SOC_ALERT_EMAILS", "") or "").split(",")
        if e.strip()
    ]
    if alert_emails:
        email_service = EmailService()
        for recipient in alert_emails[:5]:
            try:
                await email_service.send_email(
                    EmailSendRequest(
                        to_email=recipient,
                        subject=f"[{analysis.severity}] URL Threat Alert: {analysis.verdict}",
                        text_body=(
                            f"URL: {analysis.submitted_url}\n"
                            f"Final URL: {analysis.final_url}\n"
                            f"Verdict: {analysis.verdict} ({analysis.risk_score}/100)\n"
                            f"Summary: {analysis.ai_summary}\n"
                        ),
                        html_body=f"<p><strong>{analysis.verdict}</strong> ({analysis.risk_score}/100)</p><p>{analysis.ai_summary}</p>",
                    ),
                    db=db,
                )
                if "email" not in notified:
                    notified.append("email")
            except Exception as exc:
                logger.warning("SOC alert email dispatch failed", extra={"error": str(exc)})

    return notified


async def analyze_url_threat(
    db: AsyncSession,
    *,
    url: str,
    environment_key: str | None = None,
    organization_id: uuid.UUID | None = None,
    source_channel: str = "manual",
    engine_mode: str = "hybrid",
    auto_escalate: bool = True,
    probe_live: bool = True,
    actor: User | None = None,
) -> UrlThreatAnalysis:
    """Executes SSRF-safe URL phishing/threat analysis, IOC extraction, and SOAR routing."""
    settings = get_settings()
    env_key = (environment_key or settings.ENVIRONMENT or "DEV").upper()[:16]
    raw_url = url.strip()
    if not raw_url:
        raise ValidationException("URL is required for threat analysis.")
    if "://" not in raw_url:
        raw_url = f"https://{raw_url}"

    try:
        normalized_url = await validate_external_url(raw_url, require_https=False)
    except SSRFBlockedException as exc:
        raise ValidationException(f"URL rejected by SSRF safety policy: {exc.message}") from exc

    final_url, redirect_chain, base_iocs = await _trace_url_and_extract_iocs(
        normalized_url, probe_live=probe_live
    )
    heuristics = _compute_heuristic_signals(final_url, redirect_chain)

    ai_result: dict[str, Any] | None = None
    if engine_mode in {"hybrid", "nixguard_ai"}:
        ai_result = await _query_nixguard_ai(
            url=normalized_url,
            final_url=final_url,
            iocs=base_iocs,
            indicators=heuristics["indicators"],
        )
    if ai_result is None:
        ai_result = _synthesize_native_verdict(
            url=normalized_url,
            final_url=final_url,
            heuristic_score=heuristics["heuristic_score"],
            indicators=heuristics["indicators"],
            iocs=base_iocs,
        )

    risk_score = max(0, min(100, int(ai_result["risk_score"])))
    verdict = str(ai_result["verdict"]).upper()
    severity = _score_to_severity(risk_score, verdict)

    iocs_payload = redact_sensitive_dict(
        {
            **base_iocs,
            "host": heuristics["host"],
            "root_domain": heuristics["root_domain"],
            "indicators": heuristics["indicators"],
        }
    )

    row = UrlThreatAnalysis(
        id=uuid.uuid4(),
        environment_key=env_key,
        organization_id=organization_id,
        submitted_url=raw_url,
        normalized_url=normalized_url,
        final_url=final_url,
        source_channel=source_channel,
        engine_mode=engine_mode,
        engine_used=ai_result["engine_used"],
        verdict=verdict,
        severity=severity,
        risk_score=risk_score,
        ai_summary=ai_result["ai_summary"],
        redirect_chain_json=redirect_chain,
        iocs_json=iocs_payload,
        notified_channels_json=[],
        status="COMPLETED",
        created_by_user_id=actor.id if actor else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    await db.flush()

    notified = await _dispatch_soar_notifications(
        db, analysis=row, actor=actor, auto_escalate=auto_escalate
    )
    row.notified_channels_json = notified
    await db.commit()
    await db.refresh(row)
    return row


async def list_url_threat_analyses(
    db: AsyncSession,
    *,
    params: ListQueryParams,
    organization_id: uuid.UUID | None = None,
    severity: str | None = None,
    verdict: str | None = None,
) -> tuple[list[UrlThreatAnalysis], PaginationMeta]:
    """Paginated list of URL threat analyses using shared pagination primitives."""
    stmt = select(UrlThreatAnalysis)
    if organization_id is not None:
        stmt = stmt.where(UrlThreatAnalysis.organization_id == organization_id)
    if severity:
        stmt = stmt.where(UrlThreatAnalysis.severity == severity.upper())
    if verdict:
        stmt = stmt.where(UrlThreatAnalysis.verdict == verdict.upper())
    if params.search:
        pattern = f"%{params.search.strip()}%"
        stmt = stmt.where(
            UrlThreatAnalysis.submitted_url.ilike(pattern)
            | UrlThreatAnalysis.ai_summary.ilike(pattern)
        )

    return await paginate_select(
        db,
        stmt,
        params=params,
        sort_columns={
            "created_at": UrlThreatAnalysis.created_at,
            "risk_score": UrlThreatAnalysis.risk_score,
            "severity": UrlThreatAnalysis.severity,
            "verdict": UrlThreatAnalysis.verdict,
        },
        default_sort="created_at",
        default_order="desc",
    )


async def get_url_threat_analysis(
    db: AsyncSession,
    *,
    scan_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> UrlThreatAnalysis:
    stmt = select(UrlThreatAnalysis).where(UrlThreatAnalysis.id == scan_id)
    if organization_id is not None:
        stmt = stmt.where(UrlThreatAnalysis.organization_id == organization_id)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("UrlThreatAnalysis", str(scan_id))
    return row


async def escalate_url_threat_to_incident(
    db: AsyncSession,
    *,
    scan_id: uuid.UUID,
    actor: User,
) -> dict[str, Any]:
    """Escalates an existing URL threat scan into a formal PlatformIncident."""
    analysis = await get_url_threat_analysis(db, scan_id=scan_id)
    if analysis.related_incident_id is not None:
        return {
            "scan_id": str(analysis.id),
            "incident_id": str(analysis.related_incident_id),
            "already_escalated": True,
        }

    sev = (
        IncidentSeverity.SEV1_CRITICAL.value
        if analysis.severity == "CRITICAL"
        else IncidentSeverity.SEV2_HIGH.value
    )
    inc, deduplicated = await incidents_service.create_incident(
        db,
        dto_data={
            "environment_key": analysis.environment_key,
            "title": f"[{analysis.verdict}] Escalated URL Threat ({analysis.risk_score}/100)",
            "summary": analysis.ai_summary[:2000],
            "severity": sev,
            "category": IncidentCategory.SECURITY.value,
            "affected_service": "url_threat_soar",
            "dedup_key": f"url-threat:{analysis.normalized_url[:100]}",
            "is_public": False,
        },
        actor=actor,
    )
    analysis.related_incident_id = inc.id
    if "platform_incident" not in analysis.notified_channels_json:
        analysis.notified_channels_json = [*analysis.notified_channels_json, "platform_incident"]
    await db.commit()
    return {
        "scan_id": str(analysis.id),
        "incident_id": str(inc.id),
        "incident_number": inc.incident_number,
        "deduplicated": deduplicated,
        "already_escalated": False,
    }
