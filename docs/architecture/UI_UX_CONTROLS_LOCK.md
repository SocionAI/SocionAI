# SocionAI — Locked UI/UX Controls & Single-Page Performance Specification

**Purpose:** Canonical contract of agreed UI/UX controls, properties, and behavior across all portals and mobile screens.  
**Governance Rule:** No AI agent may modify any locked control, layout, or behavior without presenting a visual/structural diff and receiving explicit user confirmation.

---

## 1. Single-Page App (SPA) & Server-Load Architecture Standard

- **Dynamic Lazy-Loaded Tabs:** Keep `web-admin` and `web-customer` as single-page experiences (`?tab=<id>` URL sync) with `next/dynamic(..., { loading: () => <PageLoader /> })` so unused tab bundles do not slow down initial page load.
- **Query Caching & Debouncing:** Use TanStack Query `staleTime` (`30s–60s` for read-heavy dashboards/lists) + `keepPreviousData` on paginated tables + `useDebouncedSearch` (`300ms`) to prevent redundant API/DB load.

---

## 2. Part 1 — HEADER & Dynamic Top Banner (Locked Across All Services)

### Visual Layout (Authenticated Desktop & Mobile)
```text
[ Dynamic Top Banner (Configurable in Admin Settings: Hidden | Environment | Notification | Coupon + Motion-Safe Animation) ]
┌───────────────────────────────────────────────────────────────────────────────────────────┐
│ [BrandLogo] [OrgSwitcher*]      [  Search workspaces, channels, or settings... (Ctrl+K)  ]      [Hi, Priya v] │
└───────────────────────────────────────────────────────────────────────────────────────────┘
  * OrgSwitcher shown ONLY when organizations.length > 1 (single-org users see org name inside UserMenu).
  * On Mobile (< md): Row 1 = [BrandLogo] + [Hi, Priya v], Row 2 = full-width centered [Search... Ctrl+K].
  * [Hi, Priya v] UserMenu dropdown contains:
      - Full Name, Email, Organization Name, Role, Status Badge (ACTIVE / Verified)
      - Appearance: single ThemeToggle (Light Mode / Dark Mode)
      - Quick Links (Setup, Billing / Security, Support)
      - Sign Out
```

### Control-by-Control Specification

| Control | Service Scope | Locked Properties & Behavior |
| :--- | :--- | :--- |
| **`EnvironmentBanner`** | Admin, Customer, `/status`, Auth Gates | Dynamic top banner fetched from `GET /api/v1/platform/environment` and configurable via `PUT /api/v1/platform/banner` in Admin **Support, SLA, DR & Config** (`AdminSupportDrConfigPanel`). Supports `banner_enabled`, `banner_mode` (`environment`/`notification`/`coupon`), `banner_tone` (`brand`/`warning`/`info`/`dark` solid SocionAI palette), `banner_badge`, `banner_message`, `banner_coupon_code`, `banner_cta_label`/`href`, and motion-safe `banner_animated`. |
| **`BrandLogo`** | Admin, Customer, `/status`, Auth Gates | `size="standard"` (`40px`) in headers, `size="hero"` (`60px`) on Auth Gates; `variant="auto"` (`/branding/logo.png` in Light, `/branding/socionai-logo-white.png` in Dark); hydrated client-side to prevent dark-mode `ERR_ABORTED`. |
| **Org Switcher** | Customer Portal (`:3001`) | `<select data-testid="customer-org-switcher">`, `min-h-10`, `max-w-[220px]`, rendered **only when `organizations.length > 1`**. |
| **Command Palette (`Ctrl+K`)** | Admin & Customer `AppShell` | Centered AWS-style search trigger (`max-w-md`, `min-h-10`), keyboard `Ctrl+K` / `Escape` / `ArrowUp` / `ArrowDown` / `Enter` across all grouped workspace tabs with icons. |
| **`UserMenu` + Embedded `ThemeToggle`** | Admin & Customer `AppShell` | Avatar trigger showing `"Hi, <FirstName>"` (`admin-user-menu-trigger` / `customer-user-menu-trigger`, `min-h-10`), responsive dropdown (`w-[min(calc(100vw-1.5rem),20rem)] max-w-80`) containing circular avatar, full name, email, organization pill, formatted permission role pill (`Super Admin` / `Owner`), status badge, **`Appearance` row matching `Setup & Settings` with `<ThemeToggle variant="switch" />`**, quick links, and **Sign Out** (`admin-logout-btn` / `customer-logout-btn`). |
| **`PublicHeader`** | `/status`, `/integrations/callback`, Auth Gates | Unified header with `BrandLogo`, single `ThemeToggle`, and optional `"Back to Portal"` link. |
| **Mobile App Header** | `apps/mobile` (`_layout.tsx`) | `MobileHeaderRight` rendering `"Hi, <FirstName>"`, `Light`/`Dark` toggle, and `Sign Out` in Expo Tabs header. |

---

## 3. Part 2 — Left Navigation, Group Icons, Expandable Submenus & Mobile `More` Rail (Locked)

### Visual Layout
```text
DESKTOP (md+):
┌───────────────────────────────────┐
│ [Group Icon] Overview         [v] │  (clickable accordion header)
│   [Item Icon] Platform Overview   │
│   [Item Icon] Platform BI         │
│ [Group Icon] Operations       [>] │  (collapsed -> click to expand)
└───────────────────────────────────┘

MOBILE (< md):
┌──────────┬──────────┬──────────┬──────────┬──────────┐
│  [Icon]  │  [Icon]  │  [Icon]  │  [Icon]  │  [Icon]  │
│   Dash   │  Accts   │    AI    │   Cal    │   More   │
└──────────┴──────────┴──────────┴──────────┴──────────┘
  Tapping [More] opens slide-up "All Workspaces" sheet with Group Icons + Expandable Submenus.
```

