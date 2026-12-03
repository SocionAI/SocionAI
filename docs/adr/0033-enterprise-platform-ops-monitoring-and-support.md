# ADR-0033: Enterprise Platform Administration, Support, Monitoring & Operations (Prompt 38)

**Status:** Accepted  
**Date:** December 3, 2026  
**Scope:** Prompt 38 — Consolidation & Enhancement of `platform_ops`, `identity`, `web-admin`, `web-customer`, and `enterprise.ps1`

## Context & Problem Statement

Prompt 31 established `platform_ops` with basic environment/release governance, monitoring probes (DB/Redis/queues), feature flags, and basic support tickets. Enterprise operations required full service discovery & health history, sanitized APM, secret-redacted centralized logging, incident lifecycle management with alert deduplication, background job inspect/retry/cancel, SOC security actions (session revocation, account disablement, forced password reset, integration revocation), consolidated audit views, support comments/attachments with internal-note isolation, business-hour SLA analytics, guarded backup/restore readiness, runtime operational configuration, and a customer-safe system status page — without duplicating existing modules or fabricating unavailable metrics.

## Decision Outcome

1. **Modular Consolidation Inside `platform_ops`:** Extended `apps/backend/app/modules/platform_ops/` with focused sub-services (`telemetry_collector.py`, `monitoring_service.py`, `incidents_service.py`, `support_service.py`, `security_audit_service.py`, `ops_config_service.py`, `ops_router.py`) while preserving all existing `/api/v1/platform/*` and `/api/v1/support/*` contracts.
2. **Low-Overhead In-Process Telemetry + Persistent Ledgers:** Request timing (`CorrelationIdMiddleware`), redacted logs (`StructuredLogFormatter`), and Celery task signals (`celery_app.py`) record bounded in-memory ring buffers (`deque`) to avoid database write amplification on hot paths, merged cleanly with persisted `PlatformApmMetric`, `PlatformOperationalLog`, and `PlatformJobExecution` records.
3. **RBAC & Immediate Session Revocation:** Added `SECURITY_ADMIN` and `BILLING_ADMIN` roles plus 16 granular `PlatformPermission` bindings in `app/core/authorization.py`, and added `token_version` (`tv` JWT claim), `force_password_reset`, `failed_login_attempts`, and `locked_until` on `users`.
4. **Tenant Isolation on Support & SLA Tables:** Added `ENABLE + FORCE ROW LEVEL SECURITY` (`organization_id`) on `platform_support_comments`, `platform_support_attachments`, and `platform_sla_events` (Migration `20261203_0029`), strictly excluding `is_internal=True` comments and attachments from tenant API responses.
5. **Honest Telemetry & Fail-Closed Safeguards:** Unconfigured services (`nginx`), host-level CPU/RAM metrics, S3 byte totals, and external API quotas are explicitly returned as `UNAVAILABLE` / `available=False`. Production DB restores via API remain `BLOCKED` without an authorized external executor and confirmation phrase, and `enterprise.ps1 -Action restore` is restricted to local DEV with explicit confirmation.
