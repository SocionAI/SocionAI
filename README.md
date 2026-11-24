# Enterprise AI Business Growth & Marketing Automation Platform

An omnichannel enterprise platform designed to empower businesses, marketing agencies, and internal enterprise teams to manage their entire digital presence, marketing automation, AI-driven content generation, and customer reputation across 10+ major networks.

---

## 🌟 Supported Channels & Networks

- **Search & Local SEO:** Google Business Profile, Google Ads, Google Analytics (GA4)
- **Social Media:** Meta (Facebook & Instagram), LinkedIn, X (Twitter), YouTube, Pinterest
- **Messaging & Engagement:** WhatsApp Business Cloud API
- **AI Capabilities:** AI Copywriting, Multi-variant Content Generation, AI Image Generation, AI Video Scripting, Review Response Automation, Predictive Marketing Analytics

---

## 🏛️ Architecture Overview

The platform uses a **Polyglot Monorepo** and **Modular Monolith** pattern:

```text
Social_Media_Tool/
├── .agents/                 # AI Development Framework (Rules, Skills, Hooks, MCP)
├── AGENTS.md                # Universal AI Agent Charter
├── GEMINI.md                # Gemini CLI & Antigravity IDE Configuration
│
├── apps/
│   ├── backend/             # Python + FastAPI + SQLAlchemy 2.0 + Celery (Modular Monolith)
│   ├── web-admin/           # Next.js 15 + React 19 + TypeScript (Admin Console)
│   ├── web-customer/        # Next.js 15 + React 19 + TypeScript (Customer & Agency Portal)
│   └── mobile/              # React Native + Expo (Android & iOS)
│
├── packages/
│   ├── ui/                  # Shared UI Design System (Tailwind CSS + shadcn/ui)
│   ├── ts-types/            # Shared TypeScript contracts generated from FastAPI OpenAPI
│   └── config/              # Shared ESLint, Prettier, and TypeScript configs
│
├── infrastructure/
│   ├── docker/              # Docker Compose (PostgreSQL 16, Redis 7, Celery, MinIO)
│   └── scripts/             # Local development bootstrap & seed utilities
│
└── docs/                    # Architecture Decision Records (ADRs) & system documentation
```

---

## 🏢 Operating Environments & Multi-Tenancy

The platform implements **Option C — Dual Internal Enterprise + Commercial Multi-Tenant SaaS + Sandbox Mode**:

1. **Internal Enterprise:** Single-tenant locked deployment with enterprise SAML SSO and department-level RBAC.
2. **Commercial SaaS:** High-scale multi-tenant infrastructure with PostgreSQL Row-Level Security (RLS) and subscription tier metering.
3. **Demo / Sandbox:** Safe, deterministic mock adapters that simulate social network interactions without hitting live APIs or incurring third-party costs.

---

## 🤖 AI Development Framework

This repository is governed by the **Universal AI Engineering Charter** (`AGENTS.md`) and the open **Agent Skills Standard**.

All AI coding agents (Google Antigravity, Gemini CLI, OpenAI Codex, Claude Code) must strictly follow the non-negotiable lifecycle:

```text
Diagnose  ───►  Plan  ───►  Confirm  ───►  Execute  ───►  Test  ───►  Validate
```

---

## 🚀 Getting Started

### Prerequisites
- Node.js 22+ & pnpm 11+
- Python 3.12+ (managed automatically via `uv`)
- Docker & Docker Compose

### Local Development Setup
Detailed setup instructions and environment variables will be provided during Phase 2 scaffolding.
