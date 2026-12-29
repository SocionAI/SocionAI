"""
Unit & Governance Tests for Prompt 31 Platform Operations Module:
- Automated Change Impact Analysis (analyzer.py)
- Platform Admin Role Permission Matrix
- Promotion Gate & Dual-Approval Enforcement
- PROD Migration Backup Gate & Confirmation-Guarded Rollback
- Platform AI Admin Provider Config, AES Encryption & Secret Redaction
- Public Environment Descriptor Route
"""

import uuid
from unittest.mock import patch

import pytest

from app.core.authorization import (
    PlatformAdminRole,
    PlatformPermission,
    platform_role_has_permission,
)
from app.core.config import get_settings
from app.core.exceptions import ForbiddenException, ValidationException
from app.core.security import derive_aes_256_key, encrypt_aes_256_gcm
from app.modules.ai_engine.gateway import decrypt_platform_api_key
from app.modules.ai_engine.models import AiProvider, AiProviderHealthStatus
from app.modules.ai_engine.validators import mask_api_key
from app.modules.platform_ops.analyzer import analyze_release_impact
from app.modules.platform_ops.models import (
    PlatformEnvironment,
    PlatformRelease,
    PromotionRequestStatus,
    ReleaseLifecycleStatus,
    ReleasePromotionRequest,
)
from app.modules.platform_ops.schemas import (
    DeploymentTriggerDTO,
    PromotionDecisionDTO,
    PromotionRequestCreateDTO,
    RollbackTriggerDTO,
)
from app.modules.platform_ops.service import (
    create_promotion_request,
    decide_promotion_request,
    trigger_deployment,
    trigger_rollback,
)
from tests.tenancy_helpers import create_mock_db_session, create_mock_result, create_mock_user


def test_change_impact_analyzer_classifies_migrations_ai_and_mobile():
    impact = analyze_release_impact(
        changed_files=[
            "apps/backend/app/modules/billing/services.py",
            "apps/backend/app/modules/ai_engine/gateway.py",
            "apps/backend/alembic/versions/20261125_0021_platform_ops_release_governance_schema.py",
            "apps/web-admin/src/app/page.tsx",
            "apps/mobile/app/(tabs)/index.tsx",
        ],
        destructive_migration_declared=False,
    )
    assert impact["risk_level"] == "CRITICAL"
    assert impact["requires_migration"] is True
    assert "billing" in impact["impacted_modules"]
    assert "ai_engine" in impact["impacted_modules"]
    assert "backend" in impact["impacted_apps"]
    assert "web-admin" in impact["impacted_apps"]
    assert "mobile" in impact["impacted_apps"]
    assert "security_rls" in impact["required_test_suites"]
    assert "playwright_e2e" in impact["required_test_suites"]
    assert "mobile_unit" in impact["required_test_suites"]
    assert impact["deployment_strategy"] == "BACKUP_THEN_ALEMBIC_UPGRADE_ROLLING"


def test_change_impact_analyzer_destructive_strategy():
    impact = analyze_release_impact(
        changed_files=["apps/web-customer/src/app/page.tsx"],
        migration_revisions=["20261125_0099"],
        destructive_migration_declared=True,
    )
    assert impact["risk_level"] == "CRITICAL"
    assert impact["deployment_strategy"] == "PRE_BACKUP_EXPAND_CONTRACT_MANUAL_CHECKPOINT"


def test_platform_role_rbac_segregation():
    assert platform_role_has_permission(
        PlatformAdminRole.QA_APPROVER.value, PlatformPermission.RELEASE_APPROVE_QA.value
    )
    assert not platform_role_has_permission(
        PlatformAdminRole.QA_APPROVER.value, PlatformPermission.RELEASE_APPROVE_PROD.value
    )
    assert platform_role_has_permission(
        PlatformAdminRole.PROD_APPROVER.value, PlatformPermission.RELEASE_APPROVE_PROD.value
    )
    assert not platform_role_has_permission(
        PlatformAdminRole.SUPPORT_ADMIN.value, PlatformPermission.DEPLOY_EXECUTE.value
    )
    assert platform_role_has_permission(
        PlatformAdminRole.SUPER_ADMIN.value, PlatformPermission.AI_ADMIN_MANAGE.value
    )


