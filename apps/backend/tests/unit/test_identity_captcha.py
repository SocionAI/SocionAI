"""Unit tests for server-side CAPTCHA enforcement, exact speech audio, opaque challenges, and auth challenge state."""

from __future__ import annotations

import base64
import uuid

import pytest

from app.core.config import settings
from app.core.exceptions import BasePlatformException
from app.modules.identity import auth_challenge_service as auth_ch
from app.modules.identity import iam_security_service as iam_sec
from app.modules.identity.captcha_utils import (
    generate_captcha_wav,
    render_captcha_png,
    sign_captcha_token,
    spoken_captcha_phrase,
)


def test_captcha_not_enforced_in_testing_env() -> None:
    assert settings.ENVIRONMENT == "testing"
    assert settings.captcha_enforced is False
    iam_sec.require_verified_captcha_token(None)


def test_captcha_enforced_rejects_missing_and_invalid_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "CAPTCHA_ENFORCED", True)
    assert settings.captcha_enforced is True

    with pytest.raises(BasePlatformException) as missing_exc:
        iam_sec.require_verified_captcha_token(None)
    assert missing_exc.value.code == "CAPTCHA_REQUIRED"
    assert missing_exc.value.status_code == 400

    # Raw unverified challenge token (text != "VERIFIED") must be rejected
    _, raw_challenge_token = sign_captcha_token(settings.JWT_SECRET_KEY, "ABC123", ttl_seconds=300)
    with pytest.raises(BasePlatformException) as raw_exc:
        iam_sec.require_verified_captcha_token(raw_challenge_token)
    assert raw_exc.value.code == "CAPTCHA_INVALID"

    # Expired verified token must be rejected
    _, expired_token = sign_captcha_token(settings.JWT_SECRET_KEY, "VERIFIED", ttl_seconds=-10)
    with pytest.raises(BasePlatformException) as exp_exc:
        iam_sec.require_verified_captcha_token(expired_token)
    assert exp_exc.value.code == "CAPTCHA_INVALID"

    # Tampered token must be rejected
    with pytest.raises(BasePlatformException) as tampered_exc:
        iam_sec.require_verified_captcha_token("not-a-valid-token")
    assert tampered_exc.value.code == "CAPTCHA_INVALID"

    # Valid VERIFIED token succeeds
    _, verified_token = sign_captcha_token(settings.JWT_SECRET_KEY, "VERIFIED", ttl_seconds=300)
    iam_sec.require_verified_captcha_token(verified_token)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("Ad4gP", "Capital A, d, four, g, capital P."),
        ("aB7xK", "a, capital B, seven, x, capital K."),
        ("M9pQr", "Capital M, nine, p, capital Q, r."),
        ("zT4N2", "z, capital T, four, capital N, two."),
    ],
)
def test_spoken_captcha_phrase_preserves_exact_order_and_case(code: str, expected: str) -> None:
    phrase = spoken_captcha_phrase(code)
    assert phrase == expected
    assert "security code" not in phrase.lower()


def test_generate_captcha_wav_returns_riff_wave_bytes() -> None:
    import io
    import wave

    wav = generate_captcha_wav("Ad4gP")
    assert wav.startswith(b"RIFF")
    assert b"WAVE" in wav[:16]
    assert len(wav) > 1000
    with wave.open(io.BytesIO(wav), "rb") as reader:
        duration_sec = reader.getnframes() / float(reader.getframerate() or 16000)
    assert 0.5 <= duration_sec <= 5.5


@pytest.mark.asyncio
async def test_opaque_captcha_lifecycle_no_answer_leak_case_sensitive_and_stale_audio_rejected() -> None:
    first = await iam_sec.create_captcha_challenge_async(deterministic_text="Ad4gP")
    decoded = base64.urlsafe_b64decode(first.token.encode("ascii")).decode("utf-8")
    assert "Ad4gP" not in decoded
    assert "ad4gp" not in decoded.lower()

    # Wrong case must fail!
    ok_wrong_case, _ = await iam_sec.verify_captcha_challenge_async(first.token, "ad4gp")
    assert ok_wrong_case is False

    # Audio and PNG image both work while active (without leaking text)
    wav_bytes = await iam_sec.get_captcha_audio_wav_async(first.token)
    assert wav_bytes.startswith(b"RIFF")
    png_bytes = render_captcha_png("Ad4gP")
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert b"Ad4gP" not in png_bytes
    api_png = await iam_sec.get_captcha_image_png_async(first.token)
    assert api_png.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(api_png) > 500

    # Refresh with previous_token must immediately invalidate old challenge, audio & image
    second = await iam_sec.create_captcha_challenge_async(
        previous_token=first.token, deterministic_text="aB7xK"
    )
    with pytest.raises(BasePlatformException) as stale_audio:
        await iam_sec.get_captcha_audio_wav_async(first.token)
    assert stale_audio.value.code == "CAPTCHA_INVALID"
    with pytest.raises(BasePlatformException) as stale_png:
        await iam_sec.get_captcha_image_png_async(first.token)
    assert stale_png.value.code == "CAPTCHA_INVALID"

    # Exact case succeeds and consumes challenge (single-use)
    ok_exact, ver_handle = await iam_sec.verify_captcha_challenge_async(second.token, "aB7xK")
    assert ok_exact is True
    assert ver_handle

    # Replay verify, stale audio, and stale image after verification must all fail
    replay_ok, _ = await iam_sec.verify_captcha_challenge_async(second.token, "aB7xK")
    assert replay_ok is False
    with pytest.raises(BasePlatformException):
        await iam_sec.get_captcha_audio_wav_async(second.token)
    with pytest.raises(BasePlatformException):
        await iam_sec.get_captcha_image_png_async(second.token)


@pytest.mark.asyncio
async def test_opaque_auth_challenge_requires_all_channels_and_prevents_replay() -> None:
    uid = uuid.uuid4()
    token, state = await auth_ch.create_auth_challenge(
        user_id=uid,
        purpose="REGISTER",
        required_channels=["email", "mobile"],
        email_verified=False,
        mobile_verified=False,
    )
    assert auth_ch.is_challenge_complete(state) is False

    state["email_verified"] = True
    await auth_ch.update_auth_challenge(token, state)
    assert auth_ch.is_challenge_complete(await auth_ch.get_auth_challenge(token)) is False

    state["mobile_verified"] = True
    await auth_ch.update_auth_challenge(token, state)
    assert auth_ch.is_challenge_complete(await auth_ch.get_auth_challenge(token)) is True

    await auth_ch.consume_auth_challenge(token)
    with pytest.raises(BasePlatformException) as expired_exc:
        await auth_ch.get_auth_challenge(token)
    assert expired_exc.value.status_code == 401
