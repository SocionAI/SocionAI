# Architecture Decision Records (ADR Master Log)

Current decision: [ADR-0014: Audit evidence and release execution truth](../adr/0014-audit-evidence-and-release-execution-truth.md).
Earlier deployment statements are historical claims. Request recording and
workflow dispatch do not establish successful deployment.

**Document ID:** `ARCH-DEC-001`  
**Classification:** Enterprise Architecture Governance & Decision History  

---

## 1. Summary of Architecture Decision Records

| ADR ID | Title | Status | Date | Decision Summary |
| :--- | :--- | :--- | :--- | :--- |
| **ADR-0001** | Modular Monolith & Polyglot Monorepo | **Accepted** | 2026-11-24 | Build as a modular monolith in a pnpm + uv monorepo to avoid premature microservice latency and overhead. |
| **ADR-0002** | PostgreSQL Row-Level Security for Tenancy | **Accepted** | 2026-11-24 | Enforce tenant data isolation at the database engine level via PostgreSQL RLS and session context. |
| **ADR-0003** | FastAPI Async Engine with SQLAlchemy 2.0 | **Accepted** | 2026-11-24 | Utilize asynchronous Python (`asyncpg` + FastAPI) for non-blocking I/O and typed Pydantic v2 schemas. |
| **ADR-0004** | Celery + Redis for Background Processing | **Accepted** | 2026-11-24 | Isolate long-running publishing, AI generation, and review sync into prioritized Celery worker queues. |
| **ADR-0005** | Next.js 15 App Router & React Native Expo | **Accepted** | 2026-11-24 | Unify web applications on Next.js 15 (React 19) and mobile on Expo SDK 52 with shared Tailwind design tokens. |
| **ADR-0006** | AES-256-GCM Encryption for OAuth Secrets | **Accepted** | 2026-11-24 | Protect all external third-party access and refresh tokens using authenticated symmetric encryption at rest. |
| **ADR-0007** | External Platform Integration Module (`integrations`) | **Accepted** | 2026-11-25 | Encapsulate OAuth, vault encryption, discovery, webhooks, and sync behind `IntegrationProviderAdapterPort` in `app/modules/integrations/` ([ADR-0002](../adr/0002-integration-framework-module.md)). |
| **ADR-0008** | WhatsApp Cloud API v25.0 & Prepaid Wallet | **Accepted** | 2026-11-27 | Separate WhatsApp WABAs/webhooks from FB/IG, enforce 24h CSW vs approved templates, `pricing_analytics`, STOP opt-outs, and two-phase `131049`-safe wallet settlement ([ADR-0005](../adr/0005-whatsapp-business-cloud-api.md)). |
| **ADR-0009** | Google Ads API v26 & Spend Safeguards | **Accepted** | 2026-11-27 | Project-level API v26 access model, MCC `login-customer-id`, exact integer micros per currency, campaign/bidding/RSA guards, and explicit spend confirmation workflows ([ADR-0006](../adr/0006-google-ads-api-v26.md)). |
| **ADR-0010** | Google Analytics 4 Data & Admin API v1beta | **Accepted** | 2026-11-27 | Read-only `analytics.readonly` PKCE, `keyEvents`/GA4 schema enforcement, isolated trailing-30m Realtime, `checkCompatibility` custom builder, and double-count-safe Google Ads attribution ([ADR-0007](../adr/0007-google-analytics-4-api.md)). |
| **ADR-0011** | AI Creative Studio & Two-Phase FinOps Settlement | **Accepted** | 2026-11-27 | Vendor-independent `ai_engine` gateway, confidential system-prompt protection, customer brand context separation, S3 image provenance, honest video gate, and zero-waste quota reservation refunds ([ADR-0008](../adr/0008-ai-creative-studio-and-finops.md)). |
| **ADR-0013** | Campaign Management, Reusable Primitives & Email OTP | **Accepted** | 2026-11-29 | Modular `campaigns` orchestrator (13 RLS tables), shared backend pagination (`page_size` `10`/`20`/`50`/`100`) & `@socion/ui` hooks/tables, native/Docker local DEV mail capture (`:1025`/`:8025`), and salted HMAC-SHA256 OTP flows ([ADR-0013](../adr/0013-campaign-management-reusable-ui-and-email-otp.md)). |
| **ADR-0015** | Unified Fluent AppShell, Single ThemeToggle & UserMenu | **Accepted** | 2026-12-16 | Consolidated `@socion/ui` navigation (`AppShell` with icon nav, centered `Ctrl+K` palette, no desktop collapse chrome), single `ThemeToggle` inside `UserMenu` (`"Hi, <FirstName>"`), conditional Org Switcher (`> 1` org), `PublicHeader`, dynamic Admin-configurable `EnvironmentBanner` (`PUT /api/v1/platform/banner`), and `40px` `Pagination` touch targets ([UI_UX_CONTROLS_LOCK.md](../architecture/UI_UX_CONTROLS_LOCK.md)). |

