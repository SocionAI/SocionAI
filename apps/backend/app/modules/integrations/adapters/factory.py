"""
Provider Adapter Resolver & Factory.
Supports sandbox/testing deterministic mock execution and strict separation of unconfigured live providers.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.modules.integrations.adapters.mock import SandboxMockIntegrationAdapter
from app.modules.integrations.gbp.adapter import GoogleBusinessProfileAdapter
from app.modules.integrations.google_ads.adapter import GoogleAdsAdapter
from app.modules.integrations.google_analytics.adapter import GoogleAnalyticsAdapter
from app.modules.integrations.gsc.adapter import GoogleSearchConsoleAdapter
from app.modules.integrations.linkedin.adapter import LinkedInAdapter
from app.modules.integrations.meta.adapter import MetaChannelAdapter
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.pinterest.adapter import PinterestAdapter
from app.modules.integrations.ports.base import IntegrationProviderAdapterPort
from app.modules.integrations.tiktok.adapter import TikTokAdapter
from app.modules.integrations.whatsapp.adapter import WhatsAppBusinessAdapter
from app.modules.integrations.x.adapter import XAdapter
from app.modules.integrations.youtube.adapter import YouTubeAdapter


class UnconfiguredLiveProviderAdapterError(RuntimeError):
    """Raised when live HTTP dispatch is attempted without approved production credentials/adapter."""


def get_integration_adapter(
    provider_key: str,
    *,
    force_mock: bool = False,
) -> IntegrationProviderAdapterPort:
    """
    Resolves the appropriate integration adapter for the target provider.
    In development, testing, and sandbox modes (or when force_mock=True), external
    APIs are never invoked inadvertently.
    """
    settings = get_settings()
    is_sandbox = (
        force_mock
        or settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )

    if provider_key == ProviderKey.GOOGLE_BUSINESS_PROFILE.value:
        return GoogleBusinessProfileAdapter(sandbox_mode=is_sandbox)

    if provider_key in (
        ProviderKey.FACEBOOK.value,
        ProviderKey.INSTAGRAM.value,
        ProviderKey.META_FACEBOOK.value,
        ProviderKey.META_INSTAGRAM.value,
    ):
        return MetaChannelAdapter(sandbox_mode=is_sandbox)

    if provider_key == ProviderKey.LINKEDIN.value:
        return LinkedInAdapter(sandbox_mode=is_sandbox)

    if provider_key == ProviderKey.X.value:
        return XAdapter(sandbox_mode=is_sandbox)
    if provider_key in {ProviderKey.YOUTUBE.value, ProviderKey.YOUTUBE_ANALYTICS.value}:
        return YouTubeAdapter(sandbox_mode=is_sandbox)
    if provider_key == ProviderKey.PINTEREST.value:
        return PinterestAdapter(sandbox_mode=is_sandbox)
    if provider_key == ProviderKey.TIKTOK.value:
        return TikTokAdapter(sandbox_mode=is_sandbox)
    if provider_key == ProviderKey.WHATSAPP_BUSINESS.value:
        return WhatsAppBusinessAdapter(sandbox_mode=is_sandbox)
    if provider_key == ProviderKey.GOOGLE_ADS.value:
        return GoogleAdsAdapter(sandbox_mode=is_sandbox)
    if provider_key == ProviderKey.GOOGLE_ANALYTICS.value:
        return GoogleAnalyticsAdapter(sandbox_mode=is_sandbox)
    if provider_key == ProviderKey.GOOGLE_SEARCH_CONSOLE.value:
        return GoogleSearchConsoleAdapter(sandbox_mode=is_sandbox)

    if is_sandbox:
        return SandboxMockIntegrationAdapter()

    raise UnconfiguredLiveProviderAdapterError(
        f"Live HTTP adapter for provider '{provider_key}' is awaiting production credentials "
        f"and provider-specific channel implementation."
    )
