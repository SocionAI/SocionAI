# SocionAI Platform — Full Functionality Catalog of Services, Backend Modules, Channels & Apps

**Document ID:** `ARCH-CAT-2026-001`  
**Architecture Style:** In-Process Modular Monolith + Distributed Celery Workers + Polyglot Turborepo  
**Tenancy Model:** Multi-Tenancy Architecture (Internal Enterprise + Commercial Multi-Tenant SaaS + Deterministic Sandbox Mode)  
**Default Environment:** `DEV` (`ENVIRONMENT=development`, `ENABLE_SANDBOX_MODE=true`)  

---

## 1. Runtime Services & Docker Compose Stack (9 Services)

Defined in [`docker-compose.yml`](../../docker-compose.yml) (plus environment overlays in `infrastructure/docker/docker-compose.{dev,qa,prod}.yml`), the full platform runs across 9 isolated containers sharing `marketing_platform_network`:

| Compose Service | Container Name | Technology / Image | Ports | Primary Responsibility & Health Check |
| :--- | :--- | :--- | :--- | :--- |
| **`db`** | `marketing_platform_db` | PostgreSQL 16 + `pgvector` (`pgvector/pgvector:pg16`) | `5432` | System of record enforcing `ENABLE` + `FORCE ROW LEVEL SECURITY` (`158` tenant-scoped tables). Healthcheck: `pg_isready`. |
| **`redis`** | `marketing_platform_redis` | Redis 7.2 Alpine (`redis:7.2-alpine`) | `6379` | DB `0`: cache, JWT/rate-limit buckets, FinOps token reservations, distributed locks; DB `1`: Celery broker; DB `2`: Celery result backend. |
| **`minio`** | `marketing_platform_minio` | Silo S3 (`pgsty/silo:latest`, MinIO-compatible) | `9000` (API)<br/>`9001` (Console) | Direct-to-object presigned media uploads/downloads (`marketing-platform-media` bucket) for brand kits, AI creatives, publishing attachments, and social media assets. |
| **`mailpit`** | `marketing_platform_mailpit` | Mailpit (`axllent/mailpit:latest`, DEV only) | `1025` (SMTP)<br/>`8025` (Web UI) | Local DEV transactional email & OTP capture server + web inbox (disabled in QA/PROD; Windows native fallback via `notifications/dev_mail_server.py`). |
| **`backend`** | `marketing_platform_backend` | Python 3.15.2 + FastAPI (`Dockerfile.backend`) | `8000` | Runs behind one-shot `migrate` (`alembic upgrade head`) and serves the versioned REST OpenAPI gateway (`/api/v1/*`, `/docs`, `/redoc`). |
| **`worker`** | `marketing_platform_worker` | Celery Distributed Worker | *(internal)* | Consumes isolated queues `-Q default,publishing,ai_gen,sync` with late acks (`task_acks_late=True`) and worker-lost requeuing. |
| **`beat`** | `marketing_platform_beat` | Celery Beat Scheduler | *(internal)* | Triggers 18 periodic sweeps (publishing dispatch, approvals SLAs, Inbox SLAs, campaign lifecycle sweeps, and social channel sync/dispatch). |
| **`web-admin`** | `marketing_platform_web_admin` | Next.js 16.4.6 + React 19.3.1 (`Dockerfile.web-admin`) | `3000` | SocionAI Platform Control Center for platform super-admins, release engineers, billing ops, and AI governance. |
| **`web-customer`** | `marketing_platform_web_customer` | Next.js 16.4.6 + React 19.3.1 (`Dockerfile.web-customer`) | `3001` | Tenant Customer & Agency Portal unifying omnichannel marketing, AI Creative Studio, Campaigns, Approvals, Calendar, Inbox, Analytics, and Billing. |

### Celery Task Queues & Periodic Beat Schedule ([`celery_app.py`](../../apps/backend/app/core/celery_app.py))

- **`default`**: Validation & utility tasks (`app.modules.sample_jobs.tasks.*`).
- **`publishing`**: Omnichannel post dispatch, ambiguity reconciliation, approvals SLA reminders, campaign lifecycle sweeps, GBP/Meta/LinkedIn/X/YouTube/Pinterest scheduled publishing, and WhatsApp template campaign dispatches.
- **`ai_gen`**: Asynchronous AI copy, image, and video brief generation jobs (`app.modules.ai_engine.tasks.*`).
- **`sync`**: Adaptive social ingestion, review/comment polling, ad campaign & GA4 reporting pulls, and Inbox SLA sweeps.

