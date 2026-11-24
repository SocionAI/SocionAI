---
name: project-orchestrator
description: Master task routing, repository navigation, and milestone planning across the polyglot monorepo.
---

# Project Orchestrator Skill

## Purpose
Coordinates multi-domain engineering tasks across the polyglot monorepo by routing work to the appropriate specialized open Agent Skills.

## Task Routing Matrix
- **Business requirements, user stories, MVP scope:** ➔ Activate `product-discovery`.
- **System boundaries, multi-tenancy, ADRs, scalability:** ➔ Activate `solution-architecture`.
- **Third-party APIs (GBP, Meta, LinkedIn, X, WA, Ads, GA4):** ➔ Activate `api-research`.
- **FastAPI backend, Pydantic schemas, Celery tasks:** ➔ Activate `python-fastapi`.
- **PostgreSQL 16, SQLAlchemy models, Alembic, RLS:** ➔ Activate `database-engineering`.
- **Next.js 15, React 19, TypeScript, web UI:** ➔ Activate `frontend-development`.
- **React Native, Expo SDK 52, iOS & Android:** ➔ Activate `mobile-development`.
- **OAuth handshakes, token vault, webhooks, sandbox mocks:** ➔ Activate `integration-engineering`.

## Cross-Cutting Verification Checklist
1. Ensure API DTO changes in `apps/backend/` are synchronized with `packages/ts-types/`.
2. Verify that tenant isolation (RLS) is maintained on all tenant-scoped queries.
3. Verify that asynchronous background jobs are routed to designated Celery queues.
4. Ensure `docs/project-management/IMPLEMENTATION_STATUS.md` is updated upon task completion.
