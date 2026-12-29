# Rate Limits, Error Classification & Circuit Breaker Resilience

**Document ID:** `INT-RES-2026-001`  
**Module:** `apps/backend/app/modules/integrations/resilience.py`

---

## 1. Per-Tenant / Per-Account Bucket Isolation

Rate-limit buckets use keys shaped strictly as:
```text
rl:{organization_id}:{provider_key}:{connection_id|org}
```
State is tracked independently in Redis counters (`socionai:int:rl:...`) and persisted in PostgreSQL `provider_rate_limit_states` (`ENABLE + FORCE ROW LEVEL SECURITY`). One tenant triggering upstream throttling (`HTTP 429` / `Retry-After`) never delays or trips the circuit breaker for unrelated tenants.

---

## 2. Error Classification & Non-Retry Law

`classify_provider_error()` maps failures into explicit categories:
- `PERMANENT_AUTH` (`401`, `invalid_grant`, `token_revoked`): **`should_retry = False`**. Immediately stops job retries and transitions connection to `REAUTHORIZATION_REQUIRED`.
- `PERMANENT_PERMISSION` (`403`, `insufficient_scope`, `app_not_approved`): **`should_retry = False`**.
- `RATE_LIMITED` / `QUOTA_EXHAUSTED` (`429`): **`should_retry = True`**. Applies `compute_backoff_seconds()` obeying upstream `Retry-After` headers with exponential growth plus `random.uniform(0, 1)` jitter.
- `TRANSIENT` (`500`, `502`, `503`, timeouts): **`should_retry = True`** with bounded `max_attempts = 5`.

---

## 3. Circuit Breaker State Machine

- `CLOSED`: Normal traffic allowed.
- `OPEN`: Tripped when consecutive failures reach `failure_threshold` (`3`), blocking requests with `HTTP 429 PROVIDER_RATE_LIMITED` for a `60s` cooldown.
- `HALF_OPEN`: Automatically entered after cooldown expiry; one successful call resets failure count to `0` (`CLOSED`), while a failure immediately re-opens the circuit.
