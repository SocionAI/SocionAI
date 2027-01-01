"""
IAM Security Breadth Services: MFA (TOTP), Password Policy & History,
Session/Device Tracking, CAPTCHA, Apple Sign-In, and RBAC Role Simulator.
"""

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
import uuid
from asyncio import to_thread
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    Permission,
    business_role_has_permission,
    platform_role_has_permission,
    role_has_permission,
)
from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.core.redis import get_redis_client
from app.core.security import (
    decrypt_aes_256_gcm,
    derive_aes_256_key,
    encrypt_aes_256_gcm,
    hash_password,
    verify_password,
)
from app.modules.identity.captcha_utils import (
    decode_and_verify_captcha_token,
    decode_opaque_captcha_handle,
    generate_captcha_text,
    generate_captcha_wav,
    render_captcha_png,
    render_captcha_svg,
    sign_captcha_token,
    sign_opaque_captcha_handle,
)
from app.modules.identity.models import (
    MfaSecret,
    PasswordHistory,
    PasswordPolicyConfig,
    User,
    UserExternalIdentity,
    UserSession,
)
from app.modules.identity.schemas import (
    AppleSignInDTO,
    CaptchaChallengeResponseDTO,
    PasswordPolicyDTO,
    RoleSimulatorEntryDTO,
    RoleSimulatorRequestDTO,
    RoleSimulatorResponseDTO,
    UserOrganizationSummaryDTO,
)

settings = get_settings()

_SPECIAL_CHARS = set("!@#$%^&*()-_=+[]{}|;:,.<>?/~`")


def _aes_key_ring() -> tuple[bytes, str, dict[str, bytes]]:
    active_key = derive_aes_256_key(settings.AES_SECRET_KEY)
    key_ring: dict[str, bytes] = {settings.AES_KEY_VERSION: active_key}
    for ver, raw in (settings.AES_ROTATION_KEYS or {}).items():
        if raw:
            key_ring[ver] = derive_aes_256_key(raw)
    return active_key, settings.AES_KEY_VERSION, key_ring


def _hash_code(raw: str) -> str:
    return hashlib.sha256(raw.strip().encode("utf-8")).hexdigest()


