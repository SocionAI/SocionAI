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
│   │   ├── middleware.py              # Correlation ID & request size limit defense middleware
│   │   ├── database.py                # Async engine, sessionmaker, pool reset hook, health check
│   │   ├── redis.py                   # Async Redis client pool & ping health check
│   │   └── celery_app.py              # Celery instance, queue definitions, serialization
│   ├── common/                        # Shared base models and DTO envelopes
│   │   ├── models.py                  # DeclarativeBase, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin
│   │   └── schemas.py                 # StandardResponseEnvelope, ErrorEnvelope, HealthResponse
│   └── modules/                       # Domain-isolated modules
│       ├── health/                    # Health & readiness inspection endpoints
│       └── sample_jobs/               # Foundation validation for Celery & Redis
└── tests/                             # Comprehensive Pytest test suite (40 automated tests)
    ├── conftest.py                    # TestClient fixtures, AsyncClient, test settings
    ├── test_celery.py                 # Celery task execution & status query tests
    ├── test_config.py                 # Pydantic v2 settings & production fail-safe tests
    ├── test_database.py               # Database engine, mixins, session lifecycle tests
    ├── test_exceptions.py             # RFC 7807 error envelopes & custom exception tests
    ├── test_health.py                 # Liveness, readiness, and versioned health tests
    ├── test_main.py                   # OpenAPI schemas, docs, and lifespan lifecycle tests
    ├── test_middleware.py             # Correlation ID & request size limit middleware tests
    └── test_redis.py                  # Redis client pool, health check, and disconnect tests
```

---

## 2. Request Lifecycle & Middleware Pipeline

1. **Edge/Reverse Proxy:** Incoming HTTPS request arrives with TLS terminated at NGINX/Cloudflare.
2. **CORS Middleware:** Validates `Origin` header against `CORS_ORIGINS`.
3. **TrustedHostMiddleware:** Enforces valid `Host` header when `ALLOWED_HOSTS` is restricted.
4. **RequestSizeLimitMiddleware:** Inspects `Content-Length` header; rejects payloads exceeding `MAX_REQUEST_SIZE_BYTES` (default 10MB) with HTTP 413 RFC 7807 envelope.
5. **CorrelationIdMiddleware:** Extracts or generates a UUID4 `X-Request-ID`, binds it to `contextvars`, measures request latency, and injects `X-Response-Time-MS` header.
6. **Router & Dependency Injection:** FastAPI route executes with validated Pydantic v2 input DTOs.
7. **Database Session (`get_db_session`):** Asynchronous session checkout with automatic commit on success and rollback on exception.
8. **Exception Handlers:** Centralized handlers transform errors into RFC 7807 problem details envelopes.

---

## 3. Production Hardening & Security Controls

- **Fail-Safe Settings Validation:** `validate_production_configuration` prevents booting in production if `DEBUG=True`, default dev credentials are used, or wildcard hosts are permitted.
- **Sanitized Health Probes:** Database and Redis health checks return generic error descriptors in production to prevent leaking internal IPs, ports, or credentials.
