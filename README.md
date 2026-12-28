# SocionAI — Enterprise Business Growth & Marketing Automation

Prompt 33 audit and stabilization are in progress. Read the
[audit and reporting guide](docs/project-management/PROMPT_33_AUDIT.md).
Earlier reports are historical claims. Remote deployment workflows are blocked
before migrations while artifact delivery and verified completion are absent.
Local DEV remains supported. Internal package names remain compatible.

> **Architecture:** Polyglot Monorepo & Modular Monolith  
> **Tenancy Model:** Option C — Dual Internal Enterprise + Commercial Multi-Tenant SaaS + Sandbox Mode  
> **Primary Environment:** Google Antigravity IDE  
> **Supported Agents:** Antigravity Agent, Gemini CLI, OpenAI Codex, Claude Code  

---

## Supported Channels & Omnichannel Networks

- **Search & Local SEO:** Google Business Profile, Google Ads, Google Analytics (GA4)
- **Social Media:** Meta (Facebook & Instagram), LinkedIn, X (Twitter), YouTube, Pinterest
- **Messaging & Engagement:** WhatsApp Business Cloud API
- **AI Capabilities:** Brand Copywriting, Multi-variant Posts, AI Images, Video Briefs, Automated Review Replies, Predictive Analytics

---

## Selected Current Stack

Selected stable versions for the December 1, 2026 migration are listed below.
Version selection does not establish that the final combined checkpoint passed.

| Component                             | Selected version and role                                                                         |
| :------------------------------------ | :------------------------------------------------------------------------------------------------ |
| Python / uv                           | Python **3.15.2** from `.python-version`; uv **0.13.10**                                          |
| Node.js / pnpm                        | Node.js **26.13.1 LTS** from `.node-version`; pnpm **12.25.1** from the root `packageManager` pin |
| Web portals                           | Next.js **16.4.6**, React / React DOM **19.3.1**                                                  |
| Linting                               | ESLint **10.16.0**, `@next/eslint-plugin-next` **16.4.6**, shared TypeScript rules                |
| Native compiler CLI                   | TypeScript **7.0.2**, installed as `typescript-native: npm:typescript@7.0.2`                      |
| JavaScript compiler API compatibility | `typescript: npm:@typescript/typescript6@6.0.2`; that package exports API version **6.0.3**       |
| Database compatibility hold           | PostgreSQL **16** with pgvector; retained data format, **not the latest major version**           |

Workspace type checks use native CLI 7.0.2. Next.js 16's built-in checker
resolves the compatibility package's `bin/tsc6`; its exported JavaScript API
reports 6.0.3. Record these as separate tool paths. The unused `eslint-config-next` dependency was
removed; both portals retain the shared Next plugin rules and library rules.
This migration uses stable packages without forcing incompatible peers through
version overrides. Existing PostgreSQL volumes require a preserving, verified
upgrade before changing the database major version or data-directory layout.
See [ADR-0024](docs/adr/0024-latest-web-compiler-tooling.md) for the decision,
official references and validation requirements.

---

## Monorepo Structure

