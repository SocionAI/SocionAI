# System Architecture Document (SAD)

Prompt 33 verification note: existing module presence and historical reports are
not current workflow verification. Remote deployment execution and completion
integration remain unavailable; release requests preserve pending state.
[ADR-0014](../adr/0014-audit-evidence-and-release-execution-truth.md) documents the
stabilization contract. Current user directives require SocionAI product identity
and latest stable versions verified for compatibility; older pins below are
historical architecture baselines, not a claim to latest-version support.

**Document ID:** `ARCH-SAD-001`  
**Classification:** Enterprise System Architecture Specification  
**Architecture Pattern:** Polyglot Monorepo & Modular Monolith  

---

## 1. Architectural Philosophy & Strategy

The platform is designed to resolve the tension between rapid feature innovation and enterprise-grade maintainability. Rather than introducing premature microservice sprawl, the backend is architected as an **in-process Modular Monolith** with strict domain boundaries, paired with dedicated asynchronous **Celery worker queues** for distributed processing.

```mermaid
flowchart TD
    subgraph PresentationTier["Presentation Tier (Client Applications)"]
        WEB_A["Admin Web Portal<br/>Next.js 15 (RSC + Tailwind)"]
        WEB_C["Customer & Agency Portal<br/>Next.js 15 (Client Optimistic UI)"]
        MOB["Mobile App (iOS & Android)<br/>React Native + Expo SDK 52"]
    end

    subgraph APITier["API Gateway & Middleware Layer"]
        INGRESS["Reverse Proxy / Cloud Ingress<br/>TLS Termination & DDoS Protection"]
        API["FastAPI Modular Monolith<br/>Tenant Context | RBAC Guard | Pydantic v2"]
    end

    subgraph ServiceModules["Modular Monolith Core Modules"]
        M1["Tenancy & Hierarchy"]
        M2["Identity & Access"]
        M3["Channel Adapters"]
        M4["AI Orchestration"]
        M5["Publishing & Calendar"]
        M6["Approvals & Collaboration"]
        M7["Unified Social Inbox"]
        M8["Billing & Subscriptions"]
        M9["Platform Ops & Release Governance"]
    end

    subgraph ProcessingTier["Asynchronous Processing Layer"]
        BROKER[("Redis 7 Broker")]
        W_PUB["Publishing Workers"]
        W_AI["AI / Media Workers"]
        W_SYNC["Channel Sync Workers"]
        BEAT["Celery Beat Scheduler"]
    end

    subgraph StorageTier["Data & Persistence Tier"]
        DB[("PostgreSQL 16<br/>RLS Enabled + pgvector")]
        CACHE[("Redis 7 Cache<br/>Sessions + Rate Limits")]
        OBJ[("S3 / MinIO<br/>Media Assets & Exports")]
    end

    PresentationTier --> INGRESS --> API
    API --> ServiceModules
    ServiceModules --> DB
    ServiceModules --> CACHE
    ServiceModules --> BROKER
    BROKER --> W_PUB & W_AI & W_SYNC
    BEAT --> BROKER
    W_PUB & W_AI & W_SYNC --> DB
    W_PUB & W_AI & W_SYNC --> OBJ
```

---

## 2. Technical Stack Definition

| Architectural Layer | Selected Technology | Version / Standard | Justification |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | Python + FastAPI | Python 3.15.2, FastAPI 0.165.0 | Asynchronous high-throughput, native OpenAPI schema generation, strict Pydantic v2 validation. |
| **Python Environment** | `uv` Package Manager | 0.13.10 | Deterministic virtual environment isolation; instant lockfile resolution. |
| **Database Engine** | PostgreSQL | Version 16.x | Native Row-Level Security (RLS) for tenant isolation; `pgvector` for semantic RAG search; JSONB attributes. |
| **ORM & Migrations** | SQLAlchemy + Alembic | SQLAlchemy 2.1.9 (async), Alembic 1.20.1 | Full async database engine (`asyncpg`); declarative typed mappings (`Mapped[...]`); robust schema migrations. |
| **Message Broker & Cache** | Redis | Version 7.2 | In-memory token bucket rate limiting, session caching, and low-latency Celery task broker. |
| **Distributed Workers** | Celery | Version 5.7.0 | Industry standard for Python background processing, automatic retries with exponential backoff, priority queues. |
| **Web Applications** | Next.js + React | Next.js 15, React 19, TS 5 | React Server Components for SEO and fast loading; client state hydration with TanStack Query. |
| **Mobile Application** | React Native + Expo | Expo SDK 58.1.0, React Native 0.88.1 | Single cross-platform codebase for iOS and Android; Expo Router; NativeWind styling parity with web. |
| **Monorepo Build System** | pnpm + Turborepo | pnpm 12.25.1, Turbo 2 | Strict dependency trees, zero phantom dependencies, distributed build artifact caching. |

---

## 3. High Availability, Fault Tolerance & Scaling

