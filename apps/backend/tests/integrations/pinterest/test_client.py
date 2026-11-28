"""
Unit tests for Pinterest HTTP client utilities.
Tests rate limit header parsing, Basic Auth encoding, error handling, S3 upload, and token calls.
"""

from __future__ import annotations

import base64
from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.modules.integrations.pinterest.client import (
    PinterestApiError,
    PinterestHttpClient,
    PinterestRateLimitHeaders,
    build_pinterest_basic_auth_header,
    parse_pinterest_rate_limit_headers,
)


class TestParsePinterestRateLimitHeaders:
    def test_full_headers_parsed_correctly(self) -> None:
        headers = httpx.Headers(
            {
                "x-ratelimit-limit": "100",
                "x-ratelimit-remaining": "87",
                "x-ratelimit-reset": "60",
                "retry-after": "0",
            }
        )
        result = parse_pinterest_rate_limit_headers(headers)
        assert result.limit == 100
        assert result.remaining == 87
        assert result.reset_seconds == 60
        assert result.retry_after_seconds == 0

    def test_missing_headers_return_none_fields(self) -> None:
        result = parse_pinterest_rate_limit_headers(httpx.Headers({}))
        assert result.limit is None
        assert result.remaining is None
        assert result.reset_seconds is None
        assert result.retry_after_seconds is None

    def test_partial_headers_handled(self) -> None:
        result = parse_pinterest_rate_limit_headers(httpx.Headers({"x-ratelimit-remaining": "5"}))
        assert result.remaining == 5
        assert result.limit is None

    def test_non_numeric_headers_handled_gracefully(self) -> None:
        result = parse_pinterest_rate_limit_headers(httpx.Headers({"x-ratelimit-limit": "abc"}))
        assert result.limit is None

    def test_returns_dataclass_instance(self) -> None:
        result = parse_pinterest_rate_limit_headers(httpx.Headers({}))
        assert isinstance(result, PinterestRateLimitHeaders)


class TestBuildPinterestBasicAuthHeader:
    def test_produces_correct_base64_encoding(self) -> None:
        header = build_pinterest_basic_auth_header(client_id="my_app", client_secret="my_secret")
        expected = "Basic " + base64.b64encode(b"my_app:my_secret").decode("ascii")
        assert header == expected

    def test_colon_in_id_secret_encoded_correctly(self) -> None:
        header = build_pinterest_basic_auth_header(client_id="app123", client_secret="sec456")
        decoded = base64.b64decode(header.replace("Basic ", "")).decode("utf-8")
        assert decoded == "app123:sec456"

    def test_special_chars_in_secret_encoded(self) -> None:
        header = build_pinterest_basic_auth_header(client_id="id", client_secret="p@ss!#$%")
        decoded = base64.b64decode(header.replace("Basic ", "")).decode("utf-8")
        assert decoded == "id:p@ss!#$%"


class TestPinterestApiError:
    def test_retryable_on_429(self) -> None:
        err = PinterestApiError(
            message="Rate limited",
            status_code=429,
            code="RATE_LIMITED",
            retryable=True,
            retry_after_seconds=30,
        )
        assert err.retryable is True
        assert err.retry_after_seconds == 30

    def test_not_retryable_on_422(self) -> None:
        err = PinterestApiError(
            message="Invalid payload",
            status_code=422,
            code="INVALID_PAYLOAD",
            retryable=False,
        )
        assert err.retryable is False

    def test_str_representation_contains_message(self) -> None:
        err = PinterestApiError(message="Server error", status_code=500, code="SERVER_ERROR")
        assert "Server error" in str(err)


class TestS3UploadNoBearerToken:
    @pytest.mark.asyncio
    async def test_s3_upload_does_not_send_bearer_token(self) -> None:
        """Step 2 of /v5/media upload: POST to AWS S3 must NOT send Authorization header."""
        client = PinterestHttpClient(base_url="https://api.pinterest.com/v5")
        captured_kwargs: dict[str, Any] = {}

        async def mock_post(self_cli: object, url: str, **kwargs: Any) -> httpx.Response:
            captured_kwargs.update(kwargs)
            return httpx.Response(204)

        with (
            patch(
                "app.modules.integrations.pinterest.client.validate_external_url_sync",
                side_effect=lambda u, **kw: u,
            ),
            patch.object(httpx.AsyncClient, "post", mock_post),
        ):
            await client.upload_media_to_s3_presigned(
                upload_url="https://s3.amazonaws.com/pinterest-bucket/upload",
                upload_parameters={"key": "test-key", "policy": "encoded-policy"},
                file_bytes=b"fake-video-bytes",
                mime_type="video/mp4",
                filename="test.mp4",
            )

        headers = captured_kwargs.get("headers") or {}
        assert "Authorization" not in headers
        assert "authorization" not in {str(k).lower() for k in headers}
        assert "file" in captured_kwargs.get("files", {})


class TestTokenExchangeAndRefreshMocked:
    @pytest.mark.asyncio
    async def test_exchange_code_sends_basic_auth_and_continuous_refresh(self) -> None:
        client = PinterestHttpClient(base_url="https://api.pinterest.com/v5")
        captured_headers: dict[str, str] = {}
        captured_form: dict[str, str] = {}

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.content = b'{"ok":true}'
        mock_resp.headers = httpx.Headers({"x-ratelimit-remaining": "95"})
        mock_resp.json.return_value = {
            "access_token": "fake_access_token",
            "refresh_token": "fake_refresh_token",
            "token_type": "bearer",
            "expires_in": 2592000,
            "scope": "boards:read,pins:read,pins:write",
        }

        async def mock_request(self_cli: object, method: str, url: str, **kwargs: Any) -> MagicMock:
            captured_headers.update(kwargs.get("headers") or {})
            captured_form.update(kwargs.get("data") or {})
            return mock_resp

        with patch.object(httpx.AsyncClient, "request", mock_request):
            result = await client.exchange_authorization_code(
                token_url="https://api.pinterest.com/v5/oauth/token",
                code="auth_code_xyz",
                redirect_uri="https://app.example.com/callback",
                client_id="app123",
                client_secret="sec456",
                continuous_refresh=True,
            )

        assert result["access_token"] == "fake_access_token"
        assert result["refresh_token"] == "fake_refresh_token"
        assert captured_headers["Authorization"].startswith("Basic ")
        assert captured_form["continuous_refresh"] == "true"

    @pytest.mark.asyncio
    async def test_refresh_token_with_continuous_refresh_sets_refresh_on(self) -> None:
        client = PinterestHttpClient(base_url="https://api.pinterest.com/v5")
        captured_form: dict[str, str] = {}

        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.content = b'{"ok":true}'
        mock_resp.headers = httpx.Headers({})
        mock_resp.json.return_value = {
            "access_token": "new_access_token",
            "refresh_token": "new_rotated_refresh_token",
            "token_type": "bearer",
            "expires_in": 2592000,
        }

        async def mock_request(self_cli: object, method: str, url: str, **kwargs: Any) -> MagicMock:
            captured_form.update(kwargs.get("data") or {})
            return mock_resp

        with patch.object(httpx.AsyncClient, "request", mock_request):
            result = await client.refresh_access_token(
                token_url="https://api.pinterest.com/v5/oauth/token",
                refresh_token="old_refresh_token",
                client_id="app123",
                client_secret="sec456",
                continuous_refresh=True,
            )

        assert result["access_token"] == "new_access_token"
        assert result["refresh_token"] == "new_rotated_refresh_token"
        assert captured_form.get("refresh_on") == "true"
