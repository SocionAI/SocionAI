# 03 — Complete Web Route Inventory

All **61** Next.js App Router pages were probed against the live local Docker portals (`:3000`, `:3001`, `:3002`) and returned HTTP `200`.

## Customer Portal (`http://127.0.0.1:3000/` — 25 Page Routes + SEO Metadata)
- **Public / Legal / Info (12):** `/`, `/about`, `/acceptable-use`, `/contact`, `/cookies`, `/data-deletion`, `/pricing`, `/privacy`, `/refund-policy`, `/security`, `/status`, `/terms`
- **SEO Metadata (2):** `/robots.txt`, `/sitemap.xml` (`200`)
- **Authenticated / Workspace (13):** `/analytics`, `/approvals`, `/automations`, `/billing`, `/campaigns`, `/creative-studio`, `/crm`, `/dashboard`, `/inbox`, `/integrations/callback`, `/publishing`, `/seo`, `/settings/security`

## Partner Portal (`http://127.0.0.1:3001/` — 17 Routes)
- **Public / Legal / Info (12):** `/`, `/about`, `/acceptable-use`, `/contact`, `/cookies`, `/data-deletion`, `/pricing`, `/privacy`, `/refund-policy`, `/security`, `/status`, `/terms`
- **Authenticated / Workspace (5):** `/bookings`, `/customers`, `/payouts`, `/settings/security`, `/whitelabel`
- **Audit Fix Applied:** Added `/api/v1/auth/me` session hydration in `PartnerPortalShell.tsx` so direct navigation/reload on authenticated routes preserves session, and replaced hardcoded `http://localhost:3001/...` footer links with `<Link>`.

## Admin Portal (`http://127.0.0.1:3002/` — 19 Routes)
- **Public / Legal / Info (12):** `/`, `/about`, `/acceptable-use`, `/contact`, `/cookies`, `/data-deletion`, `/pricing`, `/privacy`, `/refund-policy`, `/security`, `/status`, `/terms`
- **Authenticated / Governance (7):** `/ai-governance`, `/automations`, `/billing`, `/compliance`, `/integrations`, `/release-governance`, `/tenants`

## Backend Health & OpenAPI (`http://127.0.0.1:8000/`)
- `/health`: `200`
- `/api/v1/health`: `200`
- `/openapi.json`: `200` (`2,012,130` bytes; requires `>10s` timeout on initial cold fetch)
