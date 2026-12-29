# 01 — Complete System Architecture

> **Status:** Verified from repository source (`apps/`, `packages/`, `docker-compose.yml`, `docs/architecture/SAD.md`).

---

## 1. High-Level Ecosystem Topology

```text
                       ┌──────────────────────────────────────────┐
                       │          Client Applications             │
                       └──────────────────────────────────────────┘
         ┌─────────────────────────┼───────────────────────┬──────────────────────┐
         ▼                         ▼                       ▼                      ▼
┌─────────────────┐      ┌─────────────────┐     ┌─────────────────┐    ┌──────────────────┐
│ customer-portal │      │ partner-portal  │     │  admin-portal   │    │  6 Mobile Apps   │
│ Next.js 16.4.6  │      │ Next.js 16.4.6  │     │ Next.js 16.4.6  │    │ Expo SDK 58.1.0  │
│ :3000           │      │ :3001           │     │ :3002           │    │ @socion/mobile-  │
│ @socion/ui      │      │ @socion/ui      │     │ @socion/ui      │    │ core             │
└────────┬────────┘      └────────┬────────┘     └────────┬────────┘    └────────┬─────────┘
         │                        │                       │                      │
         │ HTTP + HttpOnly Cookies (credentials: "include") + Bearer (Partner/Mobile)
         └────────────────────────┴───────────────────────┴──────────────────────┘
                                                  │
                                                  ▼
                       ┌──────────────────────────────────────────┐
                       │   FastAPI Modular Monolith (:8000)       │
                       │   apps/backend/app/main.py (/api/v1/*)   │
                       │   25 Domain Modules + Middleware + RLS   │
                       └───┬──────────────────┬───────────────┬───┘
                           │                  │               │
              ┌────────────▼───┐      ┌───────▼──────┐  ┌─────▼──────────┐
              │ PostgreSQL 16  │      │  Redis 7.2   │  │  S3 / MinIO    │
              │ pgvector + RLS │      │ Broker/Cache │  │ Media & Assets │
              │ (socionai_app role) │      │ Lease Lock   │  │                │
              └────────────────┘      └──────┬───────┘  └────────────────┘
                                             │
                       ┌─────────────────────┴────────────────────┐
                       ▼                                          ▼
            ┌────────────────────┐                     ┌────────────────────┐
            │   Celery Worker    │                     │    Celery Beat     │
            │ default,publishing │                     │  LeaseScheduler    │
            │ ai_gen, sync       │                     │                    │
            └────────────────────┘                     └────────────────────┘
```

---

## 2. Backend Modular Monolith (`apps/backend/app/`)

### 2.1 Domain Modules (`app/modules/` — 25 directories)
`ai_engine`, `analytics`, `approvals`, `automation`, `billing`, `branding`, `business`, `business_ops`, `campaigns`, `cms`, `creative_studio`, `crm`, `ecosystem`, `engagement`, `health`, `identity`, `inbox`, `integrations` (`adapters`, `gbp`, `google_ads`, `google_analytics`, `gsc`, `linkedin`, `meta`, `pinterest`, `ports`, `tiktok`, `whatsapp`, `x`, `youtube`), `notifications`, `platform_ops`, `publishing`, `sample_jobs`, `seo`, `telephony`, `tenancy`.

