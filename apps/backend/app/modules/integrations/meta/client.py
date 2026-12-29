"""
Official Meta Graph API & Instagram Graph API HTTP Client & Error Translator.
Supports Graph API v27.0 (with configurable META_GRAPH_API_VERSION),
Facebook Login for Business & Instagram Login flows, 3-step IG container publishing,
manual comment moderation, v22+/v27 'views' Insights, and X-Hub-Signature-256 verification.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.core.ssrf import validate_external_url, validate_external_url_sync

META_FB_OAUTH_AUTHORIZE_URL = "https://www.facebook.com/{version}/dialog/oauth"
META_IG_OAUTH_AUTHORIZE_URL = "https://www.instagram.com/oauth/authorize"
META_IG_OAUTH_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
META_IG_GRAPH_BASE_URL = "https://graph.instagram.com"

# Current verified Page & IG Insights metrics (omits deprecated impressions/plays/page_fans)
VERIFIED_FACEBOOK_PAGE_INSIGHT_METRICS: tuple[str, ...] = (
    "page_views_total",
    "page_follows",
    "page_post_engagements",
    "page_media_view",
)
VERIFIED_INSTAGRAM_ACCOUNT_INSIGHT_METRICS: tuple[str, ...] = (
    "views",
    "reach",
    "accounts_engaged",
    "total_interactions",
)
DEPRECATED_META_METRICS = frozenset(
    {
        "page_impressions",
        "page_fans",
        "impressions",
        "plays",
        "clips_replays_count",
        "ig_reels_aggregated_all_plays_count",
    }
)


class MetaProviderException(BasePlatformException):
    """Normalized exception translating Meta Graph API & policy errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "META_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        graph_code: int | None = None,
        graph_subcode: int | None = None,
        details: dict[str, Any] | None = None,
    ):
        payload_details = dict(details or {})
        if retry_after_seconds is not None:
            payload_details["retry_after_seconds"] = retry_after_seconds
        if graph_code is not None:
            payload_details["graph_code"] = graph_code
        if graph_subcode is not None:
            payload_details["graph_subcode"] = graph_subcode
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
            details=payload_details,
        )
        self.retry_after_seconds = retry_after_seconds
        self.graph_code = graph_code
        self.graph_subcode = graph_subcode


def parse_meta_usage_headers(headers: httpx.Headers | dict[str, str]) -> dict[str, Any]:
    """Extracts x-app-usage / x-business-use-case-usage & Retry-After telemetry cleanly."""
    lower = {k.lower(): v for k, v in headers.items()}
    info: dict[str, Any] = {}
    retry_after = lower.get("retry-after")
    if retry_after and str(retry_after).isdigit():
        info["retry_after_seconds"] = int(retry_after)
    for header_name in ("x-app-usage", "x-business-use-case-usage", "x-ad-account-usage"):
        raw = lower.get(header_name)
        if raw:
            try:
                info[header_name] = json.loads(raw)
            except Exception:
                info[header_name] = raw
    return info


def translate_meta_error_response(response: httpx.Response) -> MetaProviderException:
    """Translates Meta Graph API error payloads into normalized SocionAI exceptions."""
    usage = parse_meta_usage_headers(response.headers)
    retry_after = usage.get("retry_after_seconds")

    try:
        body = response.json()
    except Exception:
        body = {"error": {"message": response.text[:300] or "Upstream Meta HTTP error"}}

    err = body.get("error", {}) if isinstance(body, dict) else {}
    raw_msg = str(err.get("error_user_msg") or err.get("message") or "Meta Graph API error")
    graph_code = err.get("code")
    graph_subcode = err.get("error_subcode")
    fbtrace_id = err.get("fbtrace_id")

    details: dict[str, Any] = {"http_status": response.status_code}
    if fbtrace_id:
        details["fbtrace_id"] = str(fbtrace_id)
    if usage:
        details["usage"] = usage

    # Instagram daily publishing quota reached (code=9, error_subcode=2207042)
    if graph_code == 9 and graph_subcode == 2207042:
        return MetaProviderException(
            "Instagram Graph API 24-hour content publishing quota exhausted.",
            code="IG_PUBLISHING_QUOTA_EXCEEDED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or 3600,
            graph_code=graph_code,
            graph_subcode=graph_subcode,
            details=details,
        )

    # Expired / revoked / invalid OAuth token (code=190)
    if response.status_code == 401 or graph_code == 190:
        return MetaProviderException(
            f"Meta access token is expired, invalid, or revoked: {raw_msg}",
            code="META_TOKEN_EXPIRED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            graph_code=graph_code,
            graph_subcode=graph_subcode,
            details=details,
        )

    # Rate limit codes (4, 17, 32, 613) or HTTP 429
    if response.status_code == 429 or graph_code in (4, 17, 32, 613):
        return MetaProviderException(
            f"Meta API rate limit reached: {raw_msg}",
            code="META_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or 60,
            graph_code=graph_code,
            graph_subcode=graph_subcode,
            details=details,
        )

    # Permission / Page task / App Review / Advanced Access errors (200, 10, 294, 368)
    if response.status_code == 403 or graph_code in (10, 200, 294, 368):
        return MetaProviderException(
            f"Meta permission, Page task, or App Review requirement blocked operation: {raw_msg}",
            code="META_PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
            graph_code=graph_code,
            graph_subcode=graph_subcode,
            details=details,
        )

    if response.status_code == 400 or graph_code == 100:
        return MetaProviderException(
            f"Meta Graph API rejected request parameters: {raw_msg}",
            code="META_INVALID_REQUEST",
            status_code=status.HTTP_400_BAD_REQUEST,
            graph_code=graph_code,
            graph_subcode=graph_subcode,
            details=details,
        )

    return MetaProviderException(
        f"Meta Graph API upstream failure: {raw_msg}",
        code="META_UPSTREAM_ERROR",
        status_code=(
            response.status_code
            if 400 <= response.status_code < 600
            else status.HTTP_502_BAD_GATEWAY
        ),
        retry_after_seconds=retry_after,
        graph_code=graph_code,
        graph_subcode=graph_subcode,
        details=details,
    )


