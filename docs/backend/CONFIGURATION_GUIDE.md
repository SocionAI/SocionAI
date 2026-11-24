# Backend Configuration & Environment Management Guide

**Document ID:** `BACKEND-CFG-2026-001`  
**Classification:** Configuration Management Specification  
**Reference File:** `apps/backend/.env.example`  

---

## 1. Configuration Precedence

1. Explicit environment variables passed to the process (e.g. via Docker, VPS systemd).
2. Local `.env` file in the working directory.
3. Fallback defaults declared in `app.core.config.Settings`.

---

## 2. Key Settings Reference

| Setting | Type | Default | Description |
| :--- | :---: | :--- | :--- |
| `ENVIRONMENT` | String | `development` | Operating mode (`development`, `staging`, `production`, `sandbox`). |
| `LOG_LEVEL` | String | `INFO` | Logging threshold (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |
| `DEBUG` | Boolean | `true` | Debug mode (must be `false` in production). |
| `ENABLE_SANDBOX_MODE` | Boolean | `true` | Deterministic mock adapter mode for zero-cost local execution. |
| `API_HOST` | String | `0.0.0.0` | Host binding for Uvicorn. |
| `API_PORT` | Integer | `8000` | Port binding for FastAPI backend. |
| `ALLOWED_HOSTS` | List | `["*"]` | Allowed host headers. Wildcards prohibited in production. |
| `MAX_REQUEST_SIZE_BYTES` | Integer | `10485760` | Maximum request body size (10 MB). Rejects larger payloads with HTTP 413. |
| `DATABASE_URL` | String | `postgresql+asyncpg://...` | Async SQLAlchemy PostgreSQL connection string. |
| `DATABASE_URL_SYNC` | String | `postgresql://...` | Synchronous PostgreSQL connection string for Alembic migrations. |
| `DB_POOL_SIZE` | Integer | `20` | Database connection pool capacity. |
| `DB_MAX_OVERFLOW` | Integer | `10` | Maximum overflow connections allowed above pool size. |
| `REDIS_URL` | String | `redis://.../0` | Redis cache and session store connection string. |
| `CELERY_BROKER_URL` | String | `redis://.../1` | Redis database 1 for Celery task queuing. |
| `CELERY_RESULT_BACKEND`| String | `redis://.../2` | Redis database 2 for Celery task results. |
| `JWT_SECRET_KEY` | String | (Dev secret) | Minimum 32-byte secret key for signing session tokens. |
| `AES_SECRET_KEY` | String | (Dev 32B Base64) | 32-byte Base64 key for AES-256-GCM token encryption. |
| `CORS_ORIGINS` | List | `["http://localhost:3000", ...]` | Allowed origins for cross-origin requests. |

---

## 3. Production Fail-Safe Validation

The Pydantic v2 `Settings` class executes `@model_validator(mode="after")` to guarantee that the application immediately aborts startup if running in production with insecure defaults:

1. `DEBUG` must be `False`.
2. `JWT_SECRET_KEY` must not start with `"dev_"` and must contain at least 32 characters.
3. `AES_SECRET_KEY` must not match the public development key.
4. `POSTGRES_PASSWORD` must not match `"dev_postgres_secret"`.
5. `REDIS_PASSWORD` must not match `"dev_redis_secret"`.
6. `ALLOWED_HOSTS` must not contain wildcard (`"*"`) entries.