**Configured Periodic Sweeps (`beat_schedule`):**
- Every `60s`: `publishing-scheduler-sweep`, `gbp-scheduled-posts-dispatch`, `meta-scheduled-posts-dispatch`, `linkedin-scheduled-posts-dispatch`, `x-scheduled-posts-dispatch`, `youtube-publishing-sweep`, `pinterest-publishing-sweep`, `whatsapp-campaigns-dispatch`.
- Every `120s`: `campaigns-lifecycle-sweep`.
- Every `180s`: `inbox-sla-escalation-sweep`.
- Every `300s`: `approvals-reminders-sweep`, `x-adaptive-sync-sweep`, `whatsapp-sync-sweep`.
- Every `600s`: `pinterest-sync-sweep`.
- Every `900s`: `youtube-sync-sweep`.
- Every `3600s`: `google-ads-sync-sweep`, `google-analytics-sync-sweep`.

---

## 2. Backend Core & Shared Infrastructure

### Core Runtime (`apps/backend/app/core/`)
| Module | Functionality |
| :--- | :--- |
| [`config.py`](../../apps/backend/app/core/config.py) | Pydantic settings loader enforcing DEV/QA/PROD isolation startup guards (blocks `production` boot on dev secrets, `DEBUG=True`, or dev origins). |
| [`database.py`](../../apps/backend/app/core/database.py) | Async SQLAlchemy 2.0 (`asyncpg`) engine + `DISCARD ALL` checkin pool hygiene + per-request transaction context lifecycle. |
| [`redis.py`](../../apps/backend/app/core/redis.py) | Shared async Redis client pool for rate limiting, locking, caching, and OTP rate counters. |
| [`security.py`](../../apps/backend/app/core/security.py) | AES-256-GCM encryption/decryption with unique 12-byte IV (`os.urandom(12)`) per call, PBKDF2-HMAC/Argon2 password hashing, JWT creation/decoding, and OAuth 2.0 PKCE helpers. |
| [`tenancy.py`](../../apps/backend/app/core/tenancy.py) | Resolves `TenantContext` from verified JWTs and memberships/agency delegations; executes `SET LOCAL app.current_organization_id = :org_id`. |
| [`authorization.py`](../../apps/backend/app/core/authorization.py) | Dual RBAC matrix: tenant roles (`OWNER`, `ADMIN`, `MEMBER`, `COLLABORATOR`, `VIEWER`) + business/branch overrides + `PlatformAdminRole` (`6` roles, `21` platform permissions). |
| [`entitlements.py`](../../apps/backend/app/core/entitlements.py) | Plan feature gates and atomic Redis/DB quota reservation, confirmation, and release (`AI_GENERATIONS`, `PUBLISHING`, `CAMPAIGNS`, `WHATSAPP`, etc.). |
| [`ssrf.py`](../../apps/backend/app/core/ssrf.py) | DNS resolution and outbound URL screening rejecting RFC 1918, loopback, and cloud metadata (`169.254.169.254`) targets across webhooks, UTM base URLs, and link previews. |
| [`storage.py`](../../apps/backend/app/core/storage.py) | S3/Silo presigned upload/download URL generation and object persistence utilities. |
| [`middleware.py`](../../apps/backend/app/core/middleware.py) | Correlation ID injection (`X-Request-ID`), latency timing (`X-Response-Time-MS`), request payload size guard (`HTTP 413`), and structured exception translation. |
| [`exceptions.py`](../../apps/backend/app/core/exceptions.py) | RFC 7807-aligned exception hierarchy (`ValidationException`, `ResourceNotFoundException`, `PermissionDeniedException`, `ConflictException`, `QuotaExhaustedException`). |
| [`logging.py`](../../apps/backend/app/core/logging.py) | Structured JSON application logger scrubbing credentials and raw secrets. |

