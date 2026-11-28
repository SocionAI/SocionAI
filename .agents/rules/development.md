---
name: development
description: Enforces language standards, framework conventions, error handling, and dependency hygiene.
always_on: true
---

# Development Governance Rules

## 1. Backend Standards (Python + FastAPI)
- **Runtime:** Python 3.12 managed strictly via `uv`. Never use global system Python.
- **Framework:** FastAPI with asynchronous route handlers (`async def`).
- **Validation:** 100% Pydantic v2 `BaseModel` with strict type annotations on all request/response DTOs.
- **ORM:** SQLAlchemy 2.0 declarative mapping (`Mapped[...]`, `mapped_column(...)`) with `asyncpg` async sessions.
- **Linting & Formatting:** Enforce `ruff check` and `ruff format`. Zero linter errors permitted.
- **Async Safety:** Never execute blocking synchronous I/O, heavy file operations, or synchronous sleep in async route handlers. Delegate to Celery workers or `asyncio.to_thread`.

## 2. Web Frontend Standards (Next.js + React + TypeScript)
- **Framework:** Next.js 15 App Router (`src/app/`), React 19, TypeScript strict mode (`"strict": true`).
- **Typing:** Absolute prohibition against `any`. Use `unknown` with type narrowing. Shared DTOs must import from `packages/ts-types/`.
- **Rendering:** Default to React Server Components (RSC) for data-fetching pages. Mark interactive client components with `'use client'`.
- **State Management:** TanStack Query (`@tanstack/react-query`) for server state and caching; Zustand for local UI state.

## 3. Mobile Client Standards (React Native + Expo)
- **Framework:** React Native with Expo SDK 52 and Expo Router file-based navigation (`apps/mobile/app/`).
- **Package Isolation:** `apps/mobile` must NOT import `@damco/ui` (which depends on browser/DOM APIs). Mobile uses pure React Native primitives, `@damco/ts-types`, `expo-secure-store`, and `fetch`.
- **Media Ingestion:** Large media files (images, video) must never stream through FastAPI; use pre-signed direct-to-S3 URLs.

## 3.1 CI/CD Pipeline & Release Impact Standards
- Pull requests into `dev`, `qa`, and `main` must pass `.github/workflows/pr-validation.yml` (`ruff`, `pytest`, `alembic` reversibility check, `pnpm lint`, `pnpm type-check`, `pnpm test`, `pnpm build`, `cspell`, secret scan, and `platform_ops.analyzer`).

## 4. Reusable Components & Design Tokens
- Presentation UI components must live in `packages/ui/` using Tailwind CSS and headless primitives (Radix UI / shadcn).
- UI components must support Light and Dark modes with WCAG AA compliant contrast ratios.

## 5. Consistent Error Handling & Credentials
- All error responses must map to standardized application exceptions inheriting from `AppException` returning RFC 7807 problem details.
- **Zero Credentials in Code:** Never hardcode API keys, tokens, secrets, or passwords. All credentials must be loaded via Pydantic `BaseSettings` reading environment variables.
- **Zero Unnecessary Dependencies:** Never add external npm or pip packages when existing monorepo utilities or standard libraries suffice.

## 6. Console Cleanliness & Spell Check Hygiene (cSpell)
- **Zero Console Problems:** Before testing or task completion, all console errors, warnings, unhandled exceptions, and deprecation notices must be eliminated.
- **cSpell Verification:** Execute `npx cspell lint` across all modified files. All legitimate project-specific jargon, abbreviations, framework symbols, or domain acronyms must be added to `cspell.json`. No unresolved spelling errors or console noise may be left in the repository.