1. **API Gateway Horizontal Autoscaling:** FastAPI stateless container instances scale horizontally behind cloud load balancers based on CPU (> 70%) and concurrent request count.
2. **Worker Queue Independence:** Celery worker pools are segregated across distinct queues (`publishing`, `ai_generation`, `sync`, `default`). A surge in heavy AI media jobs never delays time-sensitive social publishing.
3. **Database Connection Pooling:** Backend uses `asyncpg` with a pooled session factory (`pool_size=20`, `max_overflow=10`). Read replicas handle read-heavy analytics queries.
4. **Circuit Breakers for External APIs:** All outbound HTTP calls to third-party networks (Google, Meta, LinkedIn, X) are wrapped in circuit breakers to prevent request pileup during external platform outages.
5. **Modular Campaign Orchestration & Email/OTP Layer (Prompt 32):** `apps/backend/app/modules/campaigns/` orchestrates omnichannel campaigns across `integrations`, `ai_engine`, `publishing`, `approvals`, `inbox`, `billing`, and `app/common/email.py` (`EmailService`, DEV SMTP capture `:1025` / `:8025`), paired with `app/common/pagination.py` and shared `@socion/ui` data/query/form primitives.


## 4. Authorized organization transactions during stabilization

Runtime database access uses restricted roles. After explicit authorization or
trusted organization bootstrap, owned API and shared worker sessions retain only
the verified organization UUID. Each transaction reapplies a local database setting;
close, reset and invalidate clear the session authorization. Connection reset and
role checks remain active. This supports service commits followed by protected
refreshes without extending authorization to another session or pooled connection.
See [ADR-0018](../adr/0018-trusted-organization-tenant-context.md) and
[ADR-0019](../adr/0019-authorized-organization-session-context.md).

## Current compiler and portal migration

The active source selects Next.js 16.4.6 with React 19.3.1, ESLint 10.16.0
and native TypeScript CLI 7.0.2. Framework integrations retain the separate
classic API compatibility package described in
[ADR-0024](../adr/0024-latest-web-compiler-tooling.md). Diagrams with older
framework versions describe the original baseline. Updated source requires
fresh browser, build and service verification before acceptance.

## Scheduled dispatch safety

The shared Celery configuration now selects a bounded Redis lease scheduler;
campaign transitions and budget alerts require tenant-scoped transactional row
claims. This is single-authority coordination, not quorum Redlock or exactly-once
delivery. See [ADR-0026](../adr/0026-scheduler-leases-and-idempotent-claims.md) for
production failover limits and required concurrency verification. Sandbox email
uses the transport boundary in
[ADR-0027](../adr/0027-sandbox-email-capture-boundary.md).


## Marketing Automation extension

The approved Prompt 33 extension remains inside the modular monolith. The common
`domain_events` outbox commits small allowlisted facts with their source changes.
Automation fans these out to immutable workflow versions and durable run/step
records. Active tenant transaction locks bound quotas, and controller row locks
span public-service actions while those existing services retain their commit
contracts. Domain effect receipts prevent recovery from overwriting subsequent
human edits. A full allowance preserves accepted fan-out predecessors and leaves
unfinished delivery pending. Celery and the existing leased scheduler execute
bounded sweeps; no additional runtime service is introduced.

See [ADR 0028](../adr/0028-durable-marketing-workflows.md) and the
[Marketing Automation acceptance plan](../product/MARKETING_AUTOMATION.md).

## Consolidated Analytics, BI & Reporting extension (Prompt 34)

`apps/backend/app/modules/analytics/` consolidates normalized metrics across all 10 integration adapters, campaigns, publishing schedules, and agency/multi-location portfolios into `analytics_daily_rollups`, with strict IANA timezone windowing, availability-state differentiation, formula-safe pure-Python PDF/XLSX/CSV exporters, `EmailService` scheduled delivery, optional `ai_engine` grounded insights, and `PlatformPermission.ANALYTICS_PLATFORM_VIEW` Admin BI. See [ADR-0029](../adr/0029-consolidated-analytics-bi-and-reporting.md) and [CONSOLIDATED_ANALYTICS_AND_BI.md](../analytics/CONSOLIDATED_ANALYTICS_AND_BI.md).

## Enterprise CRM, Lead Management & Customer Lifecycle extension (Prompt 35)

`apps/backend/app/modules/crm/` provides multi-tenant, RLS-enforced contacts, companies, leads, rule/AI scoring, sales pipelines/opportunities, tasks/activities, read-through unified customer timelines, dynamic/static segments, consent-gated 1:1 email/WhatsApp outreach, CSV/XLSX import/export, and CRM BI integrated with `inbox`, `automation`, `campaigns`, `analytics`, `ai_engine`, and `EmailService`. See [ADR-0030](../adr/0030-enterprise-crm-and-customer-lifecycle.md) and [ENTERPRISE_CRM_ARCHITECTURE.md](../crm/ENTERPRISE_CRM_ARCHITECTURE.md).

## Enterprise SEO & Social Media Optimization (SMO) extension (Prompt 36)

`apps/backend/app/modules/seo/` plus `apps/backend/app/modules/integrations/gsc/` provide multi-tenant, RLS-enforced website/domain registration, explicit DNS TXT / HTML file / `<meta>` ownership verification, SSRF-hardened website crawling and auditing (Technical, On-Page, Structured Data, Accessibility/UX heuristic scores), keyword tracking with explicit `MEASURED`/`ESTIMATED`/`UNAVAILABLE` provenance, Google Search Console read-only analytics and URL inspection, Local SEO NAP & GBP consistency + human-gated review reply drafts, public-only competitor snapshots, extensible encrypted-key backlink provider ports (`UNAVAILABLE` when unconfigured), 6-network SMO audits, FinOps-tracked AI SEO/SMO drafts, deduplicated recommendations, Celery audit schedules, `seo.*` automation triggers, and 10 SEO/SMO BI report templates. See [ADR-0031](../adr/0031-enterprise-seo-and-smo-architecture.md) and [docs/seo/README.md](../seo/README.md).
