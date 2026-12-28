# 17 — Domain, Subdomain & Authentication Boundary Architecture

> **Execution Rule:** No DNS, hosting, or production config changes are made during this planning phase.

---

## 1. Localhost-to-Production Domain Mapping

| Application | Current Local URL | Proposed Production Domain | Purpose |
|---|---|---|---|
| **Customer Portal** | `http://localhost:3000` | `https://socionai.com` (`www.socionai.com` -> 301 redirect to apex) | Public website, pricing, customer & agency workspace |
| **Partner Portal** | `http://localhost:3001` | `https://partner.socionai.com` | Partner landing, client/directory ops, white-label, payouts |
| **Admin Portal** | `http://localhost:3002` | `https://admin.socionai.com` | Platform administration, governance, security, monitoring |
| **Backend API** | `http://localhost:8000` | `https://api.socionai.com` | FastAPI `/api/v1/*` + webhooks + OAuth callbacks |

---

## 2. DNS, TLS, Cookie Scope & Security Boundaries

1. **Reverse Proxy & TLS:** Terminate TLS 1.3 at edge/CDN/ALB; enforce HSTS (`max-age=31536000; includeSubDomains`); route by `Host` header to `customer-portal`, `partner-portal`, `admin-portal`, and `backend`.
2. **Cookie Scope & Session Isolation (`Critical Security Design`):**
   - **Do NOT share wildcard `.socionai.com` auth cookies across Admin and Customer/Partner.**
   - Scope `admin.socionai.com` auth cookies strictly to `Host=admin.socionai.com` (`HttpOnly; Secure; SameSite=Strict`) to prevent cross-subdomain session leakage or CSRF from white-label/customer contexts.
   - Customer (`socionai.com`) and Partner (`partner.socionai.com`) should likewise use host-scoped cookies or explicit OAuth/OIDC SSO redirects if cross-portal login is desired.
   - **Partner Portal Fix:** Align `partner-portal` to cookie-only auth (like `customer-portal` and `admin-portal`) instead of holding `access_token` in React `useState`.
3. **CORS & OAuth Callback URLs:**
   - Backend `CORS_ALLOWED_ORIGINS` must explicitly list `https://socionai.com`, `https://partner.socionai.com`, and `https://admin.socionai.com` (never `*` with `allow_credentials=True`).
   - Register exact OAuth redirect URIs per provider (e.g., `https://socionai.com/integrations/callback`).
4. **Mobile Deep Linking & Universal Links:**
   - Replace `socionai-*` schemes or map `https://socionai.com/.well-known/apple-app-site-association` & `assetlinks.json` for iOS Universal Links / Android App Links.
5. **Agency White-Label Custom Domains (Future):**
   - Support `CNAME` verification + automated ACME/TLS provisioning (e.g., Cloudflare for SaaS / Caddy / ALB) with host-bound session cookies so custom agency domains never inherit `socionai.com` cookies.

---

## 3. Hosting & Deployment Topologies (Vercel, Render, VPS & Shared Hosting)

### 3.1 Recommended Split Cloud: Vercel (3 Web Portals) + Render (Backend, Workers, DB & Redis)

| Layer | Platform | Service / Project | Root Directory / Command | Domain / Role |
|---|---|---|---|---|
| **Customer Web** | Vercel | `customer-portal` | Root: `apps/customer-portal` · Install: `cd ../.. && pnpm install --frozen-lockfile` · Build: `cd ../.. && pnpm --filter customer-portal build` | `socionai.com` (`www` -> 301 apex) |
| **Partner Web** | Vercel | `partner-portal` | Root: `apps/partner-portal` · Install: `cd ../.. && pnpm install --frozen-lockfile` · Build: `cd ../.. && pnpm --filter partner-portal build` | `partner.socionai.com` |
| **Admin Web** | Vercel | `admin-portal` | Root: `apps/admin-portal` · Install: `cd ../.. && pnpm install --frozen-lockfile` · Build: `cd ../.. && pnpm --filter admin-portal build` | `admin.socionai.com` |
| **Backend API** | Render | `socionai-backend` (Web Service, Python 3.12+) | Build: `cd apps/backend && pip install uv && uv sync --frozen` · Start: `cd apps/backend && uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT` | `api.socionai.com` (`/api/v1/*`, `/health`) |
| **Task Worker** | Render | `socionai-celery-worker` (Background Worker) | Start: `cd apps/backend && uv run celery -A app.core.celery_app worker -Q default,publishing,ai_gen,sync,webhooks -l info` | Async publishing, AI gen, sync |
| **Scheduler** | Render | `socionai-celery-beat` (Background Worker, **1 instance max**) | Start: `cd apps/backend && uv run celery -A app.core.celery_app beat -l info` | `LeaseScheduler` (Redlock) |
| **Database & Cache** | Render / Managed | PostgreSQL 16 (`pgvector` + non-superuser `socionai_app` `NOBYPASSRLS`) + Redis 7.2 + S3/R2 | Pre-deploy: `cd apps/backend && uv run alembic upgrade head` | RLS tenant isolation & broker |

