"""
Official Pinterest API v5 HTTP Client.
Implements OAuth 2.0 HTTP Basic token/revocation, continuous_refresh rotating tokens,
/v5/user_account discovery, paginated /v5/boards CRUD, 3-step /v5/media + AWS S3 multipart upload,
/v5/pins CRUD, and 90-day Business Account & Pin analytics with rate-limit header parsing.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings
from app.core.ssrf import validate_external_url_sync


class PinterestApiError(Exception):
    """Normalized exception for upstream Pinterest API v5 HTTP failures."""

    def __init__(
        self,
        *,
        status_code: int,
        message: str,
        code: str | int = "pinterest_api_error",
        retryable: bool = False,
        retry_after_seconds: int | None = None,
        rate_limit_remaining: int | None = None,
        rate_limit_limit: int | None = None,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.code = str(code)
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        self.rate_limit_remaining = rate_limit_remaining
        self.rate_limit_limit = rate_limit_limit
        self.details = details or {}


@dataclass(slots=True)
class PinterestRateLimitHeaders:
    """Parsed upstream rate-limit headers from Pinterest API v5 responses."""

    limit: int | None = None
    remaining: int | None = None
    reset_seconds: int | None = None
    retry_after_seconds: int | None = None


def parse_pinterest_rate_limit_headers(
    headers: httpx.Headers | dict[str, str],
) -> PinterestRateLimitHeaders:
    """Parses Pinterest API v5 x-ratelimit-* and retry-after headers defensively."""
    norm = {k.lower(): str(v) for k, v in headers.items()}

    def _to_int(val: str | None) -> int | None:
        if val is None or not val.strip():
            return None
        try:
            return int(float(val.strip()))
        except ValueError:
            return None

    return PinterestRateLimitHeaders(
        limit=_to_int(norm.get("x-ratelimit-limit")),
        remaining=_to_int(norm.get("x-ratelimit-remaining")),
        reset_seconds=_to_int(norm.get("x-ratelimit-reset")),
        retry_after_seconds=_to_int(norm.get("retry-after")),
    )


def build_pinterest_basic_auth_header(client_id: str, client_secret: str) -> str:
    """Encodes HTTP Basic credentials required by Pinterest /v5/oauth/token & /revoke."""
    raw = f"{client_id}:{client_secret}".encode("utf-8")
    return f"Basic {base64.b64encode(raw).decode('ascii')}"


class PinterestHttpClient:
    """Async HTTP client strictly enforcing Pinterest API v5 protocols & SSRF safety."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        if base_url:
            chosen = base_url
        elif settings.PINTEREST_ACCESS_TIER.strip().upper() == "SANDBOX":
            chosen = settings.PINTEREST_SANDBOX_API_BASE_URL
        else:
            chosen = settings.PINTEREST_API_BASE_URL
        self.base_url = validate_external_url_sync(
            chosen.rstrip("/"), require_https=True, resolve_dns=False
        )
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _parse_error_payload(resp: httpx.Response) -> tuple[str, str]:
        try:
            data = resp.json()
            if isinstance(data, dict):
                code = str(data.get("code") or data.get("error") or resp.status_code)
                msg = str(data.get("message") or data.get("error_description") or resp.text[:300])
                return code, msg[:400]
        except Exception:
            pass
        return str(resp.status_code), (resp.text or f"HTTP {resp.status_code}")[:400]

    def _raise_for_status(self, resp: httpx.Response, default_context: str) -> dict[str, Any]:
        rl = parse_pinterest_rate_limit_headers(resp.headers)
        if 200 <= resp.status_code < 300:
            if resp.status_code == 204 or not resp.content:
                return {"_rate_limit": rl}
            try:
                payload = resp.json()
                if isinstance(payload, dict):
                    payload["_rate_limit"] = rl
                    return payload
                return {"items": payload, "_rate_limit": rl}
            except Exception:
                return {"_rate_limit": rl}

        code, msg = self._parse_error_payload(resp)
        retryable = resp.status_code in {429, 500, 502, 503, 504}
        raise PinterestApiError(
            status_code=resp.status_code,
            message=f"{default_context}: {msg}",
            code=code,
            retryable=retryable,
            retry_after_seconds=rl.retry_after_seconds or rl.reset_seconds,
            rate_limit_remaining=rl.remaining,
            rate_limit_limit=rl.limit,
        )

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        form_data: dict[str, str] | None = None,
        context: str = "Pinterest API request",
    ) -> dict[str, Any]:
        safe_url = validate_external_url_sync(url, require_https=True, resolve_dns=False)
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.request(
                method,
                safe_url,
                headers=headers,
                params=params,
                json=json_body,
                data=form_data,
            )
            return self._raise_for_status(resp, context)

    # ── OAuth 2.0 Token Exchange, Continuous Refresh & Revocation ─────────────

    async def exchange_authorization_code(
        self,
        *,
        token_url: str,
        code: str,
        redirect_uri: str,
        client_id: str,
        client_secret: str,
        code_verifier: str | None = None,
        continuous_refresh: bool = True,
    ) -> dict[str, Any]:
        form: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "continuous_refresh": "true" if continuous_refresh else "false",
        }
        if code_verifier:
            form["code_verifier"] = code_verifier
        return await self._request(
            "POST",
            token_url,
            headers={
                "Authorization": build_pinterest_basic_auth_header(client_id, client_secret),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            form_data=form,
            context="Pinterest OAuth token exchange",
        )

    async def refresh_access_token(
        self,
        *,
        token_url: str,
        refresh_token: str,
        client_id: str,
        client_secret: str,
        continuous_refresh: bool = True,
    ) -> dict[str, Any]:
        form: dict[str, str] = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
        if continuous_refresh:
            form["refresh_on"] = "true"
        return await self._request(
            "POST",
            token_url,
            headers={
                "Authorization": build_pinterest_basic_auth_header(client_id, client_secret),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            form_data=form,
            context="Pinterest OAuth token refresh",
        )

    async def revoke_token(
        self,
        *,
        revoke_url: str,
        token: str,
        client_id: str,
        client_secret: str,
        token_type_hint: str = "access_token",
    ) -> bool:
        await self._request(
            "POST",
            revoke_url,
            headers={
                "Authorization": build_pinterest_basic_auth_header(client_id, client_secret),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            form_data={"token": token, "token_type_hint": token_type_hint},
            context="Pinterest OAuth token revocation",
        )
        return True

    # ── Authenticated Account & Boards ────────────────────────────────────────

    async def get_user_account(self, *, access_token: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.base_url}/user_account",
            headers={"Authorization": f"Bearer {access_token}"},
            context="Pinterest user account discovery",
        )

    async def list_boards(
        self,
        *,
        access_token: str,
        bookmark: str | None = None,
        page_size: int = 25,
        privacy: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page_size": max(1, min(250, page_size))}
        if bookmark:
            params["bookmark"] = bookmark
        if privacy:
            params["privacy"] = privacy
        return await self._request(
            "GET",
            f"{self.base_url}/boards",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
            context="Pinterest list boards",
        )

    async def get_board(self, *, access_token: str, board_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.base_url}/boards/{board_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            context="Pinterest get board",
        )

    async def create_board(
        self,
        *,
        access_token: str,
        name: str,
        description: str | None = None,
        privacy: str = "PUBLIC",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name, "privacy": privacy}
        if description is not None:
            body["description"] = description
        return await self._request(
            "POST",
            f"{self.base_url}/boards",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body=body,
            context="Pinterest create board",
        )

    async def update_board(
        self,
        *,
        access_token: str,
        board_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return await self._request(
            "PATCH",
            f"{self.base_url}/boards/{board_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body=payload,
            context="Pinterest update board",
        )

    async def list_board_pins(
        self,
        *,
        access_token: str,
        board_id: str,
        bookmark: str | None = None,
        page_size: int = 25,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"page_size": max(1, min(250, page_size))}
        if bookmark:
            params["bookmark"] = bookmark
        return await self._request(
            "GET",
            f"{self.base_url}/boards/{board_id}/pins",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
            context="Pinterest list board pins",
        )

    # ── 3-Step /v5/media Video Upload & AWS S3 Multipart Form Upload ─────────

    async def register_media_upload(
        self,
        *,
        access_token: str,
        media_type: str = "video",
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.base_url}/media",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body={"media_type": media_type},
            context="Pinterest register media upload",
        )

    async def upload_media_to_s3_presigned(
        self,
        *,
        upload_url: str,
        upload_parameters: dict[str, Any],
        file_bytes: bytes,
        filename: str,
        mime_type: str,
    ) -> None:
        """
        Executes Step 2 of Pinterest /v5/media video upload.
        CRITICAL: Uses SSRF validation and NEVER forwards the Pinterest Bearer token to AWS S3.
        All upload_parameters form keys are sent in order prior to the binary `file` field.
        """
        safe_upload_url = validate_external_url_sync(
            upload_url, require_https=True, resolve_dns=True
        )
        form_fields: dict[str, str] = {
            str(k): str(v) for k, v in upload_parameters.items() if v is not None
        }
        async with httpx.AsyncClient(timeout=max(self.timeout_seconds, 60.0)) as client:
            resp = await client.post(
                safe_upload_url,
                data=form_fields,
                files={"file": (filename, file_bytes, mime_type)},
            )
            if not (200 <= resp.status_code < 300):
                raise PinterestApiError(
                    status_code=resp.status_code,
                    message=f"Pinterest AWS S3 multipart video upload failed: HTTP {resp.status_code}",
                    code="s3_multipart_upload_failed",
                    retryable=resp.status_code >= 500,
                )

    async def get_media_upload_status(
        self,
        *,
        access_token: str,
        media_id: str,
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.base_url}/media/{media_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            context="Pinterest poll media upload status",
        )

    # ── Pins CRUD ─────────────────────────────────────────────────────────────

    async def list_pins(
        self,
        *,
        access_token: str,
        bookmark: str | None = None,
        page_size: int = 25,
        pin_filter: str | None = None,
        pin_metrics: bool = True,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "page_size": max(1, min(250, page_size)),
            "pin_metrics": "true" if pin_metrics else "false",
        }
        if bookmark:
            params["bookmark"] = bookmark
        if pin_filter:
            params["pin_filter"] = pin_filter
        return await self._request(
            "GET",
            f"{self.base_url}/pins",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
            context="Pinterest list pins",
        )

    async def get_pin(
        self,
        *,
        access_token: str,
        pin_id: str,
        pin_metrics: bool = True,
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.base_url}/pins/{pin_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"pin_metrics": "true" if pin_metrics else "false"},
            context="Pinterest get pin",
        )

    async def create_pin(
        self,
        *,
        access_token: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.base_url}/pins",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body=payload,
            context="Pinterest create pin",
        )

    async def update_pin(
        self,
        *,
        access_token: str,
        pin_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return await self._request(
            "PATCH",
            f"{self.base_url}/pins/{pin_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body=payload,
            context="Pinterest update pin",
        )

    async def delete_pin(self, *, access_token: str, pin_id: str) -> bool:
        await self._request(
            "DELETE",
            f"{self.base_url}/pins/{pin_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            context="Pinterest delete pin",
        )
        return True

    # ── Business Account & Pin Analytics ──────────────────────────────────────

    async def get_user_account_analytics(
        self,
        *,
        access_token: str,
        start_date: str,
        end_date: str,
        metric_types: list[str],
        app_types: str = "ALL",
        split_field: str = "NO_SPLIT",
        ad_account_id: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "start_date": start_date,
            "end_date": end_date,
            "metric_types": ",".join(metric_types),
            "app_types": app_types,
            "split_field": split_field,
        }
        if ad_account_id:
            params["ad_account_id"] = ad_account_id
        return await self._request(
            "GET",
            f"{self.base_url}/user_account/analytics",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
            context="Pinterest user account analytics",
        )

    async def get_pin_analytics(
        self,
        *,
        access_token: str,
        pin_id: str,
        start_date: str,
        end_date: str,
        metric_types: list[str],
        app_types: str = "ALL",
        split_field: str = "NO_SPLIT",
        ad_account_id: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "start_date": start_date,
            "end_date": end_date,
            "metric_types": ",".join(metric_types),
            "app_types": app_types,
            "split_field": split_field,
        }
        if ad_account_id:
            params["ad_account_id"] = ad_account_id
        return await self._request(
            "GET",
            f"{self.base_url}/pins/{pin_id}/analytics",
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
            context="Pinterest pin analytics",
        )
