# Enterprise AI Business Growth & Marketing Automation Platform

> **Architecture:** Polyglot Monorepo & Modular Monolith  
> **Tenancy Model:** Option C — Dual Internal Enterprise + Commercial Multi-Tenant SaaS + Sandbox Mode  
> **Primary Environment:** Google Antigravity IDE  
> **Supported Agents:** Antigravity Agent, Gemini CLI, OpenAI Codex, Claude Code  

---

## 🌟 Supported Channels & Omnichannel Networks

- **Search & Local SEO:** Google Business Profile, Google Ads, Google Analytics (GA4)
- **Social Media:** Meta (Facebook & Instagram), LinkedIn, X (Twitter), YouTube, Pinterest
- **Messaging & Engagement:** WhatsApp Business Cloud API
- **AI Capabilities:** Brand Copywriting, Multi-variant Posts, AI Images, Video Briefs, Automated Review Replies, Predictive Analytics

---

## 🏛️ Monorepo Structure

```text
Social_Media_Tool/
├── .agents/                 # AI Development Framework (Rules, Skills, Hooks, MCP)
├── AGENTS.md                # Universal AI Agent Engineering Charter
├── GEMINI.md                # Gemini CLI & Antigravity IDE Configuration
├── CLAUDE.md                # Claude Code Configuration
│
├── apps/
│   ├── backend/             # Python 3.12 + FastAPI + SQLAlchemy 2.0 + Celery
│   ├── web-admin/           # Next.js 15 + React 19 + TypeScript (Admin Console)
│   ├── web-customer/        # Next.js 15 + React 19 + TypeScript (Customer & Agency Portal)
│   └── mobile/              # React Native + Expo SDK 52 (Android & iOS)
│
├── packages/
│   ├── ui/                  # Shared UI Design System (Tailwind CSS + shadcn/ui)
│   ├── ts-types/            # Shared TypeScript contracts generated from FastAPI OpenAPI
│   └── config/              # Shared ESLint, Prettier, and TypeScript configs
│
├── infrastructure/
│   ├── docker/              # Dockerfiles & Compose assets (Postgres 16, Redis 7, MinIO)
│   └── scripts/             # Local development bootstrap & seed utilities
│
└── docs/                    # 48 Architectural, Product, and Deployment Specifications
```

---

## 🚀 Quickstart & Local Development

### Prerequisites
- **Python 3.12+** & **uv package manager**
- **Node.js 22+** & **pnpm 11+** (`npm install -g pnpm@11.25.0`)
- **Docker Desktop** (optional for native dev, required for containerized Postgres/Redis)
- **Git for Windows**

### 1-Command Local Setup (Windows PowerShell)
```powershell
.\local_setup.ps1
```
Automatically verifies dependencies, checks ports, provisions `.env` from `.env.example`, starts backing infrastructure, initializes virtual environments, and displays the service dashboard.

### Local Management Commands
```powershell
# Check running service status and health endpoints
.\local_status.ps1

# Tail service logs (e.g. backend API)
.\local_logs.ps1 -Service backend -Tail

# Stop local development processes cleanly
.\local_stop.ps1

# Restart entire environment
.\local_setup.ps1 -Action Restart
```

### Docker-Based Local Infrastructure
```powershell
# Start PostgreSQL 16 (pgvector), Redis 7.2, and MinIO only
docker compose up -d db redis minio

# Start all platform containers
docker compose up -d

# Stop all containers
docker compose down
```

---

## 🔒 Security & Safe Operation

- **Zero Hardcoded Secrets:** All credentials are loaded via environment variables and encrypted at rest with **AES-256-GCM** using unique 12-byte IVs.
- **PostgreSQL Row-Level Security (RLS):** All tenant entities enforce `tenant_id` isolation policies at the database layer.
- **Deterministic Sandbox Mode:** In development, third-party network adapters default to `SandboxMockAdapter` to prevent unexpected external API charges.
- **Non-Destructive Governance:** Database mutations strictly follow backward-compatible expand-and-contract migrations (`alembic upgrade head`).

---

## 📚 Core Documentation Links

- **Engineering Charter:** [`AGENTS.md`](file:///d:/scratch/Social_Media_Tool/AGENTS.md)
- **System Architecture Document:** [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md)
- **Product Requirements Document:** [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md)
- **Local Development Guide:** [`docs/deployment/LOCAL_DEVELOPMENT_GUIDE.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/LOCAL_DEVELOPMENT_GUIDE.md)
- **Docker Guide:** [`docs/deployment/DOCKER_GUIDE.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/DOCKER_GUIDE.md)
- **Vercel Deployment Guide:** [`VERCEL_DEPLOYMENT_GUIDE.md`](file:///d:/scratch/Social_Media_Tool/VERCEL_DEPLOYMENT_GUIDE.md)
- **VPS Deployment Guide:** [`docs/deployment/VPS_DEPLOYMENT_GUIDE.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/VPS_DEPLOYMENT_GUIDE.md)
- **Implementation Status:** [`docs/project-management/IMPLEMENTATION_STATUS.md`](file:///d:/scratch/Social_Media_Tool/docs/project-management/IMPLEMENTATION_STATUS.md)
