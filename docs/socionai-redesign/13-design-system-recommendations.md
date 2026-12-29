# 13 — SocionAI Brand & Unified Design System Recommendations

> **Goal:** One parent brand identity and one centralized design token foundation in `@socion/ui`, with controlled persona-level expression across Customer, Partner, and Admin.

---

## 1. Brand Identity Resolution (`Proposed` — `Requires Business-Owner Confirmation`)

Currently, the repository mixes **SocionAI** (UI titles, compliance pages), **SocionAI** (`AGENTS.md`, `manifest.ts`, mobile `scheme`/`bundleIdentifier`), and **SocionAI** (12+ customer portal panels, `localStorage` keys).
- **Recommendation:** Standardize all customer-facing copy, metadata, emails, and assets on **SocionAI** (or confirm **SocionAI** if that is the commercial parent brand), and completely remove internal/legacy `"SocionAI"` strings from customer-facing UIs.

### Visual Identity Direction (`Proposed`)
- **Logo & Mark:** Primary horizontal wordmark + standalone geometric symbol ("The Pulse" / signal-node motif) in SVG, with light/dark variants and minimum clear-space rules.
- **Typography:** `Plus Jakarta Sans` or `Inter` for UI/display headings (clean, high-legibility SaaS), `JetBrains Mono` for API keys, audit IDs, and token usage metrics.
- **Color Architecture (3-Tier Tokens in `@socion/ui`):**
  - **Eliminate** all legacy warm-cream/brown hex overrides (`#FAF8F5`, `#181410`, `#26201A`, `#FF9408`).
  - **Reference -> Semantic -> Component Tokens:**
    - `bg.canvas`, `bg.surface`, `bg.surfaceElevated`, `border.subtle`, `text.primary`, `text.muted`
    - `brand.primary` (`#4F46E5` Indigo), `brand.secondary` (`#0EA5E9` Sky), `status.{success,warning,danger,info}`
    - Strict **WCAG AA** contrast (`>= 4.5:1` body, `>= 3:1` UI/focus rings) in both Light and Dark themes.
- **Iconography & Motion:** Standardize on `lucide-react` (`1.5px`–`2px` stroke) + official third-party brand SVGs via `ProviderBrandIcon`; subtle `150ms–200ms` ease-out transitions respecting `prefers-reduced-motion`.

---

## 2. Three-Application Personality Matrix (Shared Foundation, Tuned Expression)

| Attribute | Customer (`socionai.com`) | Partner (`partner.socionai.com`) | Admin (`admin.socionai.com`) |
|---|---|---|---|
| **Personality** | Welcoming, modern, conversion-oriented | Operational, portfolio-focused, efficient | Enterprise-grade, high-density, security-first |
| **Density Token** | `comfortable` (generous whitespace on public pages; balanced workspace) | `balanced` (multi-client tables & payout cards) | `compact` (dense `DataTable`s, logs, APM, governance) |
| **Primary Accent** | Indigo (`#4F46E5`) + vibrant gradient hero accents on marketing | Indigo (`#4F46E5`) + Teal/Emerald portfolio indicators | Slate/Indigo (`#0F172A` / `#4F46E5`) + high-contrast status pills |
| **Navigation** | Public topbar -> Workspace sidebar (grouped 6-domain nav + `Cmd+K`) | Clean 6-section sidebar (`Overview`, `Clients`, `White-Label`, `Bookings`, `Payouts`, `Security`) | Grouped Ops sidebar (`Control`, `Tenants & Billing`, `AI & Integrations`, `Security & Releases`) |
