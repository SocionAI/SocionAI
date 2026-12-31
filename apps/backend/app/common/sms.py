"""
SMS Transport Port, Sandbox Capture, Live Provider Adapters (Twilio / MSG91) & Audit Logger.

Security Guarantees:
- Zero OTP plaintext persisted in logs or SmsDeliveryLog.
- Phone numbers masked before logging or returning to clients.
- DEV/testing/sandbox environments strictly enforce SandboxSmsAdapter (no external network calls).
- Production startup guard forbids sandbox_capture SMS transport.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.logging import get_logger

logger = get_logger("socionai.common.sms")

_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")
_OTP_REDACT_RE = re.compile(r"\b\d{6}\b")

# In-memory bounded capture store used ONLY in DEV/testing/sandbox for automated verification.
_SANDBOX_SMS_OUTBOX: list[dict[str, Any]] = []
_SANDBOX_OUTBOX_MAX = 200


def normalize_e164(raw_phone: str) -> str:
    """Normalizes and validates a phone number strictly as E.164 (+<country><number>)."""
    cleaned = re.sub(r"[\s\-()]", "", (raw_phone or "").strip())
    if not _E164_RE.match(cleaned):
        raise ValidationException(
            "Enter a valid mobile number in international E.164 format (e.g. +919876543210)."
        )
    return cleaned


def mask_phone_e164(phone_e164: str | None) -> str:
    """Returns a privacy-safe masked phone representation such as +91******3210."""
    if not phone_e164:
        return "***"
    digits = phone_e164.strip()
    if len(digits) <= 6:
        return digits[:2] + "****"
    return f"{digits[:3]}{'*' * max(2, len(digits) - 7)}{digits[-4:]}"


def redact_otp_from_text(text: str) -> str:
    """Removes any 6-digit OTP sequence before writing logs or audit rows."""
    return _OTP_REDACT_RE.sub("******", text)


@dataclass
class SmsSendRequest:
    to_e164: str
    message_body: str
    category: str = "OTP_MOBILE_VERIFICATION"
    template_key: str = "otp_mobile"
    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class SmsSendResult:
    provider_key: str
    external_message_id: str
    status: str
    sanitized_error: str | None = None


class SmsAdapterPort(Protocol):
    provider_key: str

    async def send(self, *, to_e164: str, message_body: str, metadata: dict[str, Any]) -> SmsSendResult: ...


class SandboxSmsAdapter:
    """Deterministic zero-cost SMS adapter for DEV, automated tests, and sandbox."""

    provider_key = "sandbox_capture"

    async def send(
        self, *, to_e164: str, message_body: str, metadata: dict[str, Any]
    ) -> SmsSendResult:
        settings = get_settings()
        if settings.ENVIRONMENT == "production":
            raise BasePlatformException(
                "Sandbox SMS adapter is forbidden in production.",
                code="SMS_PROVIDER_MISCONFIGURED",
                status_code=503,
            )
        msg_id = f"sbx_sms_{uuid.uuid4().hex[:16]}"
        entry = {
            "id": msg_id,
            "to_e164": to_e164,
            "masked_phone": mask_phone_e164(to_e164),
            "body": message_body,
            "metadata": metadata,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
        _SANDBOX_SMS_OUTBOX.append(entry)
        if len(_SANDBOX_SMS_OUTBOX) > _SANDBOX_OUTBOX_MAX:
            del _SANDBOX_SMS_OUTBOX[0 : len(_SANDBOX_SMS_OUTBOX) - _SANDBOX_OUTBOX_MAX]
        logger.info(
            "Captured sandbox SMS id=%s to=%s category=%s",
            msg_id,
            mask_phone_e164(to_e164),
            metadata.get("category", "GENERAL"),
        )
        return SmsSendResult(
            provider_key=self.provider_key,
            external_message_id=msg_id,
            status="CAPTURED",
        )


class TwilioSmsAdapter:
    """Twilio REST API adapter (live environments only)."""

    provider_key = "twilio"

    def __init__(
        self,
        *,
        account_sid: str,
        auth_token: str,
        from_number: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number
        self._transport = transport

    async def send(
        self, *, to_e164: str, message_body: str, metadata: dict[str, Any]
    ) -> SmsSendResult:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        try:
            async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
                response = await client.post(
                    url,
                    auth=(self.account_sid, self.auth_token),
                    data={"To": to_e164, "From": self.from_number, "Body": message_body},
                )
        except httpx.HTTPError as exc:
            return SmsSendResult(
                provider_key=self.provider_key,
                external_message_id=f"err_{uuid.uuid4().hex[:12]}",
                status="FAILED",
                sanitized_error=f"SMS transport error ({type(exc).__name__})",
            )

        if response.status_code >= 400:
            return SmsSendResult(
                provider_key=self.provider_key,
                external_message_id=f"err_{uuid.uuid4().hex[:12]}",
                status="FAILED",
                sanitized_error=f"Twilio rejected SMS (HTTP {response.status_code})",
            )

        payload = response.json()
        return SmsSendResult(
            provider_key=self.provider_key,
            external_message_id=str(payload.get("sid") or f"tw_{uuid.uuid4().hex[:12]}"),
            status="SENT",
        )


class Msg91SmsAdapter:
    """MSG91 OTP/Transactional SMS adapter (live environments only, India/DLT compliant)."""

    provider_key = "msg91"

    def __init__(
        self,
        *,
        auth_key: str,
        sender_id: str,
        template_id: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.auth_key = auth_key
        self.sender_id = sender_id
        self.template_id = template_id
        self._transport = transport

    async def send(
        self, *, to_e164: str, message_body: str, metadata: dict[str, Any]
    ) -> SmsSendResult:
        mobile_digits = to_e164.lstrip("+")
        try:
            async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
                response = await client.post(
                    "https://control.msg91.com/api/v5/flow/",
                    headers={"authkey": self.auth_key, "Content-Type": "application/json"},
                    json={
                        "template_id": self.template_id,
                        "sender": self.sender_id,
                        "short_url": "0",
                        "recipients": [
                            {
                                "mobiles": mobile_digits,
                                "otp": metadata.get("otp_code", ""),
                                "minutes": str(metadata.get("expires_minutes", 10)),
                            }
                        ],
                    },
                )
        except httpx.HTTPError as exc:
            return SmsSendResult(
                provider_key=self.provider_key,
                external_message_id=f"err_{uuid.uuid4().hex[:12]}",
                status="FAILED",
                sanitized_error=f"SMS transport error ({type(exc).__name__})",
            )

        if response.status_code >= 400:
            return SmsSendResult(
                provider_key=self.provider_key,
                external_message_id=f"err_{uuid.uuid4().hex[:12]}",
                status="FAILED",
                sanitized_error=f"MSG91 rejected SMS (HTTP {response.status_code})",
            )
        payload = response.json()
        return SmsSendResult(
            provider_key=self.provider_key,
            external_message_id=str(payload.get("request_id") or f"msg91_{uuid.uuid4().hex[:12]}"),
            status="SENT",
        )


def resolve_sms_adapter() -> SmsAdapterPort:
    settings = get_settings()
    if settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in {
        "development",
        "testing",
        "sandbox",
    }:
        return SandboxSmsAdapter()

    provider = settings.SMS_PROVIDER.lower()
    if provider == "twilio":
        sid = settings.TWILIO_ACCOUNT_SID.strip()
        token = settings.TWILIO_AUTH_TOKEN.get_secret_value().strip()
        sender = settings.TWILIO_FROM_NUMBER.strip()
        if sid and token and sender:
            return TwilioSmsAdapter(account_sid=sid, auth_token=token, from_number=sender)
    elif provider == "msg91":
        key = settings.MSG91_AUTH_KEY.get_secret_value().strip()
        sender = settings.MSG91_SENDER_ID.strip()
        template_id = settings.MSG91_OTP_TEMPLATE_ID.strip()
        if key and sender and template_id:
            return Msg91SmsAdapter(auth_key=key, sender_id=sender, template_id=template_id)

    raise BasePlatformException(
        "SMS verification provider is not configured for this environment.",
        code="SMS_PROVIDER_UNAVAILABLE",
        status_code=503,
    )


async def resolve_sms_adapter_with_db(db: AsyncSession) -> SmsAdapterPort:
    """
    Resolves SMS adapter from environment settings first, then falls back to the Admin
    AES-256-GCM encrypted service-connections vault (`twilio_sms` / `msg91_sms`, LIVE & enabled).
    Enforces SandboxSmsAdapter in DEV/testing/sandbox environments.
    """
    settings = get_settings()
    if settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in {
        "development",
        "testing",
        "sandbox",
    }:
        return SandboxSmsAdapter()

    try:
        return resolve_sms_adapter()
    except BasePlatformException as exc:
        if exc.code != "SMS_PROVIDER_UNAVAILABLE":
            raise

    from app.modules.integrations.setup_service import get_sms_service_credentials

    preferred = settings.SMS_PROVIDER.lower() if settings.SMS_PROVIDER in {"twilio", "msg91"} else None
    prov_name, creds = await get_sms_service_credentials(db, preferred)
    if not prov_name:
        prov_name, creds = await get_sms_service_credentials(db, None)

    if prov_name == "twilio":
        return TwilioSmsAdapter(
            account_sid=creds["account_sid"],
            auth_token=creds["auth_token"],
            from_number=creds["from_number"],
        )
    if prov_name == "msg91":
        return Msg91SmsAdapter(
            auth_key=creds["auth_key"],
            sender_id=creds["sender_id"],
            template_id=creds["template_id"],
        )

    raise BasePlatformException(
        "SMS verification provider is not configured in env or Admin vault.",
        code="SMS_PROVIDER_UNAVAILABLE",
        status_code=503,
    )


def get_sandbox_sms_outbox() -> list[dict[str, Any]]:
    """Test-only helper returning captured sandbox SMS rows (never allowed in production)."""
    settings = get_settings()
    if settings.ENVIRONMENT == "production":
        return []
    return list(_SANDBOX_SMS_OUTBOX)


def clear_sandbox_sms_outbox() -> None:
    _SANDBOX_SMS_OUTBOX.clear()


class SmsService:
    """Dispatches SMS messages via configured adapter and persists sanitized audit logs."""

    @staticmethod
    async def send_sms(db: AsyncSession, req: SmsSendRequest) -> SmsSendResult:
        from app.modules.identity.verification_models import SmsDeliveryLog

        to_e164 = normalize_e164(req.to_e164)
        adapter = await resolve_sms_adapter_with_db(db)
        send_meta = {**req.metadata, "category": req.category}
        result = await adapter.send(
            to_e164=to_e164,
            message_body=req.message_body,
            metadata=send_meta,
        )

        # Strip sensitive OTP value before persisting audit metadata.
        sanitized_meta = {
            k: v
            for k, v in req.metadata.items()
            if k.lower() not in {"otp", "otp_code", "code", "token", "secret"}
        }
        now = datetime.now(timezone.utc)
        db.add(
            SmsDeliveryLog(
                id=uuid.uuid4(),
                organization_id=req.organization_id,
                user_id=req.user_id,
                recipient_phone_masked=mask_phone_e164(to_e164),
                category=req.category,
                template_key=req.template_key,
                provider_key=result.provider_key,
                external_message_id=result.external_message_id,
                delivery_status=result.status,
                sanitized_error=result.sanitized_error,
                metadata_json=sanitized_meta,
                sent_at=now if result.status in {"SENT", "CAPTURED"} else None,
            )
        )
        await db.flush()
        logger.info(
            "SMS dispatch status=%s provider=%s to=%s category=%s preview=%s",
            result.status,
            result.provider_key,
            mask_phone_e164(to_e164),
            req.category,
            redact_otp_from_text(req.message_body)[:64],
        )
        return result
