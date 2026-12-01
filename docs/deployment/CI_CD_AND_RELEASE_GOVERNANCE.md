# CI/CD Pipelines & Release Governance Architecture

## Prompt 33 verification correction — November 30, 2026

The workflows below are historical scaffolding. Remote artifact delivery, exact
artifact promotion and authenticated completion verification are absent. Remote
DEV, QA and PROD workflows now fail before migrations. Missing verification URLs
are failures. Local DEV remains supported.

API deployment/rollback requests stay QUEUED, or DISPATCHED after dispatch
acceptance, without a completion timestamp. They preserve current environment,
release, promotion and backup completion state. See
[ADR-0014](../adr/0014-audit-evidence-and-release-execution-truth.md).

Promotion evidence must match release ID and commit even when selected by ID;
zero-test and failed runs do not qualify. PROD schema changes require a VERIFIED
backup. No QA or PROD deployment approval is granted by this correction.

**Document ID:** `ENG-CICD-001`  
**Effective Milestone:** Prompt 31 — Enterprise Environment Management, CI/CD & Release Governance  
**Workflows:** `.github/workflows/pr-validation.yml`, `deploy-dev.yml`, `promote-qa.yml`, `deploy-prod.yml`

---

## 1. End-to-End Delivery & Promotion Flow

```mermaid
flowchart LR
    PR["Pull Request"] --> VAL["PR Validation CI<br/>(Secret Scan, Ruff, Pytest,<br/>Alembic Rev Check, Vitest, Build, cSpell,<br/>Change Impact Analyzer)"]
    VAL -- "Merge to dev" --> DEV["DEV Auto-Deploy<br/>(deploy-dev.yml)"]
    DEV --> PROMO_QA["Promote Request DEV -> QA<br/>(Manual QA Approval Gate)"]
    PROMO_QA --> QA["Deploy QA (promote-qa.yml)<br/>E2E & Regression Validation"]
    QA --> PROMO_PROD["Promote Request QA -> PROD<br/>(QA Test Gate + Dual Approval + Pre-Deploy Backup)"]
    PROMO_PROD --> PROD["Deploy PROD (deploy-prod.yml)<br/>Immutable Commit SHA + /health/ready"]
```

---

## 2. Automated Workflows Summary

| Workflow File | Trigger | Environment | Mandatory Gates |
| :--- | :--- | :---: | :--- |
| `.github/workflows/pr-validation.yml` | PR to `dev`/`qa`/`main`, push to `dev` | CI Ephemeral | Secret scan, `ruff check`/`format`, Alembic `upgrade -> downgrade -1 -> upgrade`, Pytest, `pnpm lint`/`type-check`/`test`/`cspell`/`build`, Change Impact Analyzer |
| `.github/workflows/deploy-dev.yml` | Push to `dev` / manual dispatch | `dev` | Full `pr-validation.yml` pass, DEV Alembic migration, DEV web build & HTTP smoke probe |
| `.github/workflows/promote-qa.yml` | Manual `workflow_dispatch` (`release_tag`, `commit_sha`) | `qa` | Commit ancestry on `dev`, `environment: qa` manual approval, QA Alembic migration, QA build & health probe |
| `.github/workflows/deploy-prod.yml` | Manual `workflow_dispatch` (`release_tag`, `commit_sha`, `backup_verified`, `change_ticket_ref`) | `production` | Explicit `backup_verified=true`, dual GitHub Environment approvals (`production-approver-1` & `production-approver-2`), PROD Alembic upgrade, PROD build (`ENABLE_SANDBOX_MODE=false`), health check & rollback playbook output |

---

## 3. Automated Change Impact Analysis (`apps/backend/app/modules/platform_ops/analyzer.py`)

Every PR and every registered `PlatformRelease` automatically computes:
- `impacted_modules` & `impacted_apps` (`backend`, `worker`, `web-admin`, `web-customer`, `mobile`, `packages/ui`, `packages/ts-types`, `infrastructure`, `ci-cd`)
- `migration_revisions` detected in `apps/backend/alembic/versions/`
- `risk_level`: `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL` (elevated for `identity`, `rbac`, `tenancy_isolation`, `cryptography`, `billing`, and destructive migrations)
- `required_test_suites` (dynamically adds `security_rls`, `ai_fallback_and_finops`, `publishing_approval_gate`, `integration_isolation`, `playwright_e2e`, `mobile_unit`, `backend_e2e`, `regression_gate`)
- `deployment_strategy` (`ROLLING_ZERO_DOWNTIME`, `DRAIN_WORKERS_THEN_ROLLING_RESTART`, `BACKUP_THEN_ALEMBIC_UPGRADE_ROLLING`, or `PRE_BACKUP_EXPAND_CONTRACT_MANUAL_CHECKPOINT`)
- `rollback_plan` tailored to whether database migrations are involved

Run standalone CLI check locally or in CI:
```bash
PYTHONPATH=apps/backend uv run python -m app.modules.platform_ops.analyzer apps/backend/app/modules/platform_ops/router.py
```

---

## 4. Platform Admin Roles & Segregation of Duties

Defined in [`apps/backend/app/core/authorization.py`](file:///d:/scratch/Social_Media_Tool/apps/backend/app/core/authorization.py):
- `SUPER_ADMIN`: Full access across all `PlatformPermission` capabilities.
- `RELEASE_MANAGER`: Create release manifests, compute impact, request promotions, execute non-locked deploys/rollbacks, view/record tests.
- `QA_APPROVER`: Grant `platform:release_approve_qa` and run test gates. Cannot approve `PROD`.
- `PROD_APPROVER`: Grant `platform:release_approve_prod` and execute PROD deploy/rollback. On dual-approval promotions, **requester cannot self-approve** (`requested_by_user_id != actor.id`).
- `OPS_ADMIN`: Manage environments, deployment locks, feature flags, monitoring alerts, backups, and Admin AI provider vault settings.
- `SUPPORT_ADMIN`: View platform telemetry and triage customer support diagnostic cases across tenants.
