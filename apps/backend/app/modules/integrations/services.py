"""
External Platform Integration Domain Services:
Provider Catalogue, OAuth 2.0 + PKCE Lifecycle, Encrypted Token Vault Integration,
Account Discovery & Mapping, Webhooks, Background Sync & Audit Logging.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from fastapi import status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.database import bind_organization_context
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    BasePlatformException,
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.core.security import generate_oauth_token, generate_pkce_pair, hash_token
from app.core.ssrf import validate_external_url
from app.core.tenancy import TenantContext
from app.modules.business.models import Business, BusinessLocation
from app.modules.business.services import authorize_business_access
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.catalogue_data import INITIAL_PROVIDER_CATALOGUE
from app.modules.integrations.models import (
    AuthMechanism,
    BusinessIntegrationMapping,
    ConnectionLifecycleStatus,
    ExternalAccount,
    GrantedScope,
    HealthCheckStatus,
    IntegrationAuditLog,
    IntegrationConnection,
    IntegrationCredential,
    IntegrationProvider,
    OAuthAuthorizationSession,
    OAuthSessionStatus,
    ProviderCapability,
    ProviderCategory,
    ProviderKey,
    ProviderOAuthConfig,
    SyncCheckpoint,
    SyncJob,
    SyncJobStatus,
    WebhookEvent,
    WebhookEventStatus,
    WebhookRoutingIndex,
    WebhookSubscription,
)
from app.modules.integrations.resilience import (
    ProviderErrorCategory,
    check_and_consume_rate_limit,
    classify_provider_error,
    compute_backoff_seconds,
    record_rate_limit_outcome,
)
from app.modules.integrations.schemas import (
    AccountMapRequestDTO,
    DisconnectRequestDTO,
    OAuthAuthorizeRequestDTO,
    ReconnectRequestDTO,
    SyncTriggerRequestDTO,
    WebhookSubscriptionCreateDTO,
)
from app.modules.integrations.vault import TokenVaultService, redact_sensitive_fields
from app.modules.tenancy.models import Organization

logger = get_logger("socionai.integrations.services")

_CATEGORY_QUOTA_FEATURE_KEYS: dict[str, str] = {
    ProviderCategory.SOCIAL_MEDIA.value: "integration.social_accounts.max",
    ProviderCategory.BUSINESS_LISTING.value: "integration.business_profiles.max",
    ProviderCategory.VIDEO_AND_SOCIAL.value: "youtube.channels.max",
    ProviderCategory.ADVERTISING.value: "integration.ads_accounts.max",
    ProviderCategory.ANALYTICS.value: "integration.analytics_properties.max",
}


def _record_integration_audit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    connection_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> IntegrationAuditLog:
    entry = IntegrationAuditLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        business_id=business_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        payload=redact_sensitive_fields(payload or {}),
    )
    db.add(entry)
    return entry


def _sanitize_error_message(raw_error: Exception | str) -> str:
    text_val = str(raw_error)
    text_val = re.sub(
        r"(access_token|refresh_token|client_secret|authorization_code|code_verifier)=[^\s&]+",
        r"\1=[REDACTED]",
        text_val,
        flags=re.IGNORECASE,
    )
    return text_val[:480]


def _resolve_oauth_client_pair(oauth_cfg: ProviderOAuthConfig) -> tuple[str, str]:
    settings = get_settings()
    client_id = (
        os.environ.get(oauth_cfg.client_id_env_var)
        or getattr(settings, oauth_cfg.client_id_env_var, "")
        or ""
    ).strip()
    client_secret = (os.environ.get(oauth_cfg.client_secret_env_var) or "").strip()

    # Reuse shared Google OAuth credentials when YouTube-specific vars are omitted
    if oauth_cfg.client_id_env_var == "YOUTUBE_CLIENT_ID":
        if not client_id:
            client_id = (
                os.environ.get("GOOGLE_CLIENT_ID") or settings.GOOGLE_CLIENT_ID or ""
            ).strip()
        if not client_secret:
            client_secret = (os.environ.get("GOOGLE_CLIENT_SECRET") or "").strip()

    if settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    ):
        return (
            client_id or f"mock_{oauth_cfg.client_id_env_var.lower()}",
            client_secret or f"mock_{oauth_cfg.client_secret_env_var.lower()}",
        )

    if not client_id or not client_secret:
        raise BasePlatformException(
            message="Provider OAuth client credentials are not configured for this environment.",
            code="PROVIDER_CREDENTIALS_NOT_CONFIGURED",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return client_id, client_secret


def resolve_connection_oauth_client_pair(
    oauth_cfg: ProviderOAuthConfig,
    *,
    connection: IntegrationConnection | None = None,
    oauth_session: OAuthAuthorizationSession | None = None,
) -> tuple[str, str, str]:
    """Resolves (client_id, client_secret, credential_source), preferring tenant BYOK credentials."""
    vault = TokenVaultService()
    if connection is not None and getattr(connection, "byok_client_id", None):
        byok_id = str(connection.byok_client_id).strip()
        byok_secret = ""
        enc_secret = getattr(connection, "byok_client_secret_encrypted", None)
        if enc_secret:
            aad = f"org:{connection.organization_id}|conn:{connection.id}|byok".encode("utf-8")
            byok_secret, _ = vault.decrypt_secret(enc_secret, aad=aad)
        return byok_id, byok_secret, "BYOK"

    if oauth_session is not None and getattr(oauth_session, "byok_client_id", None):
        byok_id = str(oauth_session.byok_client_id).strip()
        byok_secret = ""
        enc_secret = getattr(oauth_session, "byok_client_secret_encrypted", None)
        if enc_secret:
            aad = (f"org:{oauth_session.organization_id}|oauth:{oauth_session.id}|byok").encode(
                "utf-8"
            )
            byok_secret, _ = vault.decrypt_secret(enc_secret, aad=aad)
        return byok_id, byok_secret, "BYOK"

    cid, csec = _resolve_oauth_client_pair(oauth_cfg)
    return cid, csec, "PLATFORM"


async def resolve_connection_oauth_client_pair_with_vault(
    db: AsyncSession,
    oauth_cfg: ProviderOAuthConfig,
    *,
    connection: IntegrationConnection | None = None,
    oauth_session: OAuthAuthorizationSession | None = None,
) -> tuple[str, str, str]:
    """Async OAuth client resolution honoring BYOK -> env vars -> PlatformServiceConnectionConfig vault."""
    try:
        return resolve_connection_oauth_client_pair(
            oauth_cfg, connection=connection, oauth_session=oauth_session
        )
    except BasePlatformException:
        from app.modules.integrations.setup_service import resolve_platform_vault_oauth_pair

        vault_pair = await resolve_platform_vault_oauth_pair(db, oauth_cfg)
        if vault_pair is not None:
            return vault_pair[0], vault_pair[1], "PLATFORM_VAULT"
        raise


def _validate_oauth_redirect_uri(redirect_uri: str, provider_key: str) -> str:
    """Enforces strict exact/prefix allow-list validation preventing open-redirect & SSRF attacks."""
    settings = get_settings()
    candidate = redirect_uri.strip()
    parsed = urlparse(candidate)

    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValidationException("Malformed OAuth redirect_uri.")

    if settings.ENVIRONMENT == "production" and parsed.scheme != "https":
        raise ValidationException("Production OAuth redirect_uri must use HTTPS.")

    allowed = [u.strip().rstrip("/") for u in settings.OAUTH_ALLOWED_REDIRECT_URIS if u.strip()]
    normalized = candidate.rstrip("/")
    is_exact = normalized in allowed
    is_provider_callback = any(normalized == f"{base}/{provider_key}" for base in allowed)
    if not (is_exact or is_provider_callback):
        raise BasePlatformException(
            message="Provided redirect_uri is not on the authorized OAuth redirect allow-list.",
            code="INVALID_REDIRECT_URI",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"provider_key": provider_key},
        )
    return candidate


async def _enforce_integration_quota(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    active_count: int,
    required_if_unconfigured: bool = False,
) -> None:
    """
    Concurrency-safe Prompt 15 entitlement check for integration connections & mappings.
    Caller must hold a FOR UPDATE lock on the Organization row.
    """
    decision = await check_entitlement(
        db=db,
        organization_id=organization_id,
        feature_key=feature_key,
        requested_units=1,
    )
    if not decision.is_allowed:
        if decision.code == "FEATURE_NOT_INCLUDED_IN_PLAN" and not required_if_unconfigured:
            return
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code,
            message=decision.message,
            feature_key=feature_key,
        )

    if (
        not decision.is_unlimited
        and decision.allowance is not None
        and active_count >= decision.allowance
    ):
        raise QuotaExhaustedException(
            message=(
                f"Active quota for '{feature_key}' reached. "
                f"Allowance: {decision.allowance}, Active: {active_count}."
            ),
            feature_key=feature_key,
            allowance=decision.allowance,
            consumed=active_count,
        )


# ── Catalogue Seeding & Query Services ────────────────────────────────────────


async def seed_default_integration_catalogue(db: AsyncSession) -> list[IntegrationProvider]:
    """Idempotently seeds all 10 verified providers, capability contracts, and OAuth endpoints."""
    settings = get_settings()
    env_name = "production" if settings.ENVIRONMENT == "production" else "sandbox"
    results: list[IntegrationProvider] = []

    for spec in INITIAL_PROVIDER_CATALOGUE:
        stmt = (
            select(IntegrationProvider)
            .options(selectinload(IntegrationProvider.capabilities))
            .where(IntegrationProvider.provider_key == spec.provider_key)
        )
        provider = (await db.execute(stmt)).scalar_one_or_none()
        supported_summary = [c.capability_key for c in spec.capabilities if c.is_supported]

        if provider is None:
            provider = IntegrationProvider(
                id=uuid.uuid4(),
                provider_key=spec.provider_key,
                name=spec.name,
                category=spec.category,
                logo_icon_ref=spec.logo_icon_ref,
                description=spec.description,
                auth_mechanism=spec.auth_mechanism,
                oauth_version=spec.oauth_version,
                required_scopes=list(spec.required_scopes),
                optional_scopes=list(spec.optional_scopes),
                supported_capabilities_summary=supported_summary,
                api_version=spec.api_version,
                rate_limit_config=dict(spec.rate_limit_config),
                webhook_supported=spec.webhook_supported,
                webhook_mode=spec.webhook_mode,
                supports_pkce=spec.supports_pkce,
                supports_refresh_token=spec.supports_refresh_token,
                uses_nonce=spec.uses_nonce,
                default_sync_interval_seconds=spec.default_sync_interval_seconds,
                sync_policy_notes=spec.sync_policy_notes,
                documentation_ref=spec.documentation_ref,
                is_active=True,
                env_config_metadata={
                    "client_id_env_var": spec.client_id_env_var,
                    "client_secret_env_var": spec.client_secret_env_var,
                    "supports_sandbox_mock": True,
                },
            )
            db.add(provider)
            await db.flush()
        else:
            provider.name = spec.name
            provider.category = spec.category
            provider.description = spec.description
            provider.required_scopes = list(spec.required_scopes)
            provider.optional_scopes = list(spec.optional_scopes)
            provider.api_version = spec.api_version
            provider.webhook_supported = spec.webhook_supported
            provider.webhook_mode = spec.webhook_mode
            provider.rate_limit_config = dict(spec.rate_limit_config)
            provider.supported_capabilities_summary = supported_summary
            provider.default_sync_interval_seconds = spec.default_sync_interval_seconds
            provider.sync_policy_notes = spec.sync_policy_notes

        # Sync capabilities idempotently
        existing_caps = {
            c.capability_key: c
            for c in (
                await db.execute(
                    select(ProviderCapability).where(ProviderCapability.provider_id == provider.id)
                )
            )
            .scalars()
            .all()
        }
        for cap_spec in spec.capabilities:
            cap_row = existing_caps.get(cap_spec.capability_key)
            if cap_row is None:
                db.add(
                    ProviderCapability(
                        id=uuid.uuid4(),
                        provider_id=provider.id,
                        capability_key=cap_spec.capability_key,
                        display_name=cap_spec.display_name,
                        access_type=cap_spec.access_type,
                        required_scopes=list(cap_spec.required_scopes),
                        api_availability=cap_spec.api_availability,
                        is_supported=cap_spec.is_supported,
                        access_restrictions=cap_spec.access_restrictions,
                        app_review_required=cap_spec.app_review_required,
                        app_review_notes=cap_spec.app_review_notes,
                        limitations=cap_spec.limitations,
                        supported_account_types=list(cap_spec.supported_account_types),
                        implementation_status=cap_spec.implementation_status,
                    )
                )
            else:
                cap_row.display_name = cap_spec.display_name
                cap_row.access_type = cap_spec.access_type
                cap_row.required_scopes = list(cap_spec.required_scopes)
                cap_row.api_availability = cap_spec.api_availability
                cap_row.is_supported = cap_spec.is_supported
                cap_row.access_restrictions = cap_spec.access_restrictions
                cap_row.app_review_required = cap_spec.app_review_required
                cap_row.app_review_notes = cap_spec.app_review_notes
                cap_row.limitations = cap_spec.limitations
                cap_row.supported_account_types = list(cap_spec.supported_account_types)
                cap_row.implementation_status = cap_spec.implementation_status

        # Sync OAuth config for active environment
        oauth_stmt = select(ProviderOAuthConfig).where(
            ProviderOAuthConfig.provider_id == provider.id,
            ProviderOAuthConfig.environment == env_name,
        )
        oauth_cfg = (await db.execute(oauth_stmt)).scalar_one_or_none()
        if oauth_cfg is None:
            db.add(
                ProviderOAuthConfig(
                    id=uuid.uuid4(),
                    provider_id=provider.id,
                    environment=env_name,
                    authorize_url=spec.authorize_url,
                    token_url=spec.token_url,
                    revoke_url=spec.revoke_url,
                    discovery_endpoint=spec.discovery_endpoint,
                    default_scopes=list(spec.required_scopes),
                    optional_scopes=list(spec.optional_scopes),
                    supports_pkce=spec.supports_pkce,
                    supports_refresh_token=spec.supports_refresh_token,
                    uses_nonce=spec.uses_nonce,
                    client_id_env_var=spec.client_id_env_var,
                    client_secret_env_var=spec.client_secret_env_var,
                    extra_authorize_params=dict(spec.extra_authorize_params),
                    is_active=True,
                )
            )
        else:
            oauth_cfg.authorize_url = spec.authorize_url
            oauth_cfg.token_url = spec.token_url
            oauth_cfg.revoke_url = spec.revoke_url
            oauth_cfg.discovery_endpoint = spec.discovery_endpoint
            oauth_cfg.default_scopes = list(spec.required_scopes)
            oauth_cfg.optional_scopes = list(spec.optional_scopes)
            oauth_cfg.supports_pkce = spec.supports_pkce
            oauth_cfg.supports_refresh_token = spec.supports_refresh_token
            oauth_cfg.uses_nonce = spec.uses_nonce
            oauth_cfg.extra_authorize_params = dict(spec.extra_authorize_params)
        results.append(provider)

    await db.commit()
    return results


async def resolve_provider(
    db: AsyncSession,
    provider_id_or_key: str,
    *,
    with_capabilities: bool = False,
) -> IntegrationProvider:
    """Resolves a provider by UUID, canonical provider_key slug, or verified alias (e.g. meta_facebook)."""
    from app.modules.integrations.catalogue_data import normalize_provider_key

    stmt = select(IntegrationProvider)
    if with_capabilities:
        stmt = stmt.options(selectinload(IntegrationProvider.capabilities))

    try:
        parsed_uuid = uuid.UUID(provider_id_or_key)
        stmt = stmt.where(IntegrationProvider.id == parsed_uuid)
    except ValueError:
        normalized_key = normalize_provider_key(provider_id_or_key)
        stmt = stmt.where(IntegrationProvider.provider_key == normalized_key)

    provider = (await db.execute(stmt)).scalar_one_or_none()
    if not provider:
        raise ResourceNotFoundException("IntegrationProvider", provider_id_or_key)
    return provider


async def _resolve_oauth_config(db: AsyncSession, provider_id: uuid.UUID) -> ProviderOAuthConfig:
    settings = get_settings()
    preferred_env = "production" if settings.ENVIRONMENT == "production" else "sandbox"
    stmt = (
        select(ProviderOAuthConfig)
        .where(
            ProviderOAuthConfig.provider_id == provider_id,
            ProviderOAuthConfig.is_active.is_(True),
        )
        .order_by(ProviderOAuthConfig.created_at.desc())
    )
    configs = list((await db.execute(stmt)).scalars().all())
    for cfg in configs:
        if cfg.environment == preferred_env:
            return cfg
    if configs:
        return configs[0]
    raise BasePlatformException(
        message="OAuth configuration is missing for this integration provider.",
        code="PROVIDER_OAUTH_CONFIG_MISSING",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


async def list_providers(
    db: AsyncSession,
    *,
    category: str | None = None,
    active_only: bool = True,
) -> list[IntegrationProvider]:
    stmt = select(IntegrationProvider)
    if active_only:
        stmt = stmt.where(IntegrationProvider.is_active.is_(True))
    if category:
        stmt = stmt.where(IntegrationProvider.category == category.upper().strip())
    stmt = stmt.order_by(IntegrationProvider.name.asc())
    return list((await db.execute(stmt)).scalars().all())


async def list_provider_capabilities(
    db: AsyncSession,
    provider_id_or_key: str,
    *,
    include_unsupported: bool = True,
) -> list[ProviderCapability]:
    provider = await resolve_provider(db, provider_id_or_key)
    stmt = select(ProviderCapability).where(ProviderCapability.provider_id == provider.id)
    if not include_unsupported:
        stmt = stmt.where(ProviderCapability.is_supported.is_(True))
    stmt = stmt.order_by(ProviderCapability.capability_key.asc())
    return list((await db.execute(stmt)).scalars().all())


# ── OAuth 2.0 + PKCE Initiation & Callback Services ───────────────────────────


async def _validate_optional_business_and_branch(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    permission: str,
) -> None:
    if location_id is not None and business_id is None:
        raise ValidationException(
            "business_id is required when scoping an integration to location_id."
        )
    if business_id is None:
        if not tenant_context.has_permission(permission):
            raise PermissionDeniedException(permission)
        return

    biz_stmt = select(Business).where(
        Business.id == business_id,
        Business.organization_id == tenant_context.organization.id,
        Business.is_deleted.is_(False),
    )
    biz = (await db.execute(biz_stmt)).scalar_one_or_none()
    if not biz:
        raise ResourceNotFoundException("Business", str(business_id))

    if location_id is not None:
        loc_stmt = select(BusinessLocation).where(
            BusinessLocation.id == location_id,
            BusinessLocation.business_id == business_id,
            BusinessLocation.organization_id == tenant_context.organization.id,
            BusinessLocation.is_deleted.is_(False),
        )
        loc = (await db.execute(loc_stmt)).scalar_one_or_none()
        if not loc:
            raise ResourceNotFoundException("BusinessLocation", str(location_id))

    await authorize_business_access(
        db=db,
        tenant_context=tenant_context,
        business_id=business_id,
        permission=permission,
        location_id=location_id,
    )


async def initiate_oauth_authorization(
    db: AsyncSession,
    *,
    provider_id_or_key: str,
    dto: OAuthAuthorizeRequestDTO,
    tenant_context: TenantContext,
    flow_type: str = "CONNECT",
    existing_connection_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Initiates single-use time-limited OAuth 2.0 (+ PKCE S256 where supported) handshake."""
    settings = get_settings()
    org_id = tenant_context.organization.id

    await _validate_optional_business_and_branch(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_CONNECT.value,
    )

    provider = await resolve_provider(db, provider_id_or_key)
    if not provider.is_active:
        raise BasePlatformException(
            message=f"Integration provider '{provider.provider_key}' is currently inactive.",
            code="PROVIDER_INACTIVE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    redirect_uri = _validate_oauth_redirect_uri(dto.redirect_uri, provider.provider_key)
    oauth_cfg = await _resolve_oauth_config(db, provider.id)

    # Lock Organization row to enforce Prompt 15 quotas safely under concurrency
    if existing_connection_id is None:
        await db.execute(select(Organization).where(Organization.id == org_id).with_for_update())
        active_conn_count = (
            await db.execute(
                select(func.count())
                .select_from(IntegrationConnection)
                .where(
                    IntegrationConnection.organization_id == org_id,
                    IntegrationConnection.is_deleted.is_(False),
                    IntegrationConnection.status != ConnectionLifecycleStatus.DISCONNECTED.value,
                )
            )
        ).scalar() or 0
        await _enforce_integration_quota(
            db,
            organization_id=org_id,
            feature_key="integration.connections.max",
            active_count=active_conn_count,
            required_if_unconfigured=True,
        )
        cat_feature = _CATEGORY_QUOTA_FEATURE_KEYS.get(provider.category)
        if cat_feature:
            cat_count = (
                await db.execute(
                    select(func.count())
                    .select_from(IntegrationConnection)
                    .join(
                        IntegrationProvider,
                        IntegrationConnection.provider_id == IntegrationProvider.id,
                    )
                    .where(
                        IntegrationConnection.organization_id == org_id,
                        IntegrationConnection.is_deleted.is_(False),
                        IntegrationConnection.status
                        != ConnectionLifecycleStatus.DISCONNECTED.value,
                        IntegrationProvider.category == provider.category,
                    )
                )
            ).scalar() or 0
            await _enforce_integration_quota(
                db,
                organization_id=org_id,
                feature_key=cat_feature,
                active_count=cat_count,
                required_if_unconfigured=False,
            )

    raw_state, state_hash = generate_oauth_token()
    raw_nonce: str | None = None
    nonce_hash: str | None = None
    if provider.uses_nonce:
        raw_nonce, nonce_hash = generate_oauth_token()

    code_verifier: str | None = None
    code_challenge: str | None = None
    enc_verifier: str | None = None
    vault = TokenVaultService()
    if provider.supports_pkce and oauth_cfg.supports_pkce:
        code_verifier, code_challenge = generate_pkce_pair()

    session_id = uuid.uuid4()
    if code_verifier is not None:
        aad = f"org:{org_id}|oauth:{session_id}".encode("utf-8")
        enc_verifier, _ = vault.encrypt_secret(code_verifier, aad=aad)

    byok_client_id = dto.byok_client_id.strip() if dto.byok_client_id else None
    byok_secret_enc: str | None = None
    if dto.byok_client_secret and not byok_client_id:
        raise ValidationException("byok_client_id is required when supplying byok_client_secret.")
    if dto.byok_client_secret:
        byok_aad = f"org:{org_id}|oauth:{session_id}|byok".encode("utf-8")
        byok_secret_enc, _ = vault.encrypt_secret(dto.byok_client_secret.strip(), aad=byok_aad)

    scopes = list(dict.fromkeys(dto.scopes or oauth_cfg.default_scopes or provider.required_scopes))
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.OAUTH_STATE_TTL_SECONDS)

    oauth_session = OAuthAuthorizationSession(
        id=session_id,
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        provider_id=provider.id,
        connection_id=existing_connection_id,
        user_id=tenant_context.user.id,
        state_hash=state_hash,
        nonce_hash=nonce_hash,
        code_verifier_encrypted=enc_verifier,
        redirect_uri=redirect_uri,
        requested_scopes=scopes,
        flow_type=flow_type,
        status=OAuthSessionStatus.PENDING.value,
        expires_at=expires_at,
        byok_client_id=byok_client_id,
        byok_client_secret_encrypted=byok_secret_enc,
    )
    db.add(oauth_session)

    client_id, _, cred_source = await resolve_connection_oauth_client_pair_with_vault(
        db, oauth_cfg, oauth_session=oauth_session
    )

    adapter = get_integration_adapter(provider.provider_key)
    auth_url = adapter.get_authorization_url(
        provider_key=provider.provider_key,
        authorize_url=oauth_cfg.authorize_url,
        client_id=client_id,
        redirect_uri=redirect_uri,
        state=raw_state,
        scopes=scopes,
        code_challenge=code_challenge,
        nonce=raw_nonce,
        extra_params=oauth_cfg.extra_authorize_params,
    )

    _record_integration_audit(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        connection_id=existing_connection_id,
        actor_user_id=tenant_context.user.id,
        action="oauth:authorization_initiated",
        resource_type="oauth_authorization_session",
        resource_id=str(session_id),
        payload={
            "provider_key": provider.provider_key,
            "flow_type": flow_type,
            "pkce_enabled": bool(code_challenge),
            "scopes": scopes,
        },
    )
    await db.commit()

    return {
        "provider_key": provider.provider_key,
        "authorization_url": auth_url,
        "state": raw_state,
        "flow_type": flow_type,
        "pkce_enabled": bool(code_challenge),
        "expires_at": expires_at,
        "redirect_uri": redirect_uri,
        "requested_scopes": scopes,
    }


