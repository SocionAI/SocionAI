# Architecture Decision Records (ADR Master Log)

**Document ID:** `ARCH-DEC-001`  
**Classification:** Enterprise Architecture Governance & Decision History  

---

## 1. Summary of Architecture Decision Records

| ADR ID | Title | Status | Date | Decision Summary |
| :--- | :--- | :--- | :--- | :--- |
| **ADR-0001** | Modular Monolith & Polyglot Monorepo | **Accepted** | 2026-11-24 | Build as a modular monolith in a pnpm + uv monorepo to avoid premature microservice latency and overhead. |
| **ADR-0002** | PostgreSQL Row-Level Security for Tenancy | **Accepted** | 2026-11-24 | Enforce tenant data isolation at the database engine level via PostgreSQL RLS and session context. |
| **ADR-0003** | FastAPI Async Engine with SQLAlchemy 2.0 | **Accepted** | 2026-11-24 | Utilize asynchronous Python (`asyncpg` + FastAPI) for non-blocking I/O and typed Pydantic v2 schemas. |
| **ADR-0004** | Celery + Redis for Background Processing | **Accepted** | 2026-11-24 | Isolate long-running publishing, AI generation, and review sync into prioritized Celery worker queues. |
| **ADR-0005** | Next.js 15 App Router & React Native Expo | **Accepted** | 2026-11-24 | Unify web applications on Next.js 15 (React 19) and mobile on Expo SDK 52 with shared Tailwind design tokens. |
| **ADR-0006** | AES-256-GCM Encryption for OAuth Secrets | **Accepted** | 2026-11-24 | Protect all external third-party access and refresh tokens using authenticated symmetric encryption at rest. |
| **ADR-0007** | External Platform Integration Module (`integrations`) | **Accepted** | 2026-11-25 | Encapsulate OAuth, vault encryption, discovery, webhooks, and sync behind `IntegrationProviderAdapterPort` in `app/modules/integrations/` ([ADR-0002](../adr/0002-integration-framework-module.md)). |

---

## 2. Detailed Decision Records

### ADR-0002: PostgreSQL Row-Level Security (RLS) for Multi-Tenancy
- **Context:** Option C requires absolute data isolation between commercial SaaS tenants and enterprise departments on shared database hardware.
- **Decision:** Mandate `tenant_id: UUID` on all tenant-scoped tables and enable PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`). FastAPI middleware injects `SET LOCAL app.current_tenant_id = :id` for each database transaction.
- **Consequences:** Eliminates accidental cross-tenant data leaks; requires automated integration tests to verify RLS session variable enforcement.

### ADR-0004: Celery + Redis for Background Task Routing
- **Context:** Social publishing and AI media generation involve high latency and external rate limits that must never block the synchronous HTTP API.
- **Decision:** Adopt Celery with Redis as the message broker. Configure dedicated task queues: `publishing-priority`, `ai-generation-low`, `sync-normal`, `webhooks`.
- **Consequences:** Enables independent horizontal autoscaling of worker containers; requires Celery Beat for durable scheduled cron triggers.

### ADR-0006: AES-256-GCM OAuth Token Encryption
- **Context:** Storing raw social media OAuth tokens in plaintext creates severe compliance liabilities in the event of database exfiltration.
- **Decision:** Encrypt all OAuth access tokens, refresh tokens, and webhook secrets using AES-256-GCM before writing to PostgreSQL. Keys are stored in environment variables / cloud KMS.
- **Consequences:** Protects client social accounts; requires key rotation procedures in production.
