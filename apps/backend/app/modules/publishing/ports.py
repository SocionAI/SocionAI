"""
Standardized Publishing Channel Adapter Port & Normalized Dispatch Contracts.
Insulates Content Calendar and Publishing Scheduler from network-specific REST protocols
while strictly delegating to verified Prompt 18-24 channel integrations (zero duplication).
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import TenantContext


@dataclass(slots=True)
class ConnectedDestinationAccount:
    """Normalized publishable connected social, listing, video, or WhatsApp destination."""

    provider_key: str
    external_account_ref_id: str
    integration_connection_id: uuid.UUID | None
    destination_label: str
    account_type: str | None
    connection_status: str
    business_id: uuid.UUID | None
    location_id: uuid.UUID | None
    is_eligible_to_publish: bool
    ineligible_reason: str | None = None
    granted_scopes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PublishingDispatchRequest:
    """Normalized execution payload passed from scheduler worker to channel adapter."""

    organization_id: uuid.UUID
    schedule_id: uuid.UUID
    target_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None
    provider_key: str
    external_account_ref_id: str
    integration_connection_id: uuid.UUID | None
    title: str
    body_text: str
    link_url: str | None
    hashtags: list[str]
    content_type: str
    variant_payload: dict[str, Any]
    media_assets: list[dict[str, Any]]
    idempotency_key: str


@dataclass(slots=True)
class PublishingDispatchResult:
    """Normalized external publishing outcome returned for history, retry, and reconciliation."""

    status: str  # PUBLISHED | UPLOADING | FAILED | REQUIRES_ATTENTION
    external_post_id: str | None = None
    external_post_url: str | None = None
    downstream_entity_type: str | None = None
    downstream_entity_id: str | None = None
    provider_response: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None
    error_category: str | None = None
    is_retryable: bool = False
    ambiguous_provider_state: bool = False
    requires_reauth: bool = False


class PublishingChannelAdapterPort(ABC):
    """Unified port implemented by each verified Prompt 18-24 publishing channel adapter."""

    provider_key: str

    @abstractmethod
    async def list_publishable_destinations(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        business_id: uuid.UUID | None = None,
    ) -> list[ConnectedDestinationAccount]:
        """Lists connected accounts under active tenant/agency/branch isolation."""
        pass

    @abstractmethod
    async def validate_destination_eligibility(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        external_account_ref_id: str,
    ) -> ConnectedDestinationAccount:
        """Verifies account existence, connection state, scopes, and API eligibility."""
        pass

    @abstractmethod
    async def publish(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
    ) -> PublishingDispatchResult:
        """Executes publication through the underlying verified integration module."""
        pass

    @abstractmethod
    async def reconcile(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        req: PublishingDispatchRequest,
        downstream_entity_id: str | None,
        external_post_id: str | None,
    ) -> PublishingDispatchResult | None:
        """Checks whether an ambiguous or partial attempt already published remotely."""
        pass

    @abstractmethod
    async def cancel_remote_if_supported(
        self,
        db: AsyncSession,
        *,
        tenant_context: TenantContext,
        downstream_entity_id: str | None,
    ) -> bool:
        """Cancels any downstream pre-staged entity when cancelled prior to live publication."""
        pass
