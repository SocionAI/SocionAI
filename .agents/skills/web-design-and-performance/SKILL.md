---
name: web-design-and-performance
description: Modern enterprise SaaS UI/UX design guidelines, WCAG AA accessibility, and Next.js 16 / React 19 / Tailwind CSS v4 performance best practices tailored to SocionAI's #0F766E teal design system.
---

# Web Design, UX Fluency & React/Next.js Performance (SocionAI)

Distilled from industry-standard guidelines (`web-design-guidelines`, `vercel-react-best-practices`, and enterprise SaaS design systems) and bound strictly to SocionAI's local design system (`packages/ui/src/theme.css`).

## 1. Visual Hierarchy & Enterprise Design Restraint
- **Brand Palette:** Primary teal `#0F766E`, secondary `#0D9488`, ink `#0F172A`, light canvas `#F8FAFC`, dark canvas `#090D16` / `#0F172A`. No random purple gradients or unapproved neon accents.
- **Typography:** Self-hosted `Inter` (`--font-inter`) for body/UI and `Plus Jakarta Sans` (`--font-plus-jakarta-sans`) for headings via `next/font/google`. Use `tabular-nums` for KPI metrics, billing amounts, and table columns.
- **Spacing & Rhythm:** 4px/8px grid; generous padding in drawers/modals; dense, scannable rows in `DataTable`.
- **Motion:** Subtle, purposeful transitions (150–260ms `ease-out`). Always honor `@media (prefers-reduced-motion: reduce)`.

## 2. Accessibility & Responsive Fluency (WCAG 2.1 AA)
- **Semantics & ARIA:** Every input has a visible `<label>` or explicit `aria-label`; icon-only buttons carry `aria-label`; interactive dialogs use `role="dialog"`, `aria-modal="true"`, focus trapping, and `Escape` close (`ConfirmDialog`).
- **Contrast & Focus:** Maintain >= 4.5:1 text contrast in both light and dark modes; never strip visible `focus-visible` outlines.
- **RTL & i18n Ready:** Use `LocaleProvider` / `useI18n` / `LocaleSwitcher` from `@socion/ui` and logical Tailwind properties (`ms-*`, `me-*`, `ps-*`, `pe-*`, `text-start`) on new components.
- **Responsive Matrix:** Verify zero horizontal overflow across mobile (`375x812`, `390x844`), landscape, tablet (`768x1024`), and desktop (`1280x720`, `1440x900`).

## 3. Resilience & Perceived Fluency
- **App Router Boundaries:** Maintain root `error.tsx`, `global-error.tsx`, `loading.tsx`, and `not-found.tsx` in every portal.
- **Real-Time Updates:** Prefer `useRealtimeStream` (SSE `/api/v1/realtime/events`) with graceful reconnect and TanStack Query cache invalidation over aggressive polling.
- **Interactive States:** Every mutation shows disabled/busy state and clear inline/toast feedback (`ToastProvider`).

## 4. Next.js 16 & React 19 Performance Rules
- **Eliminate Waterfalls:** Fetch independent queries in parallel (`Promise.all` / parallel `useQuery` hooks).
- **Keep Bundles Lean:** Use `next/dynamic` for heavy tab panels and editors; avoid monolithic 1,500+ line client components — extract constants, helpers, and sub-views cleanly.
- **RSC First:** Default to Server Components; add `'use client'` only for interactive state, hooks, or browser APIs.
- **Re-render Discipline:** Subscribe to specific Zustand slices (`useStore((s) => s.field)`) instead of the entire store; avoid allocating inline objects/arrays in hot table render loops.