### Common Cross-Module Primitives (`apps/backend/app/common/`)
| Module | Functionality |
| :--- | :--- |
| [`pagination.py`](../../apps/backend/app/common/pagination.py) | Standardized `ListQueryParams`, `PaginationMeta` (`10`/`20`/`50`/`100` configurable page sizes, total pages/items), and allowlist-validated `resolve_sort_expressions`. |
| [`email.py`](../../apps/backend/app/common/email.py) | Unified transactional `EmailService` abstracting Mailpit local capture (`local_capture`), SMTP/SES/SendGrid adapters, and DEV web inbox links. |
| [`models.py`](../../apps/backend/app/common/models.py) | SQLAlchemy 2.0 declarative mixins: `UUIDPrimaryKeyMixin`, `TimestampMixin`, `SoftDeleteMixin`. |
| [`schemas.py`](../../apps/backend/app/common/schemas.py) | Canonical `StandardResponseEnvelope` (`{ success, data, meta }`) and error payload wrappers. |

---

## 3. Backend Domain Modules (14 Modules — 547 Unique REST Paths)

Mounted under `/api/v1` in [`apps/backend/app/main.py`](../../apps/backend/app/main.py):

### 3.1 Platform Health & Utility (`health`, `sample_jobs`, `notifications`)
- **`health`** (`8` OpenAPI operations — `/health`, `/api/v1/health/*`): Liveness (`/live`), dependency readiness (`/ready` checking Postgres, Redis, Silo S3, and Celery worker ping), and sanitized diagnostic payloads.
- **`sample_jobs`** (`2` OpenAPI operations — `/api/v1/jobs/*`): Reference async task dispatch and status polling verifying Celery worker health end-to-end.
- **`notifications`** (`dev_mail_server.py`): Lightweight Windows native local SMTP + web inbox fallback (`:1025` / `:8025`) used alongside Docker Mailpit.

### 3.2 Identity, Authentication & Email OTP (`identity` — `11` OpenAPI operations)
- [`router.py`](../../apps/backend/app/modules/identity/router.py) & [`otp_router.py`](../../apps/backend/app/modules/identity/otp_router.py)
- Email + password registration (`is_verified=False` initially) & login issuing JWT access/refresh tokens (`/api/v1/auth/register`, `/login`, `/refresh`, `/me`, `/logout`).
- Salted HMAC-SHA256 single-use 6-digit Email OTP challenges (`EmailOtpChallenge`) + persistent delivery audit (`EmailDeliveryLog`) powering:
  - Email Verification (`/api/v1/auth/verify-email/send`, `/verify-email/confirm`)
  - Password Reset via OTP (`/api/v1/auth/password-reset/request`, `/password-reset/confirm`)
  - Delivery log & DEV preview retrieval (`/api/v1/auth/email-logs`) enforcing cooldown, attempt lockout, expiry, and replay prevention.

### 3.3 Multi-Tenant Organizations, Teams & Agency Delegation (`tenancy` — `31` OpenAPI operations, `12` ORM models)
- [`router.py`](../../apps/backend/app/modules/tenancy/router.py)
- Organization CRUD, ownership transfer, suspension/reinstatement, timezone/currency/locale settings (`/api/v1/organizations`).
- Membership RBAC across `OWNER`, `ADMIN`, `MEMBER`, `COLLABORATOR`, `VIEWER` + cryptographically hashed single-use invitations (`token_hash`).
- Functional Teams & Team Memberships (`/api/v1/organizations/{org_id}/teams`).
- Isolated Agency <-> Client delegation workflow (`AgencyProfile`, `AgencyAccessRequest`, `AgencyClientRelationship`, `AgencyEmployeeAssignment`) requiring explicit client approval with scoped `granted_permissions` and optional `restricted_business_ids`.

### 3.4 SaaS Subscriptions, Entitlements & Billing (`billing` — `26` OpenAPI operations)
- [`router.py`](../../apps/backend/app/modules/billing/router.py)
- Tiered plan catalog (`SANDBOX_FREE`, `STARTER_MONTHLY`, `GROWTH_MONTHLY`, `AGENCY_MONTHLY`, `ENTERPRISE_CUSTOM`), coupon redemption (e.g., `SOCIONAI25`), upgrade/downgrade/cancellation, grace-period dunning, Stripe/sandbox webhook processing, PDF/JSON invoice ledger, and FinOps usage/entitlement overrides.

