"""Input validation, PII masking, duplicate detection, and provider honesty helpers for CRM."""

from __future__ import annotations

import ipaddress
import re
from typing import Any
from urllib.parse import urlparse

from app.core.exceptions import ValidationException

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


def normalize_email(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValidationException(f"Invalid email address format: {value}")
    return cleaned


def normalize_phone_e164(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"[\s\-().]", "", value.strip())
    if not cleaned.startswith("+"):
        cleaned = f"+{cleaned}"
    if not _E164_RE.match(cleaned):
        raise ValidationException(f"Invalid E.164 phone number: {value}")
    return cleaned


def slugify_tag(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if not slug:
        raise ValidationException("Tag name must contain alphanumeric characters.")
    return slug[:80]


def validate_safe_https_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValidationException("Website URL must be a valid HTTP/HTTPS URL.")
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise ValidationException("Internal or loopback URLs are prohibited.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValidationException("Private or link-local IP addresses are prohibited.")
    except ValueError:
        pass
    return url.strip()


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    prefix = local[0] if local else "*"
    return f"{prefix}***@{domain}"


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    if len(phone) <= 4:
        return "***"
    return f"{phone[:3]}****{phone[-3:]}"


def redact_contact_pii(data: dict[str, Any], *, allow_pii: bool) -> dict[str, Any]:
    if allow_pii:
        data["pii_redacted"] = False
        return data
    data["email"] = mask_email(data.get("email"))
    data["secondary_emails_json"] = [
        mask_email(e) for e in data.get("secondary_emails_json", []) if e
    ]
    data["phone_e164"] = mask_phone(data.get("phone_e164"))
    data["secondary_phones_json"] = [
        mask_phone(p) for p in data.get("secondary_phones_json", []) if p
    ]
    data["address_line1"] = "[REDACTED]" if data.get("address_line1") else None
    data["postal_code"] = None
    data["pii_redacted"] = True
    return data


def redact_lead_pii(data: dict[str, Any], *, allow_pii: bool) -> dict[str, Any]:
    if allow_pii:
        data["pii_redacted"] = False
        return data
    data["email"] = mask_email(data.get("email"))
    data["phone_e164"] = mask_phone(data.get("phone_e164"))
    data["pii_redacted"] = True
    return data


def source_capability_status(channel_type: str) -> str:
    """Honest provider capability declaration for lead sources."""
    if channel_type in {"FACEBOOK_LEAD_FORM", "INSTAGRAM_LEAD_FORM"}:
        return "REQUIRES_META_LEADS_ACCESS"
    if channel_type == "GOOGLE_ADS":
        return "CONVERSION_ATTRIBUTION_ONLY"
    if channel_type == "GBP":
        return "INTERACTION_ATTRIBUTION_ONLY"
    return "AVAILABLE"
