# External Platform Integration Framework Architecture

**Document ID:** `INT-FRAMEWORK-2026-001`  
**Module:** `apps/backend/app/modules/integrations/`  
**API Prefix:** `/api/v1/integrations`

---

## 1. Architectural Pattern

Built strictly within the **in-process Modular Monolith** architecture (see [ADR-0002](../adr/0002-integration-framework-module.md)) paired with Celery workers on Redis for non-blocking background synchronization and webhook processing:

```mermaid
flowchart LR
    API["FastAPI Router<br/>/api/v1/integrations/*"] --> SVC["Integration Services<br/>RBAC + Tenancy + Quotas"]
    SVC --> PORT["IntegrationProviderAdapterPort"]
    PORT --> MOCK["SandboxMockIntegrationAdapter<br/>(Zero External HTTP Calls)"]
    PORT --> FUTURE["Production Provider Adapters<br/>(Awaiting Live Credentials in Prompt 18+)"]
    SVC --> VAULT["TokenVaultService<br/>AES-256-GCM + Unique 12B IV + KMS"]
    SVC --> RES["Resilience Layer<br/>Rate Limit + Jitter Backoff + Circuit Breaker"]
    SVC --> CELERY["Celery 'sync' Queue (Redis 7)"]
    CELERY --> DB[("PostgreSQL 16 (RLS)<br/>app.current_organization_id")]
    SVC --> DB
```

---

## 2. Core Components

| Component | Path | Responsibility |
| :--- | :--- | :--- |
| **Domain Models** | `apps/backend/app/modules/integrations/models.py` | 16 normalized ORM models spanning catalogue, OAuth sessions, encrypted vault credentials, discovered accounts, business mappings, webhooks, sync state, and audit logs. |
| **Adapter Port & Mock** | `ports/base.py`, `adapters/mock.py`, `adapters/factory.py` | Uniform `IntegrationProviderAdapterPort` interface with deterministic `SandboxMockIntegrationAdapter` for all 10 initial providers. |
| **Token Vault** | `apps/backend/app/modules/integrations/vault.py` | `KeyManagementProvider` abstraction (`LocalEnvKeyManagementProvider`), AES-256-GCM ciphertext storage with tenant AAD, key rotation, and recursive secret redaction. |
| **Resilience** | `apps/backend/app/modules/integrations/resilience.py` | Isolated per-tenant Redis + DB rate-limit buckets, error classification, full-jitter exponential backoff, `Retry-After` handling, and circuit breakers. |
| **Worker Tasks** | `apps/backend/app/modules/integrations/tasks.py` | Asynchronous `run_integration_sync_task` and `process_webhook_event_task` on the `"sync"` Celery queue using tenant-scoped PostgreSQL RLS transactions. |

---

## 3. Ownership & Multi-Tenant Boundaries

- Every connection belongs explicitly to an `organization_id` and optionally scopes down to `business_id` and `location_id`.
- Agencies do not implicitly inherit client integrations; delegated access passes through `TenantContext.allows_business()` and `authorize_business_access()`.
- Prompt 15 commercial entitlements (`integration.connections.max`, category caps) are enforced under `SELECT ... FROM organizations ... FOR UPDATE` row locks.
