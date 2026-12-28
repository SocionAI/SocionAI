"""
Unified Platform Email Service & Template Renderer.
Supports DEV SMTP Capture Server / Mailpit (:1025 / :8025), QA SMTP Relay,
PROD SMTP Provider, and safe Sandbox no-op mode without ever leaking raw OTPs in logs.
"""

from __future__ import annotations

import asyncio
import html
import ipaddress
import re
import smtplib
import socket
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("SocionAI.email")


class _CaptureTransportRefused(ValueError):
    """A sandbox transport must never fall back to an external SMTP relay."""


def _capture_address(host: str, port: int) -> str:
    """Resolve an approved capture host once and pin the SMTP connection to it."""
    name = host.lower().rstrip(".").strip("[]")
    local = name in {"localhost", "127.0.0.1", "::1"}
    container = name in {"mailpit", "dev-mail"} or bool(
        re.fullmatch(r"socionai-e2e-[0-9a-f]{32}-mail", name)
    )
    if not local and not container:
        raise _CaptureTransportRefused
    addresses = socket.getaddrinfo(name, port, type=socket.SOCK_STREAM)
    private_networks = (
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
        ipaddress.ip_network("fc00::/7"),
    )
    pinned: list[str] = []
    for address in addresses:
        value = address[4][0]
        ip = ipaddress.ip_address(value)
        if not ip.is_loopback and (
            local
            or not any(
                ip.version == network.version and ip in network for network in private_networks
            )
        ):
            raise _CaptureTransportRefused
        pinned.append(value)
    if not pinned:
        raise _CaptureTransportRefused
    # The native capture server binds IPv4; retain IPv6-only capture support.
    return min(pinned, key=lambda value: ipaddress.ip_address(value).version)


@dataclass(slots=True)
class EmailSendRequest:
    """Normalized outbound email dispatch contract."""

    to_emails: list[str]
    subject: str
    text_body: str
    html_body: str | None = None
    category: str = "GENERAL"
    template_key: str = "custom"
    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    attachments: list[tuple[str, bytes, str]] = field(default_factory=list)


@dataclass(slots=True)
class EmailSendResult:
    """Result descriptor returned by EmailService."""

    status: Literal["SENT", "FAILED", "SKIPPED_NOOP"]
    message_id: str
    provider: str
    error_message: str | None = None


