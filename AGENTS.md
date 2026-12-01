# AGENTS.md — Universal AI Engineering Charter & Operating Standard

## Active product and version directives

- Product-facing identity is **GBS AI**. Preserve tenant branding and internal
  package/API compatibility identifiers while sharing tokens and components.
- Use latest stable software verified from official maintainers. This user
  instruction supersedes historical Python 3.12, Node.js 22 and framework version
  examples below. Record compatibility blockers; do not call an older installed
  version latest or count a preview as stable.
- Operational scripts and Compose changes require automated regression checks,
  syntax checks of every Git-visible PowerShell script, explicit environment
  configuration checks, and disposable DEV runtime verification. Syntax alone
  does not prove startup. Preserve existing services and volumes; QA/PROD runtime
  actions still require explicit approval.
- Prompt 33 evidence must identify environment, commit, workspace and run.
  Historical reports are discovery inputs, not current verification. Read
  [the audit guide](docs/project-management/PROMPT_33_AUDIT.md).
- Marketing Automation remains gated on resolution and verification of critical
  audit findings. QA and PROD still require separate explicit approval.

> **Target Systems:** Google Antigravity IDE, OpenAI Codex, Gemini CLI, Claude Code, Cursor, and Agent Skills-compatible tools.  
> **Repository:** Enterprise AI Business Growth & Marketing Automation Platform  
> **Architecture Model:** Polyglot Monorepo & In-Process Modular Monolith  
> **Tenancy Model:** Option C — Dual Internal Enterprise + Commercial Multi-Tenant SaaS + Sandbox Mode  
> **Authority Level:** Mandatory Permanent Operating Instruction (Universal Precedence)  

---

## 1. Prime Directive & Mandatory Development Rules

All AI coding agents operating within this repository must adhere unconditionally to the **Universal Engineering Governance Lifecycle**:

```text
DIAGNOSE  ───►  PLAN  ───►  CONFIRM  ───►  EXECUTE  ───►  TEST  ───►  VALIDATE
```

### 1.1 The Absolute Governance Rule
> **NO AGENT MAY MODIFY APPLICATION OR PROJECT CODE BEFORE DIAGNOSING THE TASK, CREATING A DETAILED IMPLEMENTATION PLAN, PRESENTING THAT PLAN TO THE USER, AND RECEIVING EXPLICIT USER CONFIRMATION.**

### 1.2 Mandatory Operational Laws
1. **Inspect Before Modifying:** Always inspect existing code, schemas, and configurations before modifying them. Never assume a file or function is missing or broken without concrete evidence.
2. **Read Architecture First:** Always read the relevant architecture specifications in `docs/` before formulating implementation plans.
3. **Never Guess API Capabilities:** Third-party APIs (Google, Meta, LinkedIn, X, WhatsApp) must adhere strictly to verified contracts documented in `docs/integrations/`. Never promise or code unsupported operations (e.g. personal Facebook profile posting or direct GBP review deletion).
4. **Never Invent Commands or Options:** Use verified CLI flags and package scripts. Never hallucinate package manager flags, npm script names, or configuration options.
5. **Zero Secrets in Code:** Never commit or log raw API keys, OAuth secrets, private keys, or passwords. All secrets must be loaded via environment variables and encrypted at rest with AES-256-GCM.
6. **Never Bypass Tenant Isolation:** Every tenant-scoped database table must enforce PostgreSQL Row-Level Security (RLS) with `tenant_id`. Never write a query that circumvents tenant boundaries.
7. **No Unauthorized Side Effects:** In Demo/Sandbox and test environments, social media adapters MUST NEVER hit live external APIs.
8. **Never Claim Unverified Success:** Never claim a task or feature is complete without executing automated tests, type checks, and linting, and reporting the verifiable terminal execution output.
9. **Preserve Valid Existing Work:** Never silently delete, overwrite, or refactor working code or established business logic without an approved requirement.
10. **Zero Unnecessary Dependencies:** Never add external libraries or microservices when standard library utilities or existing modular packages fulfill the requirement.
11. **Document Architectural Deviations:** Any change to database schemas, APIs, or service contracts must be accompanied by an Architecture Decision Record (ADR) in `docs/adr/`.
12. **Continuous Status Tracking:** Always update `docs/project-management/IMPLEMENTATION_STATUS.md` upon completing milestones.
13. **Console Cleanliness & Spell Check Gate (cSpell):** After completing code changes and prior to executing test suites or requesting review, all console problems (including unhandled warnings, deprecations, syntax noise, and linter alerts) must be removed. Run spell check across modified files, resolve genuine spelling errors, and register all legitimate technical, framework, or domain-specific unknown words in `cspell.json`.
14. **Three-Environment Separation (DEV / QA / PROD):** `DEV` (`development`), `QA` (`qa`), and `PROD` (`production`) must remain strictly separated across databases, Redis brokers, S3 buckets, encryption keys, OAuth clients, billing keys, and AI credentials (`docs/deployment/ENVIRONMENT_MATRIX.md`). Cross-environment contamination is prohibited and enforced by startup guards in `apps/backend/app/core/config.py`.
15. **CI/CD & Approval-Controlled Promotion Gate:** No release may promote to `PROD` directly from `DEV` or without passing automated CI checks, Change Impact Analysis (`app/modules/platform_ops/analyzer.py`), QA verification, explicit `RELEASE_APPROVE_PROD` approval, and a verified pre-deploy database backup when migrations are present (`docs/deployment/CI_CD_AND_RELEASE_GOVERNANCE.md`).
16. **Reusable Primitives & Shared Standards:** Collections requiring pagination, filtering, sorting, loading, or lazy-loading must reuse shared backend (`app/common/pagination.py`) and frontend (`@damco/ui` components/hooks) primitives, plus the common `EmailService` and `EmailOtpChallenge` infrastructure rather than building module-specific copies.
17. **AI Token & Credit Efficiency:** Use targeted searches (excluding `node_modules`, `.next`, `dist`, `build`, `.venv`, and generated artifacts), read existing docs/code selectively once per task, modify only necessary files, never print full files into chat, and avoid redundant subagent/discovery loops — without ever skipping security, testing, or correctness checks.

