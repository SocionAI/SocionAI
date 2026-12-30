"""Tests for Automated URL Phishing & Threat Analysis SOAR (NixGuard AI / Hybrid)."""

from __future__ import annotations

import hashlib
import hmac
import time
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.core.exceptions import ValidationException
from app.modules.platform_ops import url_threat_service
from app.modules.platform_ops.url_threat_service import (
    _compute_heuristic_signals,
    _score_to_severity,
    _synthesize_native_verdict,
    verify_url_threat_webhook_signature,
)


def test_heuristic_signals_detect_phishing_brand_and_suspicious_tld() -> None:
    signals = _compute_heuristic_signals(
        "http://paypal-secure-login.verify-account.tk/signin/confirm-identity",
        [
            {"hop": 1, "url": "http://bit.ly/3xFake", "status_code": 302},
            {"hop": 2, "url": "http://tiny.cc/2", "status_code": 302},
            {
                "hop": 3,
                "url": "http://paypal-secure-login.verify-account.tk/signin",
                "status_code": 200,
            },
        ],
    )
    assert signals["heuristic_score"] >= 75
    assert any("brand impersonation" in item.lower() for item in signals["indicators"])
    assert any("high-abuse tld" in item.lower() for item in signals["indicators"])

    verdict = _synthesize_native_verdict(
        url="http://paypal-secure-login.verify-account.tk/signin/confirm-identity",
        final_url="http://paypal-secure-login.verify-account.tk/signin/confirm-identity",
        heuristic_score=signals["heuristic_score"],
        indicators=signals["indicators"],
        iocs={
            "domains": ["paypal-secure-login.verify-account.tk"],
            "resolved_ips": ["203.0.113.10"],
        },
    )
    assert verdict["verdict"] in {"PHISHING", "MALWARE"}
    assert _score_to_severity(verdict["risk_score"], verdict["verdict"]) in {"HIGH", "CRITICAL"}


def test_heuristic_signals_safe_official_domain() -> None:
    signals = _compute_heuristic_signals("https://www.google.com/about", [])
    assert signals["heuristic_score"] == 0
    assert signals["indicators"] == []
    verdict = _synthesize_native_verdict(
        url="https://www.google.com/about",
        final_url="https://www.google.com/about",
        heuristic_score=signals["heuristic_score"],
        indicators=signals["indicators"],
        iocs={"domains": ["www.google.com"], "resolved_ips": []},
    )
    assert verdict["verdict"] == "SAFE"
    assert _score_to_severity(verdict["risk_score"], verdict["verdict"]) == "LOW"


def test_webhook_hmac_verification_and_replay_rejection() -> None:
    secret = "test_soar_webhook_secret_123456"
    body = b'{"url":"https://phish.example.tk/login"}'
    now_ts = str(int(time.time()))
    sig = hmac.new(
        secret.encode("utf-8"),
        f"{now_ts}.".encode() + body,
        hashlib.sha256,
    ).hexdigest()

    fake_settings = SimpleNamespace(
        ENVIRONMENT="production",
        URL_THREAT_WEBHOOK_SECRET=secret,
        WEBHOOK_REPLAY_WINDOW_SECONDS=300,
    )
    with patch.object(url_threat_service, "get_settings", return_value=fake_settings):
        verify_url_threat_webhook_signature(
            raw_body=body,
            signature_header=f"sha256={sig}",
            timestamp_header=now_ts,
        )

        with pytest.raises(ValidationException, match="Invalid webhook HMAC signature"):
            verify_url_threat_webhook_signature(
                raw_body=body,
                signature_header="sha256=deadbeef",
                timestamp_header=now_ts,
            )

        stale_ts = str(int(time.time()) - 600)
        with pytest.raises(ValidationException, match="replay window"):
            verify_url_threat_webhook_signature(
                raw_body=body,
                signature_header=f"sha256={sig}",
                timestamp_header=stale_ts,
            )


@pytest.mark.asyncio
async def test_analyze_url_threat_blocks_ssrf_targets() -> None:
    with pytest.raises(ValidationException, match="SSRF safety policy"):
        await url_threat_service.analyze_url_threat(
            db=None,  # type: ignore[arg-type]
            url="http://169.254.169.254/latest/meta-data/",
            probe_live=False,
        )
