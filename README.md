# Enterprise AI Business Growth & Marketing Automation Platform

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

## Monorepo Structure

```text
Social_Media_Tool/
├── .agents/                 # AI Development Framework (Rules, Skills, Hooks, MCP)
├── AGENTS.md                # Universal AI Agent Engineering Charter
├── GEMINI.md                # Gemini CLI & Antigravity IDE Configuration
├── CLAUDE.md                # Claude Code Configuration
├── enterprise.ps1           # Unified Enterprise CLI Orchestrator (Dev, Test, E2E, Deploy)
├── docker-compose.yml       # Full 7-service Compose stack (Postgres, Redis, Silo S3, Backend, Worker, Portals)
│
├── apps/
│   ├── backend/             # Python 3.12 + FastAPI + SQLAlchemy 2.0 + Celery
│   ├── web-admin/           # Next.js 15 + React 19 + TypeScript (Admin Console, :3000)
│   └── web-customer/        # Next.js 15 + React 19 + TypeScript (Customer & Agency Portal, :3001)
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
- **Python 3.12+** & **uv package manager**
- **Node.js 22+** & **pnpm 11+** (`npm install -g pnpm@11.25.0`)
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

### Docker Compose Stack (All 7 Services)
```powershell
# Start PostgreSQL 16 (pgvector), Redis 7.2, and Silo S3 only
docker compose up -d --wait db redis minio

# Build and start all 7 platform containers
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

### 1. Platform Admin Console (`http://localhost:3000`)

| Role | Scope / Flag | Email | Password | Permissions |
| :--- | :--- | :--- | :--- | :--- |
| **Platform Administrator** | `is_platform_admin=true`<br/>`DAMCO Platform Administration` (`ENTERPRISE` · `OWNER`) | `admin@damco.example.com` | `AdminPass123!` | Full cross-platform governance: Organizations inspect/suspend/reinstate, Plans & Coupons CRUD, Feature Catalogue, Taxonomy seeding, Health & Celery worker diagnostics |

> Note: Non-admin accounts are automatically blocked from signing into the Admin Console (`http://localhost:3000`).

### 2. Customer & Agency Portal (`http://localhost:3001`)

| Role | Organization & Type | Email | Password | Permissions |
| :--- | :--- | :--- | :--- | :--- |
| **Organization Owner (`OWNER`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `owner@damco.example.com` | `OwnerPass123!` | Full tenant control: org update/delete, ownership transfer, members/invitations, teams, agency approvals, subscriptions/billing, businesses, branches, brand kit, verification submit |
| **Organization Admin (`ADMIN`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `orgadmin@damco.example.com` | `OrgAdminPass123!` | Manage members, invitations, teams, agency delegation, subscriptions/billing, businesses, branches, brand kit, verification |
| **Organization Member (`MEMBER`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `member@damco.example.com` | `MemberPass123!` | View workspace, teams, billing, businesses, branches, catalogue, and brand kit; post/publish access |
| **External Collaborator (`COLLABORATOR`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `collaborator@damco.example.com` | `CollabPass123!` | View workspace, teams, assigned businesses/branches, catalogue, and brand kit; post publishing (no billing mutations) |
| **Read-Only Viewer (`VIEWER`)** | `DAMCO Demo Retail Group` (`STANDARD`) | `viewer@damco.example.com` | `ViewerPass123!` | Read-only access to workspace overview, billing views, businesses, branches, catalogue, brand guidelines, and analytics |
| **Partner Agency Owner (`OWNER`)** | `DAMCO Partner Agency` (`AGENCY`) | `agency@damco.example.com` | `AgencyPass123!` | Full owner control on `AGENCY` workspace + Agency profile (`agency:request` / `agency:assign` delegation workflows) |

### 3. API Gateway, Infrastructure & Backing Services

| Service | Endpoint / URL | Username / Access Key | Password / Secret Key | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **FastAPI OpenAPI Swagger UI** | `http://localhost:8000/docs` | Bearer JWT (from `/api/v1/auth/login`) | N/A | Interactive REST API explorer |
| **PostgreSQL 16 (`pgvector`)** | `localhost:5432` (DB: `marketing_platform`) | `postgres` | `dev_postgres_secret` | Enforces Row-Level Security (`RLS`) |
| **Redis 7.2 Broker & Cache** | `localhost:6379` | *(default user)* | `dev_redis_secret` | DB 0 cache, DB 1/2 Celery broker & results |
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
