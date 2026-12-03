# Backup, Rollback & Disaster Recovery Runbook

**Document ID:** `ENG-DR-001`  
**Effective Milestone:** Prompt 31 — Enterprise Environment Management, CI/CD & Release Governance  
**Control Plane:** Admin Control Center -> Releases, Approvals & Deploy (`POST /api/v1/platform/backups`, `POST /api/v1/platform/rollbacks`)

---

## 1. Pre-Deployment Backup Policy

Production deployments that include Alembic database migrations are **hard-blocked** at both the API/service layer (`apps/backend/app/modules/platform_ops/service.py`) and the GitHub Actions workflow layer (`.github/workflows/deploy-prod.yml`) unless a verified `PlatformBackupRecord` (`pre_deploy_backup_id`) is supplied and `backup_verified=true`.

### Creating a Verified PostgreSQL Backup (`enterprise.ps1` / `pg_dump`)
```powershell
# Creates UTF-8 PostgreSQL custom/plain snapshot in backups/
.\enterprise.ps1 -Action backup -TargetEnv prod
```
Then record the storage path, checksum (`SHA-256`), and Alembic revision via Admin Control Center or:
`POST /api/v1/platform/backups`

---

## 2. Application & Database Rollback Procedures

### 2.1 Zero-Schema (Stateless) Rollback
1. Freeze deployments on the affected environment (`PATCH /api/v1/platform/environments/{env_key}` with `is_deployment_locked=true`).
2. Identify the last known stable `PlatformRelease` ID and immutable `commit_sha`.
3. Execute rollback via Admin Control Center -> Confirm Dialog (`POST /api/v1/platform/rollbacks`).
   - For **`PROD`**, the operator must enter the exact confirmation phrase: `ROLLBACK-PROD`.
4. Trigger `.github/workflows/deploy-prod.yml` pinned to the previous stable `commit_sha`.
5. Verify `/api/v1/health/ready`, `/api/v1/platform/environment`, and `/api/v1/platform/monitoring`.

### 2.2 Schema-Involving Rollback (Expand-and-Contract)
1. Stop ingress / set deployment lock on target environment.
2. Drain active Celery publishing/AI workers before mutating DB state.
3. Either:
   - Run verified reversible Alembic downgrade (`alembic -c apps/backend/alembic.ini downgrade -1`) when no destructive drops occurred, OR
   - Restore the pre-deploy `pg_dump` snapshot referenced in `PlatformDeployment.pre_deploy_backup_id` (`.\enterprise.ps1 -Action rollback -BackupFile backups/<snapshot>.sql`).
4. Pin application containers to the previous `commit_sha` and run health readiness checks.
5. Pass `backup_id` into `POST /api/v1/platform/rollbacks` so `PlatformBackupRecord.status` updates cleanly to `RESTORED` in the immutable `PlatformOpsAuditLog`.

---

## 3. Recovery Objectives, Retention & Verification
- **Recovery Point Objective (RPO):** 24 hours (daily automated snapshot + mandatory pre-migration snapshot). *Policy target; not yet live-drill certified against production.*
- **Recovery Time Objective (RTO):** 4 hours for full environment restoration from verified snapshot. *Policy target; not yet live-drill certified.*
- **Retention Policy:** DEV `7` days · QA `14` days · PROD `30` days.
- **Validation & Restore Safeguards:** Backups can be validated via `POST /api/v1/platform/backups/{backup_id}/validate` (verifies SHA-256 format, non-zero byte size, Alembic revision, and local file presence when applicable). Restore requests via `POST /api/v1/platform/dr/restore-requests` require a `VERIFIED` backup, same-environment match, exact `RESTORE-PROD` confirmation phrase for PROD, and remain `BLOCKED` from overwriting live production data automatically without an authorized external executor.
- **DR Responsibilities:** `OPS_ADMIN` / `SUPER_ADMIN` manage backup validation and restore readiness (`GET /api/v1/platform/dr/readiness`); `PROD_APPROVER` authorizes PROD migration/rollback approvals.
- **Migration Reversibility Gate:** Every PR touching Alembic migrations automatically executes `upgrade head` -> `downgrade -1` -> `upgrade head` in `.github/workflows/pr-validation.yml`.
- **Auditability:** All lock toggles, promotion approvals, deployments, backup validations, restore requests, and rollbacks emit immutable `platform_ops_audit_logs` records viewable in Admin Control Center and via `GET /api/v1/platform/audit-logs`.
