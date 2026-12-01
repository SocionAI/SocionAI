# GEMINI.md — Gemini CLI & Google Antigravity Agent Configuration

Current directives: GBS AI identity and latest stable software versions override
historical naming/version examples. Verify maintainer releases and record actual
compatibility results. Follow the [Prompt 33 audit guide](docs/project-management/PROMPT_33_AUDIT.md).
Historical test and deployment claims do not establish current verification.

> **Project:** Enterprise AI Business Growth & Marketing Automation Platform  
> **Master AI Engineering Charter:** [AGENTS.md](./AGENTS.md)  
> **Architecture Directory:** [docs/architecture/](./docs/architecture/)  
> **Product Requirements:** [docs/product/](./docs/product/)  

---

## 1. Operating Entry Point & Mandatory Reading Order

When initiating any session or evaluating tasks in this repository, Gemini must read documentation in this specific sequence:

1. **Master AI Charter:** Read [`AGENTS.md`](./AGENTS.md) for the non-negotiable governance lifecycle (`Diagnose ➔ Plan ➔ Confirm ➔ Execute ➔ Test ➔ Validate`), mandatory rules, coding standards, and tenant isolation requirements.
2. **System Architecture Document:** Read [`docs/architecture/SAD.md`](./docs/architecture/SAD.md) to understand modular monolith boundaries, Celery queues, and data flows.
3. **Product Requirements Document:** Read relevant sections of [`docs/product/PRD.md`](./docs/product/PRD.md) to verify functional requirements, roles, and acceptance criteria.
4. **Implementation & Tracking Status:** Read [`docs/project-management/IMPLEMENTATION_STATUS.md`](./docs/project-management/IMPLEMENTATION_STATUS.md) to check current milestone progress.
5. **Architecture Review Board Recommendations:** Read [`docs/architecture/RECOMMENDATIONS.md`](./docs/architecture/RECOMMENDATIONS.md) to verify known constraints and required P0 architectural remediations.

---

## 2. Progressive Rules & Skills Directory

Gemini must adhere to the modular project rules and open agent skills located in `.agents/`:

### 2.1 Project Governance Rules (`.agents/rules/`)
- **Architecture & Boundaries:** Refer to `.agents/rules/architecture.md`.
- **Development Standards:** Refer to `.agents/rules/development.md`.
- **Security & Multi-Tenancy:** Refer to `.agents/rules/security.md`.
- **Testing & Quality Gates:** Refer to `.agents/rules/testing.md`.
- **Documentation Maintenance:** Refer to `.agents/rules/documentation.md`.
- **Portability & Standards:** Refer to `.agents/rules/portability.md`.

### 2.2 Shared Agent Skills (`.agents/skills/`)
- `project-orchestrator`: Master task routing and repository navigation.
- `product-discovery`: Requirements elicitation, taxonomy, and user stories.
- `solution-architecture`: Modular monolith design, multi-tenancy RLS, and ADR authoring.
- `api-research`: Third-party API contract and permission investigation.
- `python-fastapi`: FastAPI async services, Pydantic v2 schemas, and Celery workers.
- `database-engineering`: PostgreSQL 16 schema design, RLS policies, and Alembic migrations.
- `frontend-development`: Next.js 15 App Router, React 19, and Tailwind CSS.
- `mobile-development`: React Native Expo SDK 52, NativeWind, and direct S3 uploads.
- `integration-engineering`: OAuth 2.0 adapters, webhooks, AES-GCM token vault, and sandbox mocks.
- `ai-orchestration`: Multi-provider routing, fallback hierarchies, and FinOps token accounting.
- `subscription-engine`: Stripe billing, entitlements, usage metering, and grace periods.
- `automated-testing`: Pytest, Playwright, Testcontainers, and RLS isolation tests.
- `security-review`: OWASP audits, cryptographic IV checks, and SSRF defense.
- `code-review`: Architecture consistency, code quality, performance, and test verification.
- `documentation-management`: PRD/SAD sync, API docs, database dictionary, and status tracking.
- `release-governance`: DEV/QA/PROD environment isolation, Change Impact Analysis, promotion approvals, backups, rollbacks, and CI/CD pipelines.

---

## 3. Pre-Flight Directives for Gemini

1. **Review Before Proposing:** Always inspect existing code and architecture documents before proposing changes or writing code.
2. **Never Bypass Confirmation:** Stop and present the diagnostic plan; never modify code without explicit user confirmation.
3. **No Hallucinated APIs:** Verify third-party API capabilities in `docs/integrations/` before assuming feature feasibility.
4. **Respect Tenancy Isolation:** Enforce PostgreSQL Row-Level Security (RLS) on all tenant-scoped entities.
5. **Enforce Three-Environment & CI/CD Governance:** Maintain strict DEV/QA/PROD separation, analyze release impact via `platform_ops.analyzer`, and never deploy migrations without verified pre-deploy backups.
6. **Console & Spell Check Hygiene:** Before executing test suites or finalizing tasks, eliminate all console noise, warnings, and deprecation alerts, run cspell lint, and register any domain-specific terminology in `cspell.json`.
7. **Reuse Shared UI, Query, Email & OTP Infrastructure:** Read relevant `.agents/skills/` before coding; reuse `packages/ui/` tables, pagination (`page_size` `10`/`20`/`50`/`100`), filter/sort hooks, skeleton/lazy loaders, `app/common/pagination.py`, `app/common/email.py`, and DEV local SMTP capture (`:1025` / web inbox `:8025`).
8. **AI Token & Credit Efficiency:** Exclude `node_modules`, `.next`, `dist`, `build`, `.venv`, `reports/`, and lockfiles from searches; target exact paths/symbols; avoid printing full files or repeating completed audits; never skip tests, RLS checks, or security reviews to save tokens.

---

## 4. Common Development Commands

### Polyglot Monorepo Commands (pnpm & Turborepo)
- **Install Dependencies:** `pnpm install`
- **Run All Applications:** `pnpm dev`
- **Build All Applications:** `pnpm build`
- **Lint All TypeScript Code:** `pnpm lint`
- **Type-Check TypeScript Code:** `pnpm type-check`

### Python Backend Commands (via `uv`)
- **Initialize Python 3.12 Virtualenv:** `uv venv --python 3.12`
- **Install Backend Dependencies:** `uv pip install -e apps/backend`
- **Run FastAPI Development Server:** `uv run uvicorn apps.backend.app.main:app --reload --port 8000`
- **Run Celery Background Worker:** `uv run celery -A apps.backend.app.core.celery_app worker -l info`
- **Run Database Migrations:** `uv run alembic upgrade head`
- **Run Backend Test Suite:** `uv run pytest apps/backend/tests`

### Docker Infrastructure Commands
- **Start Local Services (PostgreSQL 16, Redis 7):** `docker compose up -d --wait db redis minio`
- **Start Full 7-Service Stack:** `docker compose up -d --build --wait`
- **Stop Local Services:** `docker compose down`
- **View Container Logs:** `docker compose logs -f`