def verify_x_hub_signature_256(
    payload_bytes: bytes,
    *,
    signature_header: str | None,
    app_secret: str,
) -> bool:
    """Verifies Meta Webhooks 'X-Hub-Signature-256: sha256=<hex>' using HMAC-SHA256."""
    if not signature_header or not app_secret:
        return False
    sig = signature_header.strip()
    if sig.lower().startswith("sha256="):
        sig = sig.split("=", 1)[1].strip()
    expected = hmac.new(app_secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


class MetaGraphHttpClient:
    """Async HTTP client wrapping official Meta Graph API & Instagram Graph API endpoints."""

    def __init__(
        self,
        *,
        api_version: str | None = None,
        timeout_seconds: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.api_version = (api_version or settings.META_GRAPH_API_VERSION or "v27.0").lstrip("/")
        if not self.api_version.startswith("v"):
            self.api_version = f"v{self.api_version}"
        self.graph_base = f"https://graph.facebook.com/{self.api_version}"
        self._timeout = timeout_seconds
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self._timeout, transport=self._transport)

    async def _validate_media_or_link_url(self, url: str) -> None:
        if self._transport is not None:
            validate_external_url_sync(url, require_https=True, resolve_dns=False)
        else:
            await validate_external_url(url)

    async def _request(
        self,
        method: str,
        url: str,
        *,
        access_token: str | None = None,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        query = dict(params or {})
        if access_token and "access_token" not in query:
            query["access_token"] = access_token
        async with self._client() as client:
            resp = await client.request(
                method,
                url,
                params=query if query else None,
                data=data,
                json=json_body,
            )
        if resp.status_code >= 400:
            raise translate_meta_error_response(resp)
        try:
            payload = resp.json()
        except Exception:
            payload = {"raw": resp.text}
        usage = parse_meta_usage_headers(resp.headers)
        return payload, usage

    # ── OAuth & Long-Lived Token Lifecycle ────────────────────────────────────

    async def exchange_code_facebook(
        self,
        *,
        code: str,
        redirect_uri: str,
        client_id: str,
        client_secret: str,
        code_verifier: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "code": code,
        }
        if code_verifier:
            params["code_verifier"] = code_verifier
        data, _ = await self._request("GET", f"{self.graph_base}/oauth/access_token", params=params)
        return data

    async def exchange_long_lived_facebook_token(
        self,
        *,
        short_lived_token: str,
        client_id: str,
        client_secret: str,
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": client_id,
                "client_secret": client_secret,
                "fb_exchange_token": short_lived_token,
            },
        )
        return data

    async def exchange_code_instagram_login(
        self,
        *,
        code: str,
        redirect_uri: str,
        client_id: str,
        client_secret: str,
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            META_IG_OAUTH_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code": code,
            },
        )
        return data

    async def exchange_long_lived_instagram_token(
        self,
        *,
        short_lived_token: str,
        client_secret: str,
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{META_IG_GRAPH_BASE_URL}/access_token",
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": client_secret,
                "access_token": short_lived_token,
            },
        )
        return data

    async def refresh_long_lived_instagram_token(self, *, access_token: str) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{META_IG_GRAPH_BASE_URL}/refresh_access_token",
            params={
                "grant_type": "ig_refresh_token",
                "access_token": access_token,
            },
        )
        return data

    async def revoke_permissions(self, *, access_token: str) -> bool:
        data, _ = await self._request(
            "DELETE",
            f"{self.graph_base}/me/permissions",
            access_token=access_token,
        )
        return bool(data.get("success", True))

    # ── Discovery: User, Managed Pages & Instagram Professional Accounts ──────

    async def get_me(
        self,
        *,
        access_token: str,
        instagram_login: bool = False,
    ) -> dict[str, Any]:
        if instagram_login:
            data, _ = await self._request(
                "GET",
                f"{META_IG_GRAPH_BASE_URL}/{self.api_version}/me",
                access_token=access_token,
                params={
                    "fields": (
                        "id,user_id,username,name,account_type,profile_picture_url,"
                        "biography,followers_count,follows_count,media_count"
                    )
                },
            )
            return data
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/me",
            access_token=access_token,
            params={"fields": "id,name,picture{url}"},
        )
        return data

    async def list_managed_pages(self, *, access_token: str) -> list[dict[str, Any]]:
        fields = (
            "id,name,access_token,category,about,website,tasks,followers_count,picture{url},"
            "instagram_business_account{id,username,name,account_type,profile_picture_url,"
            "biography,followers_count,follows_count,media_count}"
        )
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/me/accounts",
            access_token=access_token,
            params={"fields": fields, "limit": 100},
        )
        return list(data.get("data", []))

    async def get_ig_content_publishing_limit(
        self, *, ig_user_id: str, access_token: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/{ig_user_id}/content_publishing_limit",
            access_token=access_token,
            params={"fields": "config,quota_usage"},
        )
        entries = data.get("data", [])
        return entries[0] if isinstance(entries, list) and entries else data

    # ── Facebook Page Publishing ──────────────────────────────────────────────

    async def create_fb_feed_post(
        self,
        *,
        page_id: str,
        page_token: str,
        message: str,
        link: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"message": message}
        if link:
            await self._validate_media_or_link_url(link)
            payload["link"] = link
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{page_id}/feed",
            access_token=page_token,
            json_body=payload,
        )
        return data

    async def create_fb_photo_post(
        self,
        *,
        page_id: str,
        page_token: str,
        photo_url: str,
        caption: str,
        published: bool = True,
    ) -> dict[str, Any]:
        await self._validate_media_or_link_url(photo_url)
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{page_id}/photos",
            access_token=page_token,
            json_body={"url": photo_url, "caption": caption, "published": published},
        )
        return data

    async def create_fb_multi_photo_post(
        self,
        *,
        page_id: str,
        page_token: str,
        photo_urls: list[str],
        caption: str,
    ) -> dict[str, Any]:
        attached_media: list[dict[str, str]] = []
        for idx, url in enumerate(photo_urls):
            photo_res = await self.create_fb_photo_post(
                page_id=page_id,
                page_token=page_token,
                photo_url=url,
                caption=caption if idx == 0 else "",
                published=False,
            )
            media_fbid = str(photo_res.get("id", ""))
            attached_media.append({"media_fbid": media_fbid})
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{page_id}/feed",
            access_token=page_token,
            json_body={"message": caption, "attached_media": attached_media},
        )
        return data

    async def create_fb_video_or_reel_post(
        self,
        *,
        page_id: str,
        page_token: str,
        video_url: str,
        caption: str,
        is_reel: bool = False,
    ) -> dict[str, Any]:
        await self._validate_media_or_link_url(video_url)
        endpoint = (
            f"{self.graph_base}/{page_id}/video_reels"
            if is_reel
            else f"{self.graph_base}/{page_id}/videos"
        )
        data, _ = await self._request(
            "POST",
            endpoint,
            access_token=page_token,
            json_body={"file_url": video_url, "description": caption},
        )
        return data

    async def create_fb_story(
        self,
        *,
        page_id: str,
        page_token: str,
        media_url: str,
        media_kind: str,
    ) -> dict[str, Any]:
        await self._validate_media_or_link_url(media_url)
        if media_kind.upper() == "VIDEO":
            data, _ = await self._request(
                "POST",
                f"{self.graph_base}/{page_id}/video_stories",
                access_token=page_token,
                json_body={"video_url": media_url},
            )
            return data
        photo_res = await self.create_fb_photo_post(
            page_id=page_id,
            page_token=page_token,
            photo_url=media_url,
            caption="",
            published=False,
        )
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{page_id}/photo_stories",
            access_token=page_token,
            json_body={"photo_id": photo_res.get("id")},
        )
        return data

    # ── Instagram 3-Step Async Container Publishing ───────────────────────────

    async def create_ig_media_container(
        self,
        *,
        ig_user_id: str,
        access_token: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        for url_key in ("image_url", "video_url"):
            if payload.get(url_key):
                await self._validate_media_or_link_url(str(payload[url_key]))
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{ig_user_id}/media",
            access_token=access_token,
            json_body=payload,
        )
        return data

    async def get_ig_container_status(
        self,
        *,
        container_id: str,
        access_token: str,
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/{container_id}",
            access_token=access_token,
            params={"fields": "id,status_code,status"},
        )
        return data

    async def publish_ig_container(
        self,
        *,
        ig_user_id: str,
        creation_id: str,
        access_token: str,
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{ig_user_id}/media_publish",
            access_token=access_token,
            json_body={"creation_id": creation_id},
        )
        return data

    # ── Comments & Moderation (Manual Only) ───────────────────────────────────

    async def list_comments(
        self,
        *,
        object_id: str,
        access_token: str,
        is_instagram: bool = False,
    ) -> list[dict[str, Any]]:
        fields = (
            "id,text,timestamp,username,from,hidden,replies{id,text,timestamp,username}"
            if is_instagram
            else "id,message,created_time,from,is_hidden,parent"
        )
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/{object_id}/comments",
            access_token=access_token,
            params={"fields": fields, "limit": 50},
        )
        return list(data.get("data", []))

    async def reply_to_comment(
        self,
        *,
        comment_id: str,
        message: str,
        access_token: str,
        is_instagram: bool = False,
    ) -> dict[str, Any]:
        endpoint = (
            f"{self.graph_base}/{comment_id}/replies"
            if is_instagram
            else f"{self.graph_base}/{comment_id}/comments"
        )
        data, _ = await self._request(
            "POST",
            endpoint,
            access_token=access_token,
            json_body={"message": message},
        )
        return data

    async def set_comment_hidden(
        self,
        *,
        comment_id: str,
        hidden: bool,
        access_token: str,
        is_instagram: bool = False,
    ) -> dict[str, Any]:
        param_name = "hide" if is_instagram else "is_hidden"
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{comment_id}",
            access_token=access_token,
            params={param_name: str(hidden).lower()},
        )
        return data

    async def delete_comment(self, *, comment_id: str, access_token: str) -> bool:
        data, _ = await self._request(
            "DELETE",
            f"{self.graph_base}/{comment_id}",
            access_token=access_token,
        )
        return bool(data.get("success", True))

    # ── Page & Instagram Messaging (App Review & 24h Window Enforced) ──────

    async def list_conversations(
        self,
        *,
        object_id: str,
        platform_param: str,
        access_token: str,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/{object_id}/conversations",
            access_token=access_token,
            params={
                "platform": platform_param,
                "fields": "id,updated_time,participants,messages.limit(10){id,message,from,created_time,attachments}",
                "limit": limit,
            },
        )
        return list(data.get("data", []))

    async def send_direct_message(
        self,
        *,
        sender_object_id: str,
        recipient_id: str,
        message_text: str,
        access_token: str,
        attachment_url: str | None = None,
        attachment_type: str = "image",
    ) -> dict[str, Any]:
        message_payload: dict[str, Any] = (
            {
                "attachment": {
                    "type": attachment_type,
                    "payload": {"url": attachment_url},
                }
            }
            if attachment_url and not message_text
            else {"text": message_text}
        )
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{sender_object_id}/messages",
            access_token=access_token,
            json_body={
                "recipient": {"id": recipient_id},
                "messaging_type": "RESPONSE",
                "message": message_payload,
            },
        )
        return data

    # ── Insights (v22+/v27 'views'-compliant metrics only) ───────────────────

    async def get_facebook_page_insights(
        self,
        *,
        page_id: str,
        page_token: str,
        period: str = "day",
    ) -> list[dict[str, Any]]:
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/{page_id}/insights",
            access_token=page_token,
            params={
                "metric": ",".join(VERIFIED_FACEBOOK_PAGE_INSIGHT_METRICS),
                "period": period,
            },
        )
        return list(data.get("data", []))

    async def get_instagram_insights(
        self,
        *,
        ig_user_id: str,
        access_token: str,
        period: str = "day",
    ) -> list[dict[str, Any]]:
        data, _ = await self._request(
            "GET",
            f"{self.graph_base}/{ig_user_id}/insights",
            access_token=access_token,
            params={
                "metric": ",".join(VERIFIED_INSTAGRAM_ACCOUNT_INSIGHT_METRICS),
                "period": period,
            },
        )
        return list(data.get("data", []))

    async def subscribe_page_webhooks(
        self,
        *,
        page_id: str,
        page_token: str,
        subscribed_fields: list[str] | None = None,
    ) -> dict[str, Any]:
        fields = ",".join(subscribed_fields or ["feed", "mention"])
        data, _ = await self._request(
            "POST",
            f"{self.graph_base}/{page_id}/subscribed_apps",
            access_token=page_token,
            params={"subscribed_fields": fields},
        )
        return data
