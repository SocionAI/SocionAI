# 20 — Five-Year Future-Ready Technology Roadmap

> **Objective:** Ensure SocionAI can absorb new channels, AI models, billing models, and enterprise requirements over 2026–2031 without rewriting the platform.

---

## 1. Horizon Classification

| Horizon | Capability | Architectural Action |
|---|---|---|
| **Adopt Now (0–6 mo)** | **3-Tier Design Tokens & `@socion/ui` Consolidation** | Eliminate portal-specific CSS overrides; ship `DataTable` mobile card-stacking and WCAG 2.2 AA compliance. |
| **Adopt Now (0–6 mo)** | **WebAuthn / Passkeys + `expo-secure-store`** | Add Passkey Conditional UI (`CUS-AUTH-001`, `ADM-AUTH-001`) and encrypted mobile token persistence + refresh. |
| **Adopt Now (0–6 mo)** | **Route-Based Code Splitting & Server Auth Gates** | Replace monolithic client shells with Next.js App Router layouts + `middleware.ts` session checks. |
| **Prepare Architecture Now (6–12 mo)** | **Agentic UI Trust Gradients & Scoped Mandates** | Surface AI agent permissions, token cost previews, and Passkey step-up prompts for autonomous publishing/spend actions. |
| **Prepare Architecture Now (6–12 mo)** | **Configuration-Driven Navigation & Feature Flags** | Drive sidebar/mobile tabs from backend `/api/v1/platform/feature-flags` + RBAC `Permission` claims. |
| **Prepare Architecture Now (6–12 mo)** | **Multi-Tenant White-Label Custom Domains** | Support custom CNAME verification + host-bound cookies + tenant `brandTokens` overrides (`PAR-WLBL-001`). |
| **Evaluate 1–2 Years (2027–2028)** | **Internationalization (i18n / RTL) & Multi-Currency** | Extract UI strings into typed message catalogs (`next-intl` / `i18next`) and currency-aware pricing/payouts. |
| **Evaluate 1–2 Years (2027–2028)** | **Cross-Device Continuity & Push Deep Links** | Wire `expo-notifications` + Universal Links so mobile push alerts open exact approval/inbox drawers. |
| **Evaluate 3–5 Years (2028–2031)** | **Adaptive / Generative Role Workspaces & Voice** | Composable widget registry where AI assistants surface contextual KPI/action cards within strict RBAC bounds. |
