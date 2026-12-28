# SocionAI / GBS AI — Enterprise Architecture & Production Readiness Assessment

**Assessment Date:** 2026-12-26  
**Scope:** Full Monorepo (Read-Only Evidence-Based Audit)  
**Deliverable:** `docs/audit/13-enterprise-architecture-production-readiness.md`  
**Status Classification Legend:**
- **Implemented:** Verified in source code and validated by passing isolated tests in this session.
- **Implemented but Not Verified:** Present in source code, but not executed against live infrastructure (PostgreSQL 16/Redis/MinIO/Mailpit/Expo/Playwright) in this read-only session.
- **Partially Implemented:** Core mechanism exists, but has material gaps, missing enforcement, or incomplete coverage.
- **Missing:** Required capability is absent from the codebase or configuration.
- **Failed:** Verified defect or broken contract observed directly in source or configuration.
- **Blocked:** Cannot be verified in this session due to missing runtime/tooling (e.g., `pnpm` not on PATH, no live Docker/DB runtime started).

---

## 1. Executive Summary & Readiness Verdict

**Overall Production Readiness Verdict: NOT READY FOR PRODUCTION (NO-GO)**

SocionAI / GBS AI demonstrates strong foundational engineering in several critical areas—most notably PostgreSQL Row-Level Security (`ENABLE` + `FORCE ROW LEVEL SECURITY`), unprivileged DB role verification (`assert_application_database_role`), AES-256-GCM token encryption with 12-byte CSPRNG IVs, SSRF DNS validation (`apps/backend/app/core/ssrf.py`), transactional domain outbox (`apps/backend/app/common/events.py`), and Redis-leased Celery Beat leadership (`LeaseScheduler`).

However, **6 P0 (Critical)** and **11 P1 (High)** defects block production deployment:
1. **Broken PROD CI/CD Alembic migration** (`MIGRATION_DATABASE_URL` omitted in `.github/workflows/deploy-prod.yml`).
2. **Broken `platform_ops` Celery task** (`ImportError: async_session_factory` in `apps/backend/app/modules/platform_ops/tasks.py`) + unconsumed `webhooks` Celery queue in `docker-compose.yml`.
3. **Hardcoded `http://localhost:3001/integrations/callback`** in 5 `customer-portal` integration panels (and port mismatch between `docker-compose.yml` and `config.py`).
4. **Concurrent quota oversubscription race condition** in `reserve_quota` (`apps/backend/app/core/entitlements.py` lacks `FOR UPDATE` / atomic conditional update).
5. **Stripe webhook replay vulnerability** (`apps/backend/app/modules/billing/gateways/stripe.py` ignores `t=` timestamp tolerance) and **revoked session bypass** on `GET /api/v1/auth/session` (skips `token_version` check).
6. **Cross-tenant S3 key / SSRF exposure** in TikTok publish (`apps/backend/app/modules/integrations/tiktok/service.py` uses unvalidated `dto.source_s3_key` / `dto.source_video_url` and references non-existent `settings.S3_BUCKET`).

---

