# ADR 0001: Adoption of Polyglot Monorepo and Modular Monolith Architecture

- **Status:** Accepted
- **Date:** 2026-11-24
- **Decision Makers:** Principal Enterprise Solution Architect, Technical Product Architect

---

## Context and Problem Statement
The platform must support three client applications (Admin Web Portal, Customer Web Portal, and Mobile Application) backed by an asynchronous Python API with distributed Celery workers. We need to decide on repository structure (monorepo vs polyrepo) and backend architecture (modular monolith vs microservices).

---

## Decision Drivers
1. **Developer Velocity:** Rapid cross-cutting feature development without cross-repo coordination friction.
2. **Type Safety & Contract Sharing:** Automatic synchronization of OpenAPI schemas and TypeScript DTOs.
3. **Operational Simplicity:** Zero premature distributed system overhead (avoiding distributed tracing, network latency, multiple CI/CD pipelines, and network partitions).
4. **Future Extraction Readiness:** Designing clear module boundaries so individual services can be extracted into microservices when justified by scale.

---

## Considered Options
1. **Option A: Polyrepo with Distributed Microservices**
   - *Pros:* Complete decoupling of services.
   - *Cons:* Extremely high operational overhead, distributed transaction complexity, contract drift, and slower early-stage velocity.
2. **Option B: Polyglot Monorepo with Modular Monolith Backend (Selected)**
   - *Pros:* Single source of truth, shared CI/CD, unified multi-agent governance (`AGENTS.md`), simple deployment, in-process ACID transactions where appropriate, and clean module boundaries for future service extraction.
   - *Cons:* Requires discipline to avoid cross-module direct database queries (enforced via `.agents/rules/01-architecture.md`).

---

## Decision Outcome
Adopt **Option B: Polyglot Monorepo with Modular Monolith Backend**.
- **Frontend/Mobile:** Managed via `pnpm` workspaces and Turborepo.
- **Backend:** Python + FastAPI managed via `uv`, with Celery for background asynchronous tasks.
- **Data Layer:** PostgreSQL 16 with Row-Level Security for multi-tenancy.
