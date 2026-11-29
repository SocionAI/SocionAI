# System Architecture Document (SAD)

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
| **Backend Framework** | Python + FastAPI | Python 3.12, FastAPI ^0.115 | Asynchronous high-throughput, native OpenAPI schema generation, strict Pydantic v2 validation. |
| **Python Environment** | `uv` Package Manager | ^0.11.0 | Deterministic virtual environment isolation; instant lockfile resolution. |
| **Database Engine** | PostgreSQL | Version 16.x | Native Row-Level Security (RLS) for tenant isolation; `pgvector` for semantic RAG search; JSONB attributes. |
| **ORM & Migrations** | SQLAlchemy + Alembic | SQLAlchemy 2.0 (async), Alembic ^1.14 | Full async database engine (`asyncpg`); declarative typed mappings (`Mapped[...]`); robust schema migrations. |
| **Message Broker & Cache** | Redis | Version 7.2 | In-memory token bucket rate limiting, session caching, and low-latency Celery task broker. |
| **Distributed Workers** | Celery | Version 5.4 | Industry standard for Python background processing, automatic retries with exponential backoff, priority queues. |
| **Web Applications** | Next.js + React | Next.js 15, React 19, TS 5 | React Server Components for SEO and fast loading; client state hydration with TanStack Query. |
| **Mobile Application** | React Native + Expo | Expo SDK 52 | Single cross-platform codebase for iOS and Android; Expo Router; NativeWind styling parity with web. |
| **Monorepo Build System** | pnpm + Turborepo | pnpm 11, Turbo 2 | Strict dependency trees, zero phantom dependencies, distributed build artifact caching. |

---

## 3. High Availability, Fault Tolerance & Scaling

1. **API Gateway Horizontal Autoscaling:** FastAPI stateless container instances scale horizontally behind cloud load balancers based on CPU (> 70%) and concurrent request count.
2. **Worker Queue Independence:** Celery worker pools are segregated across distinct queues (`publishing`, `ai_generation`, `sync`, `default`). A surge in heavy AI media jobs never delays time-sensitive social publishing.
3. **Database Connection Pooling:** Backend uses `asyncpg` with a pooled session factory (`pool_size=20`, `max_overflow=10`). Read replicas handle read-heavy analytics queries.
4. **Circuit Breakers for External APIs:** All outbound HTTP calls to third-party networks (Google, Meta, LinkedIn, X) are wrapped in circuit breakers to prevent request pileup during external platform outages.
5. **Modular Campaign Orchestration & Email/OTP Layer (Prompt 32):** `apps/backend/app/modules/campaigns/` orchestrates omnichannel campaigns across `integrations`, `ai_engine`, `publishing`, `approvals`, `inbox`, `billing`, and `app/common/email.py` (`EmailService`, DEV SMTP capture `:1025` / `:8025`), paired with `app/common/pagination.py` and shared `@damco/ui` data/query/form primitives.
