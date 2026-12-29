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
- **Multi-LLM routing, fallback, FinOps token accounting:** ➔ Activate `ai-orchestration`.
- **Stripe billing, entitlements, usage-based metering, grace periods:** ➔ Activate `subscription-engine`.
- **Pytest, Playwright, Testcontainers, RLS regression tests:** ➔ Activate `automated-testing`.
- **OWASP audits, AES-GCM IV validation, SSRF defense:** ➔ Activate `security-review`.
- **Peer code reviews, architecture consistency, test verification:** ➔ Activate `code-review`.
- **PRD/SAD synchronization, data dictionary, status tracking:** ➔ Activate `documentation-management`.
- **Async background jobs, Redis/Redlock Beat, queues:** ➔ Activate `celery-redis-workers`.
- **Responsive UI (Portrait/Landscape, mobile/footer menu), console & `cspell`:** ➔ Activate `ui-responsiveness-qa`.
- **Git dirty-tree safety & local/remote sync:** ➔ Activate `repository-sync`.
- **QA Excel register, bug tracking, HTML & ZIP evidence:** ➔ Activate `test-case-excel-manager`.
- **Process discipline (`T2`–`T4` brainstorm, plan, TDD, debug, verify, review):** ➔ Activate `sp-workflow` (`sp-*`).

## Cross-Cutting Verification Checklist
1. Ensure API DTO changes in `apps/backend/` are synchronized with `packages/ts-types/`.
2. Verify that tenant isolation (RLS) is maintained on all tenant-scoped queries.
3. Verify that asynchronous background jobs are routed to designated Celery queues.
4. Ensure `docs/project-management/IMPLEMENTATION_STATUS.md` is updated upon task completion.
5. Verify zero console problems (errors, deprecation warnings) and maintain `cspell.json` before running test suites.
6. Confirm list endpoints/UI reuse `app/common/pagination.py` and `@socion/ui` data/filter/loading primitives, and email/OTP flows reuse `app/common/email.py` & DEV mail capture.
7. Enforce `ai-credit-optimizer` (`T0`–`T4` token scales, `git grep`/`Select-String` excluding heavy paths/lockfiles, bounded reads, minimal diffs), ask clarifying options on gaps, diagnose Root Cause + Ownership (`This Repo` vs `External Team`) on failures, preserve dirty trees (`repository-sync`), check responsive UI (`ui-responsiveness-qa`), and append the mandatory Token + Test/Spell summary footer.
