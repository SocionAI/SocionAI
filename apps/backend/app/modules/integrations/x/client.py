"""
Official X (Twitter) API v2 HTTP Client & Webhook Cryptographic Security Verifier.
Uses https://api.x.com/2/* endpoints exclusively:
- OAuth 2.0 PKCE token exchange, refresh & revocation (/2/oauth2/token, /2/oauth2/revoke)
- User discovery (GET /2/users/me)
- Native v2 chunked media upload (POST /2/media/upload/{initialize,append,finalize} + GET status)
- Post & thread publishing (POST /2/tweets, DELETE /2/tweets/:id)
- Timeline, mentions & 7-day search (GET /2/users/:id/tweets, /2/users/:id/mentions, /2/tweets/search/recent)
- Manual likes & reposts (POST/DELETE /2/users/:id/likes & /2/users/:id/retweets)
- Webhook CRC (sha256=<base64>) & X-Twitter-Webhooks-Signature HMAC-SHA256 verification.
Never uses deprecated v1.1 endpoints (upload.twitter.com or 1.1/account/update_profile).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Any

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.modules.integrations.x.validators import X_VIDEO_CHUNK_MAX_BYTES

X_OAUTH_AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
X_OAUTH_TOKEN_URL = "https://api.x.com/2/oauth2/token"
X_OAUTH_REVOKE_URL = "https://api.x.com/2/oauth2/revoke"
X_API_V2_BASE_URL = "https://api.x.com/2"


class XProviderException(BasePlatformException):
    """Normalized exception translating X API v2 HTTP, rate-limit, and tier errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "X_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        details: dict[str, Any] | None = None,
    ):
        payload_details = dict(details or {})
        if retry_after_seconds is not None:
            payload_details["retry_after_seconds"] = retry_after_seconds
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
            details=payload_details,
        )
        self.retry_after_seconds = retry_after_seconds