### 3.5 Business Profiles, Branches & Brand Assets (`business` — `52` OpenAPI operations)
- [`router.py`](../../apps/backend/app/modules/business/router.py)
- Multi-business management inside each tenant organization, brand kits (logos via S3 presign, primary/secondary hex colors, tone, tagline, SEO keywords), product/service catalog, industry/category taxonomies, business verification workflow, and multi-location branches (`BusinessLocation`) with 7-day `BusinessOperatingHours` and `BusinessSpecialHours`.

### 3.6 Omnichannel Integrations Hub (`integrations` — `337` OpenAPI operations across 10 providers)
Centralized OAuth 2.0 PKCE + AES-256-GCM TokenVault (`services.py`), deterministic `SandboxMockAdapter`, signed webhook verifier (`X-Hub-Signature-256` / HMAC + replay protection), account discovery, location/business mapping, adaptive sync, and explicit HTTP `422 UNSUPPORTED_PROVIDER_OPERATION` capability guards across all 10 networks:

| Provider Sub-Module | Route Prefix | Verified Scope & Key Capabilities |
| :--- | :--- | :--- |
| **Core Hub (`integrations`)** | `/api/v1/integrations` | Provider capability catalog (`27` ops), centralized tenant connection status (`overview`), OAuth state/PKCE orchestration, webhook ingest, and token refresh. |
| **Google Business Profile (`gbp`)** | `/api/v1/integrations/google-business-profile` | `25` ops: Location discovery & mapping, local posts (standard/event/offer), Q&A management, Pub/Sub webhook handler, review sync, owner reply (blocks customer review deletion with HTTP 422). |
| **Meta (`meta`)** | `/api/v1/integrations/meta` | `30` ops: Facebook Pages + Instagram Professional discovery, single/carousel media container polling (`status_code == FINISHED`), insights/comments sync, Messenger/IG DM hooks (blocks personal FB profile posting with HTTP 422). |
| **LinkedIn (`linkedin`)** | `/api/v1/integrations/linkedin` | `27` ops: Organization Page discovery, organic URN publishing, comment/reaction sync, organization follower/share statistics. |
| **X / Twitter (`x`)** | `/api/v1/integrations/x` | `38` ops: OAuth 2.0 PKCE + Bring-Your-Own-Key (`BYOK`) encrypted credential support, single & multi-tweet threads, engagement metrics, adaptive sync protecting rate quotas. |
| **YouTube (`youtube`)** | `/api/v1/integrations/youtube` | `51` ops: Channel discovery, resumable S3-to-YouTube video upload staging, playlists, Shorts/long-form metadata, comment moderation, analytics. |
| **Pinterest (`pinterest`)** | `/api/v1/integrations/pinterest` | `39` ops: Board CRUD, S3 image/video pin staging, organic pins, conversion/analytics insights (explicit HTTP 422 for DMs). |
| **WhatsApp Business (`whatsapp`)** | `/api/v1/integrations/whatsapp` | `37` ops: Embedded Signup & System User onboarding, WABA & phone number PIN registration, business profile editing, Meta template sync/creation, opt-in CRM contacts, 24h CSW vs template guard, two-phase prepaid USD wallet billing, broadcast campaigns. |
| **Google Ads (`google_ads`)** | `/api/v1/integrations/google-ads` | `33` ops: MCC & customer account discovery, single-currency GAQL campaign/ad group/ad reporting, budget caps, paused-default ad campaign CRUD with spend confirmation gates. |
| **Google Analytics 4 (`google_analytics`)** | `/api/v1/integrations/google-analytics` | `30` ops: GA4 Property discovery & website mapping, traffic/acquisition/conversion/landing-page Data API reports, key event attribution. |

