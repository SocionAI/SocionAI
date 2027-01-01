# Implementation Status & Milestone Tracking

Current architecture and functionality review is in [Solution Review](SOLUTION_REVIEW.md), with the [API operation inventory](API_OPERATION_INVENTORY.md).

## Cloud development checkpoint — 2026-12-29

At the official SocionAI main baseline, the partner authorization boundary, canonical seeded-account email lookup, and CRM masked-export policy are already present. Focused tests cover the partner API boundary, seed safety, and CRM PII redaction. Workflow entitlement reads and creation enforcement now share the same count of non-deleted approval workflows; browser automation setup now registers a fresh customer tenant per run.

The backend suite excluding guarded E2E passed after its migration-head assertion was updated to the repository's single current head (`20261228_0046`). Monorepo type-check passed in 12 packages, lint in 5 packages, and cspell checked 1,385 files with no issues using Node 26.13.1 and pnpm 12.25.1. The automation Playwright file lists four cases, but live browser E2E and Docker DEV startup were not run because no invocation-owned app stack was available. No migration or payment was initiated; renewal remains payment-confirmed.

Cloud commits remain local and unpushed: GitHub denied both branch push and PR creation with HTTP 403. No QA/PROD or laptop data was touched; live isolated E2E, Docker startup, GitHub CI, and final remote delivery remain pending.

The critical DEV audit gate passed on December 1, 2026. Its immutable checkpoint
is [the source-bound implementation report](../../reports/test-reports/platform-audit-20261201T095027451976Z-6125ba30/implementation-report.html)
and [critical gate manifest](../../reports/test-reports/platform-audit-20261201T095027451976Z-6125ba30/critical-gate.json).
The supported Marketing Automation backend, web and native interfaces are
implemented under the existing approval and await the final combined checkpoint.
Overall Prompt 33 remains **IN PROGRESS**. Historical pending
statements below describe earlier snapshots; they do not supersede this checkpoint.


**Document ID:** `PM-STAT-2026-001`  
**Last Updated:** December 29, 2026
**Operating Standard:** AGENTS.md Governance Lifecycle  
**Project:** Enterprise AI Business Growth & Marketing Automation Platform  

---

## Customer blog

Local implementation adds a public Customer web reader, a platform Super Admin editor with separate drafts and published revisions, and optional Android/iOS links to the canonical Customer blog. Configure `EXPO_PUBLIC_CUSTOMER_WEB_URL` for native apps and `API_INTERNAL_URL` when the Customer web server needs a private backend origin. Newsletters, Partner access, and tenant authoring are not included. See [ADR 0035](../adr/0035-platform-authored-customer-blog.md).

### Customer blog / footer — historical live deployment status (verified 2026-12-27)

The following status was verified against the local DEV Docker stack on 2026-12-27 (`docker compose ps`, live API calls, and direct DB queries); it is historical and is not current runtime verification:

| Item | Live now | Evidence |
| :--- | :--- | :--- |
| Seeded login accounts (`@socionai.example.com`) | **Working** | `POST /api/v1/auth/login` returned `200` with tokens for `admin@socionai.example.com` and `owner@socionai.example.com` |
| Blog DB schema (`cms_blog_posts`, `cms_blog_post_versions`) | **Not applied** | `information_schema.tables` returns 0 rows for `cms_blog%`; Alembic version is `20261226_0043` (blog migration `20261226_0044` not run) |
| Public blog API `GET /api/v1/public/blog/posts` | **Not live (404)** | Migration not applied and running backend predates the router mount |
| Customer web `/blog` route | **Not live (307 redirect)** | Running `web-customer` image predates the blog pages and footer changes |
| Footer social icons + newsletter signup | **Not live** | Shared footer changes exist only in the working tree; running containers were built earlier |

**Revalidation on 2027-01-01:** the read-only blog API probe timed out and the Customer web server on `localhost:3000` refused the connection, so the current deployed state and the presence of published posts could not be confirmed. The checked-in source includes the blog API router and migration `20261226_0044`; the public reader already renders a truthful “No posts yet” state for an empty published-post response and an unavailable state for API failures. The 2026-12-27 deployment findings still identify a likely rollout/configuration gap, but they are not proof of the current runtime cause. Do not apply the migration or rebuild shared containers without explicit approval.

## Marketing Automation development checkpoint

The backend, customer visual builder/run monitor and admin aggregate monitor are
implemented and undergoing integration verification. Six forced-RLS tables, a
transactional business-event outbox, immutable versions, saved delays, approval
integration, retries, idempotent command receipts and conservative AI recovery are
present. A disposable restricted-role run passed **28 scenarios**, including real
approval/rejection, actual API authorization, inbound event deduplication, crash
recovery, atomic commercial metering and migration history preservation:
`reports/test-reports/socionai-automation-d7578050aae040cba3f42e872beb3d41`.
The later partial-event fan-out quota regression passed separately in
`reports/test-reports/socionai-automation-6c90a46a6603493b8e9e4ff71cb98052`,
including unchanged history counts through migration downgrade and upgrade.
Contract and approval-permission diagnostics passed **49 cases**. These scopes
overlap earlier checks and are not a combined final test total.
These are development diagnostics, not the final source-bound release checkpoint.
Customer 38 and admin 7 new component cases, lint and native TypeScript checks
passed after focused UI review fixes. Mobile parity is implemented with 41
passing component cases, lint and native TypeScript checks. Actual browser journeys
and fresh Docker/PowerShell/full
quality verification remain pending. Marketing email/WhatsApp/webhook actions
remain unavailable until their actual consent/delivery contracts are connected.

## 1. Project Milestone Overview

**Prompt 33 verification notice:** Critical audit stabilization is **VERIFIED IN DEV**.
The checkpoint imported 1,241 case rows and 43 command rows, all passing. Its nine
HTML pages passed browser checks. Docker Compose, all PowerShell entry points,
native builds, restricted-role backend flows and portal workflows have recorded
results. This authorizes bounded Marketing Automation development, with live
provider execution and QA/PROD promotion still excluded. Pre-existing portal and
shared-shell work is preserved. See [the audit guide](PROMPT_33_AUDIT.md).

Late stabilization corrections include bounded native SMTP readiness, selected
uv validation, reduced-motion support across shared surfaces and accessible
authentication labels with password-manager hints. Native mail setup, capture,
restart and cleanup passed an intermediate smoke; both PowerShell engines passed
89 focused operations cases. These precede the final source-bound checkpoint.
The final Compose, browser and combined quality runs remain authoritative. Legacy
palette and navigation migration, live providers and native device testing are
separate unfinished scopes; no production-readiness claim is made.
Authenticated mobile review additionally found a header overlap; the shared
shell and organization selector now reflow with separate context/action rows.
Browser assertions verify their bounds. Real-flow navigation helpers await
verified environment metadata before replacing a document, preserving all
network error checks. The public report command now avoids unrelated cache
folders and selects complete generated audit indexes only.


The operational audit now checks all project PowerShell entry points, staged Git
validation, explicit environment Compose configurations and source-bound local
container builds. Disposable DEV startup and cleanup verification preserve all
existing services, volumes and credentials. New database authentication settings
apply only when initializing a fresh volume. Final results belong to timestamped
manifests; QA/PROD runtime actions and Marketing Automation remain gated.

The selected private runtimes are Python **3.15.2**, Node.js **26.13.1 LTS** and
uv **0.13.10**, with private pnpm **12.25.1** selected by `package.json`. CI reads the selected project version files; historical runtime
examples do not override the user's latest-stable directive. Test tools select
Vitest 5.1.2, jsdom 31.0.1 and React Vite plugin 6.3.0. Mobile dependency
remediation is installed; current build/bundle compatibility remains part of
the fresh checkpoint, and native/device execution is unverified.

Recent dependency diagnostics found **0 known JavaScript advisories across
1,043 resolved dependencies**. A static public OSV PyPI archive of **27,127
records** was matched locally against **62 installed Python packages**, with
**0 findings and 0 unsupported entries**. The inventory was never uploaded.
These are diagnostic database snapshots, not security or release sign-off.

| Intermediate diagnostic scope | Observed passing cases |
| --- | ---: |
| Backend excluding real-service E2E | 605 |
| Customer portal components | 63 |
| Focused cookie-session regressions | 28 |
| OAuth browser return | 19 |
| Focused backend OAuth | 6 |

These scopes can overlap and precede the final source freeze; do not sum them.
The full new checkpoint, backend E2E and browser results remain pending. No
final total or overall passing gate is claimed. Portal verification now requires
`build_provenance.py` evidence for both production bundles, including matching
source, selected Node version and asset digests. The backend image with current OAuth source
was rebuilt successfully; isolated runs still require a strict image/source
digest match. This does not establish E2E or final portal-bundle success. Checks run serially
within the available memory budget. `verify_backend_services.ps1 -VerifyPortals`
combines new isolated backend services, four existing portal journeys and two
cookie-session regressions; the separate 16-case theme/callback suite uses explicit
API fixtures.

OAuth browser returns now restore cookie identity, validate hashed short-lived
correlation context and submit a protected JSON POST callback. Existing GET
compatibility remains; backend state consumption locks the authorization row
against concurrent replay. Focused tests passed, but actual concurrent E2E and
live-provider verification are not inferred from them.

Database isolation requires restricted runtime roles, separate migration
credentials, and startup/connection enforcement as recorded in ADR-0015.
Existing databases are preserved; role provisioning is required before restarting
an older installation with privileged application credentials.

Restricted-role integration testing applied all 23 migrations and passed API and
worker readiness, but exposed registration audit writes without tenant context.
ADR-0018 requires explicit trusted context and atomic user/organization creation;
its real-service regression result remains a separate gate. Local portal readiness
and process-record timing fixes also require an actual browser rerun.
The next restricted-role run confirmed registration and its new regressions,
then exposed lost context after commit and invoice-number collisions between
tenants. ADR-0019 and ADR-0020 record the shared corrections; current-source
real-service and browser verification remain required.
A later diagnostic run passed 17 of 25 real-service cases; eight shared a
verified-webhook context-loss failure. The shared ingestion correction binds only
after signature, replay and database routing checks; its new run remains pending.
The subsequent restricted-role run passed all **25 real-service cases**, with no
failures or skips. These are diagnostic results before the package-manager switch;
its final quality/build and real-browser checkpoint still follows source freeze.

Live Stripe and Razorpay adapters are wired in `apps/backend/app/modules/billing/gateways/factory.py`
and fail closed with HTTP `503` (`BILLING_PROVIDER_UNAVAILABLE`) when credentials are missing outside
sandbox environments, though live payment execution has not yet been verified end-to-end. Remote QA/PROD deployment and
restore executors are also unavailable and fail closed; separate approval is
still required. Live external providers, native mobile packages/device tests and
the final combined workflow checkpoint remain unverified.

| Milestone | Scope & Deliverables | Status | Completion Date |
| :--- | :--- | :---: | :---: |
| **Milestone 1** | Governance, 15 Skills, 6 Rules, 8 Agents, 47 Docs, MCP Plan, Lifecycle Hooks | ✅ **COMPLETED** | Nov 24, 2026 |
| **Milestone 2** | Infrastructure Standardization (Docker Compose, Local Setup Suite, VPS, Vercel) | ✅ **COMPLETED** | Nov 24, 2026 |
| **Milestone 3** | Backend Foundation (FastAPI, SQLAlchemy 2.0 Async, Alembic, Celery, Redis, Pytest) | ✅ **COMPLETED** | Nov 24, 2026 |
| **Milestone 4** | Multi-Tenant SaaS Architecture, Organizations, Agencies, Teams & Memberships (Prompt 14) | ✅ **COMPLETED** | Nov 25, 2026 |
| **Milestone 5** | SaaS Subscriptions, Plans, Entitlement Engine, Invoices & Usage Metering (Prompt 15) | ✅ **COMPLETED** | Nov 25, 2026 |
| **Milestone 6** | Business Profile, Multi-Location Branches, Operating Hours, Catalogue, Brand & Verification (Prompt 16) | ✅ **COMPLETED** | Nov 25, 2026 |
| **Milestone 7** | Frontend Web Portals, Full-Stack E2E Suites & CI Quality Gates | ✅ **COMPLETED** | Nov 25, 2026 |
| **Milestone 8** | External Platform Integration Framework, OAuth 2.0 Vault, Account Mapping, Webhooks & Sync (Prompt 17) | ✅ **COMPLETED** | Nov 25, 2026 |
| **Milestones 9–30** | Social/Ad/SEO Channels, AI Studio, Scheduler, Approvals, Inbox, Campaigns, Automation, BI, CRM, SEO & Ops (Prompts 18–38) | ✅ **DEV / SANDBOX VERIFIED** | Dec 15, 2026 |

---

## 2. Milestone 2 Deliverables Summary

- [x] Forensically audited legacy carry-over files (`docker-compose.yml`, `setup_local.ps1`, `setup_deployment.ps1`, `VERCEL_DEPLOYMENT_GUIDE.md`).
- [x] Standardized `docker-compose.yml` for PostgreSQL 16 (`pgvector`), Redis 7.2, MinIO, FastAPI, Celery, and Next.js 15.
- [x] Created `docker-compose.override.example.yml` for development volume mounting and hot-reload.
- [x] Authored production multi-stage Dockerfiles (`Dockerfile.backend`, `Dockerfile.web-admin`, `Dockerfile.web-customer`).
- [x] Consolidated Windows local developer orchestrator into unified root [`enterprise.ps1`](../../enterprise.ps1) (`start`, `stop`, `status`, `logs`, `infra`, `migrate`, `seed`, `test`, `e2e`, `validate`).
- [x] Created root `.dockerignore` and master `.env.example` with zero committed secrets.
- [x] Modernized `setup_deployment.ps1` with automated database snapshot backups and zero-data-loss migrations.
- [x] Rewrote `VERCEL_DEPLOYMENT_GUIDE.md` establishing strict Vercel (Frontends) vs VPS (Backend/Workers/DB) boundaries.
- [x] Authored comprehensive guides: `LOCAL_DEVELOPMENT_GUIDE.md`, `DOCKER_GUIDE.md`, `VPS_DEPLOYMENT_GUIDE.md`.
- [x] Added `CLAUDE.md` pointer file for Anthropic / Claude Code cross-agent compatibility.
- [x] Validated all infrastructure configurations via `scripts/validate_infrastructure.ps1`.

---

## 3. Milestone 3 Deliverables & Verification Summary

### 3.1 Requirement Traceability
- **`REQ-FOUND-001` (FastAPI Application Gateway & Versioning):** Implemented modular monolith factory in `apps/backend/app/main.py` with versioned prefix `/api/v1/`, OpenAPI 3.1 JSON (`/openapi.json`), interactive Swagger UI (`/docs`), and ReDoc (`/redoc`).
- **`REQ-FOUND-002` (PostgreSQL 16 & SQLAlchemy 2.0 Async):** Implemented async engine (`asyncpg`), connection pool sanitization (`DISCARD ALL` checkin listener), `get_db_session` dependency with auto-commit/rollback, declarative base, UUID primary keys, UTC timestamps, soft-delete mixins, and Alembic baseline revision (`20261124_0001_baseline_schema.py`) in `apps/backend/alembic/`.
- **`REQ-FOUND-003` (Redis 7.2 Broker & Celery Worker):** Configured Redis connection pooling (`app/core/redis.py`), Celery application (`app/core/celery_app.py`) with prioritized queues (`publishing`, `ai_gen`, `sync`, `default`), and validation task (`app/modules/sample_jobs/tasks.py`) with submission and status querying endpoints.
- **`REQ-FOUND-004` (Baseline Security, Request Tracking & Health Probes):**
  - Correlation ID middleware (`X-Request-ID`, `X-Response-Time-MS`).
  - Request size defense middleware (`RequestSizeLimitMiddleware`, default 10MB, HTTP 413).
  - Configurable `TrustedHostMiddleware` via `ALLOWED_HOSTS`.
  - Production fail-safe configuration validator aborting startup on dev secrets or `DEBUG=True`.
  - Health endpoints (`/health`, `/health/live`, `/health/ready`, `/api/v1/health`) distinguishing application from dependency health with sanitized error reporting in non-debug mode.
- **`REQ-FOUND-005` (Automated Pytest Testing & Quality Gates):** Authored 40 comprehensive automated tests across 8 test suites in `apps/backend/tests/` verifying startup, health, config fail-safe, database session lifecycle, Redis connectivity, middleware, exceptions, and background workers.

### 3.2 Test & Quality Gate Metrics
- **Pytest Suite:** 40 passed in 8.94s (100% pass rate).
- **Linter (`ruff check apps/backend`):** All checks passed (0 errors, 0 warnings).
- **Formatter (`ruff format --check apps/backend`):** 34 files already formatted (0 files reformatted).
- **cSpell (`npx cspell lint`):** 33 backend files checked, 0 spelling errors.

---

## 4. Milestone 4 Deliverables & Verification Summary (Prompt 14)

### 4.1 Requirement Traceability
- **`REQ-TENANT-001` (Brand Identity - SocionAI Standards Centralization):**
  - Inspected and preserved official brand assets: `logo.png`, `SocionAI Brand Guidelines.pdf`, `SocionAI-Logo_New-Tagline_white.png`.
  - Consolidated centralized reference in `.agents/skills/brand-guidelines/SKILL.md` codifying SocionAI Red (`#E32200`), Black (`#100D08`), Cream (`#FBEEDB`), White (`#FFFFFF`), typography rules (Meiryo / Calibri), "The Pulse" geometry, and prohibited treatments.
- **`REQ-TENANT-002` (Organization Lifecycle Management):**
  - Implemented `Organization`, `OrganizationSettings`, and `OrganizationOwnershipHistory` models.
  - Endpoints under `/api/v1/organizations` for creation, retrieval, updates, suspension, reinstatement, ownership transfer, and soft-delete/archival.
- **`REQ-TENANT-003` (Memberships, Scoped RBAC & Invitation Management):**
  - Implemented `OrganizationMembership` supporting 5 roles: `OWNER`, `ADMIN`, `MEMBER`, `COLLABORATOR`, `VIEWER`.
  - Implemented `OrganizationInvitation` with cryptographically secure single-use URL-safe tokens, stored exclusively as SHA-256 hashes (`token_hash`), expiration enforcement, and accept/reject/revoke flows.
- **`REQ-TENANT-004` (Teams & Functional Departments):**
  - Implemented `Team` and `TeamMembership` models with unique naming within organization scope.
  - Enforced strict multi-tenant boundary: non-members cannot be assigned to organization teams.
- **`REQ-TENANT-005` (Agency & Client Access Delegation):**
  - Implemented `AgencyProfile`, `AgencyAccessRequest`, `AgencyClientRelationship`, and `AgencyEmployeeAssignment`.
  - Enforced isolation law: agencies and client organizations NEVER share data automatically; access requires explicit client approval with defined `granted_permissions` and optional `restricted_business_ids`.
- **`REQ-TENANT-006` (Tenant Context Resolution & Database Isolation):**
  - Derives `TenantContext` on every request from validated JWT identity and verified memberships/delegations. Never trusts client-supplied tenant IDs blindly.
  - Prepares PostgreSQL Row-Level Security injection (`SET LOCAL app.current_organization_id = :org_id;`).
- **`REQ-TENANT-007` (Audit Logging):**
  - Structured audit trail in `organization_audit_logs` tracking actor, action, resource, IP address, user agent, and payload diffs.
- **`REQ-TENANT-008` (Alembic Database Migration):**
  - Created migration revision `20261125_0002_multi_tenant_saas_schema.py` covering all 12 tables, foreign keys, unique constraints, and B-tree indexes. Verified with `alembic heads`.

### 4.2 Test & Quality Gate Metrics
- **Pytest Suite:** 82 passed in 11.34s (100% pass rate across 13 test modules).
- **Linter (`ruff check apps/backend`):** All checks passed (0 errors, 0 warnings).
- **Formatter (`ruff format --check apps/backend`):** Clean and compliant.
- **cSpell (`npx cspell lint`):** 50 backend python files checked, 0 spelling issues. All domain words (`socionai`, `ondelete`, `selectinload`, `uselist`) recorded in `cspell.json`.
- **Documentation Synchronized:**
  - `.agents/skills/brand-guidelines/SKILL.md`
  - `docs/architecture/TENANT_HIERARCHY.md`
  - `docs/database/TENANCY_DATABASE_SCHEMA.md`
  - `docs/security/TENANT_ISOLATION_AND_RBAC.md`
  - `docs/api/TENANCY_API_SPECIFICATION.md`

---

## 5. Milestone 5 Deliverables & Verification Summary (Prompt 15)

### 5.1 Requirement Traceability
- **`REQ-BILL-001` (Administrative Subscription Plans & Pricing Engine):**
  - Implemented `SubscriptionPlan`, `PlanFeature`, and `FeatureCatalogue` models in `apps/backend/app/modules/billing/models.py`.
  - Configurable pricing, billing cycles (`MONTHLY`, `YEARLY`, `QUARTERLY`, `LIFETIME`), currencies, trial periods, tier levels, feature allowances, and reset periods.
  - Endpoints under `/api/v1/plans` and `/api/v1/admin/plans`.
- **`REQ-BILL-002` (Centralized Feature Entitlement Engine & Guard):**
  - Centralized decision engine in `apps/backend/app/core/entitlements.py` (`check_entitlement`, `require_entitlement`).
  - Precedence order: Subscription State -> Administrative Overrides -> Plan Features -> Usage Quotas.
  - Returns structured `EntitlementDecision` and enforces HTTP 403 `EntitlementDeniedException` or HTTP 429 `QuotaExhaustedException`.
- **`REQ-BILL-003` (Concurrency-Safe Two-Phase Quota Reservations):**
  - Implemented 4-phase reservation lifecycle (`reserve_quota`, `confirm_usage`, `release_reservation`).
  - Backed by `UsageReservation`, `UsageRecord`, and `UsageAggregate` roll-ups for high-throughput quota checks without scanning raw logs.
  - Zero-penalty release on job cancellation or failure.
- **`REQ-BILL-004` (Subscription Lifecycle & Dunning Grace Period Policy):**
  - Finite state machine: `PENDING_ACTIVATION`, `TRIALING`, `ACTIVE`, `PAST_DUE`, `SUSPENDED`, `CANCELLED`, `EXPIRED`.
  - Enforced 7-day read-only dunning grace period on `PAST_DUE` (read operations allowed; outbound publishing and AI generation blocked with `PAYMENT_PAST_DUE_RESTRICTION`).
  - Full transition audit trail in `SubscriptionHistory`.
- **`REQ-BILL-005` (Financial Invoicing, Decimal Math & Coupons):**
  - Sequential tax invoice numbering: `INV-{YYYY}-{count:06d}`.
  - Exact financial arithmetic with Python `Decimal` and PostgreSQL `NUMERIC(12, 2)` with `ROUND_HALF_UP`.
  - Itemized `InvoiceLineItem`, tax rate computation, and configurable `Coupon` promotional vouchers with redemption tracking (`CouponRedemption`).
- **`REQ-BILL-006` (Payment Gateway Port & Idempotent Webhook Processing):**
  - Standardized `PaymentGatewayPort` interface (`apps/backend/app/modules/billing/gateways/base.py`).
  - Implemented `SandboxMockPaymentGatewayAdapter` (for deterministic zero-cost testing), `StripePaymentGatewayAdapter`, and `RazorpayPaymentGatewayAdapter`.
  - HMAC signature verification and deduplicated idempotent webhook execution via `PaymentWebhookEvent`.
- **`REQ-BILL-007` (Strict Multi-Tenant Billing Isolation):**
  - All billing data and subscriptions strictly partitioned by `organization_id: UUID`.
  - Cross-tenant invoice inspection or subscription mutation blocked with HTTP 404/403.
- **`REQ-BILL-008` (Alembic Database Migration):**
  - Created migration revision `20261125_0003_saas_subscription_billing_schema.py` defining all 17 tables, foreign keys, unique constraints, and B-tree indexes. Verified via `alembic heads`.

### 5.2 Test & Quality Gate Metrics
- **Pytest Suite:** 120 passed in 3.53s (100% pass rate across 20 test modules).
- **Linter (`ruff check apps/backend`):** All checks passed (0 errors, 0 warnings).
- **Formatter (`ruff format --check apps/backend`):** 71 files already formatted, 0 reformatted.
- **cSpell (`npx cspell lint`):** 20 backend test files and 13 billing module files checked, 0 spelling issues. All domain words registered in `cspell.json`.
- **Documentation Synchronized:**
  - `docs/billing/BILLING_ARCHITECTURE.md`
  - `docs/subscriptions/SUBSCRIPTION_LIFECYCLE.md`
  - `docs/api/BILLING_API_SPECIFICATION.md`
  - `docs/project-management/IMPLEMENTATION_STATUS.md`

---

## 6. Milestone 6 Deliverables & Verification Summary (Prompt 16)

### 6.1 Requirement Traceability
- **`REQ-BIZ-001` (4-Tier Multi-Tenant Business Hierarchy):**
  - Implemented `Platform ➔ Organization ➔ Business ➔ BusinessLocation / Branch` in `apps/backend/app/modules/business/models.py`.
  - Multiple businesses per organization with strict cross-organization tenant isolation and explicit agency-client delegation (`restricted_business_ids`).
- **`REQ-BIZ-002` (Configurable Taxonomy & Business Lifecycle):**
  - Implemented hierarchical `BusinessCategory` (`parent_id`) and `BusinessIndustry` with activation/deactivation and default seeding.
  - Full CRUD, search, filtering, activate/deactivate, archival (`is_deleted`), and quota-verified restoration.
- **`REQ-BIZ-003` (Multi-Location Branches, Geo & International Addresses):**
  - Implemented `BusinessLocation` supporting international addresses (optional `state` and `postal_code`), validated latitude (`[-90, 90]`) and longitude (`[-180, 180]`), branch search/filtering, and atomic primary branch switching.
- **`REQ-BIZ-004` (Timezone-Aware Operating Hours & Special Closures):**
  - Implemented `BusinessOperatingHours` (split shifts, closed days, 24h flag) and `BusinessSpecialHours` (holiday closures & custom date schedules) with `ZoneInfo`-based status resolution (`get_location_operating_status`).
- **`REQ-BIZ-005` (Products & Services Catalogue with Branch Overrides):**
  - Implemented `BusinessProductCategory`, `BusinessProductService` (`PRODUCT` / `SERVICE`), and `BranchProductOverride` (`price_override`, `is_available_override`) with zero ecommerce checkout coupling.
- **`REQ-BIZ-006` (Customer Brand Independence):**
  - Implemented `BusinessBrandProfile` and `BusinessBrandAsset` maintaining customer business logos, palettes, fonts, tone, and AI visual preferences strictly separate from SocionAI platform branding.
- **`REQ-BIZ-007` (Business/Branch Scoped RBAC, Audit & Verification):**
  - Implemented `BUSINESS_ROLE_PERMISSIONS`, `authorize_business_access`, `BusinessMemberAssignment`, `BusinessAuditLog`, and internal `BusinessVerificationRequest` / `BusinessVerificationHistory` clearly separated from external third-party verification.
- **`REQ-BIZ-008` (Subscription Quotas, Readiness & Alembic Migrations):**
  - Integrated concurrency-safe `SELECT ... FOR UPDATE` row locking and Prompt 15 `check_entitlement` for `business.count` and `branch.count` quotas.
  - Implemented `BusinessIntegrationPlaceholder` with strict schema-level rejection of plaintext credential keys.
  - Authored Alembic revisions `20261125_0004_business_profile_branch_schema.py` and `20261125_0006_business_audit_and_rls.py` (head `20261125_0006`).

### 6.2 Test & Quality Gate Metrics
- **Pytest Suite:** 158 automated unit/integration tests and 5 live backend E2E tests passing (including all 20 Prompt 16 verification scenarios).
- **Linter (`ruff check apps/backend`):** All checks passed (0 errors).
- **Formatter (`ruff format --check apps/backend`):** All files compliant.
- **cSpell (`npx cspell lint`):** Zero spelling issues across backend Python and Markdown documentation.
- **Documentation Synchronized:**
  - `docs/business-management/BUSINESS_ARCHITECTURE.md`
  - `docs/business-management/OPERATING_HOURS_AND_LOCATIONS.md`
  - `docs/business-management/BUSINESS_VERIFICATION.md`
  - `docs/api/BUSINESS_API_SPECIFICATION.md`
  - `docs/database/BUSINESS_DATABASE_SCHEMA.md`
  - `docs/architecture/BUSINESS_HIERARCHY_AND_ACCESS.md`
  - `docs/security/BUSINESS_RBAC_AND_ISOLATION.md`
  - `docs/integrations/BUSINESS_PLATFORM_READINESS.md`
  - `docs/project-management/IMPLEMENTATION_STATUS.md`




---

## Milestone 7 — Frontend Web Portals, E2E Test Suite, and CI Quality Gates

**Status:** ✅ COMPLETED  
**Date:** 2026-11-25  
**Branch:** main  

### 7.1 Deliverables

#### JavaScript/TypeScript Monorepo (pnpm + Turborepo)
- **pnpm workspace** (`pnpm-workspace.yaml`) + **Turborepo** (`turbo.json`) with tasks: `build`, `lint`, `type-check`, `test`, `dev`.
- **Shared packages:**
  - `@socion/config`: Shared ESLint flat config (`eslint.library.mjs`), TypeScript base configs for Next.js and library targets.
  - `@socion/ts-types`: Complete TypeScript DTOs derived from live FastAPI OpenAPI schema: `AuthSessionData`, `UserProfile`, `Organization`, `Business`, `BusinessLocation`, `BrandProfile`, `SubscriptionPlan`, `Subscription`, `UsageSummary`, `Invoice`, `BillingProfile`, `Coupon`, `HealthResponse`, `JobStatusResult`, etc.
  - `@socion/ui`: Shared React component library — `BrandLogo`, `PulseCard`, `StatusBadge`, `ThemeToggle`, `ApiClient` class, `apiRequest`, typed `ApiClientError` (RFC 7807). Full SocionAI brand guidelines implemented (The Pulse motif, solid-fill law, Meiryo typography, brand palette CSS variables).

