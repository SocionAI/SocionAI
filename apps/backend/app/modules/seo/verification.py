"""
Domain Ownership Verification Engine (Prompt 36 Section 4).

Supports DNS TXT records, HTML verification files, and HTML <meta> tags.
Never claims a domain is verified unless verification succeeds; never modifies customer DNS.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.ssrf import SSRFBlockedException, validate_external_url
from app.modules.seo.analyzers import parse_html_signals


def generate_verification_challenge(*, domain_name: str, method: str) -> tuple[str, str, str]:
    """Returns (challenge_token, expected_record_target, expected_record_value)."""
    token = f"damco-verify-{secrets.token_urlsafe(24)}"
    clean_domain = domain_name.strip().lower().rstrip(".")
    if method == "DNS_TXT":
        return token, f"_damco-verification.{clean_domain}", f"damco-site-verification={token}"
    if method == "HTML_FILE":
        return (
            token,
            f"https://{clean_domain}/.well-known/{token}.html",
            f"damco-site-verification: {token}",
        )
    return (
        token,
        f"https://{clean_domain}/",
        f'<meta name="damco-site-verification" content="{token}" />',
    )


async def verify_domain_challenge(
    *,
    domain_name: str,
    method: str,
    challenge_token: str,
    expected_target: str,
    expected_value: str,
    simulate_verified: bool | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    dns_txt_resolver: Callable[[str], list[str]] | None = None,
) -> tuple[bool, str | None, dict[str, Any]]:
    """
    Executes domain verification cleanly. In DEV/sandbox/test mode, verification fails by default
    unless `simulate_verified=True` OR an actual mock transport/DNS resolver returns the expected token.
    """
    settings = get_settings()
    is_sandbox = bool(
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )

    if simulate_verified is True:
        if not is_sandbox:
            return False, "Simulated domain verification is disabled outside DEV/sandbox.", {}
        return True, None, {"mode": "SANDBOX_EXPLICIT_VERIFY", "target": expected_target}
    if simulate_verified is False:
        return False, "Verification token not found at target.", {"mode": "SANDBOX_FAIL"}

    if method == "DNS_TXT":
        if dns_txt_resolver is not None:
            records = dns_txt_resolver(expected_target)
            if any(expected_value in r for r in records):
                return True, None, {"mode": "DNS_TXT_MATCH", "records": records}
            return (
                False,
                f"DNS TXT record '{expected_value}' not found at '{expected_target}'.",
                {"records_seen": records},
            )
        return (
            False,
            f"DNS TXT record '{expected_value}' could not be confirmed automatically at '{expected_target}'.",
            {"method": "DNS_TXT"},
        )

    try:
        await validate_external_url(expected_target, require_https=False, resolve_dns=True)
    except SSRFBlockedException as exc:
        return False, exc.message, {"ssrf_blocked": True}

    client_kwargs: dict[str, Any] = {"timeout": 10.0, "follow_redirects": False}
    if transport is not None:
        client_kwargs["transport"] = transport

    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            resp = await client.get(expected_target)
    except Exception as exc:
        return False, f"Failed to reach verification target: {type(exc).__name__}", {}

    if resp.status_code != 200:
        return (
            False,
            f"Verification endpoint returned HTTP {resp.status_code}.",
            {"status_code": resp.status_code},
        )

    if method == "HTML_FILE":
        if expected_value in resp.text or challenge_token in resp.text:
            return True, None, {"mode": "HTML_FILE_MATCH", "status_code": 200}
        return False, "Verification file content did not match expected token.", {}

    # META_TAG
    sig = parse_html_signals(resp.text)
    if (
        f'content="{challenge_token}"' in resp.text
        or (sig.open_graph.get("damco-site-verification") == challenge_token)
        or (
            f'name="damco-site-verification" content="{challenge_token}"' in resp.text
            or f"name='damco-site-verification' content='{challenge_token}'" in resp.text
        )
    ):
        return True, None, {"mode": "META_TAG_MATCH", "status_code": 200}
    return False, "Expected <meta name='damco-site-verification'> tag was not found.", {}