### 3.7 AI Creative Studio (`ai_engine` — `41` OpenAPI operations, `15` ORM models)
- [`router.py`](../../apps/backend/app/modules/ai_engine/router.py)
- Multi-provider AI routing with failover hierarchy (**Gemini 1.5 Pro -> OpenAI GPT-4o -> Claude 3.5 Sonnet -> Sandbox deterministic fallback**), admin-governed provider vault, two-phase FinOps token reservation/settlement, brand voice profiles (`PROFESSIONAL`, `FRIENDLY`, `CONVERSATIONAL`, `PREMIUM`, `LUXURY`, `EDUCATIONAL`, `PROMOTIONAL`, `INFORMATIVE`), confidential prompt versioning/rollback, folder organization, platform-constrained copy generation & multi-variant refinement, photorealistic creative image generation with C2PA provenance metadata (`AiMediaAsset`), and video production briefs.

### 3.8 Content Calendar & Omnichannel Publishing Scheduler (`publishing` — `25` OpenAPI operations, `6` ORM models)
- [`router.py`](../../apps/backend/app/modules/publishing/router.py)
- Unified month/week/day/agenda calendar view merging scheduled posts with channel items, IANA timezone + DST fold (`dst_fold` 0/1) UTC normalization, S3 presigned media upload & AI media import, per-platform payload overrides & character-limit pre-flight checks (`validators.py`), fail-closed Approval Gatekeeper check before live scheduling/publishing, Redis target locks, exponential jittered retries, ambiguous external state reconciliation, and immutable audit logs.

### 3.9 Content Approval Workflows & Collaboration (`approvals` — `33` OpenAPI operations, `10` ORM models)
- [`router.py`](../../apps/backend/app/modules/approvals/router.py)
- Multi-stage sequential/parallel/conditional approval workflow builder, starter templates, non-chaining temporary delegations, 8-category task inbox, bulk approval decisions, `ContentScheduleRevision` side-by-side diffs & rollback, threaded `@mention` review comments, Celery Beat SLA reminders/reassignment, and automatic approval invalidation on edits across publishing targets, AI copy, Inbox replies, and Campaigns.

### 3.10 Unified Social Inbox & Customer Engagement (`inbox` — `28` OpenAPI operations, `12` ORM models)
- [`router.py`](../../apps/backend/app/modules/inbox/router.py)
- Normalized cross-channel thread & review queue covering GBP, Meta (FB/IG comments/reviews/scoped DMs), LinkedIn, X, YouTube, and WhatsApp; primary-contact identity linking, custom labels & shared saved views, segregated internal team notes, AI reply/summarize/translate/tone drafts (`DRAFT_READY`, zero autonomous sending), business-hours SLA policies + Celery Beat escalation, reputation analytics, and Prompt 29 governed reply approvals.

### 3.11 Campaign Management & Marketing Orchestration (`campaigns` — `27` OpenAPI operations, `13` ORM models)
- [`router.py`](../../apps/backend/app/modules/campaigns/router.py)
- Unified multi-channel campaign orchestration bridging organic posts, paid Google Ads, and WhatsApp broadcasts under an **11-state guarded lifecycle** (`DRAFT`, `PLANNED`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, `ACTIVE`, `PAUSED`, `COMPLETED`, `CANCELLED`, `ARCHIVED`, `FAILED`), blocking live launch when required approvals or channels are missing.
- Server-side paginated directory (`page_size` `10`/`20`/`50`/`100`, allowlist sort), 6-step orchestration wizard state, creative/schedule/template asset linking, budget & channel allocation tracker with deduplicated 80%/100% spend alerts, SSRF-checked UTM builder, consent-enforced `inbox_contacts`/`whatsapp_contacts` audience builder, cross-channel KPI aggregation & sync, team tasks/comments, and CSV/JSON exports.

### 3.12 Enterprise Release Governance & Control Plane (`platform_ops` — `31` OpenAPI operations, `11` ORM models)
- [`router.py`](../../apps/backend/app/modules/platform_ops/router.py) & [`analyzer.py`](../../apps/backend/app/modules/platform_ops/analyzer.py)
- Tracks `DEV` / `QA` / `PROD` environments, release manifests, Change Impact Analysis (`analyzer.py` mapping file diffs & Alembic migrations to required test suites and rollback plans), approval-gated `DEV -> QA -> PROD` promotion workflow (`RELEASE_APPROVE_QA`, `RELEASE_APPROVE_PROD`), deployment execution & rollback logs, pre-deploy backup verification, test run evidence ingestion, monitoring alerts, feature flags per environment, immutable platform audit logs, and tenant support ticket triage (`/api/v1/support/tickets` + `/api/v1/platform/admin/support-tickets`).