@pytest.mark.asyncio
async def test_prod_promotion_blocks_without_qa_status_and_blocks_self_approval():
    requester = create_mock_user(email="relmgr@socionai.example.com")
    requester.is_platform_admin = True
    requester.platform_role = PlatformAdminRole.RELEASE_MANAGER.value

    rel = PlatformRelease(
        id=uuid.uuid4(),
        release_tag="v1.31.0-rc1",
        version="1.31.0",
        commit_sha="abc1234",
        branch_name="dev",
        source_env="DEV",
        target_env="QA",
        title="Release Candidate",
        changed_files_json=[],
        impacted_modules_json=[],
        impacted_apps_json=[],
        migration_revisions_json=[],
        requires_migration=False,
        has_destructive_migration_risk=False,
        risk_level="LOW",
        required_test_suites_json=[],
        deployment_strategy="ROLLING_ZERO_DOWNTIME",
        rollback_plan="",
        impact_summary="",
        status=ReleaseLifecycleStatus.DRAFT.value,
    )

    db = create_mock_db_session()
    db.execute.side_effect = [create_mock_result(scalar=rel)]

    with patch("app.modules.platform_ops.service.ensure_platform_ops_baseline", return_value=None):
        with pytest.raises(ValidationException, match="must pass QA approval"):
            await create_promotion_request(
                db,
                dto=PromotionRequestCreateDTO(release_id=rel.id, from_env="QA", to_env="PROD"),
                actor=requester,
            )

    promo = ReleasePromotionRequest(
        id=uuid.uuid4(),
        release_id=rel.id,
        from_env="QA",
        to_env="PROD",
        status=PromotionRequestStatus.PENDING.value,
        requested_by_user_id=requester.id,
        requires_dual_approval=True,
        test_gate_passed=True,
        test_run_ids_json=[],
    )
    db2 = create_mock_db_session()
    db2.execute.side_effect = [create_mock_result(scalar=promo)]

    with pytest.raises(ForbiddenException, match="Dual-approval segregation"):
        await decide_promotion_request(
            db2,
            request_id=promo.id,
            dto=PromotionDecisionDTO(decision="APPROVED", comment="self-attempt"),
            actor=requester,
        )


