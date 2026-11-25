"""
Official LinkedIn REST API & OpenID Connect HTTP Client & Webhook Security Verifier.
Uses versioned /rest/* endpoints with mandatory LinkedIn-Version (YYYYMM) and
X-Restli-Protocol-Version: 2.0.0 headers, OIDC /v2/userinfo, 3-step media uploaders,
/rest/posts, /rest/socialActions comments, and HMAC challengeCode / X-LI-Signature checks.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException
from app.core.ssrf import validate_external_url

LINKEDIN_OAUTH_AUTHORIZE_URL = "https://www.linkedin.com/oauth/v2/authorization"
LINKEDIN_OAUTH_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
LINKEDIN_OAUTH_REVOKE_URL = "https://www.linkedin.com/oauth/v2/revoke"
LINKEDIN_OAUTH_INTROSPECT_URL = "https://www.linkedin.com/oauth/v2/introspectToken"
LINKEDIN_REST_BASE_URL = "https://api.linkedin.com/rest"
LINKEDIN_V2_BASE_URL = "https://api.linkedin.com/v2"


class LinkedInProviderException(BasePlatformException):
    """Normalized exception translating LinkedIn REST API, quota, and tier errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "LINKEDIN_API_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        retry_after_seconds: int | None = None,
        service_error_code: int | None = None,
        details: dict[str, Any] | None = None,
    ):
        payload_details = dict(details or {})
        if retry_after_seconds is not None:
            payload_details["retry_after_seconds"] = retry_after_seconds
        if service_error_code is not None:
            payload_details["service_error_code"] = service_error_code
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
            details=payload_details,
        )
        self.retry_after_seconds = retry_after_seconds
        self.service_error_code = service_error_code