---

## 4. Frontend Applications & Shared Packages

### 4.1 Platform Administration Console (`apps/web-admin` — Port `3000`)
Protected by `AdminAuthGate.tsx` (platform admin JWT + role check) and branded per SocionAI platform guidelines (`BrandLogo`, `EnvironmentBanner`, `ThemeToggle`):

| Navigation Tab / Panel | File | Functionality |
| :--- | :--- | :--- |
| **Overview** | [`AdminOverviewPanel.tsx`](../../apps/web-admin/src/components/AdminOverviewPanel.tsx) | Cross-platform KPI summary, environment health cards, quick links into Control Center panels. |
| **Health & Jobs** | [`HealthAndJobsPanel.tsx`](../../apps/web-admin/src/components/HealthAndJobsPanel.tsx) | Live Postgres/Redis/S3/Celery worker readiness probes and sample background task tester. |
| **Release Governance** | [`AdminReleaseGovernancePanel.tsx`](../../apps/web-admin/src/components/AdminReleaseGovernancePanel.tsx) | Environment lock toggles, Change Impact Analyzer, release creation, QA/PROD approval gates, pre-deploy backup verification, and rollback actions. |
| **Ops Telemetry** | [`AdminOpsTelemetryPanel.tsx`](../../apps/web-admin/src/components/AdminOpsTelemetryPanel.tsx) | Platform monitoring alerts (acknowledge/resolve), deployment & test run feeds, per-environment feature flags, support ticket triage, and audit logs. |
| **Organizations** | [`AdminOrganizationsPanel.tsx`](../../apps/web-admin/src/components/AdminOrganizationsPanel.tsx) | Server-paginated (`DataTable`) directory of all tenant organizations with status, plan, suspension/override controls. |
| **Billing** | [`AdminBillingPanel.tsx`](../../apps/web-admin/src/components/AdminBillingPanel.tsx) | Plan management, coupon issuance, entitlement overrides, and subscription ledger inspection. |
| **Taxonomy & Business** | [`AdminTaxonomyBusinessPanel.tsx`](../../apps/web-admin/src/components/AdminTaxonomyBusinessPanel.tsx) | Global industries, categories, business verification approvals, and verification queue moderation. |
| **AI Governance** | [`AiGovernancePanel.tsx`](../../apps/web-admin/src/components/AiGovernancePanel.tsx) | Admin AI Provider Vault (encrypted API keys, priority/failover order), safety guardrails, token ledger & budget governance. |

### 4.2 Customer & Agency Portal (`apps/web-customer` — Port `3001`)
Protected by `CustomerAuthGate.tsx` (login, registration, Forgot Password 2-step OTP recovery), persistent `EmailVerificationBanner.tsx` (DEV email OTP verification with Mailpit preview badge), and an active Organization Switcher (`customer-org-switcher`):

