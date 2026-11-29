---
name: frontend-development
description: Guides development of Next.js 15 App Router web applications, React 19 components, TypeScript strict typing, Tailwind CSS v4, shadcn/ui design systems, and TanStack Query state hydration.
---

# Frontend Engineering & Next.js Development Skill

## Purpose
Establishes architectural conventions, component design standards, accessibility requirements, and state management practices for `apps/web-admin/` and `apps/web-customer/`.

## When to Use
- When developing pages, layouts, or server actions in Next.js 15 App Router (`src/app/`).
- When building reusable presentation components in `packages/ui/` with Tailwind CSS and Radix/shadcn.
- When configuring remote server state with TanStack Query or client UI state with Zustand.
- When integrating web portals with backend RESTful APIs.

## When Not to Use
- For React Native or Expo mobile development (use `mobile-development`).
- For backend FastAPI development (use `python-fastapi`).

## Required Documentation References
- [`docs/architecture/APPLICATION_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/APPLICATION_ARCHITECTURE.md)
- [`docs/product/USER_PERSONAS.md`](file:///d:/scratch/Social_Media_Tool/docs/product/USER_PERSONAS.md)
- [`.agents/rules/development.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/development.md)

---

## Step-by-Step Frontend Workflow

```mermaid
flowchart TD
    REQ["UI Feature Request"] --> CONTRACT["1. Verify API DTO Contract from packages/ts-types/"]
    CONTRACT --> ROUTE["2. Define App Router Layout / Page (RSC by default)"]
    ROUTE --> COMP["3. Compose Presentation Components (Tailwind + shadcn)"]
    COMP --> STATE{"Does Component Require Client Interactivity?"}
    STATE -- Yes --> CLIENT["4. Mark 'use client' & Hydrate TanStack Query / Zustand"]
    STATE -- No --> SERVER["4. Retain Server Component Data Fetching"]
    CLIENT & SERVER --> A11Y["5. Verify Accessibility & Dark/Light Mode Contrast"]
    A11Y --> TEST["6. Execute Vitest & Playwright Tests"]
```

### Technical Standards & Patterns
1. **Server Components vs Client Components:**
   - Fetch data on the server by default using React Server Components (RSC).
   - Use `'use client'` only for interactive UI nodes (forms, modals, interactive drag-and-drop calendar).
2. **Strict TypeScript Standards:**
   - Prohibition against `any`. Use `unknown` with type guards.
   - Import shared models strictly from `@repo/ts-types`.
3. **Design System & Accessibility (a11y):**
   - Headless primitives via Radix UI; styled with Tailwind CSS.
   - Semantic HTML elements (`<main>`, `<nav>`, `<article>`, `<button>`).
   - Full keyboard navigation and WCAG AA contrast compliance in Light and Dark modes.
4. **State Management:**
   - Remote data: TanStack Query (`useQuery`, `useMutation`) with optimistic updates.
   - Local UI state: Zustand stores (e.g. `useComposerStore`).

5. **Reusable Data Tables, Pagination, Filtering, Sorting, Loading & Forms (`@damco/ui`):**
   - Never build per-module pagination or ad-hoc table search/filter logic when shared primitives fit.
   - **Pagination & Table State:** Import `DataTable`, `Pagination`, `PageSizeSelector` (`10`, `20`, `50`, `100`), `TableToolbar`, and hooks `usePagination`, `usePaginatedQuery`, `useTableState` (`packages/ui/src/`). Sync filters/sorting across page changes and optionally sync query params via `syncToUrl: true`. Use conventional page-based pagination for admin/management tables; reserve `InfiniteScroll` + `useInfiniteQuery` for continuous feed views.
   - **Search, Filters & Sorting:** Use `SearchInput`, `FilterBar`, `FilterDropdown`, `MultiSelectFilter`, `DateRangeFilter`, `ActiveFilterChips`, with `useFilters`, `useDebouncedSearch`, `useFilterQuery`, and `useSorting` (resets page cleanly on sort/filter change).
   - **Loading & Lazy Loading:** Use `LoadingSpinner`, `SkeletonLoader`, `TableSkeleton`, `PageLoader`, `LoadingState`, `EmptyState`, `ErrorState` (with retry handler), plus `LazyImage` (`IntersectionObserver`) and `useLazyLoad` for deferred widgets/datasets.
   - **Forms & Validation:** Use `FormField`, `FormSubmitButton` (prevents duplicate submissions via `isSubmitting`), and `useUnsavedChangesWarning` on multi-step wizards or dirty editors.
   - **Shared HTTP Client:** Use `apiRequest` / `paginatedRequest` from `@damco/ui` supporting `AbortSignal` cancellation, idempotent `Idempotency-Key` headers, and RFC 7807 `ApiClientError` handling.
   ```tsx
   const table = useTableState({ defaultPageSize: 20, defaultSortBy: "created_at", defaultSortOrder: "desc" });
   // Renders SearchInput + FilterBar + DataTable + PageSizeSelector + Pagination uniformly
   ```
6. **Token Efficiency:** Search target paths directly; import `@damco/ts-types` instead of duplicating API DTOs.

## Testing & Quality Gates
- Execute component tests: `pnpm test`
- Type verification: `pnpm type-check`
- Linter verification: `pnpm lint`
