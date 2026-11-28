# Publishing Queue, Celery Workers, Locking & Reconciliation

## 1. Execution & Concurrency Safeguards
All background publishing tasks run on Celery's dedicated `publishing` queue (`app/modules/publishing/tasks.py`), swept every `60` seconds by Celery Beat (`publishing-scheduler-sweep`).

1. **Tenant-Isolated Sweeps:** `_find_orgs_with_due_publishing_work()` iterates active organizations setting `SELECT set_config('app.current_organization_id', :org_id, true)` before querying due targets under forced PostgreSQL RLS.
2. **Redis Distributed Lock:** Every worker acquisition calls `redis.set("pub:lock:target:{id}", token, nx=True, px=120000)` and releases atomically via compare-and-delete Lua script in `finally`.
3. **Database Row Lock:** `SELECT ... FROM publishing_targets WHERE id = :id FOR UPDATE SKIP LOCKED` guarantees two concurrent workers can never execute the same `PublishingTarget`.
4. **Stable Target Idempotency Key:** Adapters receive deterministic `idempotency_key = f"pubtgt_{target.id}"` so downstream channel services deduplicate across transient retries.

---

## 2. State Machine & Retry Policy
- **Allowed Transitions (`state_machine.py`):** Enforced via `validate_target_transition()`, preventing illegal jumps out of terminal states (`PUBLISHED`, `CANCELLED`).
- **Exponential Retry Backoff:** Transient failures (`5xx`, timeouts, `429` rate limits) schedule `next_retry_at = now + min(900s, 30s * 2^(attempt_count - 1))` up to `max_attempts` (`3`).
- **Permanent Auth Halt:** `401` / `invalid_grant` / `token_revoked` / missing scopes classify as `PERMANENT_AUTH` or `PERMANENT_PERMISSION`, transitioning immediately to `REQUIRES_ATTENTION`, clearing `next_retry_at`, halting automated retries, and emitting a deduplicated `ACCOUNT_REAUTH_REQUIRED` notification.

---

## 3. Worker Crash Recovery & Ambiguous Reconciliation
If a worker crashes mid-request (target left in `PROCESSING` or `PUBLISHING` beyond 15 minutes):
1. `recover_stale_targets_for_org()` resets stuck targets back to `SCHEDULED` and flags `ambiguous_provider_state = True`.
2. When re-acquired, `_execute_target_internal()` invokes `adapter.reconcile(...)` **before** calling `adapter.publish(...)`.
3. If the remote platform confirms the post already published (`MetaSocialPost`, `GoogleBusinessPost`, `LinkedInPost`, `XPost`, `YouTubeVideo`, `PinterestPin`), the target transitions directly to `PUBLISHED` (`PublishingAttemptStatus.RECONCILED_PUBLISHED`), preventing duplicate posts.
