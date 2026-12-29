"""
Official Google Business Profile (GBP) HTTP API Client & Error Translator.
Adheres strictly to verified Google API endpoints across federated v1 services and
required legacy v4 services (Reviews, Local Posts, Media).
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import status

from app.core.exceptions import BasePlatformException
from app.core.ssrf import validate_external_url

GBP_ACCOUNTS_BASE_URL = "https://mybusinessaccountmanagement.googleapis.com/v1"
GBP_INFO_BASE_URL = "https://mybusinessbusinessinformation.googleapis.com/v1"
GBP_NOTIFICATIONS_BASE_URL = "https://mybusinessnotifications.googleapis.com/v1"
GBP_PERFORMANCE_BASE_URL = "https://businessprofileperformance.googleapis.com/v1"
GBP_V4_BASE_URL = "https://mybusiness.googleapis.com/v4"
GBP_UPLOAD_V1_BASE_URL = "https://mybusiness.googleapis.com/upload/v1"
GOOGLE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_OAUTH_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_PUBSUB_SERVICE_ACCOUNT = "mybusiness-api-pubsub@system.gserviceaccount.com"

DEFAULT_LOCATION_READ_MASK = (
    "name,languageCode,storeCode,title,phoneNumbers,categories,"
    "storefrontAddress,websiteUri,regularHours,specialHours,serviceItems,"
    "labels,latlng,openInfo,metadata,profile,relationshipData"
)

ALLOWED_LOCATION_UPDATE_FIELDS = frozenset(
    {
        "title",
        "phoneNumbers",
        "websiteUri",
        "storefrontAddress",
        "regularHours",
        "specialHours",
        "profile.description",
        "categories",
        "serviceItems",
    }
)

READONLY_LOCATION_FIELDS = frozenset({"name", "languageCode", "metadata", "latlng"})

SUPPORTED_POST_TOPICS = frozenset({"STANDARD", "EVENT", "OFFER", "ALERT"})
SUPPORTED_CTA_TYPES = frozenset({"BOOK", "ORDER", "SHOP", "LEARN_MORE", "SIGN_UP", "CALL"})
SUPPORTED_NOTIFICATION_TYPES = frozenset(
    {
        "NEW_REVIEW",
        "UPDATED_REVIEW",
        "NEW_CUSTOMER_MEDIA",
        "DUPLICATE_LOCATION",
        "VOICE_OF_MERCHANT_UPDATED",
        "LOCATION_UPDATED",
    }
)
DEPRECATED_NOTIFICATION_TYPES = frozenset({"NEW_QUESTION", "NEW_ANSWER"})


class GBPProviderException(BasePlatformException):
    """Normalized exception translating upstream Google GBP HTTP & policy errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "GBP_API_ERROR",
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


