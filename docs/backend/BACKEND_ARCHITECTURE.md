# Backend Architecture Specification

**Document ID:** `BACKEND-ARCH-2026-001`  
**Classification:** Enterprise Backend Engineering Standard  
**Framework:** Python 3.12 + FastAPI + SQLAlchemy 2.0 + Celery + Redis 7.2  
**Pattern:** Modular Monolith with In-Process Boundaries  

---

## 1. Architectural Philosophy

The backend is built as an **in-process Modular Monolith**. All core services, database connections, and middleware reside in `apps/backend/app/core/`, while domain features are encapsulated within `apps/backend/app/modules/`.

```
apps/backend/
├── pyproject.toml                     # Python 3.12 dependency specifications (uv-compatible)
├── alembic.ini                        # Alembic async migration configuration
├── alembic/                           # Database migration scripts
│   ├── env.py                         # Async Alembic runner loading SQLAlchemy Base
│   └── versions/                      # Migration revisions
│       └── 20261124_0001_baseline_schema.py
├── app/
│   ├── main.py                        # FastAPI application factory & lifecycle events
│   ├── core/                          # Cross-cutting foundational infrastructure
│   │   ├── config.py                  # Pydantic v2 BaseSettings (validated environment)
│   │   ├── logging.py                 # Structured JSON & console logger with Request ID
│   │   ├── exceptions.py              # Centralized RFC 7807 problem details error handlers
│   │   ├── middleware.py              # Correlation ID injection & request timing middleware
│   │   ├── database.py                # Async engine, sessionmaker, pool reset hook, health check
│   │   ├── redis.py                   # Async Redis client pool & ping health check
│   │   └── celery_app.py              # Celery instance, queue definitions, serialization
│   ├── common/                        # Shared base models and DTO envelopes
│   │   ├── models.py                  # DeclarativeBase, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin
│   │   └── schemas.py                 # StandardResponseEnvelope, ErrorEnvelope, HealthResponse
│   └── modules/                       # Domain-isolated modules
│       ├── health/                    # Health & readiness inspection endpoints
│       └── sample_jobs/               # Foundation validation for Celery & Redis
└── tests/                             # Comprehensive Pytest test suite
```

---

## 2. Request Lifecycle & Middleware Pipeline

1. **Edge/Reverse Proxy:** Incoming HTTPS request arrives with TLS terminated at NGINX/Cloudflare.
2. **CORS Middleware:** Validates `Origin` header against `CORS_ORIGINS`.
3. **CorrelationIdMiddleware:** Extracts or generates a UUID4 `X-Request-ID`, binds it to `contextvars`, measures request latency, and injects `X-Response-Time-MS` header.
4. **Router & Dependency Injection:** FastAPI route executes with validated Pydantic v2 input DTOs.
5. **Database Session (`get_db_session`):** Asynchronous session checkout with automatic commit on success and rollback on exception.
6. **Exception Handlers:** Centralized handlers transform errors into RFC 7807 problem details envelopes.