@pytest.mark.asyncio
async def test_deploy_and_rollback_safety_gates():
    actor = create_mock_user(email="ops@socionai.example.com")
    actor.is_platform_admin = True
    actor.platform_role = PlatformAdminRole.SUPER_ADMIN.value

    prod_env = PlatformEnvironment(
        id=uuid.uuid4(),
        env_key="PROD",
        environment_mode="production",
        display_name="PROD",
        branch_name="main",
        api_base_url="https://api.example.com",
        admin_portal_url="https://admin.example.com",
        customer_portal_url="https://app.example.com",
        mobile_channel="production",
        db_identifier="marketing_platform_prod",
        redis_identifier="socionai_prod_redis",
        storage_bucket="marketing-platform-media-prod",
        sandbox_mode_enabled=False,
        debug_enabled=False,
        requires_manual_approval=True,
        is_deployment_locked=False,
    )
    rel = PlatformRelease(
        id=uuid.uuid4(),
        release_tag="v1.31.0-prod",
        version="1.31.0",
        commit_sha="deadbeef",
        branch_name="main",
        source_env="QA",
        target_env="PROD",
        title="Migration Release",
        changed_files_json=[],
        impacted_modules_json=[],
        impacted_apps_json=[],
        migration_revisions_json=["20261125_0021"],
        requires_migration=True,
        has_destructive_migration_risk=False,
        risk_level="HIGH",
        required_test_suites_json=[],
        deployment_strategy="BACKUP_THEN_ALEMBIC_UPGRADE_ROLLING",
        rollback_plan="",
        impact_summary="",
        status=ReleaseLifecycleStatus.PROD_APPROVED.value,
    )

    with patch("app.modules.platform_ops.service.ensure_platform_ops_baseline", return_value=None):
        db = create_mock_db_session()
        db.execute.side_effect = [
            create_mock_result(scalar=prod_env),
            create_mock_result(scalar=rel),
            create_mock_result(scalar=None),
        ]
        with pytest.raises(ValidationException, match="APPROVED promotion request is required"):
            await trigger_deployment(
                db,
                dto=DeploymentTriggerDTO(environment_key="PROD", release_id=rel.id),
                actor=actor,
            )

        approved_promo = ReleasePromotionRequest(
            id=uuid.uuid4(),
            release_id=rel.id,
            from_env="QA",
            to_env="PROD",
            status=PromotionRequestStatus.APPROVED.value,
            requested_by_user_id=uuid.uuid4(),
            test_gate_passed=True,
            test_run_ids_json=[],
        )
        db2 = create_mock_db_session()
        db2.execute.side_effect = [
            create_mock_result(scalar=prod_env),
            create_mock_result(scalar=rel),
            create_mock_result(scalar=approved_promo),
        ]
        with pytest.raises(ValidationException, match="verified pre-deploy backup ID"):
            await trigger_deployment(
                db2,
                dto=DeploymentTriggerDTO(
                    environment_key="PROD",
                    release_id=rel.id,
                    promotion_request_id=approved_promo.id,
                ),
                actor=actor,
            )

        db3 = create_mock_db_session()
        with pytest.raises(ValidationException, match="ROLLBACK-PROD"):
            await trigger_rollback(
                db3,
                dto=RollbackTriggerDTO(
                    environment_key="PROD",
                    target_release_id=rel.id,
                    reason="Emergency test rollback",
                    confirmation_phrase="wrong-phrase",
                ),
                actor=actor,
            )


def test_public_environment_endpoint_route_registered(client):
    paths = set(client.app.openapi()["paths"].keys())
    assert "/api/v1/platform/environment" in paths
    assert "/api/v1/platform/releases" in paths
    assert "/api/v1/platform/dashboard/customer" in paths
    assert "/api/v1/platform/dashboard/agency" in paths
    assert "/api/v1/integrations/overview" in paths
    assert "/api/v1/support/tickets" in paths


def test_admin_ai_provider_vault_encryption_never_returns_plaintext():
    prov = AiProvider(
        id=uuid.uuid4(),
        provider_key="gemini",
        display_name="Google Gemini AI",
        vendor_name="Google DeepMind",
        adapter_class="GeminiAiAdapter",
        api_base_url="https://generativelanguage.googleapis.com/v1beta",
        auth_header_name="x-goog-api-key",
        requires_api_key=True,
        supports_text=True,
        supports_structured_json=True,
        supports_image=False,
        supports_video=False,
        supports_embeddings=False,
        health_status=AiProviderHealthStatus.UNCONFIGURED.value,
        default_timeout_seconds=20.0,
        default_priority=10,
        default_rate_limit_rpm=60,
        is_active=True,
        is_sandbox=False,
        metadata_json={},
    )
    secret_input = "AIzaSySuperSecretPlatformKey99999"
    settings = get_settings()
    key = derive_aes_256_key(settings.AES_SECRET_KEY)
    prov.platform_api_key_encrypted = encrypt_aes_256_gcm(
        secret_input, key, key_version=settings.AES_KEY_VERSION, aad=b"platform:gemini:ai_key"
    )
    prov.platform_api_key_masked = mask_api_key(secret_input)
    assert secret_input not in prov.platform_api_key_encrypted
    assert secret_input not in (prov.platform_api_key_masked or "")
    assert decrypt_platform_api_key(prov) == secret_input
