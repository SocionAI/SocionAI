---
name: code-standards-rules
description: Coding style, type safety, linting, and testing standards across Python, TypeScript, and React.
---

# Code Standards & Quality Guidelines

## 1. Python & FastAPI Backend
- **Type Annotations:** 100% type annotations on all function signatures and returns.
- **Pydantic v2:** Use `pydantic.BaseModel` with strict validation modes for all API DTOs.
- **SQLAlchemy 2.0:** Use `Mapped[...]` and `mapped_column(...)` declarative syntax.
- **Async Execution:** Database operations use async sessions (`AsyncSession`) and `select()` statements.
- **Formatting & Linting:** Adhere to `ruff` rules (linting and formatting).

## 2. TypeScript & Next.js Frontend
- **Strict Typing:** TypeScript strict mode enabled (`"strict": true`). No `any` types; use `unknown` with type narrowing.
- **App Router:** Use Next.js 15 App Router (`apps/web-admin/src/app`, `apps/web-customer/src/app`).
- **Server Components:** Default to React Server Components (RSC) for data-fetching pages. Mark interactive components with `'use client'`.
- **UI & Styling:** Use Tailwind CSS with headless primitives (shadcn/ui / Radix). Enforce light and dark mode support with accessible contrast ratios.

## 3. Mobile (React Native + Expo)
- Use Expo Router with file-based routing.
- Share styling tokens and UI logic using NativeWind (Tailwind for React Native).
- Design responsive layouts supporting phones and tablets in both portrait and landscape.
