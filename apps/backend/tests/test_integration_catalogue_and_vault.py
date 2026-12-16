"""
Test Suite: Provider Catalogue, Verified Capability Matrix & AES-256-GCM Token Vault.
"""

from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient

from app.core.security import decrypt_aes_256_gcm, derive_aes_256_key, encrypt_aes_256_gcm
from app.main import app
from app.modules.integrations.catalogue_data import (
    INITIAL_PROVIDER_CATALOGUE,
    PROVIDER_SEEDS_BY_KEY,
)
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.vault import (
    DecryptedCredentialBundle,
    LocalEnvKeyManagementProvider,
    TokenVaultService,
    redact_sensitive_fields,
)
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_credential,
    create_mock_provider,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_provider_catalogue_covers_all_10_platforms_and_accurate_capabilities(
    client: TestClient,
) -> None:
    """Verifies all 10 required providers exist and unsupported API actions remain UNSUPPORTED."""
    expected_keys = {
        ProviderKey.GOOGLE_BUSINESS_PROFILE.value,
        ProviderKey.FACEBOOK.value,
        ProviderKey.INSTAGRAM.value,
        ProviderKey.LINKEDIN.value,
        ProviderKey.X.value,
        ProviderKey.YOUTUBE.value,
        ProviderKey.PINTEREST.value,
        ProviderKey.WHATSAPP_BUSINESS.value,
        ProviderKey.GOOGLE_ADS.value,
        ProviderKey.GOOGLE_ANALYTICS.value,
        ProviderKey.GOOGLE_SEARCH_CONSOLE.value,
        ProviderKey.TIKTOK.value,
    }
    assert {p.provider_key for p in INITIAL_PROVIDER_CATALOGUE} == expected_keys

    # Unsupported capabilities must explicitly be marked is_supported=False
    gbp_caps = {
        c.capability_key: c for c in PROVIDER_SEEDS_BY_KEY["google_business_profile"].capabilities
    }
    assert gbp_caps["reviews.delete"].is_supported is False
    fb_caps = {c.capability_key: c for c in PROVIDER_SEEDS_BY_KEY["facebook"].capabilities}
    assert fb_caps["posts.create_personal_profile"].is_supported is False
    ig_caps = {c.capability_key: c for c in PROVIDER_SEEDS_BY_KEY["instagram"].capabilities}
    assert ig_caps["stories.link_stickers"].is_supported is False
    li_caps = {c.capability_key: c for c in PROVIDER_SEEDS_BY_KEY["linkedin"].capabilities}
    assert li_caps["posts.schedule_native"].is_supported is False
    wa_caps = {c.capability_key: c for c in PROVIDER_SEEDS_BY_KEY["whatsapp_business"].capabilities}
    assert wa_caps["messages.send_freeform_outside_24h"].is_supported is False
    ga4_caps = {c.capability_key: c for c in PROVIDER_SEEDS_BY_KEY["google_analytics"].capabilities}
    assert ga4_caps["analytics.export_raw_pii"].is_supported is False

    # API GET /providers & /capabilities
    mock_providers = [create_mock_provider(k) for k in sorted(expected_keys)]
    gbp = next(p for p in mock_providers if p.provider_key == "google_business_profile")
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=mock_providers),
        create_mock_result(scalar=gbp),
        create_mock_result(scalar=gbp),
        create_mock_result(scalars=gbp.capabilities),
    ]

    with fastapi_dependency_overrides(
        app, user=create_mock_user(), org=create_mock_organization(), mock_db=mock_db
    ):
        resp_list = client.get("/api/v1/integrations/providers")
        assert resp_list.status_code == 200
        assert resp_list.json()["meta"]["total"] == 12

        resp_detail = client.get("/api/v1/integrations/providers/google_business_profile")
        assert resp_detail.status_code == 200
        assert resp_detail.json()["data"]["provider_key"] == "google_business_profile"

        resp_caps = client.get(
            "/api/v1/integrations/providers/google_business_profile/capabilities"
        )
        assert resp_caps.status_code == 200
        cap_map = {c["capability_key"]: c for c in resp_caps.json()["data"]}
        assert cap_map["reviews.delete"]["is_supported"] is False
        assert cap_map["reviews.reply"]["is_supported"] is True

        # Non-admin user denied /providers/seed
        denied_seed = client.post("/api/v1/integrations/providers/seed")
        assert denied_seed.status_code == 403


def test_aes_256_gcm_unique_iv_and_aad_isolation() -> None:
    """Confirms every encryption produces a unique 12B IV and binds ciphertext to tenant AAD."""
    key = derive_aes_256_key("test-master-secret-key-for-aes-256-gcm")
    aad_org_a = b"org:1111|conn:aaaa"
    aad_org_b = b"org:2222|conn:aaaa"

    c1 = encrypt_aes_256_gcm("secret_oauth_token_value", key, key_version="v1", aad=aad_org_a)
    c2 = encrypt_aes_256_gcm("secret_oauth_token_value", key, key_version="v1", aad=aad_org_a)
    assert c1 != c2  # Distinct 12-byte random IV on every call

    plain, ver = decrypt_aes_256_gcm(c1, {"v1": key}, aad=aad_org_a)
    assert plain == "secret_oauth_token_value"
    assert ver == "v1"

    # Cross-tenant AAD mismatch fails authentication tag verification
    with pytest.raises(InvalidTag):
        decrypt_aes_256_gcm(c1, {"v1": key}, aad=aad_org_b)


