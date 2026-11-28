"""
Unit tests for PinterestAdapter.
Tests sandbox mode, OAuth URL formatting, rotating refresh tokens, webhook verification, and sync pagination.
"""

from __future__ import annotations

from datetime import date
from urllib.parse import unquote

import pytest

from app.modules.integrations.pinterest.adapter import PinterestAdapter
from app.modules.integrations.pinterest.client import PinterestApiError


class TestPinterestAdapterSandbox:
    def setup_method(self) -> None:
        self.adapter = PinterestAdapter(sandbox_mode=True)

    def test_get_authorization_url_contains_comma_separated_scopes_and_pkce(self) -> None:
        """Pinterest OAuth scopes MUST be comma-separated, not space-separated."""
        url = self.adapter.get_authorization_url(
            provider_key="pinterest",
            authorize_url="https://www.pinterest.com/oauth/",
            client_id="pin_client_id",
            redirect_uri="https://app.example.com/callback",
            state="test_state_xyz",
            scopes=["boards:read", "pins:read", "pins:write"],
            code_challenge="challenge_123",
        )
        assert "test_state_xyz" in url
        assert "code_challenge=challenge_123" in url
        assert "code_challenge_method=S256" in url
        assert "boards:read,pins:read,pins:write" in unquote(url)

    @pytest.mark.asyncio
    async def test_exchange_authorization_code_sandbox_returns_token_bundle(self) -> None:
        bundle = await self.adapter.exchange_authorization_code(
            provider_key="pinterest",
            token_url="https://api.pinterest.com/v5/oauth/token",
            code="sandbox_auth_code",
            redirect_uri="https://app.example.com/callback",
            client_id="cid",
            client_secret="csec",
        )
        assert bundle.access_token.startswith("pin_sandbox_at_")
        assert (bundle.refresh_token or "").startswith("pin_sandbox_rt_")
        assert bundle.raw_metadata["continuous_refresh"] is True

    @pytest.mark.asyncio
    async def test_refresh_token_sandbox_rotates_refresh_token(self) -> None:
        bundle = await self.adapter.refresh_token(
            provider_key="pinterest",
            token_url="https://api.pinterest.com/v5/oauth/token",
            refresh_token="pin_sandbox_rt_original",
            client_id="cid",
            client_secret="csec",
        )
        assert bundle.refresh_token != "pin_sandbox_rt_original"
        assert bundle.raw_metadata["refresh_token_rotated"] is True

    @pytest.mark.asyncio
    async def test_revoke_token_sandbox_succeeds(self) -> None:
        revoked = await self.adapter.revoke_token(
            provider_key="pinterest",
            revoke_url="https://api.pinterest.com/v5/oauth/token/revoke",
            token="fake_sandbox_access_token",
            client_id="cid",
            client_secret="csec",
        )
        assert revoked is True

    @pytest.mark.asyncio
    async def test_get_connected_account_sandbox(self) -> None:
        acct = await self.adapter.get_connected_account(
            provider_key="pinterest",
            access_token="sandbox_token_abc",
            scopes=["user_accounts:read"],
        )
        assert acct.provider_account_id.startswith("pin_acct_")
        assert acct.account_type == "BUSINESS"

    @pytest.mark.asyncio
    async def test_discover_accounts_sandbox(self) -> None:
        results = await self.adapter.discover_accounts(
            provider_key="pinterest",
            access_token="sandbox_token",
            scopes=["user_accounts:read"],
        )
        assert len(results) == 1
        assert results[0].account_type == "BUSINESS"

    @pytest.mark.asyncio
    async def test_validate_connection_sandbox(self) -> None:
        health = await self.adapter.validate_connection(
            provider_key="pinterest",
            access_token="sandbox_token",
            token_expires_at=None,
        )
        assert health.healthy is True
        assert health.status == "CONNECTED"

    @pytest.mark.asyncio
    async def test_list_boards_sandbox(self) -> None:
        boards = await self.adapter.list_boards(access_token="sandbox_token")
        assert len(boards["items"]) >= 2

    @pytest.mark.asyncio
    async def test_list_pins_sandbox(self) -> None:
        pins = await self.adapter.list_pins(access_token="sandbox_token")
        assert len(pins["items"]) >= 1

    def test_get_capabilities_returns_pinterest_capabilities(self) -> None:
        caps = self.adapter.get_capabilities("pinterest")
        cap_keys = {c.capability_key for c in caps}
        assert "boards.manage" in cap_keys
        assert "pins.create" in cap_keys
        assert "engagement.comments_and_messaging" in cap_keys

    def test_verify_webhook_always_returns_invalid(self) -> None:
        """Pinterest v5 has no organic webhooks — verify_webhook must always return is_valid=False."""
        result = self.adapter.verify_webhook(
            provider_key="pinterest",
            payload_bytes=b'{"some": "payload"}',
            headers={},
            signing_secret="secret",
        )
        assert result.is_valid is False
        assert "unsupported" in result.sanitized_reason.lower()

    @pytest.mark.asyncio
    async def test_fetch_sync_page_boards_returns_sync_page_result(self) -> None:
        result = await self.adapter.fetch_sync_page(
            provider_key="pinterest",
            access_token="sandbox_token",
            resource_type="boards",
            cursor=None,
        )
        assert result.items_processed >= 1
        assert result.has_more is False
        assert result.metadata["resource_type"] == "boards"

    @pytest.mark.asyncio
    async def test_fetch_sync_page_pins_returns_sync_page_result(self) -> None:
        result = await self.adapter.fetch_sync_page(
            provider_key="pinterest",
            access_token="sandbox_token",
            resource_type="pins",
            cursor=None,
        )
        assert result.items_processed >= 1
        assert result.metadata["resource_type"] == "pins"

    def test_sandbox_analytics_payload_contains_daily_and_summary(self) -> None:
        payload = self.adapter._sandbox_analytics_payload(
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 7),
        )
        assert "daily_metrics" in payload["all"]
        assert len(payload["all"]["daily_metrics"]) == 7
        assert "IMPRESSION" in payload["all"]["summary_metrics"]


class TestPinterestAdapterSandboxScenarios:
    @pytest.mark.asyncio
    async def test_rate_limited_scenario_raises_429_on_pin_create(self) -> None:
        adapter = PinterestAdapter(sandbox_mode=True, sandbox_scenario="rate_limited")
        with pytest.raises(PinterestApiError) as exc_info:
            await adapter.create_pin(
                access_token="any_token",
                payload={"board_id": "brd_1", "title": "Rate Limited"},
            )
        assert exc_info.value.status_code == 429
        assert exc_info.value.retryable is True

    @pytest.mark.asyncio
    async def test_no_accounts_scenario_returns_empty_list(self) -> None:
        adapter = PinterestAdapter(sandbox_mode=True, sandbox_scenario="no_accounts")
        results = await adapter.discover_accounts(
            provider_key="pinterest",
            access_token="sandbox_token",
            scopes=[],
        )
        assert results == []

    @pytest.mark.asyncio
    async def test_revoked_scenario_returns_unhealthy_revoked_result(self) -> None:
        adapter = PinterestAdapter(sandbox_mode=True, sandbox_scenario="revoked")
        health = await adapter.validate_connection(
            provider_key="pinterest",
            access_token="revoked_token",
            token_expires_at=None,
        )
        assert health.healthy is False
        assert health.status == "REVOKED"