---

## 2. Detailed Decision Records

### ADR-0002: PostgreSQL Row-Level Security (RLS) for Multi-Tenancy
- **Context:** Multi-Tenancy Architecture requires absolute data isolation between commercial SaaS tenants and enterprise departments on shared database hardware.
- **Decision:** Mandate `tenant_id: UUID` on all tenant-scoped tables and enable PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`). FastAPI middleware injects `SET LOCAL app.current_tenant_id = :id` for each database transaction.
- **Consequences:** Eliminates accidental cross-tenant data leaks; requires automated integration tests to verify RLS session variable enforcement.

### ADR-0004: Celery + Redis for Background Task Routing
- **Context:** Social publishing and AI media generation involve high latency and external rate limits that must never block the synchronous HTTP API.
- **Decision:** Adopt Celery with Redis as the message broker. Configure dedicated task queues: `publishing-priority`, `ai-generation-low`, `sync-normal`, `webhooks`.
- **Consequences:** Enables independent horizontal autoscaling of worker containers; requires Celery Beat for durable scheduled cron triggers.

### ADR-0006: AES-256-GCM OAuth Token Encryption
- **Context:** Storing raw social media OAuth tokens in plaintext creates severe compliance liabilities in the event of database exfiltration.
- **Decision:** Encrypt all OAuth access tokens, refresh tokens, and webhook secrets using AES-256-GCM before writing to PostgreSQL. Keys are stored in environment variables / cloud KMS.
- **Consequences:** Protects client social accounts; requires key rotation procedures in production.

### ADR-0003: YouTube Integration & Unified Content Calendar
- **Detail:** See [ADR-0003](../adr/0003-youtube-integration-and-calendar.md).
- **Decision:** Canonical `youtube` provider + `youtube_analytics` alias; separated Google OIDC vs channel identity; AES-256-GCM resumable upload sessions; 9-state video lifecycle; unified `/api/v1/integrations/calendar`; WebSub Atom XML ingestion.


### ADR-0004: Pinterest API v5 — Polling-Only Integration with Derived Board Analytics

- **Context:** Pinterest API v5 provides no organic push webhooks (Lead Ads webhooks only), no native post scheduling parameter, no native board analytics endpoint, rotating refresh tokens on every refresh, and Trial vs Standard Access tier differences that restrict write operations.

- **Decision:**
  1. **Polling-only sync:** Use 600-second bookmark-cursor pagination polling for boards and pins. No webhook subscription is registered for organic content.
  2. **Derived board analytics:** Aggregate individual pin analytics (capped at 20 pins per board) to simulate board-level metrics, since `/v5/boards/{id}/analytics` does not exist.
  3. **Continuous refresh token rotation:** Set `continuous_refresh=true` on every token refresh call. The new refresh token returned must be persisted to the AES-256-GCM token vault immediately in the same transaction before any other operation proceeds.
  4. **Image base64 encoding:** Pinterest `/v5/pins` requires `image_base64` for image pins. Images are fetched from S3 and base64-encoded server-side before the create call.
  5. **Trial access enforcement:** `is_trial_restricted=True` is set on pins created during Trial tier access. Write operations are guarded by `_enforce_pinterest_entitlement()`.
  6. **Comma-separated OAuth scopes:** Pinterest OAuth URL requires `scope=boards:read,pins:read,pins:write` (comma-separated), unlike Google/Meta which use space-separated scopes.
  7. **S3 upload without Bearer token:** Step 2 of the 3-step video upload (POST to AWS S3 presigned URL) must NOT include the `Authorization: Bearer` header. `PinterestHttpClient.upload_media_to_s3_presigned()` explicitly excludes it.

- **Consequences:**
  - Sync latency is at least 10 minutes for board/pin changes (polling-based).
  - Board analytics have reduced precision (rollup from ≤20 pins, not full board).
  - Token vault is written on every token refresh (AES-256-GCM write with new IV per refresh).
  - Higher read quota consumption for board analytics derivation.
  - Trial-tier customers see reduced write capacity (~300 writes/day); Standard Access requires Pinterest Developer portal app review.

### ADR-0009: Omnichannel Content Calendar & Independent Multi-Target Publishing Scheduler
- **Detail:** See [ADR-0009](../adr/0009-content-calendar-and-publishing-scheduler.md).
- **Decision:** Separate `ContentSchedule` (master copy, UTC timestamp, IANA timezone, AI source link) from N independent `PublishingTarget` executions; delegate strictly to verified Prompt 18–24 adapters via `PublishingAdapterRegistry` (with S3 upload bridges in `youtube`/`pinterest` and strict read contracts in `ai_engine`/`business`/`tenancy`); guard worker dispatches with Redis `SET NX PX` + `FOR UPDATE SKIP LOCKED` + pre-retry `reconcile()` on ambiguous states; gate WhatsApp dispatches exclusively behind Meta `APPROVED` templates + `OPTED_IN` consent.
- **Consequences:** Single-channel failures preserve partial wins (`PARTIALLY_PUBLISHED`) with per-target retries, permanent auth errors halt cleanly as `REQUIRES_ATTENTION`, and approvals/campaigns/inbox remain outside Prompt 28 scope.

### ADR-0010: Version-Bound Content Approval Workflow Engine & Fail-Closed Publishing Gatekeeper
- **Detail:** See [ADR-0010](../adr/0010-content-approval-workflow-engine.md).
- **Decision:** Build `apps/backend/app/modules/approvals` with immutable `ApprovalWorkflowVersion` + ordered `ApprovalWorkflowStage` definitions (single, sequential, parallel, conditional, optional/mandatory), `ContentScheduleRevision` + `AiContentVersion` binding, explicitly authorized non-chaining `ApprovalDelegation` rules, fail-closed `gatekeeper` enforcement across API, workers, and legacy channel services (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`), and tenant/user-scoped `PublishingNotification` delivery.
- **Consequences:** Post-submission or post-approval edits automatically create a new content version and invalidate stale approvals while preserving historical records; direct publish, reschedule, retry, and worker execution remain blocked until all mandatory stages approve the exact scheduled version.

