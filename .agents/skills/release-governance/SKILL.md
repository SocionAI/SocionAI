---
name: release-governance
description: Enforces strict DEV/QA/PROD environment isolation, automated Change Impact Analysis, approval-controlled promotions, pre-deploy PostgreSQL backups, rollback safety, and CI/CD quality gates.
---

# Release Governance, Environments & CI/CD Skill (`platform_ops`)

## Purpose
Directs all environment configuration, release manifest registration, automated change impact classification, approval-controlled DEV -> QA -> PROD promotions, pre-deploy backups, emergency rollbacks, and GitHub Actions CI/CD pipelines.

## When to Use
- When adding or modifying backend modules, database migrations, environment variables, Dockerfiles, or CI/CD workflows.
- When preparing or troubleshooting deployments across `DEV` (`development`), `QA` (`qa`), and `PROD` (`production`).
- When updating Control Center dashboards (`apps/web-admin`, `apps/web-customer`, `apps/mobile`) or platform feature flags.

## Required Documentation & Code References
- [`docs/deployment/ENVIRONMENT_MATRIX.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/ENVIRONMENT_MATRIX.md)
- [`docs/deployment/CI_CD_AND_RELEASE_GOVERNANCE.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/CI_CD_AND_RELEASE_GOVERNANCE.md)
- [`docs/deployment/BACKUP_ROLLBACK_AND_DR.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/BACKUP_ROLLBACK_AND_DR.md)
- [`apps/backend/app/modules/platform_ops/`](file:///d:/scratch/Social_Media_Tool/apps/backend/app/modules/platform_ops/service.py)

## Mandatory Rules

1. **Strict Environment Isolation:**
   - Never share databases, Redis instances, S3 buckets, OAuth apps, Stripe keys, JWT secrets, email servers/credentials, or AES encryption keys across `DEV`, `QA`, and `PROD`.
   - `config.py` fail-safe checks reject `DEBUG=True`, dev secrets, `EMAIL_PROVIDER=local_capture`, localhost SMTP hosts, or `_dev`/`_qa` infrastructure names when `ENVIRONMENT=production`.
2. **Sequential Promotion & Approval Gates:**
   - All releases must follow `DEV -> QA -> PROD` via the exact immutable `commit_sha`. Never deploy untested code directly to `PROD`.
   - `QA` promotion requires `RELEASE_APPROVE_QA` (`QA_APPROVER` / `SUPER_ADMIN`).
   - `PROD` promotion requires at least one passing `QA` test run, `RELEASE_APPROVE_PROD`, and dual-reviewer segregation (`requested_by_user_id != actor.id` on dual-approval releases).
3. **Mandatory Change Impact Analysis & Expand-Contract Migrations:**
   - Run `python -m app.modules.platform_ops.analyzer <changed_files>` during PR validation and release registration (`POST /api/v1/platform/releases`).
   - Production deployments containing Alembic schema migrations are blocked unless a verified `PlatformBackupRecord` (`pre_deploy_backup_id`) exists.
4. **Rollback Safety:**
   - `PROD` rollbacks via `POST /api/v1/platform/rollbacks` require exact `confirmation_phrase="ROLLBACK-PROD"` and produce an immutable `PlatformOpsAuditLog` record.
5. **Admin Platform RBAC & Vault Security:**
   - Platform administration actions check granular `PlatformPermission` bindings on `User.platform_role` (`SUPER_ADMIN`, `RELEASE_MANAGER`, `QA_APPROVER`, `PROD_APPROVER`, `OPS_ADMIN`, `SUPPORT_ADMIN`).
   - Admin AI keys entered via `PUT /api/v1/ai/admin/providers/{provider_key}` are encrypted with AES-256-GCM and never returned in plaintext.
