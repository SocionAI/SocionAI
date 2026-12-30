# DEPLOYMENT READINESS REPORT (DEV / QA / PROD)

## 1. Environment Isolation & Configuration Matrix

| Dimension | Local / DEV | QA / Staging | Production (PROD) |
|---|---|---|---|
| **Env Template** | `.env.dev.example` / `.env` | `.env.qa.example` | `.env.production.example` |
| **Compose File** | `infrastructure/docker/docker-compose.dev.yml` | `infrastructure/docker/docker-compose.qa.yml` | `infrastructure/docker/docker-compose.prod.yml` |
| **Sandbox Mode** | `ENABLE_SANDBOX_MODE=true` | `ENABLE_SANDBOX_MODE=true` | `ENABLE_SANDBOX_MODE=false` |
| **DB Role Safety** | `socion_ai` (unprivileged, no `BYPASSRLS`) | `socion_ai` required | `socion_ai` required |
| **CI/CD Workflow** | `.github/workflows/deploy-dev.yml` | `.github/workflows/promote-qa.yml` | `.github/workflows/deploy-prod.yml` |
| **Current State** | **READY & VERIFIED (Local)** | **SECRET-GATED (Multi-Target Ready)** | **SECRET-GATED (Multi-Target Ready)** |

---

## 2. Windows-Native & `enterprise.ps1` Verification

- **PowerShell 5.1 / 7+ Compatibility:** Verified (`103/103` cases pass in `Test-EnterpriseOperations.ps1`; `0` AST syntax errors in `validate_infrastructure.ps1`).
- **Non-Docker Native Support:** `enterprise.ps1` supports `-Action start` with native apps + existing native infra or `-DockerInfra` (infra in Docker, apps native), plus `-DockerAll` (currently active and healthy across all 9 containers).
- **Safety Guards Verified:**
  - Rejects wrong-environment files, missing target configuration, live-provider mode in local DEV, unsupported ports, and remote DB/Redis/S3 endpoints.
  - Process tracking verifies executable path + creation time before stopping processes.
  - `deploy` and `rollback` fail closed (`BLOCKED`) when remote delivery/restore executors are absent.

---

## 3. Release Governance, Backup & Disaster Recovery

- **Approval Gates:** `promote-qa.yml` has a manual `qa` environment gate; `deploy-prod.yml` has `production-approver-1` and `production-approver-2` dual approval gates plus `backup_verified=true` input.
- **Why QA & PROD Remain Secret-Gated (`P0`):**
  1. `deploy-dev.yml`, `promote-qa.yml`, and `deploy-prod.yml` now support multi-target delivery (VPS SSH Docker Compose, Render, Vercel, and Cloud container hooks) and `.github/workflows/mobile-eas.yml` supports Expo EAS native builds, but all remote pipelines fail closed until the corresponding GitHub Environment secrets (`*_VPS_HOST`, `*_RENDER_DEPLOY_HOOK_URL`, `*_VERCEL_DEPLOY_HOOK_URL`, `*_CLOUD_DEPLOY_WEBHOOK`, `EXPO_TOKEN`) are populated.
  2. `POST /api/v1/platform/dr/restore-requests` validates backup metadata (`SHA-256`, revision, local file presence) and requires `RESTORE-PROD` confirmation, but remains `BLOCKED` from automatically overwriting live production data without an external executor.
  3. RPO (24h) and RTO (4h) in `BACKUP_ROLLBACK_AND_DR.md` are policy targets and **not yet live-drill certified**.
