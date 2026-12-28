# 02 — Architecture & Application Inventory

## Monorepo Tooling
- **Package Manager / Build:** `pnpm@12.25.1` (via `corepack pnpm`), `turbo@2.5.3`, `node@24.15.0`, `uv@0.11.8`, `python@3.15.2`
- **Web Stack:** Next.js `16.4.6`, React `19.1.0`, Tailwind CSS `v4.1`, TanStack Query `v5.75`, Zustand `v5.0.3`, Vitest `5.1.2`, Playwright `1.52.0`
- **Mobile Stack:** Expo `58.1.0`, Expo Router `~58.0.33`, React Native `0.88.1`, `expo-secure-store` `~58.0.3`
- **Backend Stack:** FastAPI `>=0.115`, Pydantic `>=2.10`, SQLAlchemy `>=2.0.36` (`asyncpg`), Alembic `>=1.14`, Celery `>=5.4`, Redis `>=5.2`, PostgreSQL 16 (`pgvector`, RLS with `socionai_app` non-superuser role)

## Applications & Packages

| Component | Path | Port / Target | Role |
|---|---|---|---|
| Customer Web Portal | `apps/customer-portal` | `http://127.0.0.1:3000` | Public landing, onboarding, AI Studio, Publishing, CRM, Inbox, SEO, Analytics, Billing |
| Partner Web Portal | `apps/partner-portal` | `http://127.0.0.1:3001` | Partner landing, client/directory management, bookings, white-label, payouts, MFA |
| Admin Web Portal | `apps/admin-portal` | `http://127.0.0.1:3002` | Platform governance, tenants, billing, AI FinOps, Brand Studio, CMS, security, release ops |
| FastAPI Backend | `apps/backend` | `http://127.0.0.1:8000` | 25 modular-monolith modules under `/api/v1/*` |
| Celery Worker & Beat | `apps/backend` | Docker internal | Async publishing, AI generation, sync, webhooks, scheduled jobs |
| Customer Mobile (Android/iOS) | `apps/customer-android-app`, `apps/customer-ios-app` | Expo 58 (`com.socionai.customer`) | Customer mobile client backed by `@socion/mobile-core` |
| Partner Mobile (Android/iOS) | `apps/partner-android-app`, `apps/partner-ios-app` | Expo 58 | Partner mobile client backed by `@socion/mobile-core` |
| Admin Mobile (Android/iOS) | `apps/admin-android-app`, `apps/admin-ios-app` | Expo 58 | Admin mobile client backed by `@socion/mobile-core` |
| Shared Packages | `packages/{ui,ts-types,mobile-core,config}` | Workspace `*` | Shared UI primitives, TS contracts, mobile auth/screens, ESLint/TS configs |
