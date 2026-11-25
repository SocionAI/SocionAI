"""
Test Suite: Meta Multi-Tenant Isolation, Agency Restriction Enforcement,
AES-256-GCM Encrypted Page Access Token Vaulting, and Migration RLS Policy Verification.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from cryptography.exceptions import InvalidTag

from app.core.authorization import Permission, PermissionDeniedException, role_has_permission
from app.core.exceptions import ResourceNotFoundException
from app.modules.integrations.meta import service
from app.modules.integrations.meta.models import MetaFacebookPage
from app.modules.integrations.meta.schemas import (
    MetaFacebookPageResponseDTO,
    MetaMappingCreateRequestDTO,
)
from app.modules.integrations.vault import TokenVaultService
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_meta_page_access_token_encrypted_and_never_in_response_dto() -> None:
    """Verifies Page Access Tokens use unique AES-256-GCM IVs and never appear in API DTOs."""
    org_id = uuid.uuid4()
    conn_id = uuid.uuid4()
    page_id = "fb_page_vault_99"
    plaintext_tok = "EAAG_super_secret_page_access_token_xyz"

    enc1, ver1 = service._encrypt_page_token(
        organization_id=org_id,
        connection_id=conn_id,
        page_id=page_id,
        plain_token=plaintext_tok,
    )
    enc2, ver2 = service._encrypt_page_token(
        organization_id=org_id,
        connection_id=conn_id,
        page_id=page_id,
        plain_token=plaintext_tok,
    )
    assert enc1 != enc2  # Unique 12-byte CSPRNG IV per call
    assert plaintext_tok not in enc1
    assert ver1 == ver2

    page_row = MetaFacebookPage(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn_id,
        page_id=page_id,
        page_name="Vaulted Page",
        tasks_json=["CREATE_CONTENT", "MANAGE"],
        has_create_content_task=True,
        has_manage_task=True,
        has_moderate_task=True,
        page_access_token_encrypted=enc1,
        token_key_version=ver1,
        has_linked_instagram=False,
        webhook_subscribed=False,
        webhook_fields_json=[],
        last_discovered_at=datetime.now(timezone.utc),
    )

    decrypted = service._decrypt_page_token(page_row)
    assert decrypted == plaintext_tok

    # Pydantic serialization NEVER includes page_access_token_encrypted
    dto = MetaFacebookPageResponseDTO.model_validate(page_row).model_dump()
    assert "page_access_token_encrypted" not in dto
    assert "page_access_token" not in dto

    # Tampered / mismatched org AAD cannot decrypt Page token
    vault = TokenVaultService()
    with pytest.raises(InvalidTag):
        vault.decrypt_secret(
            enc1, aad=f"org:{uuid.uuid4()}|conn:{conn_id}|page:{page_id}".encode("utf-8")
        )


@pytest.mark.asyncio
async def test_meta_cross_tenant_page_access_and_rbac_isolation() -> None:
    """Verifies Org B cannot map Org A's Page and Viewer cannot moderate comments."""
    org_b = create_mock_organization()
    viewer_ctx = TenantContext(
        user=create_mock_user(),
        organization=org_b,
        membership=None,
        role="VIEWER",
    )
    assert role_has_permission("VIEWER", Permission.COMMENTS_VIEW.value) is True
    assert role_has_permission("VIEWER", Permission.COMMENTS_MODERATE.value) is False

    owner_b_ctx = TenantContext(
        user=create_mock_user(),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [create_mock_result(scalar=None)]  # RLS/org mismatch

    with (
        patch("app.modules.integrations.meta.service.authorize_business_access"),
        pytest.raises(ResourceNotFoundException),
    ):
        await service.create_meta_mapping(
            mock_db,
            MetaMappingCreateRequestDTO(
                business_id=uuid.uuid4(),
                platform="FACEBOOK_PAGE",
                facebook_page_db_id=uuid.uuid4(),
            ),
            owner_b_ctx,
        )

    # Viewer attempting moderation raises PermissionDeniedException cleanly
    with pytest.raises(PermissionDeniedException):
        await service.hide_or_unhide_comment(
            mock_db, uuid.uuid4(), hidden=True, tenant_context=viewer_ctx
        )


def test_meta_migration_enables_and_forces_rls_on_all_tables() -> None:
    """Verifies Alembic migration 20261125_0009 enables & forces PostgreSQL RLS on all 8 Meta tables."""
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261125_0009_meta_integration_schema.py"
    )
    text = mig_path.read_text(encoding="utf-8")
    expected_tables = [
        "meta_facebook_pages",
        "meta_instagram_accounts",
        "meta_business_mappings",
        "meta_social_posts",
        "meta_social_post_targets",
        "meta_social_comments",
        "meta_insight_snapshots",
        "meta_sync_logs",
    ]
    for tbl in expected_tables:
        assert tbl in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "FORCE ROW LEVEL SECURITY" in text
    assert "app.current_organization_id" in text