### 2.2 Core Security, Tenancy & Infrastructure (`app/core/` & `app/common/`)
- **Multi-Tenant RLS (`app/core/database.py`):** `OrganizationAsyncSession` & `restore_organization_transaction` execute `set_config('app.current_organization_id', :org_id, true)` on `after_begin`. Pool checkout verifies `NOBYPASSRLS` non-superuser role (`socionai_app`); checkin runs `RESET ALL`.
- **Auth & RBAC (`app/core/tenancy.py`, `app/core/authorization.py`):** Supports `HttpOnly` cookie and `Authorization: Bearer` tokens, JWT `sub` + `token_version` validation, `Permission`, `PlatformAdminRole`, `PlatformPermission`.
- **Encryption & SSRF (`app/core/security.py`, `app/core/ssrf.py`):** Argon2id password hashing; AES-256-GCM OAuth token vaulting with fresh `os.urandom(12)` IV per call; SSRF DNS validation blocking RFC 1918/3927 & metadata IPs.
- **Email (`app/common/email.py`):** Supports `local_capture` (Mailpit `:1025`/`:8025` in DEV), `smtp`, and `sandbox_noop`.
- **Environment Fail-Safes (`app/core/config.py`):** `validate_production_configuration()` and `validate_payment_configuration()` block dev secrets, `DEBUG=true`, wildcard hosts, and test/live payment key mismatches in `qa`/`production`.

---

## 3. Inter-Application Communication & Auth Boundaries

1. **Web Portals -> Backend:**
   - All 3 Next.js portals call `resolveApiBaseUrl()` (`NEXT_PUBLIC_API_URL` or `http://localhost:8000`) directly from the browser (`packages/ui/src/api-client.ts`). There are **no** Next.js `/api/*` BFF proxy routes or `middleware.ts` files.
   - `customer-portal` and `admin-portal` use **cookie-only** sessions (`credentials: "include"`, `accessToken: null` in Zustand), persisting only `activeOrgId` in `localStorage`.
   - `partner-portal` hydrates via `GET /api/v1/auth/me` (cookies) **and** stores `access_token` in React `useState` to send `Authorization: Bearer` headers.
2. **Mobile Apps -> Backend:**
   - `@socion/mobile-core/src/apiClient.ts` sends `Authorization: Bearer <token>` + `X-Organization-Id` (15s timeout). Tokens live in React `useState` only (`expo-secure-store` is unused).
3. **Cross-Portal Links:**
   - `partner-portal` links externally to `${NEXT_PUBLIC_CUSTOMER_PORTAL_URL}/pricing`.

---

## 4. Architectural Limitations & Standardization Opportunities

| ID | Category | Finding (Verified) | Opportunity |
|---|---|---|---|
| `ARCH-LIM-001` | Routing & Auth | No `middleware.ts`, `loading.tsx`, or `error.tsx` in any web portal; all workspace routes render monolithic client shells (`CustomerPortalShell`, `PartnerPortalShell`, `AdminPortalShell`). | Introduce Next.js App Router route segments with shared shell layout, route-level code splitting, and server/edge session checks. |
| `ARCH-LIM-002` | Partner Portal Drift | `partner-portal` does not use `@socion/ts-types`, `DataTable`, `FilterBar`, `Pagination`, or `QueryProvider` patterns consistently; `PartnerWorkspaceSuite` omits `organizationId` in `apiRequest` calls. | Align `partner-portal` with `@socion/ui` data primitives and `@socion/ts-types`. |
| `ARCH-LIM-003` | Mobile Architecture | All 6 mobile apps have only 1 Expo Router file (`app/index.tsx`), no persistent encrypted token storage, no refresh token flow, and no `Idempotency-Key` headers. | Adopt multi-screen Expo Router (`_layout.tsx` + tabs/stacks), `expo-secure-store`, 401 refresh interceptor, and idempotency keys. |
| `ARCH-LIM-004` | Admin Duplication | `AdminPortalShell.tsx` renders `AdminEcosystemGovernancePanel` twice on `ecosystem_governance`; Role Simulator is duplicated in `AdminEcosystemGovernancePanel` and `AdminRoleSimulatorSection`. | Deduplicate tab branches and consolidate into a single RBAC simulator. |
| `ARCH-LIM-005` | Brand & Token Drift | Mix of `SocionAI`, `SocionAI`, `SocionAI`, `@socion/*`, and hardcoded `#FAF8F5`/`#181410`/`#26201A` vs `#4F46E5` tokens. | Establish one canonical brand identity and centralized semantic design tokens in `@socion/ui`. |
