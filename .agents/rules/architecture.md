---
name: architecture
description: Enforces modular monolith boundaries, API-first design, multi-tenancy, and ADR documentation.
always_on: true
---

# Architecture Governance Rules

## 1. Modular Monolith Architecture
- The system must be developed as an in-process Modular Monolith located under `apps/backend/app/modules/`.
- No premature microservices are permitted. Microservice extraction is strictly prohibited unless justified by documented scale bottlenecks and approved by an Architecture Decision Record (ADR).

## 2. Clear Module Boundaries & Separation of Concerns
- Every domain module must maintain strict internal layering:
  - `models/`: SQLAlchemy 2.0 ORM models (private to the module).
  - `schemas/`: Pydantic v2 request/response contracts (public).
  - `services/`: Business logic, domain invariants, and repository calls (public).
  - `ports/`: Abstract interfaces for external dependencies (adapters, third-party APIs).
  - `router.py`: FastAPI endpoints exposing the domain capabilities.
- Direct cross-module database table joins or direct ORM model queries from foreign modules are strictly forbidden. Cross-module communication must use public service methods or asynchronous domain events.
- `platform_ops` Control Center aggregations (`apps/backend/app/modules/platform_ops/service.py`) must strictly call public cross-module summary functions and never directly inspect internal tables of domain modules.

## 2.1 Environment Separation Architecture (DEV / QA / PROD)
- Every runtime tier (`DEV`, `QA`, `PROD`) must have strictly isolated databases, Redis brokers, object storage buckets, domain URLs, and cryptographic/OAuth/AI credentials defined in `.env.*.example` and `docs/deployment/ENVIRONMENT_MATRIX.md`.

## 3. API-First Development & Contract Standards
- All capabilities must be designed API-first with typed Pydantic v2 schemas and OpenAPI 3.1 annotations.
- API endpoints must adhere to RESTful conventions under `/api/v1/`, return standardized response envelopes (`{ success: true, data: {...}, meta: {...} }`), and format errors according to RFC 7807.
- Mutating endpoints require `Idempotency-Key: <UUID>` header support.

## 4. Multi-Tenant Architecture (Option C)
- All tenant-scoped entities must feature a `tenant_id: UUID` column indexed with b-tree.
- PostgreSQL Row-Level Security (RLS) is non-negotiable on all tenant entities.
- Dynamic connection routing must support dedicated schemas or databases for enterprise isolation requirements.

## 5. Documented Architectural Decisions
- Any structural modification, schema alteration, or third-party service introduction must be recorded as an Architecture Decision Record (ADR) in `docs/adr/`.
