# Backend Testing Guide & Quality Standards

**Document ID:** `BACKEND-TEST-2026-001`  
**Classification:** Test Automation Runbook  
**Test Framework:** Pytest 8.3+ + pytest-asyncio + HTTPX  

---

## 1. Test Architecture & Directory Structure

All backend tests are located in `apps/backend/tests/`:

- `conftest.py`: TestClient fixtures, AsyncClient fixtures, and isolated test settings.
- `test_main.py`: Application startup, lifespan context manager, OpenAPI schema generation, Swagger UI & ReDoc endpoints, and CORS pre-flight validation.
- `test_health.py`: Health endpoints (`/health`, `/health/live`, `/health/ready`, `/api/v1/health`) distinguishing application availability from dependency availability.
- `test_config.py`: Pydantic v2 settings parsing, comma-separated array conversion, and production fail-safe validation.
- `test_database.py`: Model mixins (UUID, timestamps, soft-delete), connection health check success/failure/sanitization, and `get_db_session` commit/rollback lifecycle.
- `test_redis.py`: Redis client connection lifecycle, ping health check success/failure, sanitized error reporting, and pool disconnection.
- `test_middleware.py`: Request correlation ID generation, propagation, response headers, and request body size limit enforcement (HTTP 413).
- `test_exceptions.py`: Centralized RFC 7807 problem details error handling envelopes for 404, 422, and custom domain exceptions (`ResourceNotFoundException`, `ValidationException`, `BasePlatformException`).
- `test_celery.py`: Celery task execution, async job submission (`POST /api/v1/jobs/sample`), and job status querying (`GET /api/v1/jobs/sample/{job_id}`).

---

## 2. Test Execution Commands

```powershell
# Execute the complete backend test suite:
uv run pytest apps/backend/tests -v

# Execute with test coverage metrics:
uv run pytest apps/backend/tests --cov=app --cov-report=term-missing

# Execute specific test module:
uv run pytest apps/backend/tests/test_health.py -v
```

---

## 3. Quality Gates & Verification Baseline

Before completing any backend milestone:
1. All Pytest test suites must execute cleanly with 100% pass rate.
2. `uv run ruff check apps/backend` must report `All checks passed!`.
3. `uv run ruff format --check apps/backend` must report 0 files to reformat.
4. `npx cspell lint` must report 0 spelling issues.