#### Admin Portal (`apps/web-admin`, port 3000)
- Next.js 15 App Router, React 19, TypeScript strict, Tailwind CSS v4.
- **Components:** `AdminAuthGate` (login + bootstrap), `AdminDashboard`, `HealthAndJobsPanel`, `AdminOrganizationsPanel`, `AdminBillingPanel`, `AdminTaxonomyBusinessPanel`.
- **State:** Zustand `useAdminSessionStore` with localStorage persistence.
- **Build:** ✅ `next build` successful — route `/` = 12.4 kB.

#### Customer Portal (`apps/web-customer`, port 3001)
- Next.js 15 App Router, React 19, TypeScript strict, Tailwind CSS v4.
- **Components:** `CustomerAuthGate` (login + register), `CustomerDashboard` with org-switcher, `WorkspaceTeamPanel`, `BusinessesPanel`, `BillingUsagePanel`.
- **State:** Zustand `useCustomerSessionStore` with org-switcher support.
- **Build:** ✅ `next build` successful — route `/` = 13.4 kB.

### 7.2 Quality Gate Results

| Gate | Result |
|------|--------|
| `pnpm lint` (ESLint across 5 packages) | ✅ 4/4 successful |
| `pnpm type-check` (TypeScript strict, `tsc --noEmit`) | ✅ 4/4 successful |
| `pnpm test` (Vitest: @socion/ui × 5, web-admin × 1, web-customer × 1) | ✅ 7/7 tests passing |
| `pnpm build` (Next.js 15 production build) | ✅ 2/2 successful |
| `pnpm cspell` (235 files checked) | ✅ 0 issues |
| `pytest apps/backend/` (unit + integration) | ✅ 151+ tests passing |

### 7.3 E2E Test Suite

#### Backend E2E (`apps/backend/tests/e2e/`)
- `test_e2e_infra_and_worker.py`: Live health probes (DB/Redis/S3), Celery worker execution, PostgreSQL RLS verification.
- `test_e2e_auth_tenancy_billing_business.py`: Full 7-step lifecycle — bootstrap admin, create plan/coupon/taxonomy, register Tenant A+B, subscription checkout, usage reservation, business/branch/brand, cross-tenant isolation.

#### Frontend E2E (Playwright, `tests/e2e/playwright/`)
- `admin-portal.spec.ts`: 6 specs — brand logo, bootstrap/login, navigation tabs, plan creation, theme toggle, sign out.
- `customer-portal.spec.ts`: 7 specs — brand logo, registration, workspace/businesses/billing tabs, org switcher, theme toggle, sign out.
- `playwright.config.ts`: Chromium, HTML + JSON reports, trace on first retry, screenshots on failure.

#### Combined HTML Report
- `scripts/testing/generate_e2e_report.py`: Generates `reports/e2e/e2e_report.html` from backend evidence JSON + Playwright JSON results.

### 7.4 Docker & Infrastructure (All 7 Containers Healthy)
- `docker-compose.yml`: PostgreSQL 16 + pgvector (`pgvector/pgvector:pg16`), Redis 7.2 (`redis:7.2-alpine`), S3 Object Store (`docker.io/pgsty/silo:latest`), `backend`, `worker`, `web-admin` (`:3000`), and `web-customer` (`:3001`) — all 7 services verified `Up (healthy)`.
- Fixed `infrastructure/docker/Dockerfile.web-admin` & `infrastructure/docker/Dockerfile.web-customer` (`NEXT_OUTPUT=standalone` and root `tsconfig.base.json` copy) plus `apps/backend/pyproject.toml` runtime `celery[redis]` & `packaging` dependencies.

### 7.5 Fixes Applied
- `packages/ts-types/eslint.config.mjs`: Corrected broken import path.
- `packages/ui/src/api-client.ts`: Added `ApiClient` class + `generateIdempotencyKey` alias; removed Webpack `process.env.NEXT_PUBLIC_API_URL` mutation bug during `next build`.
- `packages/ui/src/components/ThemeToggle.tsx`: Made `theme`/`onToggle` props optional (self-managed mode).
- `packages/ui/src/components/BrandLogo.tsx`: Added `"md"` and `"lg"` size aliases + `MutationObserver` on `<html>.dark` for reactive light/knockout-white logo switching.
- All `PulseCard action=` props renamed to `actions=` (7 files).
- `BusinessesPanel`: Made `onNavigateBilling` prop optional; removed unused `CustomerDashboard.tsx` and duplicate icon SVGs; centralized SocionAI brand guidelines into `.agents/skills/brand-guidelines/SKILL.md`.
- `apps/web-admin/next.config.ts`, `apps/web-customer/next.config.ts`: Made `output: "standalone"` conditional on `NEXT_OUTPUT` env var (fixes Windows EPERM symlink error).
- `apps/web-admin/src/components/HealthAndJobsPanel.tsx` & `AdminAuthGate.tsx`: Aligned readiness field (`dependencies.database`) and switched placeholder to `@socionai.example.com`.
- `apps/web-customer/src/components/WorkspaceTeamPanel.tsx`: Replaced invalid `MANAGER` role option with `COLLABORATOR`.
- `cspell.json`: Ignored generated build/test caches and registered verified domain terms cleanly (`0` issues across `247` files).
- `AdminBillingPanel.tsx`: Fixed enum values (`STANDARD/AGENCY/ENTERPRISE/CUSTOM`, `MONTHLY/YEARLY/QUARTERLY`).

### 7.6 Full-Stack Verification, Role Seeding & Hardening Fixes
- **`apps/backend/app/core/database.py`:** Fixed `receive_checkin` pool hook (`rollback` + `RESET ALL;` + `commit`) eliminating `InFailedSQLTransactionError` on pooled `asyncpg` checkouts; added `test_receive_checkin_resets_session_safely`.
- **`apps/backend/app/modules/identity/services.py`:** Added `.limit(1)` to `bootstrap_first_platform_admin` so multiple platform admin records cleanly return HTTP `409 Conflict`.
- **`apps/backend/app/modules/billing/services.py`:** Generated sequential sandbox invoices inside mock checkout sessions and fixed `generate_invoice` ORM relationship attachment before flush to prevent `MissingGreenlet`.
- **`apps/backend/app/modules/business/services.py`:** Added `await db.flush()` after `Business` and `BusinessLocation` creation before inserting `BusinessAuditLog` foreign-key references.
- **`apps/backend/app/modules/tenancy/router.py`:** Enabled Platform Admin audit-log inspection (`GET /api/v1/organizations/{organization_id}/audit-logs`) with explicit `app.current_organization_id` RLS transaction context while preserving `AUDIT_READ` isolation for tenant callers.
- **Role Seeding (`scripts/seed_default_accounts.py` + `enterprise.ps1 -Action seed`):** Idempotent dev/sandbox seeding across all roles (`admin@socionai.example.com`, `owner@socionai.example.com`, `orgadmin@socionai.example.com`, `member@socionai.example.com`, `collaborator@socionai.example.com`, `viewer@socionai.example.com`, `agency@socionai.example.com`), documented in `README.md`.
- **Verified Quality & E2E Execution Results:**
  - `.\enterprise.ps1 -Action validate`: All infrastructure checks passed.
  - `.\enterprise.ps1 -Action test`: Ruff lint/format clean, `158` backend Pytest tests passed (`0` failures), `turbo run lint` (4/4), `turbo run type-check` (4/4), `turbo run test` clean, `cspell lint` (`247` files, `0` issues).
  - `.\enterprise.ps1 -Action e2e`: Backend Real-Service E2E (`5/5` passed — `64` HTTP traces, `5` infra checks, `6` isolation checks) + Playwright Browser E2E (`4/4` specs passed with `0` runtime errors and `11` embedded screenshots) -> `reports/e2e/e2e_report.html`.
  - Documentation added: `docs/testing/E2E_TESTING_GUIDE.md`.

---

## 8. Milestone 8 Deliverables & Verification Summary (Prompt 17)

### 8.1 Requirement Traceability
- **`REQ-INT-001` (10-Provider Registry & Verified Capability Matrix):** Implemented `IntegrationProvider`, `ProviderCapability`, `ProviderOAuthConfig`, and idempotent seeding for Google Business Profile, Facebook, Instagram, LinkedIn, X, YouTube, Pinterest, WhatsApp Business Platform, Google Ads, and Google Analytics, accurately distinguishing supported vs unsupported API capabilities.
- **`REQ-INT-002` (OAuth 2.0 + PKCE Security & Connection Lifecycle):** Implemented single-use expiring `OAuthAuthorizationSession` (hashed `state`/`nonce`, AES-GCM encrypted PKCE `code_verifier`, allow-listed `redirect_uri`, CSRF/replay/cancellation guards) and non-destructive `IntegrationConnection` lifecycle (`PENDING`, `CONNECTED`, `EXPIRED`, `REAUTHORIZATION_REQUIRED`, `DISCONNECTED`, `ERROR`, `SUSPENDED`).
- **`REQ-INT-003` (AES-256-GCM Token Vault & Key Rotation):** Implemented `TokenVaultService` and `KeyManagementProvider` (`LocalEnvKeyManagementProvider`) using per-call `os.urandom(12)` IVs, tenant/connection AAD binding, multi-version key rotation (`rotate_encryption_key`), upstream revocation, and recursive secret redaction (`redact_sensitive_fields`).
- **`REQ-INT-004` (External Account Discovery, Business/Branch Mapping & Quotas):** Implemented `ExternalAccount`, `BusinessIntegrationMapping` with duplicate prevention, agency `restricted_business_ids` & branch RBAC enforcement, and concurrency-safe Prompt 15 entitlement checks (`integration.connections.max` & category quotas).
- **`REQ-INT-005` (SSRF Guard, Signed Webhooks, Sync Workers & Resilience):** Implemented `app/core/ssrf.py`, `WebhookRoutingIndex` + `WebhookSubscription` + `WebhookEvent` (HMAC-SHA256 verification, 5-min replay defense, Redis/DB deduplication, dead-letter transitions), `SyncJob` + `SyncCheckpoint` (provider-policy sync intervals on Celery `"sync"` queue), and `ProviderRateLimitState` (per-tenant bucket isolation, `Retry-After` jitter backoff, circuit breakers, no-retry on permanent 401/403).
- **`REQ-INT-006` (Alembic Migration & PostgreSQL RLS):** Added `20261125_0007_integration_framework_schema.py` enabling and forcing `app.current_organization_id` RLS on all 12 tenant-owned integration tables.

### 8.2 Documentation Synchronized
- `docs/integrations/integration-architecture.md`
- `docs/integrations/provider-capability-matrix.md`
- `docs/integrations/oauth-architecture.md`
- `docs/integrations/token-vault.md`
- `docs/integrations/webhook-framework.md`
- `docs/integrations/synchronization-framework.md`
- `docs/integrations/rate-limits-and-resilience.md`
- `docs/integrations/provider-configuration.md`
- `docs/security/integration-security.md`
- `docs/adr/0002-integration-framework-module.md`
- `docs/architecture/ARCHITECTURE_DECISIONS.md`
- `docs/database/DATA_DICTIONARY.md`
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 8.3 Test & Quality Gate Metrics
- **Pytest Unit/Integration Suite:** `174` tests passing (`0` failures, `0` skipped), including full mock-provider, Token Vault, OAuth PKCE/replay, cross-tenant/agency/branch isolation, webhook replay/dedup, SSRF, and sync resilience coverage.
- **Live Backend E2E Suite:** `5` tests passing (`0` failures) across live PostgreSQL 16 (23 RLS tables verified enabled + forced), Redis 7.2, Silo S3, Celery worker (`run_integration_sync_task` & `process_webhook_event_task` registered on `sync`), and FastAPI (`22` endpoints under `/api/v1/integrations/*` verified in OpenAPI).
- **Linter & Formatter:** `ruff check apps/backend` clean; `ruff format --check apps/backend` (`114` files compliant).
- **cSpell (`npx cspell lint`):** `197` backend and Markdown files checked with `0` spelling issues.

---

## 9. Milestone 9 Deliverables & Verification Summary (Prompt 18)

### 9.1 Verified Google Business Profile Scope & Architecture
- **Federated `v1` + Required Legacy `v4` Client (`apps/backend/app/modules/integrations/gbp/client.py`):**
  - Account Management API v1 (`mybusinessaccountmanagement.googleapis.com/v1`), Business Information API v1 (`mybusinessbusinessinformation.googleapis.com/v1` with explicit `readMask`/`updateMask` and `validateOnly`), Notifications API v1 (`mybusinessnotifications.googleapis.com/v1`), and My Business API v4 (`mybusiness.googleapis.com/v4` for Reviews, Review Replies, Local Posts, and Media).
  - Normalized error mapping for `0 QPM` (`QUOTA_EXCEEDED_0_QPM`), Workspace admin restrictions (`WORKSPACE_ADMIN_DISABLED`), `OAUTH_REVOKED`, `LOCATION_NOT_VERIFIED`, `INVALID_UPDATE_MASK`, `GBP_REGULAR_HOURS_REQUIRED`, and `UNSUPPORTED_OPERATION`.
  - **Enforced Deprecations & Limitations:** Explicitly rejects discontinued Q&A calls and `NEW_QUESTION`/`NEW_ANSWER` Pub/Sub types (discontinued November 3, 2025), customer review deletion (`400 UNSUPPORTED_OPERATION`), Product post creation via `localPosts`, and edits/replies on unverified locations.
- **Channel Adapter, Diff/Sync Engine & Service Layer (`adapter.py`, `sync_engine.py`, `service.py`):**
  - Reuses Prompt 17 OAuth 2.0 + PKCE, AES-256-GCM `TokenVaultService` (with automatic near-expiry and `401` token refresh recovery), `WebhookRoutingIndex` + `WebhookEvent` Pub/Sub push verification/deduplication, `ProviderRateLimitState`, and `IntegrationAuditLog`.
  - Reuses Prompt 16 `Business`, `BusinessLocation`, `BusinessOperatingHours`, and `BusinessSpecialHours` with field-level diff inspection and selective bidirectional `import_to_socionai` / `push_to_google` sync.
  - Supports customer review inbox/filtering + manual reply create/update/delete (no AI auto-reply), local post draft/schedule/publish/update/delete (`STANDARD`, `EVENT`, `OFFER`, `ALERT`), and SSRF-validated media management.
- **Database Schema & RLS (`20261125_0008_google_business_profile_schema.py`):**
  - Added `google_business_accounts`, `google_business_locations`, `google_business_location_mappings`, `google_business_reviews`, `google_business_posts`, `google_business_media`, and `google_business_sync_logs` — all enforcing `organization_id` and PostgreSQL `ENABLE` + `FORCE ROW LEVEL SECURITY`.
- **Celery Workers & Customer Portal UI:**
  - Added Celery Beat sweep (`run_gbp_scheduled_posts_sweep_task` on `publishing`, 60s interval) + tenant-scoped post dispatch and review sync tasks (`sync`), plus the `GoogleBusinessPanel` tab (`apps/web-customer/src/components/GoogleBusinessPanel.tsx`) and `@socion/ts-types` contracts.

### 9.2 Documentation Synchronized
- `docs/integrations/GOOGLE_BUSINESS_PROFILE.md`
- `docs/integrations/google-business-profile/{overview,setup,oauth,accounts-and-locations,business-information,reviews,posts,synchronization,api-limitations}.md`
- `docs/database/DATA_DICTIONARY.md`
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 9.3 Verified Test & Quality Gate Metrics
- **Quality Gate (`.\enterprise.ps1 -Action test`):** Ruff check/format (`134` backend files) clean; Backend Pytest unit/integration suite (`184` tests passing, `0` failures, `0` skipped); `turbo run lint` & `turbo run type-check` (`4/4` packages); Vitest customer component suite (`2/2` passing); `cspell` (`302` files, `0` issues).
- **Live Full-Stack E2E (`.\enterprise.ps1 -Action e2e`):** Backend Real-Service E2E (`6/6` passed across live PostgreSQL 16 with `30` verified RLS tables, Redis 7.2, Silo S3, Celery, and FastAPI — `101` HTTP traces, `5` infra checks, `8` isolation checks) + Playwright Chromium E2E (`4/4` specs across `admin-portal.spec.ts` and `customer-portal.spec.ts` with `0` console/page errors and `12` screenshots including `10b-customer-google-business.png`).

---

## 10. Milestone 10 Deliverables & Verification Summary (Prompt 19)

### 10.1 Verified Meta (Facebook Pages & Instagram Professional) Architecture
- **Graph API Target & Capabilities (`apps/backend/app/modules/integrations/meta/client.py`, `adapter.py`, `catalogue_data.py`):**
  - Graph API `v27.0` (`META_GRAPH_API_VERSION` configurable; incorporates v22.0+ metric consolidation effective April 21, 2025 replacing `impressions`/`plays`/`page_fans` with `views`, `page_follows`, `page_views_total`, `page_post_engagements`, `page_media_view`).
  - Canonical keys `facebook` & `instagram` plus registered alias resolution (`meta_facebook`, `meta_instagram`) inside `resolve_provider()`, `PROVIDER_SEEDS_BY_KEY`, and `get_integration_adapter()`.
  - Supports both **Facebook Login for Business** (`fb_exchange_token` ~60-day long-lived tokens + per-Page Access Tokens vaulted with AES-256-GCM AAD `org:{org_id}|conn:{conn_id}|page:{page_id}`) and **Instagram Login** (`ig_exchange_token` / `ig_refresh_token` for `instagram_business_*` scopes), explicitly rejecting `PERSONAL` Instagram accounts (`BUSINESS` / `MEDIA_CREATOR` required).
  - Explicitly enforces and surfaces unsupported API constraints: personal Facebook profile posting deprecated since 2018, Instagram caption edits after publish (`422`), Instagram Story interactive link stickers, `CAROUSEL` API cap of 10 items, and strict exclusion of AI generation, auto-replies, and WhatsApp messaging.
- **Database Schema & RLS (`apps/backend/alembic/versions/20261125_0009_meta_integration_schema.py`):**
  - Added 8 tenant-isolated tables: `meta_facebook_pages`, `meta_instagram_accounts`, `meta_business_mappings`, `meta_social_posts`, `meta_social_post_targets`, `meta_social_comments`, `meta_insight_snapshots`, and `meta_sync_logs` — all enforcing `organization_id` and PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY`.
- **Publishing, Comments Moderation, Insights, Webhooks & Celery Workers (`service.py`, `validators.py`, `tasks.py`, `router.py`):**
  - Single-platform and unified cross-platform publishing workflow (`DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, `PUBLISHING`, `PUBLISHED`, `FAILED`, `CANCELLED`), Instagram 3-step async container lifecycle (`media` -> `status_code=FINISHED` -> `media_publish`), `content_publishing_limit` quota checks (`code=9, error_subcode=2207042`), SSRF URL defense (`validate_external_url_sync`), `Idempotency-Key` deduplication, isolated target retry, and Celery Beat scheduled dispatch (`publishing` queue, 60s).
  - Manual-only comment moderation (`comments:view`, `comments:moderate`: reply, hide/unhide, delete), verified Insights sync, and Meta Webhook (`hub.challenge` + `X-Hub-Signature-256`) ingestion on the Celery `sync` queue.
- **Customer Portal UI & Types (`apps/web-customer/src/components/MetaSocialPanel.tsx`, `@socion/ts-types`):**
  - Added `MetaSocialPanel` under the **"Meta Social"** tab (`apps/web-customer/src/app/page.tsx`) with Facebook/Instagram auth flow connect, Page/IG discovery & business mapping cards, cross-platform post composer, manual comments moderation, and Insights cards. (`apps/mobile/` scaffold is not yet created in the monorepo and remains deferred.)

### 10.2 Documentation Synchronized
- `docs/integrations/META.md` & `docs/integrations/meta/{overview,app-setup-and-review,authentication,facebook-pages,instagram-accounts,publishing,comments-and-moderation,insights,webhooks,api-limitations}.md`
- `docs/integrations/provider-capability-matrix.md`
- `docs/database/DATA_DICTIONARY.md`
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 10.3 Verified Final Quality & E2E Metrics
- **Unit/Integration Suite (`pytest apps/backend/tests -m "not e2e"`):** `193` tests passing (`0` failures, `0` skipped, `0` warnings).
- **Linter & Formatter (`ruff check`, `ruff format`):** `142` backend files compliant (`0` errors).
- **Frontend Monorepo (`pnpm lint`, `pnpm type-check`, `pnpm test`, `pnpm build`):** 4/4 packages linted & type-checked cleanly; Vitest `9` tests passing (`@socion/ui` `5`, `web-admin` `1`, `web-customer` `3`); Next.js production builds clean (`web-admin`, `web-customer`).
- **Live Full-Stack E2E (`.\enterprise.ps1 -Action e2e`):** Backend Real-Service E2E (`7/7` passed across live PostgreSQL 16 with `38` verified RLS tables, Redis 7.2, Silo S3, Celery, and FastAPI) + Playwright Chromium E2E (`4/4` specs across `admin-portal.spec.ts` and `customer-portal.spec.ts` including `10c-customer-meta-social.png` with `0` console/page errors).

---

## 11. Milestone 11 Deliverables & Verification Summary (Prompt 20)

### 11.1 Verified LinkedIn Professional & Organization Architecture
- **API Version & Protocol Compliance (`apps/backend/app/modules/integrations/linkedin/client.py`, `adapter.py`, `catalogue_data.py`):**
  - Updated LinkedIn API target from sunset `202411` to **`202611`** (`Settings.LINKEDIN_API_VERSION` configurable), enforcing mandatory `LinkedIn-Version` (`YYYYMM`) and `X-Restli-Protocol-Version: 2.0.0` headers on all `/rest/*` calls and replacing deprecated `/v2/ugcPosts`, `/v2/shares`, `/v2/assets`, and `r_liteprofile`.
  - Supports separated product profiles (`COMMUNITY_MANAGEMENT` for Company Pages vs `MEMBER_SHARE_OIDC` for OpenID Connect `/v2/userinfo` + Share on LinkedIn), 60-day access tokens, conditional partner 365-day refresh tokens, and clean `REAUTHORIZATION_REQUIRED` flagging when self-serve tokens expire without refresh grants.
  - Preserves conservative **900s (15-minute)** default synchronization interval to protect LinkedIn's strict 24h midnight-UTC rate limits, with Organization Social Action Notifications HMAC webhooks (`GET ?challengeCode=<uuid>` JSON response & `POST X-LI-Signature` verified over `hmacsha256=` + raw body bytes).
- **Database Schema & RLS (`apps/backend/alembic/versions/20261125_0010_linkedin_integration_schema.py`):**
  - Added 7 tenant-isolated tables: `linkedin_member_profiles`, `linkedin_organizations`, `linkedin_business_mappings`, `linkedin_posts`, `linkedin_comments`, `linkedin_analytics_snapshots`, and `linkedin_sync_logs` — all enforcing `organization_id`, composite `(organization_id, created_at DESC)` B-Tree indexes, and PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` (`45` verified RLS tables total).
- **Multi-Format Publishing, Manual Moderation, Gated Analytics & Workers (`validators.py`, `service.py`, `router.py`, `tasks.py`):**
  - Supports `TEXT` (`<= 3,000` chars), `ARTICLE`, `IMAGE` (`<= 5 MB`), `MULTI_IMAGE` (`2–20` items), `VIDEO` (`MP4`, `75 KB – 500 MB`), `DOCUMENT` (`PDF/PPT/DOC`, `<= 100 MB` / `<= 300` pages), and `POLL` (`2–4` options) via S3 SigV4 presigned URLs, 3-step `/rest/images`, `/rest/videos`, `/rest/documents` uploads, and `/rest/posts`, plus SocionAI Celery Beat scheduled dispatch (`publishing` queue, 60s interval) with idempotency keys and ACL role enforcement (`ADMINISTRATOR` / `CONTENT_ADMIN`).
  - Explicitly rejects unsupported operations: native LinkedIn `scheduled_at` parameter, private InMail messaging, unverified/non-admin org publishing, SSRF URLs, automatic AI comment replies, and member analytics without restricted `r_member_postAnalytics`.
- **Customer Portal UI & Types (`apps/web-customer/src/components/LinkedInSocialPanel.tsx`, `@socion/ts-types`):**
  - Added `LinkedInSocialPanel` under the **"LinkedIn"** tab (`apps/web-customer/src/app/page.tsx`) with OAuth profile connect, Member & Organization Page ACL discovery cards, Business/Branch mapping, Multi-Format Composer, Manual Comments Moderation, and Share/Follower/Page Analytics cards. (`apps/mobile/` remains absent from the monorepo and is deferred until mobile project initialization.)

### 11.2 Documentation Synchronized
- `docs/integrations/LINKEDIN.md` & `docs/integrations/linkedin/{overview,app-setup-and-review,authentication,organizations-and-members,publishing,media-uploads,comments-and-engagement,analytics,webhooks,api-limitations}.md`
- `docs/integrations/provider-capability-matrix.md`
- `docs/database/DATABASE_DESIGN.md` & `docs/database/DATA_DICTIONARY.md`
- `docs/architecture/API_ARCHITECTURE.md`
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 11.3 Verified Verification & Live E2E Metrics
- **Lint & Spell Hygiene:** Verified `cspell` (`0` unknown issues), `ruff check`, and `ruff format --check` across all Python backend files; TypeScript `pnpm type-check` and `pnpm lint` clean across all workspace packages; Vitest component suite passing across `@socion/ui`, `web-admin`, and `web-customer` (`LinkedInSocialPanel` covered).
- **Database Migration & Live E2E:** Alembic verified through `upgrade head` (`20261125_0010`), `downgrade -1` (`20261125_0009`), and `upgrade head` (`20261125_0010`) on live PostgreSQL 16; Backend Real-Service E2E (`8/8` passed across live PostgreSQL 16 with `45` verified RLS tables, Redis 7.2, Silo S3, Celery, and FastAPI) and Playwright Chromium E2E (`admin-portal.spec.ts` + `customer-portal.spec.ts` generating `14` evidence screenshots including `10d-customer-linkedin.png`).

---

## 12. Milestone 12 Deliverables & Verification Summary (Prompt 21)

### 12.1 Verified X (Twitter) API v2 Architecture
- **Official Endpoints & Scopes (`apps/backend/app/modules/integrations/x/client.py`, `adapter.py`, `catalogue_data.py`):**
  - Migrated X provider specification to official `https://x.com/i/oauth2/authorize` and `https://api.x.com/2/*` routes (`/2/oauth2/token`, `/2/oauth2/revoke`, `/2/users/me`, `/2/tweets`, `/2/users/:id/mentions`, `/2/users/:id/tweets`, `/2/tweets/search/recent`, `/2/users/:id/likes`, `/2/users/:id/retweets`), replacing deprecated v1.1 `upload.twitter.com/1.1/media/upload.json` exclusively with native API v2 chunked uploads (`/2/media/upload/{initialize,append,finalize}` + `STATUS` polling) requiring `media.write` + `tweet.write`.
  - Upgraded Prompt 17 OAuth & Connection Vault to persist and encrypt **Tenant Bring-Your-Own-Key (BYOK)** `byok_client_id` and AES-256-GCM encrypted `byok_client_secret` across authorize, callback, 2-hour token refresh, reconnect, revoke, and connection rotation (`PUT /connections/{id}/byok`), with Starter-tier enforcement (`X-QUOTA-001`).
  - Enforces adaptive **1800s (30-minute)** default polling cadence to protect X Pay-Per-Use credits (permitting `>=300s` only for Pro/Enterprise or active BYOK accounts), plus verified CRC `crc_token` (`sha256=<base64>`) & `X-Twitter-Webhooks-Signature` HMAC-SHA256 webhooks routed through Prompt 17 `WebhookRoutingIndex` & `WebhookEvent`.
  - Explicitly enforces and blocks unsupported/deprecated capabilities (`422 UNSUPPORTED_PROVIDER_OPERATION`): v1.1 media/profile mutations (`account.update_profile`), editing published tweets (`posts.edit`), >7-day full-archive search on standard plans (`search.historical_unrestricted`), and automated likes/reposts/auto-replies.
