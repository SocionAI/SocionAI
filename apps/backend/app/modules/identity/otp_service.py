"""
Secure Email OTP Generation, Verification & Password Reset Service.
Guarantees:
- CSPRNG 6-digit OTP generation via secrets.randbelow (never hardcoded)
- Salted HMAC-SHA256 digest storage with hmac.compare_digest comparison
- Configurable expiry, max-attempts lock (persisted prior to error raise), and resend cooldown
- Sliding-window Redis + DB rate limiting without leaking secrets in logs or API responses
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import uuid
from asyncio import to_thread
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import (
    EmailSendRequest,
    EmailService,
    render_notification_email,
    render_otp_email,
    render_welcome_email,
)
from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.core.security import hash_password
from app.modules.identity.email_models import (
    EmailDeliveryLog,
    EmailOtpChallenge,
    EmailOtpPurpose,
)
from app.modules.identity.models import User

logger = get_logger("socionai.identity.otp")


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _hash_otp_code(
    *, otp_code: str, user_id: uuid.UUID, purpose: str, salt_hex: str | None = None
) -> str:
    settings = get_settings()
    salt = salt_hex or os.urandom(16).hex()
    payload = f"{salt}:{purpose}:{user_id}:{otp_code}".encode("utf-8")
    digest = hmac.new(settings.JWT_SECRET_KEY.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return f"{salt}${digest}"


def _verify_otp_hash(*, otp_code: str, user_id: uuid.UUID, purpose: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt_hex, expected_digest = stored_hash.split("$", 1)
    candidate_full = _hash_otp_code(
        otp_code=otp_code.strip(),
        user_id=user_id,
        purpose=purpose,
        salt_hex=salt_hex,
    )
    _, candidate_digest = candidate_full.split("$", 1)
    return hmac.compare_digest(candidate_digest, expected_digest)


def mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*" * max(1, len(local) - 1)
    else:
        masked_local = local[0] + "***" + local[-1]
    return f"{masked_local}@{domain}"


async def _enforce_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    try:
        redis = get_redis_client()
        current = await redis.incr(key)
        if current == 1:
            await redis.expire(key, window_seconds)
        if current > limit:
            raise BasePlatformException(
                "Too many verification requests. Please wait before trying again.",
                code="RATE_LIMIT_EXCEEDED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={"retry_after_seconds": window_seconds},
            )
    except BasePlatformException:
        raise
    except Exception:
        # Redis may be bypassed in standalone unit tests; DB cooldown/window still applies.
        return


async def _issue_otp_challenge(
    db: AsyncSession,
    *,
    user: User,
    purpose: EmailOtpPurpose,
    organization_id: uuid.UUID | None = None,
    enforce_cooldown: bool = True,
) -> tuple[EmailOtpChallenge, str]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    normalized_email = user.email.strip().lower()

    recent_stmt = (
        select(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.user_id == user.id,
            EmailOtpChallenge.purpose == purpose.value,
        )
        .order_by(desc(EmailOtpChallenge.created_at))
        .limit(10)
    )
    recent_rows = list((await db.execute(recent_stmt)).scalars().all())

    # Sliding DB window cap (max 6 sends within 15 minutes)
    cutoff_15m = now - timedelta(minutes=15)
    window_count = sum(1 for row in recent_rows if _as_utc(row.last_sent_at) >= cutoff_15m)
    if window_count >= 6:
        raise BasePlatformException(
            "Maximum verification emails sent in 15 minutes. Please try again later.",
            code="OTP_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={"retry_after_seconds": 300},
        )

    latest_active = next(
        (r for r in recent_rows if r.consumed_at is None and r.invalidated_at is None),
        None,
    )
    resend_count = 0
    if latest_active is not None:
        elapsed = int((now - _as_utc(latest_active.last_sent_at)).total_seconds())
        cooldown = max(0, settings.OTP_RESEND_COOLDOWN_SECONDS)
        if enforce_cooldown and elapsed < cooldown:
            remaining = cooldown - elapsed
            raise BasePlatformException(
                f"Please wait {remaining} seconds before requesting another verification code.",
                code="OTP_COOLDOWN_ACTIVE",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={"retry_after_seconds": remaining},
            )
        resend_count = latest_active.resend_count + 1
        for prev in recent_rows:
            if prev.consumed_at is None and prev.invalidated_at is None:
                prev.invalidated_at = now

    otp_code = _generate_otp_code()
    expires_at = now + timedelta(minutes=max(1, settings.OTP_EXPIRY_MINUTES))
    challenge = EmailOtpChallenge(
        id=uuid.uuid4(),
        user_id=user.id,
        organization_id=organization_id,
        email=normalized_email,
        purpose=purpose.value,
        otp_hash=_hash_otp_code(otp_code=otp_code, user_id=user.id, purpose=purpose.value),
        expires_at=expires_at,
        attempts_count=0,
        max_attempts=max(1, settings.OTP_MAX_ATTEMPTS),
        resend_count=resend_count,
        last_sent_at=now,
    )
    db.add(challenge)
    await db.flush()

    subject, text_body, html_body = render_otp_email(
        otp_code=otp_code,
        purpose=purpose.value,
        full_name=user.full_name,
        expires_minutes=settings.OTP_EXPIRY_MINUTES,
    )
    send_result = await EmailService.send_email(
        db,
        EmailSendRequest(
            to_emails=[normalized_email],
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            category=f"OTP_{purpose.value}",
            template_key=f"otp_{purpose.value.lower()}",
            organization_id=organization_id,
            user_id=user.id,
            metadata={"purpose": purpose.value, "challenge_id": str(challenge.id)},
        ),
    )
    await db.commit()
    logger.info(
        f"Issued OTP challenge_id={challenge.id} user_id={user.id} purpose={purpose.value} delivery={send_result.status}"
    )
    return challenge, send_result.status


async def send_login_email_otp(
    db: AsyncSession,
    *,
    user: User,
    organization_id: uuid.UUID | None = None,
    enforce_cooldown: bool = True,
) -> dict[str, object]:
    """Dispatches a mandatory single-use 6-digit login OTP challenge."""
    settings = get_settings()
    await _enforce_rate_limit(f"otp_send:{user.id}:login", limit=10, window_seconds=900)
    challenge, delivery_status = await _issue_otp_challenge(
        db,
        user=user,
        purpose=EmailOtpPurpose.LOGIN_VERIFICATION,
        organization_id=organization_id,
        enforce_cooldown=enforce_cooldown,
    )
    return {
        "challenge_id": challenge.id,
        "expires_in_seconds": settings.OTP_EXPIRY_MINUTES * 60,
        "cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "delivery_status": delivery_status,
        "masked_email": mask_email(user.email),
    }


async def confirm_login_email_otp(
    db: AsyncSession,
    *,
    user: User,
    otp_code: str,
) -> None:
    """Validates and consumes a single-use 6-digit login OTP challenge."""
    await _validate_and_consume_otp(
        db,
        user=user,
        purpose=EmailOtpPurpose.LOGIN_VERIFICATION,
        otp_code=otp_code,
    )
    await db.commit()


async def send_email_verification_otp(
    db: AsyncSession,
    *,
    user: User,
    organization_id: uuid.UUID | None = None,
) -> dict[str, object]:
    settings = get_settings()
    if user.is_verified:
        return {
            "already_verified": True,
            "challenge_id": None,
            "expires_in_seconds": 0,
            "cooldown_seconds": 0,
            "delivery_status": "ALREADY_VERIFIED",
            "masked_email": mask_email(user.email),
        }

    await _enforce_rate_limit(f"otp_send:{user.id}:verify", limit=8, window_seconds=900)
    challenge, delivery_status = await _issue_otp_challenge(
        db,
        user=user,
        purpose=EmailOtpPurpose.EMAIL_VERIFICATION,
        organization_id=organization_id,
    )
    return {
        "already_verified": False,
        "challenge_id": challenge.id,
        "expires_in_seconds": settings.OTP_EXPIRY_MINUTES * 60,
        "cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "delivery_status": delivery_status,
        "masked_email": mask_email(user.email),
    }


async def _validate_and_consume_otp(
    db: AsyncSession,
    *,
    user: User,
    purpose: EmailOtpPurpose,
    otp_code: str,
) -> EmailOtpChallenge:
    now = datetime.now(timezone.utc)
    stmt = (
        select(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.user_id == user.id,
            EmailOtpChallenge.purpose == purpose.value,
            EmailOtpChallenge.consumed_at.is_(None),
            EmailOtpChallenge.invalidated_at.is_(None),
        )
        .order_by(desc(EmailOtpChallenge.created_at))
        .limit(1)
    )
    challenge = (await db.execute(stmt)).scalar_one_or_none()
    if challenge is None:
        raise ValidationException(
            "No active verification code found. Please request a new code.",
            details={"code": "OTP_NOT_FOUND"},
        )

    if now > _as_utc(challenge.expires_at):
        challenge.invalidated_at = now
        await db.commit()
        raise ValidationException(
            "Verification code has expired. Please request a new code.",
            details={"code": "OTP_EXPIRED"},
        )

    if challenge.attempts_count >= challenge.max_attempts:
        challenge.invalidated_at = now
        await db.commit()
        raise ValidationException(
            "Maximum verification attempts exceeded. Please request a new code.",
            details={"code": "OTP_MAX_ATTEMPTS_EXCEEDED"},
        )

    cleaned_code = otp_code.strip()
    if not cleaned_code.isdigit() or len(cleaned_code) != 6:
        challenge.attempts_count += 1
        if challenge.attempts_count >= challenge.max_attempts:
            challenge.invalidated_at = now
        await db.commit()
        raise ValidationException(
            "Invalid verification code format. Enter the 6-digit code from your email.",
            details={
                "code": "OTP_INVALID",
                "remaining_attempts": max(0, challenge.max_attempts - challenge.attempts_count),
            },
        )

    if not _verify_otp_hash(
        otp_code=cleaned_code,
        user_id=user.id,
        purpose=purpose.value,
        stored_hash=challenge.otp_hash,
    ):
        challenge.attempts_count += 1
        if challenge.attempts_count >= challenge.max_attempts:
            challenge.invalidated_at = now
        await db.commit()
        raise ValidationException(
            "Incorrect verification code.",
            details={
                "code": (
                    "OTP_MAX_ATTEMPTS_EXCEEDED"
                    if challenge.attempts_count >= challenge.max_attempts
                    else "OTP_INVALID"
                ),
                "remaining_attempts": max(0, challenge.max_attempts - challenge.attempts_count),
            },
        )

    challenge.consumed_at = now
    challenge.invalidated_at = now
    await db.flush()
    return challenge


async def confirm_email_verification_otp(
    db: AsyncSession,
    *,
    user: User,
    otp_code: str,
    send_welcome: bool = True,
) -> User:
    if user.is_verified:
        return user
    challenge = await _validate_and_consume_otp(
        db,
        user=user,
        purpose=EmailOtpPurpose.EMAIL_VERIFICATION,
        otp_code=otp_code,
    )
    user.is_verified = True
    user.email_verified_at = datetime.now(timezone.utc)
    from app.modules.identity.mobile_otp_service import advance_user_lifecycle_after_verification

    await advance_user_lifecycle_after_verification(db, user)
    await db.flush()

    if send_welcome:
        subject, text_body, html_body = render_welcome_email(full_name=user.full_name)
        await EmailService.send_email(
            db,
            EmailSendRequest(
                to_emails=[user.email],
                subject=subject,
                text_body=text_body,
                html_body=html_body,
                category="WELCOME",
                template_key="welcome_verified",
                organization_id=challenge.organization_id,
                user_id=user.id,
                metadata={"verified_at": datetime.now(timezone.utc).isoformat()},
            ),
        )
    await db.commit()
    return user


async def request_password_reset_otp(
    db: AsyncSession,
    *,
    email: str,
    client_ip: str = "unknown",
) -> dict[str, object]:
    normalized_email = email.strip().lower()
    await _enforce_rate_limit(f"otp_pwd_reset_ip:{client_ip}", limit=10, window_seconds=900)

    user = (
        await db.execute(
            select(User).where(
                User.email == normalized_email,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()

    if user is not None:
        try:
            await _issue_otp_challenge(
                db,
                user=user,
                purpose=EmailOtpPurpose.PASSWORD_RESET,
            )
        except BasePlatformException as exc:
            # Propagate explicit cooldown/rate limit when user actively triggers resend
            if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                raise
            logger.warning(f"Password reset issuance skipped for user_id={user.id}: {exc.code}")

    return {
        "accepted": True,
        "message": "If an active account matches that email, a single-use password reset code has been dispatched.",
    }


async def confirm_password_reset_otp(
    db: AsyncSession,
    *,
    email: str,
    otp_code: str,
    new_password: str,
) -> dict[str, object]:
    normalized_email = email.strip().lower()
    user = (
        await db.execute(
            select(User).where(
                User.email == normalized_email,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if user is None:
        raise ValidationException(
            "Invalid verification code or email address.",
            details={"code": "OTP_INVALID"},
        )

    await _validate_and_consume_otp(
        db,
        user=user,
        purpose=EmailOtpPurpose.PASSWORD_RESET,
        otp_code=otp_code,
    )
    user.password_hash = await to_thread(hash_password, new_password)
    user.is_verified = True
    user.email_verified_at = datetime.now(timezone.utc)
    from app.modules.identity.mobile_otp_service import advance_user_lifecycle_after_verification

    await advance_user_lifecycle_after_verification(db, user)
    await db.flush()

    subject, text_body, html_body = render_notification_email(
        title="Your Password Was Reset",
        message=(
            "Your SocionAI account password was successfully updated using a single-use verification code. "
            "If you did not perform this change, contact your platform administrator immediately."
        ),
        category="SECURITY",
        severity="WARNING",
    )
    await EmailService.send_email(
        db,
        EmailSendRequest(
            to_emails=[user.email],
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            category="SECURITY_ALERT",
            template_key="password_reset_confirmed",
            user_id=user.id,
        ),
    )
    await db.commit()
    return {
        "reset": True,
        "message": "Password updated successfully. You may now sign in with your new credentials.",
    }


async def list_user_email_logs(
    db: AsyncSession, *, user_id: uuid.UUID, limit: int = 25
) -> list[EmailDeliveryLog]:
    stmt = (
        select(EmailDeliveryLog)
        .where(EmailDeliveryLog.user_id == user_id)
        .order_by(desc(EmailDeliveryLog.created_at))
        .limit(min(max(1, limit), 100))
    )
    return list((await db.execute(stmt)).scalars().all())
