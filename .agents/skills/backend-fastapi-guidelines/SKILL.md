---
name: backend-fastapi-guidelines
description: Architectural guidelines, coding patterns, and Celery worker standards for the FastAPI backend.
---

# FastAPI Backend Guidelines

## Module Structure
Every domain module under `apps/backend/app/modules/<module_name>/` must follow:
```text
<module_name>/
├── __init__.py
├── router.py       # FastAPI APIRouter instance
├── schemas.py      # Pydantic v2 input/output models
├── models.py       # SQLAlchemy 2.0 ORM models
├── services.py     # Business logic & repository access
└── tasks.py        # Celery background tasks (if applicable)
```

## Dependency Injection & Database Sessions
Always inject database sessions using FastAPI `Depends`:
```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db

@router.get("/items")
async def list_items(db: AsyncSession = Depends(get_db)):
    ...
```

## Celery Worker Standards
- Use designated task queues:
  - `publishing`: Time-sensitive social media publishing.
  - `ai_generation`: LLM, image, and video generation.
  - `webhooks`: External webhook processing.
  - `analytics`: Background aggregation and reporting.
- Tasks must be idempotent and accept entity IDs (UUIDs), not complex serialized objects.
