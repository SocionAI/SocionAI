"""
Strict Domain Validators & Policy Guardrails for Meta WhatsApp Business Platform (Cloud API v25.0).
Enforces E.164 phone format, 6-digit registration PIN syntax, official media MIME/size caps,
24-hour Customer Service Window vs pre-approved template rules (preventing error 131047),
interactive buttons/lists bounds, opt-in consent & STOP keyword opt-outs, and 422 unsupported guards.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import status

from app.core.exceptions import BasePlatformException, ValidationException
from app.core.ssrf import validate_external_url, validate_external_url_sync

WHATSAPP_SCOPE_MANAGEMENT = "whatsapp_business_management"
WHATSAPP_SCOPE_MESSAGING = "whatsapp_business_messaging"
WHATSAPP_SCOPE_BUSINESS = "business_management"
WHATSAPP_DEFAULT_SCOPES: list[str] = [
    WHATSAPP_SCOPE_MANAGEMENT,
    WHATSAPP_SCOPE_MESSAGING,
]
WHATSAPP_EMBEDDED_SIGNUP_SCOPES: list[str] = [
    WHATSAPP_SCOPE_MANAGEMENT,
    WHATSAPP_SCOPE_MESSAGING,
    WHATSAPP_SCOPE_BUSINESS,
]

# Official Meta Cloud API media byte & MIME caps
WHATSAPP_MEDIA_LIMITS: dict[str, dict[str, Any]] = {
    "IMAGE": {
        "max_bytes": 5 * 1024 * 1024,  # 5 MB
        "mime_types": {"image/jpeg", "image/png"},
    },
    "VIDEO": {
        "max_bytes": 16 * 1024 * 1024,  # 16 MB
        "mime_types": {"video/mp4", "video/3gpp"},
    },
    "AUDIO": {
        "max_bytes": 16 * 1024 * 1024,  # 16 MB
        "mime_types": {
            "audio/aac",
            "audio/amr",
            "audio/mpeg",
            "audio/mp4",
            "audio/ogg",
            "audio/opus",
        },
    },
    "DOCUMENT": {
        "max_bytes": 100 * 1024 * 1024,  # 100 MB
        "mime_types": {
            "text/plain",
            "application/pdf",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.ms-powerpoint",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        },
    },
    "STICKER": {
        "max_bytes": 500 * 1024,  # 100 KB static / 500 KB animated webp
        "static_max_bytes": 100 * 1024,
        "mime_types": {"image/webp"},
    },
}

E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")
PIN_RE = re.compile(r"^\d{6}$")
TEMPLATE_NAME_RE = re.compile(r"^[a-z0-9_]{1,512}$")
OPT_OUT_KEYWORDS = frozenset({"STOP", "UNSUBSCRIBE", "CANCEL", "END", "QUIT", "STOPALL"})
OPT_IN_KEYWORDS = frozenset({"START", "SUBSCRIBE", "YES", "UNSTOP"})

UNSUPPORTED_OPERATIONS: dict[str, str] = {
    "messages.send_freeform_outside_24h": (
        "Unsolicited free-form or interactive messages outside an active 24-hour Customer Service "
        "Window violate WhatsApp policy and fail with Meta Cloud API error 131047. Send an APPROVED "
        "message template instead."
    ),
    "accounts.personal_consumer": (
        "Standard personal WhatsApp Messenger consumer accounts cannot be connected to Cloud API. "
        "Onboard a verified WhatsApp Business Account (WABA) or supported Coexistence number."
    ),
    "messaging.personal_group_broadcast": (
        "WhatsApp Cloud API does not support creating, enumerating, or broadcasting to consumer "
        "WhatsApp groups."
    ),
    "analytics.conversation_analytics_legacy": (
        "Legacy WABA 'conversation_analytics' was deprecated and sunsetted in favor of per-message "
        "'pricing_analytics'."
    ),
}

# Representative default market rates (USD) for two-phase prepaid wallet estimation
DEFAULT_ESTIMATED_MESSAGE_COST_USD: dict[str, Decimal] = {
    "MARKETING": Decimal("0.025000"),
    "UTILITY": Decimal("0.008000"),
    "AUTHENTICATION": Decimal("0.012000"),
    "SERVICE": Decimal("0.000000"),
    "FREE_ENTRY_POINT": Decimal("0.000000"),
}


class UnsupportedWhatsAppOperationError(BasePlatformException):
    """Raised with HTTP 422 when caller requests a disallowed or nonexistent Cloud API action."""

    def __init__(self, operation_key: str, reason: str | None = None):
        msg = reason or UNSUPPORTED_OPERATIONS.get(
            operation_key,
            f"WhatsApp Cloud API operation '{operation_key}' is unsupported.",
        )
        super().__init__(
            message=msg,
            code="UNSUPPORTED_PROVIDER_OPERATION",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"provider_key": "whatsapp_business", "operation_key": operation_key},
        )


def raise_unsupported_whatsapp_operation(operation_key: str) -> None:
    raise UnsupportedWhatsAppOperationError(operation_key)


def normalize_e164_phone(raw_phone: str) -> str:
    """Normalizes and strictly validates an E.164 phone number (+country + subscriber digits)."""
    cleaned = re.sub(r"[\s\-\(\)]+", "", (raw_phone or "").strip())
    if cleaned and not cleaned.startswith("+") and cleaned.isdigit():
        cleaned = f"+{cleaned}"
    if not E164_RE.match(cleaned):
        raise ValidationException(
            "Phone number must be valid E.164 format (e.g. '+15550199001', 7–15 digits)."
        )
    return cleaned


def validate_two_step_pin(pin: str) -> str:
    """Validates Cloud API /register 6-digit two-step verification PIN without logging its value."""
    normalized = (pin or "").strip()
    if not PIN_RE.match(normalized):
        raise ValidationException("Two-step verification PIN must be exactly 6 numeric digits.")
    return normalized


def mask_sensitive_pin(text: str, pin: str | None = None) -> str:
    """Ensures 6-digit registration PINs never leak in error or log messages."""
    out = text or ""
    if pin and pin in out:
        out = out.replace(pin, "******")
    out = re.sub(r'("pin"\s*:\s*")\d{6}(")', r"\1******\2", out)
    return out


def has_required_whatsapp_scopes(
    granted_scopes: list[str] | set[str],
    required_scopes: list[str],
) -> bool:
    granted = {str(s).strip() for s in granted_scopes if s}
    return all(req in granted for req in required_scopes)


def validate_whatsapp_media_constraints(
    *,
    media_kind: str,
    mime_type: str,
    byte_length: int,
    is_animated_sticker: bool = False,
) -> tuple[str, str]:
    kind = (media_kind or "").strip().upper()
    cfg = WHATSAPP_MEDIA_LIMITS.get(kind)
    if cfg is None:
        raise ValidationException(
            f"Unsupported WhatsApp media_kind '{media_kind}'. "
            "Must be IMAGE, VIDEO, AUDIO, DOCUMENT, or STICKER."
        )
    norm_mime = (mime_type or "").split(";", 1)[0].strip().lower()
    if norm_mime not in cfg["mime_types"]:
        raise ValidationException(
            f"MIME type '{mime_type}' is not supported for WhatsApp {kind} media."
        )
    max_bytes = (
        int(cfg["static_max_bytes"])
        if kind == "STICKER" and not is_animated_sticker
        else int(cfg["max_bytes"])
    )
    if byte_length <= 0 or byte_length > max_bytes:
        raise ValidationException(
            f"WhatsApp {kind} payload size {byte_length} bytes exceeds limit ({max_bytes} bytes)."
        )
    return kind, norm_mime


async def validate_whatsapp_external_url(url: str, *, allow_local_mock: bool = False) -> str:
    candidate = (url or "").strip()
    if allow_local_mock:
        validate_external_url_sync(candidate, require_https=False, resolve_dns=False)
        return candidate
    await validate_external_url(candidate)
    return candidate


def is_customer_service_window_open(
    window_expires_at: datetime | None,
    *,
    now: datetime | None = None,
) -> bool:
    if window_expires_at is None:
        return False
    ref = now or datetime.now(timezone.utc)
    exp = (
        window_expires_at.replace(tzinfo=timezone.utc)
        if window_expires_at.tzinfo is None
        else window_expires_at
    )
    return exp > ref


def is_free_entry_point_active(
    free_entry_point_expires_at: datetime | None,
    *,
    now: datetime | None = None,
) -> bool:
    if free_entry_point_expires_at is None:
        return False
    ref = now or datetime.now(timezone.utc)
    exp = (
        free_entry_point_expires_at.replace(tzinfo=timezone.utc)
        if free_entry_point_expires_at.tzinfo is None
        else free_entry_point_expires_at
    )
    return exp > ref


def compute_window_deadlines(
    inbound_at: datetime,
    *,
    has_referral_fep: bool = False,
) -> tuple[datetime, datetime | None]:
    ts = inbound_at.replace(tzinfo=timezone.utc) if inbound_at.tzinfo is None else inbound_at
    csw_expires = ts + timedelta(hours=24)
    fep_expires = ts + timedelta(hours=72) if has_referral_fep else None
    return csw_expires, fep_expires


def validate_interactive_payload(interactive: dict[str, Any]) -> dict[str, Any]:
    """Enforces Meta Cloud API bounds on Reply Buttons (<=3, 20ch), Lists (<=10 rows), and Flows."""
    if not isinstance(interactive, dict) or not interactive:
        raise ValidationException("Interactive message payload must be a non-empty JSON object.")
    kind = str(interactive.get("type") or "").strip().lower()
    if kind not in {"button", "list", "cta_url", "flow"}:
        raise ValidationException(
            "Interactive message type must be 'button', 'list', 'cta_url', or 'flow'."
        )
    action = interactive.get("action")
    if not isinstance(action, dict):
        raise ValidationException("Interactive payload must define an 'action' object.")

    if kind == "button":
        buttons = action.get("buttons") or []
        if not isinstance(buttons, list) or not (1 <= len(buttons) <= 3):
            raise ValidationException(
                "WhatsApp Reply Buttons interactive message requires 1 to 3 buttons."
            )
        for btn in buttons:
            reply = btn.get("reply") if isinstance(btn, dict) else None
            title = str((reply or {}).get("title") or "").strip()
            if not title or len(title) > 20:
                raise ValidationException(
                    "Each WhatsApp Reply Button title must be 1 to 20 characters."
                )

    elif kind == "list":
        btn_label = str(action.get("button") or "").strip()
        if not btn_label or len(btn_label) > 20:
            raise ValidationException("Interactive list button label must be 1 to 20 characters.")
        sections = action.get("sections") or []
        if not isinstance(sections, list) or not (1 <= len(sections) <= 10):
            raise ValidationException("Interactive list supports 1 to 10 sections.")
        total_rows = 0
        for sec in sections:
            rows = sec.get("rows") if isinstance(sec, dict) else []
            if not isinstance(rows, list) or not rows:
                raise ValidationException("Each interactive list section requires at least 1 row.")
            total_rows += len(rows)
            for row in rows:
                rtitle = str((row or {}).get("title") or "").strip()
                if not rtitle or len(rtitle) > 24:
                    raise ValidationException("List row title must be 1 to 24 characters.")
        if total_rows > 10:
            raise ValidationException(
                f"Interactive list permits at most 10 rows combined across sections (got {total_rows})."
            )

    elif kind == "flow":
        params = action.get("parameters") if isinstance(action.get("parameters"), dict) else {}
        if not (params.get("flow_id") or params.get("flow_name")):
            raise ValidationException(
                "Interactive WhatsApp Flow requires 'flow_id' or 'flow_name'."
            )

    return interactive


def validate_template_definition(
    *,
    name: str,
    language: str,
    category: str,
    body_text: str,
    footer_text: str | None = None,
    components: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    norm_name = (name or "").strip().lower()
    if not TEMPLATE_NAME_RE.match(norm_name):
        raise ValidationException(
            "Template name must match Meta slug syntax: lowercase alphanumeric & underscore only (max 512 chars)."
        )
    norm_lang = (language or "en_US").strip()
    if not re.match(r"^[a-z]{2}(_[A-Z]{2})?$", norm_lang):
        raise ValidationException(
            "Template language must be Meta locale code (e.g. 'en_US', 'es')."
        )
    norm_cat = (category or "").strip().upper()
    if norm_cat not in {"MARKETING", "UTILITY", "AUTHENTICATION"}:
        raise ValidationException(
            "Template category must be 'MARKETING', 'UTILITY', or 'AUTHENTICATION'."
        )
    body = (body_text or "").strip()
    if not body or len(body) > 1024:
        raise ValidationException("Template body_text must be 1 to 1024 characters.")
    if footer_text is not None and len(footer_text.strip()) > 60:
        raise ValidationException("Template footer_text must be at most 60 characters.")

    variables = sorted(set(re.findall(r"\{\{([^}]+)\}\}", body)))
    built_components = list(components or [])
    if not any(
        str(c.get("type", "")).upper() == "BODY" for c in built_components if isinstance(c, dict)
    ):
        built_components.append({"type": "BODY", "text": body})
    if footer_text and not any(
        str(c.get("type", "")).upper() == "FOOTER" for c in built_components if isinstance(c, dict)
    ):
        built_components.append({"type": "FOOTER", "text": footer_text.strip()})

    return {
        "name": norm_name,
        "language": norm_lang,
        "category": norm_cat,
        "body_text": body,
        "footer_text": footer_text.strip() if footer_text else None,
        "components": built_components,
        "variable_names": variables,
    }


def detect_inbound_consent_keyword(text: str | None) -> str | None:
    """Detects standardized STOP/UNSUBSCRIBE opt-out or START/YES opt-in keywords."""
    token = re.sub(r"[^A-Za-z]+", "", (text or "").strip()).upper()
    if token in OPT_OUT_KEYWORDS:
        return "OPTED_OUT"
    if token in OPT_IN_KEYWORDS:
        return "OPTED_IN"
    return None


def estimate_message_cost_usd(
    pricing_category: str,
    *,
    within_free_entry_point: bool = False,
    within_csw: bool = False,
) -> Decimal:
    if within_free_entry_point:
        return Decimal("0.000000")
    cat = (pricing_category or "UTILITY").upper()
    if cat == "SERVICE" and within_csw:
        return Decimal("0.000000")
    return DEFAULT_ESTIMATED_MESSAGE_COST_USD.get(cat, Decimal("0.008000"))
