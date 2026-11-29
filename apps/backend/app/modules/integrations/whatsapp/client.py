"""
Official Meta WhatsApp Business Platform (Cloud API v25.0) & Business Management HTTP Client.
Implements Embedded Signup token exchange, WABA/Phone discovery, /subscribed_apps webhook linking,
14-day /register phone activation (two-step PIN masked in all errors/logs), Business Profile API,
Message Templates API, /media uploads, /{phone_number_id}/messages dispatch, pricing_analytics,
and Meta X-Hub-Signature-256 verification.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.core.ssrf import validate_external_url, validate_external_url_sync
from app.modules.integrations.meta.client import (
    parse_meta_usage_headers,
    verify_x_hub_signature_256,
)
from app.modules.integrations.whatsapp.validators import mask_sensitive_pin

WHATSAPP_OAUTH_AUTHORIZE_URL = "https://www.facebook.com/{version}/dialog/oauth"


class WhatsAppProviderException(BasePlatformException):
    """Normalized exception translating Meta WhatsApp Cloud API & Graph error codes."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "WHATSAPP_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        wa_error_code: int | None = None,
        graph_subcode: int | None = None,
        details: dict[str, Any] | None = None,
    ):
        payload_details = dict(details or {})
        if retry_after_seconds is not None:
            payload_details["retry_after_seconds"] = retry_after_seconds
        if wa_error_code is not None:
            payload_details["wa_error_code"] = wa_error_code
        if graph_subcode is not None:
            payload_details["graph_subcode"] = graph_subcode
        super().__init__(
            message=mask_sensitive_pin(message),
            code=code,
            status_code=status_code,
            details=payload_details,
        )
        self.retry_after_seconds = retry_after_seconds
        self.wa_error_code = wa_error_code
        self.graph_subcode = graph_subcode


def translate_whatsapp_error_response(
    response: httpx.Response, *, sensitive_pin: str | None = None
) -> WhatsAppProviderException:
    """Normalizes Meta Graph / WhatsApp Cloud API errors while masking any two-step PIN."""
    usage = parse_meta_usage_headers(response.headers)
    retry_after = usage.get("retry_after_seconds")
    try:
        body = response.json()
    except Exception:
        body = {"error": {"message": response.text[:300] or "Upstream WhatsApp Cloud API error"}}

    err = body.get("error", {}) if isinstance(body, dict) else {}
    raw_msg = mask_sensitive_pin(
        str(err.get("error_user_msg") or err.get("message") or "WhatsApp Cloud API error"),
        pin=sensitive_pin,
    )
    wa_code = err.get("code")
    subcode = err.get("error_subcode")
    details: dict[str, Any] = {"http_status": response.status_code}
    if err.get("fbtrace_id"):
        details["fbtrace_id"] = str(err["fbtrace_id"])
    if usage:
        details["usage"] = usage

    if wa_code == 131047:
        return WhatsAppProviderException(
            f"WhatsApp re-engagement window closed (error 131047): {raw_msg}",
            code="WHATSAPP_24H_WINDOW_CLOSED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            wa_error_code=131047,
            graph_subcode=subcode,
            details=details,
        )
    if wa_code == 131049:
        return WhatsAppProviderException(
            f"Per-user marketing frequency limit exceeded (error 131049; unbilled, do not retry immediately): {raw_msg}",
            code="WHATSAPP_FREQUENCY_CAPPED_131049",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=86400,
            wa_error_code=131049,
            graph_subcode=subcode,
            details=details,
        )
    if response.status_code == 429 or wa_code in (4, 17, 32, 613, 130429, 131057):
        return WhatsAppProviderException(
            f"WhatsApp Cloud API throughput/rate limit reached: {raw_msg}",
            code="WHATSAPP_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            retry_after_seconds=retry_after or 60,
            wa_error_code=wa_code,
            graph_subcode=subcode,
            details=details,
        )
    if response.status_code == 401 or wa_code == 190:
        return WhatsAppProviderException(
            f"WhatsApp OAuth or System User token expired/revoked: {raw_msg}",
            code="WHATSAPP_TOKEN_EXPIRED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            wa_error_code=wa_code,
            graph_subcode=subcode,
            details=details,
        )
    if response.status_code == 403 or wa_code in (10, 200, 294):
        return WhatsAppProviderException(
            f"WhatsApp App Review or permission check denied: {raw_msg}",
            code="WHATSAPP_PERMISSION_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
            wa_error_code=wa_code,
            graph_subcode=subcode,
            details=details,
        )
    if response.status_code == 400 or wa_code in (100, 131026):
        return WhatsAppProviderException(
            f"WhatsApp Cloud API rejected request parameters: {raw_msg}",
            code="WHATSAPP_INVALID_REQUEST",
            status_code=status.HTTP_400_BAD_REQUEST,
            wa_error_code=wa_code,
            graph_subcode=subcode,
            details=details,
        )
    return WhatsAppProviderException(
        f"WhatsApp Cloud API upstream failure: {raw_msg}",
        code="WHATSAPP_UPSTREAM_ERROR",
        status_code=(
            response.status_code
            if 400 <= response.status_code < 600
            else status.HTTP_502_BAD_GATEWAY
        ),
        retry_after_seconds=retry_after,
        wa_error_code=wa_code,
        graph_subcode=subcode,
        details=details,
    )