async def handle_oauth_callback(
    db: AsyncSession,
    *,
    provider_id_or_key: str,
    state: str,
    code: str | None = None,
    error: str | None = None,
    error_description: str | None = None,
    redirect_uri: str | None = None,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """
    Validates single-use OAuth state, exchanges authorization code, stores AES-256-GCM encrypted
    credentials in the Token Vault, establishes the connection lifecycle, and runs initial discovery.
    """
    if not tenant_context.has_permission(Permission.INTEGRATIONS_CONNECT.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_CONNECT.value)

    provider = await resolve_provider(db, provider_id_or_key)
    state_hash = hash_token(state)

    session_stmt = (
        select(OAuthAuthorizationSession)
        .where(OAuthAuthorizationSession.state_hash == state_hash)
        .with_for_update()
    )
    oauth_session = (await db.execute(session_stmt)).scalar_one_or_none()
    if not oauth_session:
        raise BasePlatformException(
            message="Invalid OAuth authorization state.",
            code="INVALID_OAUTH_STATE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if (
        oauth_session.organization_id != tenant_context.organization.id
        or oauth_session.user_id != tenant_context.user.id
    ):
        raise BasePlatformException(
            message="OAuth state does not belong to the active authenticated tenant or user.",
            code="CROSS_TENANT_ACCESS_DENIED",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if oauth_session.provider_id != provider.id:
        raise BasePlatformException(
            message="OAuth state does not match target integration provider.",
            code="OAUTH_PROVIDER_MISMATCH",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if oauth_session.status != OAuthSessionStatus.PENDING.value:
        raise BasePlatformException(
            message="OAuth state has already been consumed or invalidated (replay rejected).",
            code="REPLAYED_OAUTH_STATE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    now = datetime.now(timezone.utc)
    if oauth_session.expires_at <= now:
        oauth_session.status = OAuthSessionStatus.EXPIRED.value
        oauth_session.consumed_at = now
        await db.commit()
        raise BasePlatformException(
            message="OAuth authorization session has expired. Please restart authorization.",
            code="EXPIRED_OAUTH_STATE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if redirect_uri and redirect_uri.rstrip("/") != oauth_session.redirect_uri.rstrip("/"):
        raise BasePlatformException(
            message="Callback redirect_uri does not match initiated OAuth redirect_uri.",
            code="INVALID_REDIRECT_URI",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Consume state immediately so even cancellation or failed exchange cannot replay it
    oauth_session.consumed_at = now

    if error:
        is_cancel = error.lower() in ("access_denied", "user_cancelled", "cancelled")
        oauth_session.status = (
            OAuthSessionStatus.CANCELLED.value if is_cancel else OAuthSessionStatus.FAILED.value
        )
        oauth_session.sanitized_error = _sanitize_error_message(
            f"{error}: {error_description or 'Authorization declined'}"
        )
        _record_integration_audit(
            db,
            organization_id=tenant_context.organization.id,
            business_id=oauth_session.business_id,
            actor_user_id=tenant_context.user.id,
            action="oauth:authorization_cancelled" if is_cancel else "oauth:authorization_failed",
            resource_type="oauth_authorization_session",
            resource_id=str(oauth_session.id),
            payload={"provider_key": provider.provider_key, "error": error},
        )
        await db.commit()
        raise BasePlatformException(
            message=(
                "User cancelled external platform authorization."
                if is_cancel
                else f"Upstream OAuth authorization failed: {error}"
            ),
            code="OAUTH_AUTHORIZATION_CANCELLED" if is_cancel else "OAUTH_AUTHORIZATION_FAILED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not code:
        oauth_session.status = OAuthSessionStatus.FAILED.value
        oauth_session.sanitized_error = "Missing authorization code in callback."
        await db.commit()
        raise BasePlatformException(
            message="Missing authorization code in OAuth callback.",
            code="MISSING_AUTHORIZATION_CODE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    oauth_session.status = OAuthSessionStatus.CONSUMED.value
    vault = TokenVaultService()
    code_verifier: str | None = None
    if oauth_session.code_verifier_encrypted:
        aad = f"org:{tenant_context.organization.id}|oauth:{oauth_session.id}".encode("utf-8")
        code_verifier, _ = vault.decrypt_secret(oauth_session.code_verifier_encrypted, aad=aad)

    oauth_cfg = await _resolve_oauth_config(db, provider.id)
    client_id, client_secret, cred_source = await resolve_connection_oauth_client_pair_with_vault(
        db, oauth_cfg, oauth_session=oauth_session
    )
    adapter = get_integration_adapter(provider.provider_key)

    try:
        token_bundle = await adapter.exchange_authorization_code(
            provider_key=provider.provider_key,
            token_url=oauth_cfg.token_url,
            code=code,
            redirect_uri=oauth_session.redirect_uri,
            client_id=client_id,
            client_secret=client_secret,
            code_verifier=code_verifier,
            scopes=list(oauth_session.requested_scopes),
        )
    except Exception as exc:
        oauth_session.status = OAuthSessionStatus.FAILED.value
        oauth_session.sanitized_error = _sanitize_error_message(exc)
        _record_integration_audit(
            db,
            organization_id=tenant_context.organization.id,
            business_id=oauth_session.business_id,
            actor_user_id=tenant_context.user.id,
            action="oauth:token_exchange_failed",
            resource_type="oauth_authorization_session",
            resource_id=str(oauth_session.id),
            payload={"provider_key": provider.provider_key, "reason": type(exc).__name__},
        )
        await db.commit()
        raise BasePlatformException(
            message="Failed to exchange authorization code with external platform.",
            code="OAUTH_TOKEN_EXCHANGE_FAILED",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    org_id = tenant_context.organization.id
    conn: IntegrationConnection | None = None
    if oauth_session.connection_id:
        conn = (
            await db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.id == oauth_session.connection_id,
                    IntegrationConnection.organization_id == org_id,
                    IntegrationConnection.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()

    conn_byok_secret_enc: str | None = None
    if oauth_session.byok_client_id and oauth_session.byok_client_secret_encrypted:
        oauth_aad = f"org:{org_id}|oauth:{oauth_session.id}|byok".encode("utf-8")
        plain_byok_secret, _ = vault.decrypt_secret(
            oauth_session.byok_client_secret_encrypted, aad=oauth_aad
        )
    else:
        plain_byok_secret = None

    if conn is None:
        # Lock org & enforce active connection limit concurrency-safely before creating row
        await db.execute(select(Organization).where(Organization.id == org_id).with_for_update())
        active_conn_count = (
            await db.execute(
                select(func.count())
                .select_from(IntegrationConnection)
                .where(
                    IntegrationConnection.organization_id == org_id,
                    IntegrationConnection.is_deleted.is_(False),
                    IntegrationConnection.status != ConnectionLifecycleStatus.DISCONNECTED.value,
                )
            )
        ).scalar() or 0
        await _enforce_integration_quota(
            db,
            organization_id=org_id,
            feature_key="integration.connections.max",
            active_count=active_conn_count,
            required_if_unconfigured=True,
        )

        next_sync = (
            now + timedelta(seconds=provider.default_sync_interval_seconds)
            if provider.default_sync_interval_seconds
            else None
        )
        conn_id = uuid.uuid4()
        if plain_byok_secret is not None:
            conn_aad = f"org:{org_id}|conn:{conn_id}|byok".encode("utf-8")
            conn_byok_secret_enc, _ = vault.encrypt_secret(plain_byok_secret, aad=conn_aad)

        conn = IntegrationConnection(
            id=conn_id,
            organization_id=org_id,
            business_id=oauth_session.business_id,
            location_id=oauth_session.location_id,
            provider_id=provider.id,
            connected_by_user_id=tenant_context.user.id,
            display_label=f"{provider.name} Connection",
            status=ConnectionLifecycleStatus.CONNECTED.value,
            health_status=HealthCheckStatus.HEALTHY.value,
            sync_interval_seconds=provider.default_sync_interval_seconds,
            next_sync_at=next_sync,
            credential_source=cred_source,
            byok_client_id=oauth_session.byok_client_id,
            byok_client_secret_encrypted=conn_byok_secret_enc,
            metadata_json={"oauth_flow": oauth_session.flow_type, "credential_source": cred_source},
        )
        db.add(conn)
        await db.flush()
    else:
        conn.status = ConnectionLifecycleStatus.CONNECTED.value
        conn.health_status = HealthCheckStatus.HEALTHY.value
        conn.reauthorization_required_at = None
        conn.disconnected_at = None
        conn.sanitized_last_error = None
        conn.connected_by_user_id = tenant_context.user.id
        if oauth_session.byok_client_id:
            conn.credential_source = "BYOK"
            conn.byok_client_id = oauth_session.byok_client_id
            if plain_byok_secret is not None:
                conn_aad = f"org:{org_id}|conn:{conn.id}|byok".encode("utf-8")
                conn.byok_client_secret_encrypted, _ = vault.encrypt_secret(
                    plain_byok_secret, aad=conn_aad
                )
        await db.flush()

    await vault.store_credentials(
        db,
        organization_id=org_id,
        connection=conn,
        access_token=token_bundle.access_token,
        refresh_token=token_bundle.refresh_token,
        id_token=token_bundle.id_token,
        token_type=token_bundle.token_type,
        expires_in_seconds=token_bundle.expires_in_seconds,
        refresh_expires_in_seconds=token_bundle.refresh_expires_in_seconds,
        actor_user_id=tenant_context.user.id,
    )

    if isinstance(token_bundle.raw_metadata, dict) and isinstance(
        token_bundle.raw_metadata.get("google_account"), dict
    ):
        existing_meta = dict(conn.metadata_json or {})
        existing_meta["google_account"] = redact_sensitive_fields(
            token_bundle.raw_metadata["google_account"]
        )
        conn.metadata_json = existing_meta

    granted = list(dict.fromkeys(token_bundle.granted_scopes or oauth_session.requested_scopes))
    existing_scope_names = {
        gs.scope_name
        for gs in (
            await db.execute(select(GrantedScope).where(GrantedScope.connection_id == conn.id))
        )
        .scalars()
        .all()
    }
    for scope_name in granted:
        if scope_name not in existing_scope_names:
            db.add(
                GrantedScope(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    connection_id=conn.id,
                    scope_name=scope_name,
                    granted_at=now,
                )
            )

    missing_required = [s for s in provider.required_scopes if s not in set(granted)]
    discovered = await _upsert_discovered_accounts(
        db,
        connection=conn,
        provider=provider,
        access_token=token_bundle.access_token,
        scopes=granted,
    )

    _record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="oauth:callback_completed",
        resource_type="integration_connection",
        resource_id=str(conn.id),
        payload={
            "provider_key": provider.provider_key,
            "granted_scopes": granted,
            "missing_required_scopes": missing_required,
            "discovered_accounts_count": len(discovered),
        },
    )
    await db.commit()

    refreshed_conn = await get_connection(db, conn.id, tenant_context)
    return {
        "status": "connected",
        "connection": refreshed_conn,
        "provider_key": provider.provider_key,
        "granted_scopes": granted,
        "missing_recommended_scopes": missing_required,
        "discovered_accounts_count": len(discovered),
        "message": f"Connected {provider.name} successfully.",
    }


# ── Connection Lifecycle & Health Monitoring ──────────────────────────────────


async def _authorize_connection_access(
    db: AsyncSession,
    connection: IntegrationConnection,
    tenant_context: TenantContext,
    permission: str,
) -> None:
    if connection.organization_id != tenant_context.organization.id:
        raise ResourceNotFoundException("IntegrationConnection", str(connection.id))

    if connection.business_id is not None:
        await authorize_business_access(
            db=db,
            tenant_context=tenant_context,
            business_id=connection.business_id,
            permission=permission,
            location_id=connection.location_id,
        )
    elif not tenant_context.has_permission(permission):
        raise PermissionDeniedException(permission)


async def list_connections(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
    provider_key: str | None = None,
    status_filter: str | None = None,
) -> list[IntegrationConnection]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)

    if business_id is not None:
        await _validate_optional_business_and_branch(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            location_id=None,
            permission=Permission.INTEGRATIONS_VIEW.value,
        )

    stmt = (
        select(IntegrationConnection)
        .options(
            selectinload(IntegrationConnection.provider),
            selectinload(IntegrationConnection.granted_scopes),
        )
        .where(
            IntegrationConnection.organization_id == tenant_context.organization.id,
            IntegrationConnection.is_deleted.is_(False),
        )
    )
    if business_id is not None:
        stmt = stmt.where(IntegrationConnection.business_id == business_id)
    if provider_key:
        provider = await resolve_provider(db, provider_key)
        stmt = stmt.where(IntegrationConnection.provider_id == provider.id)
    if status_filter:
        stmt = stmt.where(IntegrationConnection.status == status_filter.upper().strip())

    stmt = stmt.order_by(IntegrationConnection.created_at.desc())
    conns = list((await db.execute(stmt)).scalars().all())
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        conns = [
            c
            for c in conns
            if c.business_id is not None and tenant_context.allows_business(c.business_id)
        ]
    return conns


async def get_connection(
    db: AsyncSession,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
    *,
    permission: str = Permission.INTEGRATIONS_VIEW.value,
) -> IntegrationConnection:
    stmt = (
        select(IntegrationConnection)
        .options(
            selectinload(IntegrationConnection.provider),
            selectinload(IntegrationConnection.granted_scopes),
        )
        .where(
            IntegrationConnection.id == connection_id,
            IntegrationConnection.organization_id == tenant_context.organization.id,
            IntegrationConnection.is_deleted.is_(False),
        )
    )
    conn = (await db.execute(stmt)).scalar_one_or_none()
    if not conn:
        raise ResourceNotFoundException("IntegrationConnection", str(connection_id))

    await _authorize_connection_access(db, conn, tenant_context, permission)
    return conn


async def reconnect_connection(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    dto: ReconnectRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_CONNECT.value
    )
    provider = await resolve_provider(db, str(conn.provider_id))
    oauth_cfg = await _resolve_oauth_config(db, provider.id)

    if not dto.force_oauth_reconsent and provider.supports_refresh_token:
        cred_stmt = select(IntegrationCredential).where(
            IntegrationCredential.connection_id == conn.id,
            IntegrationCredential.organization_id == tenant_context.organization.id,
        )
        cred = (await db.execute(cred_stmt)).scalar_one_or_none()
        if cred and cred.encrypted_refresh_token and cred.revoked_at is None:
            client_id, client_secret, _ = await resolve_connection_oauth_client_pair_with_vault(
                db, oauth_cfg, connection=conn
            )
            vault = TokenVaultService()
            await vault.refresh_credentials(
                db,
                organization_id=tenant_context.organization.id,
                connection=conn,
                provider=provider,
                token_url=oauth_cfg.token_url,
                client_id=client_id,
                client_secret=client_secret,
                actor_user_id=tenant_context.user.id,
            )
            await db.commit()
            return {
                "mode": "token_refreshed",
                "connection": await get_connection(db, conn.id, tenant_context),
            }

    if not dto.redirect_uri:
        raise ValidationException(
            "redirect_uri is required to initiate OAuth reauthorization flow."
        )

    auth_req = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        business_id=conn.business_id,
        location_id=conn.location_id,
        scopes=dto.scopes,
        display_label=conn.display_label,
    )
    oauth_init = await initiate_oauth_authorization(
        db,
        provider_id_or_key=provider.provider_key,
        dto=auth_req,
        tenant_context=tenant_context,
        flow_type="RECONNECT",
        existing_connection_id=conn.id,
    )
    return {"mode": "oauth_reauthorize", "oauth": oauth_init}


async def disconnect_connection(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    dto: DisconnectRequestDTO,
    tenant_context: TenantContext,
) -> IntegrationConnection:
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_MANAGE.value
    )
    provider = await resolve_provider(db, str(conn.provider_id))
    oauth_cfg = await _resolve_oauth_config(db, provider.id)
    now = datetime.now(timezone.utc)

    if dto.revoke_upstream_token:
        client_id, client_secret, _ = await resolve_connection_oauth_client_pair_with_vault(
            db, oauth_cfg, connection=conn
        )
        vault = TokenVaultService()
        await vault.revoke_credentials(
            db,
            organization_id=tenant_context.organization.id,
            connection=conn,
            provider=provider,
            revoke_url=oauth_cfg.revoke_url,
            client_id=client_id,
            client_secret=client_secret,
            actor_user_id=tenant_context.user.id,
        )

    conn.status = ConnectionLifecycleStatus.DISCONNECTED.value
    conn.health_status = HealthCheckStatus.UNKNOWN.value
    conn.disconnected_at = now
    conn.next_sync_at = None

    # Deactivate mappings and webhook subscriptions without deleting historical audit trail
    maps = (
        (
            await db.execute(
                select(BusinessIntegrationMapping).where(
                    BusinessIntegrationMapping.connection_id == conn.id,
                    BusinessIntegrationMapping.is_active.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    for m in maps:
        m.is_active = False
        m.unmapped_at = now

    subs = (
        (
            await db.execute(
                select(WebhookSubscription).where(
                    WebhookSubscription.connection_id == conn.id,
                    WebhookSubscription.status == "ACTIVE",
                )
            )
        )
        .scalars()
        .all()
    )
    for s in subs:
        s.status = "INACTIVE"

    _record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="connection:disconnected",
        resource_type="integration_connection",
        resource_id=str(conn.id),
        payload={"provider_key": provider.provider_key, "reason": dto.reason},
    )
    await db.commit()
    return await get_connection(db, conn.id, tenant_context)


async def get_connection_status(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    conn = await get_connection(db, connection_id, tenant_context)
    provider = await resolve_provider(db, str(conn.provider_id))
    cred = (
        await db.execute(
            select(IntegrationCredential).where(
                IntegrationCredential.connection_id == conn.id,
                IntegrationCredential.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    has_active_token = bool(cred and cred.revoked_at is None and cred.encrypted_access_token)
    is_not_expired = conn.token_expires_at is None or conn.token_expires_at > now
    return {
        "connection_id": conn.id,
        "provider_key": provider.provider_key,
        "status": conn.status,
        "health_status": conn.health_status,
        "token_valid": has_active_token
        and is_not_expired
        and conn.status == ConnectionLifecycleStatus.CONNECTED.value,
        "has_refresh_token": bool(
            cred and cred.encrypted_refresh_token and cred.revoked_at is None
        ),
        "token_expires_at": conn.token_expires_at,
        "reauthorization_required": conn.status
        in (
            ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value,
            ConnectionLifecycleStatus.EXPIRED.value,
        ),
        "last_health_check_at": conn.last_health_check_at,
        "last_sync_attempt_at": conn.last_sync_attempt_at,
        "last_sync_success_at": conn.last_sync_success_at,
        "next_sync_at": conn.next_sync_at,
        "sanitized_last_error": conn.sanitized_last_error,
    }


async def run_connection_health_check(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """
    Validates token validity & remote connectivity.
    If access token is expired and refresh is supported, refreshes automatically.
    Failures mark status UNHEALTHY / REAUTHORIZATION_REQUIRED and NEVER auto-delete the connection.
    """
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_VIEW.value
    )
    provider = await resolve_provider(db, str(conn.provider_id))
    vault = TokenVaultService()
    auto_refreshed = False
    now = datetime.now(timezone.utc)

    try:
        bundle = await vault.retrieve_credentials(
            db, organization_id=tenant_context.organization.id, connection_id=conn.id
        )
    except BasePlatformException as exc:
        conn.health_status = HealthCheckStatus.UNHEALTHY.value
        conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        conn.reauthorization_required_at = now
        conn.last_health_check_at = now
        conn.sanitized_last_error = exc.message
        await db.commit()
        return {
            "connection_id": conn.id,
            "healthy": False,
            "status": conn.status,
            "token_valid": False,
            "auto_refreshed": False,
            "sanitized_message": exc.message,
            "checked_at": now,
            "details": {"provider_key": provider.provider_key},
        }

    # Auto-refresh if expired and refresh token exists
    if (
        bundle.token_expires_at is not None
        and bundle.token_expires_at <= now
        and provider.supports_refresh_token
        and bundle.refresh_token
    ):
        oauth_cfg = await _resolve_oauth_config(db, provider.id)
        client_id, client_secret, _ = await resolve_connection_oauth_client_pair_with_vault(
            db, oauth_cfg, connection=conn
        )
        try:
            await vault.refresh_credentials(
                db,
                organization_id=tenant_context.organization.id,
                connection=conn,
                provider=provider,
                token_url=oauth_cfg.token_url,
                client_id=client_id,
                client_secret=client_secret,
                actor_user_id=tenant_context.user.id,
            )
            bundle = await vault.retrieve_credentials(
                db, organization_id=tenant_context.organization.id, connection_id=conn.id
            )
            auto_refreshed = True
        except BasePlatformException:
            await db.commit()
            return {
                "connection_id": conn.id,
                "healthy": False,
                "status": conn.status,
                "token_valid": False,
                "auto_refreshed": False,
                "sanitized_message": conn.sanitized_last_error or "Refresh failed.",
                "checked_at": now,
                "details": {"provider_key": provider.provider_key},
            }

    adapter = get_integration_adapter(provider.provider_key)
    health_res = await adapter.validate_connection(
        provider_key=provider.provider_key,
        access_token=bundle.access_token,
        token_expires_at=bundle.token_expires_at,
    )

    conn.last_health_check_at = health_res.checked_at
    conn.last_health_check_details = health_res.details
    if health_res.healthy:
        conn.health_status = HealthCheckStatus.HEALTHY.value
        conn.status = ConnectionLifecycleStatus.CONNECTED.value
        conn.sanitized_last_error = None
    else:
        conn.health_status = HealthCheckStatus.UNHEALTHY.value
        conn.status = health_res.status
        conn.sanitized_last_error = health_res.sanitized_message

    _record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="connection:health_checked",
        resource_type="integration_connection",
        resource_id=str(conn.id),
        payload={
            "healthy": health_res.healthy,
            "status": conn.status,
            "auto_refreshed": auto_refreshed,
        },
    )
    await db.commit()

    return {
        "connection_id": conn.id,
        "healthy": health_res.healthy,
        "status": conn.status,
        "token_valid": health_res.token_valid,
        "auto_refreshed": auto_refreshed,
        "sanitized_message": health_res.sanitized_message,
        "checked_at": health_res.checked_at,
        "details": health_res.details,
    }


# ── Account Discovery & Business/Branch Mapping ───────────────────────────────


async def _upsert_discovered_accounts(
    db: AsyncSession,
    *,
    connection: IntegrationConnection,
    provider: IntegrationProvider,
    access_token: str,
    scopes: list[str],
) -> list[ExternalAccount]:
    adapter = get_integration_adapter(provider.provider_key)
    discovered = await adapter.discover_accounts(
        provider_key=provider.provider_key,
        access_token=access_token,
        scopes=scopes,
    )
    now = datetime.now(timezone.utc)
    existing_map = {
        ea.provider_account_id: ea
        for ea in (
            await db.execute(
                select(ExternalAccount).where(ExternalAccount.connection_id == connection.id)
            )
        )
        .scalars()
        .all()
    }

    rows: list[ExternalAccount] = []
    for item in discovered:
        row = existing_map.get(item.provider_account_id)
        if row is None:
            row = ExternalAccount(
                id=uuid.uuid4(),
                organization_id=connection.organization_id,
                connection_id=connection.id,
                provider_id=provider.id,
                provider_account_id=item.provider_account_id,
                provider_user_id=item.provider_user_id,
                account_name=item.account_name,
                display_name=item.display_name,
                account_type=item.account_type,
                profile_image_url=item.profile_image_url,
                granted_scopes=list(item.granted_scopes),
                available_capabilities=list(item.available_capabilities),
                provider_metadata=dict(item.provider_metadata),
                connection_status="ACTIVE",
                last_discovered_at=now,
            )
            db.add(row)
        else:
            row.account_name = item.account_name
            row.display_name = item.display_name
            row.account_type = item.account_type
            row.profile_image_url = item.profile_image_url
            row.granted_scopes = list(item.granted_scopes)
            row.available_capabilities = list(item.available_capabilities)
            row.provider_metadata = dict(item.provider_metadata)
            row.last_discovered_at = now
        rows.append(row)

        # Register non-secret webhook route lookup for discovered external account ID
        route_stmt = select(WebhookRoutingIndex).where(
            WebhookRoutingIndex.provider_key == provider.provider_key,
            WebhookRoutingIndex.route_key == item.provider_account_id,
        )
        route_row = (await db.execute(route_stmt)).scalar_one_or_none()
        if route_row is None:
            db.add(
                WebhookRoutingIndex(
                    id=uuid.uuid4(),
                    provider_key=provider.provider_key,
                    route_key=item.provider_account_id,
                    organization_id=connection.organization_id,
                    connection_id=connection.id,
                )
            )

    await db.flush()
    return rows


async def list_connection_accounts(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
) -> list[ExternalAccount]:
    await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_VIEW.value
    )
    stmt = (
        select(ExternalAccount)
        .where(
            ExternalAccount.connection_id == connection_id,
            ExternalAccount.organization_id == tenant_context.organization.id,
        )
        .order_by(ExternalAccount.display_name.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def discover_connection_accounts(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
) -> list[ExternalAccount]:
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_CONNECT.value
    )
    if conn.status != ConnectionLifecycleStatus.CONNECTED.value:
        raise BasePlatformException(
            message=f"Cannot discover accounts while connection status is '{conn.status}'.",
            code="CONNECTION_NOT_CONNECTED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    provider = await resolve_provider(db, str(conn.provider_id))
    vault = TokenVaultService()
    bundle = await vault.retrieve_credentials(
        db, organization_id=tenant_context.organization.id, connection_id=conn.id
    )
    scopes = [s.scope_name for s in conn.granted_scopes]
    rows = await _upsert_discovered_accounts(
        db,
        connection=conn,
        provider=provider,
        access_token=bundle.access_token,
        scopes=scopes,
    )
    _record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="accounts:discovered",
        resource_type="external_account",
        payload={"provider_key": provider.provider_key, "count": len(rows)},
    )
    await db.commit()
    return rows


async def map_external_account(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    account_id: uuid.UUID,
    dto: AccountMapRequestDTO,
    tenant_context: TenantContext,
) -> BusinessIntegrationMapping:
    org_id = tenant_context.organization.id
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_MANAGE.value
    )

    acct_stmt = select(ExternalAccount).where(
        ExternalAccount.id == account_id,
        ExternalAccount.connection_id == conn.id,
        ExternalAccount.organization_id == org_id,
    )
    acct = (await db.execute(acct_stmt)).scalar_one_or_none()
    if not acct:
        raise ResourceNotFoundException("ExternalAccount", str(account_id))

    # Validate business + branch ownership & RBAC + agency bounds
    await _validate_optional_business_and_branch(
        db,
        tenant_context=tenant_context,
        business_id=dto.business_id,
        location_id=dto.location_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
    )

    provider = await resolve_provider(db, str(conn.provider_id))

    # Concurrency-safe Prompt 15 mapping entitlement check when configured on plan
    cat_feature = _CATEGORY_QUOTA_FEATURE_KEYS.get(provider.category)
    if cat_feature:
        await db.execute(select(Organization).where(Organization.id == org_id).with_for_update())
        mapped_cat_count = (
            await db.execute(
                select(func.count())
                .select_from(BusinessIntegrationMapping)
                .join(
                    IntegrationConnection,
                    BusinessIntegrationMapping.connection_id == IntegrationConnection.id,
                )
                .join(
                    IntegrationProvider,
                    IntegrationConnection.provider_id == IntegrationProvider.id,
                )
                .where(
                    BusinessIntegrationMapping.organization_id == org_id,
                    BusinessIntegrationMapping.is_active.is_(True),
                    IntegrationProvider.category == provider.category,
                )
            )
        ).scalar() or 0
        await _enforce_integration_quota(
            db,
            organization_id=org_id,
            feature_key=cat_feature,
            active_count=mapped_cat_count,
            required_if_unconfigured=False,
        )

    # Duplicate mapping prevention
    dup_stmt = select(BusinessIntegrationMapping).where(
        BusinessIntegrationMapping.external_account_id == acct.id,
        BusinessIntegrationMapping.business_id == dto.business_id,
        BusinessIntegrationMapping.is_active.is_(True),
    )
    if dto.location_id is None:
        dup_stmt = dup_stmt.where(BusinessIntegrationMapping.location_id.is_(None))
    else:
        dup_stmt = dup_stmt.where(BusinessIntegrationMapping.location_id == dto.location_id)

    if (await db.execute(dup_stmt)).scalar_one_or_none():
        raise ConflictException(
            "This external account is already actively mapped to the specified business/branch."
        )

    mapping = BusinessIntegrationMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        external_account_id=acct.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        mapped_by_user_id=tenant_context.user.id,
        is_active=True,
    )
    db.add(mapping)
    _record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        business_id=dto.business_id,
        actor_user_id=tenant_context.user.id,
        action="account:mapped",
        resource_type="business_integration_mapping",
        resource_id=str(mapping.id),
        payload={
            "external_account_id": str(acct.id),
            "business_id": str(dto.business_id),
            "location_id": str(dto.location_id) if dto.location_id else None,
        },
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


async def unmap_external_account(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    account_id: uuid.UUID,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
) -> int:
    org_id = tenant_context.organization.id
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_MANAGE.value
    )

    stmt = select(BusinessIntegrationMapping).where(
        BusinessIntegrationMapping.connection_id == conn.id,
        BusinessIntegrationMapping.external_account_id == account_id,
        BusinessIntegrationMapping.organization_id == org_id,
        BusinessIntegrationMapping.is_active.is_(True),
    )
    if business_id is not None:
        stmt = stmt.where(BusinessIntegrationMapping.business_id == business_id)
    if location_id is not None:
        stmt = stmt.where(BusinessIntegrationMapping.location_id == location_id)

    mappings = list((await db.execute(stmt)).scalars().all())
    if not mappings:
        raise ResourceNotFoundException("BusinessIntegrationMapping", str(account_id))

    now = datetime.now(timezone.utc)
    for m in mappings:
        await _validate_optional_business_and_branch(
            db,
            tenant_context=tenant_context,
            business_id=m.business_id,
            location_id=m.location_id,
            permission=Permission.INTEGRATIONS_MANAGE.value,
        )
        m.is_active = False
        m.unmapped_at = now
        _record_integration_audit(
            db,
            organization_id=org_id,
            connection_id=conn.id,
            business_id=m.business_id,
            actor_user_id=tenant_context.user.id,
            action="account:unmapped",
            resource_type="business_integration_mapping",
            resource_id=str(m.id),
            payload={"external_account_id": str(account_id)},
        )

    await db.commit()
    return len(mappings)


# ── Webhooks: Subscriptions, Verification, Replay Protection & Deduplication ──


async def create_webhook_subscription(
    db: AsyncSession,
    *,
    provider_id_or_key: str,
    dto: WebhookSubscriptionCreateDTO,
    tenant_context: TenantContext,
) -> WebhookSubscription:
    if not tenant_context.has_permission(Permission.WEBHOOKS_MANAGE.value):
        raise PermissionDeniedException(Permission.WEBHOOKS_MANAGE.value)

    provider = await resolve_provider(db, provider_id_or_key)
    if not provider.webhook_supported:
        raise ValidationException(
            f"Provider '{provider.provider_key}' does not support push webhooks ({provider.webhook_mode})."
        )

    conn = await get_connection(
        db, dto.connection_id, tenant_context, permission=Permission.WEBHOOKS_MANAGE.value
    )
    validated_url = await validate_external_url(dto.webhook_url, require_https=True)

    vault = TokenVaultService()
    sub_id = uuid.uuid4()
    aad = f"org:{tenant_context.organization.id}|conn:{conn.id}".encode("utf-8")
    enc_secret, _ = vault.encrypt_secret(dto.signing_secret, aad=aad)

    sub = WebhookSubscription(
        id=sub_id,
        organization_id=tenant_context.organization.id,
        provider_id=provider.id,
        connection_id=conn.id,
        external_subscription_id=dto.external_subscription_id or f"sub_{sub_id.hex[:16]}",
        webhook_url=validated_url,
        signing_secret_encrypted=enc_secret,
        subscribed_events=list(dto.subscribed_events),
        status="ACTIVE",
    )
    db.add(sub)
    db.add(
        WebhookRoutingIndex(
            id=uuid.uuid4(),
            provider_key=provider.provider_key,
            route_key=sub.external_subscription_id,
            organization_id=tenant_context.organization.id,
            connection_id=conn.id,
        )
    )
    _record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="webhook:subscription_created",
        resource_type="webhook_subscription",
        resource_id=str(sub_id),
        payload={"provider_key": provider.provider_key, "events": dto.subscribed_events},
    )
    await db.commit()
    await db.refresh(sub)
    return sub


async def verify_webhook_challenge(
    db: AsyncSession,
    *,
    provider_id_or_key: str,
    hub_mode: str | None,
    hub_verify_token: str | None,
    hub_challenge: str | None,
    hub_topic: str | None = None,
) -> str:
    provider = await resolve_provider(db, provider_id_or_key)
    settings = get_settings()

    if provider.provider_key == ProviderKey.YOUTUBE.value:
        if hub_mode not in ("subscribe", "unsubscribe") or not hub_challenge or not hub_topic:
            raise BasePlatformException(
                message="YouTube WebSub verification requires hub.mode, hub.topic, and hub.challenge.",
                code="INVALID_WEBHOOK_CHALLENGE",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        from urllib.parse import parse_qs, urlparse

        parsed_topic = urlparse(hub_topic)
        qs = parse_qs(parsed_topic.query)
        channel_id = (qs.get("channel_id") or [""])[0].strip()
        if not channel_id:
            raise BasePlatformException(
                message="Invalid YouTube WebSub topic URL (missing channel_id).",
                code="INVALID_WEBHOOK_CHALLENGE",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        route = (
            await db.execute(
                select(WebhookRoutingIndex).where(
                    WebhookRoutingIndex.provider_key == ProviderKey.YOUTUBE.value,
                    WebhookRoutingIndex.route_key == channel_id,
                )
            )
        ).scalar_one_or_none()
        if route is None and not settings.ENABLE_SANDBOX_MODE:
            raise BasePlatformException(
                message="Unrecognized YouTube WebSub channel subscription topic.",
                code="INVALID_WEBHOOK_CHALLENGE",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        logger.info(f"Verified YouTube WebSub challenge for channel_id={channel_id}")
        return hub_challenge

    if provider.provider_key == ProviderKey.WHATSAPP_BUSINESS.value:
        expected_token = (
            os.environ.get("WHATSAPP_WEBHOOK_VERIFY_TOKEN")
            or os.environ.get("META_WEBHOOK_VERIFY_TOKEN")
            or ("mock_whatsapp_verify_token" if settings.ENABLE_SANDBOX_MODE else "")
        )
    else:
        expected_token = os.environ.get("META_WEBHOOK_VERIFY_TOKEN") or (
            "mock_meta_verify_token" if settings.ENABLE_SANDBOX_MODE else ""
        )
    if (
        hub_mode != "subscribe"
        or not hub_challenge
        or not expected_token
        or not hmac.compare_digest(hub_verify_token or "", expected_token)
    ):
        raise BasePlatformException(
            message="Webhook verification handshake failed.",
            code="INVALID_WEBHOOK_CHALLENGE",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    logger.info(f"Verified webhook challenge for provider={provider.provider_key}")
    return hub_challenge


async def _is_redis_webhook_duplicate(provider_key: str, event_id: str) -> bool:
    if not event_id:
        return False
    redis_key = f"socionai:int:wh:dedup:{provider_key}:{event_id}"
    try:
        redis_client = get_redis_client()
        created = await redis_client.set(redis_key, "1", ex=86400, nx=True)
        return created is None or created is False
    except Exception:
        return False


async def ingest_provider_webhook(
    db: AsyncSession,
    *,
    provider_id_or_key: str,
    payload_bytes: bytes,
    headers: dict[str, str],
    dispatch_async: bool = True,
) -> dict[str, Any]:
    """
    Validates cryptographic signature BEFORE trusting payload, enforces 5-minute replay guard,
    deduplicates event IDs in Redis & DB, resolves tenant RLS context via WebhookRoutingIndex,
    and queues asynchronous worker processing.
    """
    settings = get_settings()
    provider = await resolve_provider(db, provider_id_or_key)
    if not provider.webhook_supported:
        raise ValidationException(
            f"Provider '{provider.provider_key}' does not accept inbound webhooks."
        )

    # Peek routing key safely from raw JSON or YouTube WebSub Atom XML solely to resolve
    # route_key -> org/secret; never persist or trust any field prior to signature check.
    route_candidate: str | None = headers.get("x-webhook-subscription-id")
    if (
        not route_candidate
        and provider.provider_key == ProviderKey.YOUTUBE.value
        and payload_bytes.lstrip().startswith(b"<")
    ):
        try:
            raw_xml = payload_bytes.decode("utf-8", errors="ignore")
            m_chan = re.search(r"<yt:channelId>\s*([^<\s]+)\s*</yt:channelId>", raw_xml)
            if m_chan:
                route_candidate = m_chan.group(1).strip()
        except Exception:
            pass
    try:
        unverified_json = json.loads(payload_bytes.decode("utf-8"))
        if not route_candidate and isinstance(unverified_json, dict):
            route_candidate = (
                unverified_json.get("subscription_id")
                or unverified_json.get("account_id")
                or unverified_json.get("subscription")
            )
            if not route_candidate and isinstance(unverified_json.get("for_user_id"), str | int):
                route_candidate = str(unverified_json["for_user_id"])
            if not route_candidate and isinstance(unverified_json.get("entry"), list):
                entries = unverified_json["entry"]
                if entries and isinstance(entries[0], dict):
                    if entries[0].get("id"):
                        route_candidate = str(entries[0]["id"])
                    elif isinstance(entries[0].get("changes"), list):
                        chg = entries[0]["changes"][0] if entries[0]["changes"] else {}
                        val = chg.get("value") if isinstance(chg, dict) else {}
                        meta = val.get("metadata") if isinstance(val, dict) else {}
                        if isinstance(meta, dict) and meta.get("phone_number_id"):
                            route_candidate = str(meta["phone_number_id"])
            if not route_candidate and isinstance(unverified_json.get("organizationUrn"), str):
                route_candidate = unverified_json["organizationUrn"]
            if not route_candidate and isinstance(unverified_json.get("notifications"), list):
                notifs = unverified_json["notifications"]
                if notifs and isinstance(notifs[0], dict) and notifs[0].get("organizationalEntity"):
                    route_candidate = str(notifs[0]["organizationalEntity"])
            if not route_candidate and isinstance(unverified_json.get("message"), dict):
                raw_data = unverified_json["message"].get("data")
                if isinstance(raw_data, str) and raw_data:
                    import base64

                    decoded_peek = json.loads(base64.b64decode(raw_data).decode("utf-8"))
                    if isinstance(decoded_peek, dict):
                        route_candidate = decoded_peek.get("account")
    except Exception:
        unverified_json = None

    routing: WebhookRoutingIndex | None = None
    signing_secret = os.environ.get(f"{provider.provider_key.upper()}_WEBHOOK_SECRET") or ""
    if not signing_secret:
        if settings.ENABLE_SANDBOX_MODE:
            signing_secret = "mock_webhook_signing_secret"
        elif provider.provider_key in (
            ProviderKey.FACEBOOK.value,
            ProviderKey.INSTAGRAM.value,
        ):
            signing_secret = os.environ.get("META_APP_SECRET") or ""
        elif provider.provider_key == ProviderKey.WHATSAPP_BUSINESS.value:
            signing_secret = (
                os.environ.get("WHATSAPP_APP_SECRET")
                or os.environ.get("META_APP_SECRET")
                or ("mock_webhook_signing_secret" if settings.ENABLE_SANDBOX_MODE else "")
            )
        elif provider.provider_key == ProviderKey.LINKEDIN.value:
            signing_secret = os.environ.get("LINKEDIN_CLIENT_SECRET") or ""
        elif provider.provider_key == ProviderKey.X.value:
            signing_secret = (
                os.environ.get("X_API_SECRET")
                or os.environ.get("X_CLIENT_SECRET")
                or ("mock_x_client_secret" if settings.ENABLE_SANDBOX_MODE else "")
            )
    if route_candidate:
        routing = (
            await db.execute(
                select(WebhookRoutingIndex).where(
                    WebhookRoutingIndex.provider_key == provider.provider_key,
                    WebhookRoutingIndex.route_key == str(route_candidate),
                )
            )
        ).scalar_one_or_none()
        if routing is not None:
            await db.execute(
                text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                {"org_id": str(routing.organization_id)},
            )
            sub_stmt = (
                select(WebhookSubscription)
                .where(
                    WebhookSubscription.connection_id == routing.connection_id,
                    WebhookSubscription.organization_id == routing.organization_id,
                    WebhookSubscription.status == "ACTIVE",
                )
                .order_by(WebhookSubscription.created_at.desc())
                .limit(1)
            )
            sub_row = (await db.execute(sub_stmt)).scalar_one_or_none()
            if sub_row and sub_row.signing_secret_encrypted:
                aad = f"org:{routing.organization_id}|conn:{routing.connection_id}".encode("utf-8")
                signing_secret, _ = TokenVaultService().decrypt_secret(
                    sub_row.signing_secret_encrypted, aad=aad
                )
            elif provider.auth_mechanism == AuthMechanism.OAUTH2_BYOK_OPTIONAL.value:
                conn_row = (
                    await db.execute(
                        select(IntegrationConnection).where(
                            IntegrationConnection.id == routing.connection_id,
                            IntegrationConnection.organization_id == routing.organization_id,
                            IntegrationConnection.is_deleted.is_(False),
                        )
                    )
                ).scalar_one_or_none()
                if conn_row and getattr(conn_row, "byok_client_secret_encrypted", None):
                    byok_aad = (
                        f"org:{routing.organization_id}|conn:{routing.connection_id}|byok"
                    ).encode("utf-8")
                    signing_secret, _ = TokenVaultService().decrypt_secret(
                        conn_row.byok_client_secret_encrypted, aad=byok_aad
                    )

    if not signing_secret:
        if routing is not None:
            await db.execute(text("SELECT set_config('app.current_organization_id', '', true);"))
        raise BasePlatformException(
            message="Webhook signing verification key is not configured.",
            code="WEBHOOK_SECRET_MISSING",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    adapter = get_integration_adapter(provider.provider_key)
    verification = adapter.verify_webhook(
        provider_key=provider.provider_key,
        payload_bytes=payload_bytes,
        headers=headers,
        signing_secret=signing_secret,
    )
    if not verification.is_valid:
        if routing is not None:
            await db.execute(text("SELECT set_config('app.current_organization_id', '', true);"))
        raise BasePlatformException(
            message=verification.sanitized_reason or "Invalid webhook cryptographic signature.",
            code="INVALID_WEBHOOK_SIGNATURE",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    now = datetime.now(timezone.utc)
    if verification.event_timestamp is None:
        if routing is not None:
            await db.execute(text("SELECT set_config('app.current_organization_id', '', true);"))
        raise BasePlatformException(
            message="Webhook payload or header must include a valid timestamp.",
            code="WEBHOOK_TIMESTAMP_REQUIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    age_seconds = (now - verification.event_timestamp).total_seconds()
    if age_seconds > settings.WEBHOOK_REPLAY_WINDOW_SECONDS or age_seconds < -60:
        if routing is not None:
            await db.execute(text("SELECT set_config('app.current_organization_id', '', true);"))
        raise BasePlatformException(
            message="Webhook timestamp expired or outside acceptable freshness window.",
            code="WEBHOOK_TIMESTAMP_EXPIRED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not verification.event_id:
        if routing is not None:
            await db.execute(text("SELECT set_config('app.current_organization_id', '', true);"))
        raise ValidationException("Verified webhook missing external event identifier.")

    if routing is None:
        raise ResourceNotFoundException("WebhookRoutingTarget", str(verification.route_key or ""))

    await bind_organization_context(db, routing.organization_id)

    if await _is_redis_webhook_duplicate(provider.provider_key, verification.event_id):
        return {
            "status": "duplicate_ignored",
            "provider_key": provider.provider_key,
            "event_id": verification.event_id,
            "processing_status": WebhookEventStatus.DUPLICATE.value,
            "webhook_event_record_id": None,
        }

    existing_event = (
        await db.execute(
            select(WebhookEvent).where(
                WebhookEvent.provider_id == provider.id,
                WebhookEvent.external_event_id == verification.event_id,
            )
        )
    ).scalar_one_or_none()
    if existing_event is not None:
        return {
            "status": "duplicate_ignored",
            "provider_key": provider.provider_key,
            "event_id": verification.event_id,
            "processing_status": WebhookEventStatus.DUPLICATE.value,
            "webhook_event_record_id": existing_event.id,
        }

    wh_event = WebhookEvent(
        id=uuid.uuid4(),
        organization_id=routing.organization_id,
        provider_id=provider.id,
        connection_id=routing.connection_id,
        external_event_id=verification.event_id,
        event_type=verification.event_type,
        signature_valid=True,
        received_at=now,
        event_timestamp=verification.event_timestamp,
        processing_status=WebhookEventStatus.QUEUED.value,
        retry_count=0,
        payload_json=redact_sensitive_fields(verification.payload),
    )
    db.add(wh_event)
    _record_integration_audit(
        db,
        organization_id=routing.organization_id,
        connection_id=routing.connection_id,
        action="webhook:received",
        resource_type="webhook_event",
        resource_id=str(wh_event.id),
        payload={"provider_key": provider.provider_key, "event_type": verification.event_type},
    )
    await db.commit()
    await db.refresh(wh_event)

    if dispatch_async:
        try:
            from app.modules.integrations.tasks import process_webhook_event_task

            process_webhook_event_task.apply_async(
                args=[str(routing.organization_id), str(wh_event.id)],
                queue="sync",
            )
        except Exception as exc:
            logger.warning(f"Async webhook dispatch deferred: {type(exc).__name__}")

    return {
        "status": "accepted",
        "provider_key": provider.provider_key,
        "event_id": verification.event_id,
        "processing_status": wh_event.processing_status,
        "webhook_event_record_id": wh_event.id,
    }


async def process_webhook_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    webhook_event_id: uuid.UUID,
    simulate_failure: bool = False,
) -> WebhookEvent:
    event = (
        await db.execute(
            select(WebhookEvent).where(
                WebhookEvent.id == webhook_event_id,
                WebhookEvent.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if not event:
        raise ResourceNotFoundException("WebhookEvent", str(webhook_event_id))
    if event.processing_status == WebhookEventStatus.PROCESSED.value:
        return event

    event.processing_status = WebhookEventStatus.PROCESSING.value
    try:
        if simulate_failure:
            raise RuntimeError("Simulated downstream handler exception")
        if event.connection_id:
            conn = (
                await db.execute(
                    select(IntegrationConnection).where(
                        IntegrationConnection.id == event.connection_id,
                        IntegrationConnection.organization_id == organization_id,
                    )
                )
            ).scalar_one_or_none()
            if conn and conn.status == ConnectionLifecycleStatus.CONNECTED.value:
                conn.last_sync_success_at = datetime.now(timezone.utc)
        provider_row = (
            await db.execute(
                select(IntegrationProvider).where(IntegrationProvider.id == event.provider_id)
            )
        ).scalar_one_or_none()
        if (
            provider_row is not None
            and provider_row.provider_key == ProviderKey.GOOGLE_BUSINESS_PROFILE.value
        ):
            from app.modules.integrations.gbp.service import handle_gbp_webhook_event

            await handle_gbp_webhook_event(
                db,
                organization_id=organization_id,
                connection_id=event.connection_id,
                event_type=event.event_type,
                payload=event.payload_json or {},
            )
        elif provider_row is not None and provider_row.provider_key in (
            ProviderKey.FACEBOOK.value,
            ProviderKey.INSTAGRAM.value,
        ):
            from app.modules.integrations.meta.service import handle_meta_webhook_event

            await handle_meta_webhook_event(
                db,
                organization_id=organization_id,
                connection_id=event.connection_id,
                event_type=event.event_type,
                payload=event.payload_json or {},
            )
        elif (
            provider_row is not None
            and provider_row.provider_key == ProviderKey.WHATSAPP_BUSINESS.value
        ):
            from app.modules.integrations.whatsapp.service import handle_whatsapp_webhook_event

            await handle_whatsapp_webhook_event(
                db,
                organization_id=organization_id,
                connection_id=event.connection_id,
                event_type=event.event_type,
                payload=event.payload_json or {},
            )
        elif provider_row is not None and provider_row.provider_key == ProviderKey.YOUTUBE.value:
            from app.modules.integrations.youtube.service import handle_youtube_websub_event

            await handle_youtube_websub_event(
                db,
                organization_id=organization_id,
                connection_id=event.connection_id,
                event_type=event.event_type,
                payload=event.payload_json or {},
            )
        event.processing_status = WebhookEventStatus.PROCESSED.value
        event.processed_at = datetime.now(timezone.utc)
        event.sanitized_error = None
    except Exception as exc:
        event.retry_count += 1
        event.sanitized_error = _sanitize_error_message(exc)
        if event.retry_count >= 3:
            event.processing_status = WebhookEventStatus.DEAD_LETTER.value
        else:
            event.processing_status = WebhookEventStatus.FAILED.value

    await db.flush()
    return event


async def list_webhook_events(
    db: AsyncSession,
    *,
    provider_id_or_key: str,
    tenant_context: TenantContext,
    limit: int = 50,
) -> list[WebhookEvent]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    provider = await resolve_provider(db, provider_id_or_key)
    stmt = (
        select(WebhookEvent)
        .where(
            WebhookEvent.organization_id == tenant_context.organization.id,
            WebhookEvent.provider_id == provider.id,
        )
        .order_by(WebhookEvent.received_at.desc())
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())


# ── Synchronization Orchestration ─────────────────────────────────────────────


async def trigger_connection_sync(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    dto: SyncTriggerRequestDTO,
    tenant_context: TenantContext,
) -> SyncJob:
    conn = await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_SYNC.value
    )
    if conn.status != ConnectionLifecycleStatus.CONNECTED.value:
        raise BasePlatformException(
            message=f"Connection must be CONNECTED to sync (current status: {conn.status}).",
            code="CONNECTION_NOT_SYNCABLE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    provider = await resolve_provider(db, str(conn.provider_id))
    rate_state = await check_and_consume_rate_limit(
        db,
        organization_id=tenant_context.organization.id,
        provider_id=provider.id,
        provider_key=provider.provider_key,
        connection_id=conn.id,
    )

    # Prevent duplicate active sync jobs on same connection + mode
    dup_stmt = select(SyncJob).where(
        SyncJob.connection_id == conn.id,
        SyncJob.organization_id == tenant_context.organization.id,
        SyncJob.status.in_([SyncJobStatus.PENDING.value, SyncJobStatus.RUNNING.value]),
    )
    if (await db.execute(dup_stmt)).scalar_one_or_none():
        raise ConflictException(
            "A synchronization job is already pending or running for this connection."
        )

    job = SyncJob(
        id=uuid.uuid4(),
        organization_id=tenant_context.organization.id,
        connection_id=conn.id,
        provider_id=provider.id,
        sync_mode=dto.sync_mode,
        status=SyncJobStatus.PENDING.value,
        triggered_by_user_id=tenant_context.user.id,
        metadata_json={"resource_type": dto.resource_type},
    )
    db.add(job)
    _record_integration_audit(
        db,
        organization_id=tenant_context.organization.id,
        connection_id=conn.id,
        business_id=conn.business_id,
        actor_user_id=tenant_context.user.id,
        action="sync:triggered",
        resource_type="sync_job",
        resource_id=str(job.id),
        payload={"sync_mode": dto.sync_mode, "resource_type": dto.resource_type},
    )
    await db.commit()
    await db.refresh(job)

    if dto.execute_inline:
        job = await execute_sync_job(
            db,
            organization_id=tenant_context.organization.id,
            sync_job_id=job.id,
            resource_type=dto.resource_type,
            rate_state=rate_state,
        )
        await db.commit()
        await db.refresh(job)
    else:
        try:
            from app.modules.integrations.tasks import run_integration_sync_task

            async_res = run_integration_sync_task.apply_async(
                args=[str(tenant_context.organization.id), str(job.id), dto.resource_type],
                queue="sync",
            )
            job.celery_task_id = str(async_res.id)
            await db.commit()
            await db.refresh(job)
        except Exception as exc:
            logger.warning(
                f"Celery sync dispatch unavailable in current context: {type(exc).__name__}"
            )

    return job


async def execute_sync_job(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    sync_job_id: uuid.UUID,
    resource_type: str = "default",
    rate_state: Any | None = None,
) -> SyncJob:
    """Executes paginated sync with checkpoints, Retry-After handling, and permanent error guards."""
    job = (
        await db.execute(
            select(SyncJob).where(
                SyncJob.id == sync_job_id,
                SyncJob.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if not job:
        raise ResourceNotFoundException("SyncJob", str(sync_job_id))
    if job.status == SyncJobStatus.SUCCEEDED.value:
        return job

    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == job.connection_id,
                IntegrationConnection.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    provider = (
        await db.execute(
            select(IntegrationProvider).where(IntegrationProvider.id == job.provider_id)
        )
    ).scalar_one()

    now = datetime.now(timezone.utc)
    if not conn or conn.is_deleted or conn.status != ConnectionLifecycleStatus.CONNECTED.value:
        job.status = SyncJobStatus.CANCELLED.value
        job.sanitized_error = "Connection is disconnected or inactive."
        job.completed_at = now
        await db.flush()
        return job

    job.status = SyncJobStatus.RUNNING.value
    job.started_at = now
    job.attempt_count += 1
    conn.last_sync_attempt_at = now

    if rate_state is None:
        rate_state = await check_and_consume_rate_limit(
            db,
            organization_id=organization_id,
            provider_id=provider.id,
            provider_key=provider.provider_key,
            connection_id=conn.id,
        )

    vault = TokenVaultService()
    try:
        bundle = await vault.retrieve_credentials(
            db, organization_id=organization_id, connection_id=conn.id
        )
    except BasePlatformException as exc:
        conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        conn.reauthorization_required_at = now
        conn.sanitized_last_error = exc.message
        job.status = SyncJobStatus.FAILED.value
        job.sanitized_error = exc.message
        job.completed_at = now
        await db.flush()
        return job

    # Checkpoint lookup
    cp = (
        await db.execute(
            select(SyncCheckpoint).where(
                SyncCheckpoint.connection_id == conn.id,
                SyncCheckpoint.resource_type == resource_type,
            )
        )
    ).scalar_one_or_none()
    if cp is None:
        cp = SyncCheckpoint(
            id=uuid.uuid4(),
            organization_id=organization_id,
            connection_id=conn.id,
            resource_type=resource_type,
        )
        db.add(cp)
        await db.flush()

    adapter = get_integration_adapter(provider.provider_key)
    cursor = cp.cursor_token
    total_items = 0

    try:
        for _ in range(10):  # Bounded page loop per sync execution
            page = await adapter.fetch_sync_page(
                provider_key=provider.provider_key,
                access_token=bundle.access_token,
                resource_type=resource_type,
                cursor=cursor,
            )
            if page.retry_after_seconds is not None and page.retry_after_seconds > 0:
                await record_rate_limit_outcome(
                    db,
                    rate_state,
                    success=False,
                    remaining_requests=page.rate_limit_remaining,
                    limit_requests=page.rate_limit_limit,
                    retry_after_seconds=page.retry_after_seconds,
                )
                delay = compute_backoff_seconds(
                    job.attempt_count, retry_after_seconds=page.retry_after_seconds
                )
                job.status = (
                    SyncJobStatus.RETRY_SCHEDULED.value
                    if job.attempt_count < job.max_attempts
                    else SyncJobStatus.FAILED.value
                )
                job.next_retry_at = now + timedelta(seconds=delay)
                job.sanitized_error = (
                    f"Provider rate limit reached; retry scheduled after {delay}s."
                )
                conn.sanitized_last_error = job.sanitized_error
                await db.flush()
                return job

            total_items += page.items_processed
            cursor = page.next_cursor
            cp.cursor_token = cursor
            cp.last_synced_at = datetime.now(timezone.utc)
            await record_rate_limit_outcome(
                db,
                rate_state,
                success=True,
                remaining_requests=page.rate_limit_remaining,
                limit_requests=page.rate_limit_limit,
                reset_at=page.reset_at,
            )
            if not page.has_more:
                break
    except Exception as exc:
        err_cat, should_retry = classify_provider_error(message=str(exc))
        await record_rate_limit_outcome(db, rate_state, success=False)
        job.sanitized_error = _sanitize_error_message(exc)
        conn.sanitized_last_error = job.sanitized_error

        if not should_retry or err_cat in (
            ProviderErrorCategory.PERMANENT_AUTH,
            ProviderErrorCategory.PERMANENT_PERMISSION,
        ):
            conn.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            conn.reauthorization_required_at = now
            job.status = SyncJobStatus.FAILED.value
            job.completed_at = now
        elif job.attempt_count < job.max_attempts:
            delay = compute_backoff_seconds(job.attempt_count)
            job.status = SyncJobStatus.RETRY_SCHEDULED.value
            job.next_retry_at = now + timedelta(seconds=delay)
        else:
            job.status = SyncJobStatus.FAILED.value
            job.completed_at = now
        await db.flush()
        return job

    completed = datetime.now(timezone.utc)
    job.items_processed = total_items
    job.status = SyncJobStatus.SUCCEEDED.value
    job.completed_at = completed
    job.sanitized_error = None

    interval = conn.sync_interval_seconds or provider.default_sync_interval_seconds
    conn.last_sync_success_at = completed
    conn.next_sync_at = completed + timedelta(seconds=interval) if interval else None
    conn.sanitized_last_error = None
    await db.flush()
    return job


async def list_sync_history(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
    limit: int = 50,
) -> list[SyncJob]:
    await get_connection(
        db, connection_id, tenant_context, permission=Permission.INTEGRATIONS_VIEW.value
    )
    stmt = (
        select(SyncJob)
        .where(
            SyncJob.connection_id == connection_id,
            SyncJob.organization_id == tenant_context.organization.id,
        )
        .order_by(SyncJob.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())


async def rotate_org_vault_keys(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    force: bool = False,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    vault = TokenVaultService()
    rotated = await vault.rotate_encryption_key(
        db,
        organization_id=tenant_context.organization.id,
        actor_user_id=tenant_context.user.id,
        force=force,
    )
    rotated += await vault.rotate_meta_page_tokens(
        db,
        organization_id=tenant_context.organization.id,
        force=force,
    )
    await db.commit()
    return {
        "organization_id": tenant_context.organization.id,
        "active_key_version": vault._kms.active_key_version,
        "rotated_credentials_count": rotated,
    }


async def list_integration_audit_logs(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    connection_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[IntegrationAuditLog]:
    if not (
        tenant_context.has_permission(Permission.AUDIT_READ.value)
        or tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value)
    ):
        raise PermissionDeniedException(Permission.AUDIT_READ.value)

    stmt = select(IntegrationAuditLog).where(
        IntegrationAuditLog.organization_id == tenant_context.organization.id
    )
    if connection_id is not None:
        stmt = stmt.where(IntegrationAuditLog.connection_id == connection_id)
    stmt = stmt.order_by(IntegrationAuditLog.created_at.desc()).limit(limit).offset(offset)
    return list((await db.execute(stmt)).scalars().all())


async def list_unified_content_calendar(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    platform: str | None = None,
    status_filter: str | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """
    Aggregates scheduled, drafted, approved, and published content across all connected social
    platforms (GBP, Meta, LinkedIn, X, YouTube, and Pinterest) under strict tenant & agency isolation.
    """
    if not tenant_context.has_permission(Permission.POSTS_VIEW.value):
        raise PermissionDeniedException(Permission.POSTS_VIEW.value)

    org_id = tenant_context.organization.id
    if business_id is not None:
        await _validate_optional_business_and_branch(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            location_id=None,
            permission=Permission.POSTS_VIEW.value,
        )

    from app.modules.integrations.gbp.models import (
        GoogleBusinessLocationMapping,
        GoogleBusinessPost,
    )
    from app.modules.integrations.linkedin.models import LinkedInPost
    from app.modules.integrations.meta.models import MetaSocialPost
    from app.modules.integrations.pinterest.models import PinterestPin
    from app.modules.integrations.x.models import XPost
    from app.modules.integrations.youtube.models import YouTubeVideo

    items: list[dict[str, Any]] = []
    platform_norm = platform.lower().strip() if platform else None
    status_norm = status_filter.upper().strip() if status_filter else None

    def _matches(
        item_platform: str,
        item_biz_id: uuid.UUID | None,
        item_status: str,
        ref_dt: datetime | None,
    ) -> bool:
        if platform_norm and item_platform != platform_norm:
            return False
        if business_id is not None and item_biz_id != business_id:
            return False
        if (
            tenant_context.is_agency_delegate
            and tenant_context.restricted_business_ids
            and (item_biz_id is None or not tenant_context.allows_business(item_biz_id))
        ):
            return False
        if status_norm and item_status.upper() != status_norm:
            return False
        if start_at is not None and ref_dt is not None and ref_dt < start_at:
            return False
        if end_at is not None and ref_dt is not None and ref_dt > end_at:
            return False
        return True

    # 1. Google Business Profile Posts
    gbp_rows = (
        await db.execute(
            select(GoogleBusinessPost, GoogleBusinessLocationMapping)
            .outerjoin(
                GoogleBusinessLocationMapping,
                (
                    GoogleBusinessLocationMapping.gbp_location_id
                    == GoogleBusinessPost.gbp_location_id
                )
                & (GoogleBusinessLocationMapping.is_active.is_(True)),
            )
            .where(GoogleBusinessPost.organization_id == org_id)
            .order_by(GoogleBusinessPost.created_at.desc())
            .limit(limit)
        )
    ).all()
    for gbp_post, gbp_map in gbp_rows:
        biz_id = gbp_map.business_id if gbp_map else None
        loc_id = gbp_map.location_id if gbp_map else None
        ref_dt = gbp_post.scheduled_for or gbp_post.published_at or gbp_post.created_at
        if _matches("google_business_profile", biz_id, gbp_post.status, ref_dt):
            items.append(
                {
                    "id": gbp_post.id,
                    "platform": "Google Business Profile",
                    "provider_key": "google_business_profile",
                    "business_id": biz_id,
                    "location_id": loc_id,
                    "target_label": gbp_post.topic_type,
                    "title": (gbp_post.summary or "GBP Local Post")[:120],
                    "summary": gbp_post.summary,
                    "post_type": gbp_post.topic_type,
                    "status": gbp_post.status,
                    "scheduled_at": gbp_post.scheduled_for,
                    "published_at": gbp_post.published_at,
                    "created_at": gbp_post.created_at,
                    "external_id": gbp_post.remote_post_id,
                    "permalink": gbp_post.search_url,
                    "privacy_status": None,
                }
            )

    # 2. Meta Social Posts
    meta_rows = (
        (
            await db.execute(
                select(MetaSocialPost)
                .where(MetaSocialPost.organization_id == org_id)
                .order_by(MetaSocialPost.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    for m_post in meta_rows:
        ref_dt = m_post.scheduled_for or m_post.published_at or m_post.created_at
        if _matches("meta", m_post.business_id, m_post.workflow_status, ref_dt):
            items.append(
                {
                    "id": m_post.id,
                    "platform": "Meta ("
                    + ", ".join(m_post.targeting_platforms_json or ["Social"])
                    + ")",
                    "provider_key": "meta",
                    "business_id": m_post.business_id,
                    "location_id": m_post.location_id,
                    "target_label": ", ".join(m_post.targeting_platforms_json or []),
                    "title": (m_post.title or m_post.caption or "Meta Post")[:120],
                    "summary": m_post.caption,
                    "post_type": m_post.campaign_label or "SOCIAL",
                    "status": m_post.workflow_status,
                    "scheduled_at": m_post.scheduled_for,
                    "published_at": m_post.published_at,
                    "created_at": m_post.created_at,
                    "external_id": None,
                    "permalink": None,
                    "privacy_status": None,
                }
            )

    # 3. LinkedIn Posts
    li_rows = (
        (
            await db.execute(
                select(LinkedInPost)
                .where(LinkedInPost.organization_id == org_id)
                .order_by(LinkedInPost.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    for li_post in li_rows:
        ref_dt = li_post.scheduled_for or li_post.published_at or li_post.created_at
        if _matches("linkedin", li_post.business_id, li_post.workflow_status, ref_dt):
            items.append(
                {
                    "id": li_post.id,
                    "platform": "LinkedIn",
                    "provider_key": "linkedin",
                    "business_id": li_post.business_id,
                    "location_id": li_post.location_id,
                    "target_label": li_post.target_type,
                    "title": (li_post.article_title or li_post.commentary or "LinkedIn Post")[:120],
                    "summary": li_post.commentary,
                    "post_type": li_post.content_format,
                    "status": li_post.workflow_status,
                    "scheduled_at": li_post.scheduled_for,
                    "published_at": li_post.published_at,
                    "created_at": li_post.created_at,
                    "external_id": li_post.external_post_urn,
                    "permalink": li_post.permalink,
                    "privacy_status": li_post.visibility,
                }
            )

    # 4. X (Twitter) Posts
    x_rows = (
        (
            await db.execute(
                select(XPost)
                .where(XPost.organization_id == org_id, XPost.is_deleted.is_(False))
                .order_by(XPost.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    for xp in x_rows:
        ref_dt = xp.scheduled_at or xp.published_at or xp.created_at
        if _matches("x", xp.business_id, xp.status, ref_dt):
            items.append(
                {
                    "id": xp.id,
                    "platform": "X (Twitter)",
                    "provider_key": "x",
                    "business_id": xp.business_id,
                    "location_id": xp.location_id,
                    "target_label": xp.post_type,
                    "title": (xp.text or f"X {xp.post_type}")[:120],
                    "summary": xp.text,
                    "post_type": xp.post_type,
                    "status": xp.status,
                    "scheduled_at": xp.scheduled_at,
                    "published_at": xp.published_at,
                    "created_at": xp.created_at,
                    "external_id": xp.external_tweet_id,
                    "permalink": (
                        f"https://x.com/i/web/status/{xp.external_tweet_id}"
                        if xp.external_tweet_id
                        else None
                    ),
                    "privacy_status": None,
                }
            )

    # 5. YouTube Videos & Shorts
    yt_rows = (
        (
            await db.execute(
                select(YouTubeVideo)
                .where(YouTubeVideo.organization_id == org_id, YouTubeVideo.is_deleted.is_(False))
                .order_by(YouTubeVideo.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    for ytv in yt_rows:
        ref_dt = ytv.scheduled_at or ytv.published_at or ytv.created_at
        if _matches("youtube", ytv.business_id, ytv.lifecycle_status, ref_dt):
            items.append(
                {
                    "id": ytv.id,
                    "platform": "YouTube",
                    "provider_key": "youtube",
                    "business_id": ytv.business_id,
                    "location_id": ytv.location_id,
                    "target_label": "Short (auto-classified)"
                    if ytv.is_short_candidate
                    else "Video",
                    "title": ytv.title[:120],
                    "summary": ytv.description,
                    "post_type": "SHORT_VIDEO" if ytv.is_short_candidate else "VIDEO",
                    "status": ytv.lifecycle_status,
                    "scheduled_at": ytv.scheduled_at,
                    "published_at": ytv.published_at,
                    "created_at": ytv.created_at,
                    "external_id": ytv.youtube_video_id,
                    "permalink": ytv.watch_url,
                    "privacy_status": ytv.privacy_status,
                }
            )

    # 6. Pinterest Pins
    pin_rows = (
        (
            await db.execute(
                select(PinterestPin)
                .where(PinterestPin.organization_id == org_id, PinterestPin.is_deleted.is_(False))
                .order_by(PinterestPin.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    for pin in pin_rows:
        ref_dt = pin.scheduled_at or pin.published_at or pin.created_at
        if _matches("pinterest", pin.business_id, pin.lifecycle_status, ref_dt):
            items.append(
                {
                    "id": pin.id,
                    "platform": "Pinterest",
                    "provider_key": "pinterest",
                    "business_id": pin.business_id,
                    "location_id": pin.location_id,
                    "target_label": pin.media_source_type,
                    "title": (pin.title or "Pinterest Pin")[:120],
                    "summary": pin.description or pin.alt_text,
                    "post_type": "VIDEO"
                    if pin.media_source_type == "video_id"
                    else ("CAROUSEL" if pin.media_source_type == "multiple_image_urls" else "PIN"),
                    "status": pin.lifecycle_status,
                    "scheduled_at": pin.scheduled_at,
                    "published_at": pin.published_at,
                    "created_at": pin.created_at,
                    "external_id": pin.pinterest_pin_id,
                    "permalink": pin.pin_url,
                    "privacy_status": "TRIAL_CREATOR_ONLY" if pin.is_trial_restricted else "PUBLIC",
                }
            )

    # 7. Google Ads Campaigns (linked paid advertising schedule & approval state)
    from app.modules.integrations.google_ads.models import GoogleAdsCampaign

    gads_rows = (
        (
            await db.execute(
                select(GoogleAdsCampaign)
                .where(
                    GoogleAdsCampaign.organization_id == org_id,
                    GoogleAdsCampaign.is_deleted.is_(False),
                )
                .order_by(GoogleAdsCampaign.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    for gcamp in gads_rows:
        if _matches("google_ads", gcamp.business_id, gcamp.campaign_status, gcamp.created_at):
            items.append(
                {
                    "id": gcamp.id,
                    "platform": "Google Ads",
                    "provider_key": "google_ads",
                    "business_id": gcamp.business_id,
                    "location_id": gcamp.location_id,
                    "target_label": gcamp.advertising_channel_type,
                    "title": gcamp.name[:120],
                    "summary": f"{gcamp.bidding_strategy_type} ({gcamp.currency_code})",
                    "post_type": gcamp.advertising_channel_type,
                    "status": gcamp.campaign_status,
                    "scheduled_at": gcamp.approved_at,
                    "published_at": gcamp.spend_confirmed_at,
                    "created_at": gcamp.created_at,
                    "external_id": gcamp.external_campaign_id,
                    "permalink": None,
                    "privacy_status": gcamp.approval_state,
                }
            )

    items.sort(
        key=lambda item: (
            item["scheduled_at"]
            or item["published_at"]
            or item["created_at"]
            or datetime.min.replace(tzinfo=timezone.utc)
        ),
        reverse=True,
    )
    return items[:limit]


async def get_connections_overview(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """
    Consolidated cross-provider Social Account & Integration Center view for an organization.
    Reuses existing IntegrationProvider, IntegrationConnection, ExternalAccount & BusinessIntegrationMapping
    tables without duplicating credentials or OAuth stores.
    """
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    await seed_default_integration_catalogue(db)
    org_id = tenant_context.organization.id
    if business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=business_id,
            permission=Permission.INTEGRATIONS_VIEW.value,
        )

    providers = list(
        (
            await db.execute(
                select(IntegrationProvider)
                .options(selectinload(IntegrationProvider.capabilities))
                .where(IntegrationProvider.is_active.is_(True))
                .order_by(IntegrationProvider.category.asc(), IntegrationProvider.name.asc())
            )
        )
        .scalars()
        .all()
    )

    conn_stmt = (
        select(IntegrationConnection)
        .options(selectinload(IntegrationConnection.external_accounts))
        .where(
            IntegrationConnection.organization_id == org_id,
            IntegrationConnection.is_deleted.is_(False),
        )
        .order_by(IntegrationConnection.created_at.desc())
    )
    if business_id is not None:
        conn_stmt = conn_stmt.where(
            (IntegrationConnection.business_id == business_id)
            | (IntegrationConnection.business_id.is_(None))
        )
    connections = list((await db.execute(conn_stmt)).scalars().all())
    conn_ids = [c.id for c in connections]

    mappings_by_account: dict[uuid.UUID, list[dict[str, Any]]] = {}
    if conn_ids:
        map_rows = (
            await db.execute(
                select(BusinessIntegrationMapping, Business.name, BusinessLocation.name)
                .join(Business, Business.id == BusinessIntegrationMapping.business_id)
                .outerjoin(
                    BusinessLocation,
                    BusinessLocation.id == BusinessIntegrationMapping.location_id,
                )
                .where(
                    BusinessIntegrationMapping.organization_id == org_id,
                    BusinessIntegrationMapping.connection_id.in_(conn_ids),
                    BusinessIntegrationMapping.is_active.is_(True),
                )
            )
        ).all()
        for mp, biz_name, loc_name in map_rows:
            mappings_by_account.setdefault(mp.external_account_id, []).append(
                {
                    "mapping_id": str(mp.id),
                    "business_id": str(mp.business_id),
                    "business_name": biz_name,
                    "location_id": str(mp.location_id) if mp.location_id else None,
                    "location_name": loc_name,
                }
            )

    conns_by_provider_id: dict[uuid.UUID, list[IntegrationConnection]] = {}
    for c in connections:
        conns_by_provider_id.setdefault(c.provider_id, []).append(c)

    now = datetime.now(timezone.utc)
    expiring_threshold = now + timedelta(days=7)
    total_connected = 0
    healthy_count = 0
    expiring_soon_count = 0
    error_count = 0
    provider_cards: list[dict[str, Any]] = []

    for p in providers:
        p_conns = conns_by_provider_id.get(p.id, [])
        serialized_conns: list[dict[str, Any]] = []
        for c in p_conns:
            is_connected = c.status == ConnectionLifecycleStatus.CONNECTED.value
            if is_connected:
                total_connected += 1
            if c.health_status == HealthCheckStatus.HEALTHY.value and is_connected:
                healthy_count += 1
            if c.status in (
                ConnectionLifecycleStatus.ERROR.value,
                ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value,
                ConnectionLifecycleStatus.EXPIRED.value,
            ):
                error_count += 1
            if (
                c.token_expires_at is not None
                and c.token_expires_at <= expiring_threshold
                and is_connected
            ):
                expiring_soon_count += 1

            accounts_payload = [
                {
                    "id": str(a.id),
                    "provider_account_id": a.provider_account_id,
                    "display_name": a.display_name,
                    "account_name": a.account_name,
                    "account_type": a.account_type,
                    "connection_status": a.connection_status,
                    "granted_scopes": list(a.granted_scopes or []),
                    "available_capabilities": list(a.available_capabilities or []),
                    "mappings": mappings_by_account.get(a.id, []),
                }
                for a in (c.external_accounts or [])
            ]
            serialized_conns.append(
                {
                    "id": str(c.id),
                    "business_id": str(c.business_id) if c.business_id else None,
                    "location_id": str(c.location_id) if c.location_id else None,
                    "display_label": c.display_label or p.name,
                    "status": c.status,
                    "health_status": c.health_status,
                    "token_expires_at": c.token_expires_at.isoformat()
                    if c.token_expires_at
                    else None,
                    "last_health_check_at": c.last_health_check_at.isoformat()
                    if c.last_health_check_at
                    else None,
                    "last_sync_success_at": c.last_sync_success_at.isoformat()
                    if c.last_sync_success_at
                    else None,
                    "sanitized_last_error": c.sanitized_last_error,
                    "credential_source": c.credential_source,
                    "external_accounts": accounts_payload,
                }
            )

        caps = list(p.capabilities or [])
        provider_cards.append(
            {
                "provider_id": str(p.id),
                "provider_key": p.provider_key,
                "name": p.name,
                "category": p.category,
                "description": p.description,
                "auth_mechanism": p.auth_mechanism,
                "api_version": p.api_version,
                "webhook_supported": p.webhook_supported,
                "webhook_mode": p.webhook_mode,
                "supports_pkce": p.supports_pkce,
                "supported_capabilities": [c.capability_key for c in caps if c.is_supported],
                "unsupported_capabilities": [c.capability_key for c in caps if not c.is_supported],
                "connections": serialized_conns,
            }
        )

    return {
        "organization_id": str(org_id),
        "sandbox_mode": bool(get_settings().ENABLE_SANDBOX_MODE),
        "summary": {
            "total_providers": len(providers),
            "connected_accounts_count": total_connected,
            "healthy_connections_count": healthy_count,
            "expiring_soon_count": expiring_soon_count,
            "attention_required_count": error_count,
        },
        "providers": provider_cards,
    }


async def get_admin_integrations_summary(db: AsyncSession) -> dict[str, Any]:
    """Platform-admin sanitized overview of provider connection health & webhook errors (zero tokens)."""
    await seed_default_integration_catalogue(db)
    providers = list(
        (await db.execute(select(IntegrationProvider).order_by(IntegrationProvider.name.asc())))
        .scalars()
        .all()
    )
    conn_rows = (
        await db.execute(
            select(
                IntegrationConnection.provider_id,
                IntegrationConnection.status,
                IntegrationConnection.health_status,
                func.count(IntegrationConnection.id),
            )
            .where(IntegrationConnection.is_deleted.is_(False))
            .group_by(
                IntegrationConnection.provider_id,
                IntegrationConnection.status,
                IntegrationConnection.health_status,
            )
        )
    ).all()
    webhook_failed = int(
        (
            await db.execute(
                select(func.count(WebhookEvent.id)).where(
                    WebhookEvent.processing_status.in_(
                        [WebhookEventStatus.FAILED.value, WebhookEventStatus.DEAD_LETTER.value]
                    )
                )
            )
        ).scalar()
        or 0
    )

    stats_by_prov: dict[uuid.UUID, dict[str, int]] = {}
    total_conns = 0
    active_conns = 0
    unhealthy_conns = 0
    for pid, st, hst, cnt in conn_rows:
        total_conns += int(cnt)
        bucket = stats_by_prov.setdefault(pid, {"total": 0, "connected": 0, "attention": 0})
        bucket["total"] += int(cnt)
        if st == ConnectionLifecycleStatus.CONNECTED.value:
            bucket["connected"] += int(cnt)
            active_conns += int(cnt)
        if st in (
            ConnectionLifecycleStatus.ERROR.value,
            ConnectionLifecycleStatus.EXPIRED.value,
            ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value,
        ) or hst in (HealthCheckStatus.UNHEALTHY.value, HealthCheckStatus.DEGRADED.value):
            bucket["attention"] += int(cnt)
            unhealthy_conns += int(cnt)

    return {
        "total_providers": len(providers),
        "total_connections": total_conns,
        "connected_connections": active_conns,
        "attention_connections": unhealthy_conns,
        "failed_webhook_events": webhook_failed,
        "providers": [
            {
                "provider_key": p.provider_key,
                "name": p.name,
                "category": p.category,
                "webhook_mode": p.webhook_mode,
                "api_version": p.api_version,
                "total_connections": stats_by_prov.get(p.id, {}).get("total", 0),
                "connected_connections": stats_by_prov.get(p.id, {}).get("connected", 0),
                "attention_connections": stats_by_prov.get(p.id, {}).get("attention", 0),
            }
            for p in providers
        ],
    }
