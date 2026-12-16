"""TikTok Open API v2 HTTP Client (OAuth 2.0, User Info, Content Posting API v2)."""

from __future__ import annotations

from typing import Any

import httpx


class TikTokApiError(RuntimeError):
    """Structured error from TikTok Open API v2."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "tiktok_api_error",
        status_code: int = 502,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.retryable = retryable
        self.details = details or {}


class TikTokHttpClient:
    """Async HTTP client wrapping TikTok Open API v2 endpoints."""

    BASE_URL = "https://open.tiktokapis.com/v2"

    def __init__(self, *, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        form_data: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.request(
                method,
                url,
                headers=headers,
                json=json_body,
                data=form_data,
                params=params,
            )
        try:
            payload = resp.json()
        except ValueError:
            payload = {"raw": resp.text[:500]}

        err = payload.get("error") if isinstance(payload, dict) else None
        if resp.status_code >= 400 or (
            isinstance(err, dict) and err.get("code") not in (None, "ok")
        ):
            err_code = (
                err.get("code", "tiktok_api_error")
                if isinstance(err, dict)
                else str(payload.get("error") or "tiktok_api_error")
            )
            err_msg = (
                err.get("message")
                if isinstance(err, dict)
                else payload.get("error_description") or resp.text[:300]
            )
            raise TikTokApiError(
                str(err_msg or f"TikTok HTTP {resp.status_code}"),
                code=str(err_code),
                status_code=resp.status_code,
                retryable=resp.status_code in (429, 500, 502, 503, 504),
                details=payload if isinstance(payload, dict) else {},
            )
        return payload if isinstance(payload, dict) else {}

    async def exchange_code(
        self,
        *,
        token_url: str,
        client_key: str,
        client_secret: str,
        code: str,
        redirect_uri: str,
        code_verifier: str | None = None,
    ) -> dict[str, Any]:
        form: dict[str, str] = {
            "client_key": client_key,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }
        if code_verifier:
            form["code_verifier"] = code_verifier
        return await self._request(
            "POST",
            token_url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data=form,
        )

    async def refresh_token(
        self,
        *,
        token_url: str,
        client_key: str,
        client_secret: str,
        refresh_token: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            token_url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data={
                "client_key": client_key,
                "client_secret": client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
        )

    async def revoke_token(
        self, *, revoke_url: str, client_key: str, client_secret: str, token: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            revoke_url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data={
                "client_key": client_key,
                "client_secret": client_secret,
                "token": token,
            },
        )

    async def get_user_info(self, *, access_token: str) -> dict[str, Any]:
        fields = "open_id,union_id,avatar_url,display_name,username,follower_count,following_count,likes_count,video_count,is_verified,profile_deep_link"
        return await self._request(
            "GET",
            f"{self.BASE_URL}/user/info/",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"fields": fields},
        )

    async def init_video_publish_by_url(
        self,
        *,
        access_token: str,
        title: str,
        video_url: str,
        privacy_level: str = "PUBLIC_TO_EVERYONE",
        disable_duet: bool = False,
        disable_comment: bool = False,
        disable_stitch: bool = False,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "post_info": {
                "title": title[:2200],
                "privacy_level": privacy_level,
                "disable_duet": disable_duet,
                "disable_comment": disable_comment,
                "disable_stitch": disable_stitch,
            },
            "source_info": {
                "source": "PULL_FROM_URL",
                "video_url": video_url,
            },
        }
        return await self._request(
            "POST",
            f"{self.BASE_URL}/post/publish/video/init/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            json_body=body,
        )

    async def fetch_publish_status(self, *, access_token: str, publish_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.BASE_URL}/post/publish/status/fetch/",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            json_body={"publish_id": publish_id},
        )
