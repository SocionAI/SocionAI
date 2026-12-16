"""
Enterprise Platform Operations Service Layer:
Environment Registry, Release Tracking & Change Impact Analysis, Approval-Gated Promotions,
Deployments, Backups & Rollbacks, Test Execution Matrix, Monitoring/Alerting, Feature Flags,
Customer/Agency Dashboards, Admin Control Center Telemetry & Tenant Support Diagnostics.
"""

from __future__ import annotations

import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import desc, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import Permission, PlatformAdminRole
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.core.tenancy import TenantContext
from app.modules.ai_engine import service as ai_service
from app.modules.approvals import service as approvals_service
from app.modules.billing import services as billing_service
from app.modules.business import services as business_service
from app.modules.identity import services as identity_service
from app.modules.identity.models import User
from app.modules.inbox import service as inbox_service
from app.modules.integrations import services as integrations_service
from app.modules.platform_ops.analyzer import analyze_release_impact
from app.modules.platform_ops.models import (
    AlertStatus,
    BackupStatus,
    DeploymentStatus,
    DeploymentType,
    PlatformBackupRecord,
    PlatformDeployment,
    PlatformEnvironment,
    PlatformFeatureFlag,
    PlatformMonitoringAlert,
    PlatformOpsAuditLog,
    PlatformRelease,
    PlatformSupportTicket,
    PlatformTestRun,
    PromotionRequestStatus,
    ReleaseApproval,
    ReleaseLifecycleStatus,
    ReleasePromotionRequest,
    SupportTicketStatus,
    TestRunStatus,
)
from app.modules.platform_ops.ops_models import PlatformOperationalConfig
from app.modules.platform_ops.schemas import (
    BackupCreateDTO,
    DeploymentTriggerDTO,
    FeatureFlagUpsertDTO,
    MonitoringAlertCreateDTO,
    PlatformEnvironmentUpdateDTO,
    PlatformReleaseCreateDTO,
    PromotionDecisionDTO,
    PromotionRequestCreateDTO,
    RollbackTriggerDTO,
    SupportTicketAdminUpdateDTO,
    SupportTicketCreateDTO,
    TestRunCreateDTO,
    TopBannerConfigDTO,
)
from app.modules.publishing import service as publishing_service
from app.modules.tenancy import services as tenancy_service

logger = get_logger("damco.platform_ops.service")

TEST_SUITE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "suite_key": "backend_unit",
        "display_name": "Backend Unit & Service Suite",
        "layer": "backend",
        "command": "uv run pytest apps/backend/tests --ignore=apps/backend/tests/e2e -q",
        "blocks_qa": True,
        "blocks_prod": True,
    },
    {
        "suite_key": "security_rls",
        "display_name": "Multi-Tenant PostgreSQL RLS & Security Audit",
        "layer": "security",
        "command": "uv run pytest apps/backend/tests/test_tenant_isolation.py apps/backend/tests/test_config.py -v",
        "blocks_qa": True,
        "blocks_prod": True,
    },
    {
        "suite_key": "backend_integration",
        "display_name": "Integration, Approver Gate & AI Fallback Suite",
        "layer": "integration",
        "command": "uv run pytest apps/backend/tests/ai_engine apps/backend/tests/approvals apps/backend/tests/publishing -v",
        "blocks_qa": True,
        "blocks_prod": True,
    },
    {
        "suite_key": "backend_e2e",
        "display_name": "Backend Real-Service E2E Verification",
        "layer": "e2e",
        "command": "uv run pytest apps/backend/tests/e2e -v",
        "blocks_qa": True,
        "blocks_prod": True,
    },
    {
        "suite_key": "frontend_unit",
        "display_name": "Web Portals & UI Library Vitest + Lint/Type-Check",
        "layer": "frontend",
        "command": "pnpm lint && pnpm type-check && pnpm test",
        "blocks_qa": True,
        "blocks_prod": True,
    },
    {
        "suite_key": "playwright_e2e",
        "display_name": "Playwright Full-Stack Chromium Regression",
        "layer": "e2e",
        "command": "pnpm test:e2e",
        "blocks_qa": True,
        "blocks_prod": True,
    },
    {
        "suite_key": "mobile_unit",
        "display_name": "Expo SDK 52 Mobile Type-Check & Screen Tests",
        "layer": "mobile",
        "command": "pnpm --filter mobile type-check && pnpm --filter mobile test",
        "blocks_qa": True,
        "blocks_prod": False,
    },
    {
        "suite_key": "regression_gate",
        "display_name": "Full Platform Regression & Build Gate",
        "layer": "release",
        "command": "pnpm build && pnpm cspell",
        "blocks_qa": True,
        "blocks_prod": True,
    },
)


def _record_ops_audit(
    db: AsyncSession,
    *,
    environment_key: str,
    actor: User | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    role = (
        (getattr(actor, "platform_role", None) or PlatformAdminRole.SUPER_ADMIN.value)
        if actor and getattr(actor, "is_platform_admin", False)
        else None
    )
    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=environment_key,
            actor_user_id=actor.id if actor else None,
            actor_role=role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )


async def ensure_platform_ops_baseline(db: AsyncSession) -> None:
    """Idempotently initializes DEV / QA / PROD environment metadata, active baseline release & flags."""
    settings = get_settings()
    active_tier = settings.normalized_env_tier
    baseline_tag = f"v{settings.APP_VERSION}-baseline"

    baseline_rel = (
        await db.execute(select(PlatformRelease).where(PlatformRelease.release_tag == baseline_tag))
    ).scalar_one_or_none()

    if baseline_rel is None:
        impact = analyze_release_impact(
            changed_files=[
                "apps/backend/app/modules/platform_ops/router.py",
                "apps/web-admin/src/app/page.tsx",
            ],
            migration_revisions=["20261125_0021_platform_ops_release_governance_schema"],
        )
        baseline_rel = PlatformRelease(
            id=uuid.uuid4(),
            release_tag=baseline_tag,
            version=settings.APP_VERSION,
            commit_sha=settings.APP_COMMIT_SHA,
            branch_name="dev" if active_tier != "PROD" else "main",
            source_env="DEV",
            target_env=active_tier if active_tier in ("DEV", "QA", "PROD") else "DEV",
            title=f"Platform Baseline {settings.APP_VERSION}",
            release_notes="Initial enterprise release manifest seeded from active runtime build.",
            changed_files_json=impact["changed_files"],
            impacted_modules_json=impact["impacted_modules"],
            impacted_apps_json=impact["impacted_apps"],
            migration_revisions_json=impact["migration_revisions"],
            requires_migration=impact["requires_migration"],
            has_destructive_migration_risk=False,
            risk_level=impact["risk_level"],
            required_test_suites_json=impact["required_test_suites"],
            deployment_strategy=impact["deployment_strategy"],
            rollback_plan=impact["rollback_plan"],
            impact_summary=impact["impact_summary"],
            status=ReleaseLifecycleStatus.DEV_VERIFIED.value,
        )
        db.add(baseline_rel)
        await db.flush()

    env_specs = (
        {
            "env_key": "DEV",
            "environment_mode": "development",
            "display_name": "Development Integration Environment",
            "branch_name": "dev",
            "api_base_url": f"http://localhost:{settings.API_PORT}",
            "admin_portal_url": settings.NEXT_PUBLIC_ADMIN_URL,
            "customer_portal_url": settings.NEXT_PUBLIC_CUSTOMER_URL,
            "mobile_channel": "development",
            "db_identifier": settings.POSTGRES_DB
            if active_tier in ("DEV", "SANDBOX", "TEST")
            else "marketing_platform_dev",
            "redis_identifier": "damco_dev_redis",
            "storage_bucket": f"{settings.S3_BUCKET_NAME}-dev"
            if "-dev" not in settings.S3_BUCKET_NAME and active_tier != "DEV"
            else settings.S3_BUCKET_NAME,
            "sandbox_mode_enabled": True,
            "debug_enabled": True,
            "requires_manual_approval": False,
        },
        {
            "env_key": "QA",
            "environment_mode": "qa",
            "display_name": "Quality Assurance & Release Validation",
            "branch_name": "qa",
            "api_base_url": settings.NEXT_PUBLIC_ADMIN_URL.replace("3000", "8100")
            if "localhost" in settings.NEXT_PUBLIC_ADMIN_URL
            else "https://api-qa.example.com",
            "admin_portal_url": "https://admin-qa.example.com",
            "customer_portal_url": "https://customer-qa.example.com",
            "mobile_channel": "preview",
            "db_identifier": "marketing_platform_qa",
            "redis_identifier": "damco_qa_redis",
            "storage_bucket": "marketing-platform-media-qa",
            "sandbox_mode_enabled": True,
            "debug_enabled": False,
            "requires_manual_approval": True,
        },
        {
            "env_key": "PROD",
            "environment_mode": "production",
            "display_name": "Production Enterprise SaaS",
            "branch_name": "main",
            "api_base_url": "https://api.damco-platform.com",
            "admin_portal_url": "https://admin.damco-platform.com",
            "customer_portal_url": "https://app.damco-platform.com",
            "mobile_channel": "production",
            "db_identifier": "marketing_platform_prod",
            "redis_identifier": "damco_prod_redis",
            "storage_bucket": "marketing-platform-media-prod",
            "sandbox_mode_enabled": False,
            "debug_enabled": False,
            "requires_manual_approval": True,
        },
    )

    for spec in env_specs:
        existing = (
            await db.execute(
                select(PlatformEnvironment).where(PlatformEnvironment.env_key == spec["env_key"])
            )
        ).scalar_one_or_none()
        if existing is None:
            is_current = spec["env_key"] == (
                active_tier if active_tier in ("DEV", "QA", "PROD") else "DEV"
            )
            db.add(
                PlatformEnvironment(
                    id=uuid.uuid4(),
                    **spec,
                    current_release_id=baseline_rel.id if is_current else None,
                    current_version=settings.APP_VERSION if is_current else None,
                    current_commit_sha=settings.APP_COMMIT_SHA if is_current else None,
                    last_deployed_at=datetime.now(timezone.utc) if is_current else None,
                )
            )

    default_flags = (
        ("release.dual_prod_approval", "Require Dual Approval on High-Risk PROD Promotions", True),
        ("approvals.strict_gatekeeper", "Enforce Content Approval Publishing Gatekeeper", True),
        ("inbox.sla_auto_escalation", "Automated Celery SLA Breach Escalation", True),
        ("mobile.companion_enabled", "Customer Mobile App (Expo SDK 52) Access", True),
        ("ai.video.external_provider", "External Video Rendering Provider Integration", False),
    )
    for flag_key, label, default_enabled in default_flags:
        for env_key in ("DEV", "QA", "PROD"):
            exists = (
                await db.execute(
                    select(PlatformFeatureFlag).where(
                        PlatformFeatureFlag.flag_key == flag_key,
                        PlatformFeatureFlag.environment_key == env_key,
                    )
                )
            ).scalar_one_or_none()
            if exists is None:
                db.add(
                    PlatformFeatureFlag(
                        id=uuid.uuid4(),
                        flag_key=flag_key,
                        environment_key=env_key,
                        display_name=label,
                        is_enabled=default_enabled,
                        rollout_percentage=100 if default_enabled else 0,
                    )
                )
    await db.flush()


