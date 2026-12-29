# AGENTS.md — Universal AI Engineering Charter & Operating Standard

## Active product and version directives

- Product-facing identity is **SocionAI**. Preserve tenant branding and internal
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

> **Target Systems:** Antigravity, Codex, Gemini CLI, Claude Code, Cursor, Agent Skills | **Repo:** Enterprise AI Business Growth & Marketing Automation (`SocionAI`) | **Architecture:** Polyglot Monorepo & Modular Monolith | **Tenancy:** Multi-Tenancy Architecture (Enterprise + Multi-Tenant SaaS + Sandbox)

---

## 1. Prime Directive & Mandatory Development Rules

```text
DIAGNOSE  ───►  PLAN  ───►  CONFIRM  ───►  EXECUTE  ───►  TEST  ───►  VALIDATE
```

### 1.1 The Absolute Governance Rule
> **NO AGENT MAY MODIFY APPLICATION OR PROJECT CODE BEFORE DIAGNOSING THE TASK, CREATING A DETAILED IMPLEMENTATION PLAN, PRESENTING THAT PLAN TO THE USER, AND RECEIVING EXPLICIT USER CONFIRMATION.**

### 1.2 Mandatory Operational Laws
1. **Inspect Before Modifying:** Inspect target code, schemas, and configs before editing; never assume missing/broken code without evidence.
2. **Read Architecture First:** Consult relevant `docs/` specs on demand via targeted search (`git grep -n` + bounded line ranges) before planning architectural changes.
3. **Never Guess API Capabilities:** Third-party APIs (Google, Meta, LinkedIn, X, WhatsApp) must strictly follow verified contracts in `docs/integrations/`.
4. **Never Invent Commands or Options:** Use verified CLI flags and package scripts only.
5. **Zero Secrets in Code:** Load secrets via env vars; encrypt stored OAuth tokens with AES-256-GCM (unique 12-byte IV).
6. **Never Bypass Tenant Isolation:** Enforce PostgreSQL RLS (`tenant_id`) on every tenant-scoped table.
7. **No Unauthorized Side Effects:** Demo/Sandbox and test environments MUST NEVER call live external social APIs.
8. **Never Claim Unverified Success:** Run automated tests, type checks, and lint after final edits and report verifiable terminal output.
9. **Preserve Valid Existing Work:** Never silently delete or overwrite working logic without an approved requirement.
10. **Zero Unnecessary Dependencies:** Reuse standard library and workspace packages before adding dependencies.
11. **Document Architectural Deviations:** Schema, API, or contract changes require an ADR in `docs/adr/`.
12. **Continuous Status Tracking:** Update `docs/project-management/IMPLEMENTATION_STATUS.md` upon completing milestones.
13. **Console Cleanliness, Responsive UI & Spell Check (`cspell`):** Eliminate console warnings/errors/deprecations before testing; run `npx cspell lint` (or `pnpm cspell`) on modified files and register valid domain words in `cspell.json`; verify UI changes across Portrait/Landscape viewports + mobile/footer menus (`ui-responsiveness-qa`, `tests/e2e/playwright/responsive-layout.spec.ts`) using **only this repo's `brand-guidelines` and local tokens**.
14. **Three-Environment Separation (`DEV`/`QA`/`PROD`):** Keep DBs, Redis, S3, keys, OAuth clients, billing, and AI credentials strictly separated (`docs/deployment/ENVIRONMENT_MATRIX.md`, startup guards in `apps/backend/app/core/config.py`).
15. **CI/CD & Approval-Controlled Promotion Gate:** Never promote `DEV -> PROD` directly; require passing CI, Change Impact Analysis (`app/modules/platform_ops/analyzer.py`), QA verification, explicit `RELEASE_APPROVE_PROD`, and verified pre-deploy DB backups for migrations (`docs/deployment/CI_CD_AND_RELEASE_GOVERNANCE.md`).
16. **Reusable Primitives & Shared Standards:** Reuse `app/common/pagination.py`, `@socion/ui` table/filter/loading components & hooks, `app/common/email.py`, and `EmailOtpChallenge` rather than duplicating per module.
17. **Mandatory Always-On Skills (`find-skills` + `ai-credit-optimizer`):** Every session and task MUST always load and apply two skills: (a) `.agents/skills/find-skills/SKILL.md` (discover repo-local skills in `.agents/skills/INDEX.md` first, then search `skills.sh` / web search when a gap exists), and (b) `.agents/skills/ai-credit-optimizer/SKILL.md` (`T0`–`T4` token and credit efficiency). Start architectural/multi-layer work with `.agents/skills/00-core-brain/SKILL.md`, consult `.agents/skills/INDEX.md` (**60** repo-local skills, including `web-design-and-performance`), and use repo-local `.agents/` skills and repo-relative paths. When requirements, configs, errors, or warnings have any gap, STOP guessing and ask clarifying questions with 2–3 options (`(Recommended)` first). For every bug/warning/failure, report Root Cause Category, Why, What is missing (config, code, validation, checkpoint), Ownership (`This Repo` vs `External Team`), Affected Areas, and immediate fix suggestion. End every reply with the **Token & Context Report** + **Test/Spell/Responsive Summary**.

