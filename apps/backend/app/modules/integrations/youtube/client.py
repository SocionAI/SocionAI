"""
Official YouTube Data API v3, Resumable Upload, Google OIDC UserInfo,
YouTube Analytics API v2, and WebSub (PubSubHubbub) HTTP Client.
All external calls enforce HTTPS/timeout protections, quota cost accounting,
and XXE-safe Atom feed parsing.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any, Final
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.core.ssrf import validate_external_url_sync

# Official YouTube Data API v3 Quota Cost Table
YOUTUBE_QUOTA_COSTS: Final[dict[str, int]] = {
    "channels.list": 1,
    "videos.list": 1,
    "videos.insert": 1,  # Uses dedicated 100/day upload call bucket in current Google quotas
    "videos.update": 50,
    "videos.delete": 50,
    "thumbnails.set": 50,
    "videoCategories.list": 1,
    "playlists.list": 1,
    "playlists.insert": 50,
    "playlists.update": 50,
    "playlists.delete": 50,
    "playlistItems.list": 1,
    "playlistItems.insert": 50,
    "playlistItems.update": 50,
    "playlistItems.delete": 50,
    "commentThreads.list": 1,
    "comments.list": 1,
    "comments.insert": 50,
    "comments.setModerationStatus": 50,
    "comments.delete": 50,
    "captions.list": 50,
    "captions.insert": 400,
    "captions.update": 450,
    "captions.delete": 50,
    "search.list": 1,  # Dedicated 100/day bucket; avoided for normal channel video listing
    "analytics.reports.query": 0,  # Separate Analytics API quota
}

_ATOM_NS: Final[dict[str, str]] = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "at": "http://purl.org/atompub/tombstones/1.0",
}

_XXE_GUARD_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_RANGE_HEADER_RE = re.compile(r"bytes=0-(\d+)$", re.IGNORECASE)


class YouTubeApiError(Exception):
    """Normalized exception for Google / YouTube HTTP API failures."""

    def __init__(
        self,
        *,
        status_code: int,
        message: str,
        reason: str = "youtube_api_error",
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.reason = reason
        self.retryable = retryable
        self.details = details or {}


@dataclass(slots=True)
class YouTubeChunkUploadResult:
    """Result from a single resumable upload chunk or offset check."""

    completed: bool
    next_byte_offset: int
    video_payload: dict[str, Any] | None = None


def verify_websub_hub_signature(
    payload_bytes: bytes,
    signature_header: str | None,
    secret: str,
) -> bool:
    """
    Verifies PubSubHubbub `X-Hub-Signature: sha1=<hex>` (or `sha256=<hex>`) HMAC signature.
    """
    if not signature_header or not secret:
        return False
    raw = signature_header.strip()
    if "=" not in raw:
        return False
    alg, digest_hex = raw.split("=", 1)
    alg_lower = alg.strip().lower()
    if alg_lower == "sha1":
        expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha1).hexdigest()
    elif alg_lower == "sha256":
        expected = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    else:
        return False
    return hmac.compare_digest(expected.lower(), digest_hex.strip().lower())


def parse_websub_atom_feed(xml_bytes: bytes) -> list[dict[str, str | None]]:
    """
    Parses a YouTube WebSub Atom XML push notification safely, blocking DOCTYPE/ENTITY (XXE).
    Handles both `<atom:entry>` (upload / title-description edit) and `<at:deleted-entry>`.
    """
    if _XXE_GUARD_RE.search(xml_bytes):
        raise ValueError("Rejected unsafe XML payload containing DOCTYPE or ENTITY declaration.")

    root = ET.fromstring(xml_bytes.decode("utf-8"))
    events: list[dict[str, str | None]] = []

    for entry in root.findall("atom:entry", _ATOM_NS):
        video_id = entry.findtext("yt:videoId", default=None, namespaces=_ATOM_NS)
        channel_id = entry.findtext("yt:channelId", default=None, namespaces=_ATOM_NS)
        title = entry.findtext("atom:title", default=None, namespaces=_ATOM_NS)
        published_at = entry.findtext("atom:published", default=None, namespaces=_ATOM_NS)
        updated_at = entry.findtext("atom:updated", default=None, namespaces=_ATOM_NS)
        link_el = entry.find("atom:link", _ATOM_NS)
        link_href = link_el.attrib.get("href") if link_el is not None else None
        events.append(
            {
                "event_type": "VIDEO_UPSERT",
                "video_id": video_id,
                "channel_id": channel_id,
                "title": title,
                "published_at": published_at,
                "updated_at": updated_at,
                "link": link_href,
            }
        )

    for deleted in root.findall("at:deleted-entry", _ATOM_NS):
        ref = deleted.attrib.get("ref", "")
        video_id = ref.split(":")[-1] if ":" in ref else (ref or None)
        by_channel = None
        by_el = deleted.find("at:by", _ATOM_NS)
        if by_el is not None:
            uri_text = by_el.findtext("atom:uri", default="", namespaces=_ATOM_NS)
            if "/channel/" in uri_text:
                by_channel = uri_text.rsplit("/channel/", 1)[-1].strip("/")
        events.append(
            {
                "event_type": "VIDEO_DELETED",
                "video_id": video_id,
                "channel_id": by_channel,
                "title": None,
                "published_at": None,
                "updated_at": deleted.attrib.get("when"),
                "link": None,
            }
        )

    return events


class YouTubeHttpClient:
    """Async HTTP wrapper around official Google OIDC, YouTube Data v3, Analytics v2 & WebSub."""

    def __init__(
        self,
        *,
        api_base_url: str | None = None,
        upload_base_url: str | None = None,
        analytics_base_url: str | None = None,
        websub_hub_url: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ):
        self.api_base = (api_base_url or settings.YOUTUBE_API_BASE_URL).rstrip("/")
        self.upload_base = (upload_base_url or settings.YOUTUBE_UPLOAD_BASE_URL).rstrip("/")
        self.analytics_base = (analytics_base_url or settings.YOUTUBE_ANALYTICS_BASE_URL).rstrip(
            "/"
        )
        self.websub_hub = (websub_hub_url or settings.YOUTUBE_WEBSUB_HUB_URL).rstrip("/")
        self._client = http_client

    async def _request(
        self,
        method: str,
        url: str,
        *,
        access_token: str | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: float = 30.0,
    ) -> httpx.Response:
        validate_external_url_sync(url, require_https=True, resolve_dns=False)
        req_headers: dict[str, str] = dict(headers or {})
        if access_token:
            req_headers["Authorization"] = f"Bearer {access_token}"

        close_after = self._client is None
        client = self._client or httpx.AsyncClient(timeout=timeout)
        try:
            response = await client.request(
                method,
                url,
                params=params,
                json=json_body,
                data=data,
                content=content,
                headers=req_headers,
                timeout=timeout,
            )
        finally:
            if close_after:
                await client.aclose()

        if response.status_code in {200, 201, 202, 204, 308}:
            return response

        raise self._build_api_error(response)

    @staticmethod
    def _build_api_error(response: httpx.Response) -> YouTubeApiError:
        reason = f"http_{response.status_code}"
        message = f"YouTube API error ({response.status_code})"
        details: dict[str, Any] = {}
        try:
            payload = response.json()
            err = payload.get("error", {}) if isinstance(payload, dict) else {}
            if isinstance(err, dict):
                message = str(err.get("message") or message)[:400]
                errors = err.get("errors") or []
                if isinstance(errors, list) and errors and isinstance(errors[0], dict):
                    reason = str(errors[0].get("reason") or reason)
                    details = {
                        "domain": errors[0].get("domain"),
                        "reason": reason,
                    }
        except Exception:
            if response.text:
                message = response.text[:300]

        retryable = response.status_code in {429, 500, 502, 503, 504} or reason in {
            "rateLimitExceeded",
            "userRateLimitExceeded",
            "backendError",
        }
        return YouTubeApiError(
            status_code=response.status_code,
            message=message,
            reason=reason,
            retryable=retryable,
            details=details,
        )

    # ── Google Identity (Separate from YouTube Channel Identity) ──────────────

    async def get_google_userinfo(self, access_token: str) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            "https://openidconnect.googleapis.com/v1/userinfo",
            access_token=access_token,
        )
        return dict(resp.json())

    # ── Channels & Reference Categories ───────────────────────────────────────

    async def list_my_channels(self, access_token: str) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            f"{self.api_base}/channels",
            access_token=access_token,
            params={
                "part": "id,snippet,contentDetails,statistics,status,brandingSettings",
                "mine": "true",
                "maxResults": 50,
            },
        )
        return dict(resp.json())

    async def list_video_categories(
        self, access_token: str, *, region_code: str = "US"
    ) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            f"{self.api_base}/videoCategories",
            access_token=access_token,
            params={"part": "snippet", "regionCode": region_code},
        )
        return dict(resp.json())

    # ── Resumable Video Upload & Lifecycle Operations ─────────────────────────

    async def initiate_resumable_upload(
        self,
        access_token: str,
        *,
        metadata_payload: dict[str, Any],
        content_length: int,
        content_type: str = "video/mp4",
    ) -> str:
        resp = await self._request(
            "POST",
            f"{self.upload_base}/videos",
            access_token=access_token,
            params={"uploadType": "resumable", "part": "snippet,status"},
            json_body=metadata_payload,
            headers={
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(content_length),
                "X-Upload-Content-Type": content_type,
            },
        )
        session_uri = resp.headers.get("Location") or resp.headers.get("location")
        if not session_uri:
            raise YouTubeApiError(
                status_code=502,
                message="YouTube resumable upload initiation did not return a Location session URI.",
                reason="missing_resumable_location",
                retryable=True,
            )
        validate_external_url_sync(session_uri, require_https=True, resolve_dns=False)
        return session_uri

    async def upload_resumable_chunk(
        self,
        *,
        session_uri: str,
        chunk_bytes: bytes,
        start_byte: int,
        total_bytes: int,
        content_type: str = "application/octet-stream",
    ) -> YouTubeChunkUploadResult:
        end_byte = start_byte + len(chunk_bytes) - 1
        resp = await self._request(
            "PUT",
            session_uri,
            content=chunk_bytes,
            headers={
                "Content-Type": content_type,
                "Content-Length": str(len(chunk_bytes)),
                "Content-Range": f"bytes {start_byte}-{end_byte}/{total_bytes}",
            },
            timeout=120.0,
        )
        return self._parse_chunk_response(resp, default_next=end_byte + 1)

    async def query_resumable_upload_offset(
        self, *, session_uri: str, total_bytes: int
    ) -> YouTubeChunkUploadResult:
        resp = await self._request(
            "PUT",
            session_uri,
            content=b"",
            headers={
                "Content-Length": "0",
                "Content-Range": f"bytes */{total_bytes}",
            },
        )
        return self._parse_chunk_response(resp, default_next=0)

    @staticmethod
    def _parse_chunk_response(
        resp: httpx.Response, *, default_next: int
    ) -> YouTubeChunkUploadResult:
        if resp.status_code in {200, 201}:
            payload = dict(resp.json()) if resp.content else {}
            return YouTubeChunkUploadResult(
                completed=True,
                next_byte_offset=default_next,
                video_payload=payload,
            )
        range_header = resp.headers.get("Range") or resp.headers.get("range") or ""
        match = _RANGE_HEADER_RE.search(range_header.strip())
        next_offset = int(match.group(1)) + 1 if match else default_next
        return YouTubeChunkUploadResult(completed=False, next_byte_offset=next_offset)

    # ── Videos, Thumbnails & Captions ─────────────────────────────────────────

    async def list_playlist_items(
        self,
        access_token: str,
        *,
        playlist_id: str,
        page_token: str | None = None,
        max_results: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "part": "snippet,contentDetails,status",
            "playlistId": playlist_id,
            "maxResults": min(max(max_results, 1), 50),
        }
        if page_token:
            params["pageToken"] = page_token
        resp = await self._request(
            "GET", f"{self.api_base}/playlistItems", access_token=access_token, params=params
        )
        return dict(resp.json())

    async def list_videos(self, access_token: str, *, video_ids: list[str]) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            f"{self.api_base}/videos",
            access_token=access_token,
            params={
                "part": "snippet,contentDetails,status,processingDetails,statistics",
                "id": ",".join(video_ids[:50]),
                "maxResults": 50,
            },
        )
        return dict(resp.json())

    async def update_video(
        self,
        access_token: str,
        *,
        video_id: str,
        snippet: dict[str, Any],
        status_body: dict[str, Any],
    ) -> dict[str, Any]:
        resp = await self._request(
            "PUT",
            f"{self.api_base}/videos",
            access_token=access_token,
            params={"part": "snippet,status"},
            json_body={"id": video_id, "snippet": snippet, "status": status_body},
        )
        return dict(resp.json())

    async def delete_video(self, access_token: str, *, video_id: str) -> None:
        await self._request(
            "DELETE",
            f"{self.api_base}/videos",
            access_token=access_token,
            params={"id": video_id},
        )

    async def set_thumbnail(
        self,
        access_token: str,
        *,
        video_id: str,
        image_bytes: bytes,
        mime_type: str,
    ) -> dict[str, Any]:
        resp = await self._request(
            "POST",
            f"{self.upload_base}/thumbnails/set",
            access_token=access_token,
            params={"videoId": video_id, "uploadType": "media"},
            content=image_bytes,
            headers={"Content-Type": mime_type},
            timeout=60.0,
        )
        return dict(resp.json())

    async def list_captions(self, access_token: str, *, video_id: str) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            f"{self.api_base}/captions",
            access_token=access_token,
            params={"part": "snippet", "videoId": video_id},
        )
        return dict(resp.json())

    async def insert_caption(
        self,
        access_token: str,
        *,
        video_id: str,
        language: str,
        name: str,
        is_draft: bool,
        caption_bytes: bytes,
        mime_type: str,
    ) -> dict[str, Any]:
        boundary = "----SOCIONAIYouTubeCaptionBoundary7d9f1a"
        meta_json = json.dumps(
            {
                "snippet": {
                    "videoId": video_id,
                    "language": language,
                    "name": name,
                    "isDraft": is_draft,
                }
            }
        ).encode("utf-8")
        body = (
            (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode(
                "utf-8"
            )
            + meta_json
            + (f"\r\n--{boundary}\r\nContent-Type: {mime_type}\r\n\r\n").encode("utf-8")
            + caption_bytes
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )

        resp = await self._request(
            "POST",
            f"{self.upload_base}/captions",
            access_token=access_token,
            params={"part": "snippet"},
            content=body,
            headers={"Content-Type": f"multipart/related; boundary={boundary}"},
            timeout=60.0,
        )
        return dict(resp.json())

    async def delete_caption(self, access_token: str, *, caption_id: str) -> None:
        await self._request(
            "DELETE",
            f"{self.api_base}/captions",
            access_token=access_token,
            params={"id": caption_id},
        )

    # ── Comments & Moderation ─────────────────────────────────────────────────

    async def list_comment_threads(
        self,
        access_token: str,
        *,
        channel_id: str | None = None,
        video_id: str | None = None,
        page_token: str | None = None,
        max_results: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "part": "snippet,replies",
            "maxResults": min(max(max_results, 1), 100),
            "textFormat": "plainText",
        }
        if video_id:
            params["videoId"] = video_id
        elif channel_id:
            params["allThreadsRelatedToChannelId"] = channel_id
        if page_token:
            params["pageToken"] = page_token
        resp = await self._request(
            "GET", f"{self.api_base}/commentThreads", access_token=access_token, params=params
        )
        return dict(resp.json())

    async def list_comments(
        self,
        access_token: str,
        *,
        parent_id: str,
        page_token: str | None = None,
        max_results: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "part": "snippet",
            "parentId": parent_id,
            "maxResults": min(max(max_results, 1), 100),
            "textFormat": "plainText",
        }
        if page_token:
            params["pageToken"] = page_token
        resp = await self._request(
            "GET", f"{self.api_base}/comments", access_token=access_token, params=params
        )
        return dict(resp.json())

    async def reply_to_comment(
        self, access_token: str, *, parent_id: str, text_original: str
    ) -> dict[str, Any]:
        resp = await self._request(
            "POST",
            f"{self.api_base}/comments",
            access_token=access_token,
            params={"part": "snippet"},
            json_body={"snippet": {"parentId": parent_id, "textOriginal": text_original}},
        )
        return dict(resp.json())

    async def set_comment_moderation_status(
        self,
        access_token: str,
        *,
        comment_id: str,
        moderation_status: str,
        ban_author: bool = False,
    ) -> None:
        params: dict[str, Any] = {
            "id": comment_id,
            "moderationStatus": moderation_status,
        }
        if ban_author:
            params["banAuthor"] = "true"
        await self._request(
            "POST",
            f"{self.api_base}/comments/setModerationStatus",
            access_token=access_token,
            params=params,
        )

    # ── Playlists & Playlist Items ────────────────────────────────────────────

    async def list_playlists(
        self,
        access_token: str,
        *,
        page_token: str | None = None,
        max_results: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "part": "snippet,contentDetails,status",
            "mine": "true",
            "maxResults": min(max(max_results, 1), 50),
        }
        if page_token:
            params["pageToken"] = page_token
        resp = await self._request(
            "GET", f"{self.api_base}/playlists", access_token=access_token, params=params
        )
        return dict(resp.json())

    async def insert_playlist(
        self,
        access_token: str,
        *,
        title: str,
        description: str | None,
        privacy_status: str,
    ) -> dict[str, Any]:
        snippet: dict[str, Any] = {"title": title}
        if description:
            snippet["description"] = description
        resp = await self._request(
            "POST",
            f"{self.api_base}/playlists",
            access_token=access_token,
            params={"part": "snippet,status"},
            json_body={"snippet": snippet, "status": {"privacyStatus": privacy_status}},
        )
        return dict(resp.json())

    async def update_playlist(
        self,
        access_token: str,
        *,
        playlist_id: str,
        title: str,
        description: str | None,
        privacy_status: str,
    ) -> dict[str, Any]:
        snippet: dict[str, Any] = {"title": title}
        if description is not None:
            snippet["description"] = description
        resp = await self._request(
            "PUT",
            f"{self.api_base}/playlists",
            access_token=access_token,
            params={"part": "snippet,status"},
            json_body={
                "id": playlist_id,
                "snippet": snippet,
                "status": {"privacyStatus": privacy_status},
            },
        )
        return dict(resp.json())

    async def insert_playlist_item(
        self,
        access_token: str,
        *,
        playlist_id: str,
        youtube_video_id: str,
        position: int | None = None,
    ) -> dict[str, Any]:
        snippet: dict[str, Any] = {
            "playlistId": playlist_id,
            "resourceId": {"kind": "youtube#video", "videoId": youtube_video_id},
        }
        if position is not None:
            snippet["position"] = position
        resp = await self._request(
            "POST",
            f"{self.api_base}/playlistItems",
            access_token=access_token,
            params={"part": "snippet"},
            json_body={"snippet": snippet},
        )
        return dict(resp.json())

    async def delete_playlist_item(self, access_token: str, *, playlist_item_id: str) -> None:
        await self._request(
            "DELETE",
            f"{self.api_base}/playlistItems",
            access_token=access_token,
            params={"id": playlist_item_id},
        )

    # ── YouTube Analytics API v2 ──────────────────────────────────────────────

    async def query_analytics_report(
        self,
        access_token: str,
        *,
        start_date: str,
        end_date: str,
        metrics: list[str],
        dimensions: list[str] | None = None,
        filters: str | None = None,
        sort: str | None = None,
        max_results: int = 200,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "ids": "channel==MINE",
            "startDate": start_date,
            "endDate": end_date,
            "metrics": ",".join(metrics),
            "maxResults": min(max(max_results, 1), 200),
        }
        if dimensions:
            params["dimensions"] = ",".join(dimensions)
        if filters:
            params["filters"] = filters
        if sort:
            params["sort"] = sort
        resp = await self._request(
            "GET",
            f"{self.analytics_base}/reports",
            access_token=access_token,
            params=params,
        )
        return dict(resp.json())

    # ── WebSub (PubSubHubbub) Subscription ────────────────────────────────────

    async def subscribe_websub(
        self,
        *,
        channel_id: str,
        callback_url: str,
        mode: str = "subscribe",
        lease_seconds: int = 432000,
        secret: str | None = None,
    ) -> bool:
        topic_url = (
            f"https://www.youtube.com/xml/feeds/videos.xml?channel_id={quote(channel_id, safe='')}"
        )
        form_data: dict[str, Any] = {
            "hub.mode": mode,
            "hub.callback": callback_url,
            "hub.topic": topic_url,
            "hub.verify": "async",
            "hub.lease_seconds": str(lease_seconds),
        }
        if secret:
            form_data["hub.secret"] = secret
        resp = await self._request("POST", self.websub_hub, data=form_data)
        return resp.status_code in {200, 202, 204}
