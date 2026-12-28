# Vercel & Production Cloud Deployment Guide

**Document ID:** `ENG-DEP-002`  
**Classification:** Cloud Deployment Specification  
**Architecture Model:** Multi-Tenancy Architecture (Dual Enterprise Internal + Multi-Tenant SaaS)  
**Infrastructure Division:** Vercel (Frontends) + VPS / Cloud (Backend, Workers, DB)  

---

## 1. Production Topology & Responsibility Boundaries

The platform separates presentation-tier web portals from compute-intensive backend automation:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         Vercel Edge Platform (Serverless)                    │
│                                                                              │
│    ┌──────────────────────────────────┐  ┌─────────────────────────────────┐ │
│    │      apps/web-admin              │  │      apps/web-customer          │ │
│    │  (Platform Administration Portal)│  │   (Customer & Agency Portal)    │ │
│    │   Next.js 15 App Router / SSR    │  │   Next.js 15 App Router / SSR   │ │
│    └─────────────────┬────────────────┘  └────────────────┬────────────────┘ │
└──────────────────────┼────────────────────────────────────┼──────────────────┘
                       │ HTTPS API Requests (Bearer JWT)    │
                       ▼                                    ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                    Production VPS / Managed Cloud Infrastructure             │
│                                                                              │
│   ┌──────────────────────────────────────────────────────────────────────┐   │
│   │ NGINX Reverse Proxy (TLS 1.3 / Let's Encrypt / Rate Limiting)        │   │
│   └──────────────────────────────────┬───────────────────────────────────┘   │
│                                      │                                       │
│       ┌──────────────────────────────┴──────────────────────────────┐        │
│       ▼                                                             ▼        │
│ ┌───────────────────────────┐                         ┌───────────────────┐  │
│ │ FastAPI Modular Monolith  │                         │ Celery Workers    │  │
│ │ (Python 3.12 / Port 8000) │◄───[Redis 7 Broker]────►│ (publishing,     │  │
│ └─────────────┬─────────────┘                         │  ai_gen, sync)    │  │
│               │                                       └─────────┬─────────┘  │
│               ▼                                                 ▼            │
│ ┌──────────────────────────────────────────────────────────────────────────┐ │
│ │ PostgreSQL 16 Primary (pgvector + Row-Level Security)                    │ │
│ └──────────────────────────────────────────────────────────────────────────┘ │
│ ┌──────────────────────────────────────────────────────────────────────────┐ │
│ │ Cloud Object Storage (AWS S3 / GCS / Cloudflare R2) - Media Assets       │ │
│ └──────────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
```

> [!CRITICAL]
> **What Can and Cannot Run on Vercel:**
> - **CAN RUN ON VERCEL:** Next.js 15 App Router web applications (`apps/web-admin` and `apps/web-customer`).
> - **CANNOT RUN ON VERCEL:** Python FastAPI backend, Celery distributed task workers, Celery Beat scheduler, PostgreSQL 16 database, Redis cache, and WebSocket server. These stateful and long-running services **must remain on the VPS or dedicated cloud compute**.

---

## 2. Deploying Next.js Frontends to Vercel

The monorepo contains two independent web applications designed for Vercel deployment:
1. **Admin Portal (`apps/web-admin`):** Platform owner administration console.
2. **Customer Portal (`apps/web-customer`):** Tenant customer and marketing agency portal.

### 2.1 Vercel Project Settings Matrix

| Setting | Platform Admin Portal (`web-admin`) | Customer & Agency Portal (`web-customer`) |
| :--- | :--- | :--- |
| **Project Name** | `social-marketing-admin` | `social-marketing-customer` |
| **Framework Preset** | Next.js | Next.js |
| **Root Directory** | `apps/web-admin` | `apps/web-customer` |
| **Build Command** | `cd ../.. && pnpm --filter web-admin build` | `cd ../.. && pnpm --filter web-customer build` |
| **Output Directory** | `.next` | `.next` |
| **Install Command** | `cd ../.. && pnpm install --frozen-lockfile` | `cd ../.. && pnpm install --frozen-lockfile` |

---

### 2.2 Required Environment Variables on Vercel

Configure these variables under **Project Settings ➔ Environment Variables** in the Vercel dashboard:

#### For Both Applications (`apps/web-admin` & `apps/web-customer`):
```ini
# Production Backend API Gateway URL (Points to your production VPS)
NEXT_PUBLIC_API_URL=https://api.yourdomain.com

# Public Portal URLs
NEXT_PUBLIC_ADMIN_URL=https://admin.yourdomain.com
NEXT_PUBLIC_CUSTOMER_URL=https://app.yourdomain.com

# Environment indicator
NODE_ENV=production
```

---

## 3. Backend CORS & Authentication Configuration

Because the frontends reside on Vercel domains (`https://admin.yourdomain.com`, `https://app.yourdomain.com`) while the API resides on your VPS (`https://api.yourdomain.com`), the backend must explicitly permit cross-origin requests.

In your VPS `.env.production`:
```ini
CORS_ORIGINS=["https://admin.yourdomain.com","https://app.yourdomain.com"]
```

The FastAPI middleware validates the `Origin` header against this list and injects:
- `Access-Control-Allow-Origin: <origin>`
- `Access-Control-Allow-Credentials: true`
- `Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS`
- `Access-Control-Allow-Headers: Authorization, Content-Type, Idempotency-Key`

---

## 4. Custom Domains & Preview Deployments

1. **Custom Domains:**
   - In Vercel, assign `admin.yourdomain.com` to `web-admin` (CNAME to `cname.vercel-dns.com`).
   - Assign `app.yourdomain.com` to `web-customer` (CNAME to `cname.vercel-dns.com`).
2. **Preview Environments:**
   - For pull request preview builds (`*.vercel.app`), ensure your backend development/staging CORS allows `https://*.vercel.app` or use staging API endpoints.

---

## 5. Deployment Step-by-Step Runbook

1. Push your repository to **GitHub / GitLab / Bitbucket**.
2. Deploy the backend API, PostgreSQL 16, Redis, and Celery workers on your VPS first using `.\enterprise.ps1 -Action deploy` or Docker Compose.
3. Verify that `https://api.yourdomain.com/api/v1/health/live` returns HTTP 200 OK.
4. Log into Vercel and create project 1 (`apps/web-admin`) with root directory `apps/web-admin`.
5. Add `NEXT_PUBLIC_API_URL=https://api.yourdomain.com` and trigger build.
6. Create project 2 (`apps/web-customer`) with root directory `apps/web-customer`.
7. Add `NEXT_PUBLIC_API_URL=https://api.yourdomain.com` and trigger build.