- **Vercel Env Vars (all 3 portals):** `NEXT_PUBLIC_API_URL=https://api.socionai.com`, `NEXT_PUBLIC_CUSTOMER_PORTAL_URL=https://socionai.com`, `NEXT_PUBLIC_PARTNER_PORTAL_URL=https://partner.socionai.com`, `NEXT_PUBLIC_ADMIN_PORTAL_URL=https://admin.socionai.com`, `NODE_ENV=production`.
- **Render Backend Env Vars:** `ENVIRONMENT=production`, `DEBUG=false`, `CORS_ALLOWED_ORIGINS=["https://socionai.com","https://partner.socionai.com","https://admin.socionai.com"]`, real SMTP (never `local_capture`), real AES/JWT secrets, and live payment keys (`apps/backend/app/core/config.py` enforces fail-safes on startup).
- **What Cannot Run on Vercel:** FastAPI, Celery Worker/Beat, PostgreSQL 16 (`pgvector` + RLS), and Redis **cannot** run on Vercel serverless functions and must stay on Render or a VPS.
- **Alternative (All-on-Render):** The 3 Next.js portals can also be deployed as Render Web Services (`pnpm --filter <pkg> start`), though Vercel provides native Next.js edge caching and preview deployments.

### 3.2 Self-Hosted All-in-One: VPS (Docker Compose + NGINX)

- **Minimum Specs (Single-Host):** Ubuntu 24.04 LTS / Debian 12, 4+ vCPU (8 recommended), 8–16 GB RAM, 80+ GB NVMe SSD, Docker Engine 26+ & Compose v2+.
- **Execution:** Use `infrastructure/docker/docker-compose.prod.yml` (and `Dockerfile.{backend,web-customer,partner-portal,web-admin}`) with `.env.production` (copy from `.env.production.example`).
- **Reverse Proxy & TLS:** Terminate TLS 1.3 (Let's Encrypt / Certbot) in NGINX and route by `server_name`:
  - `socionai.com` -> `127.0.0.1:3000`
  - `partner.socionai.com` -> `127.0.0.1:3001`
  - `admin.socionai.com` -> `127.0.0.1:3002`
  - `api.socionai.com` -> `127.0.0.1:8000` (with WebSocket `Upgrade` headers if needed)
- **Backups:** Always run a verified `pg_dump` backup (`PlatformBackupRecord`) before `alembic upgrade head` in `PROD`.

### 3.3 Shared Hosting (cPanel / Plesk / Hostinger / GoDaddy) — Compatibility Assessment

| Component | Shared Hosting Support | Verdict & Technical Reason |
|---|---|---|
| **Backend (`FastAPI` + `Celery` + `Beat`)** | **Not Supported** | Shared hosting lacks persistent background daemons (`celery worker`/`beat`), custom Python 3.12+ `uv` environments, and Redis brokers. |
| **Database (`PostgreSQL 16` + `pgvector` + `RLS`)** | **Not Supported** | Standard shared hosting only provides MySQL/MariaDB or restricted Postgres without `pgvector` extensions or custom `NOBYPASSRLS` role setup (`init-app-role.sh`). |
| **Next.js Portals (`customer`, `partner`, `admin`)** | **Not Recommended** | Basic shared hosting serves static HTML/PHP only. Static `output: "export"` breaks SSR, dynamic metadata, and planned `middleware.ts` auth gates. Even Node-enabled cPanel plans struggle with monorepo `pnpm` workspaces and memory limits. |

- **Practical Path if You Own Shared Hosting:** Keep only your domain DNS (or marketing email) on your existing host, and point `A`/`CNAME` records for `socionai.com`, `partner.socionai.com`, `admin.socionai.com` to **Vercel** and `api.socionai.com` to **Render** or a **VPS**.

---

## 4. Existing `docs/deployment/` Drift to Sync During Implementation

- `docs/deployment/VERCEL_DEPLOYMENT_GUIDE.md` and `docs/deployment/RENDER_DEPLOYMENT_GUIDE.md` currently reference legacy `apps/web-admin` / `apps/web-customer` paths and omit `apps/partner-portal` (`partner.socionai.com`). Sync those guides when Stage 1/Stage 6 deployment configs are updated.