---

## 2. Architecture, Stack & Layout Summary

- **Product & Multi-Tenancy Architecture Model:** Omnichannel SEO/Social/Messaging/GenAI platform across Internal Enterprise (SAML/Okta SSO), Commercial Multi-Tenant SaaS (RLS + Stripe), and Demo/Sandbox (`SandboxMockAdapter`). See [`PRODUCT_VISION.md`](docs/product/PRODUCT_VISION.md), [`PRD.md`](docs/product/PRD.md), and [`BUSINESS_MODEL.md`](docs/product/BUSINESS_MODEL.md).
- **Three-Experience Separation:** Strictly isolate Customer (`apps/customer-portal`, `apps/customer-{android,ios}-app`), Partner (`apps/partner-portal`, `apps/partner-{android,ios}-app`), and Administration (`apps/admin-portal`, `apps/admin-{android,ios}-app`) experiences per [`.agents/rules/experience-separation.md`](.agents/rules/experience-separation.md); Customer apps allow only a `"Partner with us"` / `"Become a Partner"` redirect link.
- **Modular Monolith (`apps/backend/app/modules/`):** `tenancy`, `identity`, `integrations`, `ai_engine`, `publishing`, `approvals`, `inbox`, `campaigns`, `billing`, `platform_ops`. Modules must NEVER directly query foreign module tables; use public service methods or domain events. See [`SAD.md`](docs/architecture/SAD.md) and [`MODULE_CATALOG.md`](docs/product/MODULE_CATALOG.md).
- **Stack:** Python (`uv`), FastAPI + Pydantic v2, PostgreSQL 16 (RLS + `pgvector`), SQLAlchemy 2.0 (`asyncpg`, `Mapped[...]`) + Alembic, PgBouncer (`transaction` mode), Celery (`publishing`, `ai_gen`, `sync`, `webhooks`) + Redis 7.2 + Redlock Beat, S3/MinIO; Next.js 16 + React 19 + TS strict + Tailwind v4 (`apps/admin-portal`, `apps/customer-portal`, `apps/partner-portal`), Expo SDK 58+ + NativeWind (`apps/{customer,partner,admin}-{android,ios}-app`), shared `packages/{ui,ts-types,mobile-core,config}` (`pnpm` + Turborepo), `infrastructure/`, `docs/`.

---

## 3. Precedence & Lifecycle

**Precedence:** `1. Active Session User Directives` > `2. AGENTS.md` > `3. docs/architecture/RECOMMENDATIONS.md` > `4. docs/architecture/SAD.md` > `5. docs/product/PRD.md` > `6. Domain Specs (docs/*/*.md)`.

**State Machine:** `[INSPECTING] -> [DIAGNOSING] -> [PLANNING] -> [AWAITING_CONFIRMATION] (STOP) -> [IMPLEMENTING] -> [CONSOLE_CLEANUP_&_CSPELL] -> [TESTING] -> [VALIDATING] -> [COMPLETED]`.

---

## 4. Coding, Database & API Standards

