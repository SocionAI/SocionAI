"""
Automated Change Impact Analysis Engine for Release Governance (Prompt 31 Phase 7).
Maps changed file paths and Alembic revisions to affected modules, apps, migrations,
risk level, mandatory regression suites, deployment strategy, and rollback playbook.
"""

from __future__ import annotations

from typing import Any

from app.modules.platform_ops.models import ReleaseRiskLevel

_MODULE_PATH_RULES: tuple[tuple[str, str, str], ...] = (
    ("apps/backend/app/modules/identity", "identity", "CRITICAL"),
    ("apps/backend/app/core/authorization", "rbac", "CRITICAL"),
    ("apps/backend/app/core/tenancy", "tenancy_isolation", "CRITICAL"),
    ("apps/backend/app/core/security", "cryptography", "CRITICAL"),
    ("apps/backend/app/modules/tenancy", "tenancy", "HIGH"),
    ("apps/backend/app/modules/billing", "billing", "CRITICAL"),
    ("apps/backend/app/modules/business", "business", "MEDIUM"),
    ("apps/backend/app/modules/integrations/gbp", "gbp", "MEDIUM"),
    ("apps/backend/app/modules/integrations/meta", "meta", "MEDIUM"),
    ("apps/backend/app/modules/integrations/linkedin", "linkedin", "MEDIUM"),
    ("apps/backend/app/modules/integrations/x", "x", "MEDIUM"),
    ("apps/backend/app/modules/integrations/youtube", "youtube", "MEDIUM"),
    ("apps/backend/app/modules/integrations/pinterest", "pinterest", "MEDIUM"),
    ("apps/backend/app/modules/integrations/whatsapp", "whatsapp", "HIGH"),
    ("apps/backend/app/modules/integrations/google_ads", "google_ads", "HIGH"),
    ("apps/backend/app/modules/integrations/google_analytics", "google_analytics", "MEDIUM"),
    ("apps/backend/app/modules/integrations/gsc", "google_search_console", "MEDIUM"),
    ("apps/backend/app/modules/integrations", "integrations", "HIGH"),
    ("apps/backend/app/modules/ai_engine", "ai_engine", "HIGH"),
    ("apps/backend/app/modules/creative_studio", "creative_studio", "HIGH"),
    ("apps/backend/app/modules/publishing", "publishing", "HIGH"),
    ("apps/backend/app/modules/approvals", "approvals", "HIGH"),
    ("apps/backend/app/modules/inbox", "inbox", "HIGH"),
    ("apps/backend/app/modules/campaigns", "campaigns", "HIGH"),
    ("apps/backend/app/modules/crm", "crm", "HIGH"),
    ("apps/backend/app/modules/seo", "seo", "HIGH"),
    ("apps/backend/app/modules/analytics", "analytics", "HIGH"),
    ("apps/backend/app/modules/platform_ops", "platform_ops", "HIGH"),
)

_APP_PATH_RULES: tuple[tuple[str, str], ...] = (
    ("apps/backend", "backend"),
    ("apps/backend/app/core/celery_app", "worker"),
    ("apps/web-admin", "web-admin"),
    ("apps/web-customer", "web-customer"),
    ("apps/mobile", "mobile"),
    ("packages/ui", "packages/ui"),
    ("packages/ts-types", "packages/ts-types"),
    ("infrastructure", "infrastructure"),
    (".github/workflows", "ci-cd"),
)

_RISK_RANK = {
    ReleaseRiskLevel.LOW.value: 1,
    ReleaseRiskLevel.MEDIUM.value: 2,
    ReleaseRiskLevel.HIGH.value: 3,
    ReleaseRiskLevel.CRITICAL.value: 4,
}


