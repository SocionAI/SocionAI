# Backend Testing Guide & Quality Standards

**Document ID:** `BACKEND-TEST-2026-001`  
**Classification:** Test Automation Runbook  
**Test Framework:** Pytest 8.3+ + pytest-asyncio + HTTPX  

---

## 1. Test Architecture & Directory Structure

All backend tests are located in `apps/backend/tests/`:

- `conftest.py`: TestClient fixtures, AsyncClient fixtures, and isolated test settings.
- `test_main.py`: Application startup, OpenAPI schema generation, Swagger UI & ReDoc endpoints.
- `test_health.py`: Health endpoints (`/health`, `/health/live`, `/health/ready`, `/api/v1/health`).
- `test_config.py`: Pydantic v2 settings parsing and validation rules.
- `test_database.py`: Model mixins (UUID, timestamps, soft-delete) and DeclarativeBase metadata.
- `test_redis.py`: Redis client connection lifecycle and mock ping health check.
- `test_middleware.py`: Request correlation ID generation, propagation, and timing headers.
- `test_exceptions.py`: Centralized RFC 7807 error handling envelopes.
- `test_celery.py`: Celery task execution and asynchronous status querying.

---

## 2. Test Execution Commands

```powershell
# Execute the complete backend test suite:
uv run pytest apps/backend/tests -v

# Execute specific test module:
uv run pytest apps/backend/tests/test_health.py -v

# Run with test coverage report:
uv run pytest apps/backend/tests --cov=app --cov-report=term-missing
```