- **Database Schema & RLS (`apps/backend/alembic/versions/20261125_0011_x_integration_schema.py`):**
  - Added additive nullable BYOK columns on `oauth_authorization_sessions` & `integration_connections`, plus 9 tenant-isolated tables: `x_accounts`, `x_business_mappings`, `x_posts`, `x_media_assets`, `x_post_threads`, `x_mentions_and_replies`, `x_analytics_snapshots`, `x_search_monitors`, and `x_sync_logs` — all enforcing `organization_id`, composite `(organization_id, created_at DESC)` B-tree indexes, and PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` (`54` verified RLS tables total).
- **Publishing, Sequential Threads, Mentions, Search & Analytics (`validators.py`, `service.py`, `router.py`, `tasks.py`):**
  - Supports `SINGLE`, `MEDIA`, `REPLY`, `QUOTE`, and sequential `THREAD` campaigns (`<=280` standard vs `<=25,000` Premium weighted chars, t.co 23-char URLs), checkpointed `PARTIALLY_FAILED` thread retry recovery without duplicating tweets, S3 presigned + SSRF-safe media registration, manual-only mention replies & manual like/repost toggles, daily-budgeted 7-day search monitors, and 30-day author `non_public_metrics`/`organic_metrics` snapshot preservation via Celery `publishing` (60s) & `sync` (300s adaptive) Beat sweeps.
- **Customer Portal UI & Types (`apps/web-customer/src/components/XSocialPanel.tsx`, `@socion/ts-types`):**
  - Added `XSocialPanel` under the **"X (Twitter)"** tab (`apps/web-customer/src/app/page.tsx`) with OAuth 2.0 PKCE + masked BYOK credentials, account discovery & Business/Branch mapping, multi-format/thread composer, mentions inbox with manual likes/reposts/replies, 7-day search monitors, and 30-day analytics cards. (`apps/mobile/` remains absent from the monorepo and is deferred until mobile project initialization.)

### 12.2 Documentation Synchronized
- `docs/integrations/X_PLATFORM.md` & `docs/integrations/x/{overview,app-setup-and-byok,authentication,accounts-and-mapping,publishing-and-threads,media-uploads,mentions-and-engagement,search-and-analytics,webhooks-and-sync,api-limitations}.md`
- `docs/integrations/provider-capability-matrix.md`
- `docs/database/DATABASE_DESIGN.md` & `docs/database/DATA_DICTIONARY.md`
- `docs/architecture/API_ARCHITECTURE.md`
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 12.3 Verified Quality & Live E2E Metrics
- **Lint, Spell & Unit/Component Gates (`.\enterprise.ps1 -Action test`):** `cSpell` (`377` files checked, `0` issues); `ruff check` & `ruff format --check` (`170` backend files clean); Backend Pytest unit/integration suite (`217` passed, `0` failures, `0` skipped in `11.09s`); `pnpm lint` & `pnpm type-check` (`4/4` packages clean); Vitest (`11` passing: `@socion/ui` `5`, `web-admin` `1`, `web-customer` `5` including `XSocialPanel`); Next.js production builds (`web-admin`, `web-customer`).
- **Database Migration & Live E2E (`.\enterprise.ps1 -Action e2e`):** Alembic verified through `upgrade head` (`20261125_0011`), `downgrade 20261125_0010`, and `upgrade head` (`20261125_0011`) on live PostgreSQL 16; Backend Real-Service E2E (`9/9` passed in `14.62s` across PostgreSQL 16 with `54` verified RLS-forced tables, Redis 7.2, Silo S3, Celery, and FastAPI — `172` API traces, `5` infra checks, `11` isolation checks); Playwright Chromium E2E (`4/4` passed in `31.92s`, `0` skipped/flaky, generating `15` screenshots including `10e-customer-x-twitter.png`).






## Milestone 13: Prompt 22 — YouTube Data API v3, Analytics API v2 & Unified Calendar (`COMPLETE - Web & Backend`)

- **Database & Tenancy:** Migration `20261125_0012_youtube_integration_schema.py` added 10 tenant-scoped tables with composite `(organization_id, created_at DESC)` indexes and `ENABLE + FORCE ROW LEVEL SECURITY`. Prompt 15 seeded `youtube.*` feature keys in `seed_default_accounts.py`.
- **Backend (`apps/backend/app/modules/integrations/youtube/`):** Implemented `YouTubeHttpClient`, `YouTubeAdapter`, validators, Pydantic v2 DTOs (tokens & `s3_key` redacted), domain service, Celery Beat tasks (`publishing` 60s & `sync` 900s queues), REST router (`/api/v1/integrations/youtube`), WebSub Atom XML challenge/ingestion, and unified cross-platform `/api/v1/integrations/calendar`.
- **Frontend & Contracts (`packages/ts-types`, `apps/web-customer`):** Added `YouTubePanel`, `ContentCalendarPanel`, TypeScript contracts, and customer navigation tabs. Note: `apps/mobile/` is not yet scaffolded in the repository; REST endpoints & `@socion/ts-types` are prepared for future mobile integration.
- **Documentation & Verification:** Added 11 documentation files in `docs/integrations/youtube/`, `ADR-0003`, unit/integration/RLS/Vitest/Playwright suites, and cSpell compliance.


## Milestone 14: Prompt 23 — Pinterest API v5 Integration (`COMPLETE - Web & Backend`)

### 14.1 Pinterest API v5 Implementation

- **Database & Tenancy (prior session):** Migration added 8 tenant-scoped tables (`pinterest_accounts`, `pinterest_business_mappings`, `pinterest_boards`, `pinterest_media_uploads`, `pinterest_pins`, `pinterest_analytics_records`, `pinterest_sync_checkpoints`, `pinterest_sync_logs`) with composite `(organization_id, created_at DESC)` B-tree indexes and `ENABLE + FORCE ROW LEVEL SECURITY` on all tables.

- **Backend (`apps/backend/app/modules/integrations/pinterest/`):**
  - `validators.py` — Board (≤180 chars), pin (title ≤100, description ≤800, alt_text ≤500), carousel (2–5 items), analytics (90-day window, Business Account only), SSRF-safe URL validation, hex color validation, `UNSUPPORTED_PINTEREST_OPERATIONS` catalogue.
  - `client.py` — `PinterestHttpClient` async httpx: HTTP Basic Auth for token endpoints, comma-separated scopes, continuous rotating refresh token, 3-step video upload (S3 without Bearer token), rate limit header parsing.
  - `adapter.py` — `PinterestAdapter(IntegrationProviderAdapterPort)`: full sandbox scenarios (`rate_limited`, `pinner_only`, `no_accounts`, `revoked`), `verify_webhook()` returns `is_valid=False` with explanation (no organic webhooks).
  - `schemas.py` — 25 Pydantic v2 DTOs; `s3_key` excluded from all responses.
  - `service.py` — Full domain service: RBAC, entitlement enforcement, continuous refresh token rotation with immediate vault persistence, rate limiting, audit logging, board sync, 3-step video upload + media upload listing, 8-state pin lifecycle (Draft → Approved → Scheduled/Published), derived board analytics rollup, Celery worker helpers.
  - `tasks.py` — `publishing` queue sweep (60s) + `sync` queue sweep (600s) + per-org dispatchers.
  - `router.py` — 39 FastAPI route handlers under `/api/v1/integrations/pinterest/`; Idempotency-Key metadata & deduplication on Pin creation; `confirm=true` guard on published Pin deletions.
  - `celery_app.py` — Pinterest tasks registered in `include` list; Beat schedules added.
  - `services.py` — Unified content calendar updated to include Pinterest Pins (section 6).
  - `adapters/factory.py` — `PinterestAdapter` registered for `ProviderKey.PINTEREST`.
  - `main.py` — `pinterest_router` registered under `/api/v1`.

- **Frontend & Contracts:**
  - `packages/ts-types/src/index.ts` — 10 Pinterest TypeScript interfaces: `PinterestStatus`, `PinterestAccount`, `PinterestBusinessMapping`, `PinterestBoard`, `PinterestMediaUpload`, `PinterestMediaPresignResult`, `PinterestPin`, `PinterestAnalyticsRecord`, `PinterestAnalyticsQueryResult`, `PinterestSyncLog`.
  - `apps/web-customer/src/components/PinterestPanel.tsx` — Integrated Pinterest API v5 Studio: command center status & access tier badges, OAuth PKCE connect flow, account discovery/health/disconnect, Business/Branch mapping, Boards CRUD & sync, S3 media staging & 3-step `/v5/media` video upload, Pin composer (`image_url`, `image_base64`, `multiple_image_urls` carousel, `video_id`) & 8-state lifecycle controls, Business/Pin/Derived Board Rollup analytics, polling sync logs, and explicit unsupported capability notices. Note: `apps/mobile/` remains absent from the monorepo and is prepared via versioned APIs & `@socion/ts-types`.
  - `apps/web-customer/src/app/page.tsx` — `"pinterest"` added to `CustomerTab` union, tabs array, calendar provider routing, and panel render.
  - `apps/web-customer/src/components/ContentCalendarPanel.tsx` — `<option value="pinterest">Pinterest</option>` added to provider filter.

- **Tests (`apps/backend/tests/integrations/pinterest/`, `apps/web-customer/src/__tests__/pinterest.test.tsx`, & E2E):**
  - `test_validators.py` (37 cases): board/pin/media/analytics validators, scope guards, SSRF rejection, carousel bounds, unsupported 422 guards.
  - `test_client.py` (14 cases): rate limit header parsing, Basic Auth encoding, S3 no-Bearer-token enforcement, token exchange/refresh HTTP mocks.
  - `test_adapter.py` (17 cases): sandbox mode OAuth comma-separated scopes, token exchange/rotation, `verify_webhook` always `is_valid=False`, `fetch_sync_page`, sandbox scenarios (`rate_limited`, `no_accounts`, `revoked`).
  - `test_service.py` (5 cases): media presign `s3_key` redaction, 3-step video registration, idempotency deduplication, rotating refresh token persistence, derived board analytics rollup & `PINNER` rejection.
  - `test_router.py` (10 cases): HTTP envelopes, OAuth authorize PKCE response, board creation 201, pin creation & approval transitions, published deletion 422 without `confirm=true`, unsupported 422 endpoints.
  - `test_rls.py` (5 cases): factory resolution, cross-tenant block on accounts/boards/pins/mappings, expired token without refresh transition, unified calendar isolation, migration `20261125_0013` RLS policy checks across all 8 tables.
  - `apps/web-customer/src/__tests__/pinterest.test.tsx` (2 cases): `PinterestPanel` & `ContentCalendarPanel` Vitest rendering tests.
  - `apps/backend/tests/e2e/test_e2e_pinterest_integration.py` & `tests/e2e/playwright/customer-portal.spec.ts` (Step 4f2): live full-stack E2E workflows & screenshot capture.

### 14.2 Documentation Synchronized

- `docs/integrations/pinterest/api-capabilities.md` & `docs/integrations/pinterest/README.md`
- `docs/integrations/provider-capability-matrix.md`
- `docs/database/DATABASE_DESIGN.md` & `docs/database/DATA_DICTIONARY.md`
- `docs/architecture/API_ARCHITECTURE.md`
- `docs/architecture/ARCHITECTURE_DECISIONS.md` (`ADR-0004`)
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 14.3 Verified Quality & Live E2E Metrics

- **Lint, Spell & Unit/Component Gates (`.\enterprise.ps1 -Action test`):** `ruff check` & `ruff format --check` (`208` backend/script files clean); Backend Pytest unit/integration suite (`320` passed, `0` errors, `0` failures, `0` skipped in `26.63s`, including `88` Pinterest tests); `pnpm lint` & `pnpm type-check` (`4/4` packages clean); Vitest (`15` passing: `@socion/ui` `5`, `web-admin` `1`, `web-customer` `9` including `pinterest.test.tsx`); `pnpm build` (`web-admin` & `web-customer` cleanly compiled); `cSpell` (`428` files checked, `0` issues).
- **Database Migration & Live E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** Alembic verified through `upgrade head` (`20261125_0013`), `downgrade 20261125_0012`, and `upgrade head` (`20261125_0013`) on live PostgreSQL 16 + `seed_default_accounts.py`; Backend Real-Service E2E (`11/11` passed in `36.66s` across PostgreSQL 16 with `72` verified RLS-forced tables, Redis 7.2, Silo S3, Celery, and FastAPI — `213` API traces, `5` infra checks, `13` isolation checks); Playwright Chromium E2E (`4/4` passed in `45.96s`, `0` skipped/flaky, generating `18` screenshots including `10f2-customer-pinterest.png`).

### 14.4 Key Architecture Decisions (ADR-0004)

| Decision | Rationale |
|---|---|
| Polling-only sync (600s) | No organic Pinterest webhooks; Lead Ads only |
| Derived board analytics | No `/v5/boards/{id}/analytics` endpoint exists |
| Immediate refresh token persistence | `continuous_refresh=true` rotates token on every refresh |
| Comma-separated OAuth scopes | Pinterest API v5 requirement (not space-separated) |
| S3 upload without Bearer | AWS S3 presigned POST rejects Authorization headers |
| Trial access enforcement | ~300 writes/day cap; `is_trial_restricted` tracked per pin |


## Milestone 15: Prompt 24 — WhatsApp Business Platform (Cloud API v25.0) Integration (`COMPLETE - Web & Backend`)

### 15.1 WhatsApp Business Platform Implementation

- **Database Schema & Multi-Tenant RLS (`apps/backend/alembic/versions/20261125_0014_whatsapp_business_schema.py`):**
  - Added 15 tenant-isolated tables under `ENABLE + FORCE ROW LEVEL SECURITY` and composite `(organization_id, created_at DESC)` B-tree indexes: `whatsapp_accounts`, `whatsapp_phone_numbers`, `whatsapp_business_mappings`, `whatsapp_templates`, `whatsapp_contacts`, `whatsapp_conversations`, `whatsapp_media_assets`, `whatsapp_campaigns`, `whatsapp_messages`, `whatsapp_campaign_recipients`, `whatsapp_wallet_accounts`, `whatsapp_wallet_transactions`, `whatsapp_analytics_records`, `whatsapp_sync_logs`, and `whatsapp_notifications`.
  - Seeded WhatsApp plan feature keys (`whatsapp.wabas.max`, `whatsapp.phone_numbers.max`, `whatsapp.messages.monthly`, `whatsapp.templates.max`, `whatsapp.campaigns.monthly`, `whatsapp.analytics.read`) in `scripts/seed_default_accounts.py`.

- **Backend Modular Monolith (`apps/backend/app/modules/integrations/whatsapp/`):**
  - `models.py` — SQLAlchemy 2.0 ORM definitions for WABAs, phone numbers, Business/Branch mappings, templates, consent contacts, 24h CSW & 72h CTWA FEP conversations, S3-staged media, consent-gated campaigns, message ledger, prepaid wallet & transactions ledger, pricing analytics, sync logs, and notifications.
  - `validators.py` — E.164 normalization, ephemeral 6-digit PIN format check, 24h Customer Service Window & 72h Free Entry Point deadline checks, Meta webhook opt-out keyword detection (`STOP`/`UNSUBSCRIBE`/`CANCEL`/`END`/`QUIT`/`OPTOUT`), SSRF-safe media URL verification, official WhatsApp size/MIME bounds, per-message pricing category estimation, and unsupported operation guards.
  - `client.py` & `adapter.py` — `WhatsAppCloudApiClient` (`v25.0` async `httpx`, masked PIN logging, error code normalization for `131047`/`131049`/`130429`/`131057`) and `WhatsAppBusinessAdapter(IntegrationProviderAdapterPort)` isolating WhatsApp Business WABAs/webhooks from Meta FB/IG with deterministic sandbox simulation (`healthy`, `rate_limited_130429`, `freq_capped_131049`, `window_closed_131047`, `no_waba`, `revoked`).
  - `schemas.py` & `router.py` — Pydantic v2 DTOs (redacting `s3_key` and OAuth tokens) and REST API routes under `/api/v1/integrations/whatsapp` including Embedded Signup completion, WABA discovery, 2FA PIN `/register`, business profile updates, Business/Branch mapping, template CRUD/sync with `confirm=true` deletion guard, contact consent upsert, Team Inbox conversations & replies, S3 presign/complete media upload, campaigns, prepaid wallet top-up/ledger, `pricing_analytics` query, webhook GET challenge & `X-Hub-Signature-256` signed ingestion, notifications, and explicit unsupported capability routes.
  - `service.py` & `tasks.py` — RBAC (`WHATSAPP_VIEW`, `WHATSAPP_MESSAGES_SEND`, `WHATSAPP_TEMPLATES_MANAGE`, `WHATSAPP_CAMPAIGNS_MANAGE`, `WHATSAPP_CONTACTS_MANAGE`), AES-256-GCM TokenVault credentials, per-tenant resilience rate limiting, two-phase prepaid wallet reserve/settle with automatic `131049` refund + 24h cooldown, automated `STOP` opt-out cancelling pending campaign recipients, Celery Beat queues (`whatsapp-campaigns-dispatch` every 60s on `publishing`, `whatsapp-sync-sweep` every 300s on `sync`), and webhook event routing via `services.py`, `adapters/factory.py`, `celery_app.py`, and `main.py`.

- **Frontend & Contracts (`packages/ts-types`, `apps/web-customer`):**
  - Added typed WhatsApp DTOs to `packages/ts-types/src/index.ts`.
  - Built `apps/web-customer/src/components/WhatsAppPanel.tsx` and wired the `"whatsapp"` tab in `apps/web-customer/src/app/page.tsx` covering Embedded Signup / Sandbox onboarding, Business/Branch binding, prepaid wallet balance & ledger, Contacts & opt-in registry, Team Inbox with 24h CSW badges & template/free-form composer, Template Studio, consent-gated Campaigns, `pricing_analytics` view, notifications, and unsupported capability notices.
  - **Scope Note:** `apps/mobile/` does not currently exist in the monorepo; versioned REST APIs and `@socion/ts-types` contracts are ready when mobile scaffolding is added.

- **Tests (`apps/backend/tests/integrations/whatsapp/`, `apps/web-customer/src/__tests__/whatsapp.test.tsx`, & E2E):**
  - 20 backend unit/integration tests across `test_validators.py`, `test_client.py`, `test_adapter.py`, `test_service.py`, `test_router.py`, and `test_rls.py` verifying validators, `v25.0` HTTP/sandbox behavior, ephemeral PIN non-persistence, 24h CSW (`131047`), opt-in & `STOP` opt-out, two-phase prepaid wallet with `131049` refund, `s3_key` redaction, confirmed deletion, RBAC, and migration `20261125_0014` RLS definitions.
  - `apps/web-customer/src/__tests__/whatsapp.test.tsx` Vitest UI test.
  - `apps/backend/tests/e2e/test_e2e_whatsapp_integration.py` & `tests/e2e/playwright/customer-portal.spec.ts` (Step `4f3`) validating live multi-tenant workflows and cross-tenant isolation.

### 15.2 Documentation Synchronized

- `docs/integrations/whatsapp/api-capabilities.md` & `docs/integrations/whatsapp/README.md`
- `docs/integrations/WHATSAPP_BUSINESS.md` & `docs/integrations/provider-capability-matrix.md`
- `docs/adr/0005-whatsapp-business-cloud-api.md` & `docs/architecture/ARCHITECTURE_DECISIONS.md` (`ADR-0008`)
- `docs/database/DATABASE_DESIGN.md` & `docs/database/DATA_DICTIONARY.md` (Section 9)
- `docs/architecture/API_ARCHITECTURE.md` (Section 8)
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 15.3 Verified Quality & Live E2E Metrics

- **Database Migration & Live E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** Alembic verified through `upgrade head` (`20261125_0014`), `downgrade 20261125_0013`, and `upgrade head` (`20261125_0014`) on live PostgreSQL 16 + `seed_default_accounts.py`; Backend Real-Service E2E (`12/12` passed in `24.28s`, `0` failures, `0` errors, `0` skipped across PostgreSQL 16 with `87` verified RLS-forced tables, Redis 7.2, Silo S3, Celery, and FastAPI — `234` API traces, `5` infra checks, `14` isolation checks); Playwright Chromium E2E (`4/4` tests across 2 specs passed with `19` screenshots captured including `10f3-customer-whatsapp.png`).

### 15.4 Key Architecture Decisions (`ADR-0005` / `ADR-0008`)

| Decision | Rationale |
|---|---|
| Isolated WABAs & Webhooks from FB/IG | Distinct Meta asset ownership, scopes (`whatsapp_business_management`, `whatsapp_business_messaging`), and Cloud API failure modes |
| Mandatory `/subscribed_apps` + Ephemeral PIN `/register` | Required for webhook delivery and 14-day Cloud API registration without persisting plaintext PINs |
| 24h CSW & Pre-Approved Template Guard | Enforces Meta `131047` policy pre-flight and protects free-entry 72h CTWA windows |
| Two-Phase Prepaid Wallet with `131049` Refund | Prevents free-riding while automatically crediting back failed Meta frequency-capped sends and enforcing 24h cooldowns |
| Automated `STOP` Opt-Out & Pending Cancellation | Immediately halts queued campaign recipients upon opt-out webhook keywords |

---

## Milestone 16: Prompt 25 — Google Ads API (`v26`) Integration (`COMPLETE - Web & Backend`)

### 16.1 Google Ads API v26 Implementation

- **Official API Research & Governance:**
  - Verified Google Ads API **v26** (`https://googleads.googleapis.com/v26`) as current production API version, OAuth scope `https://www.googleapis.com/auth/adwords`, Cloud Project access tiers (`TEST`, `EXPLORER`, `BASIC`, `STANDARD`) following the **September 9, 2026 Developer Token sunset**, MCC `login-customer-id` routing, mandatory `contains_eu_political_advertising` field (`v25`/`v26`), exact integer micros (`1 unit = 1,000,000 micros`) scoped per currency, and `PERFORMANCE_MAX` AssetGroup separation.
- **Database Schema & Multi-Tenant RLS (`apps/backend/alembic/versions/20261125_0015_google_ads_schema.py`):**
  - Added 10 tenant-isolated tables under `ENABLE + FORCE ROW LEVEL SECURITY` and composite `(organization_id, created_at DESC)` B-tree indexes: `google_ads_accounts`, `google_ads_business_mappings`, `google_ads_budgets`, `google_ads_campaigns`, `google_ads_ad_groups`, `google_ads_ads`, `google_ads_keywords`, `google_ads_conversion_actions`, `google_ads_performance_records`, and `google_ads_sync_checkpoints`.
  - Seeded Google Ads plan feature keys (`google_ads.accounts.max`, `google_ads.campaigns.max`, `google_ads.reports.daily`, `google_ads.analytics.read`) across `feature_catalogue` and `plan_features` in `scripts/seed_default_accounts.py`.
- **Backend Modular Monolith (`apps/backend/app/modules/integrations/google_ads/`):**
  - `models.py` — SQLAlchemy 2.0 ORM definitions for customer/MCC accounts, Business/Branch bindings, budgets, campaigns, ad groups, RSA/RDA ads, search keywords, read-only conversion actions, single-currency performance records, and incremental sync checkpoints.
  - `validators.py` — Customer ID 10-digit normalization, decimal-to-micros exact integer conversion, campaign channel / bidding strategy / ad-group / ad-type compatibility matrices, `PERFORMANCE_MAX` keyword AdGroup rejection, `MCC` manager direct ad creation block, mandatory `contains_eu_political_advertising` check, RSA 3-to-15 unique headline / 2-to-4 description / character & path checks, SSRF-safe `final_urls` validation, GAQL metric/segment validation, and spend-affecting action guards.
  - `client.py` & `adapter.py` — `GoogleAdsApiClient` (`v26` async REST `httpx` with `login-customer-id` header, optional server-side redacted `developer-token` during transition, and `RESOURCE_EXHAUSTED` / `RESOURCE_TEMPORARILY_EXHAUSTED` normalization) plus `GoogleAdsAdapter(IntegrationProviderAdapterPort)` providing deterministic sandbox workflows (`healthy`, `dev_token_pending`, `quota_exhausted`, `manager_only`, `revoked`).
  - `schemas.py`, `service.py`, `tasks.py`, & `router.py` — Pydantic v2 DTOs, RBAC (`GOOGLE_ADS_VIEW`, `GOOGLE_ADS_CAMPAIGNS_MANAGE`, `GOOGLE_ADS_BUDGETS_APPROVE`, `GOOGLE_ADS_ADS_MANAGE`, `GOOGLE_ADS_REPORTS_READ`), AES-256-GCM TokenVault credential retrieval/refresh, `Idempotency-Key` deduplication on campaign creation, default `PAUSED` + `PENDING_APPROVAL` lifecycle, explicit `confirm_spend_action=true` + ceiling check on campaign activation/budget increase, read-only conversion action discovery, single-currency GAQL reporting + per-currency totals, Celery Beat hourly incremental sync (`3600s` on `sync` queue), unified calendar integration in `services.py`, and REST routes mounted under `/api/v1/integrations/google-ads`.
- **Frontend & Contracts (`packages/ts-types`, `apps/web-customer`):**
  - Added typed Google Ads DTOs to `packages/ts-types/src/index.ts`.
  - Built `apps/web-customer/src/components/GoogleAdsPanel.tsx`, wired the `"google_ads"` tab in `apps/web-customer/src/app/page.tsx`, and added the `"google_ads"` platform filter in `apps/web-customer/src/components/ContentCalendarPanel.tsx` covering OAuth 2.0 PKCE + MCC discovery, Business/Branch mapping, Spend-Safe Campaign Builder, explicit spend confirmation modal, Ad Groups & RSA creatives (`PENDING_REVIEW` policy honesty), Search Keywords, GAQL performance reports (currency-isolated), and read-only Conversion Actions.
  - **Scope Note:** `apps/mobile/` does not currently exist in the monorepo; versioned REST APIs and `@socion/ts-types` contracts are ready for mobile adoption. Keep `google_ads` strictly separated from `google_analytics` (Prompt 26).
- **Tests (`apps/backend/tests/integrations/google_ads/`, `apps/web-customer/src/__tests__/google_ads.test.tsx`, & E2E):**
  - 18 backend unit/integration tests across `test_validators.py` (6), `test_rls.py` (3), `test_service.py` (3), `test_adapter.py` (2), `test_client.py` (2), and `test_router.py` (2).
  - `apps/web-customer/src/__tests__/google_ads.test.tsx` Vitest UI test with explicit spend confirmation modal verification and zero console warnings.
  - `apps/backend/tests/e2e/test_e2e_google_ads_integration.py` & `tests/e2e/playwright/customer-portal.spec.ts` (Step `4f4`) validating full multi-tenant workflows and cross-tenant isolation.

### 16.2 Documentation Synchronized

- `docs/integrations/google-ads/` (16 documents: `README.md`, `api-capabilities.md`, `oauth-setup.md`, `developer-token-setup.md`, `google-ads-access-levels.md`, `manager-account-setup.md`, `account-connection.md`, `campaign-management.md`, `budget-and-bidding.md`, `ads-and-assets.md`, `reporting-and-gaql.md`, `conversion-tracking.md`, `quotas-and-limits.md`, `security-and-compliance.md`, `troubleshooting.md`, `testing.md`)
- `docs/integrations/GOOGLE_ADS.md` & `docs/integrations/provider-capability-matrix.md`
- `docs/adr/0006-google-ads-api-v26.md` & `docs/architecture/ARCHITECTURE_DECISIONS.md` (`ADR-0009`)
- `docs/architecture/API_ARCHITECTURE.md`, `docs/database/DATABASE_DESIGN.md`, & `docs/database/DATA_DICTIONARY.md`
- `docs/project-management/IMPLEMENTATION_STATUS.md`

### 16.3 Verified Quality & Live E2E Metrics

- **Database Migration & Live E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** Alembic verified through `upgrade head` (`20261125_0015`), `downgrade 20261125_0014`, and `upgrade head` (`20261125_0015`) on live PostgreSQL 16 + `seed_default_accounts.py`; Backend Real-Service E2E (`13/13` passed in `27.15s`, `0` failures, `0` errors, `0` skipped across PostgreSQL 16 with `97` verified RLS-forced tables, Redis 7.2, Silo S3, Celery, and FastAPI — `260` API traces, `5` infra checks, `15` isolation checks); Playwright Chromium E2E (`4/4` tests across 2 specs passed with `20` screenshots captured including `10f4-customer-google-ads.png`).

### 16.4 Key Architecture Decisions (`ADR-0006` / `ADR-0009`)

| Decision | Rationale |
|---|---|
| Google Ads API `v26` + Cloud Project Tier Model | Reflects Sept 9, 2026 Developer Token sunset while retaining redacted optional `developer-token` transition support |
| Default-Paused Campaigns & Explicit Spend Confirm | All campaigns start `PAUSED` + `PENDING_APPROVAL`; enabling spend requires RBAC, ceiling check, and `confirm_spend_action=true` |
| Exact 64-Bit Integer Micros Per Currency | Avoids floating-point rounding drift and prevents invalid cross-currency aggregation |
| Strict Channel / AdGroup / RSA Compatibility Matrix | Blocks invalid `PERFORMANCE_MAX` keyword AdGroups, MCC ad creation, and missing EU political ad declarations pre-flight |
| Hourly Incremental GAQL Polling (`3600s`) | Protects Test/Explorer daily quota caps while isolating `google_ads` from `google_analytics` |




---

## 17. Milestone 17 Deliverables & Verification Summary (Prompt 26 — Google Analytics 4 Integration)

### 17.1 Requirement Traceability
- **Official GA4 API Research & Capability Governance:**
  - Verified Google Analytics Data API `v1beta` and Google Analytics Admin API `v1beta` (`v1alpha` reserved only for preview admin resources), `https://www.googleapis.com/auth/analytics.readonly` least-privilege default scope, `keyEvents` schema (rejecting deprecated Universal Analytics `ga:*` fields), trailing 30m Realtime API separation (`60m` Analytics 360), 24–48h standard processing latency, Google Signals thresholding (`subjectToThresholding`), and property core/realtime token quota buckets (`200,000` daily / `40,000` hourly).
  - Authored 15 integration specifications under `docs/integrations/google-analytics/` including `api-capabilities.md` and `provider-capability-matrix.md` updates plus `docs/adr/0007-google-analytics-4-api.md` and `ADR-0010` in `docs/architecture/ARCHITECTURE_DECISIONS.md`.
- **Database Schema & Multi-Tenant RLS (`20261125_0016_google_analytics_schema.py`):**
  - Added 8 tenant-scoped tables: `google_analytics_accounts`, `google_analytics_properties`, `google_analytics_business_mappings`, `google_analytics_data_streams`, `google_analytics_report_definitions`, `google_analytics_report_executions`, `google_analytics_metric_records`, and `google_analytics_sync_checkpoints`.
  - Enforced B-tree FK indexes, composite `(organization_id, created_at DESC)`, unique constraints, and `ENABLE + FORCE ROW LEVEL SECURITY` across all `105` PostgreSQL tenant-scoped tables.
- **Backend Domain Module (`apps/backend/app/modules/integrations/google_analytics/`):**
  - Registered `google_analytics` provider in `catalogue_data.py` and `adapters/factory.py`; added 5 fine-grained permissions (`google_analytics:view`, `google_analytics:reports_run`, `google_analytics:custom_reports_manage`, `google_analytics:admin_read`, `google_analytics:exports_read`) in `app/core/authorization.py`; seeded 6 subscription entitlement keys (`ga4.*`) in `scripts/seed_default_accounts.py`.
  - Implemented `GoogleAnalyticsHttpClient`, `GoogleAnalyticsAdapter` (deterministic sandbox + paginated cursor `fetch_sync_page` + live v1beta REST calls), `validators.py` (UA deprecation rejection, SSRF-hardened website mapping URL validation, realtime/historical compatibility guards), `service.py` (idempotent business/branch/website mapping, `GrantedScope.scope_name` extraction, formula-safe CSV export, Google Ads provenance comparison without double-counting, 10-provider cross-platform normalized contract, guarded `analytics.edit` mutation gate), `tasks.py` (`sync` Celery queue every 3600s), and 20+ REST endpoints under `/api/v1/integrations/google-analytics/*`.