class WhatsAppGraphClient:
    """Async HTTP client wrapping Meta Graph API v25.0 for WhatsApp Business Platform."""

    def __init__(
        self,
        *,
        api_version: str | None = None,
        timeout_seconds: float = 20.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        ver = (api_version or settings.WHATSAPP_GRAPH_API_VERSION or "v25.0").lstrip("/")
        self.api_version = ver if ver.startswith("v") else f"v{ver}"
        self.graph_base = f"https://graph.facebook.com/{self.api_version}"
        self._timeout = timeout_seconds
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self._timeout, transport=self._transport)

    async def _validate_url(self, url: str) -> None:
        if self._transport is not None:
            validate_external_url_sync(url, require_https=True, resolve_dns=False)
        else:
            await validate_external_url(url)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        access_token: str | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        files: Any = None,
        data: dict[str, Any] | None = None,
        sensitive_pin: str | None = None,
    ) -> dict[str, Any]:
        url = path if path.startswith("https://") else f"{self.graph_base}/{path.lstrip('/')}"
        headers: dict[str, str] = {}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        async with self._client() as client:
            resp = await client.request(
                method,
                url,
                headers=headers or None,
                params=params,
                json=json_body,
                data=data,
                files=files,
            )
        if resp.status_code >= 400:
            raise translate_whatsapp_error_response(resp, sensitive_pin=sensitive_pin)
        if not resp.content:
            return {"success": True}
        return resp.json()

    async def exchange_code_for_token(
        self,
        *,
        token_url: str,
        code: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str | None = None,
    ) -> dict[str, Any]:
        """Exchanges Embedded Signup / OAuth authorization code for Cloud API access token."""
        params: dict[str, Any] = {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
        }
        if redirect_uri:
            params["redirect_uri"] = redirect_uri
        return await self._request("GET", token_url, params=params)

    async def revoke_permissions(self, *, access_token: str) -> dict[str, Any]:
        return await self._request("DELETE", "/me/permissions", access_token=access_token)

    async def list_businesses(self, *, access_token: str) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            "/me/businesses",
            access_token=access_token,
            params={"fields": "id,name,verification_status"},
        )
        return list(res.get("data") or [])

    async def list_owned_wabas(
        self, *, business_id: str, access_token: str
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            f"/{business_id}/owned_whatsapp_business_accounts",
            access_token=access_token,
            params={
                "fields": (
                    "id,name,currency,timezone_id,account_review_status,"
                    "business_verification_status,whatsapp_business_manager_messaging_limit"
                )
            },
        )
        return list(res.get("data") or [])

    async def get_waba_details(self, *, waba_id: str, access_token: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"/{waba_id}",
            access_token=access_token,
            params={
                "fields": (
                    "id,name,currency,timezone_id,account_review_status,"
                    "business_verification_status,whatsapp_business_manager_messaging_limit"
                )
            },
        )

    async def list_waba_phone_numbers(
        self, *, waba_id: str, access_token: str
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            f"/{waba_id}/phone_numbers",
            access_token=access_token,
            params={
                "fields": (
                    "id,display_phone_number,verified_name,name_status,"
                    "quality_rating,code_verification_status,platform_type,throughput"
                )
            },
        )
        return list(res.get("data") or [])

    async def subscribe_app_to_waba(self, *, waba_id: str, access_token: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/{waba_id}/subscribed_apps",
            access_token=access_token,
        )

    async def register_phone_number(
        self, *, phone_number_id: str, access_token: str, pin: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/{phone_number_id}/register",
            access_token=access_token,
            json_body={"messaging_product": "whatsapp", "pin": pin},
            sensitive_pin=pin,
        )

    async def get_business_profile(
        self, *, phone_number_id: str, access_token: str
    ) -> dict[str, Any]:
        res = await self._request(
            "GET",
            f"/{phone_number_id}/whatsapp_business_profile",
            access_token=access_token,
            params={
                "fields": "about,address,description,email,profile_picture_url,websites,vertical"
            },
        )
        data = res.get("data") or []
        return dict(data[0]) if isinstance(data, list) and data else {}

    async def update_business_profile(
        self, *, phone_number_id: str, access_token: str, profile: dict[str, Any]
    ) -> dict[str, Any]:
        payload = {"messaging_product": "whatsapp", **profile}
        return await self._request(
            "POST",
            f"/{phone_number_id}/whatsapp_business_profile",
            access_token=access_token,
            json_body=payload,
        )

    async def list_message_templates(
        self, *, waba_id: str, access_token: str, limit: int = 100
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            f"/{waba_id}/message_templates",
            access_token=access_token,
            params={"limit": min(max(1, limit), 250)},
        )
        return list(res.get("data") or [])

    async def create_message_template(
        self, *, waba_id: str, access_token: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/{waba_id}/message_templates",
            access_token=access_token,
            json_body=payload,
        )

    async def delete_message_template(
        self, *, waba_id: str, access_token: str, name: str, hsm_id: str | None = None
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"name": name}
        if hsm_id:
            params["hsm_id"] = hsm_id
        return await self._request(
            "DELETE",
            f"/{waba_id}/message_templates",
            access_token=access_token,
            params=params,
        )

    async def upload_media(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        filename: str,
        mime_type: str,
        content_bytes: bytes,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/{phone_number_id}/media",
            access_token=access_token,
            data={"messaging_product": "whatsapp", "type": mime_type},
            files={"file": (filename, content_bytes, mime_type)},
        )

    async def get_media_metadata(self, *, media_id: str, access_token: str) -> dict[str, Any]:
        data = await self._request("GET", f"/{media_id}", access_token=access_token)
        if isinstance(data, dict) and data.get("url"):
            await self._validate_url(str(data["url"]))
        return data

    async def send_message(
        self,
        *,
        phone_number_id: str,
        access_token: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        body = {"messaging_product": "whatsapp", "recipient_type": "individual", **payload}
        return await self._request(
            "POST",
            f"/{phone_number_id}/messages",
            access_token=access_token,
            json_body=body,
        )

    async def mark_message_read(
        self, *, phone_number_id: str, access_token: str, wa_message_id: str
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"/{phone_number_id}/messages",
            access_token=access_token,
            json_body={
                "messaging_product": "whatsapp",
                "status": "read",
                "message_id": wa_message_id,
            },
        )

    async def get_pricing_analytics(
        self,
        *,
        waba_id: str,
        access_token: str,
        start_ts: int,
        end_ts: int,
        granularity: str = "DAY",
    ) -> dict[str, Any]:
        fields = (
            f"pricing_analytics.start({start_ts}).end({end_ts})"
            f".granularity({granularity}).dimensions(PRICING_CATEGORY,COUNTRY)"
        )
        return await self._request(
            "GET",
            f"/{waba_id}",
            access_token=access_token,
            params={"fields": fields},
        )


__all__ = [
    "WHATSAPP_OAUTH_AUTHORIZE_URL",
    "WhatsAppGraphClient",
    "WhatsAppProviderException",
    "translate_whatsapp_error_response",
    "verify_x_hub_signature_256",
]