def _wrap_SocionAI_html(*, eyebrow: str, heading: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<body style="margin:0;padding:24px;background:#FBEEDB;font-family:'Calibri','Segoe UI',Arial,sans-serif;color:#100D08;">
  <div style="max-width:600px;margin:0 auto;background:#FFFFFF;border-radius:10px;border:1px solid #e6d7c3;overflow:hidden;">
    <div style="background:#100D08;padding:18px 24px;border-bottom:4px solid #E32200;">
      <div style="font-size:11px;font-weight:700;letter-spacing:1.2px;color:#FF9408;text-transform:uppercase;">{html.escape(eyebrow)}</div>
      <div style="font-size:20px;font-weight:700;color:#FFFFFF;margin-top:4px;">SocionAI</div>
    </div>
    <div style="padding:24px;">
      <h1 style="margin:0 0 12px;font-size:20px;color:#100D08;">{html.escape(heading)}</h1>
      <div style="font-size:15px;line-height:1.55;color:#100D08;">{body_html}</div>
    </div>
    <div style="background:#FBEEDB;padding:14px 24px;font-size:12px;color:#6b5c4d;">
      SocionAI · Automated platform notification.
    </div>
  </div>
</body>
</html>"""


def render_otp_email(
    *, otp_code: str, purpose: str, full_name: str, expires_minutes: int
) -> tuple[str, str, str]:
    """Renders (subject, text_body, html_body) for OTP verification or password reset."""
    safe_name = full_name.strip() or "there"
    if purpose == "PASSWORD_RESET":
        subject = "SocionAI Password Reset Verification Code"
        eyebrow = "ACCOUNT SECURITY"
        heading = "Reset Your Password"
        action_copy = "Use the single-use verification code below to authorize your password reset:"
    else:
        subject = "Verify Your Email Address — SocionAI"
        eyebrow = "EMAIL VERIFICATION"
        heading = "Confirm Your Email Address"
        action_copy = "Enter this single-use verification code to verify your email address:"

    text_body = (
        f"Hello {safe_name},\n\n"
        f"{action_copy}\n\n"
        f"Verification Code: {otp_code}\n\n"
        f"This code expires in {expires_minutes} minutes and can only be used once.\n"
        "If you did not request this code, you can safely ignore this message.\n"
    )
    html_body = _wrap_SocionAI_html(
        eyebrow=eyebrow,
        heading=heading,
        body_html=(
            f"<p>Hello {html.escape(safe_name)},</p>"
            f"<p>{html.escape(action_copy)}</p>"
            f'<div style="margin:18px 0;padding:16px;background:#FBEEDB;border:2px solid #E32200;'
            f'border-radius:8px;text-align:center;font-size:28px;font-weight:700;letter-spacing:6px;color:#100D08;">'
            f"{html.escape(otp_code)}</div>"
            f'<p style="font-size:13px;color:#6b5c4d;">Expires in <strong>{expires_minutes} minutes</strong>. '
            "Never share this code with anyone.</p>"
        ),
    )
    return subject, text_body, html_body


def render_notification_email(
    *, title: str, message: str, category: str = "NOTIFICATION", severity: str = "INFO"
) -> tuple[str, str, str]:
    """Renders (subject, text_body, html_body) for workflow, campaign, billing, or security alerts."""
    subject = f"[SocionAI {severity}] {title}"
    text_body = f"{title}\n\n{message}\n\nCategory: {category}\nSeverity: {severity}\n"
    html_body = _wrap_SocionAI_html(
        eyebrow=f"{category} · {severity}",
        heading=title,
        body_html=f"<p>{html.escape(message)}</p>",
    )
    return subject, text_body, html_body


def render_welcome_email(
    *, full_name: str, organization_name: str | None = None
) -> tuple[str, str, str]:
    """Renders welcome onboarding email."""
    org_line = f" for {organization_name}" if organization_name else ""
    subject = "Welcome to SocionAI"
    text_body = (
        f"Welcome {full_name}{org_line}!\n\n"
        "Your workspace is ready. Connect social accounts, collaborate on approvals, "
        "and launch omnichannel campaigns from one control center.\n"
    )
    html_body = _wrap_SocionAI_html(
        eyebrow="WELCOME",
        heading="Welcome to SocionAI",
        body_html=(
            f"<p>Hello {html.escape(full_name)},</p>"
            f"<p>Your workspace{html.escape(org_line)} has been provisioned cleanly.</p>"
        ),
    )
    return subject, text_body, html_body


def _dispatch_smtp_sync(
    *,
    host: str,
    port: int,
    username: str,
    password: str,
    from_email: str,
    from_name: str,
    use_tls: bool,
    to_emails: list[str],
    subject: str,
    text_body: str,
    html_body: str | None,
    message_id: str,
    capture_only: bool = False,
    attachments: list[tuple[str, bytes, str]] | None = None,
) -> None:
    if capture_only:
        if username or password or use_tls:
            raise _CaptureTransportRefused
        host = _capture_address(host, port)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((from_name, from_email))
    msg["To"] = ", ".join(to_emails)
    msg["Message-ID"] = message_id
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    for filename, content_bytes, mime_type in attachments or []:
        maintype, _, subtype = mime_type.partition("/")
        msg.add_attachment(
            content_bytes,
            maintype=maintype or "application",
            subtype=subtype or "octet-stream",
            filename=filename,
        )

    with smtplib.SMTP(host, port, timeout=10) as client:
        client.ehlo()
        if use_tls:
            client.starttls()
            client.ehlo()
        if username:
            client.login(username, password)
        client.send_message(msg)


class EmailService:
    """Common environment-aware transactional email dispatcher with database audit logging."""

    @staticmethod
    async def send_email(
        db: AsyncSession | None,
        req: EmailSendRequest,
        *,
        record_log: bool = True,
    ) -> EmailSendResult:
        settings = get_settings()
        provider = settings.EMAIL_PROVIDER
        domain_part = (
            settings.SMTP_FROM_EMAIL.split("@", 1)[-1]
            if "@" in settings.SMTP_FROM_EMAIL
            else "SocionAI.local"
        )
        msg_id = make_msgid(domain=domain_part)
        recipients = [addr.strip().lower() for addr in req.to_emails if addr and addr.strip()]
        if not recipients:
            return EmailSendResult(
                status="FAILED",
                message_id=msg_id,
                provider=provider,
                error_message="No valid recipient email addresses supplied.",
            )

        status: Literal["SENT", "FAILED", "SKIPPED_NOOP"] = "SENT"
        error_message: str | None = None

        if provider == "sandbox_noop":
            status = "SKIPPED_NOOP"
        else:
            try:
                capture_only = (
                    settings.ENABLE_SANDBOX_MODE
                    or settings.ENVIRONMENT in {"development", "testing", "sandbox"}
                    or provider == "local_capture"
                )
                if capture_only and provider != "local_capture":
                    raise _CaptureTransportRefused
                await asyncio.to_thread(
                    _dispatch_smtp_sync,
                    host=settings.SMTP_HOST,
                    port=settings.SMTP_PORT,
                    username=settings.SMTP_USERNAME,
                    password=settings.SMTP_PASSWORD,
                    from_email=settings.SMTP_FROM_EMAIL,
                    from_name=settings.SMTP_FROM_NAME,
                    use_tls=settings.EMAIL_USE_TLS,
                    to_emails=recipients,
                    subject=req.subject,
                    text_body=req.text_body,
                    html_body=req.html_body,
                    message_id=msg_id,
                    capture_only=capture_only,
                    attachments=req.attachments,
                )
            except _CaptureTransportRefused:
                status = "FAILED"
                error_message = (
                    "Sandbox email requires the local capture inbox or disabled delivery."
                )
            except Exception as exc:
                status = "FAILED"
                error_message = "Email delivery is unavailable. Please try again later."
                logger.warning("Email delivery failed (error_type=%s).", type(exc).__name__)

        if db is not None and record_log:
            try:
                from app.modules.identity.models import EmailDeliveryLog

                log_row = EmailDeliveryLog(
                    id=uuid.uuid4(),
                    organization_id=req.organization_id,
                    user_id=req.user_id,
                    recipient_email=recipients[0][:255],
                    category=req.category[:48],
                    template_key=req.template_key[:64],
                    subject=req.subject[:255],
                    provider_key=provider[:32],
                    external_message_id=msg_id[:255],
                    delivery_status=status,
                    sanitized_error=error_message,
                    metadata_json={
                        k: v
                        for k, v in req.metadata.items()
                        if "otp" not in k.lower() and "secret" not in k.lower()
                    },
                    sent_at=datetime.now(timezone.utc) if status == "SENT" else None,
                )
                db.add(log_row)
                await db.flush()
            except Exception as log_exc:
                logger.warning(f"Unable to record EmailDeliveryLog: {type(log_exc).__name__}")

        return EmailSendResult(
            status=status,
            message_id=msg_id,
            provider=provider,
            error_message=error_message,
        )
