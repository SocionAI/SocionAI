---
name: celery-redis-workers
description: Guides asynchronous Celery task design, queue routing (publishing, ai_gen, sync, webhooks), Redis broker/Redlock Beat locking, idempotency, and retry safety in Social_Media_Tool (apps/backend).
---

# Celery & Redis Worker Engineering (`Social_Media_Tool`)

## Queue Topology & Routing
- Route background workloads strictly to the designated queues configured in `apps/backend/app/core/celery_app.py`: `publishing`, `ai_gen`, `sync`, `webhooks`.
- Never execute blocking third-party HTTP calls, media rendering, or long AI generations inside FastAPI async request handlers; enqueue an idempotent Celery task instead.

## Reliability & Multi-Tenant Guards
1. **Idempotent Payloads:** Pass explicit `tenant_id`, entity UUID, and idempotency key in every task payload; set `SET LOCAL app.current_tenant_id = :tenant_id` inside worker DB sessions before touching tenant-scoped ORM models.
2. **Single Beat Scheduler & Locking:** Celery Beat runs as a single instance coordinated by Redis/Redlock locks so scheduled token refreshes and post publishing never double-fire.
3. **Bounded Retries & Backoff:** Specify `autoretry_for`, `max_retries`, exponential backoff with jitter, and dead-letter/status recording (`last_error`) so failed external API calls never spin infinitely.
4. **Sandbox Isolation:** When `ENVIRONMENT` is `local`/`dev` or sandbox mode, worker adapters MUST use `SandboxMockAdapter` and never hit live Meta/Google/X/WhatsApp endpoints.
5. **Root-Cause Failure Reporting (`sp-systematic-debugging`):** On worker failures, check Redis connectivity, queue worker subscription, missing `.env` keys, DB RLS session context, and external provider rate limits; classify cleanly before editing.
