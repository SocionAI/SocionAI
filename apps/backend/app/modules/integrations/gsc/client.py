"""
Async HTTP Client for Google Search Console API (webmasters/v3 & searchconsole/v1).
Supports injectable httpx.AsyncBaseTransport for deterministic testing and zero token leakage.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx
from fastapi import status

from app.core.exceptions import BasePlatformException


class GscProviderException(BasePlatformException):
    """Normalized exception for Google Search Console API failures & quota limits."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "GSC_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged = dict(details or {})
        if retry_after_seconds is not None:
            merged["retry_after_seconds"] = retry_after_seconds
        super().__init__(message=message, code=code, status_code=status_code, details=merged)
        self.retry_after_seconds = retry_after_seconds


def translate_gsc_error(
    resp: httpx.Response, *, context_label: str = "GSC API"
) -> GscProviderException:
    retry_after: int | None = None
    if "retry-after" in resp.headers:
        try:
            retry_after = int(resp.headers["retry-after"])
        except ValueError:
            retry_after = None

    err_msg = f"{context_label} failed (HTTP {resp.status_code})."
    try:
        body = resp.json()
        err = body.get("error", {}) if isinstance(body, dict) else {}
        if isinstance(err, dict) and err.get("message"):
            err_msg = str(err["message"])
    except Exception:
        pass

    if resp.status_code == status.HTTP_401_UNAUTHORIZED:
        return GscProviderException(
            "Google Search Console OAuth token expired or revoked.",
            code="OAUTH_REVOKED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if resp.status_code == status.HTTP_403_FORBIDDEN:
        return GscProviderException(
            f"Insufficient Google Search Console site permissions: {err_msg}",
            code="GSC_INSUFFICIENT_PERMISSIONS",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        return GscProviderException(
            f"Google Search Console API quota exceeded: {err_msg}",
            code="GSC_QUOTA_EXHAUSTED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or 600,
        )
    return GscProviderException(
        err_msg[:300],
        code="GSC_UPSTREAM_ERROR",
        status_code=resp.status_code if resp.status_code >= 400 else status.HTTP_502_BAD_GATEWAY,
    )


class GscHttpClient:
    """Async REST client for Google Search Console webmasters/v3 & searchconsole/v1."""

    WEBMASTERS_BASE = "https://www.googleapis.com/webmasters/v3"
    INSPECTION_URL = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float = 20.0) -> httpx.AsyncClient:
        kwargs: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.AsyncClient(**kwargs)

    @staticmethod
    def _headers(access_token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def exchange_code(
        self,
        *,
        token_url: str,
        client_id: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
        code_verifier: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        if code_verifier:
            payload["code_verifier"] = code_verifier
        async with self._client() as client:
            resp = await client.post(token_url, data=payload)
            if resp.status_code >= 400:
                raise translate_gsc_error(resp, context_label="GSC OAuth token exchange")
            return dict(resp.json())

    async def refresh_access_token(
        self,
        *,
        token_url: str,
        client_id: str,
        client_secret: str,
        refresh_token: str,
    ) -> dict[str, Any]:
        async with self._client() as client:
            resp = await client.post(
                token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
            )
            if resp.status_code >= 400:
                raise translate_gsc_error(resp, context_label="GSC OAuth token refresh")
            return dict(resp.json())

    async def revoke_token(self, *, revoke_url: str, token: str) -> bool:
        async with self._client() as client:
            resp = await client.post(revoke_url, params={"token": token})
            return resp.status_code in (200, 204)

    async def list_sites(self, *, access_token: str) -> list[dict[str, Any]]:
        url = f"{self.WEBMASTERS_BASE}/sites"
        async with self._client() as client:
            resp = await client.get(url, headers=self._headers(access_token))
            if resp.status_code >= 400:
                raise translate_gsc_error(resp, context_label="GSC sites.list")
            return list(resp.json().get("siteEntry", []))

    async def list_sitemaps(self, *, access_token: str, site_url: str) -> list[dict[str, Any]]:
        encoded = quote(site_url, safe="")
        url = f"{self.WEBMASTERS_BASE}/sites/{encoded}/sitemaps"
        async with self._client() as client:
            resp = await client.get(url, headers=self._headers(access_token))
            if resp.status_code >= 400:
                raise translate_gsc_error(resp, context_label="GSC sitemaps.list")
            return list(resp.json().get("sitemap", []))

    async def query_search_analytics(
        self,
        *,
        access_token: str,
        site_url: str,
        start_date: str,
        end_date: str,
        dimensions: list[str],
        row_limit: int = 1000,
        start_row: int = 0,
        search_type: str = "web",
        dimension_filter_groups: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        encoded = quote(site_url, safe="")
        url = f"{self.WEBMASTERS_BASE}/sites/{encoded}/searchAnalytics/query"
        body: dict[str, Any] = {
            "startDate": start_date,
            "endDate": end_date,
            "dimensions": dimensions,
            "rowLimit": min(max(row_limit, 1), 25000),
            "startRow": max(start_row, 0),
            "type": search_type,
        }
        if dimension_filter_groups:
            body["dimensionFilterGroups"] = dimension_filter_groups
        async with self._client() as client:
            resp = await client.post(url, headers=self._headers(access_token), json=body)
            if resp.status_code >= 400:
                raise translate_gsc_error(resp, context_label="GSC searchAnalytics.query")
            return dict(resp.json())

    async def inspect_url(
        self,
        *,
        access_token: str,
        site_url: str,
        inspection_url: str,
        language_code: str = "en-US",
    ) -> dict[str, Any]:
        body = {
            "inspectionUrl": inspection_url,
            "siteUrl": site_url,
            "languageCode": language_code,
        }
        async with self._client() as client:
            resp = await client.post(
                self.INSPECTION_URL, headers=self._headers(access_token), json=body
            )
            if resp.status_code >= 400:
                raise translate_gsc_error(resp, context_label="GSC urlInspection.index.inspect")
            return dict(resp.json())