### ADR-0011: Provider-Normalized Unified Social Inbox & Capability-Gated Engagement
- **Detail:** See [ADR-0011](../adr/0011-unified-social-inbox-architecture.md).
- **Decision:** Introduce `apps/backend/app/modules/inbox/` with 12 RLS-enforced tables (`20261125_0020`), projecting verified channel webhooks/syncs (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `whatsapp_business`) with monotonic `occurred_at` deduplication; enforce verified capability boundaries returning `422 UNSUPPORTED_PROVIDER_OPERATION` for unsupported operations (`pinterest`, `private_inmail`, YouTube DMs, GBP customer review deletion, unapproved Meta DM scopes); isolate `inbox_internal_notes` from external dispatch; restrict AI Studio engagement to `DRAFT_READY` suggestions (zero auto-send) with two-phase FinOps accounting; calculate SLAs against `BusinessOperatingHours` & `BusinessSpecialHours`; and queue governed replies into Prompt 29 (`INBOX_REPLY`).
- **Consequences:** Unsupported capabilities and delivery failures are surfaced honestly without simulated interactions, while existing channel tables, RBAC `Permission`, `PublishingNotification`, and `ApprovalInstance` pipelines are reused cleanly.

### ADR-0012: Enterprise Three-Environment Isolation, Release Governance, Control Plane & Mobile Foundation
- **Detail:** See [ADR-0012](../adr/0012-enterprise-environments-release-governance-and-control-plane.md).
- **Decision:** Introduce strict DEV / QA / PROD environment isolation (`config.py`, `docker-compose.*.yml`, `.env.*.example`), `.github/workflows/` CI/CD release pipelines, `apps/backend/app/modules/platform_ops/` (`20261125_0021`) with `PlatformAdminRole` RBAC, automated Change Impact Analysis (`analyzer.py`), QA test-gate & dual-approval PROD promotion enforcement, verified backup gating & `ROLLBACK-PROD` safeguards, AES-256-GCM Admin AI key vault isolation, unified Admin/Customer/Agency Control Center dashboards, centralized Connections Hub, and initialized `apps/mobile/` (Expo SDK 52).
- **Consequences:** Every deployment is change-impact classified, test-gated, and approval-audited across all three environments without direct cross-module SQL coupling or browser dependencies leaking into mobile.

### ADR-0013: Unified Campaign Management, Reusable UI Primitives, Local DEV Mail Capture & Cryptographic Email OTP
- **Detail:** See [ADR-0013](../adr/0013-campaign-management-reusable-ui-and-email-otp.md).
- **Decision:** Add `apps/backend/app/modules/campaigns/` (`20261129_0022`, `13` RLS tables, `11`-state lifecycle, `ApprovalTargetType.CAMPAIGN`), reusable backend pagination (`app/common/pagination.py`) and `@socion/ui` tables/filters/loaders/hooks (`packages/ui/`), dual-mode native/Docker DEV mail capture (`:1025`/`:8025`) with PROD startup rejection, and salted HMAC-SHA256 OTP flows (`/api/v1/auth/verify-email/*`, `/password-reset/*`).
- **Consequences:** All campaign orchestration reuses verified channel, approval, inbox contact, AI creative, billing entitlement, and email services cleanly with zero code duplication across portals.