| Group | Tab ID | Primary Component(s) | Functionality |
| :--- | :--- | :--- | :--- |
| **Overview** | `dashboard` | `CustomerDashboardPanel` | Executive KPIs: active businesses, connected channels, upcoming posts, unread Inbox, campaign pacing. |
| **Overview** | `agency` | `AgencyDashboardPanel` | Agency portfolio switcher, pending/approved client access requests, employee delegation matrix. |
| **Overview** | `integrations` | `ConnectedAccountsHubPanel` | Unified status hub across all 10 providers with OAuth connect, sync triggers, and scope diagnostics. |
| **Workspace** | `businesses` | `BusinessesPanel` | Multi-business CRUD, brand kit customization, logo S3 upload, branch/hours editor, product catalog. |
| **Workspace** | `workspace` | `WorkspaceTeamPanel` | Team creation, member invites/RBAC, organization settings, audit log viewer. |
| **Studio & Ops** | `ai_studio` | `AiCreativeStudioPanel` | Brand voice manager, prompt template tests, copy generation/refinement/version restore, creative image generation & video briefs. |
| **Studio & Ops** | `campaigns` | `CampaignsWorkspacePanel`, `CampaignWizardModal`, `CampaignDetailView` | Paginated/filtered Campaign Hub, 6-step orchestration wizard, budget/UTM/audience/task/comment/analytics workspace, CSV/JSON export. |
| **Studio & Ops** | `calendar` | `ContentCalendarPanel`, `PublishingComposerModal`, `PublishingEventDrawer`, `PublishingQueueView`, `PublishingHistoryView`, `PublishingNotificationsBar` | Month/week/day/agenda calendar, multi-network composer with preflight checks, live target retry queue, and delivery history. |
| **Studio & Ops** | `approvals` | `ApprovalsPanel`, `WorkflowBuilderView`, `DelegationsView`, `ContentReviewDrawer` | Approval task queues, drag/reorder stage workflow builder, delegation calendar, side-by-side revision diff & inline `@mention` comments. |
| **Studio & Ops** | `inbox` | `UnifiedInboxPanel`, `InboxQueueRail`, `InboxThreadWorkspace`, `InboxContextInspector`, `ReviewsReputationView` | 3-panel omnichannel inbox, AI draft/summarize/translate assist, internal notes, business-hours SLA timers, saved replies, and reputation dashboard. |
| **Channels** | `gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp` | `GoogleBusinessPanel`, `MetaSocialPanel`, `LinkedInSocialPanel`, `XSocialPanel`, `YouTubePanel`, `PinterestPanel`, `WhatsAppPanel` | Channel-native studios: GBP posts/Q&A/reviews, Meta pages/IG containers, LinkedIn posts/stats, X threads/BYOK, YouTube uploads/playlists, Pinterest boards/pins, WhatsApp templates/wallet/contacts/broadcasts. |
| **Analytics & Growth** | `google_ads`, `google_analytics` | `GoogleAdsPanel`, `GoogleAnalyticsPanel` | Google Ads account mapping, campaign/budget creation & GAQL metrics; GA4 property mapping, traffic & conversion analytics. |
| **Account** | `billing`, `support` | `BillingUsagePanel`, `CustomerReportsAndSupportPanel` | Plan checkout/coupon upgrades, quota usage meters, invoices; cross-module CSV/JSON exports & diagnostic support ticket portal. |

### 4.3 Mobile Companion App (`apps/mobile` — React Native + Expo SDK 58)
File-based routing under `apps/mobile/app/` styled with NativeWind, backed by Zustand session state (`session.ts`), strict `apiClient.ts`, and `EnvironmentPill.tsx`:
- `(auth)/login.tsx`: Tenant login and environment tier display.
- `(tabs)/index.tsx`: Executive snapshot of unread Inbox, pending approvals, and active campaigns.
- `(tabs)/campaigns.tsx`: Mobile Campaign Directory with status filtering, detail KPIs, pause/resume/submit transitions, and budget utilization meters.
- `(tabs)/creative.tsx`: Mobile AI Creative Studio & Brand Assets gallery/prompt runner.
- `(tabs)/approvals.tsx`: Swipe/tap review queue for pending publishing schedules and campaigns (`Approve` / `Request Revision` / `Reject`).
- `(tabs)/inbox.tsx`: Priority customer threads and quick operator replies.
- `(tabs)/calendar.tsx`: Upcoming scheduled posts timeline across connected networks.
- `(tabs)/crm.tsx`: Mobile CRM contacts, leads, pipeline stages, and follow-up tasks.
- `(tabs)/seo.tsx`: Mobile SEO & SMO site audits, tracked keywords, and alerts.
- `(tabs)/analytics.tsx`: Mobile cross-channel BI analytics summary.
- `automations/index.tsx`: Mobile workflow automations status and run viewer.
- `(tabs)/accounts.tsx`: Organization switcher, connection health summary, and sign-out controls.

