"""
Test Helpers & Factory Functions for External Platform Integrations, OAuth, Vault, Webhooks & Sync.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from app.core.security import derive_aes_256_key, encrypt_aes_256_gcm, hash_token
from app.modules.integrations.catalogue_data import PROVIDER_SEEDS_BY_KEY
from app.modules.integrations.models import (
    BusinessIntegrationMapping,
    ConnectionLifecycleStatus,
    ExternalAccount,
    GrantedScope,
    HealthCheckStatus,
    IntegrationConnection,
    IntegrationCredential,
    IntegrationProvider,
    OAuthAuthorizationSession,
    OAuthSessionStatus,
    ProviderCapability,
    ProviderOAuthConfig,
    SyncJob,
    SyncJobStatus,
    SyncMode,
    WebhookEvent,
    WebhookEventStatus,
)


def create_mock_provider(
    provider_key: str = "google_business_profile",
    provider_id: uuid.UUID | None = None,
    *,
    is_active: bool = True,
) -> IntegrationProvider:
    seed = PROVIDER_SEEDS_BY_KEY[provider_key]
    pid = provider_id or uuid.uuid4()
    now = datetime.now(timezone.utc)
    provider = IntegrationProvider(
        id=pid,
        provider_key=seed.provider_key,
        name=seed.name,
        category=seed.category,
        logo_icon_ref=seed.logo_icon_ref,
        description=seed.description,
        auth_mechanism=seed.auth_mechanism,
        oauth_version=seed.oauth_version,
        required_scopes=list(seed.required_scopes),
        optional_scopes=list(seed.optional_scopes),
        supported_capabilities_summary=[
            c.capability_key for c in seed.capabilities if c.is_supported
        ],
        api_version=seed.api_version,
        rate_limit_config=dict(seed.rate_limit_config),
        webhook_supported=seed.webhook_supported,
        webhook_mode=seed.webhook_mode,
        supports_pkce=seed.supports_pkce,
        supports_refresh_token=seed.supports_refresh_token,
        uses_nonce=seed.uses_nonce,
        default_sync_interval_seconds=seed.default_sync_interval_seconds,
        sync_policy_notes=seed.sync_policy_notes,
        documentation_ref=seed.documentation_ref,
        is_active=is_active,
        env_config_metadata={
            "client_id_env_var": seed.client_id_env_var,
            "client_secret_env_var": seed.client_secret_env_var,
            "supports_sandbox_mock": True,
        },
    )
    provider.created_at = now
    provider.updated_at = now
    provider.capabilities = [
        ProviderCapability(
            id=uuid.uuid4(),
            provider_id=pid,
            capability_key=c.capability_key,
            display_name=c.display_name,
            access_type=c.access_type,
            required_scopes=list(c.required_scopes),
            api_availability=c.api_availability,
            is_supported=c.is_supported,
            access_restrictions=c.access_restrictions,
            app_review_required=c.app_review_required,
            app_review_notes=c.app_review_notes,
            limitations=c.limitations,
            supported_account_types=list(c.supported_account_types),
            implementation_status=c.implementation_status,
        )
        for c in seed.capabilities
    ]
    provider.oauth_configs = [create_mock_oauth_config(pid, provider_key)]
    return provider


def create_mock_oauth_config(
    provider_id: uuid.UUID,
    provider_key: str = "google_business_profile",
    environment: str = "sandbox",
) -> ProviderOAuthConfig:
    seed = PROVIDER_SEEDS_BY_KEY[provider_key]
    now = datetime.now(timezone.utc)
    cfg = ProviderOAuthConfig(
        id=uuid.uuid4(),
        provider_id=provider_id,
        environment=environment,
        authorize_url=seed.authorize_url,
        token_url=seed.token_url,
        revoke_url=seed.revoke_url,
        discovery_endpoint=seed.discovery_endpoint,
        default_scopes=list(seed.required_scopes),
        optional_scopes=list(seed.optional_scopes),
        supports_pkce=seed.supports_pkce,
        supports_refresh_token=seed.supports_refresh_token,
        uses_nonce=seed.uses_nonce,
        client_id_env_var=seed.client_id_env_var,
        client_secret_env_var=seed.client_secret_env_var,
        extra_authorize_params=dict(seed.extra_authorize_params),
        is_active=True,
    )
    cfg.created_at = now
    cfg.updated_at = now
    return cfg


def create_mock_oauth_session(
    *,
    organization_id: uuid.UUID,
    provider_id: uuid.UUID,
    user_id: uuid.UUID,
    raw_state: str = "mock_state_token_value_12345",
    redirect_uri: str = "http://localhost:3001/integrations/callback",
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    connection_id: uuid.UUID | None = None,
    status: str = OAuthSessionStatus.PENDING.value,
    expires_at: datetime | None = None,
    code_verifier: str | None = None,
) -> OAuthAuthorizationSession:
    now = datetime.now(timezone.utc)
    sid = uuid.uuid4()
    enc_verifier = None
    if code_verifier:
        from app.core.config import get_settings

        key = derive_aes_256_key(get_settings().AES_SECRET_KEY)
        enc_verifier = encrypt_aes_256_gcm(
            code_verifier,
            key,
            key_version="v1",
            aad=f"org:{organization_id}|oauth:{sid}".encode("utf-8"),
        )
    sess = OAuthAuthorizationSession(
        id=sid,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        provider_id=provider_id,
        connection_id=connection_id,
        user_id=user_id,
        state_hash=hash_token(raw_state),
        nonce_hash=None,
        code_verifier_encrypted=enc_verifier,
        redirect_uri=redirect_uri,
        requested_scopes=["https://www.googleapis.com/auth/business.manage"],
        flow_type="CONNECT",
        status=status,
        expires_at=expires_at or (now + timedelta(minutes=10)),
    )
    sess.created_at = now
    sess.updated_at = now
    return sess


def create_mock_connection(
    *,
    organization_id: uuid.UUID,
    provider: IntegrationProvider,
    connection_id: uuid.UUID | None = None,
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    connected_by_user_id: uuid.UUID | None = None,
    status: str = ConnectionLifecycleStatus.CONNECTED.value,
    health_status: str = HealthCheckStatus.HEALTHY.value,
    token_expires_at: datetime | None = None,
) -> IntegrationConnection:
    now = datetime.now(timezone.utc)
    cid = connection_id or uuid.uuid4()
    conn = IntegrationConnection(
        id=cid,
        organization_id=organization_id,
        business_id=business_id,
        location_id=location_id,
        provider_id=provider.id,
        connected_by_user_id=connected_by_user_id or uuid.uuid4(),
        display_label=f"{provider.name} Connection",
        status=status,
        health_status=health_status,
        token_expires_at=token_expires_at or (now + timedelta(hours=1)),
        last_health_check_details={},
        sync_interval_seconds=provider.default_sync_interval_seconds,
        next_sync_at=now + timedelta(minutes=5),
        metadata_json={"oauth_flow": "CONNECT"},
        is_deleted=False,
    )
    conn.provider = provider
    conn.granted_scopes = [
        GrantedScope(
            id=uuid.uuid4(),
            organization_id=organization_id,
            connection_id=cid,
            scope_name=s,
            granted_at=now,
        )
        for s in provider.required_scopes
    ]
    conn.created_at = now
    conn.updated_at = now
    return conn


def create_mock_credential(
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    access_token: str = "mock_access_token_xyz",
    refresh_token: str | None = "mock_refresh_token_xyz",
    key_version: str = "v1",
    secret_override: str | None = None,
    token_expires_at: datetime | None = None,
    revoked_at: datetime | None = None,
) -> IntegrationCredential:
    from app.core.config import get_settings

    now = datetime.now(timezone.utc)
    key = derive_aes_256_key(secret_override or get_settings().AES_SECRET_KEY)
    aad = f"org:{organization_id}|conn:{connection_id}".encode("utf-8")
    cred = IntegrationCredential(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        key_version=key_version,
        kms_key_ref=f"local_env:AES_SECRET_KEY:{key_version}",
        encrypted_access_token=encrypt_aes_256_gcm(
            access_token, key, key_version=key_version, aad=aad
        ),
        encrypted_refresh_token=(
            encrypt_aes_256_gcm(refresh_token, key, key_version=key_version, aad=aad)
            if refresh_token
            else None
        ),
        token_type="Bearer",
        token_expires_at=token_expires_at or (now + timedelta(hours=1)),
        revoked_at=revoked_at,
    )
    cred.created_at = now
    cred.updated_at = now
    return cred


def create_mock_external_account(
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    provider_id: uuid.UUID,
    provider_account_id: str = "locations/gbp-hq-001",
    account_id: uuid.UUID | None = None,
) -> ExternalAccount:
    now = datetime.now(timezone.utc)
    acct = ExternalAccount(
        id=account_id or uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        provider_id=provider_id,
        provider_account_id=provider_account_id,
        provider_user_id="usr_mock_1",
        account_name="SocionAI Flagship Storefront",
        display_name="SocionAI Flagship Storefront",
        account_type="GBP_LOCATION",
        granted_scopes=["https://www.googleapis.com/auth/business.manage"],
        available_capabilities=["account.read", "locations.read"],
        provider_metadata={"location_verified": True},
        connection_status="ACTIVE",
        last_discovered_at=now,
    )
    acct.created_at = now
    acct.updated_at = now
    return acct


def create_mock_sync_job(
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    provider_id: uuid.UUID,
    status: str = SyncJobStatus.PENDING.value,
    sync_mode: str = SyncMode.MANUAL.value,
    attempt_count: int = 0,
    max_attempts: int = 5,
) -> SyncJob:
    now = datetime.now(timezone.utc)
    job = SyncJob(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        provider_id=provider_id,
        sync_mode=sync_mode,
        status=status,
        attempt_count=attempt_count,
        max_attempts=max_attempts,
        items_processed=0,
        metadata_json={"resource_type": "default"},
    )
    job.created_at = now
    job.updated_at = now
    return job


def create_mock_webhook_event(
    *,
    organization_id: uuid.UUID,
    provider_id: uuid.UUID,
    connection_id: uuid.UUID,
    external_event_id: str = "evt_mock_001",
    processing_status: str = WebhookEventStatus.QUEUED.value,
) -> WebhookEvent:
    now = datetime.now(timezone.utc)
    evt = WebhookEvent(
        id=uuid.uuid4(),
        organization_id=organization_id,
        provider_id=provider_id,
        connection_id=connection_id,
        external_event_id=external_event_id,
        event_type="feed.comment",
        signature_valid=True,
        received_at=now,
        event_timestamp=now,
        processing_status=processing_status,
        retry_count=0,
        payload_json={"event_id": external_event_id, "event_type": "feed.comment"},
    )
    evt.created_at = now
    evt.updated_at = now
    return evt


def build_mapping(
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    external_account_id: uuid.UUID,
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
) -> BusinessIntegrationMapping:
    now = datetime.now(timezone.utc)
    m = BusinessIntegrationMapping(
        id=uuid.uuid4(),
        organization_id=organization_id,
        connection_id=connection_id,
        external_account_id=external_account_id,
        business_id=business_id,
        location_id=location_id,
        is_active=True,
    )
    m.created_at = now
    m.updated_at = now
    return m
