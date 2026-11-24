---
name: architecture-rules
description: Architecture rules enforcing the Modular Monolith, service extraction boundaries, and domain layer separation.
---

# Architecture Rules & Modular Monolith Standards

## 1. Modular Monolith Principles
- The backend application is organized into explicit domain modules in `apps/backend/app/modules/`.
- Each module has:
  - `models/`: SQLAlchemy ORM models specific to this domain.
  - `schemas/`: Pydantic v2 request/response schemas.
  - `services/`: Core business logic and domain rules.
  - `ports/`: Abstract interfaces for external dependencies (adapters, APIs).
  - `router.py`: FastAPI API routes for this domain.
- Modules must not directly import internal models or private methods from other modules. Cross-module data access must pass through public service methods or published domain events.

## 2. Asynchronous vs Synchronous Processing
- Keep HTTP request handlers lean: API endpoints validate requests, perform quick database reads/writes within a single transaction, and return responses promptly.
- Long-running operations (publishing to social media, AI content/image/video generation, bulk review sync, report compilation) MUST be dispatched to Celery background task queues.
- Never block FastAPI async event loops with synchronous CPU-heavy or blocking I/O calls. Use `asyncio.to_thread` or Celery workers.

## 3. Microservice Extraction Readiness
- Maintain clean package boundaries.
- If a domain (such as `ai_engine` or `publishing`) later needs independent scaling, it can be extracted cleanly into an independent microservice because its dependencies and contracts are isolated behind service interfaces.
