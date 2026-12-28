"""Sandbox email cannot escape through an inherited SMTP transport or DNS change."""

from __future__ import annotations

import logging
import socket
from unittest.mock import MagicMock

import pytest

from app.common import email
from app.core.config import Settings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    configured = Settings(_env_file=None, ENVIRONMENT="testing")
    monkeypatch.setattr(email, "get_settings", lambda: configured)
    return configured


async def send() -> email.EmailSendResult:
    return await email.EmailService.send_email(
        None,
        email.EmailSendRequest(to_emails=["person@example.test"], subject="Test", text_body="Test"),
    )


@pytest.mark.parametrize("environment", ["development", "testing", "sandbox", "qa"])
async def test_sandbox_refuses_smtp_provider_before_network_access(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, environment: str
) -> None:
    settings.ENVIRONMENT = environment
    settings.ENABLE_SANDBOX_MODE = environment == "qa"
    settings.EMAIL_PROVIDER = "smtp"
    settings.SMTP_HOST = "smtp.example.test"
    network = MagicMock(side_effect=AssertionError("Sandbox must not open SMTP."))
    monkeypatch.setattr(email.smtplib, "SMTP", network)
    result = await send()
    assert result.status == "FAILED"
    assert (
        result.error_message
        == "Sandbox email requires the local capture inbox or disabled delivery."
    )
    network.assert_not_called()


@pytest.mark.parametrize(
    ("host", "resolved"),
    [
        ("smtp.example.test", "127.0.0.1"),
        ("localhost", "93.184.216.34"),
        ("mailpit", "93.184.216.34"),
        ("dev-mail", "169.254.169.254"),
        ("mailpit", "0.0.0.0"),
    ],
)
async def test_capture_rejects_unapproved_hosts_and_dns_addresses(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, host: str, resolved: str
) -> None:
    settings.SMTP_HOST = host
    monkeypatch.setattr(
        email.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (resolved, 1025))],
    )
    network = MagicMock(side_effect=AssertionError("Refused capture must not open SMTP."))
    monkeypatch.setattr(email.smtplib, "SMTP", network)
    assert (await send()).status == "FAILED"
    network.assert_not_called()


@pytest.mark.parametrize("host", ["mailpit", "dev-mail", "socionai-e2e-" + "a" * 32 + "-mail"])
async def test_container_capture_pins_the_validated_private_address(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, host: str
) -> None:
    settings.SMTP_HOST = host
    monkeypatch.setattr(
        email.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("172.18.0.3", 1025))],
    )
    network = MagicMock()
    monkeypatch.setattr(email.smtplib, "SMTP", network)
    assert (await send()).status == "SENT"
    network.assert_called_once_with("172.18.0.3", 1025, timeout=10)
    network.return_value.__enter__.return_value.send_message.assert_called_once()


@pytest.mark.parametrize("field", ["SMTP_USERNAME", "SMTP_PASSWORD", "EMAIL_USE_TLS"])
async def test_capture_never_sends_inherited_relay_credentials(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    setattr(settings, field, True if field == "EMAIL_USE_TLS" else "private-relay-value")
    network = MagicMock()
    monkeypatch.setattr(email.smtplib, "SMTP", network)
    assert (await send()).status == "FAILED"
    network.assert_not_called()


async def test_explicit_non_sandbox_smtp_is_preserved_without_leaking_provider_errors(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    settings.ENVIRONMENT = "qa"
    settings.ENABLE_SANDBOX_MODE = False
    settings.EMAIL_PROVIDER = "smtp"
    settings.SMTP_HOST = "smtp.example.test"
    network = MagicMock(side_effect=OSError("private-provider-value"))
    monkeypatch.setattr(email.smtplib, "SMTP", network)
    with caplog.at_level(logging.WARNING):
        result = await send()
    network.assert_called_once_with("smtp.example.test", 1025, timeout=10)
    assert result.status == "FAILED"
    assert result.error_message == "Email delivery is unavailable. Please try again later."
    assert "private-provider-value" not in caplog.text
    assert "private-provider-value" not in str(result)
