---
name: project-orchestrator
description: Master task routing, repository navigation, and milestone planning for the Enterprise AI Platform.
---

# Project Orchestrator Skill

## Purpose
Coordinates multi-module tasks across the polyglot monorepo (Backend FastAPI, Next.js Admin, Next.js Customer, React Native Mobile).

## Routing Guidelines
- When a task touches database schemas or migrations: Route to `db-migration-guardian` and `backend-fastapi-guidelines`.
- When a task touches backend APIs, Celery workers, or AI generation engines: Route to `backend-fastapi-guidelines`.
- When a task touches web portals or admin dashboards: Route to `frontend-nextjs-guidelines`.
- When a task touches mobile client apps: Route to `mobile-expo-guidelines`.

## Cross-Cutting Verification Checklist
1. Ensure API DTO changes in `apps/backend/` are propagated to `packages/ts-types/`.
2. Ensure tenant isolation rules are never bypassed.
3. Verify that new background tasks are registered in Celery task router.