## 2. Actual Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Web & Mobile Clients"]
        WA["admin-portal (Next 16.4.6 / React 19, :3002)"]
        WC["customer-portal (Next 16.4.6 / React 19, :3000)"]
        WP["partner-portal (Next 16.4.6 / React 19, :3001)"]
        MA["6x Expo Mobile Apps (Admin/Customer/Partner x Android/iOS)"]
    end

    subgraph SharedJS["Shared Workspace Packages"]
        UI["packages/ui (@damco/ui)"]
        TS["packages/ts-types"]
        MC["packages/mobile-core"]
        CFG["packages/config"]
    end

    subgraph Backend["FastAPI Modular Monolith (apps/backend :8000)"]
        MW["CORS + TrustedHost + SizeLimit (10MB) + CorrelationId"]
        AUTH["Tenancy & RBAC (get_current_user, get_current_tenant_context)"]
        MODS["24 Domain Modules (app/modules/*)"]
        OUTBOX["DomainEvent Outbox (app/common/events.py)"]
    end

    subgraph Async["Celery Distributed Workers"]
        BEAT["Celery Beat (LeaseScheduler via Redis NX/Lua)"]
        WRK["Celery Worker (-Q default,publishing,ai_gen,sync; MISSING: webhooks)"]
    end

    subgraph Infra["Data & Infrastructure"]
        PG["PostgreSQL 16 + pgvector (RLS: app.current_organization_id)"]
        RED["Redis 7.2 (DB 0: Cache/OTP/Circuit, DB 1: Broker, DB 2: Results)"]
        S3["Silo / MinIO S3 (:9000/:9001)"]
        MP["Mailpit DEV SMTP (:1025/:8025)"]
    end

    WA & WC & WP --> UI & TS
    MA --> MC
    Clients -->|HTTP/REST /api/v1/*| MW --> AUTH --> MODS
    MODS --> OUTBOX
    MODS --> PG & RED & S3 & MP
    BEAT -->|Redis Lease| RED
    BEAT -->|Schedule| WRK
    WRK --> PG & RED & S3
```

---

## 3. Verified Service & Application Inventory

| Category | Name / Path | Stack / Runtime | Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Backend API** | `apps/backend` | Python (`uv`), FastAPI, SQLAlchemy 2.0, Pydantic v2 | Implemented (Partial) | 24 modules under `app/modules/`, 37+ routers mounted in `main.py` |
| **Web Admin** | `apps/admin-portal` | Next.js `16.4.6`, React `^19.1.0`, Vitest | Implemented but Not Verified | Port `3002` in Compose; no `middleware.ts` |
| **Web Customer** | `apps/customer-portal` | Next.js `16.4.6`, React `^19.1.0`, Vitest | Partially Implemented | Port `3000` in Compose; 5 panels hardcode `localhost:3001` |
| **Web Partner** | `apps/partner-portal` | Next.js `16.4.6`, React `^19.1.0`, Vitest | Partially Implemented | Port `3001` in Compose; missing from `docker-compose.prod.yml` |
| **Mobile (Customer)** | `apps/customer-android-app`, `apps/customer-ios-app` | Expo / React Native (`mobile-core`) | Partially Implemented | 3 routes (`_layout`, `index`, `integrations/callback`); `ios` missing `eas.projectId` |
| **Mobile (Admin)** | `apps/admin-android-app`, `apps/admin-ios-app` | Expo / React Native (`mobile-core`) | Partially Implemented | Single route (`app/index.tsx`); no push/deep-links/permissions |
| **Mobile (Partner)** | `apps/partner-android-app`, `apps/partner-ios-app` | Expo / React Native (`mobile-core`) | Partially Implemented | Single route (`app/index.tsx`); no push/deep-links/permissions |
| **Shared Packages** | `packages/{ui,ts-types,mobile-core,config}` | TypeScript, pnpm workspaces, Turborepo | Implemented but Not Verified | `pnpm` not on PATH in this environment |
| **Database** | `db` (`pgvector/pgvector:pg16`) | PostgreSQL 16 + pgvector + `init-app-role.sh` | Implemented but Not Verified | Unprivileged `gbs_app` role enforced at startup & checkout |
| **Cache / Broker** | `redis` (`redis:7.2-alpine`) | Redis 7.2 AOF + password auth | Implemented but Not Verified | DB 0 cache/OTP/CB, DB 1 Celery broker, DB 2 results |
| **Object Storage** | `minio` (`docker.io/pgsty/silo:latest`) | S3-compatible Silo/MinIO + AWS SigV4 | Partially Implemented | No bucket-policy tenant enforcement; TikTok S3 key unvalidated |
| **DEV Mail** | `mailpit` (`axllent/mailpit:v1.34.0`) | SMTP `:1025` / Web `:8025` | Implemented but Not Verified | Disabled in `docker-compose.prod.yml` via profile |
| **PgBouncer** | — | — | **Missing** | Required by `AGENTS.md §2/§4`, absent from `docker-compose*.yml` |

---

## 4. Module Dependency & Ownership Matrix

24 backend modules exist under `apps/backend/app/modules/`: `ai_engine`, `analytics`, `approvals`, `automation`, `billing`, `branding`, `business`, `business_ops`, `campaigns`, `cms`, `creative_studio`, `crm`, `ecosystem`, `engagement`, `health`, `identity`, `inbox`, `integrations`, `notifications`, `platform_ops`, `publishing`, `sample_jobs`, `seo`, `telephony`, `tenancy` (plus `health` = 25 directories).

**Modular Monolith Boundary Assessment: PARTIALLY IMPLEMENTED (Boundary Violations Present)**
- **Cross-Module Direct Model Imports:** Multiple modules bypass public service interfaces and directly import foreign `models.py` tables:
  - `analytics` (`admin_bi.py`, `ai_insights.py`, `marketing_score.py`, `providers.py`, `reports_service.py`, `service.py`) directly imports models from `ai_engine`, `billing`, `business`, `campaigns`, `identity`, `integrations/*`, `publishing`, and `tenancy`.
  - `ai_engine/service.py` directly imports `UsageReservation` (`billing.models`), `AssetType` (`business.models`), `User` (`identity.models`), and `Organization` (`tenancy.models`).
  - `crm/models.py` directly imports models from `business`, `campaigns`, `identity`, `inbox`, and `tenancy`.
- **Domain Events (`app/common/events.py`):** **Implemented but Not Verified** — Transactional `DomainEvent` outbox with `EVENT_TYPES` allowlist, `EVENT_FIELDS` validation, and recursion depth cap (`depth <= 8`).

---

## 5. API & Authentication Architecture

| Control / Capability | Implementation Status | Evidence |
| :--- | :--- | :--- |
| **JWT Auth (HS256) + Argon2id** | **Implemented** | `apps/backend/app/core/security.py` (`hash_password`, `verify_password`, `_create_jwt`) |
| **HttpOnly / Secure / SameSite=Strict Cookies** | **Implemented** | `apps/backend/app/modules/identity/router.py:37-56` (`_attach_session_cookies`) |
| **Session Revocation (`token_version`)** | **Partially Implemented (Failed in `/session`)** | Enforced in `get_current_user` (`tenancy.py:113`), **bypassed** in `GET /api/v1/auth/session` (`identity/router.py:194-213`) |
| **Global API Rate Limiting** | **Missing** | Only `otp_service.py:89` (`_enforce_rate_limit`) and AI RPM exist; `/auth/login`, `/auth/register`, `/auth/bootstrap-admin`, and general `/api/v1/*` have no Redis token-bucket limiter |
| **WebSockets** | **Missing** | Zero WebSocket routes or handlers in `apps/backend/app/` |
| **CORS & TrustedHost** | **Partially Implemented** | `CORSMiddleware` + `TrustedHostMiddleware` in `main.py:92-113`; `ALLOWED_HOSTS` defaults to `["*"]` in `config.py:45` (blocked in `production`, allowed in `qa`/`staging`) |

---

## 6. Tenant Isolation Assessment

| Control | Status | Evidence |
| :--- | :--- | :--- |
| **PostgreSQL RLS (`ENABLE` + `FORCE`)** | **Implemented** (SQLite-tested; PG live not run) | Migrations `0005`–`0015+` apply `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` |
| **Unprivileged DB Role Guard** | **Implemented** (Unit-tested: `test_database_role_safety.py`) | `assert_application_database_role` + `verify_connection_role_on_checkout` in `database.py:140,174` |
| **Pool Sanitization (`RESET ALL`)** | **Implemented** | `receive_checkin` in `database.py:195` executes `RESET ALL;` |
| **Membership & Agency Delegation** | **Implemented** (Unit-tested: `test_tenant_isolation.py`) | `get_current_tenant_context` (`tenancy.py:124`) validates `OrganizationMembership` / `AgencyClientRelationship` before `bind_organization_context` |
| **Background Task Tenant Binding** | **Implemented but Not Verified** | Tasks call `SELECT set_config('app.current_organization_id', :org_id, true)` |
| **Object Storage (S3/MinIO) Isolation** | **Partially Implemented (Failed in TikTok)** | Most modules prefix keys with `tenants/{org_id}/...`, but `tiktok/service.py:205,218` accepts arbitrary `dto.source_s3_key` without tenant prefix validation |

---

## 7. Prioritized Defect Register (P0 / P1 / P2 / P3)

### P0 — Critical Blockers (Must Fix Before Any Production Release)

#### `ARCH-P0-001` — PROD CI/CD Alembic Migration Fails Due to Missing `MIGRATION_DATABASE_URL`
- **Severity:** P0 (Critical)
- **Affected Application / Module:** `.github/workflows/deploy-prod.yml`, `apps/backend/app/core/config.py`
- **Exact Source File & Function:** `.github/workflows/deploy-prod.yml` (`deploy-production` job, lines 105–120) and `apps/backend/app/core/config.py` (`Settings.alembic_database_url`, lines 293–301).
- **Evidence & Reproduction Method:** `Settings.alembic_database_url` raises `ValueError("MIGRATION_DATABASE_URL must be configured explicitly for QA and PROD migrations.")` whenever `ENVIRONMENT` is not in `{"development", "testing", "sandbox"}`. In `deploy-prod.yml`, the `Run expand-and-contract Alembic migrations on PROD DB` step sets `ENVIRONMENT: production`, `DATABASE_URL`, and `DATABASE_URL_SYNC`, but never sets `MIGRATION_DATABASE_URL`. Running `alembic upgrade head` in this step immediately fails.
- **Business & Security Impact:** Production deployments cannot execute database migrations, halting releases or tempting operators to bypass migration governance.
- **Recommended Fix:** Provide `MIGRATION_DATABASE_URL: ${{ secrets.PROD_MIGRATION_DATABASE_URL }}` (using a dedicated migration role) in `deploy-prod.yml` and `promote-qa.yml`.
- **Verification Test:** Run `alembic -c apps/backend/alembic.ini current` in CI with `ENVIRONMENT=production` and `MIGRATION_DATABASE_URL` set (and assert failure when unset).

#### `ARCH-P0-002` — Broken `platform_ops` Celery Task (`ImportError`) & Unconsumed `webhooks` Queue
- **Severity:** P0 (Critical)
- **Affected Application / Module:** `apps/backend/app/modules/platform_ops/tasks.py`, `docker-compose.yml`
- **Exact Source File & Function:** `apps/backend/app/modules/platform_ops/tasks.py` (`_run_url_threat_analysis_async`, line 10 & 22) and `docker-compose.yml` (`worker.command`, line 173).
- **Evidence & Reproduction Method:** `platform_ops/tasks.py:10` imports `async_session_factory` from `app.core.database`, which does not exist (`apps/backend/app/core/database.py:164` defines `AsyncSessionLocal`). Furthermore, `celery_app.py:219` routes `app.modules.platform_ops.tasks.*` to queue `webhooks`, while `docker-compose.yml:173` starts the worker with `-Q default,publishing,ai_gen,sync` (omitting `webhooks`).
- **Business & Security Impact:** Asynchronous URL phishing / SOAR threat analysis tasks crash on import and are never consumed by workers.
- **Recommended Fix:** Replace `async_session_factory` with `AsyncSessionLocal` in `platform_ops/tasks.py`, and add `webhooks` to `-Q default,publishing,ai_gen,sync,webhooks` in `docker-compose.yml` (or deploy a dedicated `webhooks` worker).
- **Verification Test:** Add a unit test importing `app.modules.platform_ops.tasks` and verifying `celery_app.conf.task_routes` queues match worker `-Q` configuration.

#### `ARCH-P0-003` — Hardcoded `http://localhost:3001/integrations/callback` & Portal Port Mismatch
- **Severity:** P0 (Critical)
- **Affected Application / Module:** `apps/customer-portal`, `apps/backend/app/core/config.py`, `docker-compose.yml`
- **Exact Source File & Function:** `GoogleAdsPanel.tsx:237`, `GoogleAnalyticsPanel.tsx:217`, `GoogleBusinessPanel.tsx:158`, `LinkedInSocialPanel.tsx:189,209`, `MetaSocialPanel.tsx:186,207`; `config.py:34-35`; `docker-compose.yml:340,367,394`.
- **Evidence & Reproduction Method:** Five integration panels in `customer-portal` hardcode `redirect_uri: "http://localhost:3001/integrations/callback"`. Additionally, `docker-compose.yml` maps `web-customer` to `:3000`, `partner-portal` to `:3001`, and `web-admin` to `:3002`, whereas `config.py:34-35` sets `NEXT_PUBLIC_ADMIN_URL="http://localhost:3000"` and `NEXT_PUBLIC_CUSTOMER_URL="http://localhost:3001"`.
- **Business & Security Impact:** OAuth connections in QA/PROD (and even local Docker Compose) redirect to the wrong origin/port (`localhost:3001`, which is `partner-portal`), breaking all social/ads/analytics OAuth onboarding.
- **Recommended Fix:** Compute `redirect_uri` dynamically via `window.location.origin + "/integrations/callback"` (matching `ConnectedAccountsHubPanel.tsx`) and align `config.py` default URLs with `docker-compose.yml` ports.
- **Verification Test:** Vitest assertions on all 5 panels verifying `redirect_uri` uses `window.location.origin`, plus Playwright OAuth start test.

#### `ARCH-P0-004` — Concurrent Quota Oversubscription Race Condition in `reserve_quota`
- **Severity:** P0 (Critical)
- **Affected Application / Module:** `apps/backend/app/core/entitlements.py`
- **Exact Source File & Function:** `reserve_quota` (lines 275–340) and `check_entitlement` (lines 195–240).
- **Evidence & Reproduction Method:** `reserve_quota` calls `check_entitlement()` (a plain `SELECT` on `UsageAggregate`) and then inserts a `UsageReservation` without row-level locking (`SELECT ... FOR UPDATE`) or an atomic conditional `UPDATE` on `UsageAggregate.units_reserved`. Two concurrent requests at `allowance - 1` both observe `total_in_use < allowance` and both succeed.
- **Business & Security Impact:** Tenants can bypass AI/publishing quota caps under concurrent load, causing unbounded LLM/API spend.
- **Recommended Fix:** Acquire a row-level lock (`with_for_update()`) on `UsageAggregate` (or `CustomerSubscription` when creating the aggregate) inside `reserve_quota`, or perform an atomic conditional `UPDATE ... WHERE units_consumed + units_reserved + :units <= :allowance`.
- **Verification Test:** Async concurrency test launching 10 parallel `reserve_quota` calls against a quota of 3 and asserting exactly 3 succeed and 7 raise `QuotaExhaustedException`.

#### `ARCH-P0-005` — Stripe Webhook Replay Vulnerability (Missing Timestamp Tolerance Check)
- **Severity:** P0 (Critical)
- **Affected Application / Module:** `apps/backend/app/modules/billing/gateways/stripe.py`
- **Exact Source File & Function:** `StripePaymentGatewayAdapter.verify_webhook_signature` (lines 129–163).
- **Evidence & Reproduction Method:** The method parses `t=` and `v1=` from `Stripe-Signature` and verifies HMAC-SHA256, but never checks `abs(time.time() - int(timestamp)) <= 300` (5-minute replay window).
- **Business & Security Impact:** Violates `AGENTS.md §5` 5-minute replay rejection; captured webhook payloads with different/synthetic `event_id`s or replayed requests remain cryptographically valid indefinitely.
- **Recommended Fix:** Parse `int(timestamp)` safely, reject non-integer timestamps, and enforce `abs(time.time() - ts) <= settings.WEBHOOK_REPLAY_WINDOW_SECONDS`.
- **Verification Test:** Unit test passing a valid HMAC signature with `t` older than 300 seconds and asserting `verify_webhook_signature` returns `False`.

#### `ARCH-P0-006` — Cross-Tenant S3 Key Reference & Unvalidated Video URL in TikTok Publish
- **Severity:** P0 (Critical)
- **Affected Application / Module:** `apps/backend/app/modules/integrations/tiktok/service.py`
- **Exact Source File & Function:** `publish_tiktok_video` (around lines 205–230).
- **Evidence & Reproduction Method:** `video_url = dto.source_video_url or f"s3://{settings.S3_BUCKET}/{dto.source_s3_key}"` has three defects: (1) `Settings` defines `S3_BUCKET_NAME`, not `S3_BUCKET` (raises `AttributeError` when `source_video_url` is omitted); (2) `dto.source_s3_key` is not validated to start with `tenants/{org_id}/`; (3) `dto.source_video_url` is not validated through `validate_external_url()` (SSRF risk).
- **Business & Security Impact:** Runtime crash on S3-backed TikTok publish, potential cross-tenant media access (IDOR), and SSRF via `source_video_url`.
- **Recommended Fix:** Use `settings.S3_BUCKET_NAME`, enforce `dto.source_s3_key.startswith(f"tenants/{org_id}/")`, and validate `dto.source_video_url` with `await validate_external_url(...)`.
- **Verification Test:** Unit test verifying `AttributeError` is resolved, cross-tenant `source_s3_key` returns `403/400`, and private-IP `source_video_url` raises `SSRFBlockedException`.

---

### P1 — High-Severity Defects (Fix Before Pilot / QA Sign-Off)

| ID | Module / File | Function / Location | Evidence & Impact | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |
| `ARCH-P1-001` | `apps/backend/app/modules/identity/router.py` | `get_session_check_endpoint` (L186–213) | Decodes `access_token_cookie` without checking `payload.get("tv") == user.token_version`; revoked sessions still appear authenticated. | Enforce `tv` == `user.token_version` check matching `tenancy.py:113`. |
| `ARCH-P1-002` | `apps/backend/app/main.py` & `identity/router.py` | `create_application`, `login_endpoint`, `register_endpoint` | Global Redis token-bucket rate limiter (`120 req/min` auth'd, `5 req/min` public auth) is **Missing**; brute-force/credential stuffing unprotected on `/auth/login`, `/auth/register`, `/auth/bootstrap-admin`. | Add Redis sliding-window/token-bucket rate-limit middleware + strict `5/min` limit on `/auth/*`. |
| `ARCH-P1-003` | `apps/backend/app/modules/analytics/*`, `ai_engine/service.py`, `crm/models.py` | Cross-module `models.py` imports | Direct SQL queries across foreign module tables violate modular monolith boundaries (`AGENTS.md §2`), creating tight coupling and circular-import risk. | Expose read-only service/DTO interfaces or read-model projections per module. |
| `ARCH-P1-004` | `apps/admin-portal`, `apps/customer-portal`, `apps/partner-portal` | Next.js root `src/` | **Missing** `middleware.ts` / `proxy.ts` server-side route protection; protected routes rely solely on client-side session checks, causing flash-of-unauthenticated-UI and weak route gating. | Add Next.js `middleware.ts` verifying session cookie presence/validity before rendering protected routes. |
| `ARCH-P1-005` | `infrastructure/docker/docker-compose.prod.yml` | Service definitions | `partner-portal` is **Missing** from `docker-compose.prod.yml` (lacks `NEXT_PUBLIC_APP_ENV: PROD`); `migrate` hardcodes fallback `dev_postgres_secret`. | Add `partner-portal` PROD overlay and remove dev secret fallback in `migrate`. |
| `ARCH-P1-006` | `docker-compose.yml` & `docker-compose.prod.yml` | Infrastructure topology | **Missing** `pgbouncer` (`transaction` mode), **Missing** container CPU/memory `limits`, and **Missing** TLS/reverse proxy termination. | Add `pgbouncer`, resource limits, and TLS ingress (Caddy/Traefik/Nginx) in PROD compose. |
| `ARCH-P1-007` | `packages/mobile-core/src/offlineQueue.ts` | `loadOfflineQueue`, `saveOfflineQueue` (L19–35) | Stores entire offline mutation queue in `SecureStore` (Keychain/Keystore has ~2KB limits on Android) and hardcodes key `socionai.mobile.offline_queue.customer` across all 6 apps. | Move queue to `AsyncStorage` / SQLite keyed by `persona` + `userId`, keeping only tokens in `SecureStore`. |
| `ARCH-P1-008` | All 6 Mobile Apps (`apps/*-android-app`, `apps/*-ios-app`) | `app.config.ts`, `app/*` | **Missing** `expo-notifications` push setup, **Missing** Universal Links (`associatedDomains`) & App Links (`intentFilters`), **Missing** native permissions (`NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`, Android permissions), and `customer-ios-app` lacks `extra.eas.projectId`. | Configure `expo-notifications`, deep link domains/filters, permissions, and EAS project IDs per app. |
| `ARCH-P1-009` | `apps/admin-*` & `apps/partner-*` mobile apps | `app/index.tsx` | Only 1 route (`index.tsx`) vs `customer-*` (3 routes + `integrations/callback.tsx`); OAuth callback deep-linking is absent on Admin/Partner mobile. | Align Expo Router structure and OAuth callback handling across all 6 apps. |
| `ARCH-P1-010` | `.github/workflows/pr-validation.yml` | `frontend-checks` (L125) | Pins `pnpm/action-setup@v4` with `version: 12.25.1` (also in `package.json` `engines`); verify runner compatibility—if `pnpm@12.25.1` is unavailable on GitHub Actions, CI frontend checks fail. | Verify/pin a valid released `pnpm` version in `package.json` and `pr-validation.yml`. |
| `ARCH-P1-011` | `.github/workflows/deploy-prod.yml` | `deploy-production` | **Missing** automated pre-deploy `pg_dump` backup execution (relies on manual `backup_verified` boolean) and **Missing** automated rollback job on deployment/healthcheck failure. | Add automated backup verification step and post-deploy `/api/v1/health/ready` smoke check with automatic rollback. |

---

### P2 — Medium-Severity Defects

| ID | Module / File | Location | Evidence & Impact | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |
| `ARCH-P2-001` | `apps/backend/app/core/config.py` | `validate_production_configuration` (L358–375) | `qa`/`staging` validator does not forbid `DEBUG=True` or `ALLOWED_HOSTS=["*"]`. | Enforce `DEBUG=False` and explicit `ALLOWED_HOSTS` in `qa`/`staging` as well as `production`. |
| `ARCH-P2-002` | `apps/backend/app/modules/billing/services.py` | `handle_payment_webhook` (L1094–1136) | Exceptions during `transition_subscription_status` are caught and logged as `warning`, yet `webhook_event.is_processed = True` is still committed! Failed state transitions are silently marked processed. | Re-raise or mark `is_processed = False` with `processing_error` so failed transitions can be retried/reconciled. |
| `ARCH-P2-003` | `apps/backend/app/modules/integrations/x/service.py` | `presign_x_media_upload` (L1053) | Uses key prefix `x-media/{org_id}/...` instead of `tenants/{org_id}/...` used by Pinterest/YouTube/WhatsApp/CRM/Analytics. | Standardize all S3 object keys to `tenants/{org_id}/<module>/...` for uniform IAM/bucket policies. |
| `ARCH-P2-004` | `apps/backend/app/core/database.py` | `verify_connection_role_on_checkout` (L174) | Executes `ROLE_SAFETY_QUERY` on **every** pool checkout (`pool_size=20 + 10`), adding an extra DB round-trip per session checkout under high concurrency. | Cache/verify per physical DBAPI connection (`connect` event) + periodic/startup check rather than every checkout. |
| `ARCH-P2-005` | `apps/backend/app/modules/ai_engine/gateway.py` | `execute_text_with_failover` (L646–656) | In-memory / Redis circuit breaker state is checked, but `asyncio.sleep(min(0.25, ...))` runs inside the request handler with fixed sub-second backoff; no per-tenant concurrency bulkhead. | Add semaphore/bulkhead per provider and configurable jittered backoff. |

---

### P3 — Low-Severity / Hardening Items

| ID | Module / File | Location | Evidence & Impact | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- |
| `ARCH-P3-001` | `apps/backend/app/main.py` | `create_application` (L82–84) | Swagger `/docs`, `/redoc`, `/openapi.json` remain enabled regardless of `ENVIRONMENT == "production"`. | Disable `docs_url`, `redoc_url`, `openapi_url` when `settings.ENVIRONMENT == "production"`. |
| `ARCH-P3-002` | `apps/backend/app/core/config.py` | `APP_NAME` / `SMTP_FROM_EMAIL` | `config.py` uses `no-reply@socionai.example.com` while `docker-compose.yml` uses `noreply@damco.local` / `GBS AI`. | Standardize branding defaults across `config.py` and `docker-compose.yml`. |
| `ARCH-P3-003` | `apps/backend/app/modules/identity/router.py` | `bootstrap_admin_endpoint` (L92–104) | Does not record `iam_sec.record_user_session` unlike `/register` and `/login`. | Record initial admin session in `iam_sec` for audit parity. |

---

## 8. Test Coverage & Verified Evidence

### Tests Executed in This Session (Safe, Isolated)
1. `uv run ruff check apps/backend/app/core apps/backend/app/main.py` → **PASS** (`All checks passed!`, exit `0`).
2. `uv run pytest apps/backend/tests/test_tenant_isolation.py apps/backend/tests/test_tenant_transaction_context.py -q --tb=short` → **PASS** (**27 passed**, exit `0`).
3. `uv run pytest apps/backend/tests/test_billing_configuration.py apps/backend/tests/test_payment_gateways_and_webhooks.py apps/backend/tests/test_scheduler_leadership.py apps/backend/tests/test_database_role_safety.py apps/backend/tests/test_url_threat_soar.py -q --tb=short` → **PASS** (**155 passed**, exit `0`).
   - **Total Isolated Backend Tests Verified:** **182 / 182 passed (100%)**.

### Blocked / Not Executed in This Read-Only Session
- **Frontend / Mobile Vitest (`pnpm test`), `pnpm lint`, `pnpm type-check`, `pnpm cspell`:** **Blocked** (`pnpm` CLI not found on `PATH` in this shell).
- **Live PostgreSQL 16 RLS, Celery Worker/Beat, MinIO, Mailpit, and Playwright E2E (`tests/e2e/playwright/*.spec.ts`):** **Not Executed** (read-only assessment; no live Docker stack started).
- **Missing Test Suites Identified:**
  - Concurrency / race-condition test for `reserve_quota` (`ARCH-P0-004`).
  - Stripe webhook timestamp replay test (`ARCH-P0-005`).
  - `platform_ops.tasks` import & queue-routing parity test (`ARCH-P0-002`).
  - Next.js `middleware.ts` server-side auth redirect tests (`ARCH-P1-004`).
  - Native iOS/Android Detox/Maestro device tests (push notifications, deep links, SecureStore, offline queue).

---

## 9. Recommended Remediation Roadmap

1. **Phase 1 — Immediate P0 Blockers (1–2 Days):**
   - Fix `deploy-prod.yml` (`MIGRATION_DATABASE_URL`), `platform_ops/tasks.py` (`AsyncSessionLocal`), and `docker-compose.yml` (`webhooks` queue).
   - Fix hardcoded `localhost:3001` in the 5 `customer-portal` integration panels and align `config.py` URLs.
   - Add `FOR UPDATE` / atomic update to `reserve_quota`, timestamp tolerance to `StripePaymentGatewayAdapter.verify_webhook_signature`, and tenant S3 prefix + SSRF validation in `tiktok/service.py`.
2. **Phase 2 — Security & Auth Hardening (2–4 Days):**
   - Enforce `tv` check in `/api/v1/auth/session`, implement global Redis token-bucket rate limiting, add Next.js `middleware.ts` route protection across all 3 portals, and fix `handle_payment_webhook` error swallowing.
3. **Phase 3 — Infrastructure, Mobile & Modularity (1–2 Weeks):**
   - Add `partner-portal` to `docker-compose.prod.yml`, add `pgbouncer` + resource limits + automated backup/rollback in `deploy-prod.yml`.
   - Migrate `offlineQueue.ts` out of `SecureStore`, configure `expo-notifications` + Universal/App Links + permissions across all 6 mobile apps, and refactor cross-module `models.py` imports.
