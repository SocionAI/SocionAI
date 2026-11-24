---
name: frontend-nextjs-guidelines
description: Architecture, state management, and UI design standards for Next.js web applications.
---

# Next.js Frontend Guidelines

## Applications
- `apps/web-admin`: Platform administration, multi-tenant governance, billing management, system health.
- `apps/web-customer`: Agency & business workspace, omnichannel post composer, campaign calendar, analytics.

## Component Architecture
- Place shared layout and page routes in `src/app/`.
- Keep reusable presentation components in `src/components/ui/` (shadcn/ui primitives).
- Keep domain-specific feature components in `src/components/features/<domain>/`.

## State & Data Fetching
- Server Components fetch initial data directly or via server actions.
- Client Components use TanStack Query (`@tanstack/react-query`) for mutations, real-time polling, and caching.
- Client UI state (modals, drawer toggles, active tenant filter) uses Zustand stores.