- **Customer Portal UI & Shared Types (`apps/web-customer/` & `packages/ts-types/`):**
  - Added GA4 and cross-platform DTOs to `packages/ts-types/src/index.ts`.
  - Built `GoogleAnalyticsPanel.tsx` (`GOOGLE ANALYTICS (GA4)` tab in Customer Portal) supporting PKCE connection, business/website mapping, data stream inspection, preset reports (`standard`, `acquisition`, `engagement`, `conversions`, `ecommerce`), isolated trailing-30m realtime view, compatibility-verified custom report builder, linked Google Ads provenance view, 10-provider summary, and CSV export.
  - Hardened `GoogleAdsPanel.tsx` Ad Group selection cache state to prevent refetch race conditions prior to keyword creation.
- **Monorepo Scope Note (`apps/mobile/`):**
  - `apps/mobile/` does not exist in this repository (`apps/` contains `backend`, `web-admin`, and `web-customer` only); mobile parity remains planned for a future milestone once the Expo client workspace is initialized.

### 17.2 Test & Quality Gate Metrics
- **Full-Stack Real-Service Backend E2E (`apps/backend/tests/e2e`):** `14/14` suites passed (`0` failures, `0` skipped, `27.05s`), capturing `287` HTTP API traces, `5` infrastructure checks (including `105` active PostgreSQL RLS policies), and `16` cross-tenant isolation checks.
- **Playwright Browser E2E (`pnpm test:e2e`):** `4/4` browser suites passed (`0` failures, zero console/CORS errors) across Admin and Customer Portals, capturing `10f5-customer-google-analytics.png`.
- **Unit, Static & Spell Checks (`.\enterprise.ps1 -Action test`):** Ruff lint/format, Pytest unit/integration suite, Turborepo ESLint & TypeScript `type-check`, Vitest (`6` files, `12` tests), and `cSpell` spell check enforced cleanly.

---

## 18. Milestone 18 Deliverables & Verification Summary (Prompt 27 — AI Content Generation & Creative Studio)

### 18.1 Requirement Traceability
- **Architecture, Schema & Entitlements (`20261125_0017_ai_creative_studio_schema.py`):**
  - Implemented `apps/backend/app/modules/ai_engine/` (`models.py`, `ports.py`, `adapters.py`, `gateway.py`, `validators.py`, `guardrails.py`, `brand_context.py`, `schemas.py`, `service.py`, `tasks.py`, `router.py`) mounted under `/api/v1/ai/*` and wired Celery `ai_gen` background tasks (`run_ai_generation_job_task`).
  - Added 4 global catalog tables (`ai_providers`, `ai_models`, `ai_model_capabilities`, `ai_system_prompt_templates`) and 11 tenant-scoped tables under `ENABLE + FORCE ROW LEVEL SECURITY`, bringing live enforced RLS tables to `116`.
  - Added 6 RBAC permissions (`ai:view`, `ai:generate_copy`, `ai:generate_media`, `ai:library_manage`, `ai:prompts_manage`, `ai:providers_manage`) and 6 plan feature keys (`ai.tokens.monthly`, `ai.images.monthly`, `ai.videos.monthly`, `ai.prompts.max`, `ai.brand_voices.max`, `ai.library_items.max`).
- **AI Gateway, Safety Guardrails & Creative Workflows:**
  - Unified adapters for Gemini, OpenAI, Anthropic, Stability AI, Replicate, plus `SandboxDeterministicAiAdapter`, featuring priority failover, exponential retries, Redis circuit breaker, SSRF-validated custom base URLs, AES-256-GCM BYOK encryption, confidential system-prompt redaction, prompt-injection screening, PII redaction, forbidden brand term masking, factual claim flagging, multi-platform constraints, WhatsApp draft disclaimers, Silo S3 image storage with C2PA provenance metadata, and honest `422 AI_VIDEO_CAPABILITY_UNAVAILABLE` gating with two-phase `reserve_quota` / `confirm_usage` / `release_reservation` refunds.
- **Customer & Admin Portals (`packages/ts-types`, `apps/web-customer`, `apps/web-admin`):**
  - Built `AiCreativeStudioPanel.tsx` (`AI Creative Studio` tab covering Social & Multi-Platform Copy, Blog & Articles, SEO/Ads/WhatsApp Drafts, Image Studio, Video Scripts & Capability Gate, Content Library with 14 AI Refinements & Version Rollback, Prompts & Brand Voices, AI Usage, and OWNER/ADMIN-gated AI Settings) keeping Customer business identity strictly separate from SocionAI branding.
  - Built `AiGovernancePanel.tsx` (`AI Governance` Admin tab displaying registered vendor readiness, model capabilities, pricing verification honesty, and anonymized aggregate totals).
  - **Monorepo Scope Note:** `apps/mobile/` does not exist in the repository (`apps/` contains `backend`, `web-admin`, and `web-customer` only).
- **Documentation Synchronized:** Updated `docs/ai/{README,AI_ORCHESTRATION,AI_PROVIDER_MANAGEMENT,AI_CONTENT_GENERATION,AI_USAGE_AND_COST_MANAGEMENT}.md`, `docs/adr/0008-ai-creative-studio-and-finops.md`, `docs/architecture/{ARCHITECTURE_DECISIONS,API_ARCHITECTURE}.md`, `docs/database/{DATABASE_DESIGN,DATA_DICTIONARY}.md`, and `docs/project-management/IMPLEMENTATION_STATUS.md`.

---

## 19. Milestone 19 Deliverables & Verification Summary (Prompt 28 — Content Calendar & Omnichannel Publishing Scheduler)

### 19.1 Requirement Traceability
- **Architecture, Schema & Entitlements (`20261125_0018_publishing_calendar_scheduler_schema.py`):**
  - Implemented `apps/backend/app/modules/publishing/` (`models.py`, `ports.py`, `timezone_utils.py`, `state_machine.py`, `validators.py`, `channel_adapters.py`, `notifications.py`, `schemas.py`, `service.py`, `tasks.py`, `router.py`) mounted under `/api/v1/publishing/*` (24 FastAPI routes) and wired 60s Celery Beat sweep on the isolated `publishing` queue (`dispatch_due_publishing_targets`, `reconcile_ambiguous_publishing_targets`, `execute_publishing_target_task`).
  - Added 6 tenant-scoped tables under `ENABLE + FORCE ROW LEVEL SECURITY` (`publishing_media_assets`, `content_schedules`, `publishing_targets`, `publishing_attempts`, `publishing_notifications`, `publishing_audit_logs`), bringing live PostgreSQL enforced RLS tables to `122`.
  - Seeded publishing entitlements (`publishing.scheduled.max`, `publishing.posts.monthly`, `publishing.media.mb`) in `scripts/seed_default_accounts.py` with atomic quota reservation on schedule/immediate submission, release on draft/cancellation/permanent failure, and idempotent quota consumption on successful downstream dispatch.
- **Timezone Safety, Pre-Flight Validation & Fan-Out Publishing Engine:**
  - Strict IANA timezone validation via `ZoneInfo`, DST fold disambiguation (`dst_fold` 0/1), UTC normalization (`scheduled_at_utc`), 30-second minimum lead-time check for future schedules, and calendar month/week/day/agenda aggregation blending Prompt 28 `ContentSchedule` + `PublishingTarget` items with legacy channel entities.
  - Platform-specific pre-flight rules via `validators.py` and unified `PublishingChannelAdapterPort` adapters (`channel_adapters.py`) across `google_business_profile`, `facebook`, `instagram`, `linkedin`, `x`, `youtube`, `pinterest`, and `whatsapp_business`, reusing `youtube_service.stage_upload_session_from_s3`, `pinterest_service.stage_media_upload_from_s3`, `ai_service.get_content_for_publishing`, `ai_service.get_media_asset_for_publishing`, SSRF-safe external HTTPS link checks, and honest WhatsApp blocking to Meta `APPROVED` templates and `OPTED_IN` recipients.
  - Independent target state machine (`DRAFT`, `SCHEDULED`, `QUEUED`, `PROCESSING`, `UPLOADING`, `PUBLISHING`, `PUBLISHED`, `FAILED`, `PAUSED`, `CANCELLED`, `REQUIRES_ATTENTION`), aggregate schedule computation (`PARTIALLY_PUBLISHED` partial-win preservation), Redis distributed target lock (`pub:lock:target:<id>`), jittered backoff retries on transient/rate-limit errors, ambiguous external state reconciliation prior to retry, deduplicated lifecycle alerts (`publishing_notifications`), and immutable audit logging (`publishing_audit_logs`).
- **Customer Web Portal & Shared UI (`packages/ui`, `packages/ts-types`, `apps/web-customer`):**
  - Added accessible `ConfirmDialog` in `@socion/ui` (zero native `window.confirm`/`window.alert`) and Prompt 28 TypeScript DTOs in `@socion/ts-types`.
  - Upgraded `ContentCalendarPanel.tsx` with `Calendar Views` (`month`, `week`, `day`, `agenda`), `Publishing Queue`, `History & Failures`, timezone switcher, multi-faceted filters (business, branch, platform, account, content type, status, assignee, category, campaign tag, search), `PublishingNotificationsBar`, `PublishingComposerModal` (reusing AI Creative Studio copy/images, S3 presign upload, per-platform variants/previews, Pre-Flight Validate, Save Draft, Schedule Post, Publish Now), `PublishingEventDrawer` (pause/resume/reschedule/duplicate/cancel/target retry/audit trail), `PublishingQueueView`, and `PublishingHistoryView`.
  - **Monorepo Scope Note:** `apps/mobile/` does not exist in the repository (`apps/` contains `backend`, `web-admin`, and `web-customer` only).
- **Documentation Synchronized:**
  - Created `docs/publishing/{README,CONTENT_CALENDAR_ARCHITECTURE,PUBLISHING_SCHEDULER_DESIGN,QUEUE_WORKERS_AND_RECONCILIATION,PLATFORM_PUBLISHING_CAPABILITIES,API_AND_RBAC_REFERENCE}.md` and `docs/adr/0009-content-calendar-and-publishing-scheduler.md`.
  - Updated `docs/architecture/{ARCHITECTURE_DECISIONS,API_ARCHITECTURE}.md`, `docs/database/{DATABASE_DESIGN,DATA_DICTIONARY}.md`, `cspell.json`, and `docs/project-management/IMPLEMENTATION_STATUS.md`.

### 19.2 Honest Verification Summary
- **Backend Real-Service E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** `16/16` suites passed (`0` failures, `0` errors, `0` skipped in `39.21s`), capturing `343` HTTP traces, `6` infrastructure checks (including `122` verified `ENABLE + FORCE ROW LEVEL SECURITY` tables), and `18` cross-tenant isolation assertions (live API execution uses deterministic sandbox mode adapters where external SaaS credentials are not provisioned).
- **Playwright Chromium E2E (`pnpm test:e2e`):** `4/4` tests passed across `admin-portal.spec.ts` and `customer-portal.spec.ts` (`0` failed, `0` flaky, `0` skipped in `79.46s`), capturing `24` evidence screenshots (`10g-customer-unified-calendar.png`, `10g2-customer-publishing-scheduler.png`, `11-customer-tenant-isolation.png`) with zero console/CORS errors.
- **Full Static, Unit, Integration & Spell Check Gate (`.\enterprise.ps1 -Action test`):** `424/424` backend Pytest unit/integration tests (`0` failures, `0` skipped in `29.57s`), clean `ruff check` & `ruff format --check`, clean Turborepo `pnpm lint` & `pnpm type-check`, Vitest component suites (including `publishing_calendar.test.tsx`), and `0` `cSpell` spelling issues across all `581` checked files.

---

## 20. Milestone 20 — Content Approval Workflows & Team Collaboration (Prompt 29)

