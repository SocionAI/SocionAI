"""
Abstract Provider Adapter Port & Standardized Data Contracts for External Platforms.
Insulates domain orchestration from provider-specific OAuth, discovery, webhook,
and synchronization protocols.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class CapabilitySpec:
    """Verified provider capability specification."""

    capability_key: str
    display_name: str
    access_type: str
    required_scopes: list[str]
    api_availability: str
    is_supported: bool
    access_restrictions: str | None = None
    app_review_required: bool = False
    app_review_notes: str | None = None
    limitations: str | None = None
    supported_account_types: list[str] = field(default_factory=list)
    implementation_status: str = "MOCK_SUPPORTED"


@dataclass
class OAuthTokenBundle:
    """Normalized OAuth token response (strictly redacted from logs/repr)."""

    access_token: str
    refresh_token: str | None = None
    id_token: str | None = None
    token_type: str = "Bearer"
    expires_in_seconds: int | None = 3600
    refresh_expires_in_seconds: int | None = None
    granted_scopes: list[str] = field(default_factory=list)
    provider_user_id: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)

    def __repr__(self) -> str:
        return (
            f"OAuthTokenBundle(token_type={self.token_type!r}, "
            f"has_refresh={bool(self.refresh_token)}, "
            f"expires_in_seconds={self.expires_in_seconds!r}, "
            f"scopes={len(self.granted_scopes)})"
        )


@dataclass
class DiscoveredExternalAccount:
    """Normalized discovered remote account (Page, Location, Channel, Property, Ad Account)."""

    provider_account_id: str
    account_name: str
    display_name: str
    account_type: str
    provider_user_id: str | None = None
    profile_image_url: str | None = None
    granted_scopes: list[str] = field(default_factory=list)
    available_capabilities: list[str] = field(default_factory=list)
    provider_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ConnectionHealthResult:
    """Normalized result of checking remote/token health."""

    healthy: bool
    status: str
    token_valid: bool
    sanitized_message: str
    checked_at: datetime
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class WebhookVerificationResult:
    """Normalized verification and parsing result for an inbound provider webhook."""

    is_valid: bool
    event_id: str
    event_type: str
    route_key: str | None = None
    event_timestamp: datetime | None = None
    sanitized_reason: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class SyncPageResult:
    """Normalized paginated sync response used by incremental sync workers."""

    items_processed: int
    next_cursor: str | None = None
    has_more: bool = False
    rate_limit_remaining: int | None = None
    rate_limit_limit: int | None = None
    reset_at: datetime | None = None
    retry_after_seconds: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class IntegrationProviderAdapterPort(ABC):
    """Abstract interface implemented by all external platform integration adapters."""

    @abstractmethod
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
        """Builds a provider-compliant OAuth 2.0 authorization URL."""
        pass

    @abstractmethod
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
        """Exchanges a temporary authorization code for OAuth tokens."""
        pass

    @abstractmethod
    async def refresh_token(
        self,
        *,
        provider_key: str,
        token_url: str,
        refresh_token: str,
        client_id: str,
        client_secret: str,
    ) -> OAuthTokenBundle:
        """Refreshes an expired or expiring access token."""
        pass

    @abstractmethod
    async def revoke_token(
        self,
        *,
        provider_key: str,
        revoke_url: str | None,
        token: str,
        client_id: str,
        client_secret: str,
    ) -> bool:
        """Revokes an access or refresh token at the upstream provider when supported."""
        pass

    @abstractmethod
    async def get_connected_account(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> DiscoveredExternalAccount:
        """Fetches primary identity profile for the authenticated connection."""
        pass

    @abstractmethod
    async def discover_accounts(
        self,
        *,
        provider_key: str,
        access_token: str,
        scopes: list[str],
    ) -> list[DiscoveredExternalAccount]:
        """Discovers accessible external accounts/pages/locations/properties."""
        pass

    @abstractmethod
    async def validate_connection(
        self,
        *,
        provider_key: str,
        access_token: str,
        token_expires_at: datetime | None,
    ) -> ConnectionHealthResult:
        """Validates active token usability and upstream connection status."""
        pass

    @abstractmethod
    def get_capabilities(self, provider_key: str) -> list[CapabilitySpec]:
        """Returns accurate supported/unsupported capabilities for the provider."""
        pass

    @abstractmethod
    def verify_webhook(
        self,
        *,
        provider_key: str,
        payload_bytes: bytes,
        headers: dict[str, str],
        signing_secret: str,
    ) -> WebhookVerificationResult:
        """Verifies inbound webhook authenticity and parses event metadata safely."""
        pass

    @abstractmethod
    async def fetch_sync_page(
        self,
        *,
        provider_key: str,
        access_token: str,
        resource_type: str,
        cursor: str | None = None,
    ) -> SyncPageResult:
        """Fetches one incremental page of sync metadata for connection synchronization."""
        pass
