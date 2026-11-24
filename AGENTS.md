# AGENTS.md — Universal AI Engineering Charter & Operating Standard

> **Target Systems:** Google Antigravity IDE, Gemini CLI, OpenAI Codex, Claude Code, Cursor, and Agent Skills-compatible tools.  
> **Repository:** Enterprise AI Business Growth & Marketing Automation Platform  
> **Architecture Model:** Polyglot Monorepo & Modular Monolith  
> **Tenancy Model:** Dual Internal Enterprise + Commercial Multi-Tenant SaaS (Option C) + Sandbox Mode  

---

## 1. Prime Directive & Engineering Governance

All AI coding agents operating within this repository must adhere to the **Universal Engineering Governance Lifecycle**:

```text
DIAGNOSE  ───►  PLAN  ───►  CONFIRM  ───►  EXECUTE  ───►  TEST  ───►  VALIDATE
```

### The Absolute Governance Rule
> **NO AGENT MAY MODIFY APPLICATION OR PROJECT CODE BEFORE DIAGNOSING THE TASK, CREATING A DETAILED IMPLEMENTATION PLAN, PRESENTING THAT PLAN TO THE USER, AND RECEIVING EXPLICIT USER CONFIRMATION.**

### Task State Transitions
1. `[INSPECTING / DIAGNOSING]`: Inspect existing files, configuration, schemas, and dependencies. Never guess or hallucinate.
2. `[PLANNING]`: Formulate an explicit, step-by-step implementation plan including files to create/modify, schema changes, and verification commands.
3. `[AWAITING_CONFIRMATION]`: **STOP POINT**. Present the plan and wait for the user to confirm (e.g., "Approved", "Proceed", "Yes").
4. `[IMPLEMENTING]`: Follow the confirmed plan incrementally without introducing speculative abstractions.
5. `[TESTING & VALIDATION]`: Execute unit/integration tests, type checks, and linting. Never claim success without verifiable test execution output.

---

## 2. Platform Architecture Principles

### 2.1 Modular Monolith First
- All backend services live within `apps/backend/` as cohesive domain modules with strict public interfaces.
- **Do not introduce premature microservices.** Service extraction is only permitted when justified by distinct scaling bottlenecks or independent team ownership.
- Inter-module communication within the backend is synchronous via Python interfaces or asynchronous via the internal Celery event queue.

### 2.2 Polyglot Monorepo Organization
```text
/
├── .agents/                 # AI Agent Skills, Rules, Hooks, and MCP configs
├── AGENTS.md                # This master charter
├── GEMINI.md                # Gemini CLI & Antigravity IDE configuration
├── apps/
│   ├── mobile/              # React Native + Expo (Android & iOS)
│   ├── web-admin/           # Next.js 15 + React 19 + TypeScript (Enterprise Admin Portal)
│   ├── web-customer/        # Next.js 15 + React 19 + TypeScript (Customer & Agency Portal)
│   └── backend/             # Python + FastAPI + SQLAlchemy 2.0 + Celery
├── packages/
│   ├── ui/                  # Shared UI components & design system (Tailwind + Radix)
│   ├── ts-types/            # Shared TypeScript DTOs generated from FastAPI OpenAPI
│   └── config/              # Shared ESLint, Prettier, and TypeScript configurations
├── infrastructure/
│   ├── docker/              # Docker Compose (PostgreSQL 16, Redis 7, MinIO, Workers)
│   └── scripts/             # Local dev setup and database seed scripts
└── docs/                    # Architecture Decision Records (ADRs) & documentation
```

### 2.3 Strict Multi-Tenancy (Option C)
- **Hierarchy:** `Tenant` (Enterprise or Agency) ➔ `Organization` ➔ `Business / Brand` ➔ `Location` ➔ `Channel Accounts`.
- **Row-Level Security (RLS):** All tenant-scoped tables must feature a `tenant_id` column indexed with b-tree and protected by PostgreSQL Row-Level Security.
- **Session Scoping:** The backend FastAPI middleware extracts the tenant context and sets `app.current_tenant_id` in PostgreSQL for every transaction.
- **Environment Modes:**
  1. *Internal Enterprise:* Locked single-tenant enterprise mode with department RBAC.
  2. *Commercial SaaS:* Multi-tenant shared infrastructure with usage metering.
  3. *Demo / Sandbox:* Deterministic mock adapters; zero external API charges or live social media side effects.

---

## 3. Technology Stack Standards

| Layer | Standard Technology | Version / Rule |
| :--- | :--- | :--- |
| **Backend API** | Python + FastAPI | Python 3.12 managed via `uv`. Pydantic v2 for validation. |
| **Database & ORM** | PostgreSQL 16 + SQLAlchemy 2.0 | Async engine (`asyncpg`). Explicit relationships and type hints. |
| **Migrations** | Alembic | All schema mutations must have up/down revisions. Zero data loss. |
| **Task Queue & Broker** | Celery + Redis | Isolated queues (`publishing`, `ai_gen`, `sync`). Celery Beat for cron. |
| **Admin Web App** | Next.js 15 (App Router) + TypeScript | React 19, Server Components where applicable, Tailwind CSS. |
| **Customer Web App** | Next.js 15 (App Router) + TypeScript | React 19, client-side optimistic UI, TanStack Query, Zustand. |
| **Mobile App** | React Native + Expo | Expo SDK 52+, Expo Router, NativeWind (Tailwind). |
| **JS/TS Monorepo** | pnpm + Turborepo | `pnpm 11+`. Isolated dependencies, intelligent build caching. |

---

## 4. Universal Agent Safety & Data Loss Prevention

1. **Database Destructive Actions Prohibited**:
   - Never execute `DROP TABLE`, `TRUNCATE`, or unconstrained `DELETE` without explicit multi-step authorization.
   - Always run pre-flight checks on existing records before column type migrations.
2. **Secrets Protection**:
   - Never commit or print raw API tokens, OAuth secrets, private keys, or passwords.
   - Store OAuth credentials encrypted at rest using AES-256-GCM.
3. **External Social Media Side Effects**:
   - In Sandbox/Demo mode, social media posting adapters MUST NOT hit live external APIs.
   - External provider interactions must implement circuit breakers, token bucket rate limiters, and exponential backoff retry policies.

---

## 5. Cross-Agent Portability Guide

If executing under:
- **Google Antigravity IDE:** Custom skills in `.agents/skills/` are discovered automatically. Hierarchical rules in `.agents/rules/` are loaded progressively.
- **Gemini CLI:** Follows rules linked in `GEMINI.md`. Run commands via CLI tools.
- **OpenAI Codex / CLI:** Follows the instructions in `AGENTS.md`. Agent Skills in `.agents/skills/*/SKILL.md` can be read as standard markdown runbooks.
- **Claude Code / Cursor:** Respects `.agents/rules/*.md` and root architectural guidelines.
