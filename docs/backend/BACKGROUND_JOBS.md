# Background Jobs & Asynchronous Processing Standards

**Document ID:** `BACKEND-JOBS-2026-001`  
**Classification:** Distributed Asynchronous Task Architecture  
**Broker & Backend:** Redis 7.2  
**Task Worker:** Celery 5.4+  

---

## 1. Task Queue Architecture

Celery tasks are partitioned into isolated priority queues:

| Queue Name | Purpose | Concurrency Model |
| :--- | :--- | :--- |
| `publishing` | Social media post dispatch and schedule execution | High I/O concurrency |
| `ai_gen` | LLM generation, image creation, video briefs | Rate-limited / Token-metered |
| `sync` | Webhook ingestion and account metrics synchronization | Periodic / Batch |
| `default` | General maintenance, cache warming, validation jobs | Standard worker pool |

---

## 2. Task Idempotency & Primitive Payloads

- **Rule 1:** Tasks must only accept primitive data types (`str`, `int`, `dict`) or UUID strings. Never pass SQLAlchemy model instances across the Redis broker.
- **Rule 2:** Every task must be idempotent. If retried after network interruption, executing the task twice must not produce duplicate social media posts or duplicate charges.

---

## 3. Worker Execution Commands

```powershell
# Run Celery worker for local development:
uv run celery -A app.core.celery_app worker -l info -Q default,publishing,ai_gen,sync

# Inspect active Celery queues:
uv run celery -A app.core.celery_app inspect active
```