- **Python / FastAPI:** 100% type annotations (`X | None`), Pydantic v2 `BaseModel`, SQLAlchemy 2.0 `Mapped[...]`/`mapped_column(...)`, `AsyncSession` (delegate blocking I/O to Celery or `asyncio.to_thread`), `ruff check` & `ruff format`.
- **Next.js / React:** `"strict": true` (no `any`; use `unknown`), default RSC (`'use client'` only for interactive state), TanStack Query for server state, Zustand for UI state, Tailwind + shadcn/ui (Radix) with light/dark WCAG AA contrast.
- **Mobile (Expo):** Expo Router in `apps/mobile/app/`, NativeWind, direct S3 uploads via pre-signed URLs (`POST /api/v1/media/presign-upload`).
- **Database & Migrations:** Expand-and-contract Alembic migrations (`upgrade()` + `downgrade()`); never unconstrained `DELETE`, `DROP TABLE`, or `TRUNCATE`; B-tree index every FK + composite `(tenant_id, created_at DESC)` on tenant tables; `DISCARD ALL`/`RESET ALL` on pool checkout/checkin; PgBouncer `transaction` mode.
- **API Contracts:** Versioned `/api/v1/` kebab-case plural URIs; standard envelopes `{ success: true, data, meta }` / RFC 7807 `{ success: false, error: { code, message, details } }`; `Idempotency-Key: <UUID>` on mutating `POST` endpoints; Redis token-bucket limits (`120 req/min` auth'd, `5 req/min` public auth).

---

## 5. Tenancy, Security, Integrations & AI FinOps

- **PostgreSQL RLS (all tenant tables):**
  ```sql
  ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;
  ALTER TABLE <table_name> FORCE ROW LEVEL SECURITY;
  CREATE POLICY tenant_isolation_policy ON <table_name>
      FOR ALL USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
  ```
  Middleware injects `SET LOCAL app.current_tenant_id = :tenant_id` from verified JWT; enterprise routing resolves dedicated schema/DB when configured.
- **Security:** Encrypt OAuth tokens with **AES-256-GCM** using fresh `os.urandom(12)` IV per call (`iv + ciphertext + auth_tag`); SSRF DNS check blocking RFC 1918/3927 & `169.254.169.254`; HMAC webhook verification + 5-min replay rejection; Argon2id passwords; `HttpOnly; Secure; SameSite=Strict` cookies.
- **Integrations (`ChannelAdapterPort`):** GBP uses Cloud Pub/Sub & verified locations (`SandboxMockAdapter` in dev); Meta polls IG media containers (`status_code == 'FINISHED'`) & respects `50 post/24hr` cap; X uses BYOK on standard tiers; WhatsApp requires pre-approved templates & prepaid wallet balance.
- **AI FinOps:** Two-phase Redis reserve -> PostgreSQL settle using exact provider `usage.prompt_tokens`/`completion_tokens`; fallback hierarchy (Gemini -> GPT-4o -> Claude); C2PA provenance metadata on generated media; manual approval for review replies under 3 stars.

---

## 6. Reusable Primitives, Git, Docs & Token Scales

- **Pagination, UI, Email & OTP:** Use `app/common/pagination.py` (`ListQueryParams`, `PaginationMeta`, allowlist `resolve_sort_expressions`, `page_size` `10`/`20`/`50`/`100`), `@socion/ui` (`DataTable`, `Pagination`, `PageSizeSelector`, `TableToolbar`, `SearchInput`, `FilterBar`, `FilterDropdown`, `DateRangeFilter`, `MultiSelectFilter`, `ActiveFilterChips`, `LoadingSpinner`, `SkeletonLoader`, `TableSkeleton`, `PageLoader`, `EmptyState`, `ErrorState`, `LazyImage`, `InfiniteScroll`; hooks `usePagination`, `usePaginatedQuery`, `useTableState`, `useFilters`, `useDebouncedSearch`, `useSorting`, `useInfiniteQuery`, `useLazyLoad`), `app/common/email.py` (DEV SMTP `:1025` / web inbox `:8025` via `enterprise.ps1` or `mailpit`), and CSPRNG + salted HMAC-SHA256 OTP challenges verified against captured DEV mail.
- **Git & Docs:** Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`); clean working tree; `main` protected (no `git push -f`); sync affected `docs/`, `IMPLEMENTATION_STATUS.md`, and `ARCHITECTURE_DECISIONS.md`.
- **Token Scales (`T0`–`T4`) & Repo-Only Boundary:** Defined per task tier in `.agents/skills/ai-credit-optimizer/SKILL.md`. Operate strictly inside this repository root using repo-local `.agents/` skills and repo-relative paths only. Search via `git grep -n` / `Select-String` (not `rg`), exclude `node_modules`/`.next`/`.turbo`/`dist`/`build`/`.venv`/`.pytest_cache`/`.local`/`htmlcov`/`playwright-report`/`reports`/`pnpm-lock.yaml`/`uv.lock`, and never print full files into chat.

---

## 7. Definition of Done (DoD)

Complete ONLY when: architecture aligned with `AGENTS.md`/`SAD.md`; typed & linted (`ruff check`, `pnpm lint`, `pnpm type-check`); RLS active & tested; zero raw secrets / unique IV AES-GCM / SSRF verified; clean console & `npx cspell lint` + `cspell.json` updated; automated tests pass with real terminal output; affected `docs/` & `IMPLEMENTATION_STATUS.md` synced; committed cleanly with Conventional Commits.
