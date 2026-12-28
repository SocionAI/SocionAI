# 02 — Master Application, Package & Infrastructure Inventory

> **Status:** Verified from `package.json`, `pnpm-workspace.yaml`, `docker-compose.yml`, and directory listings.

---

## 1. Applications (`apps/`)

| ID | Path | Type | Framework / Runtime | Port / Target | Status |
|---|---|---|---|---|---|
| `APP-WEB-001` | `apps/customer-portal` | Customer Web & Public Site | Next.js `16.4.6`, React `19.1.0`, Tailwind | `:3000` (`socionai.com`) | Implemented (monolithic client shell + 12 static/public pages) |
| `APP-WEB-002` | `apps/partner-portal` | Partner & Agency Web | Next.js `16.4.6`, React `19.1.0`, Tailwind | `:3001` (`partner.socionai.com`) | Implemented (section routing & white-label incomplete; many stubs) |
| `APP-WEB-003` | `apps/admin-portal` | Platform Admin Web | Next.js `16.4.6`, React `19.1.0`, Tailwind | `:3002` (`admin.socionai.com`) | Implemented (23 unique tabs; duplicate `ecosystem_governance` bug) |
| `APP-API-001` | `apps/backend` | Backend API & Workers | Python `3.12+`, FastAPI, SQLAlchemy 2.0, Celery | `:8000` | Implemented (25 domain modules, Alembic, PgBouncer/RLS) |
| `APP-MOB-001` | `apps/customer-android-app` | Customer Android | Expo SDK `58.1.0`, Expo Router `~58.0.33`, RN `0.88.1` | `com.socionai.customer` | Partial wrapper around `@socion/mobile-core` (1 route) |
| `APP-MOB-002` | `apps/customer-ios-app` | Customer iOS | Expo SDK `58.1.0`, Expo Router `~58.0.33`, RN `0.88.1` | `com.socionai.customer` | Partial wrapper around `@socion/mobile-core` (no `eas.projectId`) |
| `APP-MOB-003` | `apps/partner-android-app` | Partner Android | Expo SDK `58.1.0`, Expo Router `~58.0.33`, RN `0.88.1` | `com.socionai.partner` | Partial wrapper around `@socion/mobile-core` (1 route) |
| `APP-MOB-004` | `apps/partner-ios-app` | Partner iOS | Expo SDK `58.1.0`, Expo Router `~58.0.33`, RN `0.88.1` | `com.socionai.partner` | Partial wrapper around `@socion/mobile-core` (no `eas.projectId`) |
| `APP-MOB-005` | `apps/admin-android-app` | Admin Android | Expo SDK `58.1.0`, Expo Router `~58.0.33`, RN `0.88.1` | `com.socionai.admin` | Partial wrapper around `@socion/mobile-core` (1 route) |
| `APP-MOB-006` | `apps/admin-ios-app` | Admin iOS | Expo SDK `58.1.0`, Expo Router `~58.0.33`, RN `0.88.1` | `com.socionai.admin` | Partial wrapper around `@socion/mobile-core` (no `eas.projectId`) |

---

## 2. Shared Packages (`packages/`)

| ID | Package Name | Path | Exports & Purpose | Consumed By |
|---|---|---|---|---|
| `PKG-001` | `@socion/ui` | `packages/ui` | `brandTokens`, `theme`, `theme.css`, `api-client`, `AppShell`, `DataTable`, `FilterBar`, `Pagination`, `AnalyticsCharts`, `PublicHeader`, `PulseCard`, `StatusBadge`, `Captcha`, `ConfirmDialog`, `SoftphoneDrawer`, 9 hooks (`usePagination`, `useTableState`, etc.) | `customer-portal`, `partner-portal`, `admin-portal` |
| `PKG-002` | `@socion/ts-types` | `packages/ts-types` | Shared TypeScript DTOs (`common`, `ai_publishing`, `analytics`, `approvals_inbox`, `campaigns`, `channels_22_26`, `creative_studio`, `crm`, `platform_ops`, `seo`, `setup`) | `customer-portal`, `admin-portal`, all 6 mobile apps (declared in `partner-portal` but unused) |
| `PKG-003` | `@socion/config` | `packages/config` | Shared `tsconfig.*.json` & `eslint.*.mjs` | All web & mobile apps |
| `PKG-004` | `@socion/mobile-core` | `packages/mobile-core` | `mobileApiRequest`, `MobileAuthScaffold`, `MobileSecurityPanel`, `SocionMobileTelephonyCard`, `PersonaMobileSuites` | All 6 mobile apps |

---

## 3. Infrastructure, Build & Testing (`infrastructure/`, `tests/`, root)

- **Monorepo Orchestration:** `pnpm@12.25.1` (`pnpm-workspace.yaml`) + `turbo.json` (`build`, `lint`, `type-check`, `test`, `dev`) + `cspell.json`.
- **Docker Compose (`docker-compose.yml`):** `db` (`pgvector/pgvector:pg16`), `redis` (`redis:7.2-alpine`), `minio` (`pgsty/silo:latest`), `migrate`, `backend` (`:8000`), `worker`, `beat`, `mailpit` (`:1025`/`:8025`), `web-admin` (`:3002`), `web-customer` (`:3000`), `partner-portal` (`:3001`).
- **Environment Templates:** `.env.example`, `.env.dev.example`, `.env.qa.example`, `.env.production.example` + `infrastructure/docker-compose.{dev,qa,prod}.yml`.
- **Testing Infrastructure:**
  - Backend: 80+ Pytest files in `apps/backend/tests/` (unit, isolation/RLS, integrations, E2E).
  - Frontend/E2E: 16 Playwright specs in `tests/e2e/playwright/` (`playwright.config.ts`).
  - Shared Packages: 10 Vitest suites in `packages/ui/src/__tests__/`, 3 Vitest suites in `packages/mobile-core/src/__tests__/`.