### ADR-0014: Audit evidence and release execution truth

[ADR-0014](../adr/0014-audit-evidence-and-release-execution-truth.md) requires
source-bound verification and refuses to claim deployment, rollback or live
billing completion without the corresponding implementation and execution evidence.

### ADR-0015: Application database role isolation

[ADR-0015](../adr/0015-application-database-role-isolation.md) separates migration
administration from restricted runtime DML, enforces role safety for API and
background connections, and preserves existing databases during migration.


### ADR-0016: Protected browser cookie sessions

[ADR-0016](../adr/0016-browser-cookie-session-persistence.md) removes persistent
web bearer tokens, restores user state through protected cookies, and orders
refresh/logout operations without changing native credential storage.


### ADR-0017: Authenticated browser OAuth returns

[ADR-0017](../adr/0017-authenticated-browser-oauth-returns.md) supplies the missing
browser return page, protected JSON callback and atomic state consumption.


### ADR-0018: Trusted organization tenant context

[ADR-0018](../adr/0018-trusted-organization-tenant-context.md) binds new organization
bootstrap and verified identity entry points explicitly, preserves RLS, and makes
registration atomic across user, organization and audit creation.


### ADR-0019: Authorized session context across transactions

[ADR-0019](../adr/0019-authorized-organization-session-context.md) reapplies trusted
organization context in each transaction and clears it when a session ends,
without relaxing tenant policies or pooled connection cleanup.

### ADR-0020: Tenant-independent invoice identifiers

[ADR-0020](../adr/0020-tenant-independent-invoice-identifiers.md) replaces tenant
row counting with UUID-based new invoice references while preserving existing
numbers and the global uniqueness constraint.

### ADR-0021: Captured portal compilation inputs

[ADR-0021](../adr/0021-portal-build-input-provenance.md) preserves original build
provenance and rejects changed compilation inputs while allowing unchanged
portal assets after unrelated documentation, backend or test-fixture edits.

### ADR-0022: Private HTTP access logging

[ADR-0022](../adr/0022-private-http-access-logging.md) omits queries at server
access-log emission, preserves request handling and ordinary access metadata,
and keeps proxy logging verification as a separate deployment obligation.

### ADR-0023: Payment configuration readiness

[ADR-0023](../adr/0023-payment-configuration-readiness.md) prepares separate,
inactive provider settings for each environment, accepts deferred credentials,
and keeps live billing unavailable until real adapter execution is verified.

### ADR-0024: Current web and compiler tooling

[ADR-0024](../adr/0024-latest-web-compiler-tooling.md) records the Next.js 16,
ESLint 10 and native TypeScript 7 migration with a separate classic compiler API
compatibility package. Latest stable tools require fresh source-bound checks.

### ADR-0025: Explicit local operation targets

[ADR-0025](../adr/0025-explicit-local-operation-targets.md) binds native settings
to the exact validated DEV file, verifies actual protocols and routes E2E through
disposable services.

### ADR-0026: Scheduler coordination and campaign claims

[ADR-0026](../adr/0026-scheduler-leases-and-idempotent-claims.md) adds bounded
single-Redis scheduler leadership and transaction-held campaign row claims while
preserving at-least-once delivery and explicit production failover limits.

### ADR-0027: Sandbox email capture boundary

[ADR-0027](../adr/0027-sandbox-email-capture-boundary.md) prevents inherited
SMTP configuration or unsafe DNS results from sending real sandbox email.


- [ADR 0028: Durable tenant-scoped marketing workflows](../adr/0028-durable-marketing-workflows.md) — immutable versions, transactional facts, current actor authorization, bounded recovery and data-preserving rollback.
- [ADR 0029: Consolidated analytics, BI & enterprise reporting](../adr/0029-consolidated-analytics-bi-and-reporting.md) — centralized cross-channel rollups, strict availability statuses, pure-Python PDF/XLSX/CSV export, authorized scheduled email delivery, grounded AI insights, and Admin Platform BI.
- [ADR 0030: Enterprise CRM, lead management & customer lifecycle](../adr/0030-enterprise-crm-and-customer-lifecycle.md) — 26 RLS-enforced CRM tables, PII redaction, non-duplicating Inbox/WhatsApp/Timeline projections, Marketing Automation CRM triggers/actions, consent-gated 1:1 outreach, and pure-Python CSV/XLSX import/export.
- [ADR 0031: Enterprise SEO & Social Media Optimization (SMO)](../adr/0031-enterprise-seo-and-smo-architecture.md) — 21 RLS-enforced SEO/SMO tables, Google Search Console adapter, SSRF-hardened crawler, heuristic audit labeling, honest keyword/backlink availability, SMO optimization, AI FinOps briefs, automation hooks, and Prompt 34 BI report reuse.