def parse_google_api_error(
    status_code: int,
    body: dict[str, Any] | None,
    *,
    retry_after_header: str | None = None,
) -> GBPProviderException:
    """Translates Google API error payloads into actionable SocionAI GBP domain exceptions."""
    err_obj = (body or {}).get("error", {}) if isinstance(body, dict) else {}
    raw_msg = str(err_obj.get("message") or "Google Business Profile API request failed.")
    g_status = str(err_obj.get("status") or "").upper()
    msg_lower = raw_msg.lower()

    retry_after: int | None = None
    if retry_after_header and retry_after_header.strip().isdigit():
        retry_after = int(retry_after_header.strip())

    if status_code == 401 or g_status == "UNAUTHENTICATED" or "invalid_grant" in msg_lower:
        return GBPProviderException(
            "Google OAuth access token expired or was revoked. Reauthorization is required.",
            code="OAUTH_REVOKED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details={"google_status": g_status or "UNAUTHENTICATED"},
        )

    if status_code == 429 or g_status == "RESOURCE_EXHAUSTED" or "quota" in msg_lower:
        is_zero_qpm = "limit: 0" in msg_lower or "0 queries per minute" in msg_lower
        return GBPProviderException(
            (
                "Google Business Profile API project quota is currently 0 QPM "
                "(Basic API Access approval pending in Google Cloud)."
                if is_zero_qpm
                else "Google Business Profile API rate limit exceeded; retry after backoff."
            ),
            code="QUOTA_EXCEEDED_0_QPM" if is_zero_qpm else "GBP_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or (3600 if is_zero_qpm else 60),
            details={"google_status": g_status or "RESOURCE_EXHAUSTED", "zero_qpm": is_zero_qpm},
        )

    if status_code == 403 or g_status == "PERMISSION_DENIED":
        if "workspace" in msg_lower or "admin" in msg_lower or "service not enabled" in msg_lower:
            return GBPProviderException(
                "Google Workspace administrator has disabled Google Business Profile access for this user.",
                code="WORKSPACE_ADMIN_DISABLED",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"google_status": g_status or "PERMISSION_DENIED"},
            )
        if "verified" in msg_lower or "verification" in msg_lower or "suspended" in msg_lower:
            return GBPProviderException(
                "Operation blocked: Google Business Profile location is not verified or is suspended.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"google_status": g_status or "PERMISSION_DENIED"},
            )
        return GBPProviderException(
            f"Google Business Profile permission denied: {raw_msg}",
            code="GBP_PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
            details={"google_status": g_status or "PERMISSION_DENIED"},
        )

    if status_code == 400 or g_status == "INVALID_ARGUMENT":
        if "updatemask" in msg_lower or "update_mask" in msg_lower:
            return GBPProviderException(
                f"Invalid GBP location updateMask: {raw_msg}",
                code="INVALID_UPDATE_MASK",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"google_status": g_status or "INVALID_ARGUMENT"},
            )
        if "verified" in msg_lower or "unverified" in msg_lower:
            return GBPProviderException(
                "Operation blocked: Google Business Profile location must be verified first.",
                code="LOCATION_NOT_VERIFIED",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"google_status": g_status or "INVALID_ARGUMENT"},
            )
        return GBPProviderException(
            f"Google Business Profile rejected request payload: {raw_msg}",
            code="GBP_INVALID_ARGUMENT",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"google_status": g_status or "INVALID_ARGUMENT"},
        )

    if status_code == 404 or g_status == "NOT_FOUND":
        return GBPProviderException(
            f"Google Business Profile resource not found: {raw_msg}",
            code="GBP_RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"google_status": g_status or "NOT_FOUND"},
        )

    return GBPProviderException(
        f"Google Business Profile upstream error ({status_code}): {raw_msg}",
        code="GBP_UPSTREAM_ERROR",
        status_code=status.HTTP_502_BAD_GATEWAY,
        details={"google_status": g_status, "upstream_status": status_code},
    )


