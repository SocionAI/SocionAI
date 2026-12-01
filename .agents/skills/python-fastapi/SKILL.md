---
name: python-fastapi
description: Guides development of the Python 3.12 FastAPI backend, Pydantic v2 schemas, SQLAlchemy 2.0 async ORM, Celery background tasks, and Pytest suites.
---

# Python FastAPI Backend Engineering Skill

The active user instruction requires the latest stable Python verified from its
maintainer. Older version examples below describe the historical baseline;
they must not cause a silent downgrade or unsupported latest-version claim.

## Purpose
Enforces architectural patterns, asynchronous standards, validation conventions, and testing practices for the `apps/backend/` modular monolith.

## When to Use
- When developing or modifying API endpoints, Pydantic DTOs, or route handlers.
- When implementing business logic services in `apps/backend/app/modules/`.
- When writing asynchronous database queries using SQLAlchemy 2.0 and `asyncpg`.
- When defining Celery background worker tasks and task routing.
- When writing unit and integration tests with `pytest`.

## When Not to Use
- For database schema migrations and DDL (use `database-engineering`).
- For Next.js or React development (use `frontend-development`).

## Required Documentation References
- [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md)
- [`docs/architecture/API_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/API_ARCHITECTURE.md)
- [`.agents/rules/development.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/development.md)

---

## Step-by-Step Engineering Workflow

```mermaid
flowchart TD
    REQ["Backend Feature Request"] --> SCHEMA["1. Define Pydantic v2 Schemas (Request/Response DTOs)"]
    SCHEMA --> MODEL["2. Define SQLAlchemy 2.0 Declarative Mapped Models"]
    MODEL --> SERVICE["3. Implement Domain Service Business Logic"]
    SERVICE --> ROUTER["4. Implement FastAPI Async Route Handler"]
    ROUTER --> ASYNC_DELEGATE{"Is Task Long-Running?"}
    ASYNC_DELEGATE -- Yes --> WORKER["5. Enqueue Celery Task (Idempotent UUID payload)"]
    ASYNC_DELEGATE -- No --> RESP["5. Return Standard JSON Response Envelope"]
    WORKER & RESP --> TEST["6. Write Automated Pytest Suite"]
```

### Technical Standards & Coding Patterns
1. **Pydantic v2 Validation:**
   ```python
   from pydantic import BaseModel, ConfigDict, Field
   from uuid import UUID

   class PostCreateDTO(BaseModel):
       model_config = ConfigDict(strict=True)
       location_id: UUID
       content_text: str = Field(min_length=1, max_length=10000)
       scheduled_at: datetime | None = None
   ```

2. **SQLAlchemy 2.0 Async Execution:**
   ```python
   from sqlalchemy.ext.asyncio import AsyncSession
   from sqlalchemy import select
   from app.modules.publishing.models import Post

   async def get_post_by_id(db: AsyncSession, post_id: UUID) -> Post | None:
       stmt = select(Post).where(Post.id == post_id)
       result = await db.execute(stmt)
       return result.scalar_one_or_none()
   ```

3. **Celery Worker Idempotency:**
   - Background tasks must accept entity IDs (UUID strings), not complex objects.
   - Tasks must verify state before executing to ensure idempotency.

4. **Async Safety:** Never use synchronous `time.sleep()`, synchronous `requests`, or blocking file operations inside async routes. Use `asyncio.to_thread` or Celery.

5. **Reusable Backend Pagination, Filtering & Allowlist Sorting (`app/common/pagination.py`):**
   - All paginated endpoints accept `ListQueryParams` (`page`, `page_size` in `10|20|50|100`, `search`, `sort_by`, `sort_order` / comma-separated multi-sort).
   - Always validate `sort_by` against an explicit `dict[str, ColumnElement]` allowlist via `resolve_sort_expressions(...)` so arbitrary user column names never reach SQL `ORDER BY`.
   - Return `PaginationMeta` inside `StandardResponseEnvelope.meta` (`page`, `page_size`, `total_items`, `total_pages`, `has_next`, `has_previous`, `sort_by`, `sort_order`).

6. **Shared Email Service & OTP Infrastructure (`app/common/email.py` & `identity`):**
   - Route all emails through `EmailService` configured via `EMAIL_PROVIDER` (`local_capture`, `smtp`, `sandbox_noop`) and `SMTP_*` env vars. Never hardcode OTPs (such as `123456`); generate CSPRNG OTPs, store only salted HMAC-SHA256 hashes, enforce expiry/cooldown/attempts/rate limits, and log delivery status to `email_delivery_logs` without plaintext OTP exposure.

## Testing & Quality Gates
- Execute test suite: `uv run pytest apps/backend/tests -v`
- Execute linter: `uv run ruff check apps/backend`
- Format code: `uv run ruff format apps/backend`
