# 14 — Reusable Component & Shared Design System Architecture

> **Objective:** Build once in `@socion/ui` and `@socion/mobile-core`, maintain centrally, and reuse consistently across Customer, Partner, and Admin portals.

---

## 1. Architecture Evaluation: Monorepo Workspace Packages vs Alternatives

| Option | Maintainability | Versioning & Rollout | Security & Type Safety | Verdict |
|---|---|---|---|---|
| **Monorepo Workspace Packages (`@socion/ui`, `@socion/ts-types`, `@socion/mobile-core`) — Current Repo** | **High:** Single PR updates shared component + consumers with `turbo` type-check/test | Instant workspace sync (`workspace:*`); requires compatibility testing before merging | **High:** Strict TS (`@socion/ts-types`) shared across all 3 portals + 6 mobile apps | **Recommended (Keep & Strengthen)** |
| Separate Repos + Private npm Registry | Medium: Requires publish/bump/PR cycle per change | Explicit semver pinning per app | Medium: Drift between portal versions | Use only if teams/repos split in future |
| Copying Source Files Across Portals | **Very Low:** Causes drift (already seen in `PublicComplianceLayout`) | None | Low: Bug fixes missed in copies | **Reject** |

---

## 2. Dynamic Shared Component Specifications (`@socion/ui`)

1. **`DataTable` (Upgrade):** Support declarative `columns`, server-side & client-side pagination, sorting, `FilterBar` integration, row selection + bulk actions, column visibility toggle, density (`comfortable`/`compact`), loading skeleton (`TableSkeleton`), empty/error states, CSV export, and **automatic mobile card-stacking** below `md`.
2. **`AppShell` & Configuration-Driven Navigation:** Accept typed `NavGroup[]` with `permission` / `featureFlag` predicates, active route matching (Next.js `<Link>` instead of competing `useState` tabs), collapsible desktop rail, mobile bottom/drawer nav, and `Cmd+K` command palette.
3. **`PublicComplianceLayout` & `AuthGate` (Consolidate):** Replace the 3 duplicated copies of `PublicComplianceLayout` and 3 auth gates with parameterized `@socion/ui` components supporting persona branding, Passkey-first login, MFA, and Captcha.

---

## 3. Shared Component Dependency Matrix

| Component ID | Component | Purpose | Dependent Pages (Cross-Ecosystem) |
|---|---|---|---|
| `COMP-UI-001` | `AppShell` | Authenticated frame & nav | All authenticated pages in `CUS-*`, `PAR-*`, `ADM-*` |
| `COMP-UI-002` | `PublicHeader` + `PublicFooter` | Public marketing/legal chrome | `CUS-PUB-*`, `CUS-LEG-*`, `PAR-PUB-*`, `PAR-LEG-*`, `ADM-PUB-*` |
| `COMP-UI-003` | `DataTable` | Tabular data + mobile cards | `CUS-CRM-001`, `CUS-CAMP-001`, `CUS-PUBL-001`, `PAR-CUST-001`, `PAR-PAY-001`, `ADM-TEN-001`, `ADM-BILL-001`, `ADM-MON-001`, `ADM-SEC-001` |
| `COMP-UI-004` | `Pagination` | `[10, 20, 50, 100]` paging | Every `DataTable` consumer above |
| `COMP-UI-005` | `FilterBar` + `SearchInput` | Search & multi-filter | `CUS-INBX-001`, `CUS-CRM-001`, `PAR-CUST-001`, `ADM-TEN-001`, `ADM-MON-001` |
| `COMP-LOC-001` | `PublicComplianceLayout` | Legal & info pages | All 11 legal/info routes across Customer, Partner, Admin |
| `COMP-LOC-004` | `AuthGate` | Login / Register / Reset / MFA | `CUS-AUTH-001`, `PAR-AUTH-001`, `ADM-AUTH-001` |
