"""Unit tests for server-side CAPTCHA enforcement on auth endpoints."""

from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.exceptions import BasePlatformException
from app.modules.identity import iam_security_service as iam_sec
from app.modules.identity.captcha_utils import sign_captcha_token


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
    _, raw_challenge_token = sign_captcha_token(
        settings.JWT_SECRET_KEY, "ABC123", ttl_seconds=300
    )
    with pytest.raises(BasePlatformException) as raw_exc:
        iam_sec.require_verified_captcha_token(raw_challenge_token)
    assert raw_exc.value.code == "CAPTCHA_INVALID"

    # Expired verified token must be rejected
    _, expired_token = sign_captcha_token(
        settings.JWT_SECRET_KEY, "VERIFIED", ttl_seconds=-10
    )
    with pytest.raises(BasePlatformException) as exp_exc:
        iam_sec.require_verified_captcha_token(expired_token)
    assert exp_exc.value.code == "CAPTCHA_INVALID"

    # Tampered token must be rejected
    with pytest.raises(BasePlatformException) as tampered_exc:
        iam_sec.require_verified_captcha_token("not-a-valid-token")
    assert tampered_exc.value.code == "CAPTCHA_INVALID"

    # Valid VERIFIED token succeeds
    _, verified_token = sign_captcha_token(
        settings.JWT_SECRET_KEY, "VERIFIED", ttl_seconds=300
    )
    iam_sec.require_verified_captcha_token(verified_token)
