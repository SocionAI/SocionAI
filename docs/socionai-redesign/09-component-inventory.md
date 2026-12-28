# 09 — Master Component Inventory (`@socion/ui`, Web Portals & `@socion/mobile-core`)

> **Discovery Basis:** `packages/ui/src/`, `apps/{customer,partner,admin}-portal/src/components/`, `packages/mobile-core/src/`.

---

## 1. Shared `@socion/ui` Component & Hook Inventory

| ID | Component / Hook | Type | Current Implementation | Consumed By | Reusable? | Recommended Improvement |
|---|---|---|---|---|---|---|
| `COMP-UI-001` | `AppShell` | Layout Shell | Topbar + sidebar + nav items + slots | Customer, Partner, Admin | Yes | Standardize mobile drawer, breadcrumb slot, and URL-synced nav |
| `COMP-UI-002` | `PublicHeader` | Navigation | Header with dropdowns, mobile menu, CTA | Customer, Partner | Yes | Adopt in Admin public pages & `PublicComplianceLayout` |
| `COMP-UI-003` | `DataTable` | Data Display | Configurable columns, row selection, sort, CSV export | Customer, Admin | Yes | Add responsive mobile card-stack mode; adopt in Partner |
| `COMP-UI-004` | `Pagination` / `PageSizeSelector` | Navigation | `[10, 20, 50, 100]` page sizes, prev/next | Customer, Admin | Yes | Enforce across all Partner & Admin tables |
| `COMP-UI-005` | `FilterBar` / `SearchInput` / `FilterDropdown` / `MultiSelectFilter` / `DateRangeFilter` / `ActiveFilterChips` | Filtering | Composable filter primitives | Customer, Admin | Yes | Adopt in Partner; add keyboard focus & clear-all a11y |
| `COMP-UI-006` | `PulseCard` / `KpiStatCard` / `StatusBadge` | Cards / Badges | Variants (`hero`, default), status colors | Customer, Partner, Admin | Yes | Remove legacy warm-brown overrides in portal consumers |
| `COMP-UI-007` | `AnalyticsCharts` (`ResponsiveTrendChart`, `BreakdownBarChart`) | Data Viz | Custom SVG trend & bar charts | Customer, Admin | Yes | Add tooltips, WCAG contrast patterns, empty states |
| `COMP-UI-008` | `ConfirmDialog` / `ToastProvider` / `FormErrorBanner` / `FormSubmitButton` | Feedback / Forms | Accessible modal, toast queue, RFC 7807 error banner | Customer, Admin (partial Partner) | Yes | Adopt `ConfirmDialog` & `ToastProvider` in Partner |
| `COMP-UI-009` | `Captcha` | Security | Audio/visual challenge + verify | Customer, Partner, Admin | Yes | Keep; pair with Passkey-first auth UX |
| `COMP-UI-010` | `ThemeToggle` / `ThemeScript` / `BrandProvider` / `BrandLogo` | Theming | Light/Dark/System + CSS vars | Customer, Partner, Admin | Yes | Unify brand name (`SocionAI` vs `SocionAI`) & semantic tokens |
| `COMP-UI-011` | `LoadingStates` (`PageLoader`, `LoadingSpinner`), `EmptyState`, `ErrorState` | States | Skeleton/spinner/empty/error | Customer, Admin | Yes | Adopt in Partner; add `TableSkeleton` |
| `COMP-UI-012` | `usePagination`, `usePaginatedQuery`, `useTableState`, `useFilters`, `useDebouncedSearch`, `useSorting`, `useInfiniteQuery`, `useLazyLoad`, `useUnsavedChangesWarning` | Hooks | TanStack Query + URL/state helpers | Customer, Admin | Yes | Adopt in Partner |

---

## 2. Duplicated or Portal-Local Components Requiring Consolidation

| ID | Component | Location | Issue (Verified) | Recommendation |
|---|---|---|---|---|
| `COMP-LOC-001` | `PublicComplianceLayout` | Duplicated in `customer-portal`, `partner-portal`, `admin-portal` (3 separate copies) | 3 divergent implementations (`partner-portal` lacks `ThemeToggle` and mobile menu; `admin-portal` hardcodes `December 25, 2026`). | Extract 1 configurable `<PublicComplianceLayout />` into `@socion/ui`. |
| `COMP-LOC-002` | `QueryProvider` | Duplicated in `customer-portal`, `partner-portal`, `admin-portal` | Identical `QueryClientProvider` + `BrandProvider` wrapper. | Extract shared `<PlatformProviders />` into `@socion/ui`. |
| `COMP-LOC-003` | `AdminRoleSimulatorSection` vs inline simulator | `AdminRoleSimulatorSection.tsx` vs `AdminEcosystemGovernancePanel.tsx` | Two separate RBAC simulators calling different endpoints (`/api/v1/auth/role-simulator` vs `/api/v1/platform/admin/role-simulator`). | Consolidate into one canonical RBAC Role Simulator component. |
| `COMP-LOC-004` | `CustomerAuthGate` / `AdminAuthGate` / `PartnerPortalShell` auth | 3 separate auth forms | Duplicated login/register/OTP-reset/MFA/Captcha UI logic across all 3 portals. | Extract configurable `<AuthGate />` into `@socion/ui`. |
| `COMP-LOC-005` | `MobileEndpointCard` | `packages/mobile-core` | Renders raw record/field counts instead of actionable lists for Campaigns, Approvals, Payouts, Orgs, Audit. | Replace with dedicated domain list/action components. |
