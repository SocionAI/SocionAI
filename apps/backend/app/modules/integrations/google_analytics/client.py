"""
Asynchronous HTTP Client for Google Analytics Data API v1beta & Admin API v1beta.
Supports optional injectable httpx.AsyncBaseTransport for deterministic testing,
quota telemetry extraction (returnPropertyQuota=true), pagination, and zero token leakage.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.core.logging import get_logger

logger = get_logger("socionai.integrations.google_analytics.client")


class GoogleAnalyticsProviderException(BasePlatformException):
    """Normalized exception for Google Analytics Admin/Data API failures & quota limits."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "GOOGLE_ANALYTICS_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged = dict(details or {})
        if retry_after_seconds is not None:
            merged["retry_after_seconds"] = retry_after_seconds
        super().__init__(message=message, code=code, status_code=status_code, details=merged)
        self.retry_after_seconds = retry_after_seconds


def translate_ga4_error(
    resp: httpx.Response, *, context_label: str = "GA4 API"
) -> GoogleAnalyticsProviderException:
    """Normalizes Google Analytics v1beta Admin/Data API HTTP errors with zero credential leaks."""
    retry_after: int | None = None
    if "retry-after" in resp.headers:
        try:
            retry_after = int(resp.headers["retry-after"])
        except ValueError:
            retry_after = None

    err_msg = f"{context_label} failed (HTTP {resp.status_code})."
    err_status = ""
    try:
        body = resp.json()
        err = body.get("error", {}) if isinstance(body, dict) else {}
        if isinstance(err, dict):
            err_msg = str(err.get("message") or err_msg)
            err_status = str(err.get("status") or "")
    except Exception:
        pass

    if resp.status_code == status.HTTP_401_UNAUTHORIZED:
        return GoogleAnalyticsProviderException(
            "Google Analytics OAuth token expired or revoked. Reauthorization required.",
            code="OAUTH_REVOKED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if resp.status_code == status.HTTP_403_FORBIDDEN:
        return GoogleAnalyticsProviderException(
            f"Insufficient Google Analytics property permissions: {err_msg}",
            code="GA4_INSUFFICIENT_PERMISSIONS",
            status_code=status.HTTP_403_FORBIDDEN,
            details={"google_status": err_status},
        )
    if resp.status_code == status.HTTP_404_NOT_FOUND:
        return GoogleAnalyticsProviderException(
            f"Google Analytics property or resource unavailable: {err_msg}",
            code="GA4_PROPERTY_UNAVAILABLE",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS or "RESOURCE_EXHAUSTED" in err_status:
        return GoogleAnalyticsProviderException(
            f"Google Analytics Data/Admin API quota exhausted: {err_msg}",
            code="GA4_QUOTA_EXHAUSTED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or 3600,
            details={"google_status": err_status or "RESOURCE_EXHAUSTED"},
        )
    if resp.status_code == status.HTTP_400_BAD_REQUEST:
        return GoogleAnalyticsProviderException(
            f"Invalid GA4 query parameters: {err_msg}",
            code="GA4_INVALID_ARGUMENT",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    return GoogleAnalyticsProviderException(
        err_msg[:300],
        code="GA4_UPSTREAM_ERROR",
        status_code=resp.status_code if resp.status_code >= 400 else status.HTTP_502_BAD_GATEWAY,
    )


class GoogleAnalyticsHttpClient:
    """Async REST client for GA4 Admin API v1beta, Data API v1beta, and Google OAuth 2.0."""

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float = 20.0) -> httpx.AsyncClient:
        kwargs: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.AsyncClient(**kwargs)

    @staticmethod
    def _auth_headers(access_token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    # ── OAuth 2.0 Helpers ─────────────────────────────────────────────────────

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
                raise translate_ga4_error(resp, context_label="Google OAuth token exchange")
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
                raise translate_ga4_error(resp, context_label="Google OAuth token refresh")
            return dict(resp.json())

    async def revoke_token(self, *, revoke_url: str, token: str) -> bool:
        async with self._client() as client:
            resp = await client.post(revoke_url, params={"token": token})
            return resp.status_code in (200, 204)

    # ── Admin API v1beta Methods ──────────────────────────────────────────────

    async def list_account_summaries(
        self, *, access_token: str, page_size: int = 200
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        url = f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/accountSummaries"
        summaries: list[dict[str, Any]] = []
        next_page_token: str | None = None
        async with self._client() as client:
            while True:
                params: dict[str, Any] = {"pageSize": min(page_size, 200)}
                if next_page_token:
                    params["pageToken"] = next_page_token
                resp = await client.get(
                    url, headers=self._auth_headers(access_token), params=params
                )
                if resp.status_code >= 400:
                    raise translate_ga4_error(resp, context_label="GA4 Admin accountSummaries")
                body = resp.json()
                summaries.extend(body.get("accountSummaries", []))
                next_page_token = body.get("nextPageToken")
                if not next_page_token:
                    break
        return summaries

    async def get_property(self, *, access_token: str, property_id: str) -> dict[str, Any]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin getProperty")
            return dict(resp.json())

    async def list_data_streams(
        self, *, access_token: str, property_id: str
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}/dataStreams"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin listDataStreams")
            return list(resp.json().get("dataStreams", []))

    async def list_custom_dimensions(
        self, *, access_token: str, property_id: str
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}/customDimensions"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin listCustomDimensions")
            return list(resp.json().get("customDimensions", []))

    async def list_custom_metrics(
        self, *, access_token: str, property_id: str
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}/customMetrics"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin listCustomMetrics")
            return list(resp.json().get("customMetrics", []))

    async def list_key_events(self, *, access_token: str, property_id: str) -> list[dict[str, Any]]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}/keyEvents"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin listKeyEvents")
            return list(resp.json().get("keyEvents", []))

    async def list_google_ads_links(
        self, *, access_token: str, property_id: str
    ) -> list[dict[str, Any]]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}/googleAdsLinks"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin listGoogleAdsLinks")
            return list(resp.json().get("googleAdsLinks", []))

    async def get_data_retention_settings(
        self, *, access_token: str, property_id: str
    ) -> dict[str, Any]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_ADMIN_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_ADMIN_API_VERSION}/properties/{property_id}/dataRetentionSettings"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Admin dataRetentionSettings")
            return dict(resp.json())

    # ── Data API v1beta Methods ───────────────────────────────────────────────

    async def get_metadata(self, *, access_token: str, property_id: str) -> dict[str, Any]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_DATA_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_DATA_API_VERSION}/properties/{property_id}/metadata"
        )
        async with self._client() as client:
            resp = await client.get(url, headers=self._auth_headers(access_token))
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Data getMetadata")
            return dict(resp.json())

    async def check_compatibility(
        self,
        *,
        access_token: str,
        property_id: str,
        dimensions: list[str],
        metrics: list[str],
    ) -> dict[str, Any]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_DATA_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_DATA_API_VERSION}/properties/{property_id}:checkCompatibility"
        )
        body = {
            "dimensions": [{"name": d} for d in dimensions],
            "metrics": [{"name": m} for m in metrics],
        }
        async with self._client() as client:
            resp = await client.post(url, headers=self._auth_headers(access_token), json=body)
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Data checkCompatibility")
            return dict(resp.json())

    async def run_report(
        self,
        *,
        access_token: str,
        property_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_DATA_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_DATA_API_VERSION}/properties/{property_id}:runReport"
        )
        body = dict(payload)
        body["returnPropertyQuota"] = True
        async with self._client(timeout=30.0) as client:
            resp = await client.post(url, headers=self._auth_headers(access_token), json=body)
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Data runReport")
            return dict(resp.json())

    async def run_realtime_report(
        self,
        *,
        access_token: str,
        property_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        settings = get_settings()
        url = (
            f"{settings.GOOGLE_ANALYTICS_DATA_BASE_URL}/"
            f"{settings.GOOGLE_ANALYTICS_DATA_API_VERSION}/properties/{property_id}:runRealtimeReport"
        )
        body = dict(payload)
        body["returnPropertyQuota"] = True
        async with self._client(timeout=20.0) as client:
            resp = await client.post(url, headers=self._auth_headers(access_token), json=body)
            if resp.status_code >= 400:
                raise translate_ga4_error(resp, context_label="GA4 Data runRealtimeReport")
            return dict(resp.json())
