---
name: solution-architecture
description: Enforces modular monolith design, multi-tenancy models (Option C), service boundaries, API contracts, scalability topologies, and Architecture Decision Records (ADRs).
---

# Solution Architecture & System Design Skill

## Purpose
Guides architectural evaluation, domain boundary enforcement, multi-tenant isolation design, and architectural decision governance across the platform.

## When to Use
- When designing new domain modules in `apps/backend/app/modules/`.
- When making database schema or tenancy boundary decisions.
- When evaluating technology choices, scaling strategies, or connection pooling topologies.
- When drafting or reviewing Architecture Decision Records (ADRs).

## When Not to Use
- For writing routine endpoint handlers or UI components (use `python-fastapi` or `frontend-development`).
- For investigating specific third-party API rate limits (use `api-research`).

## Required Documentation References
- [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md)
- [`docs/architecture/TENANT_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/TENANT_ARCHITECTURE.md)
- [`docs/architecture/APPLICATION_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/APPLICATION_ARCHITECTURE.md)
- [`docs/architecture/RECOMMENDATIONS.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/RECOMMENDATIONS.md)

---

## Step-by-Step Architecture Workflow

```mermaid
flowchart TD
    REQ["Architectural Requirement"] --> BOUNDARY["1. Evaluate Domain Boundaries"]
    BOUNDARY --> TENANCY["2. Verify Tenancy Scoping (Option C RLS)"]
    TENANCY --> CONTRACT["3. Define Public DTOs & Service Contracts"]
    CONTRACT --> ASYNC_CHECK{"Is Operation Long-Running?"}
    ASYNC_CHECK -- Yes --> CELERY["4. Design Asynchronous Celery Queue Task"]
    ASYNC_CHECK -- No --> REST["4. Design Lean FastAPI Async Handler"]
    CELERY & REST --> ADR["5. Document Decision in docs/adr/"]
```

### 1. Modular Monolith Boundary Law
- Modules must be self-contained in `apps/backend/app/modules/<module_name>/`.
- Cross-module communication must **never** perform direct SQL table joins across domain boundaries. Always use public service methods or asynchronous domain events.

### 2. Multi-Tenancy Design Checklist
- [ ] Every tenant-scoped entity has `tenant_id: UUID` indexed with B-Tree.
- [ ] PostgreSQL Row-Level Security (RLS) policy is declared (`ENABLE ROW LEVEL SECURITY`).
- [ ] Dynamic connection router supports dedicated physical databases for enterprise tenants.
- [ ] Connection pool checkout/checkin listener issues `DISCARD ALL` to prevent dirty session carryover.

### 3. Architecture Decision Record (ADR) Standard
Any structural deviation or new system component must be recorded in `docs/adr/NNNN-<slug>.md` using the standard format:
- `Context & Problem Statement`
- `Decision Drivers`
- `Considered Options (Pros & Cons)`
- `Decision Outcome & Consequences`

## Completion Criteria & Expected Deliverables
- Clear domain boundary definitions with typed service contracts.
- Verified RLS tenancy policy specification.
- Formally recorded ADR committed to `docs/adr/`.