def analyze_release_impact(
    *,
    changed_files: list[str],
    migration_revisions: list[str] | None = None,
    destructive_migration_declared: bool = False,
) -> dict[str, Any]:
    """Computes structured impact matrix, risk classification, test requirements, and rollback strategy."""
    normalized = [f.replace("\\", "/").strip() for f in changed_files if f and f.strip()]
    revs = [r.strip() for r in (migration_revisions or []) if r and r.strip()]

    impacted_modules: set[str] = set()
    impacted_apps: set[str] = set()
    detected_migrations: list[str] = list(revs)
    highest_risk = ReleaseRiskLevel.LOW.value
    required_suites: set[str] = {"backend_unit", "lint_and_typecheck"}

    for path in normalized:
        lower = path.lower()
        for prefix, app_name in _APP_PATH_RULES:
            if lower.startswith(prefix.lower()):
                impacted_apps.add(app_name)

        if "tasks.py" in lower or "celery" in lower:
            impacted_apps.add("worker")

        for prefix, mod_name, mod_risk in _MODULE_PATH_RULES:
            if lower.startswith(prefix.lower()):
                impacted_modules.add(mod_name)
                if _RISK_RANK[mod_risk] > _RISK_RANK[highest_risk]:
                    highest_risk = mod_risk

        if "apps/backend/alembic/versions/" in lower and lower.endswith(".py"):
            rev_file = path.rsplit("/", 1)[-1].removesuffix(".py")
            if rev_file not in detected_migrations:
                detected_migrations.append(rev_file)

    requires_migration = len(detected_migrations) > 0
    if requires_migration:
        impacted_modules.add("database_schema")
        required_suites.add("security_rls")
        required_suites.add("backend_integration")
        if _RISK_RANK[ReleaseRiskLevel.HIGH.value] > _RISK_RANK[highest_risk]:
            highest_risk = ReleaseRiskLevel.HIGH.value

    if destructive_migration_declared:
        highest_risk = ReleaseRiskLevel.CRITICAL.value

    if "ai_engine" in impacted_modules:
        required_suites.add("ai_fallback_and_finops")
    if "approvals" in impacted_modules or "publishing" in impacted_modules:
        required_suites.add("publishing_approval_gate")
    if "inbox" in impacted_modules or "integrations" in impacted_modules:
        required_suites.add("integration_isolation")
    if {"web-admin", "web-customer", "packages/ui", "packages/ts-types"} & impacted_apps:
        required_suites.add("frontend_unit")
        required_suites.add("playwright_e2e")
    if "mobile" in impacted_apps:
        required_suites.add("mobile_unit")
    if highest_risk in (ReleaseRiskLevel.HIGH.value, ReleaseRiskLevel.CRITICAL.value):
        required_suites.add("backend_e2e")
        required_suites.add("regression_gate")

    if destructive_migration_declared:
        strategy = "PRE_BACKUP_EXPAND_CONTRACT_MANUAL_CHECKPOINT"
    elif requires_migration:
        strategy = "BACKUP_THEN_ALEMBIC_UPGRADE_ROLLING"
    elif "worker" in impacted_apps:
        strategy = "DRAIN_WORKERS_THEN_ROLLING_RESTART"
    else:
        strategy = "ROLLING_ZERO_DOWNTIME"

    if requires_migration:
        rollback_plan = (
            "1. Stop traffic promotion on target environment. "
            "2. Run verified Alembic downgrade -1 OR restore pre-deploy pg_dump snapshot. "
            "3. Redeploy previous verified immutable release SHA container tags."
        )
    else:
        rollback_plan = (
            "1. Re-pin target environment deployment to previous verified release commit SHA. "
            "2. Restart stateless API, worker, and frontend services and verify /api/v1/health/ready."
        )

    sorted_modules = sorted(impacted_modules)
    sorted_apps = sorted(impacted_apps)
    sorted_suites = sorted(required_suites)
    summary = (
        f"Risk {highest_risk}: {len(normalized)} changed file(s) across "
        f"{len(sorted_apps)} app(s) [{', '.join(sorted_apps) or 'docs/config'}] and "
        f"{len(sorted_modules)} domain module(s) [{', '.join(sorted_modules) or 'platform'}]. "
        f"Migrations required: {'YES (' + ', '.join(detected_migrations) + ')' if requires_migration else 'NO'}."
    )

    return {
        "changed_files": normalized,
        "impacted_modules": sorted_modules,
        "impacted_apps": sorted_apps,
        "migration_revisions": detected_migrations,
        "requires_migration": requires_migration,
        "has_destructive_migration_risk": destructive_migration_declared,
        "risk_level": highest_risk,
        "required_test_suites": sorted_suites,
        "deployment_strategy": strategy,
        "rollback_plan": rollback_plan,
        "impact_summary": summary,
    }


def main() -> None:
    """CLI entrypoint for CI/CD PR change-impact analysis reporting."""
    import json
    import sys

    changed = [arg for arg in sys.argv[1:] if arg.strip()]
    result = analyze_release_impact(changed_files=changed)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
