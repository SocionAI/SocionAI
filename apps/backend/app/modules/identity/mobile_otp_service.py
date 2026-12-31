"""
Secure Mobile SMS OTP Generation, Verification & Verification Policy Service.

Security Guarantees:
- CSPRNG 6-digit OTP via secrets.randbelow (never hardcoded)
- Salted HMAC-SHA256 digest storage with hmac.compare_digest comparison
- Admin-configurable expiry, max attempts (persisted before error raise), cooldown & rate limits
- Duplicate mobile ownership prevention across active users
- Zero OTP plaintext exposed in logs, API responses, or delivery audit rows
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.sms import SmsSendRequest, SmsService, mask_phone_e164, normalize_e164
from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ConflictException, ValidationException
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.modules.identity.models import User
from app.modules.identity.verification_models import (
    AccountLifecycleStatus,
    MobileOtpChallenge,
    MobileOtpPurpose,
    SmsDeliveryLog,
    VerificationPolicyConfig,
)

logger = get_logger("socionai.identity.mobile_otp")


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _hash_otp_code(
    *, otp_code: str, user_id: uuid.UUID, purpose: str, salt_hex: str | None = None
) -> str:
    settings = get_settings()
    salt = salt_hex or os.urandom(16).hex()
    payload = f"sms:{salt}:{purpose}:{user_id}:{otp_code}".encode("utf-8")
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


async def get_effective_verification_policy(
    db: AsyncSession, persona: str
) -> dict[str, object]:
    """Loads persona verification policy from DB, falling back safely to Settings defaults."""
    settings = get_settings()
    norm = (persona or "CUSTOMER").upper()
    row = (
        await db.execute(
            select(VerificationPolicyConfig).where(VerificationPolicyConfig.persona == norm)
        )
    ).scalar_one_or_none()
    if row is not None:
        return {
            "persona": row.persona,
            "require_email_verification": bool(row.require_email_verification),
            "require_mobile_verification": bool(row.require_mobile_verification),
            "require_mobile_before_trial": bool(row.require_mobile_before_trial),
            "require_mfa": bool(row.require_mfa),
            "require_admin_approval": bool(row.require_admin_approval),
            "otp_expiry_minutes": int(row.otp_expiry_minutes),
            "otp_resend_cooldown_seconds": int(row.otp_resend_cooldown_seconds),
            "otp_max_attempts": int(row.otp_max_attempts),
            "otp_max_sends_per_window": int(row.otp_max_sends_per_window),
            "otp_window_minutes": int(row.otp_window_minutes),
        }

    is_admin = norm == "ADMIN"
    is_partner = norm == "PARTNER"
    return {
        "persona": norm,
        "require_email_verification": True,
        "require_mobile_verification": True,
        "require_mobile_before_trial": True,
        "require_mfa": is_admin,
        "require_admin_approval": is_partner or is_admin,
        "otp_expiry_minutes": 5 if is_admin else settings.OTP_EXPIRY_MINUTES,
        "otp_resend_cooldown_seconds": 90 if is_admin else settings.OTP_RESEND_COOLDOWN_SECONDS,
        "otp_max_attempts": 3 if is_admin else settings.OTP_MAX_ATTEMPTS,
        "otp_max_sends_per_window": 4 if is_admin else 6,
        "otp_window_minutes": 15,
    }


async def _enforce_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    try:
        redis = get_redis_client()
        current = await redis.incr(key)
        if current == 1:
            await redis.expire(key, window_seconds)
        if current > limit:
            raise BasePlatformException(
                "Too many SMS verification requests. Please wait before trying again.",
                code="RATE_LIMIT_EXCEEDED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={"retry_after_seconds": window_seconds},
            )
    except BasePlatformException:
        raise
    except Exception:
        # DB sliding-window guard remains enforced even when Redis is unavailable.
        return


def _resolve_persona_for_user(user: User) -> str:
    if getattr(user, "is_platform_admin", False):
        return "ADMIN"
    return str(getattr(user, "requested_persona", None) or "CUSTOMER").upper()


async def advance_user_lifecycle_after_verification(db: AsyncSession, user: User) -> str:
    """Computes and updates user.account_status strictly from verified facts and persona policy."""
    persona = _resolve_persona_for_user(user)
    policy = await get_effective_verification_policy(db, persona)
    current = str(getattr(user, "account_status", None) or AccountLifecycleStatus.REGISTERED.value)
    if current in {
        AccountLifecycleStatus.SUSPENDED.value,
        AccountLifecycleStatus.REJECTED.value,
        AccountLifecycleStatus.DEACTIVATED.value,
        AccountLifecycleStatus.ACTIVE.value,
        AccountLifecycleStatus.ROLE_ASSIGNED.value,
    }:
        return current

    email_ok = bool(user.is_verified or getattr(user, "email_verified_at", None))
    mobile_ok = bool(getattr(user, "phone_verified_at", None))

    if policy["require_email_verification"] and not email_ok:
        user.account_status = AccountLifecycleStatus.EMAIL_VERIFICATION_PENDING.value
    elif policy["require_mobile_verification"] and not mobile_ok:
        user.account_status = AccountLifecycleStatus.MOBILE_VERIFICATION_PENDING.value
    elif policy["require_admin_approval"]:
        user.account_status = AccountLifecycleStatus.APPROVAL_PENDING.value
    else:
        user.account_status = AccountLifecycleStatus.ACTIVE.value
    return user.account_status


async def send_mobile_verification_otp(
    db: AsyncSession,
    *,
    user: User,
    phone_e164: str | None = None,
    purpose: MobileOtpPurpose = MobileOtpPurpose.MOBILE_VERIFICATION,
    organization_id: uuid.UUID | None = None,
    enforce_cooldown: bool = True,
) -> dict[str, object]:
    """Generates and dispatches a single-use 6-digit SMS OTP without leaking plaintext."""
    raw_phone = phone_e164 or getattr(user, "phone_e164", None)
    if not raw_phone:
        raise ValidationException("A valid mobile number in E.164 format is required.")
    normalized_phone = normalize_e164(raw_phone)

    if (
        purpose == MobileOtpPurpose.MOBILE_VERIFICATION
        and getattr(user, "phone_verified_at", None) is not None
        and getattr(user, "phone_e164", None) == normalized_phone
    ):
        return {
            "already_verified": True,
            "challenge_id": None,
            "expires_in_seconds": 0,
            "cooldown_seconds": 0,
            "delivery_status": "ALREADY_VERIFIED",
            "masked_phone": mask_phone_e164(normalized_phone),
        }

    # Prevent claiming a mobile number already verified by another active account.
    owner = (
        await db.execute(
            select(User).where(
                User.phone_e164 == normalized_phone,
                User.id != user.id,
                User.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if owner is not None:
        raise ConflictException("This mobile number is already linked to another account.")

    persona = _resolve_persona_for_user(user)
    policy = await get_effective_verification_policy(db, persona)
    expiry_minutes = max(1, int(policy["otp_expiry_minutes"]))
    cooldown_seconds = max(0, int(policy["otp_resend_cooldown_seconds"]))
    max_attempts = max(1, int(policy["otp_max_attempts"]))
    max_sends = max(1, int(policy["otp_max_sends_per_window"]))
    window_minutes = max(1, int(policy["otp_window_minutes"]))

    await _enforce_rate_limit(
        f"sms_otp_send:{user.id}:{purpose.value}",
        limit=max_sends,
        window_seconds=window_minutes * 60,
    )

    now = datetime.now(timezone.utc)
    recent_rows = list(
        (
            await db.execute(
                select(MobileOtpChallenge)
                .where(
                    MobileOtpChallenge.user_id == user.id,
                    MobileOtpChallenge.purpose == purpose.value,
                )
                .order_by(desc(MobileOtpChallenge.created_at))
                .limit(12)
            )
        )
        .scalars()
        .all()
    )

    cutoff = now - timedelta(minutes=window_minutes)
    window_count = sum(1 for r in recent_rows if _as_utc(r.last_sent_at) >= cutoff)
    if window_count >= max_sends:
        raise BasePlatformException(
            f"Maximum {max_sends} verification SMS messages sent in {window_minutes} minutes.",
            code="OTP_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={"retry_after_seconds": window_minutes * 60},
        )

    latest_active = next(
        (r for r in recent_rows if r.consumed_at is None and r.invalidated_at is None),
        None,
    )
    resend_count = 0
    if latest_active is not None:
        elapsed = int((now - _as_utc(latest_active.last_sent_at)).total_seconds())
        if enforce_cooldown and elapsed < cooldown_seconds:
            remaining = cooldown_seconds - elapsed
            raise BasePlatformException(
                f"Please wait {remaining} seconds before requesting another SMS code.",
                code="OTP_COOLDOWN_ACTIVE",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={"retry_after_seconds": remaining},
            )
        resend_count = latest_active.resend_count + 1
        for prev in recent_rows:
            if prev.consumed_at is None and prev.invalidated_at is None:
                prev.invalidated_at = now

    otp_code = _generate_otp_code()
    expires_at = now + timedelta(minutes=expiry_minutes)
    challenge = MobileOtpChallenge(
        id=uuid.uuid4(),
        user_id=user.id,
        organization_id=organization_id,
        phone_e164=normalized_phone,
        purpose=purpose.value,
        otp_hash=_hash_otp_code(otp_code=otp_code, user_id=user.id, purpose=purpose.value),
        expires_at=expires_at,
        attempts_count=0,
        max_attempts=max_attempts,
        resend_count=resend_count,
        last_sent_at=now,
    )
    db.add(challenge)
    await db.flush()

    send_result = await SmsService.send_sms(
        db,
        SmsSendRequest(
            to_e164=normalized_phone,
            message_body=(
                f"Your SocionAI verification code is {otp_code}. "
                f"It expires in {expiry_minutes} minutes. Do not share this code."
            ),
            category=f"OTP_{purpose.value}",
            template_key=f"sms_otp_{purpose.value.lower()}",
            organization_id=organization_id,
            user_id=user.id,
            metadata={
                "purpose": purpose.value,
                "challenge_id": str(challenge.id),
                "otp_code": otp_code,
                "expires_minutes": expiry_minutes,
            },
        ),
    )
    await db.commit()
    logger.info(
        "Issued mobile OTP challenge_id=%s user_id=%s purpose=%s delivery=%s",
        challenge.id,
        user.id,
        purpose.value,
        send_result.status,
    )
    return {
        "already_verified": False,
        "challenge_id": challenge.id,
        "expires_in_seconds": expiry_minutes * 60,
        "cooldown_seconds": cooldown_seconds,
        "delivery_status": send_result.status,
        "masked_phone": mask_phone_e164(normalized_phone),
    }


async def validate_and_consume_mobile_otp(
    db: AsyncSession,
    *,
    user: User,
    purpose: MobileOtpPurpose,
    otp_code: str,
) -> MobileOtpChallenge:
    """Validates a single-use mobile OTP, persisting attempt increments prior to raising."""
    now = datetime.now(timezone.utc)
    clean_code = (otp_code or "").strip()
    if len(clean_code) != 6 or not clean_code.isdigit():
        raise ValidationException("Verification code must be exactly 6 digits.")

    stmt = (
        select(MobileOtpChallenge)
        .where(
            MobileOtpChallenge.user_id == user.id,
            MobileOtpChallenge.purpose == purpose.value,
            MobileOtpChallenge.consumed_at.is_(None),
            MobileOtpChallenge.invalidated_at.is_(None),
        )
        .order_by(desc(MobileOtpChallenge.created_at))
        .limit(1)
    )
    challenge = (await db.execute(stmt)).scalar_one_or_none()
    if challenge is None:
        raise BasePlatformException(
            "No active SMS verification code found. Please request a new code.",
            code="OTP_NOT_FOUND",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if challenge.attempts_count >= challenge.max_attempts:
        challenge.invalidated_at = now
        await db.commit()
        raise BasePlatformException(
            "Maximum verification attempts exceeded. Please request a new code.",
            code="OTP_ATTEMPTS_EXCEEDED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    if _as_utc(challenge.expires_at) < now:
        challenge.invalidated_at = now
        await db.commit()
        raise BasePlatformException(
            "This SMS verification code has expired. Please request a new code.",
            code="OTP_EXPIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not _verify_otp_hash(
        otp_code=clean_code,
        user_id=user.id,
        purpose=purpose.value,
        stored_hash=challenge.otp_hash,
    ):
        challenge.attempts_count += 1
        remaining = max(0, challenge.max_attempts - challenge.attempts_count)
        if challenge.attempts_count >= challenge.max_attempts:
            challenge.invalidated_at = now
        await db.commit()
        raise BasePlatformException(
            f"Incorrect verification code. {remaining} attempt(s) remaining.",
            code="OTP_INVALID",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"attempts_remaining": remaining},
        )

    challenge.consumed_at = now
    await db.flush()
    return challenge


async def confirm_mobile_verification_otp(
    db: AsyncSession,
    *,
    user: User,
    otp_code: str,
) -> User:
    """Confirms mobile OTP ownership, sets phone_e164 & phone_verified_at, and advances lifecycle."""
    challenge = await validate_and_consume_mobile_otp(
        db,
        user=user,
        purpose=MobileOtpPurpose.MOBILE_VERIFICATION,
        otp_code=otp_code,
    )
    # Re-check uniqueness before finalizing to guard against concurrent races.
    owner = (
        await db.execute(
            select(User).where(
                User.phone_e164 == challenge.phone_e164,
                User.id != user.id,
                User.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if owner is not None:
        raise ConflictException("This mobile number is already verified on another account.")

    user.phone_e164 = challenge.phone_e164
    user.phone_verified_at = datetime.now(timezone.utc)
    await advance_user_lifecycle_after_verification(db, user)
    await db.commit()
    await db.refresh(user)
    return user


async def list_user_sms_logs(
    db: AsyncSession, *, user_id: uuid.UUID, limit: int = 25
) -> list[SmsDeliveryLog]:
    stmt = (
        select(SmsDeliveryLog)
        .where(SmsDeliveryLog.user_id == user_id)
        .order_by(desc(SmsDeliveryLog.created_at))
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())


async def get_verification_status_summary(db: AsyncSession, user: User) -> dict[str, object]:
    """Returns full verification, approval & required-step status for UI modals & guards."""
    persona = _resolve_persona_for_user(user)
    policy = await get_effective_verification_policy(db, persona)
    email_verified = bool(user.is_verified or getattr(user, "email_verified_at", None))
    mobile_verified = bool(getattr(user, "phone_verified_at", None))
    mfa_enabled = bool(getattr(user, "mfa_enabled", False))
    account_status = str(
        getattr(user, "account_status", None) or AccountLifecycleStatus.REGISTERED.value
    )

    from app.modules.identity.verification_models import AccountApprovalRequest

    latest_approval = (
        await db.execute(
            select(AccountApprovalRequest)
            .where(AccountApprovalRequest.user_id == user.id)
            .order_by(desc(AccountApprovalRequest.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    missing_steps: list[str] = []
    if policy["require_email_verification"] and not email_verified:
        missing_steps.append("EMAIL_VERIFICATION")
    if policy["require_mobile_verification"] and not mobile_verified:
        missing_steps.append("MOBILE_VERIFICATION")
    if policy["require_mfa"] and not mfa_enabled:
        missing_steps.append("MFA_ENROLLMENT")
    if policy["require_admin_approval"] and account_status in {
        AccountLifecycleStatus.APPROVAL_PENDING.value,
        AccountLifecycleStatus.EMAIL_VERIFICATION_PENDING.value,
        AccountLifecycleStatus.MOBILE_VERIFICATION_PENDING.value,
        AccountLifecycleStatus.REGISTERED.value,
    }:
        if latest_approval is None or latest_approval.status != "APPROVED":
            missing_steps.append("ADMIN_APPROVAL")

    return {
        "user_id": str(user.id),
        "persona": persona,
        "account_status": account_status,
        "email": user.email,
        "email_verified": email_verified,
        "email_verified_at": user.email_verified_at,
        "phone_masked": mask_phone_e164(getattr(user, "phone_e164", None)),
        "mobile_verified": mobile_verified,
        "phone_verified_at": user.phone_verified_at,
        "mfa_enabled": mfa_enabled,
        "policy": policy,
        "approval_status": latest_approval.status if latest_approval else None,
        "approval_requested_role": latest_approval.requested_role if latest_approval else None,
        "approval_review_notes": latest_approval.review_notes if latest_approval else None,
        "missing_steps": missing_steps,
        "is_ready_for_trial_and_checkout": (
            email_verified
            and (not policy["require_mobile_before_trial"] or mobile_verified)
            and account_status
            not in {
                AccountLifecycleStatus.SUSPENDED.value,
                AccountLifecycleStatus.REJECTED.value,
                AccountLifecycleStatus.DEACTIVATED.value,
                AccountLifecycleStatus.APPROVAL_PENDING.value,
            }
        ),
    }