| Control | Service Scope | Locked Properties & Behavior |
| :--- | :--- | :--- |
| **Desktop Group Headers** | Admin (`5` groups) & Customer (`6` groups) | Displays `groupIcons[group]` (`lucide-react`), uppercase group label, and chevron (`aria-expanded`); by default only the active landing group (`Overview` / Dashboard) is expanded (`aria-expanded="true"`) and all other groups start collapsed (`aria-expanded="false"`) until clicked. |
| **Navigation Item Buttons** | Admin (`19` tabs) & Customer (`26` tabs) | `min-h-10`, `lucide-react` icon + label, solid `#0F766E` active state, `aria-current="page"`. |
| **Mobile 5-Slot Bottom Rail** | Admin & Customer (`< md`) | 4 primary `[Icon]` + `shortLabel` items + `More` (`${navTestIdPrefix}-more`) opening slide-up `All Workspaces` sheet (`${navTestIdPrefix}-more-sheet`) with `Escape`/backdrop close. |
| **Mobile App Bottom Tabs** | `apps/mobile` (`_layout.tsx`, `more.tsx`) | 5 primary tabs (`Dash`, `Campaigns`, `Inbox`, `Calendar`, `More`) + `More Workspaces` hub screen for secondary routes (`CRM`, `Analytics`, `SEO & SMO`, `Creative`, `Approvals`, `Accounts`, `Automations`). |
| **Lazy SPA Tabs & Query Cache** | `web-admin`, `web-customer` | All tab panels loaded via `next/dynamic(..., { loading: PageLoader })`; `QueryProvider` sets `staleTime: 30_000`, `gcTime: 300_000`. |

---

## 4. Part 3 — Progressive Web App (PWA) & Remaining Controls (LOCKED — Approved 2026-12-16)

| Control / Capability | Service Scope | Locked Properties & Behavior |
| :--- | :--- | :--- |
| **Web App Manifest** | `web-admin` & `web-customer` (`/manifest.webmanifest`) | `MetadataRoute.Manifest` (`display: "standalone"`, `theme_color: "#0F766E"`, `background_color: "#FFFFFF"`, `start_url: "/"`, icons `/icon.svg`, `/branding/logo.png`). |
| **Service Worker (`sw.js`)** | `web-admin` & `web-customer` (`public/sw.js`) | Static shell asset caching (`/icon.svg`, `/branding/logo.png`, `/branding/socionai-logo-white.png`); explicitly bypasses `/api/` and cross-origin requests so tenant-scoped data is never cached. |
| **PWA Registration (`PwaRegistrar`)** | `@socion/ui` (`PwaRegistrar.tsx` mounted in `QueryProvider`) | Registers `/sw.js` (`scope: "/"`) in standard browsers; skips `file:` and `navigator.webdriver` automation contexts so Playwright `context.route` interception remains warning-free. |
| **Apple Web App & Viewport Meta** | `web-admin` & `web-customer` (`layout.tsx`) | `manifest: "/manifest.webmanifest"`, `appleWebApp` (`capable: true`, `statusBarStyle: "default"`), `viewport.themeColor: "#0F766E"`. |
| **Expo Web PWA Config** | `apps/mobile` (`app.config.ts`) | `web` block (`bundler: "metro"`, `output: "single"`, `shortName: "SocionAI"`, `themeColor: "#0F766E"`, `backgroundColor: "#FFFFFF"`, `display: "standalone"`). |

---

## 5. Part 4 — Card Hint (`?`), Brand Icons, Searchable Multi-Select & CSV Export (LOCKED — Approved 2026-12-16)

| Control / Capability | Service Scope | Locked Properties & Behavior |
| :--- | :--- | :--- |
| **`InfoHint` & `PulseCard` `hint`/`icon`** | `@socion/ui`, `web-admin`, `web-customer` | `CardHintSpec` (`what`, `when`, `why`, optional `formula` in monospace block); opens on hover/click, closes on `Escape` or outside click; `aria-expanded`, `role="dialog"`, viewport-clamped `w-[min(calc(100vw-2rem),22rem)]`. `PulseCard` uses uniform `rounded-[10px]` radius across all variants (`default`, `cream`, `hero`) and accepts `icon` (default geometric grid SVG when `title` is present). |
| **`KpiStatCard`** | `@socion/ui`, `AdminOverviewPanel` | Reusable KPI / System Health Probe / Operational Activity card with `icon`, `badge`, `value`, `subtitle`, and `InfoHint`. |
| **`MobileInfoHint`** | `apps/mobile` (`MobileInfoHint.tsx`) | Accessible `?` `Pressable` opening a native `Modal` with `What`, `When`, `Why`, and `Calculation / Formula`. |
| **`ProviderBrandIcon`** | `@socion/ui`, `web-customer` (`?tab=integrations` & all 9 channel panels) | Branded SVG icon badges (`google_business`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`, `google_ads`, `google_analytics`) rendered on Integration cards and all 9 Channel workspaces. |
| **`SearchableMultiSelect` & `SearchableSelect`** | `@socion/ui` (`FilterControls.tsx`) | Accessible `role="listbox"` searchable multi-select & single-select dropdowns with `Select All` / `Clear`, `Escape` close, and viewport-safe popover. |
| **`DataTable` CSV Export, `rowTestId` & URL Sync** | `@socion/ui` (`DataTable.tsx`), `AdminOrganizationsPanel`, `AdminBillingPanel` | Optional `exportFilename` + `exportValue` + `rowTestId` on `DataTable` renders `Export CSV` alongside `FilterBar` + `SearchInput` + `Pagination`; `navigateTab` uses `window.history.pushState` for `?tab=` deep-linking. |
