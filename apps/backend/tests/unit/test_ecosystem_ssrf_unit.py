"""Unit tests for Phase 4 SSRF webhook URL validation."""

from __future__ import annotations

import pytest

from app.core.exceptions import ValidationException
from app.modules.platform_ops.governance_ecosystem import _validate_public_https_url


def test_validate_public_https_url_accepts_public_domain(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))
        ],
    )
    assert (
        _validate_public_https_url("https://hooks.example.com/socionai")
        == "https://hooks.example.com/socionai"
    )


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000/hook",
        "http://127.0.0.1/hook",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.1/internal",
        "ftp://example.com/file",
    ],
)
def test_validate_public_https_url_rejects_ssrf_targets(bad_url: str) -> None:
    with pytest.raises(ValidationException):
        _validate_public_https_url(bad_url)
