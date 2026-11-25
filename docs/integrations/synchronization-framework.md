# Integration Synchronization & Background Job Framework

**Document ID:** `INT-SYNC-2026-001`  
**Module:** `apps/backend/app/modules/integrations/{services.py,tasks.py}`  
**Celery Queue:** `"sync"` (`Redis 7.2` broker)

---

## 1. Provider-Policy Sync Intervals (No Universal 5-Minute Polling)

While the platform baseline default is `DEFAULT_INTEGRATION_SYNC_INTERVAL_SECONDS = 300` (5 minutes), each provider explicitly enforces API-policy-safe polling intervals:

- **5 minutes (`300s`):** Google Business Profile (with Pub/Sub), Facebook Pages & Instagram Professional (with webhooks), WhatsApp health status (webhook-first).
- **10 minutes (`600s`):** Pinterest API `v5`.
- **15 minutes (`900s`):** LinkedIn (`/rest/`) & YouTube (`v3`, protecting 10,000 daily quota units).
- **30 minutes (`1800s`):** X API `v2` (conserving paid read quotas).
- **60 minutes (`3600s`):** Google Ads API `v18` (15k ops/day Basic tier) & Google Analytics GA4 (`v1beta`, 24–48h reporting latency).

---

## 2. Checkpoints, Idempotency & Duplicate Prevention

- **Modes:** `INITIAL`, `INCREMENTAL`, `MANUAL`, `SCHEDULED`, `WEBHOOK`.
- **Cursors:** `SyncCheckpoint` stores `(connection_id, resource_type) -> cursor_token` & `last_synced_at` cleanly across paginated loops.
- **Concurrency Guard:** `trigger_connection_sync` blocks concurrent duplicate `PENDING`/`RUNNING` jobs (`HTTP 409 Conflict`).
- **Tenant RLS Isolation in Workers:** Celery tasks (`run_integration_sync_task`) accept primitive UUID strings, instantiate a task-scoped `NullPool` async engine (safe across repeated `asyncio.run()` invocations), and execute `SELECT set_config('app.current_organization_id', :org_id, true);` prior to reading/updating tenant records.
