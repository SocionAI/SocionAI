"""
Google Search Console (GSC) Adapter implementing IntegrationProviderAdapterPort.
Provides verified webmasters/v3 Search Analytics, Sitemaps, and searchconsole/v1 read-only
URL Inspection with deterministic sandbox responses when ENABLE_SANDBOX_MODE=true.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import status

from app.core.config import get_settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.gsc.client import GscHttpClient, GscProviderException
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.ports.base import (
    CapabilitySpec,
    ConnectionHealthResult,
    DiscoveredExternalAccount,
    IntegrationProviderAdapterPort,
    OAuthTokenBundle,
    SyncPageResult,
    WebhookVerificationResult,
)

GSC_ALLOWED_DIMENSIONS = frozenset(
    {"query", "page", "country", "device", "date", "searchAppearance", "hour"}
)
GSC_ALLOWED_SEARCH_TYPES = frozenset({"web", "image", "video", "news", "discover", "googleNews"})


def _seed_hash(seed: str) -> int:
    return int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16)


class GoogleSearchConsoleAdapter(IntegrationProviderAdapterPort):
    """Google Search Console API adapter with deterministic sandbox mode."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self._sandbox_mode = (
            sandbox_mode
            if sandbox_mode is not None
            else (
                settings.ENABLE_SANDBOX_MODE
                or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            )
        )
        self._client = GscHttpClient(transport=transport)
        self._has_custom_transport = transport is not None

    def _use_mock(self, token: str = "") -> bool:
        if self._has_custom_transport:
            return False
        return self._sandbox_mode or token.startswith("mock_")

    def _check_fault(self, token: str) -> None:
        if "revoked" in token.lower():
            raise GscProviderException(
                "Google Search Console OAuth token expired or revoked.",
                code="OAUTH_REVOKED",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    def get_authorization_url(
        self,
        *,
        provider_key: str,
        authorize_url: str,
        client_id: str,
        redirect_uri: str,
        state: str,
        scopes: list[str],
        code_challenge: str | None = None,
        nonce: str | None = None,
        extra_params: dict[str, Any] | None = None,
    ) -> str:
        spec = PROVIDER_SEEDS_BY_KEY[ProviderKey.GOOGLE_SEARCH_CONSOLE.value]
        params: dict[str, Any] = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes or spec.required_scopes),
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if nonce:
            params["nonce"] = nonce
        if extra_params:
            params.update(extra_params)
        return f"{authorize_url or spec.authorize_url}?{urlencode(params)}"

    async def exchange_authorization_code(
        self,
        *,
        provider_key: str,
        token_url: str,
        code: str,
        redirect_uri: str,
        client_id: str,
        client_secret: str,
        code_verifier: str | None = None,
        scopes: list[str] | None = None,
    ) -> OAuthTokenBundle:
        if self._use_mock(code):
            digest = hashlib.sha256(code.encode("utf-8")).hexdigest()[:16]
            return OAuthTokenBundle(
                access_token=f"mock_gsc_access_{digest}",
                refresh_token=f"mock_gsc_refresh_{digest}",
                expires_in_seconds=3600,
                granted_scopes=scopes or ["https://www.googleapis.com/auth/webmasters.readonly"],
                raw_metadata={"account_type": "GSC_SITE_PROPERTY"},
            )
        spec = PROVIDER_SEEDS_BY_KEY[ProviderKey.GOOGLE_SEARCH_CONSOLE.value]
        raw = await self._client.exchange_code(
            token_url=token_url or spec.token_url,
            client_id=client_id,
            client_secret=client_secret,
            code=code,
            redirect_uri=redirect_uri,
            code_verifier=code_verifier,
        )
        return OAuthTokenBundle(
            access_token=str(raw["access_token"]),
            refresh_token=raw.get("refresh_token"),
            expires_in_seconds=int(raw.get("expires_in", 3600)),
            granted_scopes=str(raw.get("scope", "")).split(),
            raw_metadata={"account_type": "GSC_SITE_PROPERTY"},
        )

    async def refresh_token(
        self,
        *,
        provider_key: str,
        token_url: str,
        refresh_token: str,
        client_id: str,
        client_secret: str,
    ) -> OAuthTokenBundle:
        if self._use_mock(refresh_token):
            digest = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()[:16]
            return OAuthTokenBundle(
                access_token=f"mock_gsc_access_ref_{digest}",
                refresh_token=refresh_token,
                expires_in_seconds=3600,
                granted_scopes=["https://www.googleapis.com/auth/webmasters.readonly"],
                raw_metadata={"account_type": "GSC_SITE_PROPERTY"},
            )
        spec = PROVIDER_SEEDS_BY_KEY[ProviderKey.GOOGLE_SEARCH_CONSOLE.value]
        raw = await self._client.refresh_access_token(
            token_url=token_url or spec.token_url,
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
        )
        return OAuthTokenBundle(
            access_token=str(raw["access_token"]),
            refresh_token=raw.get("refresh_token") or refresh_token,
            expires_in_seconds=int(raw.get("expires_in", 3600)),
            granted_scopes=str(raw.get("scope", "")).split(),
            raw_metadata={"account_type": "GSC_SITE_PROPERTY"},
        )

    async def revoke_token(
        self,
        *,
        provider_key: str,
        revoke_url: str | None,
        token: str,
        client_id: str,
        client_secret: str,
    ) -> bool:
        if self._use_mock(token):
            return True
        spec = PROVIDER_SEEDS_BY_KEY[ProviderKey.GOOGLE_SEARCH_CONSOLE.value]
        target = revoke_url or spec.revoke_url
        if not target:
            return True
        return await self._client.revoke_token(revoke_url=target, token=token)

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        accounts = await self.discover_accounts(
            provider_key=provider_key, access_token=access_token, scopes=scopes
        )
        if accounts:
            return accounts[0]
        return DiscoveredExternalAccount(
            provider_account_id="gsc-account",
            account_name="Google Search Console Account",
            display_name="Google Search Console Account",
            account_type="GSC_SITE_PROPERTY",
            granted_scopes=scopes,
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str] | None = None,
    ) -> list[DiscoveredExternalAccount]:
        self._check_fault(access_token)
        if self._use_mock(access_token):
            return [
                DiscoveredExternalAccount(
                    provider_account_id="sc-domain:socionaigrowth.example.com",
                    account_name="sc-domain:socionaigrowth.example.com",
                    display_name="socionaigrowth.example.com (Domain Property)",
                    account_type="GSC_DOMAIN_PROPERTY",
                    profile_image_url=None,
                    granted_scopes=scopes
                    or ["https://www.googleapis.com/auth/webmasters.readonly"],
                    provider_metadata={
                        "permissionLevel": "siteOwner",
                        "siteUrl": "sc-domain:socionaigrowth.example.com",
                        "profileUrl": "https://socionaigrowth.example.com",
                    },
                ),
                DiscoveredExternalAccount(
                    provider_account_id="https://www.socionaigrowth.example.com/",
                    account_name="https://www.socionaigrowth.example.com/",
                    display_name="https://www.socionaigrowth.example.com/ (URL-Prefix)",
                    account_type="GSC_SITE_PROPERTY",
                    profile_image_url=None,
                    granted_scopes=scopes
                    or ["https://www.googleapis.com/auth/webmasters.readonly"],
                    provider_metadata={
                        "permissionLevel": "siteFullUser",
                        "siteUrl": "https://www.socionaigrowth.example.com/",
                        "profileUrl": "https://www.socionaigrowth.example.com/",
                    },
                ),
            ]
        sites = await self._client.list_sites(access_token=access_token)
        accounts: list[DiscoveredExternalAccount] = []
        for s in sites:
            site_url = str(s.get("siteUrl") or "")
            if not site_url:
                continue
            acct_type = (
                "GSC_DOMAIN_PROPERTY" if site_url.startswith("sc-domain:") else "GSC_SITE_PROPERTY"
            )
            accounts.append(
                DiscoveredExternalAccount(
                    provider_account_id=site_url,
                    account_name=site_url,
                    display_name=site_url,
                    account_type=acct_type,
                    profile_image_url=None,
                    granted_scopes=scopes
                    or ["https://www.googleapis.com/auth/webmasters.readonly"],
                    provider_metadata=dict(s),
                )
            )
        return accounts

    async def validate_connection(
        self,
        *,
        provider_key: str,
        access_token: str,
        token_expires_at: datetime | None,
    ) -> ConnectionHealthResult:
        try:
            sites = await self.discover_accounts(
                provider_key=provider_key, access_token=access_token, scopes=[]
            )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message=f"Connected to Google Search Console ({len(sites)} properties).",
                checked_at=datetime.now(timezone.utc),
            )
        except GscProviderException as exc:
            return ConnectionHealthResult(
                healthy=False,
                status="UNHEALTHY",
                token_valid=exc.code != "OAUTH_REVOKED",
                sanitized_message=exc.message,
                checked_at=datetime.now(timezone.utc),
            )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        return list(PROVIDER_SEEDS_BY_KEY[ProviderKey.GOOGLE_SEARCH_CONSOLE.value].capabilities)

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        return WebhookVerificationResult(
            is_valid=False,
            event_id="",
            event_type="unsupported",
            sanitized_reason="Google Search Console API does not emit push webhooks; polling sync is required.",
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        accounts = await self.discover_accounts(
            provider_key=provider_key, access_token=access_token, scopes=[]
        )
        if not accounts:
            return SyncPageResult(items_processed=0, has_more=False)
        rows = await self.query_search_analytics(
            access_token=access_token,
            site_url=accounts[0].provider_account_id,
            start_date="2026-11-01",
            end_date="2026-11-30",
            dimensions=["query"],
            row_limit=50,
            start_row=int(cursor or 0),
        )
        return SyncPageResult(
            items_processed=len(rows.get("rows", [])),
            next_cursor=None,
            has_more=False,
            metadata={"site_url": accounts[0].provider_account_id},
        )

    async def query_search_analytics(
        self,
        *,
        access_token: str,
        site_url: str,
        start_date: str,
        end_date: str,
        dimensions: list[str] | None = None,
        row_limit: int = 50,
        start_row: int = 0,
        search_type: str = "web",
        dimension_filter_groups: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        self._check_fault(access_token)
        dims = [d for d in (dimensions or ["query"]) if d in GSC_ALLOWED_DIMENSIONS] or ["query"]
        s_type = search_type if search_type in GSC_ALLOWED_SEARCH_TYPES else "web"

        if self._use_mock(access_token):
            bias = _seed_hash(f"{site_url}:{','.join(dims)}") % 50
            rows: list[dict[str, Any]] = []
            if dims == ["date"]:
                rows = [
                    {
                        "keys": [f"2026-11-{day:02d}"],
                        "clicks": 42 + day * 2 + (bias % 10),
                        "impressions": 920 + day * 35 + bias * 5,
                        "ctr": round((42 + day * 2) / (920 + day * 35), 4),
                        "position": round(11.4 - (day % 5) * 0.4, 2),
                    }
                    for day in range(1, 15)
                ]
            elif dims == ["page"]:
                host = site_url.removeprefix("sc-domain:").strip("/")
                sample_pages = [
                    f"https://{host}/",
                    f"https://{host}/services/local-seo",
                    f"https://{host}/blog/seo-checklist",
                ]
                for idx, pg in enumerate(sample_pages):
                    imp = 2400 - idx * 550 + bias * 12
                    clk = 180 - idx * 45 + bias
                    rows.append(
                        {
                            "keys": [pg],
                            "clicks": clk,
                            "impressions": imp,
                            "ctr": round(clk / max(imp, 1), 4),
                            "position": round(4.2 + idx * 3.1, 2),
                        }
                    )
            elif dims == ["country"]:
                for idx, c in enumerate(["usa", "gbr", "ind", "can"]):
                    imp = 3100 - idx * 620
                    clk = 210 - idx * 40
                    rows.append(
                        {
                            "keys": [c],
                            "clicks": clk,
                            "impressions": imp,
                            "ctr": round(clk / imp, 4),
                            "position": round(6.5 + idx * 1.8, 2),
                        }
                    )
            elif dims == ["device"]:
                for idx, d in enumerate(["MOBILE", "DESKTOP", "TABLET"]):
                    imp = 4200 - idx * 1400
                    clk = 280 - idx * 90
                    rows.append(
                        {
                            "keys": [d],
                            "clicks": clk,
                            "impressions": imp,
                            "ctr": round(clk / max(imp, 1), 4),
                            "position": round(7.1 + idx * 0.9, 2),
                        }
                    )
            elif dims == ["searchAppearance"]:
                for idx, sa in enumerate(["RICHCARD", "AMP_BLUE_LINK", "VIDEO"]):
                    imp = 1100 - idx * 300
                    clk = 88 - idx * 24
                    rows.append(
                        {
                            "keys": [sa],
                            "clicks": clk,
                            "impressions": imp,
                            "ctr": round(clk / max(imp, 1), 4),
                            "position": round(5.0 + idx * 2.2, 2),
                        }
                    )
            else:
                sample_queries = [
                    ("enterprise marketing platform", 285, 3420, 4.3),
                    ("local seo management software", 164, 2190, 6.8),
                    ("multi location gbp analytics", 112, 1650, 8.2),
                    ("social media optimization checklist", 78, 1340, 10.6),
                ]
                for q, clk, imp, pos in sample_queries:
                    rows.append(
                        {
                            "keys": [q],
                            "clicks": clk + (bias % 15),
                            "impressions": imp + bias * 8,
                            "ctr": round((clk + (bias % 15)) / max(imp + bias * 8, 1), 4),
                            "position": pos,
                        }
                    )
            return {
                "siteUrl": site_url,
                "dimensions": dims,
                "searchType": s_type,
                "rows": rows[:row_limit],
                "data_source": "GSC_SEARCH_ANALYTICS_SANDBOX",
                "responseAggregationType": "byProperty",
            }

        raw = await self._client.query_search_analytics(
            access_token=access_token,
            site_url=site_url,
            start_date=start_date,
            end_date=end_date,
            dimensions=dims,
            row_limit=row_limit,
            start_row=start_row,
            search_type=s_type,
            dimension_filter_groups=dimension_filter_groups,
        )
        raw["siteUrl"] = site_url
        raw["dimensions"] = dims
        raw["searchType"] = s_type
        raw["data_source"] = "GSC_SEARCH_ANALYTICS_API_V3"
        return raw

    async def list_sitemaps(self, *, access_token: str, site_url: str) -> list[dict[str, Any]]:
        self._check_fault(access_token)
        if self._use_mock(access_token):
            host = site_url.removeprefix("sc-domain:").rstrip("/")
            if not host.startswith("http"):
                host = f"https://{host}"
            return [
                {
                    "path": f"{host}/sitemap.xml",
                    "lastSubmitted": "2026-12-01T08:00:00Z",
                    "isPending": False,
                    "isSitemapsIndex": False,
                    "type": "sitemap",
                    "warnings": "0",
                    "errors": "0",
                    "contents": [{"type": "web", "submitted": "48", "indexed": "46"}],
                }
            ]
        return await self._client.list_sitemaps(access_token=access_token, site_url=site_url)

    async def inspect_url(
        self,
        *,
        access_token: str,
        site_url: str,
        inspection_url: str,
    ) -> dict[str, Any]:
        self._check_fault(access_token)
        if self._use_mock(access_token):
            return {
                "inspectionResult": {
                    "indexStatusResult": {
                        "verdict": "PASS",
                        "coverageState": "Submitted and indexed",
                        "robotsTxtState": "ALLOWED",
                        "indexingState": "INDEXING_ALLOWED",
                        "pageFetchState": "SUCCESSFUL",
                        "googleCanonical": inspection_url,
                        "userCanonical": inspection_url,
                    },
                    "mobileUsabilityResult": {"verdict": "PASS"},
                    "richResultsResult": {"verdict": "PASS", "detectedItems": []},
                },
                "data_source": "GSC_URL_INSPECTION_SANDBOX",
            }
        res = await self._client.inspect_url(
            access_token=access_token,
            site_url=site_url,
            inspection_url=inspection_url,
        )
        res["data_source"] = "GSC_URL_INSPECTION_API_V1"
        return res
