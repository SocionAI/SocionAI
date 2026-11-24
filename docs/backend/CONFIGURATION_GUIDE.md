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
| `DATABASE_URL` | String | `postgresql+asyncpg://...` | Async SQLAlchemy PostgreSQL connection string. |
| `REDIS_URL` | String | `redis://...` | Redis cache and session store connection string. |
| `CELERY_BROKER_URL` | String | `redis://.../1` | Redis database 1 for Celery task queuing. |
| `CELERY_RESULT_BACKEND`| String | `redis://.../2` | Redis database 2 for Celery task results. |
| `JWT_SECRET_KEY` | String | (Dev secret) | Minimum 32-byte secret key for signing session tokens. |
| `AES_SECRET_KEY` | String | (Dev 32B Base64) | 32-byte Base64 key for AES-256-GCM token encryption. |
| `CORS_ORIGINS` | List | `["http://localhost:3000", ...]` | Allowed origins for cross-origin requests. |