---

## 2. Product Overview & Vision

The platform is an enterprise-grade omnichannel marketing automation command center designed to unify digital presence, customer reputation, and generative AI operations across 10+ major networks:
- **Search & Local SEO:** Google Business Profile, Google Ads, Google Analytics (GA4).
- **Social Media:** Meta (Facebook Pages & Instagram Professional), LinkedIn (Organization & Personal), X (Twitter), YouTube, Pinterest.
- **Customer Messaging:** WhatsApp Business Cloud API.
- **Generative AI:** Brand-governed multi-variant copy generation, photorealistic image creation, video generation briefs, and automated review reply drafting.
- **Core Product Documentation:** Refer to [`docs/product/PRODUCT_VISION.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRODUCT_VISION.md) and [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md).

---

## 3. Business Model: Option C Architecture

The platform operates under **Option C**, supporting three operational configurations from a single unified codebase:
1. **Internal Enterprise Mode:** Single-tenant enterprise deployment with corporate SAML/Okta SSO, department-level RBAC, and dedicated audit pipelines.
2. **Commercial Multi-Tenant SaaS:** Multi-tenant shared infrastructure with PostgreSQL Row-Level Security (RLS), Stripe subscription management, and granular usage metering.
3. **Demo / Sandbox Mode:** Deterministic mock adapters (`SandboxMockAdapter`) providing instant simulation of all social publishing, review replies, and metrics with zero third-party API costs.
- **Reference:** [`docs/product/BUSINESS_MODEL.md`](file:///d:/scratch/Social_Media_Tool/docs/product/BUSINESS_MODEL.md).

---

## 4. Application Architecture

To balance delivery velocity with enterprise maintainability, the system is designed as an **In-Process Modular Monolith** paired with **asynchronous Celery worker queues**:

```mermaid
flowchart TD
    subgraph Clients["Presentation Layer (Portals & Clients)"]
        WEB_A["Admin Web App (Next.js 15 App Router)"]
        WEB_C["Customer & Agency Web App (Next.js 15)"]
        MOB["Mobile App (React Native Expo SDK 52)"]
    end

    subgraph Gateway["API Gateway & Middleware"]
        FASTAPI["FastAPI Modular Monolith<br/>Tenant Context Middleware | JWT Guard | Rate Limiter"]
    end

    subgraph Modules["Modular Monolith Core (apps/backend/app/modules/)"]
        M_TENANT["tenancy"]
        M_ID["identity"]
        M_CHAN["integrations"]
        M_AI["ai_engine"]
        M_PUB["publishing"]
        M_APP["approvals"]
        M_INB["inbox"]
        M_CAMP["campaigns"]
        M_BILL["billing"]
        M_OPS["platform_ops"]
    end

    subgraph Storage["Data & Cache Tier"]
        PGBOUNCER["PgBouncer Connection Pooler"]
        POSTGRES[("PostgreSQL 16 (RLS + pgvector)")]
        REDIS[("Redis 7 (Broker + Session Cache)")]
        S3[("S3 / MinIO Object Storage")]
    end

    subgraph Workers["Distributed Processing Tier"]
        CELERY["Celery Distributed Workers<br/>(publishing, ai_generation, sync, webhooks)"]
        BEAT["Celery Beat Scheduler (Redlock Leader Election)"]
    end

    Clients --> FASTAPI
    FASTAPI --> Modules
    Modules --> PGBOUNCER --> POSTGRES
    Modules --> REDIS
    Modules --> CELERY
    BEAT --> REDIS
    CELERY --> PGBOUNCER
    CELERY --> S3
```

- **Module Boundary Law:** Modules in `apps/backend/app/modules/` must never directly query internal tables of other modules. Inter-module communication must use public service methods or domain events.
- **Reference:** [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md) and [`docs/product/MODULE_CATALOG.md`](file:///d:/scratch/Social_Media_Tool/docs/product/MODULE_CATALOG.md).

---

## 5. Technology Stack Standards

| Architectural Layer | Standard Technology | Version / Rule |
| :--- | :--- | :--- |
| **Backend API Framework** | Python + FastAPI | Python 3.12 managed via `uv`. Pydantic v2 for validation. |
| **Database Engine** | PostgreSQL 16 | Row-Level Security (RLS) enabled + `pgvector` extension. |
| **ORM & Migrations** | SQLAlchemy 2.0 + Alembic | Full async engine (`asyncpg`). Typed declarative models (`Mapped[...]`). |
| **Connection Pooling** | PgBouncer | Transaction pooling mode to prevent connection exhaustion. |
| **Task Queue & Cache** | Celery + Redis | Redis 7.2 broker. Isolated worker queues (`publishing`, `ai_gen`, `sync`). |
| **Web Applications** | Next.js 15 + React 19 | TypeScript strict mode, App Router (`src/app/`), Tailwind CSS v4. |
| **Mobile Client** | React Native + Expo | Expo SDK 52+, Expo Router, NativeWind (Tailwind parity). |
| **JS/TS Monorepo** | pnpm 11+ & Turborepo | Isolated dependency trees, intelligent build artifact caching. |

---

## 6. Repository Structure

```text
Social_Media_Tool/
├── .agents/                 # AI Agent Skills, Rules, Hooks, and MCP configs
│   ├── rules/               # Hierarchical project rules
│   ├── skills/              # Open Agent Skills (project-orchestrator, guidelines)
│   ├── hooks/               # Lifecycle execution hooks (hooks.json)
│   └── mcp/                 # Model Context Protocol configs (mcp_config.json)
├── AGENTS.md                # This master charter
├── GEMINI.md                # Gemini CLI & Antigravity entry point
├── apps/
│   ├── backend/             # Python + FastAPI + SQLAlchemy 2.0 + Celery
│   ├── web-admin/           # Next.js 15 (Platform Administration Console)
│   ├── web-customer/        # Next.js 15 (Customer & Agency Portal)
│   └── mobile/              # React Native Expo SDK 52 (iOS & Android)
├── packages/
│   ├── ui/                  # Shared UI components & design system (Tailwind + shadcn)
│   ├── ts-types/            # Shared TypeScript DTOs generated from FastAPI OpenAPI
│   └── config/              # Shared ESLint, Prettier, and TypeScript configurations
├── infrastructure/
│   ├── docker/              # Docker Compose (PostgreSQL 16, Redis 7, PgBouncer, MinIO)
│   └── scripts/             # Local dev setup and database seed scripts
└── docs/                    # 40 Architectural specifications, ADRs, and ARB reviews
    ├── product/             # PRD, Vision, Business Model, Personas, Journeys
    ├── architecture/        # SAD, Tenancy, App Architecture, API, Integrations, ADRs
    ├── database/            # Database Design, Data Dictionary, Data Retention
    ├── ai/                  # Orchestration, Providers, FinOps, Content Generation
    ├── integrations/        # GBP, Meta, LinkedIn, X, WhatsApp, Ads, Analytics
    ├── security/            # Security Architecture, AuthN/AuthZ, Security Review
    ├── compliance/          # Compliance Register, Privacy, Compliance Review
    ├── testing/             # Testing Strategy & Quality Gates
    ├── deployment/          # Deployment Architecture, Environment Matrix
    └── project-management/  # Roadmap, Implementation Status, Risks, Demo Plan
```

---

## 7. Documentation Hierarchy & Precedence

When resolving requirements or architectural patterns, adhere to this strict precedence hierarchy:

```text
1. Active Session User Directives (Highest Authority)
   └── 2. Master AI Engineering Charter (AGENTS.md)
       └── 3. Architecture Review Board Findings (docs/architecture/RECOMMENDATIONS.md)
           └── 4. System Architecture Document (docs/architecture/SAD.md)
               └── 5. Product Requirements Document (docs/product/PRD.md)
                   └── 6. Domain Specifications (docs/*/*.md)
```

---

## 8. Development Methodology & Governance Lifecycle

Every task must progress systematically through the explicit state machine:

```text
[INSPECTING] ➔ [DIAGNOSING] ➔ [PLANNING] ➔ [AWAITING_CONFIRMATION] (STOP) ➔ [IMPLEMENTING] ➔ [CONSOLE_CLEANUP_&_CSPELL] ➔ [TESTING] ➔ [VALIDATING] ➔ [COMPLETED]
```

1. **Diagnosis:** Inspect existing files, configuration, schemas, and dependencies.
2. **Plan:** Formulate an explicit, step-by-step milestone plan detailing files to create/modify, schema changes, and test commands.
3. **Stop & Await Confirmation:** Present the plan to the user. **Do not write code until the user explicitly confirms.**
4. **Implementation:** Follow the confirmed plan incrementally without introducing speculative abstractions.
5. **Console Cleanliness & Spell Check (cSpell):** Prior to running automated tests, eliminate all console errors, warnings, and deprecation notices. Run `npx cspell lint` on affected files, resolve spelling errors, and add unknown domain words to `cspell.json`.
6. **Testing & Validation:** Execute unit tests, integration tests, type checks, and linting. Report verifiable test output.

---

## 9. Coding Standards

### 9.1 Python & FastAPI Backend
- **Type Annotations:** 100% type hints on all function signatures and return types. Use `typing` / Python 3.12 native union syntax (`X | None`).
- **Validation:** Use Pydantic v2 `BaseModel` with strict typing for all API DTOs.
- **SQLAlchemy 2.0:** Use `Mapped[...]` and `mapped_column(...)` declarative mapping syntax.
- **Async Execution:** Use asynchronous database sessions (`AsyncSession`). Never execute blocking synchronous I/O or sleep calls inside async route handlers; delegate to Celery or `asyncio.to_thread`.
- **Linting & Formatting:** Enforce `ruff check` and `ruff format`.

### 9.2 TypeScript, Next.js & React
- **Strict Typing:** TypeScript strict mode enabled (`"strict": true`). Prohibit `any`; use `unknown` with type narrowing.
- **Server Components:** Default to React Server Components (RSC) for data fetching. Use `'use client'` only for interactive client state.
- **State Management:** Use TanStack Query (`@tanstack/react-query`) for remote server state; use Zustand for local UI state.
- **Design System:** Use Tailwind CSS with headless shadcn/ui (Radix primitives). Support light and dark modes with WCAG AA contrast.

### 9.3 Mobile (React Native + Expo)
- **Routing:** Use Expo Router file-based navigation in `apps/mobile/app/`.
- **Styling:** Use NativeWind for Tailwind styling parity with web portals.
- **Media Uploads:** Never stream large media files through FastAPI; request pre-signed S3 URLs (`POST /api/v1/media/presign-upload`) and upload directly to S3.

---

## 10. Database Standards & Migration Safety

1. **Alembic Expand-and-Contract Migrations:** All schema changes must have verified `upgrade()` and `downgrade()` methods. Never alter column types or drop tables in a single destructive step.
2. **Zero Accidental Data Loss:** Permanent prohibition against unconstrained `DELETE`, `DROP TABLE`, or `TRUNCATE`.
3. **Foreign Keys & B-Tree Indexes:** Every foreign key must have an accompanying b-tree index. Composite indexes on `(tenant_id, created_at DESC)` are mandatory on all tenant tables.
4. **Connection Pool Reset Hook:** Because asyncpg connections are pooled, all connection checkout/checkin lifecycles must execute `DISCARD ALL` or `RESET ALL` to eliminate dirty session variables.
5. **Intermediate Pooling:** PgBouncer must be deployed between application pods and PostgreSQL in `transaction` mode.

---

## 11. API & Contract Standards

1. **RESTful Resource URIs:** Versioned endpoints under `/api/v1/`. Resource nouns in kebab-case plural (`/api/v1/publishing/posts`).
2. **Response Envelopes:** All responses return a standard envelope (`{ success: true, data: {...}, meta: {...} }`). Errors follow RFC 7807 (`{ success: false, error: { code, message, details } }`).
3. **Idempotency Keys:** All mutating endpoints (`POST /api/v1/publishing/posts`) require an `Idempotency-Key: <UUID>` header.
4. **Rate Limiting:** Enforced via Redis Token Bucket algorithm. Default: 120 req/min for authenticated endpoints; 5 req/min for public auth endpoints.

---

## 12. Multi-Tenancy & Tenant Isolation Requirements

1. **PostgreSQL Row-Level Security (RLS):** All tenant tables must have `tenant_id: UUID` and RLS enabled:
   ```sql
   ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;
   ALTER TABLE <table_name> FORCE ROW LEVEL SECURITY;
   CREATE POLICY tenant_isolation_policy ON <table_name>
       FOR ALL USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
   ```
2. **Middleware Context Injection:** FastAPI middleware extracts `tenant_id` from the verified JWT and executes `SET LOCAL app.current_tenant_id = :tenant_id` on the transaction.
3. **Enterprise Dedicated Routing:** For large enterprise tenants, the connection router must dynamically resolve the tenant connection string to a dedicated physical schema or database instance.

---

## 13. Security & Cryptographic Requirements

1. **OAuth Token Encryption:** All third-party access and refresh tokens (GBP, Meta, LinkedIn, X, WhatsApp) must be encrypted at rest using **AES-256-GCM**.
   - A unique 12-byte (96-bit) Initialization Vector (IV) must be generated for **every encryption call** (`os.urandom(12)`).
   - Ciphertext must be stored as `iv_bytes + ciphertext + auth_tag`. Static or reused IVs are strictly prohibited.
2. **SSRF Hardening:** All link scraping utilities must resolve DNS and reject private, loopback, and link-local IP addresses (RFC 1918/3927, `169.254.169.254`).
3. **Webhook Replay Prevention:** Incoming webhooks must validate HMAC signatures and reject payloads with timestamps older than 5 minutes.
4. **Authentication:** Passwords hashed with Argon2id. Client session tokens stored in `HttpOnly`, `Secure`, `SameSite=Strict` cookies.

---

## 14. Third-Party Integration Standards

1. **Unified Channel Adapter Port:** All social networks must implement the `ChannelAdapterPort` interface (`docs/architecture/INTEGRATION_ARCHITECTURE.md`).
2. **Google Business Profile:** Use Google Cloud Pub/Sub for review notifications. Local posts require verified locations; use `SandboxMockAdapter` for development.
3. **Meta (Facebook & Instagram):** Instagram video/carousel containers require asynchronous status polling (`status_code == 'FINISHED'`) before executing `media_publish`. Respect the 50 post/24hr ceiling.
4. **X (Twitter):** Bring-Your-Own-Key (BYOK) model for standard SaaS tiers to protect unit economics from \$5,000/mo API charges.
5. **WhatsApp Business:** Outbound marketing broadcasts require pre-approved Meta templates and a verified prepaid balance in the tenant wallet.

---

## 15. AI Development & FinOps Standards

1. **Two-Phase FinOps Token Settlement:**
   - *Phase 1 (Reserve):* Reserve estimated token budget in Redis prior to model dispatch.
   - *Phase 2 (Settle):* Update Redis and PostgreSQL ledgers using exact `usage.prompt_tokens` and `usage.completion_tokens` returned in the provider's HTTP payload.
2. **Multi-Model Fallback Hierarchy:** Gemini 1.5 Pro ➔ OpenAI GPT-4o ➔ Claude 3.5 Sonnet.
3. **EU AI Act C2PA Watermarking:** All generated images and videos must have cryptographic C2PA provenance metadata injected prior to publishing.
4. **Human-in-the-Loop Gate:** AI review replies for reviews under 3 stars require manual operator approval before dispatching.

---

## 16. Git & Version Control Standards

1. **Conventional Commits:** All commit messages must follow the format:
   - `feat: <description>`
   - `fix: <description>`
   - `docs: <description>`
   - `refactor: <description>`
   - `test: <description>`
   - `chore: <description>`
2. **Clean Working Tree:** Never leave untracked scratch files or commented-out dead code.
3. **Branch Protection:** Main branch (`main`) is protected. Direct force pushes (`git push -f`) are prohibited.

---

## 17. Documentation Maintenance Protocol

1. **Continuous Documentation Sync:** When introducing new endpoints, schemas, or architectural components, update the corresponding file in `docs/` in the same pull request.
2. **Track Implementation Progress:** Update `docs/project-management/IMPLEMENTATION_STATUS.md` upon completing any milestone.
3. **Record Architectural Decisions:** Record significant technical decisions in `docs/architecture/ARCHITECTURE_DECISIONS.md`.

---

## 18. Definition of Done (DoD)

A task, feature, or milestone is **ONLY** complete when all criteria are satisfied:

- [ ] **Architecture Aligned:** Implementation complies with `AGENTS.md` and `docs/architecture/SAD.md`.
- [ ] **Code Clean & Typed:** 100% type coverage with zero linter errors (`ruff check`, `pnpm lint`, `pnpm type-check`).
- [ ] **Multi-Tenancy Enforced:** RLS policy active and verified on all tenant-scoped database entities.
- [ ] **Security Verified:** Zero raw secrets; AES-256-GCM encryption with unique IVs; SSRF defenses active.
- [ ] **Console Cleanliness & Spell Check Verified:** Zero console errors or warnings (`pytest`, browser/node console), zero `cspell` issues, with all project-specific terminology recorded in `cspell.json`.
- [ ] **Automated Tests Passing:** Unit and integration tests written and passing (`pytest`, `vitest`). Real terminal execution output reported.
- [ ] **Documentation Synchronized:** Relevant `docs/` files and `IMPLEMENTATION_STATUS.md` updated.
- [ ] **Git Committed:** Changes committed with clean Conventional Commit messages on a clean working tree.

---

## 19. Reusable Query, UI, Email & OTP Standards

1. **Reusable Pagination, Filtering & Sorting:** Never build custom ad-hoc table pagination/sorting per module. Backend endpoints must use `app/common/pagination.py` (`ListQueryParams`, `PaginationMeta`, allowlist-validated `resolve_sort_expressions`, configurable `page_size` including `10`, `20`, `50`, `100`). Frontend screens must reuse `@damco/ui` components (`DataTable`, `Pagination`, `PageSizeSelector`, `TableToolbar`, `SearchInput`, `FilterBar`, `FilterDropdown`, `DateRangeFilter`, `MultiSelectFilter`, `ActiveFilterChips`, `LoadingSpinner`, `SkeletonLoader`, `TableSkeleton`, `PageLoader`, `EmptyState`, `ErrorState`, `LazyImage`, `InfiniteScroll`) and hooks (`usePagination`, `usePaginatedQuery`, `useTableState`, `useFilters`, `useDebouncedSearch`, `useSorting`, `useInfiniteQuery`, `useLazyLoad`).
2. **Unified Email & Local DEV Mail Capture:** All transactional emails route through `app/common/email.py` (`EMAIL_PROVIDER`, `SMTP_*` env vars). Local DEV uses the local SMTP capture inbox (`:1025` / web inbox `:8025`), managed natively on Windows via `enterprise.ps1` without requiring Docker, or optionally via Docker Compose `mailpit`.
3. **Email OTP Verification:** OTP challenges must generate CSPRNG codes (`secrets`), store only salted HMAC-SHA256 hashes (never plaintext OTPs in DB or logs), enforce short expiry, resend cooldown, max-attempt lockout, single-use consumption, and Redis rate limiting, and must be verified end-to-end against captured local DEV emails in automated tests.

---

## 20. AI Token & Credit Optimization Standards

1. **Repository Navigation:** Never repeatedly scan the entire repository. Exclude `node_modules`, `.next`, `dist`, `build`, `.venv`, `reports`, and lockfiles. Read relevant `.agents/skills/` and architecture specs once per task and locate symbols directly via targeted searches.
2. **Code Generation & Delegation:** Reuse existing shared packages and services; make minimal diff edits rather than rewriting files cleanly working; never spawn overlapping subagents on the same files; never dump full source files into chat.
3. **Zero Shortcuts on Correctness:** Token efficiency must never cause skipped repository audits, missing automated tests, relaxed tenant RLS checks, or undocumented security/API decisions.