```text
Social_Media_Tool/
├── .agents/                 # AI Development Framework (Rules, Skills, Hooks, MCP)
├── AGENTS.md                # Universal AI Agent Engineering Charter
├── GEMINI.md                # Gemini CLI & Antigravity IDE Configuration
├── CLAUDE.md                # Claude Code Configuration
├── enterprise.ps1           # Unified Enterprise CLI Orchestrator (Dev, Test, E2E, Deploy)
├── docker-compose.yml       # Full 9-service (+ migrate job) DEV Compose stack (Postgres, Redis, Silo S3, Mailpit, Backend, Worker, Beat, Portals)
│
├── apps/
│   ├── backend/             # Python 3.15.2 + FastAPI + SQLAlchemy 2.0 + Celery
│   ├── customer-portal/     # Next.js 16.4.6 + React 19.3.1 + TypeScript (Customer & Public Portal, :3000)
│   ├── partner-portal/      # Next.js 16.4.6 + React 19.3.1 + TypeScript (Partner & Vendor Portal, :3001)
│   ├── admin-portal/        # Next.js 16.4.6 + React 19.3.1 + TypeScript (Admin Console, :3002)
│   └── {customer,partner,admin}-{android,ios}-app/ # 6 Expo SDK 58 Mobile Apps (packages/mobile-core)
│
├── packages/
│   ├── ui/                  # Shared UI Design System (Tailwind CSS v4 + DAMCO Identity)
│   ├── ts-types/            # Shared TypeScript contracts matching FastAPI OpenAPI
│   └── config/              # Shared ESLint and TypeScript configurations
│
├── tests/e2e/playwright/    # Browser E2E suites targeting Admin & Customer Portals
├── scripts/                 # Seeding, infra validator, hooks, E2E HTML report generator
├── infrastructure/docker/   # Multi-stage Dockerfiles for Backend & Next.js Portals
└── docs/                    # Architectural, Product, Testing, Security & Deployment Specifications
```

---

## Quickstart & Local Development

### Prerequisites
- **Python 3.15.2** (`.python-version`) and **uv 0.13.10**
- **Node.js 26.13.1 LTS** (`.node-version`) and **pnpm 12.25.1** (`package.json` packageManager). Prefer the verified private copies under `.local/tools` to preserve shared global installations.
- **Docker Engine / Docker Desktop**
- **Git for Windows**

### Unified Enterprise CLI (`enterprise.ps1`)
```powershell
# Start full local dev stack (deps, .env, DB/Redis/S3, migrations, role seed, apps)
.\enterprise.ps1 -Action start

# Seed / refresh default role-based dev accounts, baseline plans & taxonomy
.\enterprise.ps1 -Action seed

# Check live ports, HTTP health probes, Celery & Docker state
.\enterprise.ps1 -Action status

# Tail service logs (e.g. backend API, worker, web-admin, web-customer)
.\enterprise.ps1 -Action logs -Service backend -Tail

# Run all quality gates & unit/integration suites (Ruff, Pytest, ESLint, tsc, Vitest, cSpell)
.\enterprise.ps1 -Action test

# Run full-stack Backend + Playwright Browser E2E & build HTML evidence report
.\enterprise.ps1 -Action e2e -OpenBrowser

# Stop local processes cleanly (add -StopDocker to stop containers too)
.\enterprise.ps1 -Action stop
```

### Docker Compose Stack (All 9 Runtime Services)
```powershell
# Start PostgreSQL 16 (pgvector), Redis 7.2, and Silo S3 only
docker compose up -d --wait db redis minio

# Build and start all 9 runtime containers (plus one-shot migrate job)
docker compose up -d --build --wait

# Seed default role accounts against the running Docker Postgres database
.\enterprise.ps1 -Action seed

# Stop all containers
docker compose down
```

---

## Default Login Credentials by Role (Development & Sandbox Only)

> [!WARNING]
> These credentials are **exclusively for local development and sandbox environments** (`ENVIRONMENT=development|sandbox|testing`). `scripts/seed_default_accounts.py` refuses execution when `ENVIRONMENT=production`.

Run `.\enterprise.ps1 -Action seed` (automatically executed by `.\enterprise.ps1 -Action start`) to provision all role-based accounts, organizations (`DAMCO Platform Administration`, `DAMCO Demo Retail Group`, `DAMCO Partner Agency`), baseline public plans (`STARTER_MONTHLY`, `AGENCY_MONTHLY`), promo coupon (`DAMCO25`), and business taxonomy:

### 1. Platform Admin Console (`http://localhost:3002`)

