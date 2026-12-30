"""Verification tests for Phase 3 infrastructure, CI/CD, and mobile configuration fixes."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]


def test_p1_005_and_006_prod_compose_has_partner_pgbouncer_and_limits() -> None:
    prod_compose = (REPO_ROOT / "infrastructure" / "docker" / "docker-compose.prod.yml").read_text(
        encoding="utf-8"
    )
    assert "socionai_prod_partner_portal" in prod_compose
    assert "pgbouncer:" in prod_compose
    assert "POOL_MODE: transaction" in prod_compose
    assert "dev_postgres_secret" not in prod_compose
    assert "resources:" in prod_compose


def test_p1_011_deploy_prod_has_backup_and_rollback() -> None:
    deploy_prod = (REPO_ROOT / ".github" / "workflows" / "deploy-prod.yml").read_text(
        encoding="utf-8"
    )
    assert "Automated pre-deploy PostgreSQL backup snapshot" in deploy_prod
    assert "pg_dump" in deploy_prod
    assert "Rollback PROD deployment on failure" in deploy_prod


def test_p1_007_mobile_offline_queue_uses_async_storage_and_persona_key() -> None:
    oq = (REPO_ROOT / "packages" / "mobile-core" / "src" / "offlineQueue.ts").read_text(
        encoding="utf-8"
    )
    assert "@react-native-async-storage/async-storage" in oq
    assert "socionai.mobile.offline_queue.${persona}" in oq


def test_p1_008_all_six_mobile_apps_configure_notifications_deeplinks_permissions_eas() -> None:
    apps = [
        "admin-android-app",
        "admin-ios-app",
        "customer-android-app",
        "customer-ios-app",
        "partner-android-app",
        "partner-ios-app",
    ]
    for app in apps:
        cfg = (REPO_ROOT / "apps" / app / "app.config.ts").read_text(encoding="utf-8")
        assert "expo-notifications" in cfg, f"{app} missing expo-notifications"
        assert "projectId" in cfg, f"{app} missing eas.projectId"
        if app.endswith("-ios-app"):
            assert "associatedDomains" in cfg, f"{app} missing associatedDomains"
            assert "NSCameraUsageDescription" in cfg, f"{app} missing infoPlist"
        else:
            assert "intentFilters" in cfg, f"{app} missing intentFilters"
            assert "POST_NOTIFICATIONS" in cfg, f"{app} missing Android permissions"