def compute_linkedin_webhook_challenge_response(challenge_code: str, client_secret: str) -> str:
    """Computes hex HMAC-SHA256 challengeResponse for LinkedIn GET webhook validation."""
    return hmac.new(
        client_secret.encode("utf-8"),
        challenge_code.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_linkedin_webhook_signature(
    raw_body: bytes, signature_header: str | None, client_secret: str
) -> bool:
    """
    Verifies LinkedIn X-LI-Signature HMAC-SHA256 over literal 'hmacsha256=' + raw_body bytes.
    Rejects unsigned or tampered webhook POST payloads safely in constant time.
    """
    if not signature_header or not client_secret:
        return False
    expected = hmac.new(
        client_secret.encode("utf-8"),
        b"hmacsha256=" + raw_body,
        hashlib.sha256,
    ).hexdigest()
    normalized_sig = signature_header.strip().lower()
    return hmac.compare_digest(expected, normalized_sig)


def parse_linkedin_rate_limit_headers(
    headers: httpx.Headers | dict[str, str],
) -> dict[str, Any]:
    """Extracts Retry-After and LinkedIn diagnostic headers safely."""
    lower = {k.lower(): v for k, v in headers.items()}
    info: dict[str, Any] = {}
    retry_after = lower.get("retry-after")
    if retry_after and str(retry_after).isdigit():
        info["retry_after_seconds"] = int(retry_after)
    if "x-restli-id" in lower:
        info["restli_id"] = lower["x-restli-id"]
    if "x-li-uuid" in lower:
        info["li_uuid"] = lower["x-li-uuid"]
    return info


class LinkedInHttpClient:
    """Async HTTPX client targeting LinkedIn REST API and OAuth 2.0 / OIDC endpoints."""

    def __init__(
        self,
        *,
        api_version: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        settings = get_settings()
        self.api_version = (api_version or settings.LINKEDIN_API_VERSION).strip()
        self._transport = transport
        self._timeout = timeout_seconds

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self._timeout, transport=self._transport)

    def _rest_headers(
        self, access_token: str, extra: dict[str, str] | None = None
    ) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "LinkedIn-Version": self.api_version,
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def _raise_for_linkedin_error(self, resp: httpx.Response) -> None:
        telemetry = parse_linkedin_rate_limit_headers(resp.headers)
        try:
            body = resp.json()
        except Exception:
            body = {"message": resp.text[:500]}

        message = str(
            body.get("message")
            or body.get("error_description")
            or body.get("error")
            or f"LinkedIn API returned HTTP {resp.status_code}"
        )
        service_code = body.get("serviceErrorCode")
        if resp.status_code == 429:
            retry_after = int(telemetry.get("retry_after_seconds") or 3600)
            raise LinkedInProviderException(
                f"LinkedIn API quota exceeded (midnight UTC reset): {message}",
                code="LINKEDIN_RATE_LIMIT_EXCEEDED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                retry_after_seconds=retry_after,
                service_error_code=service_code,
            )
        if resp.status_code == 401 or body.get("error") == "invalid_grant":
            raise LinkedInProviderException(
                f"LinkedIn authorization expired or revoked: {message}",
                code="LINKEDIN_TOKEN_EXPIRED",
                status_code=status.HTTP_401_UNAUTHORIZED,
                service_error_code=service_code,
            )
        if resp.status_code == 403:
            raise LinkedInProviderException(
                f"LinkedIn API permission or product tier denied: {message}",
                code="LINKEDIN_PERMISSION_DENIED",
                status_code=status.HTTP_403_FORBIDDEN,
                service_error_code=service_code,
            )
        raise LinkedInProviderException(
            message,
            code="LINKEDIN_API_ERROR",
            status_code=(
                status.HTTP_422_UNPROCESSABLE_CONTENT
                if resp.status_code == 422 or resp.status_code == 400
                else status.HTTP_502_BAD_GATEWAY
            ),
            service_error_code=service_code,
        )

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        form_data: dict[str, Any] | None = None,
        content: bytes | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        await validate_external_url(url, require_https=True, resolve_dns=False)
        async with self._client() as client:
            resp = await client.request(
                method,
                url,
                headers=headers,
                params=params,
                json=json_body,
                data=form_data,
                content=content,
            )
        if resp.status_code >= 400:
            self._raise_for_linkedin_error(resp)
        telemetry = parse_linkedin_rate_limit_headers(resp.headers)
        if not resp.content:
            return {}, telemetry
        try:
            payload = resp.json()
        except Exception:
            payload = {"raw_text": resp.text}
        return (payload if isinstance(payload, dict) else {"elements": payload}), telemetry

    async def exchange_code(
        self, *, code: str, redirect_uri: str, client_id: str, client_secret: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            LINKEDIN_OAUTH_TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        return data

    async def refresh_token(
        self, *, refresh_token: str, client_id: str, client_secret: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            LINKEDIN_OAUTH_TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        return data

    async def introspect_token(
        self, *, token: str, client_id: str, client_secret: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            LINKEDIN_OAUTH_INTROSPECT_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data={
                "client_id": client_id,
                "client_secret": client_secret,
                "token": token,
            },
        )
        return data

    async def revoke_token(
        self, *, token: str, client_id: str, client_secret: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            LINKEDIN_OAUTH_REVOKE_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            form_data={
                "client_id": client_id,
                "client_secret": client_secret,
                "token": token,
            },
        )
        return data

    async def get_userinfo(self, access_token: str) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_V2_BASE_URL}/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        return data

    async def get_organization_acls(self, access_token: str) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/organizationAcls",
            headers=self._rest_headers(access_token),
            params={"q": "roleAssignee", "state": "APPROVED"},
        )
        return data

    async def get_organization(self, access_token: str, org_id: str) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/organizations/{quote(org_id, safe='')}",
            headers=self._rest_headers(access_token),
        )
        return data

    async def get_organization_follower_size(
        self, access_token: str, organization_urn: str
    ) -> dict[str, Any]:
        encoded = quote(organization_urn, safe="")
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/networkSizes/{encoded}",
            headers=self._rest_headers(access_token),
            params={"edgeType": "COMPANY_FOLLOWED_BY_MEMBER"},
        )
        return data

    async def initialize_image_upload(self, access_token: str, owner_urn: str) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            f"{LINKEDIN_REST_BASE_URL}/images",
            headers=self._rest_headers(access_token),
            params={"action": "initializeUpload"},
            json_body={"initializeUploadRequest": {"owner": owner_urn}},
        )
        return data

    async def initialize_document_upload(self, access_token: str, owner_urn: str) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            f"{LINKEDIN_REST_BASE_URL}/documents",
            headers=self._rest_headers(access_token),
            params={"action": "initializeUpload"},
            json_body={"initializeUploadRequest": {"owner": owner_urn}},
        )
        return data

    async def initialize_video_upload(
        self,
        access_token: str,
        *,
        owner_urn: str,
        file_size_bytes: int,
        upload_captions: bool = False,
        upload_thumbnail: bool = False,
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            f"{LINKEDIN_REST_BASE_URL}/videos",
            headers=self._rest_headers(access_token),
            params={"action": "initializeUpload"},
            json_body={
                "initializeUploadRequest": {
                    "owner": owner_urn,
                    "fileSizeBytes": file_size_bytes,
                    "uploadCaptions": upload_captions,
                    "uploadThumbnail": upload_thumbnail,
                }
            },
        )
        return data

    async def finalize_video_upload(
        self,
        access_token: str,
        *,
        video_urn: str,
        upload_token: str,
        uploaded_part_ids: list[str],
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "POST",
            f"{LINKEDIN_REST_BASE_URL}/videos",
            headers=self._rest_headers(access_token),
            params={"action": "finalizeUpload"},
            json_body={
                "finalizeUploadRequest": {
                    "video": video_urn,
                    "uploadToken": upload_token,
                    "uploadedPartIds": uploaded_part_ids,
                }
            },
        )
        return data

    async def upload_binary(
        self,
        upload_url: str,
        binary_payload: bytes,
        *,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "PUT",
            upload_url,
            headers={"Content-Type": content_type},
            content=binary_payload,
        )
        return data

    async def create_post(
        self, access_token: str, payload: dict[str, Any]
    ) -> tuple[str, dict[str, Any]]:
        data, telemetry = await self._request(
            "POST",
            f"{LINKEDIN_REST_BASE_URL}/posts",
            headers=self._rest_headers(access_token),
            json_body=payload,
        )
        post_urn = str(telemetry.get("restli_id") or data.get("id") or "")
        return post_urn, data

    async def delete_post(self, access_token: str, post_urn: str) -> dict[str, Any]:
        data, _ = await self._request(
            "DELETE",
            f"{LINKEDIN_REST_BASE_URL}/posts/{quote(post_urn, safe='')}",
            headers=self._rest_headers(access_token),
        )
        return data

    async def list_comments(self, access_token: str, target_urn: str) -> dict[str, Any]:
        encoded = quote(target_urn, safe="")
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/socialActions/{encoded}/comments",
            headers=self._rest_headers(access_token),
        )
        return data

    async def create_comment(
        self, access_token: str, *, target_urn: str, actor_urn: str, text: str
    ) -> dict[str, Any]:
        encoded = quote(target_urn, safe="")
        data, telemetry = await self._request(
            "POST",
            f"{LINKEDIN_REST_BASE_URL}/socialActions/{encoded}/comments",
            headers=self._rest_headers(access_token),
            json_body={"actor": actor_urn, "message": {"text": text}},
        )
        if "commentUrn" not in data and telemetry.get("restli_id"):
            data["commentUrn"] = telemetry["restli_id"]
        return data

    async def delete_comment(
        self, access_token: str, *, target_urn: str, comment_id: str, actor_urn: str
    ) -> dict[str, Any]:
        encoded_target = quote(target_urn, safe="")
        encoded_comment = quote(comment_id, safe="")
        data, _ = await self._request(
            "DELETE",
            f"{LINKEDIN_REST_BASE_URL}/socialActions/{encoded_target}/comments/{encoded_comment}",
            headers=self._rest_headers(access_token),
            params={"actor": actor_urn},
        )
        return data

    async def get_social_metadata(self, access_token: str, entity_urn: str) -> dict[str, Any]:
        encoded = quote(entity_urn, safe="")
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/socialMetadata/{encoded}",
            headers=self._rest_headers(access_token),
        )
        return data

    async def get_share_statistics(
        self, access_token: str, organization_urn: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/organizationalEntityShareStatistics",
            headers=self._rest_headers(access_token),
            params={"q": "organizationalEntity", "organizationalEntity": organization_urn},
        )
        return data

    async def get_follower_statistics(
        self, access_token: str, organization_urn: str
    ) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/organizationalEntityFollowerStatistics",
            headers=self._rest_headers(access_token),
            params={"q": "organizationalEntity", "organizationalEntity": organization_urn},
        )
        return data

    async def get_page_statistics(self, access_token: str, organization_urn: str) -> dict[str, Any]:
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/organizationPageStatistics",
            headers=self._rest_headers(access_token),
            params={"q": "organization", "organization": organization_urn},
        )
        return data

    async def get_member_post_analytics(
        self, access_token: str, post_urn: str | None = None
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"q": "entity", "entity": post_urn} if post_urn else {"q": "me"}
        data, _ = await self._request(
            "GET",
            f"{LINKEDIN_REST_BASE_URL}/memberCreatorPostAnalytics",
            headers=self._rest_headers(access_token),
            params=params,
        )
        return data