@pytest.mark.asyncio
async def test_token_vault_store_retrieve_rotate_and_redact() -> None:
    """Verifies Vault store/retrieve lifecycle, multi-key rotation v0->v1, and log redaction."""
    org_id = uuid.uuid4()
    provider = create_mock_provider("facebook")
    conn = create_mock_connection(organization_id=org_id, provider=provider)

    old_secret = "old_v0_master_secret_for_rotation_test"
    new_secret = "new_v1_master_secret_for_rotation_test"

    kms_v0 = LocalEnvKeyManagementProvider(
        active_secret=old_secret, active_version="v0", rotation_keys={}
    )
    vault_v0 = TokenVaultService(kms_provider=kms_v0)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # store check existing credential
    ]

    stored_cred = await vault_v0.store_credentials(
        mock_db,
        organization_id=org_id,
        connection=conn,
        access_token="live_fb_access_12345",
        refresh_token="live_fb_refresh_67890",
        expires_in_seconds=3600,
    )
    assert stored_cred.key_version == "v0"
    assert "live_fb_access_12345" not in (stored_cred.encrypted_access_token or "")
    assert "live_fb_refresh_67890" not in (stored_cred.encrypted_refresh_token or "")

    # Retrieve with KMS v1 having v0 in rotation ring
    kms_v1 = LocalEnvKeyManagementProvider(
        active_secret=new_secret, active_version="v1", rotation_keys={"v0": old_secret}
    )
    vault_v1 = TokenVaultService(kms_provider=kms_v1)

    mock_db.execute.side_effect = [
        create_mock_result(scalar=stored_cred),  # retrieve
        create_mock_result(scalars=[stored_cred]),  # rotate query
        create_mock_result(scalar=stored_cred),  # retrieve post-rotation
    ]

    bundle = await vault_v1.retrieve_credentials(
        mock_db, organization_id=org_id, connection_id=conn.id
    )
    assert isinstance(bundle, DecryptedCredentialBundle)
    assert bundle.access_token == "live_fb_access_12345"
    assert "[REDACTED]" in repr(bundle)
    assert "live_fb_access_12345" not in repr(bundle)

    # Rotate key v0 -> v1
    rotated_count = await vault_v1.rotate_encryption_key(mock_db, organization_id=org_id)
    assert rotated_count == 1
    assert stored_cred.key_version == "v1"

    # Decrypt post-rotation succeeds even when v0 is removed from key ring!
    vault_v1_only = TokenVaultService(
        kms_provider=LocalEnvKeyManagementProvider(
            active_secret=new_secret, active_version="v1", rotation_keys={}
        )
    )
    bundle_after = await vault_v1_only.retrieve_credentials(
        mock_db, organization_id=org_id, connection_id=conn.id
    )
    assert bundle_after.access_token == "live_fb_access_12345"
    assert bundle_after.refresh_token == "live_fb_refresh_67890"

    # Secret redaction helper
    redacted = redact_sensitive_fields(
        {
            "provider": "facebook",
            "access_token": "top_secret_1",
            "nested": {"client_secret": "top_secret_2", "safe": "ok"},
        }
    )
    assert redacted["access_token"] == "[REDACTED]"
    assert redacted["nested"]["client_secret"] == "[REDACTED]"
    assert redacted["nested"]["safe"] == "ok"


@pytest.mark.asyncio
async def test_token_vault_revocation_wipes_encrypted_blobs() -> None:
    """Verifies revoke_credentials clears stored token blobs and sets revoked_at."""
    org_id = uuid.uuid4()
    provider = create_mock_provider("x")
    conn = create_mock_connection(organization_id=org_id, provider=provider)
    cred = create_mock_credential(organization_id=org_id, connection_id=conn.id)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [create_mock_result(scalar=cred)]

    vault = TokenVaultService()
    with patch("app.modules.integrations.vault.get_integration_adapter") as mock_factory:
        mock_adapter = mock_factory.return_value

        async def _ok_revoke(**kwargs):
            return True

        mock_adapter.revoke_token.side_effect = _ok_revoke

        revoked = await vault.revoke_credentials(
            mock_db,
            organization_id=org_id,
            connection=conn,
            provider=provider,
            revoke_url="https://api.twitter.com/2/oauth2/revoke",
            client_id="cid",
            client_secret="csec",
        )
        assert revoked is True
        assert cred.encrypted_access_token is None
        assert cred.encrypted_refresh_token is None
        assert cred.revoked_at is not None
        assert conn.token_expires_at is None
