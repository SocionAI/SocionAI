"""
Core Security Utilities: Password Hashing, JWT Lifecycle & Token Cryptography.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from app.core.config import get_settings

settings = get_settings()


def derive_aes_256_key(raw_key: str) -> bytes:
    """
    Normalizes an encoded or passphrase-based AES key string into an exact 32-byte (256-bit) key.
    Uses raw decoded bytes when Base64 decodes cleanly to 32 bytes; otherwise derives via SHA-256.
    """
    if not raw_key or not raw_key.strip():
        raise ValueError("Encryption key material must not be empty.")
    stripped = raw_key.strip()
    try:
        decoded = base64.b64decode(stripped, validate=True)
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass
    if len(stripped.encode("utf-8")) == 32:
        return stripped.encode("utf-8")
    return hashlib.sha256(stripped.encode("utf-8")).digest()


def encrypt_aes_256_gcm(
    plaintext: str,
    key: bytes,
    *,
    key_version: str = "v1",
    aad: bytes | None = None,
) -> str:
    """
    Encrypts sensitive plaintext using AES-256-GCM with a unique 12-byte CSPRNG IV per call.
    Envelope layout: '<key_version>:<base64url(iv_12B + ciphertext + auth_tag_16B)>'.
    """
    if len(key) != 32:
        raise ValueError("AES-256-GCM requires an exact 32-byte key.")
    iv = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext_and_tag = aesgcm.encrypt(iv, plaintext.encode("utf-8"), aad)
    blob = iv + ciphertext_and_tag
    return f"{key_version}:{_b64url_encode(blob)}"


def decrypt_aes_256_gcm(
    encrypted_envelope: str,
    keys_by_version: dict[str, bytes],
    *,
    aad: bytes | None = None,
) -> tuple[str, str]:
    """
    Decrypts an AES-256-GCM encrypted envelope, verifying the GCM authentication tag and AAD.
    Returns (plaintext, key_version).
    """
    if ":" not in encrypted_envelope:
        raise ValueError("Malformed encrypted token envelope format.")
    key_version, encoded_blob = encrypted_envelope.split(":", 1)
    key = keys_by_version.get(key_version)
    if key is None:
        raise KeyError(f"Encryption key version '{key_version}' is not loaded in active key ring.")
    if len(key) != 32:
        raise ValueError("AES-256-GCM requires an exact 32-byte key.")
    blob = _b64url_decode(encoded_blob)
    if len(blob) < 28:  # 12B IV + >=0B ciphertext + 16B GCM auth tag
        raise ValueError("Corrupted encrypted envelope: insufficient length.")
    iv = blob[:12]
    ciphertext_and_tag = blob[12:]
    plaintext_bytes = AESGCM(key).decrypt(iv, ciphertext_and_tag, aad)
    return plaintext_bytes.decode("utf-8"), key_version


def generate_pkce_pair() -> tuple[str, str]:
    """Generates RFC 7636 S256 PKCE (code_verifier, code_challenge)."""
    verifier = _b64url_encode(os.urandom(32))
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = _b64url_encode(digest)
    return verifier, challenge


def generate_oauth_token() -> tuple[str, str]:
    """Generates a cryptographically random state/nonce token and its SHA-256 digest."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_password(password: str) -> str:
    """SEC-001: Store new passwords as salted Argon2id PHC strings."""
    return Argon2id(
        salt=os.urandom(16), length=32, iterations=3, lanes=1, memory_cost=64 * 1024
    ).derive_phc_encoded(password.encode("utf-8"))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify Argon2id and preserve access for existing PBKDF2 accounts."""
    try:
        if hashed_password.startswith("$argon2id$"):
            Argon2id.verify_phc_encoded(plain_password.encode("utf-8"), hashed_password)
            return True
        parts = hashed_password.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            return False
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected_dk = bytes.fromhex(parts[3])
        actual_dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual_dk, expected_dk)
    except InvalidKey, ValueError, TypeError, OverflowError:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")


def _b64url_decode(segment: str) -> bytes:
    rem = len(segment) % 4
    if rem:
        segment += "=" * (4 - rem)
    return base64.urlsafe_b64decode(segment)


def _create_jwt(
    subject: str | uuid.UUID,
    expires_delta: timedelta,
    token_type: str,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    header = {"alg": "HS256", "typ": "JWT"}
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)

    h_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    p_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    signing_input = f"{_b64url_encode(h_bytes)}.{_b64url_encode(p_bytes)}".encode("utf-8")
    signature = hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{signing_input.decode('utf-8')}.{_b64url_encode(signature)}"


def _decode_jwt(token: str) -> dict[str, Any] | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, p_b64, sig_b64 = parts
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        if not isinstance(header, dict) or header.get("alg") != "HS256":
            return None

        signing_input = f"{parts[0]}.{p_b64}".encode("utf-8")
        expected_sig = hmac.new(
            settings.JWT_SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        actual_sig = _b64url_decode(sig_b64)

        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        if not isinstance(payload, dict):
            return None
        exp = payload.get("exp")
        if type(exp) is not int or exp <= int(time.time()):
            return None
        if not isinstance(payload.get("sub"), str) or not payload["sub"]:
            return None
        return payload
    except Exception:
        return None


def create_access_token(
    subject: str | uuid.UUID,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Creates a cryptographically signed HMAC-SHA256 JWT access token."""
    delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return _create_jwt(subject, delta, token_type="access", extra_claims=extra_claims)


def create_refresh_token(
    subject: str | uuid.UUID,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Creates a cryptographically signed HMAC-SHA256 JWT refresh token."""
    delta = expires_delta or timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return _create_jwt(subject, delta, token_type="refresh", extra_claims=extra_claims)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decodes and validates an access JWT token signature, type, and expiration."""
    payload = _decode_jwt(token)
    if not payload:
        return None
    if payload.get("type") != "access":
        return None
    return payload


def decode_refresh_token(token: str) -> dict[str, Any] | None:
    """Decodes and validates a refresh JWT token signature, type, and expiration."""
    payload = _decode_jwt(token)
    if not payload or payload.get("type") != "refresh":
        return None
    return payload


def generate_invitation_token() -> tuple[str, str]:
    """Generates a secure random invitation token and its SHA-256 hash."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    return raw_token, token_hash


def hash_token(raw_token: str) -> str:
    """Returns SHA-256 hex digest of a raw token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