async def get_public_environment_banner(db: AsyncSession) -> dict[str, Any]:
    """Non-secret runtime environment descriptor consumed by Admin, Customer Web & Mobile."""
    settings = get_settings()
    tier = settings.normalized_env_tier
    env_key_lookup = tier if tier in ("DEV", "QA", "PROD") else "DEV"
    flags = list(
        (
            await db.execute(
                select(PlatformFeatureFlag).where(
                    PlatformFeatureFlag.environment_key == env_key_lookup
                )
            )
        )
        .scalars()
        .all()
    )
    banner_rows = list(
        (
            await db.execute(
                select(PlatformOperationalConfig).where(
                    PlatformOperationalConfig.config_key == "top_banner_config",
                    PlatformOperationalConfig.environment_key.in_([env_key_lookup, "ALL"]),
                    PlatformOperationalConfig.is_runtime_safe.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    chosen_banner = next(
        (r for r in banner_rows if r.environment_key == env_key_lookup),
        banner_rows[0] if banner_rows else None,
    )
    banner_payload = (
        TopBannerConfigDTO(**chosen_banner.value_json).model_dump()
        if chosen_banner and isinstance(chosen_banner.value_json, dict)
        else TopBannerConfigDTO(
            banner_enabled=True,
            banner_mode="environment",
            banner_tone="brand",
            banner_animated=True,
        ).model_dump()
    )
    return {
        "environment": settings.ENVIRONMENT,
        "environment_tier": tier,
        "app_name": settings.APP_NAME,
        "app_version": settings.APP_VERSION,
        "commit_sha": settings.APP_COMMIT_SHA,
        "release_id": settings.APP_RELEASE_ID,
        "release_channel": settings.RELEASE_CHANNEL,
        "sandbox_mode": bool(settings.ENABLE_SANDBOX_MODE),
        "debug_mode": bool(settings.DEBUG),
        "feature_flags": {f.flag_key: f.is_enabled for f in flags},
        "banner": banner_payload,
    }


async def upsert_top_banner_config(
    db: AsyncSession,
    *,
    dto: TopBannerConfigDTO,
    environment_key: str,
    actor: User,
) -> dict[str, Any]:
    """Persist Admin-configured top banner (Environment / Notification / Coupon) for a tier."""
    env_key = environment_key.strip().upper()
    if env_key not in ("DEV", "QA", "PROD", "SANDBOX", "ALL"):
        raise ValidationException("environment_key must be DEV, QA, PROD, SANDBOX, or ALL.")
    existing = (
        await db.execute(
            select(PlatformOperationalConfig).where(
                PlatformOperationalConfig.config_key == "top_banner_config",
                PlatformOperationalConfig.environment_key == env_key,
            )
        )
    ).scalar_one_or_none()
    payload = dto.model_dump()
    if existing is None:
        existing = PlatformOperationalConfig(
            config_key="top_banner_config",
            environment_key=env_key,
            category="UI_BANNER",
            value_json=payload,
            description="Dynamic top banner configuration (environment, notification, or coupon).",
            is_runtime_safe=True,
            updated_by_user_id=actor.id,
        )
        db.add(existing)
    else:
        existing.value_json = payload
        existing.updated_by_user_id = actor.id
    db.add(
        PlatformOpsAuditLog(
            actor_user_id=actor.id,
            actor_email=actor.email,
            action="platform.banner.updated",
            resource_type="platform_operational_config",
            resource_id=f"top_banner_config:{env_key}",
            details_json=payload,
        )
    )
    await db.flush()
    return payload


async def list_environments(db: AsyncSession) -> list[PlatformEnvironment]:
    await ensure_platform_ops_baseline(db)
    return list(
        (
            await db.execute(
                select(PlatformEnvironment)
                .where(PlatformEnvironment.is_deleted.is_(False))
                .order_by(PlatformEnvironment.created_at.asc())
            )
        )
        .scalars()
        .all()
    )


async def update_environment(
    db: AsyncSession,
    *,
    env_key: str,
    dto: PlatformEnvironmentUpdateDTO,
    actor: User,
) -> PlatformEnvironment:
    await ensure_platform_ops_baseline(db)
    env = (
        await db.execute(
            select(PlatformEnvironment).where(
                PlatformEnvironment.env_key == env_key.upper(),
                PlatformEnvironment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if env is None:
        raise ResourceNotFoundException("PlatformEnvironment", env_key)

    for field in (
        "display_name",
        "api_base_url",
        "admin_portal_url",
        "customer_portal_url",
        "requires_manual_approval",
        "is_deployment_locked",
    ):
        val = getattr(dto, field)
        if val is not None:
            setattr(env, field, val)
    if dto.metadata_json is not None:
        env.metadata_json = {**(env.metadata_json or {}), **dto.metadata_json}
    _record_ops_audit(
        db,
        environment_key=env.env_key,
        actor=actor,
        action="platform.environment.updated",
        resource_type="PlatformEnvironment",
        resource_id=env.env_key,
        details=dto.model_dump(exclude_none=True),
    )
    await db.flush()
    return env


async def create_release(
    db: AsyncSession, *, dto: PlatformReleaseCreateDTO, actor: User
) -> PlatformRelease:
    await ensure_platform_ops_baseline(db)
    dup = (
        await db.execute(
            select(PlatformRelease).where(PlatformRelease.release_tag == dto.release_tag.strip())
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise ConflictException(f"Release tag '{dto.release_tag}' already exists.")

    impact = analyze_release_impact(
        changed_files=dto.changed_files,
        migration_revisions=dto.migration_revisions,
        destructive_migration_declared=dto.destructive_migration_declared,
    )
    rel = PlatformRelease(
        id=uuid.uuid4(),
        release_tag=dto.release_tag.strip(),
        version=dto.version.strip(),
        commit_sha=dto.commit_sha.strip(),
        branch_name=dto.branch_name.strip(),
        source_env=dto.source_env.upper(),
        target_env=dto.target_env.upper(),
        title=dto.title.strip(),
        release_notes=dto.release_notes,
        changed_files_json=impact["changed_files"],
        impacted_modules_json=impact["impacted_modules"],
        impacted_apps_json=impact["impacted_apps"],
        migration_revisions_json=impact["migration_revisions"],
        requires_migration=impact["requires_migration"],
        has_destructive_migration_risk=impact["has_destructive_migration_risk"],
        risk_level=impact["risk_level"],
        required_test_suites_json=impact["required_test_suites"],
        deployment_strategy=impact["deployment_strategy"],
        rollback_plan=impact["rollback_plan"],
        impact_summary=impact["impact_summary"],
        status=ReleaseLifecycleStatus.DEV_VERIFIED.value
        if dto.source_env.upper() == "DEV"
        else ReleaseLifecycleStatus.DRAFT.value,
        created_by_user_id=actor.id,
    )
    db.add(rel)
    _record_ops_audit(
        db,
        environment_key=rel.target_env,
        actor=actor,
        action="platform.release.created",
        resource_type="PlatformRelease",
        resource_id=str(rel.id),
        details={"release_tag": rel.release_tag, "risk_level": rel.risk_level},
    )
    await db.flush()
    return rel


async def list_releases(db: AsyncSession, *, limit: int = 50) -> list[PlatformRelease]:
    await ensure_platform_ops_baseline(db)
    return list(
        (
            await db.execute(
                select(PlatformRelease)
                .where(PlatformRelease.is_deleted.is_(False))
                .order_by(desc(PlatformRelease.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )


async def list_promotion_requests(db: AsyncSession, *, limit: int = 50) -> list[dict[str, Any]]:
    rows = list(
        (
            await db.execute(
                select(ReleasePromotionRequest)
                .order_by(desc(ReleasePromotionRequest.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    req_ids = [r.id for r in rows]
    approvals_by_req: dict[uuid.UUID, list[ReleaseApproval]] = {}
    if req_ids:
        app_rows = list(
            (
                await db.execute(
                    select(ReleaseApproval)
                    .where(ReleaseApproval.promotion_request_id.in_(req_ids))
                    .order_by(ReleaseApproval.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        for a in app_rows:
            approvals_by_req.setdefault(a.promotion_request_id, []).append(a)

    return [
        {
            "id": r.id,
            "release_id": r.release_id,
            "from_env": r.from_env,
            "to_env": r.to_env,
            "status": r.status,
            "requested_by_user_id": r.requested_by_user_id,
            "request_notes": r.request_notes,
            "change_ticket_ref": r.change_ticket_ref,
            "requires_dual_approval": r.requires_dual_approval,
            "backup_verified_before_deploy": r.backup_verified_before_deploy,
            "test_gate_passed": r.test_gate_passed,
            "test_run_ids_json": list(r.test_run_ids_json or []),
            "reviewed_by_user_id": r.reviewed_by_user_id,
            "reviewed_at": r.reviewed_at,
            "review_decision_notes": r.review_decision_notes,
            "executed_at": r.executed_at,
            "created_at": r.created_at,
            "approvals": approvals_by_req.get(r.id, []),
        }
        for r in rows
    ]


async def create_promotion_request(
    db: AsyncSession, *, dto: PromotionRequestCreateDTO, actor: User
) -> dict[str, Any]:
    await ensure_platform_ops_baseline(db)
    rel = (
        await db.execute(
            select(PlatformRelease).where(
                PlatformRelease.id == dto.release_id, PlatformRelease.is_deleted.is_(False)
            )
        )
    ).scalar_one_or_none()
    if rel is None:
        raise ResourceNotFoundException("PlatformRelease", str(dto.release_id))

    if dto.from_env == "DEV" and dto.to_env != "QA":
        raise ValidationException("DEV releases can only be promoted sequentially to QA first.")
    if dto.from_env == "QA" and dto.to_env != "PROD":
        raise ValidationException("QA promotions must target PROD.")
    if dto.to_env == "PROD" and rel.status not in (
        ReleaseLifecycleStatus.QA_APPROVED.value,
        ReleaseLifecycleStatus.DEPLOYED_QA.value,
        ReleaseLifecycleStatus.PROD_APPROVAL_PENDING.value,
    ):
        raise ValidationException(
            f"Release '{rel.release_tag}' must pass QA approval/deployment before requesting PROD promotion (current status: {rel.status})."
        )

    passed_runs_stmt = select(PlatformTestRun).where(
        PlatformTestRun.environment_key == dto.from_env,
        PlatformTestRun.status == TestRunStatus.PASSED.value,
        PlatformTestRun.release_id == rel.id,
        PlatformTestRun.commit_sha == rel.commit_sha,
        PlatformTestRun.passed_tests > 0,
        PlatformTestRun.failed_tests == 0,
        PlatformTestRun.total_tests == PlatformTestRun.passed_tests + PlatformTestRun.skipped_tests,
    )
    if dto.test_run_ids:
        passed_runs_stmt = passed_runs_stmt.where(PlatformTestRun.id.in_(dto.test_run_ids))
    passed_runs = list((await db.execute(passed_runs_stmt)).scalars().all())
    test_gate_passed = len(passed_runs) > 0

    if dto.to_env == "PROD" and not test_gate_passed:
        raise ValidationException(
            "PROD promotion blocked: at least one passing QA test run for this release is mandatory."
        )

    backup_verified = False
    if dto.to_env == "PROD":
        verified_backup = (
            await db.execute(
                select(PlatformBackupRecord)
                .where(
                    PlatformBackupRecord.environment_key == "PROD",
                    PlatformBackupRecord.status == BackupStatus.VERIFIED.value,
                )
                .order_by(desc(PlatformBackupRecord.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        backup_verified = verified_backup is not None

    req = ReleasePromotionRequest(
        id=uuid.uuid4(),
        release_id=rel.id,
        from_env=dto.from_env,
        to_env=dto.to_env,
        status=PromotionRequestStatus.PENDING.value,
        requested_by_user_id=actor.id,
        request_notes=dto.request_notes,
        change_ticket_ref=dto.change_ticket_ref,
        requires_dual_approval=dto.requires_dual_approval
        or (dto.to_env == "PROD" and rel.has_destructive_migration_risk),
        backup_verified_before_deploy=backup_verified,
        test_gate_passed=test_gate_passed,
        test_run_ids_json=[str(tr.id) for tr in passed_runs],
    )
    rel.status = (
        ReleaseLifecycleStatus.QA_APPROVAL_PENDING.value
        if dto.to_env == "QA"
        else ReleaseLifecycleStatus.PROD_APPROVAL_PENDING.value
    )
    db.add(req)
    _record_ops_audit(
        db,
        environment_key=dto.to_env,
        actor=actor,
        action="platform.promotion.requested",
        resource_type="ReleasePromotionRequest",
        resource_id=str(req.id),
        details={"from_env": dto.from_env, "to_env": dto.to_env, "release_tag": rel.release_tag},
    )
    await db.flush()
    all_reqs = await list_promotion_requests(db, limit=50)
    return next(item for item in all_reqs if item["id"] == req.id)


async def decide_promotion_request(
    db: AsyncSession,
    *,
    request_id: uuid.UUID,
    dto: PromotionDecisionDTO,
    actor: User,
) -> dict[str, Any]:
    req = (
        await db.execute(
            select(ReleasePromotionRequest).where(ReleasePromotionRequest.id == request_id)
        )
    ).scalar_one_or_none()
    if req is None:
        raise ResourceNotFoundException("ReleasePromotionRequest", str(request_id))
    if req.status != PromotionRequestStatus.PENDING.value:
        raise ConflictException(f"Promotion request is already '{req.status}'.")

    if (
        req.requires_dual_approval
        and req.requested_by_user_id == actor.id
        and dto.decision == "APPROVED"
    ):
        raise ForbiddenException(
            "Dual-approval segregation enforced: requester cannot self-approve this PROD promotion."
        )

    rel = (
        await db.execute(select(PlatformRelease).where(PlatformRelease.id == req.release_id))
    ).scalar_one()
    role = getattr(actor, "platform_role", None) or PlatformAdminRole.SUPER_ADMIN.value

    if dto.decision == "APPROVED":
        if req.to_env == "PROD" and not req.test_gate_passed:
            raise ValidationException("Cannot approve PROD promotion without passing QA tests.")
        req.status = PromotionRequestStatus.APPROVED.value
        rel.status = (
            ReleaseLifecycleStatus.QA_APPROVED.value
            if req.to_env == "QA"
            else ReleaseLifecycleStatus.PROD_APPROVED.value
        )
    else:
        req.status = PromotionRequestStatus.REJECTED.value
        rel.status = ReleaseLifecycleStatus.REJECTED.value

    now = datetime.now(timezone.utc)
    req.reviewed_by_user_id = actor.id
    req.reviewed_at = now
    req.review_decision_notes = dto.comment

    db.add(
        ReleaseApproval(
            id=uuid.uuid4(),
            promotion_request_id=req.id,
            release_id=rel.id,
            target_env=req.to_env,
            approver_user_id=actor.id,
            approver_role=role,
            decision=dto.decision,
            comment=dto.comment,
            checklist_json=dto.checklist,
        )
    )
    _record_ops_audit(
        db,
        environment_key=req.to_env,
        actor=actor,
        action=f"platform.promotion.{dto.decision.lower()}",
        resource_type="ReleasePromotionRequest",
        resource_id=str(req.id),
        details={"release_tag": rel.release_tag, "decision": dto.decision},
    )
    await db.flush()
    all_reqs = await list_promotion_requests(db, limit=50)
    return next(item for item in all_reqs if item["id"] == req.id)


async def _dispatch_github_workflow(
    *, workflow_file: str, ref_branch: str, inputs: dict[str, str]
) -> tuple[bool, str | None]:
    settings = get_settings()
    if not settings.GITHUB_DISPATCH_REPO or not settings.GITHUB_WORKFLOW_DISPATCH_TOKEN:
        return False, None
    url = (
        f"https://api.github.com/repos/{settings.GITHUB_DISPATCH_REPO}"
        f"/actions/workflows/{workflow_file}/dispatches"
    )
    headers = {
        "Authorization": f"Bearer {settings.GITHUB_WORKFLOW_DISPATCH_TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                url, headers=headers, json={"ref": ref_branch, "inputs": inputs}
            )
            if 200 <= resp.status_code < 300:
                return True, f"https://github.com/{settings.GITHUB_DISPATCH_REPO}/actions"
    except Exception as exc:
        logger.warning(f"GitHub workflow dispatch skipped/failed: {exc}")
    return False, None


async def trigger_deployment(
    db: AsyncSession, *, dto: DeploymentTriggerDTO, actor: User
) -> PlatformDeployment:
    await ensure_platform_ops_baseline(db)
    env = (
        await db.execute(
            select(PlatformEnvironment).where(
                PlatformEnvironment.env_key == dto.environment_key,
                PlatformEnvironment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if env is None:
        raise ResourceNotFoundException("PlatformEnvironment", dto.environment_key)
    if env.is_deployment_locked:
        raise ConflictException(f"Environment '{env.env_key}' deployment lock is currently active.")

    rel = (
        await db.execute(
            select(PlatformRelease).where(
                PlatformRelease.id == dto.release_id, PlatformRelease.is_deleted.is_(False)
            )
        )
    ).scalar_one_or_none()
    if rel is None:
        raise ResourceNotFoundException("PlatformRelease", str(dto.release_id))

    promo: ReleasePromotionRequest | None = None
    if env.requires_manual_approval or env.env_key in ("QA", "PROD"):
        if dto.promotion_request_id is not None:
            promo = (
                await db.execute(
                    select(ReleasePromotionRequest).where(
                        ReleasePromotionRequest.id == dto.promotion_request_id,
                        ReleasePromotionRequest.release_id == rel.id,
                        ReleasePromotionRequest.to_env == env.env_key,
                    )
                )
            ).scalar_one_or_none()
        else:
            promo = (
                await db.execute(
                    select(ReleasePromotionRequest)
                    .where(
                        ReleasePromotionRequest.release_id == rel.id,
                        ReleasePromotionRequest.to_env == env.env_key,
                        ReleasePromotionRequest.status == PromotionRequestStatus.APPROVED.value,
                    )
                    .order_by(desc(ReleasePromotionRequest.created_at))
                    .limit(1)
                )
            ).scalar_one_or_none()

        if promo is None or promo.status != PromotionRequestStatus.APPROVED.value:
            raise ValidationException(
                f"Deployment to {env.env_key} blocked: an APPROVED promotion request is required before deployment."
            )

    if env.env_key == "PROD" and rel.requires_migration:
        if dto.pre_deploy_backup_id is None:
            raise ValidationException(
                "PROD deployment with schema migrations requires a verified pre-deploy backup ID."
            )
        backup = (
            await db.execute(
                select(PlatformBackupRecord).where(
                    PlatformBackupRecord.id == dto.pre_deploy_backup_id,
                    PlatformBackupRecord.environment_key == "PROD",
                    PlatformBackupRecord.status == BackupStatus.VERIFIED.value,
                )
            )
        ).scalar_one_or_none()
        if backup is None:
            raise ValidationException("Provided pre_deploy_backup_id is not VERIFIED for PROD.")

    now = datetime.now(timezone.utc)
    steps: list[dict[str, Any]] = [
        {"step": "verify_release_manifest_and_sha", "status": "PASSED", "detail": rel.commit_sha},
        {
            "step": "verify_approval_and_test_gate",
            "status": "PASSED",
            "detail": f"Promotion approved: {promo.id if promo else 'DEV direct'}",
        },
        {
            "step": "deployment_strategy_selected",
            "status": "PASSED",
            "detail": rel.deployment_strategy,
        },
    ]
    dispatched = False
    ext_url: str | None = None
    if dto.dispatch_github_workflow:
        wf = {
            "DEV": "deploy-dev.yml",
            "QA": "promote-qa.yml",
            "PROD": "deploy-prod.yml",
        }[env.env_key]
        dispatched, ext_url = await _dispatch_github_workflow(
            workflow_file=wf,
            ref_branch=env.branch_name,
            inputs={"release_tag": rel.release_tag, "commit_sha": rel.commit_sha},
        )
        steps.append(
            {
                "step": "github_actions_workflow_dispatch",
                "status": "DISPATCHED" if dispatched else "BLOCKED",
                "detail": ext_url
                or "GITHUB_DISPATCH_REPO / token not configured; recorded locally.",
            }
        )

    dep = PlatformDeployment(
        id=uuid.uuid4(),
        environment_key=env.env_key,
        release_id=rel.id,
        promotion_request_id=promo.id if promo else None,
        deployment_type=dto.deployment_type,
        status=DeploymentStatus.DISPATCHED.value if dispatched else DeploymentStatus.QUEUED.value,
        commit_sha=rel.commit_sha,
        triggered_by_user_id=actor.id,
        trigger_source="GITHUB_ACTIONS" if dispatched else "ADMIN_CONSOLE",
        pre_deploy_backup_id=dto.pre_deploy_backup_id,
        steps_log_json=steps,
        external_run_url=ext_url,
        started_at=now,
        completed_at=None,
    )

    db.add(dep)
    _record_ops_audit(
        db,
        environment_key=env.env_key,
        actor=actor,
        action="platform.deployment.requested",
        resource_type="PlatformDeployment",
        resource_id=str(dep.id),
        details={
            "release_tag": rel.release_tag,
            "commit_sha": rel.commit_sha,
            "dispatched": dispatched,
        },
    )
    await db.flush()
    return dep


async def trigger_rollback(
    db: AsyncSession, *, dto: RollbackTriggerDTO, actor: User
) -> PlatformDeployment:
    await ensure_platform_ops_baseline(db)
    if dto.environment_key == "PROD" and dto.confirmation_phrase != "ROLLBACK-PROD":
        raise ValidationException(
            "PROD rollback requires exact confirmation_phrase='ROLLBACK-PROD'."
        )
    env = (
        await db.execute(
            select(PlatformEnvironment).where(
                PlatformEnvironment.env_key == dto.environment_key,
                PlatformEnvironment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if env is None:
        raise ResourceNotFoundException("PlatformEnvironment", dto.environment_key)

    target_rel = (
        await db.execute(select(PlatformRelease).where(PlatformRelease.id == dto.target_release_id))
    ).scalar_one_or_none()
    if target_rel is None:
        raise ResourceNotFoundException("PlatformRelease", str(dto.target_release_id))

    if dto.backup_id is not None:
        backup = (
            await db.execute(
                select(PlatformBackupRecord).where(PlatformBackupRecord.id == dto.backup_id)
            )
        ).scalar_one_or_none()
        if backup is None:
            raise ResourceNotFoundException("PlatformBackupRecord", str(dto.backup_id))
        if backup.environment_key != env.env_key or backup.status != BackupStatus.VERIFIED.value:
            raise ValidationException(
                "Rollback requires a VERIFIED backup for the target environment."
            )

    prev_dep = (
        await db.execute(
            select(PlatformDeployment)
            .where(PlatformDeployment.environment_key == env.env_key)
            .order_by(desc(PlatformDeployment.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    dep = PlatformDeployment(
        id=uuid.uuid4(),
        environment_key=env.env_key,
        release_id=target_rel.id,
        deployment_type=DeploymentType.ROLLBACK.value,
        status=DeploymentStatus.QUEUED.value,
        commit_sha=target_rel.commit_sha,
        triggered_by_user_id=actor.id,
        trigger_source="ADMIN_CONSOLE",
        pre_deploy_backup_id=dto.backup_id,
        rollback_from_deployment_id=prev_dep.id if prev_dep else None,
        steps_log_json=[
            {
                "step": "pin_previous_release_sha",
                "status": "PASSED",
                "detail": target_rel.commit_sha,
            },
            {"step": "rollback_reason_recorded", "status": "PASSED", "detail": dto.reason},
            {
                "step": "restore_execution",
                "status": "BLOCKED",
                "detail": "Awaiting a configured restore executor and verified completion evidence.",
            },
        ],
        started_at=datetime.now(timezone.utc),
        completed_at=None,
    )

    db.add(dep)
    _record_ops_audit(
        db,
        environment_key=env.env_key,
        actor=actor,
        action="platform.rollback.requested",
        resource_type="PlatformDeployment",
        resource_id=str(dep.id),
        details={"target_release_tag": target_rel.release_tag, "reason": dto.reason},
    )
    await db.flush()
    return dep


async def list_deployments(
    db: AsyncSession, *, environment_key: str | None = None, limit: int = 50
) -> list[PlatformDeployment]:
    stmt = select(PlatformDeployment).order_by(desc(PlatformDeployment.created_at)).limit(limit)
    if environment_key:
        stmt = stmt.where(PlatformDeployment.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


async def create_backup_record(
    db: AsyncSession, *, dto: BackupCreateDTO, actor: User
) -> PlatformBackupRecord:
    now = datetime.now(timezone.utc)
    rec = PlatformBackupRecord(
        id=uuid.uuid4(),
        environment_key=dto.environment_key,
        backup_label=dto.backup_label.strip(),
        backup_type=dto.backup_type,
        storage_location=dto.storage_location.strip(),
        file_size_bytes=dto.file_size_bytes,
        checksum_sha256=dto.checksum_sha256,
        alembic_revision=dto.alembic_revision,
        status=BackupStatus.VERIFIED.value if dto.mark_verified else BackupStatus.CREATED.value,
        created_by_user_id=actor.id,
        verified_at=now if dto.mark_verified else None,
        notes=dto.notes,
    )
    db.add(rec)
    _record_ops_audit(
        db,
        environment_key=dto.environment_key,
        actor=actor,
        action="platform.backup.recorded",
        resource_type="PlatformBackupRecord",
        resource_id=str(rec.id),
        details={"backup_label": rec.backup_label, "status": rec.status},
    )
    await db.flush()
    return rec


async def list_backup_records(
    db: AsyncSession, *, environment_key: str | None = None, limit: int = 50
) -> list[PlatformBackupRecord]:
    stmt = select(PlatformBackupRecord).order_by(desc(PlatformBackupRecord.created_at)).limit(limit)
    if environment_key:
        stmt = stmt.where(PlatformBackupRecord.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


async def create_test_run_record(
    db: AsyncSession, *, dto: TestRunCreateDTO, actor: User
) -> PlatformTestRun:
    now = datetime.now(timezone.utc)
    run = PlatformTestRun(
        id=uuid.uuid4(),
        environment_key=dto.environment_key,
        release_id=dto.release_id,
        suite_key=dto.suite_key,
        trigger_type=dto.trigger_type,
        status=dto.status,
        total_tests=dto.total_tests,
        passed_tests=dto.passed_tests,
        failed_tests=dto.failed_tests,
        skipped_tests=dto.skipped_tests,
        duration_seconds=dto.duration_seconds,
        commit_sha=dto.commit_sha,
        report_path=dto.report_path,
        summary_json=dto.summary_json,
        triggered_by_user_id=actor.id,
        completed_at=now if dto.status != TestRunStatus.RUNNING.value else None,
    )
    db.add(run)
    _record_ops_audit(
        db,
        environment_key=dto.environment_key,
        actor=actor,
        action="platform.test_run.recorded",
        resource_type="PlatformTestRun",
        resource_id=str(run.id),
        details={"suite_key": run.suite_key, "status": run.status},
    )
    await db.flush()
    return run


async def list_test_runs(
    db: AsyncSession, *, environment_key: str | None = None, limit: int = 50
) -> dict[str, Any]:
    stmt = select(PlatformTestRun).order_by(desc(PlatformTestRun.created_at)).limit(limit)
    if environment_key:
        stmt = stmt.where(PlatformTestRun.environment_key == environment_key.upper())
    runs = list((await db.execute(stmt)).scalars().all())
    return {"catalog": list(TEST_SUITE_CATALOG), "runs": runs}


async def get_monitoring_telemetry(db: AsyncSession) -> dict[str, Any]:
    """Real infrastructure, queue depth, domain error rate & alert telemetry."""
    settings = get_settings()
    db_t0 = time.monotonic()
    db_ok = False
    try:
        db_ok = (await db.execute(text("SELECT 1"))).scalar() == 1
    except Exception:
        db_ok = False
    db_ms = round((time.monotonic() - db_t0) * 1000, 2)

    redis_ok = False
    redis_ms = 0.0
    queue_depths: dict[str, int] = {"default": 0, "publishing": 0, "ai_gen": 0, "sync": 0}
    try:
        r0 = time.monotonic()
        redis_client = get_redis_client()
        redis_ok = bool(await redis_client.ping())
        for q_name in queue_depths:
            queue_depths[q_name] = int(await redis_client.llen(q_name))
        redis_ms = round((time.monotonic() - r0) * 1000, 2)
    except Exception as exc:
        logger.debug(f"Redis monitoring probe fallback: {exc}")

    publishing_stats = await publishing_service.get_admin_publishing_summary(db)
    inbox_stats = await inbox_service.get_admin_inbox_summary(db)
    integrations_stats = await integrations_service.get_admin_integrations_summary(db)
    alerts = list(
        (
            await db.execute(
                select(PlatformMonitoringAlert)
                .order_by(desc(PlatformMonitoringAlert.created_at))
                .limit(50)
            )
        )
        .scalars()
        .all()
    )

    return {
        "environment": settings.ENVIRONMENT,
        "environment_tier": settings.normalized_env_tier,
        "probes": {
            "postgresql": {"healthy": db_ok, "latency_ms": db_ms},
            "redis": {"healthy": redis_ok, "latency_ms": redis_ms},
        },
        "celery_queues": queue_depths,
        "publishing_health": publishing_stats,
        "inbox_health": inbox_stats,
        "integrations_health": {
            "total_connections": integrations_stats["total_connections"],
            "connected_connections": integrations_stats["connected_connections"],
            "attention_connections": integrations_stats["attention_connections"],
            "failed_webhook_events": integrations_stats["failed_webhook_events"],
        },
        "open_alerts_count": sum(1 for a in alerts if a.status == AlertStatus.OPEN.value),
        "alerts": alerts,
    }


async def create_monitoring_alert(
    db: AsyncSession, *, dto: MonitoringAlertCreateDTO, actor: User
) -> PlatformMonitoringAlert:
    alert = PlatformMonitoringAlert(
        id=uuid.uuid4(),
        environment_key=dto.environment_key,
        category=dto.category.upper(),
        severity=dto.severity,
        title=dto.title.strip(),
        details_json=dto.details_json,
        status=AlertStatus.OPEN.value,
    )
    db.add(alert)
    _record_ops_audit(
        db,
        environment_key=dto.environment_key,
        actor=actor,
        action="platform.alert.created",
        resource_type="PlatformMonitoringAlert",
        resource_id=str(alert.id),
        details={"severity": alert.severity, "title": alert.title},
    )
    await db.flush()
    return alert


async def transition_monitoring_alert(
    db: AsyncSession, *, alert_id: uuid.UUID, action: str, actor: User
) -> PlatformMonitoringAlert:
    alert = (
        await db.execute(
            select(PlatformMonitoringAlert).where(PlatformMonitoringAlert.id == alert_id)
        )
    ).scalar_one_or_none()
    if alert is None:
        raise ResourceNotFoundException("PlatformMonitoringAlert", str(alert_id))
    now = datetime.now(timezone.utc)
    if action == "acknowledge":
        alert.status = AlertStatus.ACKNOWLEDGED.value
        alert.acknowledged_by_user_id = actor.id
        alert.acknowledged_at = now
    elif action == "resolve":
        alert.status = AlertStatus.RESOLVED.value
        alert.resolved_by_user_id = actor.id
        alert.resolved_at = now
    else:
        raise ValidationException(f"Unsupported alert transition '{action}'.")
    await db.flush()
    return alert


async def list_feature_flags(
    db: AsyncSession, *, environment_key: str | None = None
) -> list[PlatformFeatureFlag]:
    await ensure_platform_ops_baseline(db)
    stmt = select(PlatformFeatureFlag).order_by(
        PlatformFeatureFlag.environment_key.asc(), PlatformFeatureFlag.flag_key.asc()
    )
    if environment_key:
        stmt = stmt.where(PlatformFeatureFlag.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


async def upsert_feature_flag(
    db: AsyncSession, *, dto: FeatureFlagUpsertDTO, actor: User
) -> PlatformFeatureFlag:
    flag = (
        await db.execute(
            select(PlatformFeatureFlag).where(
                PlatformFeatureFlag.flag_key == dto.flag_key.strip(),
                PlatformFeatureFlag.environment_key == dto.environment_key,
            )
        )
    ).scalar_one_or_none()
    if flag is None:
        flag = PlatformFeatureFlag(
            id=uuid.uuid4(),
            flag_key=dto.flag_key.strip(),
            environment_key=dto.environment_key,
            display_name=dto.display_name.strip(),
            description=dto.description,
            is_enabled=dto.is_enabled,
            rollout_percentage=dto.rollout_percentage,
            config_json=dto.config_json,
            updated_by_user_id=actor.id,
        )
        db.add(flag)
    else:
        flag.display_name = dto.display_name.strip()
        flag.description = dto.description
        flag.is_enabled = dto.is_enabled
        flag.rollout_percentage = dto.rollout_percentage
        flag.config_json = dto.config_json
        flag.updated_by_user_id = actor.id
    _record_ops_audit(
        db,
        environment_key=dto.environment_key,
        actor=actor,
        action="platform.feature_flag.upserted",
        resource_type="PlatformFeatureFlag",
        resource_id=f"{dto.environment_key}:{dto.flag_key}",
        details={"is_enabled": dto.is_enabled, "rollout_percentage": dto.rollout_percentage},
    )
    await db.flush()
    return flag


async def get_admin_platform_overview(db: AsyncSession) -> dict[str, Any]:
    """Composite Platform Control Center Overview aggregating real domain telemetry cleanly."""
    await ensure_platform_ops_baseline(db)
    settings = get_settings()
    tenancy = await tenancy_service.get_admin_tenancy_summary(db)
    billing = await billing_service.get_admin_billing_summary(db)
    businesses = await business_service.get_admin_business_summary(db)
    integrations = await integrations_service.get_admin_integrations_summary(db)
    publishing = await publishing_service.get_admin_publishing_summary(db)
    approvals = await approvals_service.get_admin_approvals_summary(db)
    inbox = await inbox_service.get_admin_inbox_summary(db)
    ai = await ai_service.get_admin_ai_overview(db)
    users = await identity_service.get_platform_users_overview(db, limit=1, offset=0)

    envs = await list_environments(db)
    pending_promotions = int(
        (
            await db.execute(
                select(func.count(ReleasePromotionRequest.id)).where(
                    ReleasePromotionRequest.status == PromotionRequestStatus.PENDING.value
                )
            )
        ).scalar()
        or 0
    )
    open_alerts = int(
        (
            await db.execute(
                select(func.count(PlatformMonitoringAlert.id)).where(
                    PlatformMonitoringAlert.status == AlertStatus.OPEN.value
                )
            )
        ).scalar()
        or 0
    )

    return {
        "environment": settings.ENVIRONMENT,
        "environment_tier": settings.normalized_env_tier,
        "app_version": settings.APP_VERSION,
        "commit_sha": settings.APP_COMMIT_SHA,
        "sandbox_mode": bool(settings.ENABLE_SANDBOX_MODE),
        "users": {
            "total_users": users["total_users"],
            "active_users": users["active_users"],
            "platform_admins": users["platform_admins"],
        },
        "tenancy": tenancy,
        "businesses": businesses,
        "billing": billing,
        "integrations": {
            "total_providers": integrations["total_providers"],
            "total_connections": integrations["total_connections"],
            "connected_connections": integrations["connected_connections"],
            "attention_connections": integrations["attention_connections"],
            "failed_webhook_events": integrations["failed_webhook_events"],
        },
        "content_and_engagement": {
            "publishing": publishing,
            "approvals": approvals,
            "inbox": inbox,
        },
        "ai_totals": ai["platform_usage_totals"],
        "release_governance": {
            "pending_promotions": pending_promotions,
            "open_alerts": open_alerts,
            "environments": [
                {
                    "env_key": e.env_key,
                    "current_version": e.current_version,
                    "current_commit_sha": e.current_commit_sha,
                    "sandbox_mode_enabled": e.sandbox_mode_enabled,
                    "is_deployment_locked": e.is_deployment_locked,
                    "last_deployed_at": e.last_deployed_at.isoformat()
                    if e.last_deployed_at
                    else None,
                }
                for e in envs
            ],
        },
    }


async def list_platform_ops_audit_logs(
    db: AsyncSession, *, environment_key: str | None = None, limit: int = 100
) -> list[PlatformOpsAuditLog]:
    stmt = select(PlatformOpsAuditLog).order_by(desc(PlatformOpsAuditLog.created_at)).limit(limit)
    if environment_key:
        stmt = stmt.where(PlatformOpsAuditLog.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


# ── Tenant Support Tickets (PostgreSQL FORCE RLS) ─────────────────────────────


async def create_support_ticket(
    db: AsyncSession, *, tenant_context: TenantContext, dto: SupportTicketCreateDTO
) -> PlatformSupportTicket:
    if not tenant_context.has_permission(Permission.SUPPORT_MANAGE.value):
        from app.core.authorization import PermissionDeniedException

        raise PermissionDeniedException(Permission.SUPPORT_MANAGE.value)
    settings = get_settings()
    ticket = PlatformSupportTicket(
        id=uuid.uuid4(),
        organization_id=tenant_context.organization.id,
        ticket_number=f"TKT-{secrets.token_hex(3).upper()}",
        environment_key=settings.normalized_env_tier,
        subject=dto.subject.strip(),
        category=dto.category.upper(),
        priority=dto.priority,
        status=SupportTicketStatus.OPEN.value,
        description=dto.description.strip(),
        related_module=getattr(dto, "related_module", None),
        diagnostics_snapshot_json=dto.diagnostics_snapshot_json,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(ticket)
    await db.flush()
    return ticket


async def list_tenant_support_tickets(
    db: AsyncSession, *, tenant_context: TenantContext, limit: int = 50
) -> list[PlatformSupportTicket]:
    if not tenant_context.has_permission(Permission.SUPPORT_VIEW.value):
        from app.core.authorization import PermissionDeniedException

        raise PermissionDeniedException(Permission.SUPPORT_VIEW.value)
    return list(
        (
            await db.execute(
                select(PlatformSupportTicket)
                .where(
                    PlatformSupportTicket.organization_id == tenant_context.organization.id,
                    PlatformSupportTicket.is_deleted.is_(False),
                )
                .order_by(desc(PlatformSupportTicket.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )


async def admin_list_support_tickets(
    db: AsyncSession, *, organization_id: uuid.UUID | None = None, limit: int = 100
) -> list[PlatformSupportTicket]:
    if organization_id is not None:
        await db.execute(
            text("SELECT set_config('app.current_organization_id', :org_id, true);"),
            {"org_id": str(organization_id)},
        )
        return list(
            (
                await db.execute(
                    select(PlatformSupportTicket)
                    .where(
                        PlatformSupportTicket.organization_id == organization_id,
                        PlatformSupportTicket.is_deleted.is_(False),
                    )
                    .order_by(desc(PlatformSupportTicket.created_at))
                    .limit(limit)
                )
            )
            .scalars()
            .all()
        )
    orgs = await tenancy_service.list_all_organizations(db)
    results: list[PlatformSupportTicket] = []
    for org in orgs:
        await db.execute(
            text("SELECT set_config('app.current_organization_id', :org_id, true);"),
            {"org_id": str(org.id)},
        )
        rows = list(
            (
                await db.execute(
                    select(PlatformSupportTicket)
                    .where(
                        PlatformSupportTicket.organization_id == org.id,
                        PlatformSupportTicket.is_deleted.is_(False),
                    )
                    .order_by(desc(PlatformSupportTicket.created_at))
                    .limit(20)
                )
            )
            .scalars()
            .all()
        )
        results.extend(rows)
    results.sort(key=lambda t: t.created_at, reverse=True)
    return results[:limit]


async def admin_update_support_ticket(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    dto: SupportTicketAdminUpdateDTO,
    actor: User,
) -> PlatformSupportTicket:
    await db.execute(
        text("SELECT set_config('app.current_organization_id', :org_id, true);"),
        {"org_id": str(organization_id)},
    )
    ticket = (
        await db.execute(
            select(PlatformSupportTicket).where(
                PlatformSupportTicket.id == ticket_id,
                PlatformSupportTicket.organization_id == organization_id,
                PlatformSupportTicket.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if ticket is None:
        raise ResourceNotFoundException("PlatformSupportTicket", str(ticket_id))
    now = datetime.now(timezone.utc)
    if dto.status is not None:
        if (
            ticket.status in (SupportTicketStatus.RESOLVED.value, SupportTicketStatus.CLOSED.value)
            and dto.status == SupportTicketStatus.OPEN.value
        ):
            ticket.reopened_count = int(getattr(ticket, "reopened_count", 0) or 0) + 1
        ticket.status = dto.status
        if dto.status == SupportTicketStatus.RESOLVED.value and ticket.resolved_at is None:
            ticket.resolved_at = now
        if dto.status == SupportTicketStatus.CLOSED.value and ticket.closed_at is None:
            ticket.closed_at = now
        if (
            dto.status
            in (SupportTicketStatus.IN_PROGRESS.value, SupportTicketStatus.WAITING_CUSTOMER.value)
            and ticket.first_responded_at is None
        ):
            ticket.first_responded_at = now
    if dto.priority is not None:
        ticket.priority = dto.priority
    if getattr(dto, "related_incident_id", None) is not None:
        ticket.related_incident_id = dto.related_incident_id
    if dto.resolution_notes is not None:
        ticket.resolution_notes = dto.resolution_notes
    ticket.assigned_admin_user_id = getattr(dto, "assigned_admin_user_id", None) or actor.id
    _record_ops_audit(
        db,
        environment_key=ticket.environment_key,
        actor=actor,
        action="platform.support_ticket.updated",
        resource_type="PlatformSupportTicket",
        resource_id=str(ticket.id),
        details={"status": ticket.status, "organization_id": str(organization_id)},
    )
    await db.flush()
    return ticket


# ── Customer & Agency Operational Dashboards ──────────────────────────────────


async def get_customer_dashboard_summary(
    db: AsyncSession, *, tenant_context: TenantContext, business_id: uuid.UUID | None = None
) -> dict[str, Any]:
    """Composite operational dashboard for Business Customer & Workspace teams."""
    org = tenant_context.organization
    raw_businesses = await business_service.list_businesses(db, org.id)
    businesses = (
        list(raw_businesses[0]) if isinstance(raw_businesses, tuple) else list(raw_businesses)
    )
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed = {str(b) for b in tenant_context.restricted_business_ids}
        businesses = [b for b in businesses if str(b.id) in allowed]

    pub_metrics = await publishing_service.get_org_publishing_dashboard_metrics(
        db, organization_id=org.id
    )
    appr_metrics = await approvals_service.get_org_approvals_dashboard_metrics(
        db, organization_id=org.id, user_id=tenant_context.user.id
    )
    inbox_metrics = await inbox_service.get_org_inbox_dashboard_metrics(db, organization_id=org.id)
    conn_overview = await integrations_service.get_connections_overview(
        db, tenant_context=tenant_context, business_id=business_id
    )
    ai_usage = await ai_service.get_usage_summary(
        db, tenant_context=tenant_context, business_id=business_id, days=30
    )
    sub = await billing_service.get_tenant_subscription(db, org.id)
    usage_summary = None
    if sub is not None:
        try:
            usage_summary = await billing_service.get_usage_summary(db, org.id)
        except Exception:
            usage_summary = None

    return {
        "organization": {
            "id": str(org.id),
            "name": org.name,
            "org_type": org.org_type,
            "status": org.status,
            "role": tenant_context.role,
        },
        "businesses_count": len(businesses),
        "businesses": [
            {
                "id": str(b.id),
                "name": b.name,
                "status": b.status.value if hasattr(b.status, "value") else str(b.status),
                "verification_status": (
                    b.verification_status.value
                    if hasattr(b.verification_status, "value")
                    else str(b.verification_status)
                ),
            }
            for b in businesses[:10]
        ],
        "connections_summary": conn_overview["summary"],
        "publishing": pub_metrics,
        "approvals": appr_metrics,
        "inbox": inbox_metrics,
        "ai_usage": {
            "total_requests": ai_usage.get("total_requests", 0),
            "total_tokens": ai_usage.get("total_tokens", 0),
            "total_images": ai_usage.get("total_images", ai_usage.get("image_count", 0)),
        },
        "subscription": {
            "has_active_subscription": sub is not None,
            "status": (sub.status.value if hasattr(sub.status, "value") else str(sub.status))
            if sub
            else "NONE",
            "plan_name": sub.plan.name if sub and sub.plan else None,
            "usage_items_count": len(usage_summary.get("items", []))
            if isinstance(usage_summary, dict)
            else 0,
        },
    }


async def get_agency_dashboard_summary(
    db: AsyncSession, *, tenant_context: TenantContext
) -> dict[str, Any]:
    """Composite Multi-Client Agency Portfolio Dashboard respecting delegated permissions."""
    org = tenant_context.organization
    if org.org_type != "AGENCY":
        return {
            "is_agency_org": False,
            "organization_id": str(org.id),
            "organization_name": org.name,
            "clients": [],
            "portfolio_totals": {"total_clients": 0},
        }
    rels = await tenancy_service.list_agency_clients(db, org.id)
    clients: list[dict[str, Any]] = []
    for rel in rels:
        try:
            client_org = await tenancy_service.get_organization_by_id(db, rel.client_org_id)
        except Exception:
            continue
        clients.append(
            {
                "relationship_id": str(rel.id),
                "client_org_id": str(client_org.id),
                "client_org_name": client_org.name,
                "relationship_status": rel.status,
                "granted_permissions": list(rel.granted_permissions or []),
                "restricted_business_ids": [str(b) for b in (rel.restricted_business_ids or [])],
            }
        )
    return {
        "is_agency_org": True,
        "organization_id": str(org.id),
        "organization_name": org.name,
        "clients": clients,
        "portfolio_totals": {
            "total_clients": len(clients),
            "active_clients": sum(1 for c in clients if c["relationship_status"] == "ACTIVE"),
        },
    }