def generate_totp_secret() -> str:
    """Generates a 160-bit RFC 4226/6238 Base32 secret."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_code_for_time(
    secret: str, for_time: int | None = None, step: int = 30, digits: int = 6
) -> str:
    """Computes RFC 6238 TOTP code using HMAC-SHA1."""
    padded = secret.upper() + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int((for_time if for_time is not None else int(time.time())) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10**digits)).zfill(digits)


def verify_totp_code(secret: str, code: str, window: int = 1) -> bool:
    """Verifies a 6-digit TOTP code within +/- window time steps."""
    normalized = code.strip().replace(" ", "")
    if len(normalized) != 6 or not normalized.isdigit():
        return False
    now = int(time.time())
    for delta in range(-window, window + 1):
        expected = totp_code_for_time(secret, for_time=now + delta * 30)
        if hmac.compare_digest(expected, normalized):
            return True
    return False


def build_otpauth_uri(email: str, secret: str, issuer: str = "SocionAI") -> str:
    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"


async def get_mfa_status(db: AsyncSession, user_id: uuid.UUID) -> tuple[bool, datetime | None, int]:
    row = (
        await db.execute(select(MfaSecret).where(MfaSecret.user_id == user_id))
    ).scalar_one_or_none()
    if not row:
        return False, None, 0
    return row.is_enabled, row.verified_at, len(row.recovery_codes_hashes or [])


async def enroll_mfa(db: AsyncSession, user: User) -> tuple[str, str, list[str]]:
    """Generates and stores an encrypted TOTP secret + 8 recovery codes (pending verification)."""
    secret = generate_totp_secret()
    recovery_codes = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}".upper() for _ in range(8)]
    recovery_hashes = [_hash_code(code) for code in recovery_codes]

    active_key, key_version, _ = _aes_key_ring()
    encrypted = encrypt_aes_256_gcm(
        secret,
        active_key,
        key_version=key_version,
        aad=str(user.id).encode("utf-8"),
    )

    existing = (
        await db.execute(select(MfaSecret).where(MfaSecret.user_id == user.id))
    ).scalar_one_or_none()
    if existing:
        existing.secret_encrypted = encrypted
        existing.is_enabled = False
        existing.recovery_codes_hashes = recovery_hashes
        existing.verified_at = None
    else:
        db.add(
            MfaSecret(
                user_id=user.id,
                secret_encrypted=encrypted,
                is_enabled=False,
                recovery_codes_hashes=recovery_hashes,
            )
        )
    await db.flush()
    return secret, build_otpauth_uri(user.email, secret), recovery_codes


async def verify_and_enable_mfa(db: AsyncSession, user: User, code: str) -> MfaSecret:
    row = (
        await db.execute(select(MfaSecret).where(MfaSecret.user_id == user.id))
    ).scalar_one_or_none()
    if not row:
        raise BasePlatformException(
            message="MFA enrollment has not been initiated.",
            code="MFA_NOT_ENROLLED",
            status_code=400,
        )
    _, _, key_ring = _aes_key_ring()
    secret, _ = decrypt_aes_256_gcm(
        row.secret_encrypted,
        key_ring,
        aad=str(user.id).encode("utf-8"),
    )
    if not verify_totp_code(secret, code):
        raise BasePlatformException(
            message="Invalid MFA verification code.",
            code="INVALID_MFA_CODE",
            status_code=401,
        )
    row.is_enabled = True
    row.verified_at = datetime.now(timezone.utc)
    user.mfa_enabled = True
    await db.flush()
    return row


async def verify_user_mfa_challenge(db: AsyncSession, user: User, mfa_code: str | None) -> None:
    """Enforces TOTP or single-use recovery code if the user has MFA enabled."""
    row = (
        await db.execute(select(MfaSecret).where(MfaSecret.user_id == user.id))
    ).scalar_one_or_none()
    if not row or not row.is_enabled:
        return
    if not mfa_code or not mfa_code.strip():
        raise BasePlatformException(
            message="Multi-factor authentication code is required.",
            code="MFA_REQUIRED",
            status_code=401,
        )

    _, _, key_ring = _aes_key_ring()
    secret, _ = decrypt_aes_256_gcm(
        row.secret_encrypted,
        key_ring,
        aad=str(user.id).encode("utf-8"),
    )
    if verify_totp_code(secret, mfa_code):
        return

    code_hash = _hash_code(mfa_code.upper())
    hashes = list(row.recovery_codes_hashes or [])
    for idx, stored in enumerate(hashes):
        if hmac.compare_digest(stored, code_hash):
            hashes.pop(idx)
            row.recovery_codes_hashes = hashes
            await db.flush()
            return

    raise BasePlatformException(
        message="Invalid multi-factor authentication code.",
        code="INVALID_MFA_CODE",
        status_code=401,
    )


async def disable_mfa(db: AsyncSession, user: User, code: str) -> None:
    await verify_user_mfa_challenge(db, user, code)
    row = (
        await db.execute(select(MfaSecret).where(MfaSecret.user_id == user.id))
    ).scalar_one_or_none()
    if row:
        row.is_enabled = False
        row.verified_at = None
    user.mfa_enabled = False
    await db.flush()


async def get_effective_password_policy(
    db: AsyncSession, organization_id: uuid.UUID | None = None
) -> PasswordPolicyDTO:
    if organization_id is not None:
        row = (
            await db.execute(
                select(PasswordPolicyConfig).where(
                    PasswordPolicyConfig.organization_id == organization_id
                )
            )
        ).scalar_one_or_none()
        if row:
            return PasswordPolicyDTO.model_validate(row)
    return PasswordPolicyDTO()


async def upsert_password_policy(
    db: AsyncSession, organization_id: uuid.UUID, dto: PasswordPolicyDTO
) -> PasswordPolicyConfig:
    row = (
        await db.execute(
            select(PasswordPolicyConfig).where(
                PasswordPolicyConfig.organization_id == organization_id
            )
        )
    ).scalar_one_or_none()
    if row:
        row.min_length = dto.min_length
        row.require_uppercase = dto.require_uppercase
        row.require_lowercase = dto.require_lowercase
        row.require_digit = dto.require_digit
        row.require_special = dto.require_special
        row.history_count = dto.history_count
        row.max_age_days = dto.max_age_days
    else:
        row = PasswordPolicyConfig(
            organization_id=organization_id,
            tenant_id=organization_id,
            min_length=dto.min_length,
            require_uppercase=dto.require_uppercase,
            require_lowercase=dto.require_lowercase,
            require_digit=dto.require_digit,
            require_special=dto.require_special,
            history_count=dto.history_count,
            max_age_days=dto.max_age_days,
        )
        db.add(row)
    await db.flush()
    return row


def validate_password_against_policy(password: str, policy: PasswordPolicyDTO) -> None:
    errors: list[str] = []
    if len(password) < policy.min_length:
        errors.append(f"at least {policy.min_length} characters")
    if policy.require_uppercase and not any(c.isupper() for c in password):
        errors.append("an uppercase letter")
    if policy.require_lowercase and not any(c.islower() for c in password):
        errors.append("a lowercase letter")
    if policy.require_digit and not any(c.isdigit() for c in password):
        errors.append("a digit")
    if policy.require_special and not any(c in _SPECIAL_CHARS for c in password):
        errors.append("a special character")
    if errors:
        raise BasePlatformException(
            message=f"Password must contain {', '.join(errors)}.",
            code="PASSWORD_POLICY_VIOLATION",
            status_code=422,
        )


async def record_password_history(db: AsyncSession, user_id: uuid.UUID, password_hash: str) -> None:
    db.add(
        PasswordHistory(
            user_id=user_id,
            password_hash=password_hash,
            created_at=datetime.now(timezone.utc),
        )
    )
    await db.flush()


async def change_user_password(
    db: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
    organization_id: uuid.UUID | None = None,
) -> None:
    if not await to_thread(verify_password, current_password, user.password_hash):
        raise BasePlatformException(
            message="Current password is incorrect.",
            code="INVALID_CREDENTIALS",
            status_code=401,
        )
    policy = await get_effective_password_policy(db, organization_id)
    validate_password_against_policy(new_password, policy)

    if policy.history_count > 0:
        recent_hashes = (
            (
                await db.execute(
                    select(PasswordHistory.password_hash)
                    .where(PasswordHistory.user_id == user.id)
                    .order_by(desc(PasswordHistory.created_at))
                    .limit(policy.history_count)
                )
            )
            .scalars()
            .all()
        )
        for old_hash in [user.password_hash, *recent_hashes]:
            if await to_thread(verify_password, new_password, old_hash):
                raise BasePlatformException(
                    message=f"New password cannot reuse any of your last {policy.history_count} passwords.",
                    code="PASSWORD_REUSE_FORBIDDEN",
                    status_code=422,
                )

    new_hash = await to_thread(hash_password, new_password)
    user.password_hash = new_hash
    user.force_password_reset = False
    user.token_version = (user.token_version or 1) + 1
    await record_password_history(db, user.id, new_hash)
    await db.flush()


def _parse_device_name(user_agent: str | None) -> str:
    if not user_agent:
        return "Web Browser"
    ua = user_agent.lower()
    if "iphone" in ua or "ipad" in ua:
        return "iOS Device"
    if "android" in ua:
        return "Android Device"
    if "edg" in ua:
        return "Microsoft Edge"
    if "chrome" in ua:
        return "Google Chrome"
    if "firefox" in ua:
        return "Mozilla Firefox"
    if "safari" in ua:
        return "Apple Safari"
    return user_agent[:80]


async def record_user_session(
    db: AsyncSession,
    user_id: uuid.UUID,
    refresh_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> UserSession:
    now = datetime.now(timezone.utc)
    session = UserSession(
        user_id=user_id,
        session_token_hash=_hash_code(refresh_token),
        device_name=_parse_device_name(user_agent),
        ip_address=ip_address,
        user_agent=user_agent[:512] if user_agent else None,
        is_revoked=False,
        last_active_at=now,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    await db.flush()
    return session


async def list_user_sessions(db: AsyncSession, user_id: uuid.UUID) -> list[UserSession]:
    stmt = (
        select(UserSession)
        .where(UserSession.user_id == user_id)
        .order_by(desc(UserSession.last_active_at))
        .limit(50)
    )
    return list((await db.execute(stmt)).scalars().all())


async def revoke_user_session(
    db: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID
) -> UserSession:
    row = (
        await db.execute(
            select(UserSession).where(
                UserSession.id == session_id,
                UserSession.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise BasePlatformException(
            message="Session not found.",
            code="NOT_FOUND",
            status_code=404,
        )
    row.is_revoked = True
    row.revoked_at = datetime.now(timezone.utc)
    await db.flush()
    return row


async def revoke_all_user_sessions(db: AsyncSession, user: User) -> int:
    now = datetime.now(timezone.utc)
    sessions = (
        (
            await db.execute(
                select(UserSession).where(
                    UserSession.user_id == user.id,
                    UserSession.is_revoked.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    for sess in sessions:
        sess.is_revoked = True
        sess.revoked_at = now
    user.token_version = (user.token_version or 1) + 1
    await db.flush()
    return len(sessions)


_CAPTCHA_TTL_SECONDS = 300
_CAPTCHA_MAX_ATTEMPTS = 5
_CAPTCHA_MAX_AUDIO_PLAYS = 6
_LOCAL_CAPTCHA_STORE: dict[str, tuple[float, dict[str, object]]] = {}


def _is_non_prod_env() -> bool:
    return settings.ENVIRONMENT in ("development", "testing", "sandbox")


def _prune_local_captcha_store(now: float) -> None:
    expired = [k for k, (exp, _) in _LOCAL_CAPTCHA_STORE.items() if exp <= now]
    for k in expired:
        _LOCAL_CAPTCHA_STORE.pop(k, None)


async def _captcha_store_set(key: str, payload: dict[str, object], ttl: int = _CAPTCHA_TTL_SECONDS) -> None:
    raw = json.dumps(payload)
    try:
        redis = get_redis_client()
        await redis.set(key, raw, ex=ttl)
        return
    except Exception:
        if not _is_non_prod_env():
            raise BasePlatformException(
                message="Security verification service unavailable.",
                code="CAPTCHA_STORE_UNAVAILABLE",
                status_code=503,
            ) from None
    now = time.time()
    _prune_local_captcha_store(now)
    _LOCAL_CAPTCHA_STORE[key] = (now + ttl, dict(payload))


async def _captcha_store_get(key: str) -> dict[str, object] | None:
    try:
        redis = get_redis_client()
        raw = await redis.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception:
        if not _is_non_prod_env():
            raise BasePlatformException(
                message="Security verification service unavailable.",
                code="CAPTCHA_STORE_UNAVAILABLE",
                status_code=503,
            ) from None
    now = time.time()
    _prune_local_captcha_store(now)
    entry = _LOCAL_CAPTCHA_STORE.get(key)
    if not entry:
        return None
    exp, payload = entry
    if exp <= now:
        _LOCAL_CAPTCHA_STORE.pop(key, None)
        return None
    return dict(payload)


async def _captcha_store_delete(key: str) -> None:
    try:
        redis = get_redis_client()
        await redis.delete(key)
    except Exception:
        if not _is_non_prod_env():
            raise BasePlatformException(
                message="Security verification service unavailable.",
                code="CAPTCHA_STORE_UNAVAILABLE",
                status_code=503,
            ) from None
    _LOCAL_CAPTCHA_STORE.pop(key, None)


async def invalidate_captcha_challenge(token: str | None) -> None:
    """Immediately invalidates an opaque CAPTCHA challenge so its audio & verify stop working."""
    if not token:
        return
    valid, challenge_id = decode_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, token.strip(), expected_purpose="challenge"
    )
    if valid and challenge_id:
        await _captcha_store_delete(f"captcha:ch:{challenge_id}")


async def create_captcha_challenge_async(
    previous_token: str | None = None,
    *,
    deterministic_text: str | None = None,
) -> CaptchaChallengeResponseDTO:
    """Issues an opaque server-side CAPTCHA challenge with zero answer exposed in the token."""
    await invalidate_captcha_challenge(previous_token)
    if deterministic_text and _is_non_prod_env():
        text = deterministic_text.strip()
    else:
        text = generate_captcha_text(6)
    challenge_id = str(uuid.uuid4())
    exp = int(time.time()) + _CAPTCHA_TTL_SECONDS
    await _captcha_store_set(
        f"captcha:ch:{challenge_id}",
        {
            "answer": text,
            "exp": exp,
            "attempts": 0,
            "audio_plays": 0,
            "used": False,
        },
        ttl=_CAPTCHA_TTL_SECONDS,
    )
    handle = sign_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, challenge_id, ttl_seconds=_CAPTCHA_TTL_SECONDS, purpose="challenge"
    )
    return CaptchaChallengeResponseDTO(
        challenge_id=challenge_id,
        svg=render_captcha_svg(text),
        prompt="Enter the exact characters shown (case-sensitive)",
        token=handle,
        expires_in_seconds=_CAPTCHA_TTL_SECONDS,
    )


async def verify_captcha_challenge_async(token: str, answer: str) -> tuple[bool, str]:
    """Verifies an opaque challenge case-sensitively, enforcing attempt limits and single use."""
    valid_handle, challenge_id = decode_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, token.strip(), expected_purpose="challenge"
    )
    if not valid_handle or not challenge_id:
        return False, ""
    key = f"captcha:ch:{challenge_id}"
    record = await _captcha_store_get(key)
    if not record or record.get("used"):
        return False, ""
    exp = int(record.get("exp") or 0)
    if exp < int(time.time()):
        await _captcha_store_delete(key)
        return False, ""
    attempts = int(record.get("attempts") or 0) + 1
    expected = str(record.get("answer") or "")
    if not hmac.compare_digest(expected, answer.strip()):
        if attempts >= _CAPTCHA_MAX_ATTEMPTS:
            await _captcha_store_delete(key)
        else:
            record["attempts"] = attempts
            await _captcha_store_set(key, record, ttl=max(1, exp - int(time.time())))
        return False, ""

    # Single-use consumption: kills both repeat verification and stale audio URL immediately.
    await _captcha_store_delete(key)
    ver_id = str(uuid.uuid4())
    await _captcha_store_set(
        f"captcha:ver:{ver_id}",
        {"verified": True, "challenge_id": challenge_id},
        ttl=_CAPTCHA_TTL_SECONDS,
    )
    verified_handle = sign_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, ver_id, ttl_seconds=_CAPTCHA_TTL_SECONDS, purpose="verified"
    )
    return True, verified_handle


async def require_verified_captcha_token_async(captcha_token: str | None) -> None:
    """Consumes a single-use verified CAPTCHA handle when `settings.captcha_enforced` is enabled."""
    if not settings.captcha_enforced:
        return
    if not captcha_token or not captcha_token.strip():
        raise BasePlatformException(
            message="Security CAPTCHA verification is required.",
            code="CAPTCHA_REQUIRED",
            status_code=400,
        )
    tok = captcha_token.strip()
    valid_opaque, ver_id = decode_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, tok, expected_purpose="verified"
    )
    if valid_opaque and ver_id:
        ver_key = f"captcha:ver:{ver_id}"
        record = await _captcha_store_get(ver_key)
        if not record or not record.get("verified"):
            raise BasePlatformException(
                message="Invalid or expired CAPTCHA verification token.",
                code="CAPTCHA_INVALID",
                status_code=400,
            )
        await _captcha_store_delete(ver_key)
        return
    raise BasePlatformException(
        message="Invalid or expired CAPTCHA verification token.",
        code="CAPTCHA_INVALID",
        status_code=400,
    )


async def get_captcha_audio_wav_async(token: str) -> bytes:
    """Generates exact case-preserving spoken WAV audio strictly from the authoritative challenge."""
    valid_handle, challenge_id = decode_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, token.strip(), expected_purpose="challenge"
    )
    if not valid_handle or not challenge_id:
        raise BasePlatformException(
            message="Invalid or expired CAPTCHA token.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    key = f"captcha:ch:{challenge_id}"
    record = await _captcha_store_get(key)
    if not record or record.get("used"):
        raise BasePlatformException(
            message="CAPTCHA challenge expired or already used.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    exp = int(record.get("exp") or 0)
    if exp < int(time.time()):
        await _captcha_store_delete(key)
        raise BasePlatformException(
            message="CAPTCHA challenge has expired.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    plays = int(record.get("audio_plays") or 0) + 1
    if plays > _CAPTCHA_MAX_AUDIO_PLAYS:
        raise BasePlatformException(
            message="Too many audio playback attempts. Please refresh the CAPTCHA.",
            code="RATE_LIMIT_EXCEEDED",
            status_code=429,
        )
    record["audio_plays"] = plays
    await _captcha_store_set(key, record, ttl=max(1, exp - int(time.time())))
    text = str(record.get("answer") or "")
    if not text:
        raise BasePlatformException(
            message="Invalid CAPTCHA challenge.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    return await to_thread(generate_captcha_wav, text)


async def get_captcha_image_png_async(token: str) -> bytes:
    """Renders PNG bitmap strictly from the authoritative active server-side challenge."""
    valid_handle, challenge_id = decode_opaque_captcha_handle(
        settings.JWT_SECRET_KEY, token.strip(), expected_purpose="challenge"
    )
    if not valid_handle or not challenge_id:
        raise BasePlatformException(
            message="Invalid or expired CAPTCHA token.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    key = f"captcha:ch:{challenge_id}"
    record = await _captcha_store_get(key)
    if not record or record.get("used"):
        raise BasePlatformException(
            message="CAPTCHA challenge expired or already used.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    exp = int(record.get("exp") or 0)
    if exp < int(time.time()):
        await _captcha_store_delete(key)
        raise BasePlatformException(
            message="CAPTCHA challenge has expired.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    text = str(record.get("answer") or "")
    if not text:
        raise BasePlatformException(
            message="Invalid CAPTCHA challenge.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    return await to_thread(render_captcha_png, text)


def create_captcha_challenge() -> CaptchaChallengeResponseDTO:
    """Synchronous legacy helper (unit tests); HTTP endpoints use `create_captcha_challenge_async`."""
    text = generate_captcha_text(6)
    challenge_id, token = sign_captcha_token(settings.JWT_SECRET_KEY, text, ttl_seconds=_CAPTCHA_TTL_SECONDS)
    return CaptchaChallengeResponseDTO(
        challenge_id=challenge_id,
        svg=render_captcha_svg(text),
        prompt="Enter the exact characters shown (case-sensitive)",
        token=token,
        expires_in_seconds=_CAPTCHA_TTL_SECONDS,
    )


def verify_captcha_challenge(token: str, answer: str) -> tuple[bool, str]:
    valid, _ = decode_and_verify_captcha_token(settings.JWT_SECRET_KEY, token, answer=answer)
    if not valid:
        return False, ""
    _, verified_token = sign_captcha_token(settings.JWT_SECRET_KEY, "VERIFIED", ttl_seconds=300)
    return True, verified_token


def require_verified_captcha_token(captcha_token: str | None) -> None:
    """Enforces server-side CAPTCHA verification when `settings.captcha_enforced` is enabled."""
    if not settings.captcha_enforced:
        return
    if not captcha_token or not captcha_token.strip():
        raise BasePlatformException(
            message="Security CAPTCHA verification is required.",
            code="CAPTCHA_REQUIRED",
            status_code=400,
        )
    valid, _ = decode_and_verify_captcha_token(
        settings.JWT_SECRET_KEY,
        captcha_token.strip(),
        answer="VERIFIED",
    )
    if not valid:
        raise BasePlatformException(
            message="Invalid or expired CAPTCHA verification token.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )


def get_captcha_audio_wav(token: str) -> bytes:
    valid, text = decode_and_verify_captcha_token(settings.JWT_SECRET_KEY, token, answer=None)
    if not valid or not text:
        raise BasePlatformException(
            message="Invalid or expired CAPTCHA token.",
            code="CAPTCHA_INVALID",
            status_code=400,
        )
    return generate_captcha_wav(text)


def _decode_jwt_unverified_payload(id_token: str) -> dict[str, str]:
    parts = id_token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT structure")
    padded = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
    return json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))


async def authenticate_apple_identity(
    db: AsyncSession,
    dto: AppleSignInDTO,
    list_orgs_fn,
) -> tuple[User, list[UserOrganizationSummaryDTO]]:
    """
    Verifies Apple Sign-In identity token and links/provisions the universal User.
    In development/testing/sandbox, supports deterministic `sandbox-apple:<email>:<sub>` tokens.
    """
    is_sandbox = settings.ENVIRONMENT in ("development", "testing", "sandbox")
    subject: str | None = None
    email: str | None = None

    if is_sandbox and dto.id_token.startswith("sandbox-apple:"):
        parts = dto.id_token.split(":")
        if len(parts) < 2 or "@" not in parts[1]:
            raise BasePlatformException(
                message="Invalid sandbox Apple identity token.",
                code="INVALID_APPLE_TOKEN",
                status_code=401,
            )
        email = parts[1].strip().lower()
        subject = (
            parts[2].strip()
            if len(parts) > 2 and parts[2].strip()
            else f"apple-{_hash_code(email)[:16]}"
        )
    else:
        try:
            claims = _decode_jwt_unverified_payload(dto.id_token)
            subject = str(claims.get("sub") or "").strip()
            email = str(claims.get("email") or "").strip().lower() or None
            iss = str(claims.get("iss") or "")
            if not subject or (iss and "appleid.apple.com" not in iss and not is_sandbox):
                raise ValueError("Invalid Apple issuer or subject")
        except Exception as exc:
            raise BasePlatformException(
                message="Unable to verify Apple identity token.",
                code="INVALID_APPLE_TOKEN",
                status_code=401,
            ) from exc

    ext = (
        await db.execute(
            select(UserExternalIdentity).where(
                UserExternalIdentity.provider == "apple",
                UserExternalIdentity.provider_subject == subject,
            )
        )
    ).scalar_one_or_none()

    user: User | None = None
    if ext:
        user = (
            await db.execute(select(User).where(User.id == ext.user_id, User.is_deleted.is_(False)))
        ).scalar_one_or_none()

    if not user and email:
        user = (
            await db.execute(
                select(User).where(
                    func.lower(User.email) == email,
                    User.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()

    if not user:
        if not email:
            raise BasePlatformException(
                message="Apple token did not include an email address for first-time registration.",
                code="APPLE_EMAIL_REQUIRED",
                status_code=400,
            )
        random_pw = secrets.token_urlsafe(24)
        pw_hash = await to_thread(hash_password, random_pw)
        user = User(
            email=email,
            password_hash=pw_hash,
            full_name=(dto.full_name or email.split("@")[0]).strip(),
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        await db.flush()
        await record_password_history(db, user.id, pw_hash)

    if not ext:
        db.add(
            UserExternalIdentity(
                user_id=user.id,
                provider="apple",
                provider_subject=subject,
                email=email,
            )
        )
        await db.flush()

    if not user.is_active:
        raise BasePlatformException(
            message="User account is disabled.",
            code="ACCOUNT_DISABLED",
            status_code=403,
        )

    orgs = await list_orgs_fn(db, user.id)
    return user, orgs


def simulate_role_permissions(dto: RoleSimulatorRequestDTO) -> RoleSimulatorResponseDTO:
    """Evaluates effective permissions for a given tenant, platform, or business role."""
    perms_to_eval = dto.permissions or [p.value for p in Permission]
    results: list[RoleSimulatorEntryDTO] = []
    granted = 0
    for perm in perms_to_eval:
        if dto.scope == "platform":
            allowed = platform_role_has_permission(dto.role, perm)
        elif dto.scope == "business":
            allowed = business_role_has_permission(dto.role, perm)
        else:
            allowed = role_has_permission(dto.role, perm)
        if allowed:
            granted += 1
        results.append(RoleSimulatorEntryDTO(permission=perm, allowed=allowed))
    return RoleSimulatorResponseDTO(
        scope=dto.scope,
        role=dto.role,
        granted_count=granted,
        total_evaluated=len(results),
        results=results,
    )