### 4.4 Shared Workspace Packages (`packages/`)
- **`@socion/ui` ([`packages/ui/src/index.ts`](../../packages/ui/src/index.ts)):**
  - **Components:** `BrandLogo`, `ConfirmDialog`, `DataTable` (`Pagination`, `PageSizeSelector`, `TableToolbar`), `EnvironmentBanner`, `FilterControls` (`SearchInput`, `FilterBar`, `FilterDropdown`, `DateRangeFilter`, `MultiSelectFilter`, `ActiveFilterChips`), `FormPrimitives` (`FormField`, `FormErrorBanner`, `FormSubmitButton`, `UnsavedChangesBanner`), `LazyMedia` (`LazyImage`, `InfiniteScroll`), `LoadingStates` (`LoadingSpinner`, `SkeletonLoader`, `TableSkeleton`, `PageLoader`, `EmptyState`, `ErrorState`), `PulseCard`, `StatusBadge`, `ThemeToggle`, `apiRequest`/`ApiClient`.
  - **Hooks ([`packages/ui/src/hooks/index.ts`](../../packages/ui/src/hooks/index.ts)):** `useDebouncedSearch`, `usePagination`, `useFilters`, `useSorting`, `useTableState`, `usePaginatedQuery`, `useInfiniteQuery`, `useLazyLoad`, `useUnsavedChangesWarning`.
- **`@socion/ts-types` ([`packages/ts-types/src/index.ts`](../../packages/ts-types/src/index.ts)):** Strictly typed TypeScript DTO contracts synchronized across backend OpenAPI schemas, `web-admin`, `web-customer`, and `mobile`.
- **`@socion/config` ([`packages/config/package.json`](../../packages/config/package.json)):** Shared strict `tsconfig.nextjs.json`, `tsconfig.library.json`, and `eslint.library.mjs` configurations.

---

## 5. Operator CLI (`enterprise.ps1`) & Seeded DEV Demo Accounts

Root PowerShell orchestrator [`enterprise.ps1`](../../enterprise.ps1) automates environment lifecycle (`up`, `down`, `seed`, `test`, `e2e`, `validate`, `build`, `promote`, etc.) across Docker and local dev workflows. Running `.\enterprise.ps1 -Action seed` executes:
1. [`scripts/seed_default_accounts.py`](../../scripts/seed_default_accounts.py) — Seeds baseline organizations, 7 default login accounts, SaaS plans/features, coupons (`SOCIONAI25`), and business/provider taxonomies.
2. [`scripts/seed_dev_demo_data.py`](../../scripts/seed_dev_demo_data.py) — Idempotently populates rich DEV-only Sandbox data across subscriptions, teams, agency client delegation, 2 multi-location businesses + brand kit + operating hours + products, all 10 integration providers, AI brand voices/copy/image assets, approval workflow + delegation, publishing schedules (`APPROVED/SCHEDULED`, `PENDING_APPROVAL`, `DRAFT`), Inbox SLA + saved replies + synced threads + internal note + AI reply draft, 3 campaigns (`ACTIVE` w/ budget pacing + UTM + attached audience + synced metrics + tasks + comment, `DRAFT`, `COMPLETED`), DEV feature flags, monitoring health alert, and sample support ticket.

> **Safety Guardrail:** Both seeders refuse execution if `ENVIRONMENT == "production"` and never dispatch calls to external SaaS APIs (`SandboxMockAdapter`).

| Role | Organization | Email | Password | Portal / App |
| :--- | :--- | :--- | :--- | :--- |
| Platform Super Admin | *(Platform Plane)* | `admin@socionai.example.com` | `AdminPass123!` | `http://localhost:3000` (`apps/web-admin`) |
| Tenant Owner | `SocionAI Demo Retail Group` | `owner@socionai.example.com` | `OwnerPass123!` | `http://localhost:3001` & `apps/mobile` |
| Tenant Admin | `SocionAI Demo Retail Group` | `orgadmin@socionai.example.com` | `OrgAdminPass123!` | `http://localhost:3001` & `apps/mobile` |
| Tenant Member | `SocionAI Demo Retail Group` | `member@socionai.example.com` | `MemberPass123!` | `http://localhost:3001` & `apps/mobile` |
| Collaborator | `SocionAI Demo Retail Group` | `collaborator@socionai.example.com` | `CollabPass123!` | `http://localhost:3001` & `apps/mobile` |
| Viewer | `SocionAI Demo Retail Group` | `viewer@socionai.example.com` | `ViewerPass123!` | `http://localhost:3001` & `apps/mobile` |
| Partner Agency Owner | `SocionAI Partner Agency` (`AGENCY`) | `agency@socionai.example.com` | `AgencyPass123!` | `http://localhost:3001` & `apps/mobile` |
