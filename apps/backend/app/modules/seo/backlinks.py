"""
Extensible Backlink Provider Port & Credential Vault Helpers (Prompt 36 Section 12).

Does NOT build a misleading backlink database from incomplete crawling.
If no backlink provider is connected/configured, returns honest `UNAVAILABLE` status.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from app.core.config import get_settings
from app.core.security import decrypt_aes_256_gcm, derive_aes_256_key, encrypt_aes_256_gcm


@dataclass(frozen=True)
class BacklinkItem:
    referring_domain: str
    source_url: str
    target_url: str
    anchor_text: str | None
    link_type: str
    link_status: str
    first_seen_at: datetime
    last_seen_at: datetime


@dataclass(frozen=True)
class BacklinkFetchResult:
    available: bool
    provider_key: str
    status_reason: str | None
    items: list[BacklinkItem]


class BacklinkProviderPort(Protocol):
    provider_key: str

    async def fetch_backlinks(
        self, *, domain_name: str, api_key: str | None = None
    ) -> BacklinkFetchResult: ...


class UnconfiguredBacklinkProvider:
    provider_key = "none"

    async def fetch_backlinks(
        self, *, domain_name: str, api_key: str | None = None
    ) -> BacklinkFetchResult:
        return BacklinkFetchResult(
            available=False,
            provider_key="none",
            status_reason=(
                "No authorized backlink data provider is connected. Configure a licensed "
                "backlink provider in SEO Admin Settings to view referring domains and backlinks."
            ),
            items=[],
        )


class SandboxMockBacklinkProvider:
    provider_key = "sandbox_backlinks"

    async def fetch_backlinks(
        self, *, domain_name: str, api_key: str | None = None
    ) -> BacklinkFetchResult:
        settings = get_settings()
        if not (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ):
            return BacklinkFetchResult(
                available=False,
                provider_key=self.provider_key,
                status_reason="Sandbox backlink provider is disabled in production.",
                items=[],
            )
        now = datetime.now(timezone.utc)
        clean = domain_name.strip().lower()
        return BacklinkFetchResult(
            available=True,
            provider_key=self.provider_key,
            status_reason=None,
            items=[
                BacklinkItem(
                    referring_domain="directory.example.org",
                    source_url=f"https://directory.example.org/partners/{clean}",
                    target_url=f"https://{clean}/",
                    anchor_text="Enterprise Growth Solutions",
                    link_type="DOFOLLOW",
                    link_status="ACTIVE",
                    first_seen_at=now - timedelta(days=90),
                    last_seen_at=now - timedelta(days=1),
                ),
                BacklinkItem(
                    referring_domain="insights.example.net",
                    source_url="https://insights.example.net/local-seo-benchmarks",
                    target_url=f"https://{clean}/services/local-seo",
                    anchor_text="Local SEO platform",
                    link_type="NOFOLLOW",
                    link_status="ACTIVE",
                    first_seen_at=now - timedelta(days=45),
                    last_seen_at=now - timedelta(days=2),
                ),
            ],
        )


def resolve_backlink_provider(provider_key: str) -> BacklinkProviderPort:
    key = (provider_key or "none").strip().lower()
    if key == "sandbox_backlinks":
        return SandboxMockBacklinkProvider()
    return UnconfiguredBacklinkProvider()


def encrypt_provider_secret(raw_key: str, *, organization_id: uuid.UUID) -> tuple[bytes, str, str]:
    settings = get_settings()
    aes_key = derive_aes_256_key(settings.AES_SECRET_KEY)
    aad = f"org:{organization_id}|seo_backlink".encode("utf-8")
    envelope = encrypt_aes_256_gcm(
        raw_key, key=aes_key, key_version=settings.AES_KEY_VERSION, aad=aad
    )
    masked = f"{raw_key[:4]}...{raw_key[-4:]}" if len(raw_key) > 8 else "****"
    return envelope.encode("utf-8"), settings.AES_KEY_VERSION, masked


def decrypt_provider_secret(blob: bytes | None, *, organization_id: uuid.UUID) -> str | None:
    if not blob:
        return None
    settings = get_settings()
    aes_key = derive_aes_256_key(settings.AES_SECRET_KEY)
    aad = f"org:{organization_id}|seo_backlink".encode("utf-8")
    plaintext, _ver = decrypt_aes_256_gcm(
        blob.decode("utf-8"), {settings.AES_KEY_VERSION: aes_key}, aad=aad
    )
    return plaintext


def sanitize_backlink_metadata(raw: dict[str, Any]) -> dict[str, Any]:
    redacted_keys = {"api_key", "secret", "token", "password", "authorization"}
    return {k: ("***" if k.lower() in redacted_keys else v) for k, v in raw.items()}