### 20.1 Deliverables Implemented
- **Approval Workflows & Database Schema (`20261125_0019`):** Created 10 multi-tenant RLS-enforced tables (`approval_workflows`, `approval_workflow_versions`, `approval_workflow_stages`, `content_schedule_revisions`, `approval_instances`, `approval_delegations`, `approval_tasks`, `approval_decisions`, `approval_comments`, `approval_audit_logs`), added additive approval/version columns onto `content_schedules`, `ai_generated_contents`, `publishing_notifications`, and `publishing_audit_logs`, and verified `ENABLE + FORCE ROW LEVEL SECURITY` across all `132` tenant tables.
- **RBAC & Plan Entitlements:** Added 10 `approvals:*` permissions to `ROLE_PERMISSIONS` and `BUSINESS_ROLE_PERMISSIONS` (`app/core/authorization.py`), and seeded 6 entitlement controls (`approvals.workflows.max`, `approvals.submissions.monthly`, `approvals.multistage.enabled`, `approvals.delegation.enabled`, `approvals.bulk.enabled`, `approvals.audit_export.enabled`) in `scripts/seed_default_accounts.py`.
- **Configurable Workflow Engine & Lifecycle (`apps/backend/app/modules/approvals/`):** Built `engine.py`, `validators.py`, `templates.py` (4 starter templates), `state_machine.py`, `service.py`, `collaboration.py`, `gatekeeper.py`, `tasks.py`, and `router.py` supporting single/sequential/parallel/conditional/optional/mandatory stages, non-chaining delegations, 8 task inbox views, savepoint-isolated bulk actions, threaded comments with permission-checked `@mentions` & recipient-filtered `PublishingNotification` delivery, content version diffing/restore, Celery Beat SLA reminders, and CSV/JSON audit logs.
- **Fail-Closed Publishing Gatekeeper (`gatekeeper.py`):** Enforced mandatory approval checks across schedule creation (`publish_now` & `scheduled_at`), rescheduling, resume, retries, Celery workers (`_execute_target_internal`), AI draft mutation cascades (`ai_engine/service.py`), and legacy channel publishing paths (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`), automatically invalidating stale approvals on content edits/restores and promoting `PENDING_APPROVAL` reserved slots upon final approval.
- **Customer Portal Collaboration & Approval UI (`apps/web-customer/src/components/approvals/`):** Delivered `ApprovalsPanel`, `WorkflowBuilderView`, `DelegationsView`, `ContentReviewDrawer` (content + platform previews, attached media, side-by-side version diff/restore, comments/`@mentions`, chronological timeline), and integrated approval triggers in `PublishingComposerModal`, `PublishingEventDrawer`, `AiCreativeStudioPanel`, and `PublishingNotificationsBar`.
- **Architecture & ADR Synchronization:** Authored [ADR-0010](../adr/0010-content-approval-workflow-engine.md), [APPROVAL_WORKFLOW_ARCHITECTURE.md](../approvals/APPROVAL_WORKFLOW_ARCHITECTURE.md), and [PROMPT_29_IMPLEMENTATION_REPORT.md](../approvals/PROMPT_29_IMPLEMENTATION_REPORT.md).

### 20.2 Honest Verification Summary
- **Master Quality Gate (`.\enterprise.ps1 -Action test`):** Passed cleanly (`0` exit code): `ruff check` & `ruff format --check` (`288` Python files clean), `434/434` backend Pytest unit/integration tests (`22.44s`), Turborepo `pnpm lint` & `pnpm type-check` (`4/4` packages), `25/25` frontend Vitest component tests across `13` files (`@socion/ui`: `5`, `web-admin`: `2`, `web-customer`: `18` including `approvals.test.tsx`), production `pnpm build`, and `0` `cSpell` issues across `605` checked files.
- **Full-Stack Real-Service E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** `17/17` backend E2E suites passed (`0` failures, `0` errors, `0` skipped in `36.961s`), recording `367` HTTP traces, `20` cross-tenant isolation assertions, and `6` infrastructure checks (`132` verified RLS tables); all `4` Playwright Chromium specs passed across `admin-portal.spec.ts` and `customer-portal.spec.ts`, capturing `25` screenshots (including `10h-customer-approvals-workflows.png` and `11-customer-tenant-isolation.png`) with zero console errors.

---

## 21. Milestone 21 — Unified Social Inbox & Customer Engagement Management (Prompt 30)

### 21.1 Deliverables Implemented
- **Normalized Multi-Tenant Inbox Schema (`20261125_0020`):** Created 12 RLS-enforced tables (`inbox_contacts`, `inbox_sla_policies`, `inbox_conversations`, `inbox_items`, `inbox_labels`, `inbox_conversation_labels`, `inbox_internal_notes`, `inbox_assignment_history`, `inbox_saved_views`, `inbox_saved_replies`, `inbox_ai_drafts`, `inbox_audit_logs`), bringing verified `ENABLE + FORCE ROW LEVEL SECURITY` tenant table coverage to `144` PostgreSQL tables.
- **Verified Capability Matrix & Real-Time Channel Hooks (`apps/backend/app/modules/inbox/`):** Built `models.py`, `capability_guard.py`, `normalizer.py`, `sla.py`, `ai_assistant.py`, `schemas.py`, `service.py`, `tasks.py`, and `router.py` (`/api/v1/inbox/*`), wired real-time normalization hooks across `gbp`, `meta` (including App-Review-scoped DM parsing), `linkedin`, `x`, `youtube`, and `whatsapp` sync/webhook flows, and enforced deterministic `422 UNSUPPORTED_PROVIDER_OPERATION` refusals (`pinterest`, LinkedIn/YouTube DMs, GBP customer review deletion, and expired 24h windows).
- **Internal Notes, Draft-Only AI Assist, Business-Hours SLAs & Prompt 29 Approvals:** Enforced strict segregation of `inbox_internal_notes` (`is_internal=True`, `@mention` notifications via `PublishingNotification`), integrated AI Creative Studio draft assistance (`DRAFT_READY`, FinOps two-phase token settlement, zero auto-send), built `BusinessOperatingHours` + `BusinessSpecialHours`-aware SLA policies + Celery Beat escalation (`inbox-sla-escalation-sweep`), and wired Prompt 29 governed reply approvals (`ApprovalTargetType.INBOX_REPLY`).
- **RBAC & Plan Entitlements:** Extended `Permission` (`ROLE_PERMISSIONS` + `BUSINESS_ROLE_PERMISSIONS` in `app/core/authorization.py`) with 9 `inbox:*` permissions and seeded `inbox.enabled`, `inbox.sla.enabled`, `inbox.ai_assist.enabled`, and `inbox.saved_replies.max` in `scripts/seed_default_accounts.py`.
- **Customer Portal 3-Panel Inbox UI (`apps/web-customer/src/components/inbox/`):** Delivered `UnifiedInboxPanel`, `InboxQueueRail`, `InboxThreadWorkspace`, `InboxContextInspector`, and `ReviewsReputationView` inside the Customer Portal `Unified Inbox` tab (`packages/ts-types` DTOs).
- **Architecture & ADR Synchronization:** Authored [ADR-0011](../adr/0011-unified-social-inbox-architecture.md), [UNIFIED_INBOX_ARCHITECTURE.md](../inbox/UNIFIED_INBOX_ARCHITECTURE.md), and [PROMPT_30_IMPLEMENTATION_REPORT.md](../inbox/PROMPT_30_IMPLEMENTATION_REPORT.md), and updated `ARCHITECTURE_DECISIONS.md`, `API_ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `DATA_DICTIONARY.md`, and `MODULE_CATALOG.md`.

### 21.2 Honest Verification Summary
- **Master Quality Gate (`.\enterprise.ps1 -Action test` & `pnpm build`):** Verified cleanly (`0` exit code): `ruff check` & `ruff format --check`, `442/442` backend Pytest unit/integration tests, Turborepo `pnpm lint` & `pnpm type-check`, `26/26` frontend Vitest component tests across `14` files (`@socion/ui`: `5`, `web-admin`: `2`, `web-customer`: `19` including `inbox.test.tsx`), production `pnpm build`, and `0` `cSpell` issues across `627+` checked files.
- **Full-Stack Real-Service E2E (`.\enterprise.ps1 -Action e2e -NoBrowser`):** `18/18` backend real-service E2E suites passed (`0` failures, `0` errors, `0` skipped in `78.907s`), recording `418` HTTP traces, `22` cross-tenant isolation assertions, and `6` infrastructure checks (`144` verified RLS tables); all `4/4` Playwright Chromium specs passed across `admin-portal.spec.ts` and `customer-portal.spec.ts` (`0` failed, `0` flaky in `105.77s`), capturing `26` evidence PNG screenshots (including `10i-customer-unified-inbox.png` and `11-customer-tenant-isolation.png`) with zero browser console errors.

---

## 22. Milestone 22 — Enterprise Environment Management, CI/CD, Release Governance & Platform Control Center (Prompt 31)

### 22.1 Key Capabilities Delivered
- **Three-Environment Separation (`DEV` / `QA` / `PROD`) & CI/CD Pipelines:** Enforced isolated environment templates (`.env.dev.example`, `.env.qa.example`, `.env.production.example`), Compose overlays (`infrastructure/docker/docker-compose.{dev,qa,prod}.yml`), `8`-container healthy local stack (`docker-compose.yml`), GitHub Actions pipelines (`.github/workflows/{pr-validation,deploy-dev,promote-qa,deploy-prod}.yml`), and the Change Impact Analysis CLI (`apps/backend/app/modules/platform_ops/analyzer.py`).
- **Release Governance & Platform Operations (`apps/backend/app/modules/platform_ops/`, Migration `20261125_0021`):** Delivered `11` new tables (`PlatformEnvironment`, `PlatformRelease`, `ReleasePromotionRequest`, `ReleaseApproval`, `PlatformBackupRecord`, `PlatformDeployment`, `PlatformTestRun`, `PlatformMonitoringAlert`, `PlatformFeatureFlag`, `PlatformSupportTicket` with `FORCE ROW LEVEL SECURITY` bringing verified tenant tables to `145`, and `PlatformOpsAuditLog`), approval-gated promotions, pre-deploy backup verification, rollback tracking, monitoring/feature flags, and tenant support tickets (`/api/v1/platform/*`, `/api/v1/support/*`).
- **Admin RBAC, AI Provider Vault & Centralized Social Connections Hub:** Added `PlatformAdminRole` (`6` roles) and `PlatformPermission` (`21` permissions) in `authorization.py`, Admin AI Provider Vault & failover controls in `ai_engine`, and centralized organization connections health in `integrations` (`get_connections_overview`, `get_admin_integrations_summary`), plus runtime SLA/publishing worker fixes (`WebhookEvent.processing_status`, `InboxConversation` SLA fields, `list_businesses` tuple unpacking, `SCHEDULED -> QUEUED -> PUBLISHING` state transition, pooled SLA sweeps, and `asyncpg` UUID string coercion in `integrations/tasks.py` & `x/tasks.py`).
- **Control Center Portals & Mobile App Foundation (`@socion/ui`, `web-admin`, `web-customer`, `apps/mobile`):** Added `EnvironmentBanner`, Admin Control Center panels (`AdminOverviewPanel`, `AdminReleaseGovernancePanel`, `AdminOpsTelemetryPanel`, `AiGovernancePanel`, `AdminOrganizationsPanel`), Customer & Agency panels (`CustomerDashboardPanel`, `AgencyDashboardPanel`, `ConnectedAccountsHubPanel`, `CustomerReportsAndSupportPanel`), isolated React 19 `@types/react` Next.js 15 configs, and the Expo SDK 52 mobile foundation (`apps/mobile/`).
- **Architecture, Governance & Runbook Synchronization:** Created `.agents/skills/release-governance/SKILL.md`, `CI_CD_AND_RELEASE_GOVERNANCE.md`, `BACKUP_ROLLBACK_AND_DR.md`, [ADR-0012](../adr/0012-enterprise-environments-release-governance-and-control-plane.md), and [PROMPT_31_IMPLEMENTATION_REPORT.md](./PROMPT_31_IMPLEMENTATION_REPORT.md), and updated `AGENTS.md`, `GEMINI.md`, `.agents/rules/*.md`, `SAD.md`, `API_ARCHITECTURE.md`, `ARCHITECTURE_DECISIONS.md`, `DATABASE_DESIGN.md`, `DATA_DICTIONARY.md`, and `AI_PROVIDER_MANAGEMENT.md`.

### 22.2 Honest Verification Summary
- **Master Quality Gate (`.\enterprise.ps1 -Action test -SkipInstall`, `validate_infrastructure.ps1`, & `pnpm build`):** Exited `0` cleanly: `ruff check` & `ruff format` clean, `452/452` backend Pytest unit/integration tests (`0` failures, `0` errors, `0` skipped in `26.536s`), Turborepo `pnpm lint` & `pnpm type-check` clean across all `6` workspace packages, `51/51` Vitest tests across `18` test files (`@socion/ui`: `7/7`, `web-admin`: `5/5`, `web-customer`: `22/22`, `mobile`: `17/17`), infrastructure validation passing, production `pnpm build` green, and `0` `cSpell` issues across `681` files.
- **Full-Stack Real-Service & Browser E2E (`.\enterprise.ps1 -Action e2e -NoBrowser -SkipInstall`):** `19/19` backend real-service E2E suites passed (`0` failures, `0` errors, `0` skipped in `64.211s`), recording `441` API traces, `23` cross-tenant isolation assertions, and `6` infrastructure checks (`145` verified RLS tables, Silo S3 PUT/GET roundtrip, `100.4ms` Celery roundtrip, zero worker errors); all `4/4` Playwright Chromium specs passed across `admin-portal.spec.ts` and `customer-portal.spec.ts` (`0` unexpected, `0` flaky, `0` skipped in `106.72s`), capturing `33` PNG evidence screenshots with zero console errors.

---

## 23. Milestone 23 — Campaign Management, Reusable Skills, Local DEV Mail Capture & Email OTP Verification (Prompt 32)

### 23.1 Key Capabilities Delivered
- **Engineering Governance & AI Skills Standardization (`AGENTS.md`, `GEMINI.md`, `.agents/`):** Updated rules and `.agents/skills/*/SKILL.md` to enforce reusable pagination/filter/sort/loader/form primitives, unified Email/OTP architecture, automated testing standards, security/RLS hygiene, and token/credit-efficient search practices.
- **Reusable Query & UI Component Primitives (`app/common/pagination.py`, `packages/ts-types/src/common.ts`, `packages/ui/src/`):** Delivered backend `ListQueryParams` + allowlist-checked `resolve_sort_expressions` + `PaginationMeta`, TypeScript table contracts, `@socion/ui` hooks (`usePagination`, `usePaginatedQuery`, `useTableState`, `useFilters`, `useDebouncedSearch`, `useSorting`, `useInfiniteQuery`, `useLazyLoad`, `useUnsavedChangesWarning`) and components (`DataTable`, `Pagination`, `PageSizeSelector`, `TableToolbar`, `SearchInput`, `FilterBar`, `FilterDropdown`, `DateRangeFilter`, `MultiSelectFilter`, `ActiveFilterChips`, `LoadingSpinner`, `SkeletonLoader`, `TableSkeleton`, `PageLoader`, `EmptyState`, `ErrorState`, `LazyImage`, `InfiniteScroll`, `FormField`, `FormErrorBanner`, `FormSubmitButton`, `UnsavedChangesBanner`).
- **Email Service Abstraction, Local DEV Mailpit Capture & Email OTP (`app/common/email.py`, `identity/otp_service.py`, `identity/otp_router.py`, `web-customer`):** Added `EmailService` with Mailpit `:1025`/`:8025` DEV Docker capture and Windows native SMTP fallback (`dev_mail_server.py`), salted HMAC-SHA256 `EmailOtpChallenge` & `EmailDeliveryLog` (`/api/v1/auth/verify-email/{send,confirm}`, `/api/v1/auth/password-reset/{request,confirm}`, `/api/v1/auth/email-logs`), fixed initial `is_verified=False` registration state, and delivered `EmailVerificationBanner` + Forgot Password OTP flows in Customer Portal.
- **Omnichannel Campaign Management & Orchestration (`apps/backend/app/modules/campaigns/`, Migration `20261129_0022`, `web-customer`, `apps/mobile`):** Delivered `13` RLS-enforced campaign tables (bringing verified `FORCE ROW LEVEL SECURITY` PostgreSQL tables to `158`) + `email_otp_challenges`/`email_delivery_logs`, `11`-state validated lifecycle blocking unapproved live activation, `ApprovalTargetType.CAMPAIGN`, `7` `campaigns.*` RBAC permissions, `5` `campaigns.*` entitlements, 80%/100% deduplicated budget alert notifications/emails, SSRF-checked UTM builder, consent-aware `inbox_contacts`/`whatsapp_contacts` audiences, metrics sync, CSV/JSON reports, Celery Beat `campaigns-lifecycle-sweep`, Customer Portal 6-step Wizard & Detail Workspace, and Mobile `Campaigns` tab (`apps/mobile/app/(tabs)/campaigns.tsx`).
- **Architecture, Documentation & Cross-Prompt Test Expansion:** Added [CAMPAIGN_MANAGEMENT_ARCHITECTURE.md](../campaigns/CAMPAIGN_MANAGEMENT_ARCHITECTURE.md), [EMAIL_AND_OTP_GUIDE.md](../deployment/EMAIL_AND_OTP_GUIDE.md), [ADR-0013](../adr/0013-campaign-management-reusable-ui-and-email-otp.md), and [PROMPT_32_IMPLEMENTATION_REPORT.md](./PROMPT_32_IMPLEMENTATION_REPORT.md); added server-side pagination on `/api/v1/admin/organizations`, added `campaigns` change-impact rules in `platform_ops/analyzer.py`, and added comprehensive unit/integration/E2E tests spanning all 32 completed prompts.

### 23.2 Honest Verification Summary
- **Master Quality Gate (`.\enterprise.ps1 -Action test -SkipInstall`, `validate_infrastructure.ps1`, & `pnpm build`):** Exited `0` cleanly: `ruff check` & `ruff format --check` clean across `361` Python files, `514/514` backend Pytest unit/integration tests passed (`0` failures, `0` errors, `0` skipped, `63%` line coverage across `42,139` statements in `app/`), Turborepo `pnpm lint`, `pnpm type-check` (`5/5` packages), and Next.js `pnpm build` passed cleanly, `77/77` Vitest tests passed across `26` test files (`@socion/ui`: `17/17`, `web-admin`: `7/7`, `web-customer`: `31/31`, `mobile`: `22/22`), infrastructure validation exited `0`, and `cspell lint` reported `0` issues across all checked files.
- **Full-Stack Real-Service & Browser E2E (`.\enterprise.ps1 -Action e2e -NoBrowser -SkipInstall` & `pnpm test:e2e`):** `21/21` backend real-service E2E suites passed (`477` API traces, `24` cross-tenant isolation checks, `6` infrastructure checks across `158` verified RLS tables, Silo S3 PUT/GET, Celery roundtrip, zero worker errors, live Mailpit `:8025` OTP/cooldown/lockout/replay checks, and Omnichannel Campaigns full lifecycle); `4/4` Playwright Chromium specs passed (`0` unexpected, `0` flaky, `0` skipped in `122.74s`), capturing `39` PNG evidence screenshots with zero browser console errors. Registered DEV release `v1.32.0` (`3d346acc-93f2-403f-b2cf-9e41f3b958c3`) with a pending DEV -> QA promotion request (`835a3ea6-5a74-4a6f-bd3f-2b756dff8a0a`, status `PENDING`) awaiting explicit human approval.






---

## 24. Milestone 24 — Post-Delivery Maintenance: DEV Seeder Idempotency, Deprecation Cleanup & Services Catalog (Session Continuation)

### 24.1 Deliverables Implemented
- **DEV Demo Seeder Idempotency Fixes (`scripts/seed_dev_demo_data.py`):** Corrected six seeder bugs discovered during live idempotency runs: (1) `voice_preset` changed from non-existent `WARM_ARTISANAL` to `FRIENDLY`; (2) inbox `assist_action` changed from non-existent `DRAFT_REPLY` to `REPLY_DRAFT`; (3) content calendar scheduled post now uses `submit_for_approval=True` and auto-approve via `POST /api/v1/approvals/instances/{id}/act` to satisfy the default approval workflow gate; (4) campaign channel `provider_key` corrected from `facebook`/`instagram` to `meta_facebook`/`meta_instagram`; (5) WhatsApp idempotency check switched to `GET /wabas` list (the `wabas_count` field on the subscription DTO does not exist); (6) monitoring alert fetch corrected from non-existent `GET /api/v1/platform/monitoring/alerts` to `GET /api/v1/platform/monitoring` with `data["alerts"]` extraction.
- **Full `HTTP_422_UNPROCESSABLE_ENTITY` Deprecation Elimination:** Replaced all `21` remaining occurrences of the deprecated Starlette constant across `8` backend Python files (`inbox/capability_guard.py`, `integrations/google_ads/client.py`, `integrations/google_ads/validators.py`, `integrations/whatsapp/client.py`, `integrations/whatsapp/service.py`, `integrations/whatsapp/validators.py`, `integrations/x/client.py`, `integrations/x/validators.py`) with the current `HTTP_422_UNPROCESSABLE_CONTENT`. Combined with the two `router.py` decorator fixes from the previous session, the codebase is now fully `StarletteDeprecationWarning`-free.
- **Full-Stack Services & Applications Catalog (`docs/architecture/SERVICES_AND_APPS_CATALOG.md`):** New comprehensive reference document cataloguing all 9 Docker Compose services (PostgreSQL 16, Redis 7, MinIO, Mailpit, FastAPI backend, Celery worker, Celery Beat, web-admin, web-customer), all 14 FastAPI backend modules with their router prefixes and key capabilities, all Celery queues and Beat schedules, all Admin portal sidebar panels, all Customer portal tabs and sub-panels, all Mobile app routes, all `@socion/ui` components and hooks, and DEV seed accounts with credentials.
- **cspell.json domain vocabulary additions:** Registered `axllent`, `Bandra`, `Chikmagalur`, `Arabica`, `craftspersons`, `pname`, `segs` to prevent false-positive spell-check failures on seeder and catalog content.

### 24.2 Honest Verification Summary
- **Backend Linting & Formatting (`ruff check apps/backend scripts` + `ruff format --check`):** Exited `0` — all checks passed across all files including the 8 newly fixed deprecation files.
- **Pytest Unit + Integration (`reports/e2e/evidence/backend-unit-junit.xml`):** `516/516` tests passed (`0` failures, `0` errors, `0` skipped, `79.70s`).
- **Full-Stack E2E (`reports/e2e/evidence/backend-e2e-junit.xml`):** `21/21` real-service E2E suites passed (`0` failures, `0` errors, `0` skipped, `76.30s`).
- **cspell lint:** `0` issues across all `748` checked files after adding domain words.
- **DEV Seeder (`.\enterprise.ps1 -Action seed`):** Idempotent exit `0` — live HTTP verification confirmed 2 teams, 2 businesses, 10 integration providers, 2 AI content items, 1 approval workflow, 1 pending approval task, 3 publishing schedules, 2 inbox conversations, 3 campaigns, 1 audience segment, 1 support ticket, 9 feature flags, 1 monitoring alert.
- **Zero remaining `HTTP_422_UNPROCESSABLE_ENTITY` occurrences** confirmed by search returning `0` matches.

## Latest validation source freeze

The current source selects Next.js 16.4.6, React 19.3.1, ESLint 10.16.0 and
native TypeScript CLI 7.0.2. Classic integration compatibility uses package
`@typescript/typescript6` 6.0.2 (exported API 6.0.3). Existing lint rules and
strict type checks remain enabled. Final results require fresh application
builds, local Docker startup, PowerShell checks and actual browser execution;
earlier dependency and build results are historical.

Payment-provider approval and credentials are explicitly deferred by the user.
Separate blank DEV/QA/PROD configuration fields are prepared and validated;
actual environment files are unchanged. No live payment capability is enabled
by configuration alone. Backend validation covers absent keys, invalid key
formats, provider modes, private representations and environment separation.
Marketing Automation remains gated; no remote deployment or live integration
completion is claimed.

The updated lockfile advisory check reported **zero known advisories across
894 resolved dependencies**. All five workspace Native TypeScript 7.0.2 checks
passed; both Next.js type-generation commands and subsequent portal checks
passed. Next.js selects the compatibility package classic checker for its own
build validation. These focused checks precede the final combined checkpoint.

## 25. Milestone 25 — Platform Stabilization, Audit Evidence & Durable Marketing Automation (Prompt 33)

### 25.1 Key Capabilities Delivered
- **Stabilization & Hardening (ADRs 0014–0027):**
  - Restricted runtime PostgreSQL application role (`NOSUPERUSER NOBYPASSRLS`, `init-app-role.sh`), atomic transaction-local RLS context across registration/checkout/webhooks, and tenant-independent sequential invoice identifiers (`INV-{YYYY}-{seq}`).
  - Strict `HttpOnly`/`SameSite=Strict` cookie authentication, Argon2id password hashing with login-time upgrade, and protected `POST /api/v1/integrations/oauth/callback/{provider_id}` OAuth browser-return handoff (`OAuthReturnPanel.tsx`) with `FOR UPDATE` single-use state consumption.
  - Bounded Redis leader lease (`app/core/scheduler.py` `LeaseScheduler`) for Celery Beat, atomic campaign lifecycle/budget threshold claims, capture-only sandbox email transport, fail-closed non-sandbox billing refusal (`BILLING_PROVIDER_UNAVAILABLE` HTTP 503), and release deployment/restore truth (pending status until real execution).
  - Updated runtime baseline (`Python 3.15.2`, `Node.js 26.13.1 LTS`, `pnpm 12.25.1`, `Next.js 16.4.6`, `React 19.3.1`, `Vitest 5.1.2`, `Expo SDK 58`), shared `AppShell`/accessible `ConfirmDialog`/theme persistence (`packages/ui`), and explicit local target checks across `enterprise.ps1`, `Enterprise.Operations.ps1`, and all 12 Git-tracked `.ps1` scripts.
- **Durable Marketing Automation (`apps/backend/app/modules/automation/`, Migration `20261201_0024`):**
  - Transactional domain event bus (`app/common/events.py`), immutable published workflow versions, graph validator (bounded AND/OR conditions, allowlisted `$event.contact_id`/`$event.campaign_id` bindings, finite DAG & loop protection), Celery `automation-sweep` + `dispatch_organization_task` with locked worker claims, durable delays, Approval Engine waiting nodes, and safe retry/pause/resume/cancel controls.
  - Customer Portal visual workflow editor & run monitor (`apps/web-customer/src/components/automation/`), Admin aggregate monitor (`AdminAutomationMonitorPanel.tsx`), and Mobile automation routes (`apps/mobile/app/automations/`).
  - Resolved post-mutation `AutomationRunMonitor.tsx` polling/invalidation race and Playwright synchronization (`automation-browser-helpers.ts`, `automation-workflows.spec.ts`) so all 10 isolated portal + automation browser journeys pass with zero `net::ERR_ABORTED` errors.

### 25.2 Honest Verification Summary (DEV Sandbox Scope)
- **Provenance-Bound Audit & Verification Tooling:** `scripts/testing/run_platform_checks.py` (14 suites), `build_container_images.py`, `verify_portal_themes.ps1`, `verify_backend_services.ps1 -VerifyPortals` (restricted `audit_app` role, real Postgres/Redis/Silo/Mailpit/Worker/Beat + Playwright), `verify_compose_services.py`, and `platform_audit.py`.
- **Scope Limits:** DEV/sandbox mode only (`ENABLE_SANDBOX_MODE=true`); live external providers, live Stripe/Razorpay payments, native mobile APK/IPA device runs, and QA/PROD promotions remain gated/untested until explicit authorization and credentials.

## 26. Milestone 26 — Consolidated Analytics, Business Intelligence & Enterprise Reporting (Prompt 34)

### 26.1 Key Capabilities Delivered
- **Centralized Analytics Engine (`apps/backend/app/modules/analytics/`, Migration `20261202_0025`, ADR-0029):**
  - 2 global catalog tables + 9 RLS-enforced tenant tables with composite `(organization_id, created_at DESC)` indexes and idempotent `AnalyticsDailyRollup` keys (`uq_analytics_rollup_idempotent`).
  - Verified RBAC permissions (`analytics:ads_view`, `analytics:financial_view`, `analytics:agency_portfolio_view`, `reports:create|edit|export|schedule|recipients_manage`, `platform:analytics_view`) and billing entitlements (`analytics.*`, `reports.*`).
  - Reuses all 10 provider adapters/snapshots (plus newly added GBP Performance API v1 daily metrics & search keywords), Campaign Management budgets/UTMs/snapshots, Publishing Scheduler post performance/reuse flags (no auto-republish), and `AgencyClientRelationship` bounds with single-currency integrity and strict `MetricAvailabilityStatus` reporting.
- **Custom Report Builder, Exporters & Scheduled Email Delivery:**
  - Zero-dependency pure-Python PDF (`%PDF-1.4`), OOXML `.xlsx`, and UTF-8 `.csv` generators with formula-injection sanitization, private S3/authenticated download endpoints, 8 reusable templates, and idempotent Celery Beat recurring delivery via `EmailService`.
- **Grounded AI Insights & Platform Admin BI:**
  - FinOps-tracked AI summaries (`ai_engine` gateway) honoring `ai_insights_enabled` admin opt-out, plus `GET /api/v1/platform/admin/bi` for authorized platform administrators.
- **Cross-Platform Interfaces:**
  - Shared `@socion/ts-types` analytics contracts & `@socion/ui` chart/card components (`AnalyticsCharts.tsx`), Customer Web (`AnalyticsWorkspacePanel.tsx`), Admin Web (`AdminBiPanel.tsx`), and Mobile (`apps/mobile/app/(tabs)/analytics.tsx`).

---

## 27. Milestone 27 — Enterprise CRM, Lead Management & Customer Lifecycle Management (Prompt 35)

### 27.1 Key Capabilities Delivered
- **CRM Modular Monolith & Database Schema (`apps/backend/app/modules/crm/`, Migration `20261202_0026`, ADR-0030):**
  - 26 tenant-scoped tables under `ENABLE + FORCE ROW LEVEL SECURITY`, composite `(organization_id, created_at DESC)` indexes, and FK B-tree indexes covering contacts, companies, leads, lead sources, assignment rules, scoring rules, pipelines/stages, opportunities/products/stage history, activities, segments/membership history, lifecycle stages/history, consent records, duplicate merge history, communication logs, import/export jobs, and audit logs.
  - 17 atomic `crm:*` RBAC permissions in `app/core/authorization.py` (including field-level `crm:contacts_pii_view` masking) and 6 billing entitlements (`crm.*`) in `scripts/seed_default_accounts.py`.
- **Cross-Module Integrations:**
  - **Unified Inbox:** `/api/v1/crm/inbox/conversations/{id}/context` and `/api/v1/crm/inbox/link` with mandatory manual confirmation for uncertain identity matches and non-duplicating `CrmTimelineService` projections.
  - **Marketing Automation:** Extended `app/common/events.py` (`EVENT_TYPES`, `EVENT_FIELDS`) and `automation/actions.py` with 11 CRM triggers and 9 idempotent CRM actions (`crm/automation_hooks.py`).
  - **Communications, AI & Analytics:** Consent-gated 1:1 Email (`EmailService`) & Meta-template-checked WhatsApp outreach, `ai_engine` FinOps-metered CRM assistance (human review required), pure-Python CSV/XLSX import/export via private S3, Celery Beat `crm-overdue-and-retention-sweep`, and `/api/v1/analytics/crm` BI integration with honest data-limitation disclosures.
- **Cross-Platform Interfaces:**
  - Shared `@socion/ts-types` (`packages/ts-types/src/crm.ts`), Customer Portal `CRM & Leads` workspace (`CrmWorkspacePanel.tsx`, `CrmPipelineAndOpsViews.tsx`) + Inbox sidebar (`InboxContextInspector.tsx`), Admin Portal `CRM Governance` overview (`AdminCrmPanel.tsx` backed by non-PII `GET /api/v1/crm/admin/overview`), and Mobile CRM tab (`apps/mobile/app/(tabs)/crm.tsx`).
- **DEV Fixtures & Operational Guides:**
  - Added idempotent DEV CRM fixtures in `scripts/seed_dev_demo_data.py` (`_seed_enterprise_crm`), synchronized `docs/database/DATABASE_DESIGN.md`, `docs/database/DATA_DICTIONARY.md`, and `docs/architecture/API_ARCHITECTURE.md`, and documented workflows in `docs/crm/ENTERPRISE_CRM_ARCHITECTURE.md`, `docs/crm/LEAD_AND_PIPELINE_OPERATIONS.md`, and `docs/crm/CRM_USER_AND_ADMIN_GUIDE.md`.

### 27.2 Verification Scope & Known Limits
- **Unit, RBAC, Security & UI Suites:** Backend CRM suite (`apps/backend/tests/crm/test_crm_unit_and_security.py`), Web Customer CRM & Inbox tests (`crm_workspace.test.tsx`, `inbox.test.tsx`), Web Admin CRM test (`admin_crm.test.tsx`), Mobile CRM test (`crm_mobile.test.ts`), `ruff`, and `cspell lint` verified locally after implementation.
- **Live Infrastructure Limits:** Real-service backend E2E (`apps/backend/tests/e2e/test_e2e_crm.py`), Playwright CRM journeys (`tests/e2e/playwright/crm.spec.ts`), and live PostgreSQL 16 `alembic upgrade/downgrade` require a running Docker Desktop / PostgreSQL daemon and remain unexecuted when `dockerDesktopLinuxEngine` is unavailable.
- **Provider Boundaries:** Meta Lead Ads ingestion returns `REQUIRES_META_LEADS_ACCESS` without approved tier access; Google Calendar activity sync records `NOT_CONNECTED` unless an authorized connector is linked; CRM CAC/attribution explicitly emits `data_limitations` when verified spend or attribution data is absent.

---

## 28. Milestone 28 — Enterprise SEO & Social Media Optimization (SMO) Management (Prompt 36)

### 28.1 Key Capabilities Delivered
- **Modular Monolith & Schema (`apps/backend/app/modules/seo/`, Migration `20261203_0027`, ADR-0031):**
  - 23 forced-RLS tenant-scoped SQLAlchemy models (`ENABLE` + `FORCE ROW LEVEL SECURITY` bound to `app.current_organization_id`), B-tree FK indexes, and `(organization_id, created_at DESC)` indexes (verified against live PostgreSQL 16 via `alembic upgrade head`, `downgrade 20261202_0026`, and re-upgrade to `20261203_0029 (head)`).
  - 13 `seo:*` RBAC permissions plus `PlatformPermission.SEO_SETTINGS_MANAGE` in `app/core/authorization.py`, and 6 `seo.*` plan feature entitlements in `scripts/seed_default_accounts.py`.
- **Google Search Console Adapter (`apps/backend/app/modules/integrations/gsc/`):**
  - Registered `google_search_console` (`webmasters/v3` + `searchconsole/v1`, `webmasters.readonly` scope, unsupported `gsc.force_indexing`) supporting Search Analytics (`query`, `page`, `country`, `device`, `searchAppearance`), Sitemaps listing, and URL Inspection.
- **SSRF-Safe Crawler, Verification & Analyzers:**
  - Explicit `DNS_TXT` / `HTML_FILE` / `HTML_META` ownership verification; async BFS crawler validating every redirect hop via `validate_external_url`, honoring `robots.txt` + `Crawl-delay`, crawl/depth/size/timeout limits, loop/duplicate detection, and auth-wall skipping; Technical, On-Page, JSON-LD Structured Data, Accessibility/UX, and readability analyzers explicitly labeled as SocionAI Heuristic Indicators.
- **Keywords, Local SEO, Competitors, Backlinks, SMO & AI Optimization:**
  - Strict `MEASURED`/`ESTIMATED`/`UNAVAILABLE` keyword provenance (never fabricating search volume or rankings); Local SEO NAP & GBP consistency + human-approved review reply drafts; public-only competitor HTML snapshots; AES-256-GCM pluggable `BacklinkProviderPort` (`UNAVAILABLE` when unconfigured); 6-network SMO audits; FinOps-tracked AI SEO/SMO drafts (`ai_engine`); Celery `seo` audit worker & `seo.*` automation hooks; 10 SEO/SMO BI report templates integrated with Prompt 34 PDF/XLSX/CSV exporters.
- **Cross-Platform Interfaces:**
  - Shared `@socion/ts-types` (`packages/ts-types/src/seo.ts`), Customer Web `SEO & SMO` workspace (`SeoWorkspacePanel.tsx`, `SeoAuditAndKeywordsViews.tsx`, `SeoGrowthAndReportsViews.tsx`), Admin Web `SEO & Crawler` (`AdminSeoSettingsPanel.tsx`), and Mobile `SEO & SMO` (`apps/mobile/app/(tabs)/seo.tsx`).

### 28.2 Verification & Deferred Live-Provider Boundaries
- **Isolated Containerized & Sandbox Verification (`verify_backend_services.ps1 -VerifyPortals`, Run `fb0ee96082f344f4950d18f11dfa75fc`):** Executed against `pgvector/pgvector:pg16` (`NOSUPERUSER NOBYPASSRLS` application role), `redis:7.2-alpine`, `pgsty/silo:latest`, Mailpit, FastAPI API, Celery Worker, and Celery Beat. Fixed `20261203_0027` RLS `NULLIF(..., '')::uuid`, `_find_gsc_connection` provider join (`IntegrationProvider`), `resolve_date_window` / `prev_*` dashboard bounds, `OAuthTokenBundle.raw_metadata` & `DiscoveredExternalAccount.provider_account_id` in `GoogleSearchConsoleAdapter`, `is_agency_delegate and restricted_business_ids` filtering in `service_core`/`service_growth`, `assemble_brand_context(tenant_context=...)` in `generate_seo_ai_optimization`, per-org `admin/seo/overview` RLS binding, and `web-customer` logout query cancellation.
- **Verified Suites (`exit_code: 0`):** Backend unit/integration suite (**878/878**), isolated Docker backend E2E (**60/60**, including `test_e2e_seo.py`), Chromium Playwright portal workflows (**18/18**, including `tests/e2e/playwright/seo.spec.ts`), `pnpm type-check`, `pnpm lint`, `pnpm build`, `@socion/ui` (**43/43**), `web-customer` (**121/121**), `web-admin` (**34/34**), `mobile` (**45/45**), `ruff check`, and `cspell`.
- **Deferred External Live Credentials:** Live Google Search Console OAuth/API queries (`google_search_console`) and commercial third-party backlink API keys (`BacklinkProviderPort` external adapters) are verified only via deterministic sandbox adapters (`GoogleSearchConsoleAdapter` sandbox mode, `SandboxMockBacklinkProvider`) and await production domain deployment credentials per explicit user directive.

---

## 29. Milestone 29 — Advanced AI Creative Studio, Brand Asset Management & Enterprise Design Templates (Prompt 37)

### 29.1 Key Capabilities Delivered
- **Modular Monolith & Forced-RLS Schema (`apps/backend/app/modules/creative_studio/`, Migration `20261203_0028`, ADR-0032):**
  - 1 platform-governed system template catalog (`creative_system_templates`) plus 13 tenant-scoped SQLAlchemy models (`ENABLE + FORCE ROW LEVEL SECURITY` bound to `app.current_organization_id`), B-tree foreign-key indexes, and `(organization_id, created_at DESC)` composite indexes.
  - Added nullable links on `campaigns.CampaignAssetLink` (`creative_project_id`, `creative_document_id`, `brand_asset_id`) and `publishing.ContentSchedule` (`creative_document_id`), registered 8 atomic `creative:*` RBAC permissions + `PlatformPermission.CREATIVE_STUDIO_MANAGE` in `app/core/authorization.py`, and seeded 6 `creative.*`/`brand.*` feature entitlements in `scripts/seed_default_accounts.py`.
- **Capability-Gated AI Creative Gateway & FinOps Accounting (`apps/backend/app/modules/ai_engine/`):**
  - Extended `AiProviderAdapterPort` with `AiImageEditOperation` (`VARIATION`, `EDIT`, `REMOVE_BACKGROUND`, `ENHANCE_UPSCALE`, `RESIZE`, `EXPAND_OUTPAINT`), capability matrix enforcement in `gateway.py` (`list_capable_models`, `model_supports_capability`, `execute_image_operation_with_failover`), explicit HTTP `422 AI_CAPABILITY_UNSUPPORTED` when unsupported, and customer brand prompt context injection isolated from SocionAI platform branding.
- **Secure Media Validation, Brand Asset Library & Guidelines (`media_processor.py`, `brand_service.py`, `tasks.py`):**
  - Magic-byte format verification (`PNG`, `JPEG`, `WebP`, `GIF`, `SVG`, `PDF`, `WOFF2`, `TTF`, `OTF`), EICAR & prohibited extension screening (explicit `SCAN_SKIPPED_UNCONFIGURED` status when no AV daemon is present), XML/SVG XSS sanitization, SHA-256 deduplication, immutable asset version history, archive/restore, private S3 keys + signed URLs, and Celery `ai_gen` background PNG thumbnail/variant generation.
  - Multi-brand `CreativeBrandGuideline` kits synced with customer `BrandProfile` without altering SocionAI platform UI identity.
- **Design Templates, Visual Editor, Multi-Platform Adaptation & Exports (`presets.py`, `exporters.py`, `studio_service.py`):**
  - 13 seeded system template categories + duplicate/favorite/versioned tenant templates, structured versioned `canvas_json` editor (`CreativeVisualEditor.tsx`) with Undo/Redo/Safe Zone/Grid/Layers/Brand Asset insertion, `adapt_canvas_to_format` with automatic `needs_manual_review` flagging on aspect-ratio shift, server SVG/`%PDF-1.4`/PNG + Canvas-validated JPEG/WebP exports, `approvals` integration (`CREATIVE_DOCUMENT`, `BRAND_ASSET`, `DESIGN_TEMPLATE`) with automatic re-approval invalidation on edit, campaign/schedule linking, and honest creative analytics (`UNAVAILABLE` when unmeasured).
- **Cross-Platform Customer, Admin & Mobile Interfaces:**
  - `@socion/ts-types` (`packages/ts-types/src/creative_studio.ts`), Customer Portal **AI Studio -> Design Studio & Brand Assets** (`CreativeStudioWorkspace.tsx`, `CreativeGenerationWizard.tsx`, `CreativeVisualEditor.tsx`, `BrandAssetsAndGuidelinesView.tsx`, `TemplateGalleryAndOpsView.tsx`), Admin Control Center **Creative Governance** (`AdminCreativeStudioPanel.tsx`), and Mobile **Creative Studio** tab (`apps/mobile/app/(tabs)/creative.tsx`).
  - Documented architecture in [`docs/ai/CREATIVE_STUDIO_ARCHITECTURE.md`](file:///d:/GitHub/rakshakar/SocionAI/docs/ai/CREATIVE_STUDIO_ARCHITECTURE.md).

---

## 30. Milestone 30 — Enterprise Platform Administration, Support, Monitoring & Operations (Prompt 38)

### 30.1 Key Capabilities Delivered
- **Consolidated RBAC & Identity Security (`app/core/authorization.py`, `app/modules/identity/`, `app/core/tenancy.py`):**
  - Added `SECURITY_ADMIN` and `BILLING_ADMIN` to `PlatformAdminRole` alongside 16 granular `PlatformPermission` bindings across incidents, alerts, centralized logs, SOC security actions, background jobs, runtime configs, SLAs, status page, backup/DR, and billing governance.
  - Added `token_version` (`tv` JWT claim enforcement), `force_password_reset`, `failed_login_attempts`, and `locked_until` lockout protection on `User`.
- **Database Schema & Multi-Tenant RLS (`apps/backend/alembic/versions/20261203_0029_enterprise_platform_ops_support_monitoring.py`):**
  - Added 13 global operational tables (`platform_service_health_history`, `platform_apm_metrics`, `platform_operational_logs`, `platform_alert_rules`, `platform_alert_notifications`, `platform_incidents`, `platform_incident_updates`, `platform_job_executions`, `platform_security_events`, `platform_sla_policies`, `platform_restore_records`, `platform_operational_configs`, `platform_maintenance_announcements`), 3 RLS-forced tenant tables (`platform_support_comments`, `platform_support_attachments`, `platform_sla_events`), and additive SLA/incident fields on `platform_support_tickets`.
- **Observability, Incidents, SOC, Support/SLA & DR (`apps/backend/app/modules/platform_ops/`):**
  - `telemetry_collector.py`, `logging.py`, `middleware.py`, `celery_app.py`: Secret-redacted bounded in-memory APM, log, and Celery task telemetry without hot-path DB overhead.
  - `monitoring_service.py`: Enterprise Control Center overview (`/api/v1/platform/admin/control-center`), rate-guarded service discovery (`/monitoring/services`), honest infrastructure telemetry (`/monitoring/infrastructure`), APM query (`/monitoring/apm`), centralized redacted logs & CSV export (`/logs`, `/logs/export`), allowlist-gated background job retry/cancel (`/jobs`), integration health (`/integrations/health`), and usage governance (`/usage-governance`).
  - `incidents_service.py`: 7-step incident lifecycle with `dedup_key` deduplication (`/incidents`), cooldown-deduplicated alert rules (`/monitoring/alert-rules`), maintenance announcements (`/maintenance`), and sanitized public status page (`/api/v1/platform/status`).
  - `support_service.py` & `security_audit_service.py` & `ops_config_service.py`: Paginated support search, strict `is_internal` comment/attachment separation, business-hour/holiday SLA analytics, SOC actions (session revocation, disable, force reset, integration revocation), consolidated audit center (`/audit-center`), backup checksum/artifact validation, fail-closed restore safeguards (`BLOCKED` for unverified/PROD auto-overwrite), secret-rejecting runtime configs, and release comparison.
- **Admin Control Center, Customer Status Page & `enterprise.ps1`:**
  - Upgraded `AdminOverviewPanel.tsx` and added `AdminMonitoringLogsPanel.tsx`, `AdminIncidentsAlertsPanel.tsx`, `AdminJobsIntegrationsPanel.tsx`, `AdminSecurityAuditPanel.tsx`, and `AdminSupportDrConfigPanel.tsx` in `apps/web-admin`.
  - Upgraded `CustomerReportsAndSupportPanel.tsx` and added `/status` (`apps/web-customer/src/app/status/page.tsx`) backed by `packages/ts-types/src/platform_ops.ts`.
  - Extended `enterprise.ps1` and `scripts/operations/Enterprise.Operations.ps1` with `backend-test`, `frontend-test`, `integration-test`, `env-validate`, `release-report`, and DEV-only guarded `restore` (with QA/PROD fail-closed blocks preserved).
  - Documented architecture and procedures in `docs/adr/0033-enterprise-platform-ops-monitoring-and-support.md`, `docs/deployment/ENTERPRISE_OPS_RUNBOOK.md`, and `docs/deployment/BACKUP_ROLLBACK_AND_DR.md`.

### 30.2 Verification Results & Remaining Limits
- **Workspace JS/TS/Mobile Gate:** `pnpm type-check`, `pnpm lint`, `pnpm test`, and `pnpm build` passed across all packages (`@socion/ts-types`, `@socion/ui` `43/43` tests, `mobile` `45/45` tests + Expo Android export, `web-admin` `34/34` tests + Next production build, `web-customer` `121/121` tests + Next production build including `/status`).
- **Platform Quality Gate (`run_platform_checks.py`):** All 14 suites (`spell`, `ruff`, `format`, `backend` `878/878` unit/integration tests, `lint`, `type-check`, `shared-ui` `43/43`, `admin` `34/34`, `customer` `121/121`, `mobile` `45/45`, `operations` `103/103` Pester assertions, `infrastructure`, `reporting` `260/260`, and `build`) passed cleanly with exit code `0`.
- **Credentials, Docs & Live DEV Verification Sync:** Synchronized `README.md`, `docs/architecture/SERVICES_AND_APPS_CATALOG.md`, and `docs/deployment/LOCAL_DEVELOPMENT_GUIDE.md` across all 9 runtime Compose services, Mailpit (`:8025` / `:1025`), Expo SDK 58 Mobile Companion App (`apps/mobile`), and all 7 DEV role accounts (`admin@`, `owner@`, `orgadmin@`, `member@`, `collaborator@`, `viewer@`, `agency@`); seeded the running DEV Docker stack (`.\enterprise.ps1 -Action seed -SkipInstall`) and verified live logins (`200 OK`) plus Playwright Chromium sign-in and reload cookie persistence across both `http://localhost` and `http://127.0.0.1` (`CORS_ORIGINS` / `OAUTH_ALLOWED_REDIRECT_URIS` DEV loopback defaults and `@socion/ui` `resolveApiBaseUrl()` alignment).
- **Isolated Browser & Static Audit Verification:** `scripts/testing/verify_portal_themes.ps1 -Mode themes` executes `16` headless Chromium UI/theme/viewport checks (`theme-persistence.spec.ts` across `5` viewports, cross-tab theme sync, OAuth popup recovery, keyboard disconnect modal); `scripts/testing/verify_portal_themes.ps1 -Mode workflows` (invoked via `verify_backend_services.ps1 -VerifyPortals`) executes **`42` Chromium Playwright cases** (`18` end-to-end cookie portal/feature specs across Admin, Customer, Automation, Analytics & BI, CRM, Creative Studio, and SEO/SMO plus `24` portrait/landscape responsive layout checks in `tests/e2e/playwright/responsive-layout.spec.ts` covering `375x812`, `390x844`, `812x375`, `844x390`, `768x1024`, `1024x768`, `1280x720`, and `1440x900`); `scripts/testing/platform_audit.py --environment DEV` verifies zero documentation or source findings across provenance-matched manifests (retaining only the `3` intentional fail-closed governance blockers).
- **Live PostgreSQL 16 Migration & RLS (Historical Run on Commit Baseline):** Against an isolated disposable `pgvector/pgvector:pg16` container (preserving existing services/volumes), `alembic upgrade head` migrated cleanly to `20261203_0029 (head)`, verified `relrowsecurity=t` and `relforcerowsecurity=t` in `pg_class` on `platform_support_tickets`, `platform_support_comments`, `platform_support_attachments`, and `platform_sla_events`, and verified clean `alembic downgrade 20261203_0028` and re-upgrade to `20261203_0029 (head)`.
- **Isolated Live Containerized E2E (`build_container_images.py` & `verify_backend_services.ps1 -VerifyPortals`):** Built fresh `backend`, `web-admin`, and `web-customer` container images (`PASSED`) and executed full isolated DEV services (`pgvector/pgvector:pg16` with `NOSUPERUSER NOBYPASSRLS` application role, `redis:7.2-alpine`, `pgsty/silo:latest`, Mailpit, FastAPI API, Celery Worker, and Celery Beat). Fixed `ensure_crm_entitlement` (`decision.is_allowed`/`code`/`message`) in `apps/backend/app/modules/crm/service.py` plus `test_e2e_crm.py` admin token await, achieving **59/59** real-service backend E2E passes (`0` failures, `0` errors, `0` skipped) and **12** real cookie portal browser specs (`PASSED`).
- **External & Governance Blockers / Limits:**
  - `Deploy-To-GitHub.ps1` remote push requires the `RAKSHAKAR` `gh` account for `origin` (`https://github.com/RAKSHAKAR/Social_Media_Tool.git`); PowerShell 7+ (`pwsh`) is not installed on `PATH`.
  - Live billing execution (`BILLING_PROVIDER_UNAVAILABLE`) and remote QA/PROD deploy/restore actions remain intentionally fail-closed (`BLOCKED`).
  - Host-level CPU/RAM metrics, S3 bucket byte totals, and external API quotas are explicitly reported as `UNAVAILABLE` when unmeasured by the current environment.
  - Enterprise-wide Prompts 1–38 completion audit remains gated on explicit user authorization per Prompt 38 Section 30.

---

## 31. Unified Setup, Service Connections & Platform Credential Vault

- **Platform Admin Setup & Service Vault (`apps/backend/app/modules/integrations/setup_service.py`, Migration `20261215_0030`):**
  - Added `platform_service_configs` storing platform OAuth App credentials (`google_oauth`, `meta_oauth`, `linkedin_oauth`, `x_oauth`, `youtube_oauth`, `pinterest_oauth`, `whatsapp_oauth`, `google_calendar`), Email/SMTP (`smtp_email`), Billing (`stripe_billing`, `razorpay_billing`), and Webhooks (`webhook_security`) using `TokenVaultService` AES-256-GCM encryption (unique IVs + AAD) and audit logging (`PlatformOpsAuditLog`), plus env-var precedence fallback in `resolve_connection_oauth_client_pair_with_vault`.
  - Built Platform Admin **Setup & Service Connections** tab ([`AdminServiceSetupPanel.tsx`](file:///d:/GitHub/rakshakar/SocionAI/apps/web-admin/src/components/AdminServiceSetupPanel.tsx)) supporting encrypted saves, secret clearing, connection readiness tests, and quick links to AI Provider Governance.
- **Customer Portal Setup & Settings Hub (`GET /api/v1/integrations/setup-readiness`, [`SetupSettingsHubPanel.tsx`](file:///d:/GitHub/rakshakar/SocionAI/apps/web-customer/src/components/SetupSettingsHubPanel.tsx)):**
  - Added unified **Setup & Settings** workspace combining onboarding readiness steps, embedded 11-provider OAuth management (`ConnectedAccountsHubPanel`), CRM Channel & Calendar readiness + Settings link, X (Twitter) BYOK credentials, and SEO Backlink provider setup.

---

## 32. Reusable Fluent UI Shell, Agent Orchestrator & Full-Stack E2E Verification (2026-12-16)

- **Reusable `@socion/ui` Shell & Controls (`packages/ui/src/components/`):**
  - **Navigation (`AppShell.tsx`):** Grouped desktop sidebar with `lucide-react` icons across all 19 Admin and 26 Customer tabs, `Ctrl+K` keyboard-navigable command palette, sticky Fluent acrylic header, and mobile safe-area bottom rail (without redundant desktop collapse chrome).
  - **Single Theme Switcher (`ThemeToggle.tsx`):** Replaced dual redundant toggle + select controls with a single accessible `Light Mode` / `Dark Mode` pill button synced via `localStorage` and cross-tab `socionai-theme` cookie.
  - **Account Menu (`UserMenu.tsx`):** Reusable dropdown menu consolidating user email, role/verification status badge, workspace quick links, and Sign Out (`admin-logout-btn` / `customer-logout-btn`) with Escape and outside-click dismissal.
  - **Pagination & Loaders (`DataTable.tsx`, `LoadingStates.tsx`):** Enforced `40px` minimum touch-target heights and `#E32200` focus rings on `Pagination` and `PageSizeSelector`, alongside `PageLoader`, `TableSkeleton`, `SkeletonLoader`, and `LoadingSpinner`.
- **Autonomous Agent Orchestrator (`apps/backend/app/modules/automation/agent_orchestrator.py`, `AgentOrchestratorSection.tsx`):**
  - Added 9-stage autonomous marketing pipeline state, mode control (`off`/`assist`/`approval`/`auto`), and attention triage panel on the Customer Portal Dashboard with `min-w-0` responsive grid containment; wired `control_agent("run")` to trigger active automation workflows.
- **LinkedIn AI Autopilot Preset & Recurring Automation (`apps/backend/app/modules/automation/`, `ai_engine/service.py`, `LinkedInAutopilotPresetModal.tsx`):**
  - Added recurring `daily` / `weekly` schedule triggers (`ScheduleRecurrence`, `compute_next_scheduled_at`) and typed `$steps.<node_id>.<field>` / `$run.next_publish_at` step-output chaining in `automation/runtime.py` & `actions.py`.
  - Added `research_linkedin_topic` (`ai_engine/service.py`), `generate_image` automation action (`generate_images` + `import_ai_media_asset`), and `POST /api/v1/automations/presets/linkedin-autopilot` building a 5/6-node pipeline (Schedule -> Topic/Hook Research -> GPT-4o Post -> GPT Image / DALL-E Visual -> Optional Approval -> LinkedIn Schedule).
  - Added `LinkedInAutopilotPresetModal` in `AutomationWorkspacePanel.tsx` (`apps/web-customer`) and verified via `test_linkedin_autopilot_workflow.py`, `test_automation_contracts.py`, `test_automation_action_permissions.py`, `linkedin_autopilot_modal.test.tsx`, `ruff check`, `tsc --noEmit`, `eslint`, and `cspell`.
- **Verified DEV / Isolated Test Execution (2026-12-16):**
  - **Isolated Backend E2E (`.\enterprise.ps1 -Action e2e`, `NOSUPERUSER NOBYPASSRLS`):** `60 / 60` passed (`100%`).
  - **Plan 1 Header & Dynamic Top Banner (2026-12-16):**
    - Implemented Admin-configurable dynamic top banner (`PUT /api/v1/platform/banner` stored in `PlatformOperationalConfig`, consumed by `GET /api/v1/platform/environment` and `EnvironmentBanner.tsx`) supporting `environment`, `notification`, and `coupon` modes across `DEV`/`QA`/`PROD`/`SANDBOX`.
    - Redesigned `AppShell` header with centered AWS-style `Ctrl+K` command search, conditional `customer-org-switcher` (`organizations.length > 1`), `UserMenu` (`"Hi, <FirstName>"` + embedded `ThemeToggle`), `PublicHeader` for `/status`, and `MobileHeaderRight` in `apps/mobile`.
    - Locked specification in [UI_UX_CONTROLS_LOCK.md](file:///d:/GitHub/rakshakar/SocionAI/docs/architecture/UI_UX_CONTROLS_LOCK.md).
  - **Plan 2 Navigation, Group Icons, Mobile `More` & SPA Lazy Loading (2026-12-16):**
    - Added `groupIcons` + expandable/collapsible submenus on desktop sidebar and 5-slot mobile bottom rail (`4` primary `[Icon]`+label tabs + `More` slide-up `All Workspaces` sheet) in `AppShell.tsx`, plus `icon` support on `UserMenuQuickLink`.
    - Converted all 19 Admin and 26 Customer tab panels to `next/dynamic` lazy-loaded chunks and enabled `staleTime: 30_000` in `QueryProvider.tsx`; updated Mobile app (`apps/mobile`) to 5-tab bar + `more.tsx`.
    - Locked specification in [UI_UX_CONTROLS_LOCK.md](file:///d:/GitHub/rakshakar/SocionAI/docs/architecture/UI_UX_CONTROLS_LOCK.md).
  - **Plan 3 Progressive Web App — PWA (2026-12-16):**
    - Added `PwaRegistrar` in `@socion/ui` (mounted in `QueryProvider` for both portals), `/manifest.webmanifest` (`display: "standalone"`, `theme_color: "#E32200"`), and static-asset `public/sw.js` (bypassing `/api/` and `navigator.webdriver` contexts) across `web-admin` and `web-customer`, plus Expo Web PWA metadata in `apps/mobile/app.config.ts`.
    - Locked specification in [UI_UX_CONTROLS_LOCK.md](file:///d:/GitHub/rakshakar/SocionAI/docs/architecture/UI_UX_CONTROLS_LOCK.md).
  - **Plan 4 Default-Collapsed Navigation Groups (2026-12-16):**
    - Updated `AppShell.tsx` (`groupOverrides` state) so only the active landing group (`Overview` / Dashboard) is expanded by default and all other groups start collapsed (`aria-expanded="false"`) until clicked.
    - Updated [UI_UX_CONTROLS_LOCK.md](file:///d:/GitHub/rakshakar/SocionAI/docs/architecture/UI_UX_CONTROLS_LOCK.md) and verified with `clickPortalNav` across all Playwright portal workflows.
  - **Plan 5 & Plan 6 + Shared Enhancements (2026-12-16):**
    - **Plan 5 (`UserMenu` & `ThemeToggle`):** Added `variant="switch"` to `ThemeToggle.tsx`, formatted role/permission pills (`Super Admin`, `Owner`), responsive `max-w-80` dropdown width, circular avatar, and `Setup & Settings`-matched `Appearance` row.
    - **Plan 6 (`InfoHint`, `PulseCard` `hint`, `MobileInfoHint`):** Added accessible `?` popover/modal (`What`, `When`, `Why`, `Calculation / Formula`) on hover/click with `Escape` handling across `@socion/ui`, `AdminOverviewPanel`, `CustomerDashboardPanel`, and `apps/mobile`.
    - **Brand Icons, Searchable Multi-Select, CSV Export & URL Sync:** Added `ProviderBrandIcon` (`ConnectedAccountsHubPanel` `?tab=integrations` + all 9 Channel workspaces), `KpiStatCard` + `PulseCard.icon` + `InfoHint` across `AdminOverviewPanel` and `229` `PulseCard`s in `55` files, `SearchableMultiSelect` + `SearchableSelect` (`FilterControls.tsx`), `DataTable` (`exportRowsToCsv` + `rowTestId`) in `AdminOrganizationsPanel` & `AdminBillingPanel`, `"Configure Top Banner"` shortcut on Admin Overview, and `pushState` `?tab=` history sync.
    - Verified via `@socion/ui` (`49 / 49` + `tsc --noEmit`), `run_platform_checks.py --suite build` (`spell` + `build`), `.\enterprise.ps1 -Action e2e` (`60 / 60` Backend + `42 / 42` Playwright), and `theme-persistence` + `ui-controls-and-agent` (`17 / 17`).
  - **Isolated Playwright Portal E2E (`.\enterprise.ps1 -Action e2e`):** `42 / 42` passed (`0` failed, `0` skipped, `0` flaky), including `24 / 24` Portrait & Landscape responsive checks (`375x812`, `390x844`, `812x375`, `844x390`, `768x1024`, `1024x768`, `1280x720`, `1440x900`), [admin-complete-modules.spec.ts](file:///d:/GitHub/rakshakar/SocionAI/tests/e2e/playwright/admin-complete-modules.spec.ts), [customer-workspaces-and-channels.spec.ts](file:///d:/GitHub/rakshakar/SocionAI/tests/e2e/playwright/customer-workspaces-and-channels.spec.ts), and [ui-controls-and-agent.spec.ts](file:///d:/GitHub/rakshakar/SocionAI/tests/e2e/playwright/ui-controls-and-agent.spec.ts).
  - **Documentation & Manual Step Report:** Added [SERVICE_AND_MODULE_FUNCTIONAL_GUIDE.md](file:///d:/GitHub/rakshakar/SocionAI/docs/product/SERVICE_AND_MODULE_FUNCTIONAL_GUIDE.md) (services, ports, seeded DEV logins/roles, all pages/modules) and [E2E_MANUAL_TEST_CASES_AND_REPORT.md](file:///d:/GitHub/rakshakar/SocionAI/docs/testing/E2E_MANUAL_TEST_CASES_AND_REPORT.md) (auto-generated via `scripts/testing/export_manual_test_report.py`).
  - **Mobile App E2E (`apps/mobile`):** [mobile-app.spec.ts](file:///d:/GitHub/rakshakar/SocionAI/tests/e2e/playwright/mobile-app.spec.ts) added for Expo Web (`MOBILE_URL` opt-in; unit tests pass via Vitest).
  - **Frontend Unit Suites & Type-Checks:** `@socion/ui` (`46 / 46`), `web-admin` (`35 / 35`), `web-customer` (`123 / 123`), `tsc --noEmit` (`@socion/ui`, `web-admin`, `web-customer`), `ruff check`, and `cspell` all passed (`DEV` / isolated loopback scope; `QA`/`PROD` remain gated).
  - **Automated URL Phishing & Threat Analysis SOAR (`2026-12-17`, ADR `0034`, Migration `20261217_0032`):**
    - Added `UrlThreatAnalysis` (`url_threat_analyses` with PostgreSQL RLS), `url_threat_service.py` (SSRF-hardened redirect tracing, DNS/IOC extraction, phishing/brand-impersonation heuristics, NixGuard AI + Native SocionAI hybrid summarization, HMAC-SHA256 webhook verification, and Slack/Email/SOC Incident routing), Celery task `run_url_threat_analysis_task` (`webhooks` queue), `/api/v1/platform/security/url-threats/*` endpoints, `UrlThreatAnalysisDTO`, and the **Automated URL Threat & NixGuard AI Analysis** panel in `AdminSecurityAuditPanel.tsx`.
    - Verified via `test_url_threat_soar.py` (`4 / 4`), `ruff check`, `web-admin` ESLint, `tsc --noEmit`, Vitest (`35 / 35`), and `cspell` (`0` issues).
  - **AI ASMR YouTube Shorts Pipeline (n8n #5110) (`2026-12-17`):**
    - Extended `viral_video_pipeline.py`, `FalAiAdapter.generate_audio_sfx`, `storage.put_object`, `automation/tasks.py` (`run_viral_video_pipeline_task`), and `automation/router.py` (`POST /api/v1/automations/presets/asmr-youtube-shorts`, `async_mode` on `POST /api/v1/automations/viral-videos/run`) with two-stage GPT-4 ASMR ideation & planning (`execute_text_with_failover`), Seedance 9:16 video generation, Fal AI Stable Audio / MMAudio v2 ASMR SFX, FFmpeg compose, SSRF-checked S3/MinIO staging for YouTube Shorts uploads, and completion/failure notifications.
    - Updated `ViralVideoPipelineModal.tsx` with the ASMR YouTube Shorts preset, auto-ideation, Fal audio model & YouTube privacy selectors, recurring schedule creation, and Recent Runs Ledger.
    - Verified via `test_asmr_viral_video_pipeline.py` (`5 / 5`), `ruff check`, `web-customer` `tsc --noEmit` & ESLint, and `cspell` (`0` issues).
  - **Multi-Portal Separation, 6 Mobile Apps, IAM/CAPTCHA/MFA, Engagement, Ecosystem & Docs Parity (Phases 1–8B, `2026-12-25`):**
    - **Separate Portals & 6 Mobile Targets:** Split into `apps/admin-portal` (`:3000`), `apps/customer-portal` (`:3001`), and `apps/partner-portal` (`:3002`), plus 6 Android/iOS Expo targets (`customer-android-app`, `customer-ios-app`, `partner-android-app`, `partner-ios-app`, `admin-android-app`, `admin-ios-app`) backed by `packages/mobile-core` and orchestrated via `scripts/build-mobile.ps1` + `.easignore`.
    - **IAM, CAPTCHA & Policy Pages (`20261217_0037`):** Added TOTP MFA (`MfaSecret`, recovery codes), `PasswordPolicyConfig`, `PasswordHistory`, `UserSession`, `UserExternalIdentity`, dynamic SVG + 16 kHz WAV CAPTCHA (`/api/v1/auth/captcha/*` with `navigator.webdriver` Playwright bypass), RBAC Role Simulator, and 10+ public legal/API-review pages (`/privacy`, `/terms`, `/refund-policy`, `/data-deletion` + Meta callback, `/acceptable-use`, `/cookies`, `/security`, `/pricing`, `/about`, `/contact`).
    - **Engagement & Partner Ops (`20261217_0038`, `engagement/`):** Added `SupportTicket`, `SupportTicketMessage`, `KnowledgeBaseArticle`, `CustomerHealthScore`, `CustomerLoyaltyLedger`, `BusinessDirectoryListing`, `PartnerVerificationDoc`, `PartnerPayoutLedger`, `StaffAvailabilityRule`, `IvrQueueConfig`, and `policy_guard.py`, with full interactive UI across all 3 portals (`EngagementOpsPanel.tsx`, `PartnerPortalShell.tsx`, `AdminEngagementOpsSection.tsx`) and `PersonaMobileSuites.tsx`.
    - **Ecosystem, Low-Code, Voice AI, Search & Sub-Models (`20261225_0039`, `ecosystem/`):** Added 27 tables (22 tenant-scoped with `FORCE ROW LEVEL SECURITY` + 5 global catalog/reference tables) covering Plugin Marketplace, Developer OAuth Apps & SDK specs, Visual Workflow Studio, consent-gated `VoiceAiInteraction`, Enterprise Global Search & Team Collaboration Chat, and CRM/Quotations/Invoices/Bookings/Callbacks/Tax/Refunds, wired into `EcosystemHubPanel.tsx` and `CustomerMobileApp`.
    - **Documentation Parity (Phase 8B):** Added `docs/functionality/01..09_*.md`, 6 domain guides in `docs/guides/`, and synced [SOCIONAI_GAP_NOTE.md](file:///d:/GitHub/rakshakar/SocionAI/docs/project-management/SOCIONAI_GAP_NOTE.md).


---

## 33. SocionAI Independent Brand, Dynamic CMS, Pluggable Service Registry, WebRTC Telephony & Unified Agentic AI (2026-12-26)

- **Independent Brand & Package Migration:** Renamed `@socion/*` -> `@socion/*` (`@socion/ui`, `@socion/ts-types`, `@socion/config`, `@socion/mobile-core`) across 192 files; replaced `SocionAI` / `SocionAI` branding, legacy PNGs, favicons (`icon.svg`), and Service Worker caches (`socionai-*-shell-v2`) with original `SocionAI` Synaptic Orbit identity (`#4F46E5` / `#0D9488` / `#0F172A`) and mounted `<BrandProvider>` in all 3 web portal `QueryProvider`s.
- **Centralised Admin Brand Studio, Dynamic CMS & Pluggable Service Registry (`apps/backend/app/modules/branding/`, `cms/`, Migration `20261225_0041`):**
  - Added `PlatformBrandConfig` (Draft/Preview/Publish/Rollback, sanitized custom CSS, navigation schema, IP licenses) and `TenantBrandOverride` (`FORCE ROW LEVEL SECURITY`, custom domains), `CmsPage`/`CmsPageVersion` (11 pages), and `PlatformServiceConfig` (`pluggable_service_registry` for Telephony, AI, Payments, Messaging).
  - Built `AdminBrandStudioPanel.tsx`, `AdminCmsPanel.tsx`, `AdminServiceRegistrySection.tsx`, `TenantWhiteLabelPanel.tsx`, and removed hardcoded `FALLBACK_PLANS` from `PublicMarketingLanding.tsx`.
- **Pluggable WebRTC Softphone, CRM, Analytics & Unified Agentic AI (`apps/backend/app/modules/telephony/`, `packages/ui`, `apps/customer-portal`, `packages/mobile-core`):**
  - Added `TelephonyAdapterPort` + `SandboxTelephonyAdapter`, masked `TelephonyCallLog` with AI sentiment, `AgentPresenceState`, `DIDRouteConfig` (Sticky Agent routing), `SoftphoneDrawer.tsx`, `TelephonyOpsPanel.tsx`, `CrmEnterpriseEnhancements.tsx` (20-stage chevron + GST quotes + CSV drawer), `AnalyticsCommandCenter.tsx` (7-tab dashboard + 11 reports), `DigitalAssetsLibrarySection.tsx`, `SocionMobileTelephonyCard.tsx`, and upgraded `AgentOrchestratorSection.tsx` (`Chat | Cowork | Code` + 12-skill pack + 4-step Retention Debugger).
- **Live Verification:** Rebuilt Docker DEV containers (`backend`, `worker`, `beat`, `migrate`, `web-customer`, `partner-portal`, `web-admin`), applied `20261225_0041`, verified `pytest` (`5/5`), `ruff` (`0` errors), `tsc --noEmit` (all 5 packages/portals), `cspell` (`0` issues), live HTTP (`:3000`, `:3001`, `:3002` `200 OK`, `LegacyBrandFound=False`), and live Brand Studio publish -> bootstrap -> rollback E2E (`:8000`).

---

## 34. End-to-End Portal Audit, Mobile Sync, Cookie-Auth & UI/UX Verification (2026-12-26)

- **Backend & Database Fixes:**
  - Added Alembic migration `20261226_0042_tiktok_is_deleted_columns.py` adding `is_deleted` to `tiktok_accounts`, `tiktok_business_mappings`, and `tiktok_videos` (resolving HTTP `500` on `GET /api/v1/publishing/destinations`).
  - Added non-401 `GET /api/v1/auth/session` endpoint (`apps/backend/app/modules/identity/router.py`, `schemas.py`).
- **UI/UX, Accessibility & Cookie-Auth Fixes:**
  - Fixed `SoftphoneDrawer.tsx` mobile FAB overlap (`bottom-20 right-4 md:bottom-5 md:right-5`), replaced emoji icons with inline SVGs, and removed `if (!accessToken)` blocks so cookie-authenticated telephony API calls work in the browser.
  - Fixed 8 customer & admin panels (`TenantWhiteLabelPanel`, `EngagementOpsPanel`, `LeadGenerationAgentModal`, `EcosystemHubPanel`, `EcosystemParitySuite`, `AdminEcosystemGovernancePanel`, `AdminEngagementOpsSection`, `AdminParityOversightSection`) whose React Query `enabled` guards checked `accessToken` (`null` in cookie mode) instead of `user`.
  - Upgraded `FilterControls.tsx` (`SearchableMultiSelect` & `SearchableSelect`) with inline SVG icons, removable selection chips, `disabled`/`loading`/`error` states, and `id`/`name` attributes.
  - Added `id`/`name`/`autoComplete="off"` to `Captcha.tsx`, added `ThemeToggle` to `PublicComplianceLayout.tsx`, built interactive inquiry form on `/contact`, refined `/status` pending probe badges, and fixed Partner Portal `:3001` `"Customer Portal"` link to `:3000`.
- **Mobile & Test Synchronization:**
  - Aligned `packages/mobile-core` (`MobileAuthScaffold.tsx`, `PersonaMobileSuites.tsx`) to `SocionAI` and wired `SocionMobileTelephonyCard` + `Campaigns & Approvals` into `CustomerMobileApp`.
  - Updated unit and Playwright E2E assertions (`theme.test.tsx`, `oauth_popup.test.tsx`, `campaigns_and_otp.test.tsx`, `admin_panels_comprehensive.test.tsx`, `fixtures.ts`, `portal-runtime.ts`, `ui-controls-and-agent.spec.ts`, `customer-workspaces-and-channels.spec.ts`, `admin-complete-modules.spec.ts`) to `SocionAI` / `#4F46E5`.

---

## 35. Complete Enterprise Application Audit, Hardening & QA (2026-12-26)

- **Audit Deliverables (`docs/audit/`):** Published [01-executive-summary.md](file:///d:/GitHub/rakshakar/SocionAI/docs/audit/01-executive-summary.md) through [11-outstanding-issues.md](file:///d:/GitHub/rakshakar/SocionAI/docs/audit/11-outstanding-issues.md) covering architecture, all 61 web routes + 6 SEO metadata endpoints, 6 mobile Expo projects, functional/UI/UX/security/performance audits, and the `ISS-01`–`ISS-11` master issue tracker.
- **P1/P2 Fixes Applied & Rebuilt in Docker:**
  - Guarded `StatusBadge` (`packages/ui/src/components/StatusBadge.tsx`) against `undefined`/`null` status crashes (`ISS-01`).
  - Added optimistic cache update + `refetchQueries` in `CustomerReportsAndSupportPanel.tsx` (`ISS-02`).
  - Added `/api/v1/auth/me` cookie hydration, `/api/v1/auth/logout`, relative `<Link>` footer routes, input `aria-label`s, `partner_portal.test.tsx` (`2/2`), and `partner-portal.spec.ts` (`1/1`) to `apps/partner-portal` (`ISS-03`, `ISS-04`, `ISS-11`).
  - Added Next.js App Router `robots.ts` and `sitemap.ts` across all 3 portals (`200 OK` on all 6 endpoints after container rebuild).
  - Cleaned ESLint unused vars (`AdminBrandStudioPanel.tsx`, `AdminCmsPanel.tsx`, `EngagementOpsPanel.tsx`), Ruff `I001` (`20261225_0041_*`), `cspell.json`, `cookie-portal-workflows.spec.ts` (`2/2`), and `theme-persistence.spec.ts` (`16/16`).
- **Verification:** `tsc --noEmit` (13/13), `eslint` (13/13), `ruff check` (0 errors), `cspell` (0 issues), Vitest (`214/214`), Pytest (`124/124` across unit, RLS/security/auth, health, billing, integration, and webhook suites), and live HTTP `200` across all 61 routes + 6 SEO endpoints. Native Android/iOS emulators remain blocked on Windows host (`mobile-app.spec.ts` skipped).

---

## WhatsApp Business Platform & Unified Inbox Parity (Pro Sender Benchmark — Phases 1–4)

- **Status:** Completed & deployed in local DEV (`2026-12-30`; Alembic head `20261230_0049`).
- **Scope (Meta Cloud API `v25.0` Compliant):**
  - **Phase 1 (Bulk Sender, Inbox Pinning, Quick Replies, Opt-Out Center & Official Groups Gate):** CSV/XLSX/Paste recipient parser (`bulk_helpers.py`) with per-recipient `{{var}}` mapping and formula-injection-safe CSV export; campaign pacing, warm-up, daily send cap, sender rotation, `RED`-quality auto-pause, Pause/Resume/Cancel, delivery funnel analytics, Unsubscribe/Blacklist manager, interactive template builder + preview, Inbox `is_pinned`/`pinned_at`, `/shortcut` Quick Replies CRUD, and `WHATSAPP_OFFICIAL_GROUPS_API_ENABLED` (default `false`; OBA invite-only max 8/group research in `docs/integrations/whatsapp/api-capabilities.md`).
  - **Phase 2 (24/7 RAG AI Agent, Live Auto-Translation, Drip Sequences & Lead Radar):** Per-phone KB binding (`DRAFT_ONLY`/`AUTONOMOUS`, confidence threshold, handoff keywords, test endpoint), persisted `auto_translate_enabled`/`customer_language`/`agent_language` on `inbox_conversations`, RLS-enforced `whatsapp_drip_sequences` & `whatsapp_drip_enrollments` (`tenant_isolation_policy` on `app.current_organization_id`), and Lead Radar cold-chat recovery.
  - **Phase 3 (Calling Overlay, Screen Share & Call Logs):** `WhatsAppCallingOverlay.tsx` wired to `/api/v1/telephony/calls` with WebRTC demo/screen-share room (`getDisplayMedia`) and consent-gated local `MediaRecorder` `.webm` recording.
  - **Phase 4 (9-Language i18n, `AA` Text Scaling & App Center):** Expanded `LocaleProvider.tsx` to 9 locales (`en`, `es`, `fr`, `de`, `pt`, `ru`, `ar` RTL, `hi`, `zh-CN`), added `TextScaleToggle.tsx` (`90%`–`125%`) in `AppShell.tsx`, and built `WhatsAppAppCenter.tsx` (4 KPIs, 13 quick-launch tiles, announcements, Request a Feature).
  - **Ops Fixes:** Fixed `Dockerfile.web-customer` `turbo prune` gap (`tests/unit/browser-session-contract.ts`) and bumped Celery worker healthcheck timeout in `docker-compose.yml` (`timeout: 20s`, `retries: 5`).
- **Verification:** `9/9` Phase 1+2 backend unit tests, `WA_ROUTES: 57`, `INBOX_ROUTES: 30`, `alembic_0049_chain`, live PostgreSQL RLS `t`/`t` across all 4 tables, `15/15` OpenAPI paths live, `tsc` + `eslint` + `cspell` clean (`0` issues), Next.js 16 production Docker build (`34/34` routes), all DEV services `Healthy`.

---

## Page-by-Page Ecosystem Discovery & `SHR-WEB-001` Shared Layout Chrome (2026-12-30)

- **Canonical Inventory & Spec Tracker:** Created [docs/Inventory.md](../Inventory.md) cataloging all 9 application targets (Customer, Partner, Admin × Web, Android, iOS), 43 backend routers (1,130 route decorators), RBAC snapshot, parity matrix, discovery gaps, review sequence, and live status tracker.
- **Approved `SHR-WEB-001` Changes:**
  - Aligned `packages/ui/theme.css` and `apps/backend/app/modules/branding/schemas.py` defaults from legacy indigo (`#4F46E5`/`#6366F1`) to teal (`#0F766E`/`#0D9488`/`#2DD4BF`); replaced legacy `#14100C` in `AppShell.tsx` and `#330033` in `UserMenu.tsx`.
  - Guarded `BrandContext.tsx` against non-white-labeled legacy indigo returned by older seeded DEV DB rows (`/api/v1/public/bootstrap`), and defaulted `support_email` via `NEXT_PUBLIC_SUPPORT_EMAIL ?? ""`.
  - Made `BrandLogo.tsx` SSR-safe with CSS `dark:` classes, reused `<BrandLogo />` in `NavigationFooter.tsx`, and removed static `© 2026` override in `SiteFooter.tsx`.
  - Added `AppShell` keyboard focus trap, unified `Arrow`/`Enter` navigation across nav + `entityResults` (`onSelectEntity`), `mobilePrimary` pinning, mobile `More` sheet `TextScaleToggle` & `LocaleSwitcher`, desktop sidebar collapse toggle, sticky desktop sidebar (`md:sticky`), and compact authenticated footer with `pr-20 md:pr-24` clearance for `SoftphoneDrawer`.
  - Added soft-blue rounded-square default `"blue"` tone in `IconTile.tsx`, extracted `SocionCoreProviders` (`PortalProviders.tsx`) across all 3 portals, and added `packages/ui/src/icons3d/LICENSE.md`.
- **Automated Tests & Live Verification:** Added unit tests in `app_shell.test.tsx`/`navigation_footer.test.tsx` and live Playwright suite `tests/e2e/playwright/shared-chrome.spec.ts`. Verified `@socion/ui` (`55/55` + `19/19` + `10/10` + `5/5`), portal suites (`7/7`, `2/2`, `3/3`), `@socion/mobile-core` (`8/8`) + `tsc=0` across all 6 mobile apps, `tsc`/`eslint`/`ruff`/`cspell` (`0` issues), backend `test_socionai_phase1_3.py` (`5/5`), rebuilt DEV Docker web portals (`web-customer`, `partner-portal`, `web-admin` `Healthy`), live Playwright `shared-chrome.spec.ts` (**`4/4 passed`**, `0 skipped`, `PW_SC=0`), and live browser inspection across `:3000`, `:3001`, `:3002`. Status: **`SHR-WEB-001` `LOCKED` (Web)**; **`SHR-MOB-001` Items 1–4 implemented (`9/9` mobile tests, `tsc=0` all 6 apps, `eslint=0`, `cspell=0`, zero legacy mobile hexes; Item 5 phased per page; native emulators blocked/pending on Windows)**.
- **Follow-ups Logged (not yet modified):** Page-level visual glitches on `CUS-WEB-001` (`RUN NOW`/`PAUSE AGENT` icon overlap) and `ADM-WEB-001` (`D..`/`Q..`/`P..` card title truncation, protruding badge), phased mobile feature parity (`SHR-MOB-001` Item 5), and `platform_ops/router.py` `/search` boundary refactor.

- **Platform Header/Footer Follow-up (2026-12-30):** Implemented shared responsive web header/footer, portal-specific branding/navigation and footer settings, the sample-only interactive Customer mobile preview, truthful pricing catalog states, and portal-separated newsletter subscribe/unsubscribe flows with Admin subscriber listing. Admin Brand Studio now stores/publishes per-portal footer content; configured link icon keys render as safe shared SVGs. Migrated the three portal request guards from deprecated `middleware.ts` to the current Next.js `proxy.ts` convention without changing their public/authenticated route rules.
- **Verification:** Shared UI type-check/lint and footer tests (`5/5`); Customer, Partner, and Admin portal type-check/lint; mobile-core type-check/lint/tests (`10/10`); newsletter lifecycle pytest (`7/7`) and Ruff; `cspell` clean; `git diff --check` clean. Shared-chrome Playwright (`8/8`) passed in Chromium against current-worktree portals with mocked API responses, including phone/tablet/desktop overflow, public navigation/icons, login/logout controls, pricing loading/empty/error/billing states, sample-only keyboard-operable preview tabs, Admin footer save/publish loading indicators, public footer propagation with Customer/Partner/Admin scope separation, scoped Admin subscriber listing, and explicit-click unsubscribe with portal scope.
- **Unverified / unchanged:** `GET /api/v1/plans` returned an empty DEV catalog; its stored-row/configuration cause remains unknown. Per owner direction, no plans were seeded or published and no prices/trial terms were invented. The newsletter migration was not applied, and real email delivery, live subscriptions, persistent Admin writes, or production services/data were not exercised. E2E API traffic was fixture-backed and did not validate live backend integration. No account credentials were used.

- **Platform Header/Footer Completion, Visual Admin Manager, Docker Deploy & Branch Consolidation (2026-12-31):**
  - Merged `rakshakar-platform-header-footer` (`5bef2c3`) into `main` (`bd766f2`) and consolidated all local work onto `main`.
  - **Backend:** Added `validate_navigation_schema()` in `apps/backend/app/modules/branding/schemas.py` (safe URLs, portal scopes `customer`/`partner`/`admin`, contact/social/group/legal bounds); upgraded `apps/backend/app/modules/cms/newsletter_{schemas,service,router}.py` with paginated/searchable/filterable subscriber listing (`app/common/pagination.py`), admin unsubscribe (`POST /platform/newsletter/subscribers/unsubscribe`), admin delete (`DELETE /platform/newsletter/subscribers`), CSV formula-safe export (`GET /platform/newsletter/subscribers/export`), and neutral accepted messaging for duplicate subscriptions.
  - **Shared UI & Portals:** Deduplicated social SVG icons into `SocialPlatformIcon` (`PublicNavigationIcon.tsx`) with `SOCIAL_ICON_KEYS`/`FOOTER_ICON_KEYS`; extracted `resolvePortalFooterConfig()` and `subscribeToPortalNewsletter()` (`resolveApiBaseUrl()`) in `PublicComplianceLayout.tsx`; added client-side email validation, `legalLinks`, and `data-testid` attributes in `NavigationFooter.tsx`; added `secondaryAction`, `LoginIcon`, and `LogoutIcon` in `PublicHeader.tsx` / `SiteHeader.tsx`; created `<PortalFooter />` and wired it into `AppShell` (preserving `app-shell-footer` & `pr-20 md:pr-24` clearance) across authenticated Customer, Partner, and Admin portals; upgraded `PartnerPortalShell.tsx` Sign Out to `UserMenu` with circular loading spinner; added `ActivityIndicator` Sign Out loading state and theme icons to `MobileAuthScaffold.tsx`.
  - **Admin Visual UIs:** Added `AdminFooterEditor.tsx` inside `AdminBrandStudioPanel.tsx` (portal tabs, visual CRUD for social links Add/Edit/Delete/Enable/Disable/Move Up-Down with icon preview, sections/links, legal links, contact details, newsletter settings, and synced Advanced JSON toggle). Upgraded `AdminCmsPanel.tsx` Newsletter Subscribers panel with scope/status filters, search, pagination, CSV export, and per-row Unsubscribe/Remove actions with loading spinners.
  - **Verification:** `tsc --noEmit` = `0` (`@socion/ui`, `customer-portal`, `partner-portal`, `admin-portal`, `mobile-core`), `eslint` = `0`, `cspell` = `0`, `ruff` = `0`, backend `pytest tests/test_newsletter_lifecycle.py` = `11/11`, Vitest = `302/302` (`59` UI + `181` Customer + `2` Partner + `39` Admin + `10` mobile-core + `11` backend), Playwright `shared-chrome.spec.ts` = `11/11` passed in Chromium against live Docker portals (`:3000`, `:3001`, `:3002`), full 11-service `docker compose up -d --build --wait` stack `Healthy` (migrations applied), and live API smoke test (subscribe → Mailpit `1` email with 43-char fragment token → duplicate subscribe `200` with `0` extra email → unsubscribe `true` → replay `false`, smoke row & inbox cleaned up).

---

## `CUS-WEB-033` / `CUS-AND-001` / `CUS-IOS-001` — Customer Auth Gate Hardening & Parity (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)).
- **Security & Parity Changes (Items 1–4 + Option A):**
  - Added `CAPTCHA_ENFORCED` / `captcha_enforced` property (`apps/backend/app/core/config.py`, defaulting `True` in `qa`/`staging`/`production`), `require_verified_captcha_token` (`iam_security_service.py`), `PasswordResetRequestDTO.captcha_token` (`schemas.py`), and enforcement across `/auth/register`, `/auth/login`, and `/auth/password-reset/request`.
  - Forwarded `captcha_token` on password reset in Web `AuthGate.tsx` & Mobile `authHelpers.ts`/`CustomerAuthScreen.tsx`; added full CAPTCHA controls across `login`/`register`/`reset` on mobile (audio link, Refresh, Verify).
  - Added accessible Show/Hide password toggles on Web `AuthGate.tsx` & Mobile `CustomerAuthScreen.tsx`; added compact legal footer links (`Privacy`, `Terms`, `Security`, `Data Deletion`, `Status`) to `CustomerAuthGate.tsx` and `Data Deletion` + `Status` to mobile; removed hardcoded `support@socionai.com`.
  - Enforced strict Three-Experience Separation (Option A): removed `AGENCY` org-type option from Customer Web & Mobile signup and added `"Partner with us"` link redirecting to Partner Portal; updated `tests/e2e/playwright/fixtures.ts` safely.
- **Verification:** Backend `test_identity_captcha.py` (`2/2`, `ruff=0`), `@socion/ui` (`6/6`, `tsc=0`, `eslint=0`), `@socion/mobile-core` (`10/10`, `tsc=0`, `eslint=0`), all 9 app targets `tsc=0`, `customer-portal` regression suites (`21/21`), `cspell=0`.

---

## `CUS-WEB-001` / `CUS-AND-002` / `CUS-IOS-002` — Customer Dashboard & Global Button Icon Fix (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)).
- **Changes:**
  - Fixed global `<Button>` & `<IconButton>` icon overflow (`packages/ui/src/components/Button.tsx`: added `inline-flex items-center justify-center [&_svg]:h-full [&_svg]:w-full`) and sized `<Play />`, `<Pause />`, `<RotateCcw />` explicitly in `AgentOrchestratorSection.tsx` (resolves live-caught `RUN NOW`/`PAUSE AGENT` text overlap).
  - Added `canControl={!isViewer}` RBAC gating on `AgentOrchestratorSection` (`Mode`, `Run now`, `Pause agent`).
  - Added soft-blue rounded-square `IconTile size="sm"` icons to the 4 Web Dashboard KPI cards (`CustomerDashboardPanel.tsx`).
  - Wired consolidated `GET /api/v1/platform/dashboard/customer` into Mobile `CustomerDashboardScreen.tsx`, adding Unified Inbox KPI, top 3 Upcoming Scheduled Posts, and top 3 Priority Inbox Alerts (keeping Marketing Score & Setup Readiness).
- **Verification:** `@socion/ui` (`57/57`, `tsc=0`, `eslint=0`), `@socion/mobile-core` (`10/10`, `tsc=0`, `eslint=0`), `customer-portal` `dashboards_and_hub` + `agent_orchestrator` (`7/7`), `cspell=0`. Rebuilt DEV Docker (`backend`, `web-customer`, `partner-portal`, `web-admin` `Healthy`), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_SC=0`)**, live browser verified Customer Auth Gate (`Show`/`Hide` password, legal footer, `"Partner with us"`, no `"Marketing Agency"` dropdown, zero console errors) & Partner entry; logged newly discovered `ADM-WEB-024` `max-w-xl` header/footer collision bug in [docs/Inventory.md](../Inventory.md).

---

## `CUS-WEB-002` Connected Accounts Hub + Mobile `channels` 404 Fix + `ADM-WEB-024` Fix (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)).
- **Changes:**
  - Fixed critical mobile OAuth `404` bug (`CustomerGrowthOpsScreen.tsx`: `/api/v1/integrations/providers/${providerKey}/authorize`), added summary KPI strip, Category filter chips, Health Check, Disconnect confirmation (`Alert.alert`), and `OWNER`/`ADMIN` role gating.
  - Fixed TikTok dead `"Open Tool"` loop (`ConnectedAccountsHubPanel.tsx`: `PROVIDERS_WITH_WORKSPACE` + `"Managed via Publishing"` badge), gated Web `Health` probe by `canManageIntegrations`, added soft-blue KPI `IconTile size="sm"` icons, and added dedicated `/integrations` route + `session-destination.ts` allowlist entry.
  - Fixed `ADM-WEB-024` header/footer overlap bug (`AuthGate.tsx`: added full-width `pageHeaderSlot` / `pageFooterSlot` + crisp Light-mode inactive tab contrast; updated `AdminAuthGate.tsx`).
- **Verification:** `@socion/ui` (`6/6`, `tsc=0`, `eslint=0`), `@socion/mobile-core` (`10/10`, `tsc=0`, `eslint=0`), `customer-portal` (`13/13`, `tsc=0`, `eslint=0`), `admin-portal` (`3/3`, `tsc=0`, `eslint=0`), `cspell=0`. Live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_SC=0`, 16.1s)**; `http://127.0.0.1:3000/integrations` returned **`307`** and settled at `http://localhost:3000/?auth=required&next=%2Fintegrations` (final screenshot inspected); live browser verified `ADM-WEB-024` on `http://localhost:3002/` (`1280×800`, full-width header/footer, zero overlap, crisp Light-mode `BOOTSTRAP ADMIN` tab contrast, Dark mode toggle, zero console errors). Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-006` AI Creative Studio + Mobile `ai_studio` (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker/Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `ADM-WEB-024` header/footer fix marked **`ACCEPTED`**.
- **Changes:**
  - Replaced legacy `bg-[#330033]` raw `"Submit for Approval"` button (`AiCreativeStudioPanel.tsx:1590`) with shared `@socion/ui` `<Button variant="primary" size="sm" loading={busy} disabled={busy}>`.
  - Fixed critical pre-existing mobile HTTP `422` contract bug in `CustomerStudioPublishingScreen.tsx`: `/api/v1/ai/generate/copy` previously sent `{ prompt, provider, content_type: "social_post" }` (rejected by `extra="forbid"`) and read `res.content`; now loads `/api/v1/businesses`, sends `{ business_id, topic, provider_key, content_type: "SOCIAL_POST", category: "SOCIAL_POST", platform, save_to_library: true }` with `Idempotency-Key`, and reads `res.items[0].{id, body_text}`.
  - Added Mobile `Copy Draft` / `Image Prompt` mode toggle (`/api/v1/ai/generate/image-prompt`), `Submit for Approval` button (`/api/v1/approvals/instances/submit`), `VIEWER` role gating + info banner across mutating studio/composer actions, and replaced hardcoded `"2026-12-28T10:00:00Z"` placeholder with `"YYYY-MM-DDTHH:mm:ssZ (UTC)"`.
  - Option A approved: deferred splitting 2,231-line `AiCreativeStudioPanel.tsx` to a dedicated refactor milestone.
- **Verification:** `packages/mobile-core` `10/10` (`tsc=0`), `customer-portal` `ai_studio.test.tsx` `2/2` (`tsc=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_web_customer` (`Healthy`, `DOCKER_EXIT=0`, 36 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 10.4s)**, and HTTP `http://127.0.0.1:3000/creative-studio` → **`307`**. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-013` Content Calendar / Publishing + Mobile `compose`/`calendar` (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-006` marked **`ACCEPTED`**.
- **Changes:**
  - Fixed critical mobile `404` bug (`CustomerStudioPublishingScreen.tsx`): replaced non-existent `GET/POST /api/v1/publishing/posts` with `GET /api/v1/publishing/calendar?view_mode=month&timezone=UTC` and `POST /api/v1/publishing/schedules`, loaded destinations from `GET /api/v1/publishing/destinations`, fixed `media/presign` DTO + added `POST /api/v1/publishing/media/{id}/complete`, and added `Pause`/`Resume`/`Cancel` queue actions gated by `!isViewer` (updated mock sample paths in `mobileCore.test.ts`).
  - Gated Web `+ Compose / Schedule Post` in `ContentCalendarPanel.tsx` when `isViewer` is true.
  - Replaced legacy `#B81C00`, `#330033`, `#520052`, and warm-brown surface/border hex tokens with semantic teal/slate tokens across `ContentCalendarPanel.tsx`, `PublishingComposerModal.tsx`, `PublishingEventDrawer.tsx`, and `PublishingNotificationsBar.tsx`.
- **Verification:** `packages/mobile-core` `10/10` (`tsc=0`), `customer-portal` `6/6` (`publishing_calendar`, `youtube_calendar`, `pinterest`, `tsc=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_web_customer` (`Healthy`, `DOCKER_EXIT=0`, 36 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 11.3s)**, and HTTP `http://127.0.0.1:3000/publishing` → **`307`**. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-014` Content Approvals + Mobile `approvals` (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker/Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-013` marked **`ACCEPTED`**.
- **Changes:**
  - Gated Mobile `Growth -> Approvals` (`CustomerGrowthOpsScreen.tsx`) when `isViewer` is true (read-only banner + disabled/hidden decisions & reviewer comment input).
  - Added verified category filter chips (`pending_my_approval`, `revision_requests`, `completed`, `rejected`), `REQUEST_REVISION` (`Revise`) action button, and `target_platforms` display on Mobile `approvals`.
  - Replaced all legacy warm-brown/plum/red hex tokens (`HEX_EXIT=1`) across `ApprovalsPanel.tsx`, `ContentReviewDrawer.tsx`, `PublishingQueueView.tsx`, and `PublishingHistoryView.tsx`.
- **Verification:** `packages/mobile-core` `10/10` (`tsc=0`), `customer-portal` `6/6` (`approvals`, `publishing_and_approvals_full`, `publishing_calendar`, `tsc=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_web_customer` (`Healthy`, `DOCKER_EXIT=0`, 36 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 11.5s)**, and HTTP `http://127.0.0.1:3000/approvals` → **`307`**. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-015` Unified Inbox + Mobile `inbox`/`reviews` (2026-12-30)

- **Status:** Implemented & mobile unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-014` marked **`ACCEPTED`**.
- **Changes:**
  - Fixed critical policy/contract bugs in `CustomerInboxCrmScreen.tsx`: replaced `{ message }` and `{ reply_text, require_manual_approval }` with `InboxReplyRequestDTO` fields **`{ body_text }`** and **`{ body_text, require_approval }`** (restoring mandatory `<3`-star manual approval routing on mobile!).
  - Fixed `InboxConversationListResponseDTO` unwrapping (`.items` instead of `Array.isArray`, which previously kept mobile Inbox & Reviews permanently empty!) and mapped exact summary fields (`primary_contact.display_name`, `subject_title`, `platform`, `last_message_preview`, `star_rating`, `requires_reply_approval`).
  - Added `?interaction_type=REVIEW` filter on Reviews fetch and `isViewer` read-only banner + disabled/hidden reply, review reply, and CRM lead controls.
  - Web `inbox/` already contained zero legacy hexes (no Web Docker rebuild required).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-008` Campaigns + Mobile `campaigns` (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker/Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-015` marked **`ACCEPTED`**.
- **Changes:**
  - Fixed Mobile `CampaignSummaryDTO` mapping (`CustomerGrowthOpsScreen.tsx`): replaced non-existent `budget_cents` with `planned_budget_cents`, `actual_spend_cents`, `currency`, and `objective`.
  - Added `!isViewer` quick lifecycle actions (`Pause` / `Resume` via `POST /api/v1/campaigns/{id}/transition`, `Submit Approval` via `POST /api/v1/campaigns/{id}/submit-approval`).
  - Gated Web `+ Create Campaign` in `CampaignsWorkspacePanel.tsx` when `isViewer` is true.
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `customer-portal` `5/5` (`campaigns_and_otp`, `campaigns_wizard_and_detail`, `CP_TSC=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_web_customer` (`Healthy`, `DOCKER_EXIT=0`, 36 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 13.7s)**, and HTTP `http://127.0.0.1:3000/campaigns` → **`307`**. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-009` CRM & Leads + Mobile `crm` (2026-12-30)

- **Status:** Implemented & mobile unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-008` marked **`ACCEPTED`**.
- **Changes:**
  - Fixed Mobile `CrmLeadCreateDTO` / `CrmLeadDTO` mismatch (`CustomerInboxCrmScreen.tsx`): replaced `source` with `source_key: "MOBILE_APP"` and `l.source_key`.
  - Added `lead_score` / `ai_score` badge and `LOST` pipeline stage option (already `!isViewer`-gated).
  - Web `crm/` already contained zero legacy hexes (no Web Docker rebuild required).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-012` Marketing Automation (Gated + Read-Only Mobile Card) (2026-12-30)

- **Status:** **`DOCUMENTED (GATED)`** in [docs/Inventory.md](../Inventory.md). `CUS-WEB-009` marked **`ACCEPTED`**.
- **Changes:**
  - **Option A:** Kept Web Marketing Automation untouched behind the Prompt 33 critical-finding audit gate.
  - **Option B:** Added a strictly read-only `GET /api/v1/automations/agent/state` status card to Mobile `CustomerDashboardScreen.tsx` (zero `mode`/`control` mutation calls; explicit Prompt 33 gate note displayed).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-025` SEO & SMO + Mobile SEO Snapshot (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker/Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)).
- **Changes:**
  - Added read-only **SEO Snapshot (Last 30 Days)** card to Mobile `Growth -> Analytics` (`CustomerGrowthOpsScreen.tsx`) consuming `GET /api/v1/seo/dashboard?preset=last_30d` (`avg_site_health_score`, `websites_monitored`, `critical_issues`, `keywords_tracked`).
  - Updated generic `PulseCard` `hint.formula` in `SeoWorkspacePanel.tsx:215` to explain Heuristic Site Health scoring & disclaimers.
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `customer-portal` `seo_workspace.test.tsx` `1/1` (`CP_TEST=0`, `CP_TSC=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_web_customer` (`Healthy`, `DOCKER_EXIT=0`, 36 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 13.2s)**, and HTTP `http://127.0.0.1:3000/seo` → **`307`**. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-023` Analytics & BI + Mobile AI Insights (2026-12-30)

- **Status:** Implemented & mobile unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-025` marked **`ACCEPTED`**.
- **Changes:**
  - Added read-only **Recent AI Insights** list (`GET /api/v1/analytics/insights?limit=3`) to Mobile `Growth -> Analytics` (`CustomerGrowthOpsScreen.tsx`) mapping exact `AiInsightDTO` fields (`provider_key`, `ai_provider_key`, `period_start`, `period_end`, `summary_text`).
  - Option A approved: deferred splitting 70.8 KB `AnalyticsWorkspacePanel.tsx` to a dedicated refactor milestone.
  - Web `analytics/` already contained zero legacy hexes (no Web Docker rebuild required).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-028` Subscription & Billing + Mobile DTO Mismatch #7 (2026-12-30)

- **Status:** Implemented & mobile unit/type/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-023` marked **`ACCEPTED`**.
- **Changes:**
  - Fixed Mobile `AiUsageSummaryResponseDTO` mapping (`CustomerAccountScreen.tsx`): replaced non-existent `tokens_used`/`tokens_limit`/`estimated_cost_usd` with `total_tokens`, `total_requests`, `image_count`, `video_seconds`, `verified_cost_usd`.
  - Added read-only **Current Subscription** card (`GET /api/v1/billing/subscriptions/current` displaying `plan_name`/`plan_code`, `status`, `billing_cycle`, `currency`, `unit_price`).
  - Web `BillingUsagePanel.tsx` already contained zero legacy hexes (no Web Docker rebuild required).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `CUS-WEB-003` Setup & Settings / Security & MFA — **Wave 2 Complete** (2026-12-30)

- **Status:** Implemented (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-028` marked **`ACCEPTED`**. All 13 Wave 2 P0 Customer workflows are now reviewed and implemented!
- **Changes:**
  - Updated shared `packages/mobile-core/src/components/MobileSecurityPanel.tsx` (all 6 mobile apps: Customer, Partner, Admin × Android/iOS) with per-session **`Revoke`** (`DELETE /api/v1/auth/sessions/{id}`) and `Alert.alert`-confirmed **`Disable MFA`** (`POST /api/v1/auth/mfa/disable`), matching Web `AccountSecuritySettingsSection.tsx`.
  - Web `SetupSettingsHubPanel.tsx` and `AccountSecuritySettingsSection.tsx` already contained zero legacy hexes (no Web Docker rebuild required).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), **all 6 native apps `tsc=0` (`APP_FAIL=0`)**, `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `W3-CUS-001` Wave 3 Customer Hygiene — Zero Legacy Hexes in Customer & Partner (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker/Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `CUS-WEB-003` marked **`ACCEPTED`** (completing **Wave 2: 13/13**).
- **Changes:**
  - Added `["/whatsapp", "whatsapp"]` to `workspaceRoutes` in `apps/customer-portal/src/utils/session-destination.ts` + regression test in `session_destination.test.ts`.
  - Cleaned all 48 remaining legacy-hex lines across the final 6 files (`BusinessesPanel.tsx`, `ContentCalendarPanel.tsx`, `approvals/{DelegationsView,WorkflowBuilderView}.tsx`, `publishing/{PublishingComposerModal,PublishingEventDrawer}.tsx`). Repo-wide scan: **Customer = `0`**, **Partner = `0`**, **Admin = 2 files** (`AdminOrganizationsPanel.tsx`, `AdminSupportDrConfigPanel.tsx`).
  - Kept orphan `AgencyDashboardPanel.tsx` dormant per Option A non-destructive default.
- **Verification:** `customer-portal` **`14/14`** (`session_destination` `8/8`, `publishing_and_approvals_full` `2/2`, `approvals` `2/2`, `publishing_calendar` `2/2`, `CP_TSC=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_web_customer` (`Healthy`, `DOCKER_EXIT=0`, 36 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 13.1s)**, and HTTP `http://127.0.0.1:3000/whatsapp` → **`307`**.

---

## `PAR-WEB-007` Partner Auth Gate — Wave 4 Entry (2026-12-30)

- **Status:** Implemented & unit/type/lint/cspell/Docker/Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `W3-CUS-001` marked **`ACCEPTED`**.
- **Changes:**
  - Added full-width shared `<NavigationFooter />` via `pageFooterSlot` to `apps/partner-portal/src/components/PartnerAuthGate.tsx` (`Platform`, `Trust & Security`, `Legal` groups).
  - Verified all 4 Partner mobile endpoints in `PersonaMobileSuites.tsx` exist in `apps/backend/app/modules/engagement/router.py`.
- **Verification:** `apps/partner-portal` `2/2` (`PP_TEST=0`, `PP_TSC=0`), `eslint=0`, `cspell=0`. Rebuilt `socionai_dev_partner_portal` (`Healthy`, `DOCKER_EXIT=0`, 23 routes), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 17.1s)**. Native mobile emulators were not executed on Windows.

---

## `ADM-WEB-001` Platform Overview + Zero Legacy Hexes Across All 3 Portals + `PulseCard` Fix (2026-12-30)

- **Status:** Implemented & full `@socion/ui` + `admin-portal` suites + 3-portal Docker rebuild + live Playwright verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `PAR-WEB-007` marked **`ACCEPTED`**.
- **Changes:**
  - Widened `System Health Probes` grid in `AdminOverviewPanel.tsx:158` (`lg:grid-cols-5` → `sm:grid-cols-2 lg:grid-cols-3`).
  - Cleaned the final 2 legacy-hex lines in `apps/admin-portal/src/` (`AdminOrganizationsPanel.tsx:246`, `AdminSupportDrConfigPanel.tsx:465`). **All 3 web portals & `packages/mobile-core` now have `0` legacy hex tokens!** *(3 shared `@socion/ui` files remain: `ConfirmDialog.tsx`, `EnvironmentBanner.tsx:67`, `StatusBadge.tsx:64`.)*
  - Tucked `PulseCard.tsx:67` corner square inside the card border (`top-3 right-3 h-2.5 w-2.5 rounded-[3px]`).
- **Verification:** `@socion/ui` **`57/57` (`UI_TSC=0`)**, `apps/admin-portal` **`36/36` (`AD_TSC=0`)**, `eslint=0`, `cspell=0`. Rebuilt all 3 DEV web portals (`web-customer`, `partner-portal`, `web-admin` all **`Healthy`**, `DOCKER_EXIT=0`), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 18.1s)**. Native mobile emulators were not executed on Windows.

---

## `SHR-UI-001` Final Shared `@socion/ui` Legacy-Hex Cleanup — Monorepo Absolute Zero (2026-12-30)

- **Status:** Implemented & `@socion/ui` verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `ADM-WEB-001` marked **`ACCEPTED`**.
- **Changes:**
  - `packages/ui/src/components/ConfirmDialog.tsx`: replaced warm-brown dialog tokens with semantic slate and destructive confirm dot/button with crimson `#DC2626` / `#B91C1C`.
  - `packages/ui/src/components/EnvironmentBanner.tsx`: `info` tone `#330033` → deep teal `#134E4A`.
  - `packages/ui/src/components/StatusBadge.tsx`: `POSITIVE` statuses `#330033`/`#721562` → teal `#0F766E`/`#0D9488`; `DANGER` statuses `#0F766E` → crimson `#94122C`.
  - **Result:** Absolute **`0`** legacy hex styling tokens across `customer-portal`, `partner-portal`, `admin-portal`, `packages/mobile-core`, and `packages/ui/src/components/`!
- **Verification:** `@socion/ui` **`57/57` (`UI_TSC=0`)**, `eslint=0`, `cspell=0`. Rebuilt all 3 DEV web portals (`web-customer`, `partner-portal`, `web-admin` all **`Healthy`**, `DOCKER_EXIT=0`), live Playwright `shared-chrome.spec.ts` **`4/4 passed` (`PW_EXIT=0`, 12.7s)**. Native mobile emulators were not executed on Windows.

---

## `PAR-WEB-001..006` Partner Workspace & Mobile Parity (2026-12-30)

- **Status:** Implemented & mobile unit/6-app `tsc`/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `SHR-UI-001` marked **`ACCEPTED`** (previous commit `74fa121`).
- **Changes (`packages/mobile-core/src/screens/PersonaMobileSuites.tsx`):**
  - Fixed Partner Mobile KYC DTO mismatch #8 (`status` → `verification_status` badge + optional `reviewer_notes`).
  - Added `Sun`–`Sat` (`0`–`6`) weekday selector to `PartnerAvailabilityPanel` + human-readable day labels.
  - Replaced raw Payouts `<MobileEndpointCard>` with typed `PartnerPayoutsPanel` (`period_label`, `currency` + `amount_usd`, `payout_status` badge).
- **Verification:** `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), **all 6 native apps `tsc=0` (`APP_FAIL=0`)**, `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `ADM-WEB-021` Admin Organizations / Tenants — Critical Mobile `404` Bug #9 (2026-12-30)

- **Status:** Implemented & mobile unit/6-app `tsc`/lint/cspell verified (**`Ready for Review`** in [docs/Inventory.md](../Inventory.md)). `PAR-WEB-001..006` marked **`ACCEPTED`** (committed `519c3fc`).
- **Changes (`packages/mobile-core/src/screens/PersonaMobileSuites.tsx`):**
  - Replaced raw `<MobileEndpointCard>` calling non-existent `/api/v1/platform/organizations` (`404`) with typed `AdminTenantsPanel` calling `GET /api/v1/admin/organizations` (`name`, `org_type`, `status` badge) and `Alert.alert`-confirmed `Suspend` / `Reinstate` (`POST /api/v1/organizations/{id}/{suspend|reinstate}`).
- **Verification:** Zero remaining `platform/organizations` references across `apps/` & `packages/`. `packages/mobile-core` `10/10` (`MC_TEST=0`, `MC_TSC=0`), **all 6 native apps `tsc=0` (`APP_FAIL=0`)**, `eslint=0`, `cspell=0`. Native mobile emulators were not executed on Windows.

---

## `platform_ops/router.py` `/search` Modular Monolith Boundary Refactor (2026-12-30)

- **Status:** Implemented & unit/ruff/cspell verified (**Ready for Review**). Resolved deferred finding #9 in [docs/Inventory.md](../Inventory.md).
- **Changes:**
  - Added public tenant-scoped search helpers: `business/services.py` (`search_businesses_summary`), `campaigns/service.py` (`search_campaigns_summary`), and `crm/service.py` (`search_leads_summary`).
  - Refactored `global_tenant_search_endpoint` in `apps/backend/app/modules/platform_ops/router.py` to remove direct foreign SQLAlchemy model imports and inline queries (zero contract change).
  - Added `apps/backend/tests/unit/test_platform_global_search.py`.
- **Verification:** `pytest` **1/1 passed** (`PY_EXIT=0`), `ruff check=0`, `ruff format` clean, `cspell=0` (`0` issues in 5 files). DEV `socionai_dev_backend` rebuilt **`Healthy`** (`DOCKER_EXIT=0`).

## Global search authorization hardening

- **Status** — Implemented, ready for review. Isolated DEV portal workflows passed.
- **Changes** — Global search passes the authenticated tenant context to domain services, filters business and branch access, omits lead email from summaries, and validates literal search input.
- **Verification** — Search unit tests cover permission and scope filters. The isolated DEV browser test also verifies organization denial, visible assigned businesses and exclusion of unassigned and external businesses.
- **Evidence** — [DEV search and portal verification](../../reports/test-reports/backend-services-5216741bfafa40ce8d30ffdfdf63acc4/results.json) passed the complete 43-case browser suite and 60 backend end-to-end tests. Release approval remains separate.
- **Follow-up** — Creative Studio reads now support cancellation on sign-out. Browser checks recognize cancellation of those specific reads, with regression coverage. The isolated gateway starts without a host-file mount for Docker Desktop compatibility.

## Platform role and bootstrap hardening

- Platform access requires a recognized explicit role. Only Super Admins can
  assign roles, and self changes are rejected.
- Initial bootstrap requires an operator-provided token and uses a transaction
  lock. Migration 0050 preserves the previous effective role for legacy
  administrator records with null roles. Review these accounts before promotion.
- The isolated DEV verifier uses a generated bootstrap token, disables rate
  limiting only in its private test stack, and validates its sandbox configuration.
  Public plan and unpaid renewal tests now reflect the existing billing rules.
- Verification passed 1,058 backend tests and 60 real-service DEV E2E tests.
  Portal browser verification passed 42 of 42 tests in isolated DEV. See
  [ADR 0036](../adr/0036-platform-role-and-bootstrap-hardening.md).

### Portal build verification

The default DEV build profile explicitly records known optional portal settings
as unset. Verification still rejects unexpected values unless an expected
profile supplies them. Browser verification uses source-bound portal build
evidence and disposable DEV services.

Browser workflow helpers now complete the displayed CAPTCHA through its real
verification control. The report hashes evidence using the .NET cryptography
API, including on Windows PowerShell installations that cannot load the utility
module automatically. The responsive matrix and workflow results are recorded in the
source-bound DEV verification report.

The [DEV verification run](../../reports/test-reports/backend-services-30979382c6634d6eb30ef4ff2a9c7c50/results.json) passed 60 backend end-to-end tests and 42 portal tests. Fresh DEV images were built for the backend and all three portals. Each portal returned HTTP 200 in an isolated container. Existing services and volumes were preserved.

---

## `ADM-WEB-002..005`, `007–010`, `014–016`, `018`, `023` — Remaining 14 Admin Panels Audit & Tests (2026-12-30)

- **Status:** **`ACCEPTED`** in [docs/Inventory.md](../Inventory.md) (**100% of Admin Portal tabs now audited, tested, and accepted**).
- **Changes:**
  - Verified all `/api/v1/...` routes across the remaining 14 Admin panels against FastAPI routers (`0` missing endpoints) and confirmed `0` legacy hex tokens / leftover Plum or Indigo labels.
  - Added `apps/admin-portal/src/__tests__/admin_brand_cms_blog.test.tsx` covering `AdminBrandStudioPanel` (draft hydration & save), `AdminCmsPanel` (page list & publish), and `AdminBlogEditor` (`SUPER_ADMIN` guard + load/confirm/publish).
  - Cleaned 2 stale tracker cells in `docs/Inventory.md` (`CUS-WEB-033`, `CUS-WEB-001`).
- **Verification:** `admin_brand_cms_blog.test.tsx` **`3/3 passed`** (`0` `act(...)` warnings; combined `admin-portal` suite **`39/39`** across 13 files), `tsc --noEmit` **`0`**, `eslint=0`, `cspell=0`. Zero app source files modified.

---

## `W3-CUS-002` — Customer Channel Workspaces (9 Channels Audit & Centralized `VIEWER` Notice) (2026-12-30)

- **Status:** **`ACCEPTED`** in [docs/Inventory.md](../Inventory.md).
- **Changes:**
  - Verified all 9/9 channel panels match their registered FastAPI router prefixes verbatim, contain `0` legacy hex tokens, and have unit test coverage.
  - Added `CHANNEL_WORKSPACE_TABS` and one centralized `role="status"` `data-testid="channel-viewer-notice"` banner for `VIEWER` users inside `apps/customer-portal/src/components/CustomerPortalShell.tsx` (zero duplication across 9 large panels).
- **Verification:** `customer-portal` **7/7 test files (`14/14` tests)**, `tsc --noEmit` **`0`**, `eslint=0`, `cspell=0`.

---

## `W3-CUS-003` — Customer Public, OAuth & Legal Pages (20 Routes Audit & Brand Support Email) (2026-12-30)

- **Status:** **`ACCEPTED`** in [docs/Inventory.md](../Inventory.md) (`CUS-WEB-032`, `CUS-WEB-034`, and 18 public/legal/error routes).
- **Changes:**
  - Verified all `20/20` routes have `0` legacy hex tokens, `0` hardcoded `© 202x` years, and `5/5` backend API endpoints match registered FastAPI routes verbatim (`/api/v1/integrations/oauth/callback/{provider_id}`, `/api/v1/plans`, `/api/v1/public/blog/posts{,/{slug}}`, `/api/v1/platform/public/contact`, `/api/v1/platform/status`).
  - Wired `useBrand().support_email` into `apps/customer-portal/src/app/contact/page.tsx` (`0` remaining `support@socionai.com` literals).
  - Added `apps/customer-portal/src/__tests__/legal_and_not_found_smoke.test.tsx` (`4/4` tests for `/acceptable-use`, `/cookies`, `/security`, and `not-found.tsx`).
- **Verification:** `vitest` **`2/2` files (`8/8` tests)** (`contact_page.test.tsx` + `legal_and_not_found_smoke.test.tsx`), `tsc --noEmit` **`0`**, `eslint=0`, `cspell=0`. Live DEV `socionai_dev_web_customer` rebuilt (`Healthy`); confirmed `channel-viewer-notice` (`W3-CUS-002`) and `support_email` (`W3-CUS-003`) in live chunks, public routes returned `200`, and `shared-chrome.spec.ts` passed **`4/4` (`PW_EXIT=0`)**. *(Pre-existing `BrandLogo` `act(...)` stderr warning noted.)*

---

## `W3-CUS-004`, `W4-PAR-001`, `W5-ADM-001` — Final Audit Batches & Master Inventory Sync (2026-12-31)

- **Status:** **`ACCEPTED`** in [docs/Inventory.md](../Inventory.md) (`CUS-WEB-012` remains **`DOCUMENTED (GATED)`** behind Prompt 33 critical-finding audit).
- **Added:**
  - `apps/customer-portal/src/__tests__/customer_secondary_panels.test.tsx` (`6/6` tests covering `AiAssistantStudioPanel`, `BusinessOpsSuitePanel`, `TelephonyOpsPanel`, `MarketingScorePanel`, `TenantWhiteLabelPanel`, and `EngagementOpsPanel`).
  - `apps/partner-portal/src/__tests__/partner_public_and_access_smoke.test.tsx` (`3/3` tests covering `PartnerAccessDenied` `PAR-WEB-008`, `PartnerContactPage`, and Partner `NotFound`).
  - `apps/admin-portal/src/__tests__/admin_public_and_error_smoke.test.tsx` (`2/2` tests covering `AdminContactPage` and Admin `NotFound`).
- **Master Table Sync:** Updated all stale `DISCOVERED` rows in `docs/Inventory.md` to reflect actual accepted status (`CUS-WEB-012` preserved as `DOCUMENTED (GATED)`; native Android/iOS rows explicitly marked `Static/Unit; emulator N/A on Windows`).
- **Verification:** Customer (`6/6`), Partner (`3/3`), Admin (`2/2`) Vitest passed, `tsc --noEmit` **`0`** across all 3 portals, `eslint=0`, `cspell=0`.

---

## Hygiene Verification: `BrandLogo`, `proxy.ts`, Live DEV DB Branding & Global Search (2026-12-31)

- **Status:** Completed & verified (`packages/ui/src/components/BrandLogo.tsx`, `admin_public_and_error_smoke.test.tsx`, `docs/Inventory.md`).
- **Changes & Verification:**
  - Replaced `useState` + `useEffect` in `packages/ui/src/components/BrandLogo.tsx` with React 19 `useSyncExternalStore`, eliminating every `BrandLogo` `act(...)` stderr warning across `packages/ui` (`60/60`, `12/12` files), Customer (`8/8`), Partner (`3/3`), and Admin (`2/2`); `tsc=0`, `eslint=0`, `cspell=0`.
  - Updated `apps/admin-portal/src/__tests__/admin_public_and_error_smoke.test.tsx` to assert the updated Admin escalation emails (`ops@socionai.com`, `security@socionai.com`, `privacy@socionai.com`).
  - Confirmed `middleware.ts` → `proxy.ts` is already complete across all 3 portals (`5bef2c3`).
  - Confirmed live `http://localhost:8000/api/v1/public/bootstrap` returns `#0F766E` / `#0D9488` / `#2DD4BF` (zero legacy indigo); all 10 `marketing_platform_*` DEV containers are `healthy`.
  - Verified `apps/backend/tests/unit/test_platform_global_search.py` passed **`14/14` (`PYTEST_EXIT=0`)**.
- **Unchanged External/Toolchain Gates:** `CUS-WEB-012` Marketing Automation remains **`DOCUMENTED (GATED)`** per `PROMPT_33_AUDIT.md`; native Android/iOS emulator tools (`adb`, `emulator`) are absent on this Windows host.
- **Retired Orphan (`AgencyDashboardPanel.tsx`, `2026-12-31`):** Verified zero production callers across `apps/`, `packages/`, and `tests/`, deleted `apps/customer-portal/src/components/AgencyDashboardPanel.tsx` (Three-Experience Separation hygiene), and removed its unused test block in `dashboards_and_hub.test.tsx` (`5/5` passed, `tsc=0`, `eslint=0`, `cspell=0`; pre-existing async query `act(...)` stderr warnings noted).
- **`AiCreativeStudioPanel.tsx` Refactor & Mobile/Automation Verification (`2026-12-31`):**
  - Decomposed `AiCreativeStudioPanel.tsx` (`2,236` → `1,025` lines) into 9 typed modules under `apps/customer-portal/src/components/ai-studio/` (`STUDIO_VERIFY TC=0 EL=0 VT=0 CS=0`, `4/4` tests passed, `0` warnings).
  - Verified `automation_workspace.test.tsx` **`26/26` passed**; confirmed `StripePaymentGatewayAdapter` (`stripe.py`) is real `httpx` failing closed with `503` without live creds (`CUS-WEB-012` stays `DOCUMENTED (GATED)` per `PROMPT_33_AUDIT.md`).
  - Verified real Expo Hermes exports: `customer-android-app` (`2.7 MB`, `ANDROID_EXPORT_EXIT=0`) and `customer-ios-app` (`2.7 MB`, `IOS_EXPORT_EXIT=0`); detected `android-cli.exe` v1.1.17205650 (`0` SDK packages; `C:` `4.9 GB` free vs `D:` `29.8 GB` free) and Expo CLI `Not logged in`.
- **Admin Vault Billing Fallback, All-16 Service Tabs, Admin Mobile Services Tab & `D:\Android\Sdk` (`2026-12-31`):**
  - Added `get_billing_service_credentials()` (`setup_service.py`) + `resolve_payment_gateway()` (`billing/gateways/factory.py`) wired into `billing/services.py` checkout/webhooks; verified `test_billing_vault_resolution.py` **`4/4` (`PT=0 RC=0 RF=0`)**.
  - Added `SECURITY`, `INFRASTRUCTURE`, and `MOBILE` filter pills in `AdminServiceSetupPanel.tsx` (`admin_service_setup.test.tsx` `1/1`, `tsc=0`, `eslint=0`).
  - Added `AdminServiceConnectionsPanel` (`services` tab) in `packages/mobile-core/src/screens/PersonaMobileSuites.tsx` so Admin Android/iOS stay in parity on service readiness & testing.
  - Verified Expo CLI logged in (`WHOAMI_EXIT=0`); installed `platform-tools` (`adb 37.0.3`), `build-tools/36.0.0`, and `platforms/android-36` on `D:\Android\Sdk` (`SDK_INSTALL_EXIT=0`, `28.7 GB` free, **`255.4 MB` total — kept for USB `adb`**) and configured user `ANDROID_HOME`/`ANDROID_SDK_ROOT`. (`D:\iOS\Sdk` skipped — Apple iOS SDK/Xcode requires macOS; use EAS Cloud Build.)
  - Verified real Expo Hermes bundle exports across **6/6** mobile apps (`customer`, `partner`, `admin` × `android`, `ios`, `FAILED=0`) and valid EAS `projectId` UUIDs in all 6 `app.config.ts` files.
  - Rebuilt DEV `backend`, `web-customer`, and `web-admin` cleanly at `c06695a` (`REBUILD_EXIT=0`, default `.env`, all containers **`healthy`**, Next.js `ƒ Proxy (Middleware)` clean).
- **Post-`02dda57` Live DEV Rebuild & Playwright E2E (`2026-12-31`):** Rebuilt `backend`, `web-customer`, `partner-portal`, and `web-admin` on Compose project `socionai` (`docker-compose.yml` + default `.env`, all **10/10** containers **`healthy`**, `UP_EXIT=0`); HTTP smoke **8/8 `200`**; `test_cors_preflight_ratelimit.py` **`1/1`**; `packages/mobile-core` **`11/11`**; live Playwright `shared-chrome.spec.ts` **`14/14` passed (`2.3m`, `PW_EXIT=0`)**.

## Auth Modal, Email/Mobile OTP, Embedded 15-Day Trial, 80% First-Month Promo, Mandates, EMI & Strict `NO_ROLE` RBAC (`2026-12-31`, `ADR-0037`)
- **Migrations (`20261231_0053`, `20261231_0054`):** Applied, downgraded cleanly to `20261231_0052` (`DOWNGRADE_EXIT=0`), and re-upgraded to `20261231_0054` (`REUPGRADE_EXIT=0`). Seeded `verification_policy_configs` (3 personas) and `billing_policy_configs` (`15d`, `FIRST_MONTH_80`, `80.00%`, `7d` grace, `emi_enabled=t`). All **9/9** new tenant-scoped tables verified with `rls_enabled=t` and `rls_forced=t`.
- **All 9 Application Targets:** Shared `AuthModal`, `CheckoutSummaryModal`, `MandateManagerCard`, `AccountAccessStatusBanner` (3 web portals) + `MobileAuthModal` & `MobileBillingSheet` (6 Android/iOS apps via `MobileAuthScaffold` and `CustomerMobileShell`); Admin `AdminApprovalsRbacPanel` wired under `approvals_rbac`; all 4 external providers (`stripe_billing`, `razorpay_billing`, `twilio_sms`, `msg91_sms`) manageable, testable, and ready to activate via AES-256-GCM write-only vault from both Admin Web (`SMS & Mobile OTP` tab in `AdminServiceSetupPanel`) and Admin Android/iOS (`PersonaMobileSuites.tsx`).
- **Bugs Caught & Fixed During Verification:** `approval_service.py` `PermissionDeniedException` import, `approval_router` mounted directly at `/api/v1/admin/*`, `billing/tasks.py` `AsyncSessionLocal` import, `MandateManagerCard.tsx` non-array guard, `AuthModal.tsx` backward-compatible `data-testid`s.
- **Verified Evidence:** `ALL_12_DB_E2E_AND_RLS_FLOWS_PASSED` (Celery Beat schedules, ADMIN self-register `403`, Email/SMS OTP hashing & lifecycle, Partner `APPROVAL_PENDING` read-only + self-approval block + Admin approve audit, exact `₹1,000 → ₹236 → ₹1,180` math, failed webhook keeps trial blocked, verified webhook activates 15d trial + dedup + stale guard + repeat promo/trial block, Day-15 expiry + Cycle #2 full-price `₹1,180`, mandate revoke + terminal guard, cross-tenant `FORCE RLS` block), `tsc` **12/12**, Vitest **18/18**, Playwright `auth-modal-and-billing.spec.ts` **4/4**, `cspell` **0 issues**.
- **External Boundary:** Live Razorpay/Stripe/Twilio/MSG91 merchant credentials and native Expo emulator runs remain external prerequisites outside this DEV host.
- **Polish Completed (`2026-12-31`):** Added inline post-login Mobile OTP banner (`mobile-verification-banner`), `UserProfile` verification fields, `POST /api/v1/billing/subscriptions/change-plan` exact `Decimal` proration endpoint, and `BillingUsagePanel` prorated plan-switch button; rebuilt `backend` + `web-customer` healthy (`REBUILD_EXIT=0`, `change-plan` HTTP `401`, `:3000/` HTTP `200`, `tsc` PASS, `cspell` 0 issues).
- **CAPTCHA Audio, Dedicated Public Routes (All 9 Targets), Hydration & Strict Read-Only Alignment (`2027-01-01`):**
  - **Indian-human-paced CAPTCHA audio:** `apps/backend/app/modules/identity/captcha_utils.py` switched from `espeak-ng --stdout -s 105 -p 45 -g 12` to a valid-header `-w` temp WAV (`-v en-gb-x-rp+m3 -s 185 -p 54 -g 1`, fallback `en-gb`/`en`, Windows Speech API `en-IN` voice selection + `$s.Rate = 2`, faster PCM fallback `0.16s`/`0.05s`). Verified live inside `marketing_platform_backend`: `BACKEND_CAPTCHA_AND_BRAND_VERIFIED dur_s= 2.71 brand_ver= 3` and live HTTP `/api/v1/auth/captcha/audio/{token}` `LIVE_AUDIO_OK bytes= 186164 sr= 22050 dur_s= 4.22`. Preserves exact `spoken_captcha_phrase()` contract and zero answer leak in tokens/DOM.
  - **Dedicated separate pages (all 3 web portals + 6 mobile apps):** Replaced `/#...` header/submenu/footer links with 7 new Next.js pages — Customer (`/integrations-overview`, `/ai-architecture`, `/mobile-apps`), Partner (`/capabilities`, `/mobile-apps`), Admin (`/security-controls`, `/operations-scope`) — registered in `proxy.ts` and `sitemap.ts`, plus legacy `/#...` href normalization in `PublicComplianceLayout.tsx` and `useMobileBrandBootstrap.ts`. All **46/46** web public routes (`18` Customer, `14` Partner, `14` Admin) verified HTTP `200`, unique H1, and `hash= False`. Added `mobilePublicPages.ts`, `MobilePublicPageModal.tsx`, and header menu drawer + footer wiring across all 6 Android/iOS targets (`CustomerMobileShell.tsx`, `MobilePersonaLanding.tsx`, `MobileAuthScaffold.tsx`).
  - **Strict `NO_ROLE` / restricted-status Read-Only gates & 15-day trial alignment:** Enforced read-only status screens for `APPROVAL_PENDING`/`NO_ROLE`/`SUSPENDED`/`REJECTED`/`DEACTIVATED` (and zero orgs) across `AuthModal.tsx`, `CustomerPortalShell.tsx`, `PartnerPortalShell.tsx`, `AdminPortalShell.tsx`, `MobileAuthModal.tsx`, `MobileAuthScaffold.tsx`, and `CustomerMobileShell.tsx`. Updated remaining `14-day` subscription trial copy to **15-day trial embedded inside Month 1 (+80% off Month 1)** across `PublicMarketingLanding.tsx`, `features/page.tsx` (also fixing `#integrations` → `/integrations-overview`), `solutions/page.tsx`, `refund-policy/page.tsx`, `terms/page.tsx`, and `LandingPageCroView.tsx`. Added empty/error-state guidance in `LandingPageCroPresetModal.tsx`.
  - **Hydration & E2E helper fixes:** Fixed UTC-vs-IST New Year React `#418` hydration error in `NavigationFooter.tsx` and `AppShell.tsx` (`useSyncExternalStore` + `suppressHydrationWarning`), updated `campaigns_and_otp.test.tsx`, `pricing_verification.test.tsx`, `portal-captcha.ts`, `fixtures.ts` (added `completeEmailOtpChallengeIfPrompted` via DEV Mailpit `:8025`), and `automation-browser-helpers.ts`.
  - **Latest Verification Results:** `tsc --noEmit` **12/12 PASS**; `cspell` **0 issues**; Vitest **78 files / 309 tests PASS** (`packages/ui` 14/65, `packages/mobile-core` 1/12, `customer-portal` 47/186, `partner-portal` 2/5, `admin-portal` 14/41); live `get_seo_dashboard` benchmark `SEO_DASHBOARD_OK ms= 1978`.
- **Legacy E2E Alignment, `Icon3D` Preload Warning Fix, `AuthModal` Error Hook & Full Rebuilt Verification (`2027-01-01`):**
  - **Root-cause fixes:** Added `loading="lazy" decoding="async"` in `packages/ui/src/components/Icon3D.tsx` (eliminating all 4 React 19 unused `<link rel="preload">` console warnings for `bell.png`/`doc.png` on Admin); added `data-testid={`${testIdPrefix}-auth-error`}` in `packages/ui/src/components/AuthModal.tsx`; forwarded React Query `signal` in `apps/customer-portal/src/components/seo/SeoWorkspacePanel.tsx`; aligned all 9 Playwright specs (`admin-complete-modules.spec.ts`, `cookie-portal-workflows.spec.ts`, `creative-studio.spec.ts`, `customer-portal.spec.ts`, `customer-workspaces-and-channels.spec.ts`, `landing-page-cro.spec.ts`, `mobile-app.spec.ts`, `partner-portal.spec.ts`, `ui-controls-and-agent.spec.ts`) to `AuthModal`/`MobileAuthModal` selectors (`playwright test --list`: **20/20** parsed, `LIST_EXIT=0`).
  - **Honest entitlement verification:** Confirmed live `POST /api/v1/businesses` returns HTTP `403` for `SocionAI Demo Retail Group` because `customer_subscriptions` has no active plan (trial never activates on signup/login); updated `landing-page-cro.spec.ts` to assert the honest empty-business guard (`No businesses configured yet` + disabled submit button) when unsubscribed instead of fabricating subscriptions/businesses.
  - **Rebuilt Docker Stack (`8089041` + `eb1e6da` + `6579307` + above fixes + `web-customer` 15-day trial rebuild):** `COMPOSE_EXIT=0` & `CUST_BUILD_EXIT=0`, **10/10** containers `running healthy`.
  - **15-Day Embedded Trial Alignment (`subscription_plans` + UI + seed):** Discovered and fixed remaining `trial_days=14` rows in PostgreSQL (`STARTER_MONTHLY`, `AGENCY_MONTHLY` updated to `15`) and `scripts/seed_default_accounts.py:793`, plus `"free trial"` copy in `apps/customer-portal/src/app/pricing/page.tsx` and `PublicMarketingLanding.tsx` → `"{plan.trial_days}-day embedded trial (80% off Month 1)"`. Updated 3 customer unit tests (`9/9` passed, `CUST_TSC=0`, `CSPELL_EXIT=0`). Live check confirmed `:3000/` and `:3000/pricing` render `has14Free=false`, `has15Embedded=true`.
  - **Live Playwright E2E Verified Passing (`65/65` executed tests, `0` failed):** `all-portal-routes.spec.ts` **6/6**, `auth-modal-and-billing.spec.ts` **4/4**, `shared-chrome.spec.ts` **14/14**, `responsive-layout.spec.ts` **24/24**, `landing-page-cro.spec.ts` **2/2**, `portal-captcha-helper.spec.ts` **2/2**, `cookie-portal-workflows.spec.ts` **2/2** (Admin `20.1s` zero warnings + Customer `12.6s` zero warnings/errors), `admin-complete-modules.spec.ts` **1/1** (`18.4s`, fixed `signOutPortal("admin")` hydration wait + `.first()` logo selector in `fixtures.ts`), `customer-workspaces-and-channels.spec.ts` **1/1** (`18.7s`, all 21 workspaces & 9 channels), `ui-controls-and-agent.spec.ts` **1/1** (`19.9s`), and `partner-portal.spec.ts` **8/8** (all public, compliance, cross-portal, and cross-tenant boundaries).
  - **Honest remaining / external items:** `creative-studio.spec.ts` and `customer-portal.spec.ts` register brand-new tenants that now stop at mandatory Mobile SMS OTP verification (`SandboxSmsAdapter` intentionally keeps captured OTPs out of public HTTP endpoints); `mobile-app.spec.ts` skipped (`MOBILE_URL` unset; `react-native-web` intentionally not installed); `uv`/`pnpm`/`pytest`/`adb`/`emulator`/`java` are not installed on this Windows host; live QA/PROD Razorpay/Stripe/Twilio/MSG91 credentials and native Android emulator / iOS Simulator / macOS Xcode builds remain external prerequisites.
