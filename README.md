<div align="center">

# SocionAI

### Enterprise AI Business Growth & Marketing Automation Platform

**One platform for omnichannel marketing, AI-powered content operations, and measurable business growth — for Customers, Partners, and Platform Administrators.**

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=next.js&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Expo](https://img.shields.io/badge/Expo-SDK%2052%2B-000020?style=for-the-badge&logo=expo&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-red?style=for-the-badge)

[Product Introduction](#-product-introduction) · [Architecture](#-platform-architecture) · [Features](#-features-and-capabilities) · [Security](#-security-and-data-protection) · [Setup](#-development-and-setup) · [Roadmap](#-roadmap)

</div>

---

## 🚀 Product Introduction

### What is SocionAI?

SocionAI is an enterprise-grade, AI-native business growth and marketing automation platform. It unifies social media management, content creation, campaign orchestration, customer engagement, SEO, analytics, and billing into one governed platform — delivered as three strictly separated experiences for **Customers**, **Partners**, and **Platform Administrators**, across web, Android, and iOS.

### What problems does it solve?

| Problem | SocionAI answer |
|---|---|
| Fragmented channels — teams juggle separate tools per network | One publishing, inbox, and analytics plane across nine channels |
| Manual content operations don't scale | AI Studio, creative pipelines, and automation agents with human-in-the-loop approvals |
| Compliance and consent risk (especially voice/AI) | Built-in consent evidence capture, immutable audit logs, approval gates |
| Agencies need multi-tenant delivery at scale | Multi-Tenancy Architecture: enterprise dedicated tenants + multi-tenant SaaS + sandbox |
| AI spend is opaque | Two-phase token/credit accounting with reserve → settle and provider fallback |

### What makes it different?

- **Three-experience separation** — Customer, Partner, and Admin portals never leak features into one another.
- **Enterprise + Multi-tenant SaaS + Sandbox** in one codebase (Multi-Tenancy Architecture), enforced with PostgreSQL Row-Level Security.
- **AI FinOps** — exact token accounting, credit wallets, provider fallback hierarchy, and C2PA provenance on generated media.
- **Governance first** — RBAC, approval workflows, release gates (DEV → QA → PROD), audit-log immutability, and consent management are core, not add-ons.
- **Consistent product design** — a single shared design system (brand teal `#0F766E`, 3D Fluent icon language) across web portals and mobile apps.

### Who should use it?

- **Enterprises** that need governed, multi-team omnichannel marketing with SSO and compliance.
- **Agencies and partners** managing many client tenants with white-label delivery and payouts.
- **Growing businesses** that want AI-assisted content, campaigns, and engagement without stitching together five tools.

---

## 🌐 Product Vision and Mission

**Vision.** Make AI-powered business growth accessible, governed, and measurable for every organization — without trading away control, consent, or quality.

**Mission.** Give customers, partners, and operators one platform where content, campaigns, conversations, and commerce data work together, with AI that is accountable (financed, audited, and consented).

**Business objectives.**
- Reduce cost and cycle time of content and campaign operations through safe automation.
- Enable partners to scale multi-tenant delivery with white-label experiences.
- Provide platform-grade governance: billing, compliance, AI oversight, release control.

**Long-term ecosystem direction.** Expand channel coverage and automation agents, deepen AI governance (provenance, evaluation, marketplace), and keep the three-experience contract strict as the product grows.

---

## 🏗️ Platform Architecture

SocionAI is a **polyglot monorepo** with a **modular monolith** backend and three strictly separated frontends, each with web, Android, and iOS clients.

```mermaid
flowchart TB
    subgraph Experiences["Three separated experiences"]
        C["Customer Platform<br/>web + Android + iOS"]
        P["Partner Platform<br/>web + Android + iOS"]
        A["Admin Platform<br/>web + Android + iOS"]
    end

    subgraph Edge["API Edge"]
        G["FastAPI application<br/>/api/v1 · envelopes · idempotency · rate limits"]
    end

    subgraph Modules["Backend module catalog (modular monolith)"]
        M1["tenancy · identity"]
        M2["integrations · ai_engine"]
        M3["publishing · approvals · inbox"]
        M4["campaigns · automation · seo · analytics · crm"]
        M5["billing · platform_ops · ecosystem"]
    end

    subgraph Data["Data & infrastructure"]
        PG[("PostgreSQL 16 + pgvector<br/>RLS tenant isolation")]
        RD[("Redis 7.2<br/>cache · queues · redlock")]
        S3[("S3 / MinIO<br/>media & artifacts")]
        CJ["Celery workers<br/>publishing · ai_gen · sync · webhooks"]
    end

    C --> G
    P --> G
    A --> G
    G --> M1 & M2 & M3 & M4 & M5
    M1 & M2 & M3 & M4 & M5 --> PG & RD & S3
    CJ --> PG & RD & S3
```

| Experience | Web | Android | iOS | Purpose |
|---|---|---|---|---|
| **Customer** | `apps/customer-portal` | `apps/customer-android-app` | `apps/customer-ios-app` | Day-to-day marketing operations for a tenant |
| **Partner** | `apps/partner-portal` | `apps/partner-android-app` | `apps/partner-ios-app` | Multi-client delivery, bookings, payouts, white-label |
| **Admin** | `apps/admin-portal` | `apps/admin-android-app` | `apps/admin-ios-app` | Platform governance, tenants, AI oversight, release control |

Modules communicate through public service methods and domain events — never by reaching into another module's tables.

---

## 💼 Customer Platform

The Customer experience covers the full marketing operations lifecycle (verified implementation):

- **AI Studio** — assisted content and creative generation with provider fallback, token/credit accounting, and C2PA provenance.
- **Creative Studio & assets** — media library on S3/MinIO with direct pre-signed uploads from web and mobile.
- **Campaigns** — planning, scheduling, and multi-channel orchestration.
- **Publishing** — cross-network post creation, scheduling, and status tracking.
- **Approvals** — human-in-the-loop review for sensitive content and AI replies (e.g. reviews under 3 stars).
- **Unified Inbox** — comments and messages across channels in one queue with AI-assisted replies.
- **CRM & Lead pipeline** — lead capture, pipeline operations, and AI lead-generation agents.
- **SEO** — site/SEO operations and threat-aware URL analysis tooling.
- **Analytics** — performance dashboards and reporting across channels.
- **Billing** — plans, usage, and wallet visibility (Stripe-backed).
- **Settings** — profile, brand, channel connections, notification preferences.

> Experience-separation rule: Customer apps link to partnership only via a **"Partner with us"** redirect — no partner features leak.

---

## 🤝 Partner Platform

- **Bookings & scheduling** of client work.
- **Customer (client tenant) management** across a book of business.
- **Payouts & earnings** tracking.
- **White-label capabilities** for client-facing delivery.
- **Partner operations** dashboards and reporting.

---

## 🛡️ Admin Platform

- **Platform governance** — operations overview, system health, environment control.
- **Tenant management** — enterprise and SaaS tenant provisioning under Multi-Tenancy Architecture.
- **AI governance** — provider configuration, marketplace/RAG oversight, FinOps controls.
- **Integrations administration** — channel adapters (GBP, Meta/Instagram, X, WhatsApp, TikTok, YouTube, Pinterest, LinkedIn, Exotel voice).
- **Billing administration** — plans, subscriptions, usage oversight.
- **Compliance** — consent records, audit-log immutability, retention controls.
- **Release governance** — Change Impact Analysis and approval-controlled promotion (never DEV → PROD directly).
- **Automations** — workflow and agent administration (e.g. lead-gen agent, viral video pipeline).
- **Dynamic portal configuration** — admin-driven banner/branding/CMS values served to Customer and Partner portals (e.g. `GET /api/v1/platform/banner`).

---

## ✨ Features and Capabilities

| Area | Highlights |
|---|---|
| **AI** | Multi-provider engine (Gemini → GPT-4o → Claude fallback), RAG retrieval (pgvector), AI marketplace, token/credit reserve→settle FinOps |
| **Automation** | Lead-generation agent, viral video pipeline, scheduled publishing, webhook-driven sync |
| **Integrations** | `ChannelAdapterPort` adapter architecture with sandbox mock adapters; live APIs strictly excluded from non-production |
| **Publishing** | Cross-channel compose, scheduling, approval gates, retry-safe idempotent operations |
| **Engagement** | Unified inbox, AI-assisted replies, review-response consent gates |
| **Security** | RLS tenancy, RBAC, AES-256-GCM token vault, Argon2id, SSRF guards, HMAC webhooks |
| **Administration** | Release governance, audit immutability, environment banners, dynamic configuration |
| **Voice** | Exotel-based Voice AI with mandatory consent-evidence capture before transcripts are stored |

### UI/UX design system

- Brand teal **`#0F766E`** across all portals and apps.
- **3D Fluent icon language** (shared `Icon3D`/`IconTile` components and asset set).
- Locked control set: Lucide navigation icons, provider brand icons, `Ctrl+K` command palette, grouped navigation.
- Buttons carry icons and show progress state while processing.

---

## 🧱 Architecture and Technology Stack

| Layer | Technology (as implemented) |
|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (`asyncpg`, `Mapped[...]`) |
| Database | PostgreSQL 16 + `pgvector`, Alembic migrations, RLS + FORCE RLS, PgBouncer (transaction mode) |
| Async work | Celery (queues: `publishing`, `ai_gen`, `sync`, `webhooks`) + Redis 7.2 + Redlock scheduling |
| Storage | S3 / MinIO, pre-signed direct uploads |
| Web frontends | Next.js 16, React 19, TypeScript strict, Tailwind CSS v4, shadcn/ui (Radix), TanStack Query + Zustand |
| Mobile | Expo SDK 52+, React Native, Expo Router, NativeWind; shared `packages/mobile-core` |
| Shared packages | `packages/ui` (design system), `packages/ts-types`, `packages/config`, `packages/mobile-core` |
| Tooling | pnpm 12 workspaces + Turborepo, Node.js ≥ 26, ruff, ESLint, cspell, vitest, pytest, Playwright |
| Infrastructure | Docker Compose (DEV), environment-separated QA/PROD deployment with approval-controlled promotion |

```mermaid
flowchart LR
    subgraph Frontends
        NW["Next.js 16 portals<br/>React 19 · Tailwind v4"]
        MB["Expo apps<br/>shared mobile-core"]
    end
    subgraph Backend["FastAPI modular monolith"]
        API["/api/v1<br/>success/error envelopes<br/>Idempotency-Key · token buckets"]
        SV["Module services + domain events"]
        W["Celery workers"]
    end
    subgraph Stores
        PG[("PostgreSQL 16<br/>RLS · pgvector")]
        RD[("Redis 7.2")]
        S3[("S3/MinIO")]
    end
    NW & MB -->|HTTPS + JWT| API --> SV
    SV --> W
    SV --> PG & RD & S3
    W --> PG & RD & S3
```

---

## 🗺️ Architecture Diagrams

### Experience separation and mobile delivery

```mermaid
flowchart TB
    subgraph Shared["Shared foundations"]
        UI["@socion/ui design system<br/>3D icons · teal #0F766E"]
        MC["mobile-core screens & components"]
        TT["ts-types contracts"]
    end
    CW[Customer web] --> UI
    PW[Partner web] --> UI
    AW[Admin web] --> UI
    CA[Customer Android/iOS] --> MC
    PA[Partner Android/iOS] --> MC
    AA[Admin Android/iOS] --> MC
    UI --> TT
    MC --> TT
```

### Authentication, authorization and tenant isolation

```mermaid
sequenceDiagram
    participant U as Client (web/mobile)
    participant API as FastAPI
    participant DB as PostgreSQL 16
    U->>API: HTTPS request + JWT (HttpOnly cookie / bearer)
    API->>API: Verify JWT, resolve role (RBAC) and tenant
    API->>DB: SET LOCAL app.current_tenant_id = :tenant_id
    DB-->>API: Rows filtered by tenant_isolation_policy (RLS)
    API-->>U: { success: true, data, meta } / RFC 7807 error
```

Every tenant-scoped table is protected:

```sql
ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <table_name> FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_policy ON <table_name>
    FOR ALL USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
```

### Deployment architecture and release governance

```mermaid
flowchart LR
    DEV["DEV<br/>Docker Compose<br/>sandbox adapters"] -->|CI + Change Impact Analysis| QA["QA<br/>isolated DB · Redis · S3 · keys"]
    QA -->|Explicit approval<br/>RELEASE_APPROVE_PROD<br/>+ verified DB backup| PROD["PROD"]
    PROD -.->|never direct| DEV
```

DEV, QA, and PROD are strictly separated (databases, Redis, S3, OAuth clients, billing and AI credentials). Promotion requires passing CI, Change Impact Analysis, QA verification, explicit `RELEASE_APPROVE_PROD`, and verified pre-deploy backups for migrations.

---

## 🔐 Security and Data Protection

- **Authentication** — JWT sessions with `HttpOnly; Secure; SameSite=Strict` cookies; Argon2id password hashing; email OTP challenges (salted HMAC-SHA256, CSPRNG).
- **RBAC** — role-scoped access per experience; admin/partner/customer capabilities never cross.
- **Tenant isolation** — PostgreSQL RLS with `FORCE ROW LEVEL SECURITY` and middleware-injected `app.current_tenant_id`.
- **API security** — versioned `/api/v1` contracts, standard success/RFC 7807 error envelopes, `Idempotency-Key` on mutating POSTs, Redis token-bucket rate limits.
- **Secrets & tokens** — zero secrets in code; OAuth tokens encrypted with **AES-256-GCM** using a fresh 12-byte IV per encryption (`iv + ciphertext + auth_tag`).
- **Network safety** — SSRF DNS validation blocking RFC 1918/3927 and link-local metadata addresses.
- **Webhooks** — HMAC signature verification with 5-minute replay rejection.
- **Consent management** — Voice AI requires documented consent evidence (`consent_reference`) before any transcript can be stored.
- **Auditability** — immutable audit logs with retention controls (service-account owned retention).
- **Environment safety** — sandbox/demo environments can never call live social APIs (`SandboxMockAdapter`).

---

## 🧪 Development and Setup

### Prerequisites

| Tool | Version |
|---|---|
| Node.js | ≥ 26.13.1 (pinned in `.node-version`) |
| pnpm | ≥ 12.25.1 (`packageManager` pin) |
| Python | 3.12+ (repo venv or `uv`) |
| Docker | with Docker Desktop / Compose |

### Installation

```bash
git clone https://github.com/SocionAI/SocionAI.git
cd SocionAI
pnpm install
```

### Environment configuration

```bash
cp .env.dev.example .env   # DEV values (Mailpit, local S3, sandbox adapters)
```

Separate templates exist for QA (`.env.qa.example`) and production (`.env.production.example`); environments are never shared. No secrets belong in the repository.

### Docker setup (DEV)

```bash
cp .env.dev.example .env.dev
docker compose -f docker-compose.yml -f infrastructure/docker/docker-compose.dev.yml --env-file .env.dev up -d --build
```

The DEV overlay publishes the three experiences on their canonical ports; `CUSTOMER_PORT`, `PARTNER_PORT` and `ADMIN_PORT` must stay distinct because the portals share the `localhost` cookie domain.

Default DEV services and ports (all configurable via the env file):

| Service | Port |
|---|---|
| Customer portal | `${CUSTOMER_PORT:-3000}` |
| Partner portal | `${PARTNER_PORT:-3001}` |
| Admin portal | `${ADMIN_PORT:-3002}` |
| Backend API | `${API_PORT:-8000}` |
| PostgreSQL 16 | 5432 |
| Redis 7.2 | 6379 |
| MinIO | 9000 / 9001 (console) |
| Mailpit (DEV mail) | 1025 SMTP / 8025 UI |

`RATE_LIMIT_ENABLED` (default `true`) controls the Redis request throttle on public auth endpoints; the DEV template disables it so repeated automated sign-ins stay deterministic.

### Database setup

Migrations run through Alembic (expand-and-contract; applied migrations are immutable history):

```bash
cd apps/backend
alembic upgrade head
```

### Seeded DEV accounts

`scripts/seed_default_accounts.py` seeds the DEV roles and `scripts/seed_dev_demo_data.py` adds demo records. Both require a development, testing or sandbox environment with sandbox mode on and an explicit `MIGRATION_DATABASE_URL`. Addresses resolve from one place (`DEFAULT_ROLES`), so no script hardcodes them.

| Experience | Role | Account |
|---|---|---|
| Admin Console (`:3002`) | Platform Administrator | `admin@socionai.example.com` |
| Customer Portal (`:3000`) | OWNER / ADMIN / MEMBER / COLLABORATOR / VIEWER | `owner@`, `orgadmin@`, `member@`, `collaborator@`, `viewer@socionai.example.com` |
| Partner Portal (`:3001`) | Agency OWNER | `agency@socionai.example.com` |

Seeded passwords are DEV-only placeholders in the seeder and in `docs/product/SERVICE_AND_MODULE_FUNCTIONAL_GUIDE.md`; they are never used outside local environments.

### Running applications

```bash
pnpm dev        # turbo: all web apps
pnpm build      # production builds
pnpm type-check # TypeScript strict checks
pnpm lint       # ESLint
pnpm test       # vitest unit suites
pnpm test:e2e   # Playwright end-to-end
pnpm cspell     # spell gate (domain words in cspell.json)
```

Backend tests: `pytest apps/backend/tests` (venv Python). On Windows, the provided `enterprise.ps1`/`setup_local.ps1` scripts bootstrap the local toolchain (pinned Node/pnpm/uv under `.local/tools`).

### Troubleshooting

- **Port conflicts** — override `CUSTOMER_PORT`/`PARTNER_PORT`/`ADMIN_PORT`/`API_PORT` in `.env`.
- **Mail not arriving** — use the Mailpit UI at `:8025` (DEV SMTP is `:1025`).
- **Node/pnpm version errors** — use the pinned toolchain in `.local/tools` or `nvm` with `.node-version`.
- **Frontend changes not visible** — portals run in Docker; rebuild the affected service after changing shared packages (`packages/ui`).

---

## 📁 Project Structure

```text
SocionAI/
├── apps/
│   ├── backend/                 # FastAPI modular monolith (Python)
│   │   └── app/modules/         # tenancy, identity, integrations, ai_engine,
│   │                            # publishing, approvals, inbox, campaigns,
│   │                            # billing, platform_ops, automation, seo, crm, ecosystem
│   ├── customer-portal/         # Next.js 16 customer web
│   ├── partner-portal/          # Next.js 16 partner web
│   ├── admin-portal/            # Next.js 16 admin web
│   └── {customer,partner,admin}-{android,ios}-app/   # Expo SDK 52+ mobile clients
├── packages/
│   ├── ui/                      # shared design system (Icon3D, controls, theme)
│   ├── mobile-core/             # shared mobile screens & components
│   ├── ts-types/                # shared TypeScript contracts
│   └── config/                  # shared tooling config
├── infrastructure/              # deployment & compose assets
├── scripts/                     # hooks, testing & operations scripts
├── tests/                       # cross-cutting E2E (Playwright)
├── docs/                        # architecture, product, deployment & audit docs
│   └── architecture/SAD.md      # System Architecture Document
└── docker-compose.yml           # DEV stack
```

---

## 🧭 Roadmap

| Status | Items |
|---|---|
| ✅ **Completed** | Modular monolith + module catalog; Multi-Tenancy Architecture with PostgreSQL RLS; three-experience separation (web + mobile); unified inbox, publishing, approvals; AI Studio with provider fallback and token/credit FinOps; integrations adapters incl. sandbox mocks; Stripe billing; audit-log immutability; RBAC; Voice AI consent-evidence gate; SocionAI rebrand end-to-end; 3D icon design system across portals; shared footer/header components with newsletter + social bar |
| 🔄 **In progress** | Full Playwright E2E coverage and cross-viewport responsive QA; mobile-core 3D icon rollout; admin-driven dynamic configuration propagation verification (banner/branding/CMS); documentation and test-case completion |
| 📋 **Planned** | Broader channel coverage and automation agents; deeper AI governance (evaluation, marketplace expansion); Marketing Automation remains **gated** on resolution and verification of critical audit findings |

---

## 🤝 Contribution and Development Guidelines

- **Git** — Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`); clean working trees; `main` is protected (no force-push).
- **Quality gates** — `ruff`, `pnpm lint`, `pnpm type-check`, `pnpm cspell` (register valid domain words in `cspell.json`), unit + E2E tests must pass before merge.
- **Architecture** — follow `AGENTS.md` and `docs/architecture/SAD.md`; module boundaries are enforced; contract/schema changes require an ADR in `docs/adr/`.
- **Database** — expand-and-contract Alembic migrations only; never edit applied migrations; index every FK and `(tenant_id, created_at DESC)` on tenant tables.
- **Security** — zero secrets in code or commits; RLS on every tenant table; never bypass tenant isolation; sandbox never touches live social APIs.
- **Releases** — DEV → QA → PROD only, with Change Impact Analysis, QA verification, explicit approval, and verified backups.
- **Governance flow** — diagnose → plan → confirm → execute → test → validate; approved control sets are locked (`docs/architecture/UI_UX_CONTROLS_LOCK.md`).

---

## ⚖️ Legal and Contact

- **Ownership** — SocionAI. Internal package/API identifiers may retain legacy names for compatibility.
- **Copyright** — © 2026 SocionAI All rights reserved.
- **Licensing** — This repository is proprietary software. No open-source license is granted by its presence on GitHub; contact the owners for licensing terms.
- **Contact** — via the [SocionAI GitHub organization](https://github.com/SocionAI).

---

<div align="center">
<sub>Built with care for customers, partners, and the teams who run them. 🌊</sub>
</div>