def compute_x_crc_response_token(crc_token: str, consumer_or_client_secret: str) -> str:
    """Computes base64 HMAC-SHA256 'sha256=<b64>' response_token required by X CRC GET handshake."""
    digest = hmac.new(
        consumer_or_client_secret.encode("utf-8"),
        crc_token.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return f"sha256={base64.b64encode(digest).decode('utf-8')}"


def verify_x_webhook_signature(
    raw_body: bytes, signature_header: str | None, consumer_or_client_secret: str
) -> bool:
    """
    Verifies X-Twitter-Webhooks-Signature ('sha256=<base64>') over raw POST body bytes
    in constant time using HMAC-SHA256.
    """
    if not signature_header or not consumer_or_client_secret:
        return False
    digest = hmac.new(
        consumer_or_client_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).digest()
    expected = f"sha256={base64.b64encode(digest).decode('utf-8')}"
    return hmac.compare_digest(expected, signature_header.strip())


def parse_x_rate_limit_headers(headers: httpx.Headers | dict[str, str]) -> dict[str, Any]:
    """Extracts x-rate-limit-* and Retry-After headers safely without sensitive values."""
    lower = {k.lower(): v for k, v in headers.items()}
    info: dict[str, Any] = {}
    for key in (
        "x-rate-limit-limit",
        "x-rate-limit-remaining",
        "x-rate-limit-reset",
        "retry-after",
    ):
        if key in lower and lower[key] is not None:
            try:
                info[key] = int(lower[key])
            except ValueError:
                info[key] = str(lower[key])
    return info


class XHttpClient:
    """Async HTTP client wrapping official X API v2 endpoints (`https://api.x.com/2`)."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.X_API_BASE_URL or X_API_V2_BASE_URL).rstrip("/")
        self.timeout = httpx.Timeout(timeout_seconds)
        self._transport = transport

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout, transport=self._transport)

    @staticmethod
    def _basic_auth_header(client_id: str, client_secret: str) -> str:
        raw = f"{client_id}:{client_secret}".encode("utf-8")
        return f"Basic {base64.b64encode(raw).decode('utf-8')}"

    def _translate_error(self, response: httpx.Response) -> XProviderException:
        headers_info = parse_x_rate_limit_headers(response.headers)
        retry_after = headers_info.get("retry-after")
        try:
            body = response.json()
        except Exception:
            body = {"detail": response.text[:300]}

        title = str(body.get("title") or body.get("error") or "X API Error")
        detail = str(
            body.get("detail")
            or body.get("error_description")
            or (body.get("errors", [{}])[0].get("message") if body.get("errors") else "")
            or title
        )
        http_status = response.status_code
        if http_status == 401:
            return XProviderException(
                f"X authorization invalid or expired: {detail}",
                code="X_UNAUTHORIZED",
                status_code=status.HTTP_401_UNAUTHORIZED,
                details={"rate_limit": headers_info},
            )
        if http_status == 403:
            return XProviderException(
                f"X permission, scope, or tier limit denied: {detail}",
                code="X_FORBIDDEN",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"rate_limit": headers_info, "title": title},
            )
        if http_status == 429:
            return XProviderException(
                f"X API rate limit exceeded: {detail}",
                code="X_RATE_LIMITED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                retry_after_seconds=int(retry_after) if isinstance(retry_after, int) else 900,
                details={"rate_limit": headers_info},
            )
        if http_status == 404:
            return XProviderException(
                f"X resource not found: {detail}",
                code="X_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
                details={"rate_limit": headers_info},
            )
        if 400 <= http_status < 500:
            return XProviderException(
                f"X invalid request: {detail}",
                code="X_BAD_REQUEST",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                details={"rate_limit": headers_info},
            )
        return XProviderException(
            f"X upstream server failure ({http_status}): {detail}",
            code="X_UPSTREAM_ERROR",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details={"rate_limit": headers_info},
        )

    async def _request(
        self,
        method: str,
        path_or_url: str,
        *,
        access_token: str | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        url = (
            path_or_url
            if path_or_url.startswith("http")
            else f"{self.base_url}/{path_or_url.lstrip('/')}"
        )
        req_headers = dict(headers or {})
        if access_token:
            req_headers["Authorization"] = f"Bearer {access_token}"

        async with self._build_client() as client:
            resp = await client.request(
                method,
                url,
                params=params,
                json=json_body,
                data=data,
                files=files,
                headers=req_headers,
            )

        if resp.status_code >= 400:
            raise self._translate_error(resp)

        if resp.status_code == 204 or not resp.content:
            return {}
        payload = resp.json()
        return payload if isinstance(payload, dict) else {"data": payload}

    # ── OAuth 2.0 PKCE & Revocation ───────────────────────────────────────────

    async def exchange_code(
        self,
        *,
        token_url: str,
        code: str,
        redirect_uri: str,
        client_id: str,
        client_secret: str,
        code_verifier: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {"Content-Type": "application/x-www-form-urlencoded"}
        form: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
        }
        if code_verifier:
            form["code_verifier"] = code_verifier
        if client_secret:
            headers["Authorization"] = self._basic_auth_header(client_id, client_secret)
        return await self._request("POST", token_url, data=form, headers=headers)

    async def refresh_token(
        self,
        *,
        token_url: str,
        refresh_token: str,
        client_id: str,
        client_secret: str,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {"Content-Type": "application/x-www-form-urlencoded"}
        if client_secret:
            headers["Authorization"] = self._basic_auth_header(client_id, client_secret)
        return await self._request(
            "POST",
            token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
            },
            headers=headers,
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
        headers: dict[str, str] = {"Content-Type": "application/x-www-form-urlencoded"}
        if client_secret:
            headers["Authorization"] = self._basic_auth_header(client_id, client_secret)
        await self._request(
            "POST",
            revoke_url,
            data={
                "token": token,
                "token_type_hint": token_type_hint,
                "client_id": client_id,
            },
            headers=headers,
        )
        return True

    # ── Users & Discovery ─────────────────────────────────────────────────────

    async def get_authenticated_user(self, access_token: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/users/me",
            access_token=access_token,
            params={
                "user.fields": (
                    "id,name,username,description,profile_image_url,public_metrics,"
                    "verified,verified_type,created_at,url"
                )
            },
        )

    # ── Native API v2 Media Upload ────────────────────────────────────────────

    async def initialize_media_upload(
        self,
        *,
        access_token: str,
        total_bytes: int,
        media_type: str,
        media_category: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/media/upload/initialize",
            access_token=access_token,
            json_body={
                "total_bytes": total_bytes,
                "media_type": media_type,
                "media_category": media_category,
            },
        )

    async def append_media_chunk(
        self,
        *,
        access_token: str,
        media_id: str,
        segment_index: int,
        chunk_bytes: bytes,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/media/upload/{media_id}/append",
            access_token=access_token,
            data={"segment_index": str(segment_index)},
            files={"media": ("chunk.bin", chunk_bytes, "application/octet-stream")},
        )

    async def finalize_media_upload(
        self,
        *,
        access_token: str,
        media_id: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/media/upload/{media_id}/finalize",
            access_token=access_token,
        )

    async def get_media_upload_status(
        self,
        *,
        access_token: str,
        media_id: str,
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/media/upload",
            access_token=access_token,
            params={"command": "STATUS", "media_id": media_id},
        )

    async def upload_media_bytes_v2(
        self,
        *,
        access_token: str,
        payload_bytes: bytes,
        media_type: str,
        media_category: str,
    ) -> dict[str, Any]:
        """Executes official X API v2 chunked upload initialize -> append -> finalize."""
        total = len(payload_bytes)
        init_res = await self.initialize_media_upload(
            access_token=access_token,
            total_bytes=total,
            media_type=media_type,
            media_category=media_category,
        )
        media_data = init_res.get("data") if isinstance(init_res.get("data"), dict) else init_res
        media_id = str(media_data.get("id") or media_data.get("media_id_string") or "")
        if not media_id:
            raise XProviderException("X v2 media initialize did not return media_id.")

        chunk_size = X_VIDEO_CHUNK_MAX_BYTES
        for idx, offset in enumerate(range(0, total, chunk_size)):
            chunk = payload_bytes[offset : offset + chunk_size]
            await self.append_media_chunk(
                access_token=access_token,
                media_id=media_id,
                segment_index=idx,
                chunk_bytes=chunk,
            )

        fin_res = await self.finalize_media_upload(access_token=access_token, media_id=media_id)
        fin_data = fin_res.get("data") if isinstance(fin_res.get("data"), dict) else fin_res
        proc_info = fin_data.get("processing_info")
        if isinstance(proc_info, dict) and proc_info.get("state") in ("pending", "in_progress"):
            status_res = await self.get_media_upload_status(
                access_token=access_token, media_id=media_id
            )
            return status_res
        return fin_res

    # ── Posts, Threads & Deletion ─────────────────────────────────────────────

    async def create_tweet(
        self,
        *,
        access_token: str,
        text: str | None = None,
        media_ids: list[str] | None = None,
        in_reply_to_tweet_id: str | None = None,
        quote_tweet_id: str | None = None,
        reply_settings: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if text:
            body["text"] = text
        if media_ids:
            body["media"] = {"media_ids": [str(mid) for mid in media_ids]}
        if in_reply_to_tweet_id:
            body["reply"] = {"in_reply_to_tweet_id": str(in_reply_to_tweet_id)}
        if quote_tweet_id:
            body["quote_tweet_id"] = str(quote_tweet_id)
        if reply_settings:
            body["reply_settings"] = reply_settings
        return await self._request("POST", "/tweets", access_token=access_token, json_body=body)

    async def delete_tweet(self, *, access_token: str, tweet_id: str) -> dict[str, Any]:
        return await self._request("DELETE", f"/tweets/{tweet_id}", access_token=access_token)

    # ── Mentions, Timelines, Search & Analytics ───────────────────────────────

    async def get_user_tweets(
        self,
        *,
        access_token: str,
        x_user_id: str,
        since_id: str | None = None,
        pagination_token: str | None = None,
        max_results: int = 20,
        include_non_public: bool = True,
    ) -> dict[str, Any]:
        fields = "id,text,created_at,conversation_id,public_metrics,author_id,attachments"
        if include_non_public:
            fields += ",non_public_metrics,organic_metrics"
        params: dict[str, Any] = {
            "max_results": max(5, min(100, max_results)),
            "tweet.fields": fields,
        }
        if since_id:
            params["since_id"] = since_id
        if pagination_token:
            params["pagination_token"] = pagination_token
        return await self._request(
            "GET", f"/users/{x_user_id}/tweets", access_token=access_token, params=params
        )

    async def get_user_mentions(
        self,
        *,
        access_token: str,
        x_user_id: str,
        since_id: str | None = None,
        pagination_token: str | None = None,
        max_results: int = 20,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "max_results": max(5, min(100, max_results)),
            "expansions": "author_id,in_reply_to_user_id",
            "tweet.fields": "id,text,created_at,conversation_id,in_reply_to_user_id,referenced_tweets,public_metrics",
            "user.fields": "id,username,name,verified",
        }
        if since_id:
            params["since_id"] = since_id
        if pagination_token:
            params["pagination_token"] = pagination_token
        return await self._request(
            "GET", f"/users/{x_user_id}/mentions", access_token=access_token, params=params
        )

    async def search_recent_tweets(
        self,
        *,
        access_token: str,
        query: str,
        since_id: str | None = None,
        next_token: str | None = None,
        max_results: int = 20,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "query": query,
            "max_results": max(10, min(100, max_results)),
            "expansions": "author_id",
            "tweet.fields": "id,text,created_at,conversation_id,public_metrics,referenced_tweets",
            "user.fields": "id,username,name,verified",
        }
        if since_id:
            params["since_id"] = since_id
        if next_token:
            params["next_token"] = next_token
        return await self._request(
            "GET", "/tweets/search/recent", access_token=access_token, params=params
        )

    async def get_tweet_details(
        self,
        *,
        access_token: str,
        tweet_id: str,
        include_non_public: bool = False,
    ) -> dict[str, Any]:
        fields = "id,text,created_at,conversation_id,public_metrics,author_id"
        if include_non_public:
            fields += ",non_public_metrics,organic_metrics"
        return await self._request(
            "GET",
            f"/tweets/{tweet_id}",
            access_token=access_token,
            params={"tweet.fields": fields},
        )

    # ── Manual Engagement Actions ─────────────────────────────────────────────

    async def like_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/users/{x_user_id}/likes",
            access_token=access_token,
            json_body={"tweet_id": str(tweet_id)},
        )

    async def unlike_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        return await self._request(
            "DELETE", f"/users/{x_user_id}/likes/{tweet_id}", access_token=access_token
        )

    async def repost_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/users/{x_user_id}/retweets",
            access_token=access_token,
            json_body={"tweet_id": str(tweet_id)},
        )

    async def unrepost_tweet(
        self, *, access_token: str, x_user_id: str, tweet_id: str
    ) -> dict[str, Any]:
        return await self._request(
            "DELETE", f"/users/{x_user_id}/retweets/{tweet_id}", access_token=access_token
        )
