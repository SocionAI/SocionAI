"""
Unified YouTube Data API v3 & YouTube Analytics API v2 Channel Adapter
implementing IntegrationProviderAdapterPort with full sandbox determinism.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

from app.core.config import settings
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.ports.base import (
    CapabilitySpec,
    ConnectionHealthResult,
    DiscoveredExternalAccount,
    IntegrationProviderAdapterPort,
    OAuthTokenBundle,
    SyncPageResult,
    WebhookVerificationResult,
)
from app.modules.integrations.youtube.client import (
    YouTubeApiError,
    YouTubeChunkUploadResult,
    YouTubeHttpClient,
    parse_websub_atom_feed,
    verify_websub_hub_signature,
)
from app.modules.integrations.youtube.validators import (
    UNAVAILABLE_TARGETED_ANALYTICS_METRICS,
    YOUTUBE_SCOPE_ANALYTICS_READONLY,
)


def _suffix(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]


class YouTubeAdapter(IntegrationProviderAdapterPort):
    """Unified adapter for YouTube Data API v3, Analytics API v2 & WebSub."""

    def __init__(
        self,
        *,
        sandbox_mode: bool | None = None,
        sandbox_scenario: str | None = None,
        http_client: YouTubeHttpClient | None = None,
    ) -> None:
        self.sandbox_mode = (
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
            if sandbox_mode is None
            else sandbox_mode
        )
        self.sandbox_scenario = sandbox_scenario or settings.YOUTUBE_SANDBOX_SCENARIO or "healthy"
        self.client = http_client or YouTubeHttpClient()

    # ── OAuth 2.0 + Google OIDC + Brand Account Selector ──────────────────────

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
        params: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id or "mock_youtube_google_client_id",
            "redirect_uri": redirect_uri,
            "state": state,
            "scope": " ".join(scopes),
            "access_type": "offline",
            "include_granted_scopes": "true",
            "prompt": "consent select_account",
        }
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        if nonce:
            params["nonce"] = nonce
        if extra_params:
            for k, v in extra_params.items():
                if v is not None:
                    params[str(k)] = str(v)
        return f"{authorize_url}?{urlencode(params)}"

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
        if code == "trigger_exchange_error":
            raise YouTubeApiError(
                status_code=400,
                message="Google rejected OAuth authorization code: invalid_grant",
                reason="invalid_grant",
            )

        seed = PROVIDER_SEEDS_BY_KEY.get("youtube")
        granted = list(scopes or (seed.required_scopes if seed else []))

        if self.sandbox_mode:
            sfx = _suffix(f"yt:{code}")
            google_sub = f"google_sub_{sfx}"
            refresh_tok = (
                None if self.sandbox_scenario == "no_refresh_token" else f"mock_yt_refresh_{sfx}"
            )
            return OAuthTokenBundle(
                access_token=f"mock_yt_access_{sfx}",
                refresh_token=refresh_tok,
                id_token=f"mock_google_id_token_{sfx}" if "openid" in granted else None,
                token_type="Bearer",
                expires_in_seconds=3600,
                granted_scopes=granted,
                provider_user_id=google_sub,
                raw_metadata={
                    "sandbox_mock": True,
                    "sandbox_scenario": self.sandbox_scenario,
                    "google_account": {
                        "sub": google_sub,
                        "email": "studio.owner@socionai.example.com",
                        "name": "SocionAI Media Admin",
                        "picture": "https://cdn.example.com/socionai-google-user.png",
                    },
                },
            )

        form_data: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        if code_verifier:
            form_data["code_verifier"] = code_verifier

        resp = await self.client._request("POST", token_url, data=form_data)
        token_data = dict(resp.json())
        access_token = str(token_data["access_token"])
        returned_scopes = (
            str(token_data.get("scope") or "").split() if token_data.get("scope") else granted
        )
        google_userinfo: dict[str, Any] = {}
        try:
            google_userinfo = await self.client.get_google_userinfo(access_token)
        except Exception:
            google_userinfo = {}

        return OAuthTokenBundle(
            access_token=access_token,
            refresh_token=(
                str(token_data["refresh_token"]) if token_data.get("refresh_token") else None
            ),
            id_token=token_data.get("id_token"),
            token_type=str(token_data.get("token_type") or "Bearer"),
            expires_in_seconds=int(token_data.get("expires_in") or 3600),
            granted_scopes=returned_scopes,
            provider_user_id=str(google_userinfo.get("sub"))
            if google_userinfo.get("sub")
            else None,
            raw_metadata={"google_account": google_userinfo},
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
        if not refresh_token or refresh_token.startswith("trigger_refresh_error"):
            raise YouTubeApiError(
                status_code=401,
                message="YouTube OAuth refresh token missing, expired, or revoked (invalid_grant).",
                reason="invalid_grant",
            )
        seed = PROVIDER_SEEDS_BY_KEY.get("youtube")
        if self.sandbox_mode:
            sfx = _suffix(refresh_token)
            return OAuthTokenBundle(
                access_token=f"mock_yt_refreshed_{sfx}",
                refresh_token=refresh_token,
                token_type="Bearer",
                expires_in_seconds=3600,
                granted_scopes=list(seed.required_scopes if seed else []),
                raw_metadata={"sandbox_mock": True, "refreshed": True},
            )

        resp = await self.client._request(
            "POST",
            token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        data = dict(resp.json())
        returned_scopes = (
            str(data.get("scope") or "").split()
            if data.get("scope")
            else list(seed.required_scopes if seed else [])
        )
        return OAuthTokenBundle(
            access_token=str(data["access_token"]),
            refresh_token=str(data.get("refresh_token") or refresh_token),
            token_type=str(data.get("token_type") or "Bearer"),
            expires_in_seconds=int(data.get("expires_in") or 3600),
            granted_scopes=returned_scopes,
            raw_metadata={"refreshed": True},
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
        if self.sandbox_mode:
            return True
        target = revoke_url or "https://oauth2.googleapis.com/revoke"
        await self.client._request("POST", target, data={"token": token})
        return True

    # ── Channel & Google Identity Discovery ───────────────────────────────────

    async def discover_channels(
        self,
        *,
        access_token: str,
        scopes: list[str],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """
        Retrieves separate Google OIDC user identity and eligible YouTube channels (`mine=true`).
        Returns (google_account_dict, channels_list). Channels list may be empty when no channel exists.
        """
        sfx = _suffix(access_token)
        if self.sandbox_mode:
            google_identity = {
                "sub": f"google_sub_{sfx}",
                "email": "studio.owner@socionai.example.com",
                "name": "SocionAI Media Admin",
                "picture": "https://cdn.example.com/socionai-google-user.png",
            }
            if self.sandbox_scenario == "no_channel":
                return google_identity, []

            channels = [
                {
                    "channel_id": f"UCsocionaiMain_{sfx}",
                    "title": "SocionAI Growth Studio",
                    "description": "Official SocionAI product demos, customer stories, and growth tutorials.",
                    "custom_url": "@SOCIONAIGrowth",
                    "thumbnails": {
                        "default": {"url": "https://cdn.example.com/yt-socionai-main-88.png"},
                        "high": {"url": "https://cdn.example.com/yt-socionai-main-800.png"},
                    },
                    "country": "US",
                    "default_language": "en",
                    "published_at": "2021-04-12T10:00:00Z",
                    "uploads_playlist_id": f"UUsocionaiMain_{sfx}",
                    "privacy_status": "public",
                    "is_linked_brand_account": True,
                    "is_verified_for_custom_thumbnails": (
                        self.sandbox_scenario != "unverified_thumbnails"
                    ),
                    "statistics": {
                        "subscriberCount": 42800,
                        "videoCount": 146,
                        "viewCount": 1924500,
                        "hiddenSubscriberCount": False,
                    },
                    "raw": {"sandbox_mock": True, "kind": "youtube#channel"},
                },
                {
                    "channel_id": f"UCsocionaiBranch_{sfx}",
                    "title": "SocionAI EMEA Regional",
                    "description": "Regional campaigns and localized case studies.",
                    "custom_url": "@SOCIONAIEMEA",
                    "thumbnails": {
                        "default": {"url": "https://cdn.example.com/yt-socionai-emea-88.png"},
                    },
                    "country": "GB",
                    "default_language": "en-GB",
                    "published_at": "2023-01-18T14:30:00Z",
                    "uploads_playlist_id": f"UUsocionaiBranch_{sfx}",
                    "privacy_status": "public",
                    "is_linked_brand_account": False,
                    "is_verified_for_custom_thumbnails": True,
                    "statistics": {
                        "subscriberCount": 8950,
                        "videoCount": 34,
                        "viewCount": 218400,
                        "hiddenSubscriberCount": False,
                    },
                    "raw": {"sandbox_mock": True, "kind": "youtube#channel"},
                },
            ]
            return google_identity, channels

        google_identity = {}
        try:
            google_identity = await self.client.get_google_userinfo(access_token)
        except Exception:
            google_identity = {}

        resp = await self.client.list_my_channels(access_token)
        raw_items = resp.get("items") if isinstance(resp.get("items"), list) else []
        channels_out: list[dict[str, Any]] = []
        for item in raw_items:
            snippet = item.get("snippet") or {}
            content_details = item.get("contentDetails") or {}
            related = content_details.get("relatedPlaylists") or {}
            stats = item.get("statistics") or {}
            status_obj = item.get("status") or {}
            channels_out.append(
                {
                    "channel_id": str(item.get("id") or ""),
                    "title": str(snippet.get("title") or "Untitled YouTube Channel"),
                    "description": snippet.get("description"),
                    "custom_url": snippet.get("customUrl"),
                    "thumbnails": snippet.get("thumbnails") or {},
                    "country": snippet.get("country"),
                    "default_language": snippet.get("defaultLanguage"),
                    "published_at": snippet.get("publishedAt"),
                    "uploads_playlist_id": related.get("uploads"),
                    "privacy_status": status_obj.get("privacyStatus"),
                    "is_linked_brand_account": bool(status_obj.get("isLinked", False)),
                    "is_verified_for_custom_thumbnails": bool(
                        status_obj.get("longUploadsStatus") != "disallowed"
                    ),
                    "statistics": {
                        "subscriberCount": int(stats.get("subscriberCount") or 0),
                        "videoCount": int(stats.get("videoCount") or 0),
                        "viewCount": int(stats.get("viewCount") or 0),
                        "hiddenSubscriberCount": bool(stats.get("hiddenSubscriberCount", False)),
                    },
                    "raw": item,
                }
            )
        return google_identity, channels_out

    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        google_id, channels = await self.discover_channels(access_token=access_token, scopes=scopes)
        if channels:
            ch = channels[0]
            caps = ["channels.read", "videos.list"]
            if settings.ENABLE_SANDBOX_MODE or YOUTUBE_SCOPE_ANALYTICS_READONLY in scopes:
                caps.append("analytics.read")
            return DiscoveredExternalAccount(
                provider_account_id=ch["channel_id"],
                account_name=ch["title"],
                display_name=f"{ch['title']} ({ch.get('custom_url') or ch['channel_id']})",
                account_type="YOUTUBE_CHANNEL",
                provider_user_id=google_id.get("sub"),
                profile_image_url=(ch.get("thumbnails") or {}).get("default", {}).get("url"),
                granted_scopes=list(scopes),
                available_capabilities=caps,
                provider_metadata={"google_account": google_id, "channel": ch},
            )

        sub = str(google_id.get("sub") or _suffix(access_token))
        return DiscoveredExternalAccount(
            provider_account_id=f"google:{sub}",
            account_name=str(google_id.get("name") or google_id.get("email") or sub),
            display_name=f"Google Account ({google_id.get('email') or sub}) - No YouTube Channel",
            account_type="GOOGLE_ACCOUNT_NO_CHANNEL",
            provider_user_id=sub,
            profile_image_url=google_id.get("picture"),
            granted_scopes=list(scopes),
            available_capabilities=["oauth.connect"],
            provider_metadata={"google_account": google_id, "channel": None},
        )

    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        google_id, channels = await self.discover_channels(access_token=access_token, scopes=scopes)
        results: list[DiscoveredExternalAccount] = []
        for ch in channels:
            results.append(
                DiscoveredExternalAccount(
                    provider_account_id=ch["channel_id"],
                    account_name=ch["title"],
                    display_name=f"{ch['title']} ({ch.get('custom_url') or ch['channel_id']})",
                    account_type="YOUTUBE_CHANNEL",
                    provider_user_id=google_id.get("sub"),
                    profile_image_url=(ch.get("thumbnails") or {}).get("default", {}).get("url"),
                    granted_scopes=list(scopes),
                    available_capabilities=[
                        "channels.read",
                        "videos.upload",
                        "videos.manage",
                        "analytics.read",
                    ],
                    provider_metadata={"google_account": google_id, "channel": ch},
                )
            )
        return results

    async def validate_connection(
        self,
        *,
        provider_key: str,
        access_token: str,
        token_expires_at: datetime | None,
    ) -> ConnectionHealthResult:
        now = datetime.now(timezone.utc)
        if token_expires_at is not None and token_expires_at <= now:
            return ConnectionHealthResult(
                healthy=False,
                status="TOKEN_EXPIRED",
                token_valid=False,
                sanitized_message="Google OAuth access token expired; refresh required.",
                checked_at=now,
            )
        if self.sandbox_mode:
            if self.sandbox_scenario == "token_expired":
                return ConnectionHealthResult(
                    healthy=False,
                    status="REAUTHORIZATION_REQUIRED",
                    token_valid=False,
                    sanitized_message="Sandbox simulated expired YouTube OAuth token.",
                    checked_at=now,
                )
            return ConnectionHealthResult(
                healthy=True,
                status="HEALTHY",
                token_valid=True,
                sanitized_message="YouTube Data & Analytics sandbox connection verified.",
                checked_at=now,
            )
        resp = await self.client.list_my_channels(access_token)
        items = resp.get("items") or []
        if not items:
            return ConnectionHealthResult(
                healthy=True,
                status="NO_ELIGIBLE_CHANNEL",
                token_valid=True,
                sanitized_message="Google token is valid, but no YouTube channel was found on this account.",
                checked_at=now,
            )
        return ConnectionHealthResult(
            healthy=True,
            status="HEALTHY",
            token_valid=True,
            sanitized_message=f"Verified {len(items)} YouTube channel(s).",
            checked_at=now,
        )

    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        seed = PROVIDER_SEEDS_BY_KEY.get("youtube")
        caps = list(seed.capabilities) if seed else []
        if provider_key == "youtube_analytics":
            return [c for c in caps if "analytics" in c.capability_key]
        return caps

    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        lower = {k.lower(): v for k, v in headers.items()}
        sig = lower.get("x-hub-signature")
        if signing_secret and sig:
            if not verify_websub_hub_signature(payload_bytes, sig, signing_secret):
                return WebhookVerificationResult(
                    is_valid=False,
                    event_id="",
                    event_type="",
                    sanitized_reason="Invalid WebSub X-Hub-Signature HMAC digest.",
                )

        try:
            events = parse_websub_atom_feed(payload_bytes)
        except Exception as exc:
            return WebhookVerificationResult(
                is_valid=False,
                event_id="",
                event_type="",
                sanitized_reason=f"Invalid YouTube WebSub Atom XML payload: {str(exc)[:120]}",
            )

        if not events:
            return WebhookVerificationResult(
                is_valid=True,
                event_id=hashlib.sha256(payload_bytes).hexdigest()[:32],
                event_type="WEBSUB_EMPTY_FEED",
                payload={"events": []},
            )

        first = events[0]
        channel_id = first.get("channel_id")
        video_id = first.get("video_id") or "unknown"
        event_type = str(first.get("event_type") or "VIDEO_UPSERT")
        updated = first.get("updated_at") or ""
        event_id = hashlib.sha256(
            f"{channel_id or ''}:{video_id}:{event_type}:{updated}".encode("utf-8")
        ).hexdigest()[:32]

        return WebhookVerificationResult(
            is_valid=True,
            event_id=event_id,
            event_type=event_type,
            route_key=channel_id,
            event_timestamp=datetime.now(timezone.utc),
            payload={"events": events, "channel_id": channel_id, "video_id": video_id},
        )

    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        if self.sandbox_mode:
            if self.sandbox_scenario == "quota_exceeded":
                raise YouTubeApiError(
                    status_code=403,
                    message="The request cannot be completed because you have exceeded your quota.",
                    reason="quotaExceeded",
                )
            return SyncPageResult(
                items_processed=3 if cursor is None else 1,
                next_cursor=None if cursor == "yt_page_2" else "yt_page_2",
                has_more=cursor != "yt_page_2",
                rate_limit_remaining=9980,
                rate_limit_limit=settings.YOUTUBE_DAILY_QUOTA_UNITS,
                metadata={"resource_type": resource_type, "quota_units_consumed": 2},
            )

        # Live read avoids search.list by inspecting mine=true channels + uploads playlistItems
        channels_resp = await self.client.list_my_channels(access_token)
        channels = channels_resp.get("items") or []
        total_items = 0
        next_page: str | None = None
        for ch in channels[:1]:
            uploads_pl = ((ch.get("contentDetails") or {}).get("relatedPlaylists") or {}).get(
                "uploads"
            )
            if uploads_pl:
                pl_resp = await self.client.list_playlist_items(
                    access_token, playlist_id=uploads_pl, page_token=cursor
                )
                total_items += len(pl_resp.get("items") or [])
                next_page = pl_resp.get("nextPageToken")
        return SyncPageResult(
            items_processed=total_items,
            next_cursor=next_page,
            has_more=bool(next_page),
            metadata={"resource_type": resource_type, "quota_units_consumed": 2},
        )

    # ── Publishing, Upload & Resource Helpers (Sandbox + Live) ────────────────

    async def initiate_video_upload(
        self,
        *,
        access_token: str,
        title: str,
        description: str,
        tags: list[str],
        category_id: str,
        default_language: str | None,
        privacy_status: str,
        publish_at_iso: str | None,
        made_for_kids: bool,
        file_size_bytes: int,
        mime_type: str,
    ) -> str:
        if self.sandbox_mode:
            sfx = _suffix(f"{title}:{file_size_bytes}:{privacy_status}")
            return f"https://www.googleapis.com/upload/youtube/v3/videos?upload_id=mock_{sfx}"

        snippet: dict[str, Any] = {
            "title": title,
            "description": description,
            "categoryId": category_id,
        }
        if tags:
            snippet["tags"] = tags
        if default_language:
            snippet["defaultLanguage"] = default_language

        status_body: dict[str, Any] = {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": made_for_kids,
        }
        if publish_at_iso and privacy_status == "private":
            status_body["publishAt"] = publish_at_iso

        return await self.client.initiate_resumable_upload(
            access_token,
            metadata_payload={"snippet": snippet, "status": status_body},
            content_length=file_size_bytes,
            content_type=mime_type,
        )

    async def upload_video_chunk(
        self,
        *,
        session_uri: str,
        chunk_bytes: bytes,
        start_byte: int,
        total_bytes: int,
        requested_privacy: str,
        title: str,
    ) -> YouTubeChunkUploadResult:
        if self.sandbox_mode:
            end_offset = start_byte + len(chunk_bytes)
            if end_offset >= total_bytes:
                sfx = _suffix(f"{session_uri}:{title}")
                effective_privacy = (
                    "private"
                    if not settings.YOUTUBE_APP_VERIFIED
                    or self.sandbox_scenario == "unverified_project"
                    else requested_privacy
                )
                vid = f"yt_{sfx}"
                return YouTubeChunkUploadResult(
                    completed=True,
                    next_byte_offset=total_bytes,
                    video_payload={
                        "id": vid,
                        "snippet": {"title": title},
                        "status": {
                            "privacyStatus": effective_privacy,
                            "uploadStatus": "uploaded",
                        },
                        "processingDetails": {"processingStatus": "processing"},
                    },
                )
            return YouTubeChunkUploadResult(completed=False, next_byte_offset=end_offset)

        return await self.client.upload_resumable_chunk(
            session_uri=session_uri,
            chunk_bytes=chunk_bytes,
            start_byte=start_byte,
            total_bytes=total_bytes,
        )

    async def get_video_status_and_details(
        self,
        *,
        access_token: str,
        youtube_video_id: str,
        fallback_privacy: str = "private",
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            effective_privacy = (
                "private"
                if not settings.YOUTUBE_APP_VERIFIED
                or self.sandbox_scenario == "unverified_project"
                else fallback_privacy
            )
            return {
                "id": youtube_video_id,
                "status": {
                    "privacyStatus": effective_privacy,
                    "uploadStatus": "processed",
                },
                "processingDetails": {
                    "processingStatus": "succeeded",
                    "processingProgress": {"partsTotal": 100, "partsProcessed": 100},
                },
                "statistics": {
                    "viewCount": "1420",
                    "likeCount": "118",
                    "commentCount": "14",
                },
            }

        resp = await self.client.list_videos(access_token, video_ids=[youtube_video_id])
        items = resp.get("items") or []
        return dict(items[0]) if items else {}

    async def update_video_metadata(
        self,
        *,
        access_token: str,
        youtube_video_id: str,
        snippet: dict[str, Any],
        status_body: dict[str, Any],
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {"id": youtube_video_id, "snippet": snippet, "status": status_body}
        return await self.client.update_video(
            access_token,
            video_id=youtube_video_id,
            snippet=snippet,
            status_body=status_body,
        )

    async def delete_video(self, *, access_token: str, youtube_video_id: str) -> None:
        if self.sandbox_mode:
            return
        await self.client.delete_video(access_token, video_id=youtube_video_id)

    async def set_thumbnail(
        self,
        *,
        access_token: str,
        youtube_video_id: str,
        image_bytes: bytes,
        mime_type: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {
                "items": [
                    {"high": {"url": f"https://i.ytimg.com/vi/{youtube_video_id}/hqdefault.jpg"}}
                ]
            }
        return await self.client.set_thumbnail(
            access_token,
            video_id=youtube_video_id,
            image_bytes=image_bytes,
            mime_type=mime_type,
        )

    async def insert_caption(
        self,
        *,
        access_token: str,
        youtube_video_id: str,
        language: str,
        name: str,
        is_draft: bool,
        caption_bytes: bytes,
        mime_type: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{youtube_video_id}:{language}:{name}")
            return {
                "id": f"cap_{sfx}",
                "snippet": {
                    "videoId": youtube_video_id,
                    "language": language,
                    "name": name,
                    "isDraft": is_draft,
                },
            }
        return await self.client.insert_caption(
            access_token,
            video_id=youtube_video_id,
            language=language,
            name=name,
            is_draft=is_draft,
            caption_bytes=caption_bytes,
            mime_type=mime_type,
        )

    async def list_comment_threads(
        self,
        *,
        access_token: str,
        channel_id: str,
        video_id: str | None = None,
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            vid = video_id or f"yt_{_suffix(channel_id)}"
            return [
                {
                    "id": f"Ugx_{_suffix(vid)}_1",
                    "snippet": {
                        "videoId": vid,
                        "totalReplyCount": 1,
                        "canReply": True,
                        "topLevelComment": {
                            "id": f"Ugx_{_suffix(vid)}_1",
                            "snippet": {
                                "authorDisplayName": "Alex Rivera",
                                "authorChannelId": {"value": "UCviewer_01"},
                                "authorProfileImageUrl": "https://cdn.example.com/viewer1.png",
                                "textDisplay": "Great breakdown of multi-channel campaign attribution!",
                                "textOriginal": "Great breakdown of multi-channel campaign attribution!",
                                "likeCount": 12,
                                "moderationStatus": "published",
                                "publishedAt": "2026-11-24T12:00:00Z",
                                "updatedAt": "2026-11-24T12:00:00Z",
                            },
                        },
                    },
                    "replies": {
                        "comments": [
                            {
                                "id": f"Ugx_{_suffix(vid)}_1.reply1",
                                "snippet": {
                                    "parentId": f"Ugx_{_suffix(vid)}_1",
                                    "authorDisplayName": "SocionAI Growth Studio",
                                    "textDisplay": "Thanks Alex! Check our pinned guide for templates.",
                                    "textOriginal": "Thanks Alex! Check our pinned guide for templates.",
                                    "likeCount": 3,
                                    "moderationStatus": "published",
                                    "publishedAt": "2026-11-24T13:15:00Z",
                                    "updatedAt": "2026-11-24T13:15:00Z",
                                },
                            }
                        ]
                    },
                }
            ]

        resp = await self.client.list_comment_threads(
            access_token, channel_id=None if video_id else channel_id, video_id=video_id
        )
        return list(resp.get("items") or [])

    async def reply_to_comment(
        self, *, access_token: str, parent_comment_id: str, text_original: str
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{parent_comment_id}:{text_original}")
            now_iso = datetime.now(timezone.utc).isoformat()
            return {
                "id": f"{parent_comment_id}.r_{sfx}",
                "snippet": {
                    "parentId": parent_comment_id,
                    "authorDisplayName": "SocionAI Official Channel",
                    "textDisplay": text_original,
                    "textOriginal": text_original,
                    "likeCount": 0,
                    "moderationStatus": "published",
                    "publishedAt": now_iso,
                    "updatedAt": now_iso,
                },
            }
        return await self.client.reply_to_comment(
            access_token, parent_id=parent_comment_id, text_original=text_original
        )

    async def set_comment_moderation_status(
        self,
        *,
        access_token: str,
        comment_id: str,
        moderation_status: str,
        ban_author: bool = False,
    ) -> None:
        if self.sandbox_mode:
            return
        await self.client.set_comment_moderation_status(
            access_token,
            comment_id=comment_id,
            moderation_status=moderation_status,
            ban_author=ban_author,
        )

    async def list_playlists(self, *, access_token: str) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            sfx = _suffix(access_token)
            return [
                {
                    "id": f"PLsocionai_{sfx}_01",
                    "snippet": {
                        "title": "Product Launch Highlights",
                        "description": "Curated SocionAI feature walkthroughs.",
                        "publishedAt": "2026-11-01T10:00:00Z",
                        "thumbnails": {"high": {"url": "https://cdn.example.com/yt-pl-thumb.png"}},
                    },
                    "status": {"privacyStatus": "public"},
                    "contentDetails": {"itemCount": 2},
                }
            ]
        resp = await self.client.list_playlists(access_token)
        return list(resp.get("items") or [])

    async def create_playlist(
        self,
        *,
        access_token: str,
        title: str,
        description: str | None,
        privacy_status: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"pl:{title}")
            return {
                "id": f"PLsocionai_{sfx}",
                "snippet": {
                    "title": title,
                    "description": description or "",
                    "publishedAt": datetime.now(timezone.utc).isoformat(),
                },
                "status": {"privacyStatus": privacy_status},
                "contentDetails": {"itemCount": 0},
            }
        return await self.client.insert_playlist(
            access_token, title=title, description=description, privacy_status=privacy_status
        )

    async def update_playlist(
        self,
        *,
        access_token: str,
        playlist_id: str,
        title: str,
        description: str | None,
        privacy_status: str,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            return {
                "id": playlist_id,
                "snippet": {"title": title, "description": description or ""},
                "status": {"privacyStatus": privacy_status},
            }
        return await self.client.update_playlist(
            access_token,
            playlist_id=playlist_id,
            title=title,
            description=description,
            privacy_status=privacy_status,
        )

    async def list_playlist_items(
        self, *, access_token: str, playlist_id: str
    ) -> list[dict[str, Any]]:
        if self.sandbox_mode:
            return [
                {
                    "id": f"PLI_{_suffix(playlist_id)}_1",
                    "snippet": {
                        "playlistId": playlist_id,
                        "title": "SocionAI Omnichannel Overview",
                        "position": 0,
                        "publishedAt": "2026-11-10T09:00:00Z",
                        "resourceId": {"kind": "youtube#video", "videoId": "yt_sample_01"},
                    },
                }
            ]
        resp = await self.client.list_playlist_items(access_token, playlist_id=playlist_id)
        return list(resp.get("items") or [])

    async def add_playlist_item(
        self,
        *,
        access_token: str,
        playlist_id: str,
        youtube_video_id: str,
        position: int | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            sfx = _suffix(f"{playlist_id}:{youtube_video_id}")
            return {
                "id": f"PLI_{sfx}",
                "snippet": {
                    "playlistId": playlist_id,
                    "title": f"Video {youtube_video_id}",
                    "position": position or 0,
                    "publishedAt": datetime.now(timezone.utc).isoformat(),
                    "resourceId": {"kind": "youtube#video", "videoId": youtube_video_id},
                },
            }
        return await self.client.insert_playlist_item(
            access_token,
            playlist_id=playlist_id,
            youtube_video_id=youtube_video_id,
            position=position,
        )

    async def remove_playlist_item(self, *, access_token: str, playlist_item_id: str) -> None:
        if self.sandbox_mode:
            return
        await self.client.delete_playlist_item(access_token, playlist_item_id=playlist_item_id)

    async def query_analytics_report(
        self,
        *,
        access_token: str,
        start_date: str,
        end_date: str,
        metrics: list[str],
        dimensions: list[str],
        video_id: str | None = None,
    ) -> dict[str, Any]:
        if self.sandbox_mode:
            headers = [{"name": d, "columnType": "DIMENSION"} for d in dimensions] + [
                {"name": m, "columnType": "METRIC"} for m in metrics
            ]
            rows: list[list[Any]] = []
            if "day" in dimensions:
                for idx, day_val in enumerate((start_date, end_date)):
                    dim_cells = [
                        day_val if d == "day" else (video_id or "channel") for d in dimensions
                    ]
                    base = 850 + idx * 140
                    metric_values = {
                        "views": base,
                        "estimatedMinutesWatched": float(base * 3.4),
                        "averageViewDuration": 204.0 + idx * 8.0,
                        "averageViewPercentage": 58.4 + idx * 1.5,
                        "subscribersGained": 19 + idx * 4,
                        "subscribersLost": 2,
                        "likes": 64 + idx * 12,
                        "dislikes": 1,
                        "comments": 9 + idx * 3,
                        "shares": 14 + idx * 2,
                        "videosAddedToPlaylists": 7,
                        "videosRemovedFromPlaylists": 1,
                    }
                    rows.append(dim_cells + [metric_values.get(m, 0) for m in metrics])
            else:
                dim_cells = [video_id or "MINE" for _ in dimensions]
                metric_values = {
                    "views": 1840,
                    "estimatedMinutesWatched": 6256.0,
                    "averageViewDuration": 204.0,
                    "averageViewPercentage": 59.1,
                    "subscribersGained": 42,
                    "subscribersLost": 4,
                    "likes": 140,
                    "dislikes": 2,
                    "comments": 21,
                    "shares": 30,
                    "videosAddedToPlaylists": 14,
                    "videosRemovedFromPlaylists": 2,
                }
                rows.append(dim_cells + [metric_values.get(m, 0) for m in metrics])
            return {
                "kind": "youtubeAnalytics#resultTable",
                "columnHeaders": headers,
                "rows": rows,
                "unavailable_metrics": UNAVAILABLE_TARGETED_ANALYTICS_METRICS,
            }

        filters = f"video=={video_id}" if video_id else None
        payload = await self.client.query_analytics_report(
            access_token,
            start_date=start_date,
            end_date=end_date,
            metrics=metrics,
            dimensions=dimensions,
            filters=filters,
        )
        payload["unavailable_metrics"] = UNAVAILABLE_TARGETED_ANALYTICS_METRICS
        return payload

    async def subscribe_websub(
        self,
        *,
        channel_id: str,
        callback_url: str,
        mode: str = "subscribe",
        lease_seconds: int = 432000,
        secret: str | None = None,
    ) -> bool:
        if self.sandbox_mode:
            return True
        return await self.client.subscribe_websub(
            channel_id=channel_id,
            callback_url=callback_url,
            mode=mode,
            lease_seconds=lease_seconds,
            secret=secret,
        )