| Role | Scope / Flag | Email | Password | Permissions |
| :--- | :--- | :--- | :--- | :--- |
| **Platform Administrator (`SUPER_ADMIN`)** | `is_platform_admin=true`<br/>`DAMCO Platform Administration` (`ENTERPRISE` · `OWNER`) | `admin@damco.example.com` | `AdminPass123!` | Full cross-platform governance: Organizations inspect/suspend/reinstate, Plans & Coupons CRUD, Feature Catalogue, Taxonomy seeding, Health & Celery worker diagnostics, Security/SOC & DR controls |

> Note: Non-admin accounts are automatically blocked from signing into the Admin Console (`http://localhost:3002`). Additional platform RBAC roles (`OPS_ADMIN`, `SUPPORT_ADMIN`, `SECURITY_ADMIN`, `BILLING_ADMIN`, `RELEASE_MANAGER`, `QA_APPROVER`, `PROD_APPROVER`) are defined in [`apps/backend/app/core/authorization.py`](./apps/backend/app/core/authorization.py); `scripts/seed_default_accounts.py` seeds `admin@damco.example.com` with full `SUPER_ADMIN` effective access by default.

### 2. Customer Portal (`http://localhost:3000`) & Partner Portal (`http://localhost:3001`)

| Role | Organization & Type | Email | Password | Permissions |
| :--- | :--- | :--- | :--- | :--- |
| **Organization Owner (`OWNER`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `owner@damco.example.com` | `OwnerPass123!` | Full tenant control: org update/delete, ownership transfer, members/invitations, teams, agency approvals, subscriptions/billing, businesses, branches, brand kit, verification submit |
| **Organization Admin (`ADMIN`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `orgadmin@damco.example.com` | `OrgAdminPass123!` | Manage members, invitations, teams, agency delegation, subscriptions/billing, businesses, branches, brand kit, verification |
| **Organization Member (`MEMBER`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `member@damco.example.com` | `MemberPass123!` | View workspace, teams, billing, businesses, branches, catalogue, and brand kit; post/publish access |
| **External Collaborator (`COLLABORATOR`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `collaborator@damco.example.com` | `CollabPass123!` | View workspace, teams, assigned businesses/branches, catalogue, and brand kit; post publishing (no billing mutations) |
| **Read-Only Viewer (`VIEWER`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `viewer@damco.example.com` | `ViewerPass123!` | Read-only access to workspace overview, billing views, businesses, branches, catalogue, brand guidelines, and analytics |
| **Partner Agency Owner (`OWNER`)** | `DAMCO Partner Agency` (`AGENCY`) | `agency@damco.example.com` | `AgencyPass123!` | Full owner control on `AGENCY` workspace + Agency profile (`agency:request` / `agency:assign` delegation workflows) |

### 3. Mobile Companion Apps (6 Expo Targets via `packages/mobile-core` & `scripts/build-mobile.ps1`)

- **Backend API Endpoint:** `EXPO_PUBLIC_API_URL` (defaults to `http://localhost:8000` in `DEV`, or `http://10.0.2.2:8000` inside an Android emulator) via `POST /api/v1/auth/login`.
- **Supported Seeded Accounts:** Uses the exact same role accounts listed above — all **Customer & Agency roles** (`owner@damco.example.com`, `orgadmin@damco.example.com`, `member@damco.example.com`, `collaborator@damco.example.com`, `viewer@damco.example.com`, `agency@damco.example.com`) sign into their respective workspaces, and `admin@damco.example.com` can sign into `DAMCO Platform Administration`. Role-based RBAC permissions apply identically across the mobile tabs (`Home`, `Campaigns`, `Creative Studio`, `Approvals`, `Inbox`, `Calendar`, `CRM`, `SEO & SMO`, `Analytics`, `Automations`, `Accounts`).

### 4. API Gateway, Infrastructure & Backing Services

| Service | Endpoint / URL | Username / Access Key | Password / Secret Key | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **FastAPI OpenAPI Swagger UI** | `http://localhost:8000/docs` | Bearer JWT (from `/api/v1/auth/login`) | N/A | Interactive REST API explorer |
| **DEV Email Inbox (Mailpit)** | Web: `http://localhost:8025`<br/>SMTP: `localhost:1025` | *(none required in DEV)* | *(none required in DEV)* | Captures registration, verification & password-reset OTP emails locally |
| **PostgreSQL 16 (`pgvector`)** | `localhost:5432` (DB: `marketing_platform`) | Admin: `postgres`<br/>App Role: `gbs_app` | `dev_postgres_secret` (or `.env` value) | App role enforces Row-Level Security (`RLS`) |
| **Redis 7.2 Broker & Cache** | `localhost:6379` | *(default user)* | `dev_redis_secret` (or `.env` value) | DB 0 cache, DB 1/2 Celery broker & results |
| **Silo / MinIO S3 Object Store** | API: `http://localhost:9000`<br/>Console: `http://localhost:9001` | `minioadmin` | `minioadmin` | Bucket: `marketing-platform-media` |

---

## Security & Safe Operation

- **Zero Hardcoded Secrets:** All production secrets load via environment variables and OAuth tokens are encrypted at rest with **AES-256-GCM** using unique 12-byte IVs.
- **PostgreSQL Row-Level Security (RLS):** Tenant-scoped tables enforce `ENABLE` + `FORCE ROW LEVEL SECURITY`.
- **Deterministic Sandbox Mode:** In development, external payment/channel adapters run safely without external API dispatch or cost.
- **Non-Destructive Governance:** Schema changes strictly follow backward-compatible Alembic migrations (`alembic upgrade head`).

---

## Core Documentation Links

- **Engineering Charter:** [`AGENTS.md`](./AGENTS.md)
- **System Architecture Document:** [`docs/architecture/SAD.md`](./docs/architecture/SAD.md)
- **Full Services & Apps Catalog:** [`docs/architecture/SERVICES_AND_APPS_CATALOG.md`](./docs/architecture/SERVICES_AND_APPS_CATALOG.md)
- **Module Catalog & Boundaries:** [`docs/product/MODULE_CATALOG.md`](./docs/product/MODULE_CATALOG.md)
- **Product Requirements Document:** [`docs/product/PRD.md`](./docs/product/PRD.md)
- **Brand Identity Skill:** [`.agents/skills/brand-guidelines/SKILL.md`](./.agents/skills/brand-guidelines/SKILL.md)
- **E2E Automation Testing Guide:** [`docs/testing/E2E_TESTING_GUIDE.md`](./docs/testing/E2E_TESTING_GUIDE.md)
- **Local Development Guide:** [`docs/deployment/LOCAL_DEVELOPMENT_GUIDE.md`](./docs/deployment/LOCAL_DEVELOPMENT_GUIDE.md)
- **Docker Guide:** [`docs/deployment/DOCKER_GUIDE.md`](./docs/deployment/DOCKER_GUIDE.md)
- **Vercel Deployment Guide:** [`docs/deployment/VERCEL_DEPLOYMENT_GUIDE.md`](./docs/deployment/VERCEL_DEPLOYMENT_GUIDE.md)
- **VPS Deployment Guide:** [`docs/deployment/VPS_DEPLOYMENT_GUIDE.md`](./docs/deployment/VPS_DEPLOYMENT_GUIDE.md)
- **Implementation Status:** [`docs/project-management/IMPLEMENTATION_STATUS.md`](./docs/project-management/IMPLEMENTATION_STATUS.md)

For an explicitly selected DEV configuration, use
`./enterprise.ps1 -Action start -Service all -EnvFile .env.dev -SkipInstall -NoBrowser`.
The file must contain the explicit routing and capture-mail fields documented in
[ADR-0025](docs/adr/0025-explicit-local-operation-targets.md); example files contain
placeholders, and private files are not rewritten automatically.