class GBPHttpClient:
    """Async HTTP client wrapping official Google Business Profile v1 & v4 REST APIs."""

    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._transport = transport
        self._timeout_seconds = timeout_seconds

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=self._transport,
            timeout=self._timeout_seconds,
        )

    async def _request(
        self,
        method: str,
        url: str,
        *,
        access_token: str | None = None,
        params: dict[str, Any] | list[tuple[str, Any]] | None = None,
        json_body: dict[str, Any] | None = None,
        data_body: dict[str, Any] | None = None,
        content_bytes: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        req_headers = dict(headers or {})
        if access_token:
            req_headers["Authorization"] = f"Bearer {access_token}"

        async with self._build_client() as client:
            resp = await client.request(
                method,
                url,
                params=params,
                json=json_body,
                data=data_body,
                content=content_bytes,
                headers=req_headers,
            )

        body_data: dict[str, Any] = {}
        if resp.content:
            try:
                parsed = resp.json()
                body_data = parsed if isinstance(parsed, dict) else {"items": parsed}
            except Exception:
                body_data = {"raw": resp.text[:500]}

        if resp.status_code >= 400:
            raise parse_google_api_error(
                resp.status_code,
                body_data,
                retry_after_header=resp.headers.get("Retry-After"),
            )
        return body_data

    # ── OAuth 2.0 Endpoints ──────────────────────────────────────────────────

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
        form_data: dict[str, Any] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        if code_verifier:
            form_data["code_verifier"] = code_verifier
        return await self._request("POST", token_url or GOOGLE_OAUTH_TOKEN_URL, data_body=form_data)

    async def refresh_access_token(
        self,
        *,
        token_url: str,
        refresh_token: str,
        client_id: str,
        client_secret: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            token_url or GOOGLE_OAUTH_TOKEN_URL,
            data_body={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )

    async def revoke_access_token(self, *, revoke_url: str | None, token: str) -> bool:
        try:
            await self._request(
                "POST", revoke_url or GOOGLE_OAUTH_REVOKE_URL, params={"token": token}
            )
            return True
        except GBPProviderException as exc:
            if exc.status_code in (400, 401):
                return False
            raise

    # ── Account Management API v1 ────────────────────────────────────────────

    async def list_accounts(
        self, access_token: str, *, page_token: str | None = None, page_size: int = 20
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"pageSize": page_size}
        if page_token:
            params["pageToken"] = page_token
        return await self._request(
            "GET", f"{GBP_ACCOUNTS_BASE_URL}/accounts", access_token=access_token, params=params
        )

    # ── Business Information API v1 ──────────────────────────────────────────

    async def list_locations(
        self,
        access_token: str,
        *,
        account_name: str,
        read_mask: str = DEFAULT_LOCATION_READ_MASK,
        page_token: str | None = None,
        page_size: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"readMask": read_mask, "pageSize": page_size}
        if page_token:
            params["pageToken"] = page_token
        return await self._request(
            "GET",
            f"{GBP_INFO_BASE_URL}/{account_name}/locations",
            access_token=access_token,
            params=params,
        )

    async def get_location(
        self,
        access_token: str,
        *,
        location_name: str,
        read_mask: str = DEFAULT_LOCATION_READ_MASK,
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{GBP_INFO_BASE_URL}/{location_name}",
            access_token=access_token,
            params={"readMask": read_mask},
        )

    async def patch_location(
        self,
        access_token: str,
        *,
        location_name: str,
        payload: dict[str, Any],
        update_mask: list[str],
        validate_only: bool = False,
    ) -> dict[str, Any]:
        invalid = [f for f in update_mask if f not in ALLOWED_LOCATION_UPDATE_FIELDS]
        if invalid:
            raise GBPProviderException(
                f"Read-only or unsupported GBP location fields in updateMask: {', '.join(invalid)}.",
                code="INVALID_UPDATE_MASK",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"invalid_fields": invalid, "readonly": sorted(READONLY_LOCATION_FIELDS)},
            )
        if not update_mask:
            raise GBPProviderException(
                "updateMask must include at least one allowed writable GBP field.",
                code="INVALID_UPDATE_MASK",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        params: dict[str, Any] = {"updateMask": ",".join(update_mask)}
        if validate_only:
            params["validateOnly"] = "true"
        return await self._request(
            "PATCH",
            f"{GBP_INFO_BASE_URL}/{location_name}",
            access_token=access_token,
            params=params,
            json_body=payload,
        )

    async def list_categories(
        self,
        access_token: str,
        *,
        region_code: str = "US",
        language_code: str = "en",
        filter_str: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"regionCode": region_code, "languageCode": language_code}
        if filter_str:
            params["filter"] = filter_str
        return await self._request(
            "GET", f"{GBP_INFO_BASE_URL}/categories", access_token=access_token, params=params
        )

    # ── Reviews API (My Business v4) ─────────────────────────────────────────

    async def list_reviews(
        self,
        access_token: str,
        *,
        v4_location_path: str,
        page_size: int = 50,
        page_token: str | None = None,
        order_by: str = "updateTime desc",
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"pageSize": page_size, "orderBy": order_by}
        if page_token:
            params["pageToken"] = page_token
        return await self._request(
            "GET",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/reviews",
            access_token=access_token,
            params=params,
        )

    async def put_review_reply(
        self, access_token: str, *, v4_review_name: str, comment: str
    ) -> dict[str, Any]:
        return await self._request(
            "PUT",
            f"{GBP_V4_BASE_URL}/{v4_review_name}/reply",
            access_token=access_token,
            json_body={"comment": comment},
        )

    async def delete_review_reply(
        self, access_token: str, *, v4_review_name: str
    ) -> dict[str, Any]:
        return await self._request(
            "DELETE",
            f"{GBP_V4_BASE_URL}/{v4_review_name}/reply",
            access_token=access_token,
        )

    # ── Local Posts API (My Business v4) ─────────────────────────────────────

    async def list_local_posts(
        self,
        access_token: str,
        *,
        v4_location_path: str,
        page_size: int = 50,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"pageSize": page_size}
        if page_token:
            params["pageToken"] = page_token
        return await self._request(
            "GET",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/localPosts",
            access_token=access_token,
            params=params,
        )

    async def create_local_post(
        self, access_token: str, *, v4_location_path: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/localPosts",
            access_token=access_token,
            json_body=payload,
        )

    async def patch_local_post(
        self,
        access_token: str,
        *,
        v4_local_post_name: str,
        payload: dict[str, Any],
        update_mask: list[str],
    ) -> dict[str, Any]:
        return await self._request(
            "PATCH",
            f"{GBP_V4_BASE_URL}/{v4_local_post_name}",
            access_token=access_token,
            params={"updateMask": ",".join(update_mask)},
            json_body=payload,
        )

    async def delete_local_post(
        self, access_token: str, *, v4_local_post_name: str
    ) -> dict[str, Any]:
        return await self._request(
            "DELETE",
            f"{GBP_V4_BASE_URL}/{v4_local_post_name}",
            access_token=access_token,
        )

    # ── Media API (My Business v4 + Upload v1) ───────────────────────────────

    async def list_media(
        self, access_token: str, *, v4_location_path: str, page_token: str | None = None
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if page_token:
            params["pageToken"] = page_token
        return await self._request(
            "GET",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/media",
            access_token=access_token,
            params=params,
        )

    async def create_media_from_url(
        self, access_token: str, *, v4_location_path: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        source_url = payload.get("sourceUrl")
        if source_url:
            await validate_external_url(str(source_url), require_https=True)
        return await self._request(
            "POST",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/media",
            access_token=access_token,
            json_body=payload,
        )

    async def upload_media_bytes(
        self,
        access_token: str,
        *,
        v4_location_path: str,
        metadata_payload: dict[str, Any],
        media_bytes: bytes,
        content_type: str = "image/jpeg",
    ) -> dict[str, Any]:
        start_res = await self._request(
            "POST",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/media:startUpload",
            access_token=access_token,
            json_body={},
        )
        data_ref = start_res.get("resourceName")
        if not data_ref:
            raise GBPProviderException(
                "Google GBP media:startUpload did not return a MediaItemDataRef resourceName.",
                code="GBP_MEDIA_UPLOAD_FAILED",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        await self._request(
            "POST",
            f"{GBP_UPLOAD_V1_BASE_URL}/media/{data_ref}",
            access_token=access_token,
            params={"upload_type": "media"},
            content_bytes=media_bytes,
            headers={"Content-Type": content_type},
        )
        create_body = dict(metadata_payload)
        create_body["dataRef"] = {"resourceName": data_ref}
        return await self._request(
            "POST",
            f"{GBP_V4_BASE_URL}/{v4_location_path}/media",
            access_token=access_token,
            json_body=create_body,
        )

    # ── Notifications API v1 ─────────────────────────────────────────────────

    async def get_notification_setting(
        self, access_token: str, *, account_name: str
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{GBP_NOTIFICATIONS_BASE_URL}/{account_name}/notificationSetting",
            access_token=access_token,
        )

    async def update_notification_setting(
        self,
        access_token: str,
        *,
        account_name: str,
        pubsub_topic: str,
        notification_types: list[str],
    ) -> dict[str, Any]:
        deprecated = [t for t in notification_types if t in DEPRECATED_NOTIFICATION_TYPES]
        if deprecated:
            raise GBPProviderException(
                "Google My Business Q&A notifications (NEW_QUESTION/NEW_ANSWER) were discontinued on November 3, 2025.",
                code="UNSUPPORTED_OPERATION",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"deprecated_types": deprecated},
            )
        invalid = [t for t in notification_types if t not in SUPPORTED_NOTIFICATION_TYPES]
        if invalid:
            raise GBPProviderException(
                f"Unsupported GBP notification types: {', '.join(invalid)}.",
                code="GBP_INVALID_ARGUMENT",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return await self._request(
            "PATCH",
            f"{GBP_NOTIFICATIONS_BASE_URL}/{account_name}/notificationSetting",
            access_token=access_token,
            params={"updateMask": "pubsubTopic,notificationTypes"},
            json_body={
                "name": f"{account_name}/notificationSetting",
                "pubsubTopic": pubsub_topic,
                "notificationTypes": notification_types,
            },
        )

    # ── Business Profile Performance API v1 ──────────────────────────────────

    async def fetch_daily_metrics(
        self,
        access_token: str,
        *,
        location_name: str,
        daily_metrics: list[str],
        start_date: str,
        end_date: str,
    ) -> dict[str, Any]:
        sy, sm, sd = (int(p) for p in start_date.split("-"))
        ey, em, ed = (int(p) for p in end_date.split("-"))
        params: list[tuple[str, Any]] = [("dailyMetrics", m) for m in daily_metrics]
        params.extend(
            [
                ("dailyRange.startDate.year", sy),
                ("dailyRange.startDate.month", sm),
                ("dailyRange.startDate.day", sd),
                ("dailyRange.endDate.year", ey),
                ("dailyRange.endDate.month", em),
                ("dailyRange.endDate.day", ed),
            ]
        )
        return await self._request(
            "GET",
            f"{GBP_PERFORMANCE_BASE_URL}/{location_name}:fetchMultiDailyMetricsTimeSeries",
            access_token=access_token,
            params=params,
        )

    async def fetch_search_keywords(
        self,
        access_token: str,
        *,
        location_name: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{GBP_PERFORMANCE_BASE_URL}/{location_name}/searchkeywords/impressions/monthly",
            access_token=access_token,
            params={
                "monthlyRange.startMonth.year": start_year,
                "monthlyRange.startMonth.month": start_month,
                "monthlyRange.endMonth.year": end_year,
                "monthlyRange.endMonth.month": end_month,
            },
        )
