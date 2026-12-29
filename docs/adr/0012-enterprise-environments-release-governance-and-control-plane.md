# ADR-0012: Enterprise Three-Environment Isolation, Release Governance, Unified Control Plane & Mobile Foundation

**Status:** Accepted  
**Date:** 2026-11-28  
**Scope:** Prompt 31 — Enterprise Environment Management, CI/CD, Release Governance & Platform Control Center

## Context
As the SocionAI platform expanded across authentication, multi-tenancy, billing, business management, 10 social/analytics integrations, AI Creative Studio, Omnichannel Publishing, Content Approvals, and Unified Social Inbox, the engineering platform lacked strict three-environment (`DEV`/`QA`/`PROD`) runtime separation, GitHub Actions CI/CD release pipelines, approval-gated environment promotions, change-impact analysis, unified Admin/Customer/Agency operational dashboards, live Admin AI provider key vault management, centralized Connected Social Accounts discovery, and an initialized mobile client (`apps/mobile/`).

## Decision
1. **Strict DEV / QA / PROD Runtime Isolation & Validation (`config.py`, `.env.*.example`, `infrastructure/docker/docker-compose.*.yml`):**
   - Introduce explicit `qa` runtime tier alongside `development` and `production`, tracked build provenance (`APP_VERSION`, `APP_COMMIT_SHA`, `APP_RELEASE_ID`, `RELEASE_CHANNEL`), and startup contamination guards preventing `PROD` from booting with `DEBUG=true`, dev credentials, or `_dev`/`_qa` databases/buckets.
2. **Modular Monolith Control Plane (`apps/backend/app/modules/platform_ops/` & `20261125_0021`):**
   - Add 11 PostgreSQL tables covering environments, releases, promotion requests, approver checklists, pre-deploy backups, deployments/rollbacks, test runs, monitoring alerts, environment feature flags, ops audit logs, and tenant-scoped `platform_support_tickets` protected by `ENABLE + FORCE ROW LEVEL SECURITY` (`145` total RLS-enforced tables).
   - Enforce `PlatformAdminRole` (`SUPER_ADMIN`, `RELEASE_MANAGER`, `QA_APPROVER`, `PROD_APPROVER`, `OPS_ADMIN`, `SUPPORT_ADMIN`) and `PlatformPermission` RBAC matrices with mandatory dual-approval segregation on PROD promotions, QA test-gate checks, verified backup checks for PROD migrations, and explicit `ROLLBACK-PROD` confirmation guards.
   - Respect modular monolith boundaries cleanly: cross-module KPI aggregations invoke public summary helpers in `tenancy`, `billing`, `business`, `integrations`, `ai_engine`, `publishing`, `approvals`, and `inbox`.
3. **Automated GitHub Actions CI/CD & Change Impact Analysis (`.github/workflows/`, `analyzer.py`):**
   - Implement `pr-validation.yml`, `deploy-dev.yml`, `promote-qa.yml`, and `deploy-prod.yml` pairing static/unit/migration-reversibility/build/cSpell gates with CLI/API `analyze_release_impact` classification.
4. **Admin AI Vault Isolation (`ai_engine`):**
   - Extend `ai_providers` with AES-256-GCM encrypted `platform_api_key_encrypted` (`platform_api_key_masked`), `default_rate_limit_rpm`, and Admin management endpoints (`/api/v1/ai/admin/*`) strictly prioritized below tenant BYOK overrides and returning zero plaintext secrets.
5. **Cross-Portal Control Center, Connected Accounts Hub, Environment Banner & Mobile Foundation:**
   - Deliver `@socion/ui` `EnvironmentBanner`, Admin Control Center panels (`AdminOverviewPanel`, `AdminReleaseGovernancePanel`, `AdminOpsTelemetryPanel`, upgraded `AiGovernancePanel`), Customer/Agency dashboards (`CustomerDashboardPanel`, `AgencyDashboardPanel`, `ConnectedAccountsHubPanel`, `CustomerReportsAndSupportPanel`), responsive desktop/mobile navigation, and `apps/mobile/` (Expo SDK 52 + Expo Router + Zustand/SecureStore + Vitest test suite, cleanly isolated from browser `@socion/ui`).

## Consequences
- Zero unapproved deployments can reach `QA` or `PROD` through platform APIs or CI/CD workflows.
- `apps/mobile/` shares `@socion/ts-types` OpenAPI contracts directly without browser-only DOM dependencies, ready for native EAS builds across `development`, `qa`, and `production` channels (`apps/mobile/eas.json`).
