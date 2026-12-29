# SocionAI — Service Catalogue, Roles, Pages & Module Functional Guide

**Product Identity:** `SocionAI` (Enterprise Agentic AI for Social Marketing, Cloud Telephony & Revenue Growth)  
**Architecture:** Polyglot Monorepo & Modular Monolith (`PostgreSQL 16` with `FORCE ROW LEVEL SECURITY`, `FastAPI`, `Celery + Redis`, `Next.js 15 / React 19`, `Expo SDK 58`)  
**Scope:** Local `DEV` & Isolated Verification Reference (`QA` / `PROD` are strictly isolated and require separate release approval).

---

## 1. Local & Containerized Services

| Service Name | Container (`docker-compose.yml`) | Local URL / Port | Purpose |
| :--- | :--- | :--- | :--- |
| **Customer & Agency Portal** | `marketing_platform_web_customer` | `http://localhost:3000` | Multi-tenant customer & agency marketing workspace + 11 public/legal/status pages |
| **Partner & Vendor Portal** | `marketing_platform_partner_portal` | `http://localhost:3001` | Partner KYC, Directory NAP sync, Staff Availability, Payouts, Success Plans + 11 compliance pages |
| **Admin Console** | `marketing_platform_web_admin` | `http://localhost:3002` | Platform administration, governance, monitoring, licensing, RBAC simulator + 11 compliance pages |
| **FastAPI Backend** | `marketing_platform_backend` | `http://localhost:8000` (`/api/v1/health`, `/docs`) | Versioned `/api/v1/` REST API with `SET LOCAL app.current_tenant_id` RLS middleware |
| **PostgreSQL 16 + pgvector** | `marketing_platform_db` | `127.0.0.1:5432` | Primary relational + vector store (`NOSUPERUSER NOBYPASSRLS` application role) |
| **Redis 7.2** | `marketing_platform_redis` | `127.0.0.1:6379` | Celery broker, rate-limit token buckets, Redlock Beat locks, AI FinOps reservations |
| **Celery Worker** | `marketing_platform_worker` | Internal (`publishing`, `ai_gen`, `sync`, `webhooks`) | Asynchronous publishing, AI generation, webhook ingestion, and workflow execution |
| **Celery Beat** | `marketing_platform_beat` | Internal | Distributed periodic scheduler with Redis lease leadership |
| **MinIO (S3)** | `marketing_platform_minio` | `127.0.0.1:9000` | Pre-signed S3 media & creative asset storage |
| **Mailpit (DEV Mail)** | `marketing_platform_mailpit` | SMTP `127.0.0.1:1025` / Web `http://localhost:8025` | Local DEV email & Email OTP verification capture |
| **Mobile Apps (6 Expo Targets)** | `packages/mobile-core` + `apps/{customer,partner,admin}-{android,ios}-app` | `.\scripts\build-mobile.ps1` | Cross-platform Android APK & iOS IPA builds aligned 1:1 with Customer, Partner, and Admin portals |

---

## 2. Seeded DEV Accounts & Roles (`scripts/seed_default_accounts.py`)

> [!IMPORTANT]
> These accounts exist **only** in `DEV` / `Sandbox` environments. Never use seeded DEV credentials in `QA` or `PROD`.

| Portal / Mobile App | Role | Email | Password | Organization / Scope |
| :--- | :--- | :--- | :--- | :--- |
| **Customer Portal (`:3000`) & `customer-{android,ios}-app`** | `OWNER` (Standard Org) | `owner@socionai.example.com` | `OwnerPass123!` | `SocionAI Demo Retail Group` — full tenant owner |
| **Customer Portal (`:3000`) & `customer-{android,ios}-app`** | `ADMIN` (Standard Org) | `orgadmin@socionai.example.com` | `OrgAdminPass123!` | `SocionAI Demo Retail Group` — org admin |
| **Customer Portal (`:3000`) & `customer-{android,ios}-app`** | `MEMBER` (Standard Org) | `member@socionai.example.com` | `MemberPass123!` | `SocionAI Demo Retail Group` — standard member |
| **Customer Portal (`:3000`) & `customer-{android,ios}-app`** | `COLLABORATOR` (Standard Org) | `collaborator@socionai.example.com` | `CollabPass123!` | `SocionAI Demo Retail Group` — external collaborator |
| **Customer Portal (`:3000`) & `customer-{android,ios}-app`** | `VIEWER` (Standard Org) | `viewer@socionai.example.com` | `ViewerPass123!` | `SocionAI Demo Retail Group` — read-only viewer |
| **Partner Portal (`:3001`) & `partner-{android,ios}-app`** | `AGENCY OWNER` (Agency Org) | `agency@socionai.example.com` | `AgencyPass123!` | `SocionAI Partner Agency` — multi-client partner/agency owner |
| **Admin Console (`:3002`) & `admin-{android,ios}-app`** | `PLATFORM_ADMIN` (`ENTERPRISE OWNER`) | `admin@socionai.example.com` | `AdminPass123!` | Platform-wide administration (`is_platform_admin=True`) |

---

## 3. Admin Console Pages & Functional Scope (`http://localhost:3002`)

| Tab ID | Page / Workspace | Group | Functional Scope |
| :--- | :--- | :--- | :--- |
| `auth` | **Admin Auth Gate** | Auth | Sign-in (`admin-login-email`/`password`), first-time bootstrap (`admin-tab-bootstrap`), health badge, `ThemeToggle` |
| `overview` | **Platform Overview** | Overview | Cross-tenant KPIs, `DEV`/`QA`/`PROD` environment status, quick navigation cards |
| `bi` | **Platform BI & Reporting** | Overview | Cross-tenant analytics aggregates, exportable platform BI summaries |
| `health` | **Health & Celery Jobs** | Operations | API/DB/Redis/MinIO/Mailpit health probes, Celery queue & worker heartbeat status |
| `monitoring_logs` | **Services, APM & Logs** | Operations | Service latency/throughput telemetry and structured audit/runtime log viewer |
| `incidents_alerts` | **Incidents & Status** | Operations | Platform incident lifecycle, status page announcements, alert acknowledgement |
| `jobs_integrations` | **Jobs, Integrations & Usage** | Operations | Background job monitor, integration health matrix, and tenant usage metering |
| `automations` | **Automation Monitoring** | Operations | Cross-tenant workflow/run aggregate counts (`Refresh totals`, no PII leakage) |
| `ops` | **Monitoring, Tests & Users** | Operations | Platform operational diagnostics, test-run telemetry, and user directory |
| `brand_studio` | **Brand, Theme & Navigation** | Governance | Centralised Admin Brand Studio (`SocionAI` identity, logos, palette, typography, navigation schema, Draft/Publish/Rollback, IP licenses) |
| `cms_pages` | **Dynamic Pages & CMS** | Governance | 11 managed pages (`landing`, `pricing`, `features`, `faq`, `contact`, `terms`, `privacy`, `cookies`, `onboarding`, `maintenance`, `announcements`) with SEO & versioning |
| `service_registry` | **Pluggable Service Registry** | AI & Creative | Live Admin enable/disable/default switching for Telephony, AI, Payment, and Messaging providers |
| `security_audit` | **Security & Audit** | Governance | Immutable audit logs, RBAC policy verification, token/vault security posture |
| `releases` | **Releases, Approvals & Deploy** | Governance | Release registration, `DEV`/`QA`/`PROD` promotion gates, environment locks |
| `support_dr` | **Support, SLA, DR & Config** | Governance | Support ticket queue, SLA tracking, backup/DR readiness, runtime config, and **Dynamic Top Banner** (`PUT /api/v1/platform/banner` for Environment / Notification / Coupon across tiers) |
| `crm_governance` | **CRM Governance** | Governance | Aggregate non-PII CRM pipeline & lead metrics across tenants |
| `seo_settings` | **SEO & Crawler Governance** | Governance | Crawler rate limits, indexing policies, and global SEO governance |
| `ai_governance` | **AI Providers & Models** | AI & Creative | Multi-provider routing (Gemini, OpenAI, Claude), model failover, AI health probe, FinOps caps |
| `creative_governance` | **Creative Studio & Templates** | AI & Creative | System design templates, brand governance rules, AI creative capabilities |
| `service_setup` | **Setup & Service Connections** | AI & Creative | AES-256-GCM encrypted platform OAuth apps, SMTP, Stripe/Razorpay, and webhook secrets |
| `organizations` | **Organizations** | Tenants & Billing | Tenant lifecycle, status transitions, enterprise schema/DB isolation |
| `billing` | **Plans & Coupons** | Tenants & Billing | Subscription plan catalogue, feature entitlements, promo coupons |
| `taxonomy` | **Taxonomy & Businesses** | Tenants & Billing | Industry categories, business verification, and directory taxonomy |

---

## 4. Customer & Agency Portal Pages (`http://localhost:3000`) & Partner Portal (`http://localhost:3001`)

| Tab / Route | Page / Workspace | Group | Functional Scope |
| :--- | :--- | :--- | :--- |
| `/` (`auth`) | **Customer Auth Gate** | Auth | Sign-in, self-serve registration (Standard/Agency), password reset via Email OTP, `ThemeToggle` |
| `/status` | **Public Platform Status** | Public | Live service availability & incident status page |
| `/integrations/callback` | **OAuth Return Handler** | OAuth | Secure PKCE/state OAuth callback handoff & recovery |
| `dashboard` | **Dashboard** | Overview | Tenant KPIs, quick connect CTA, **AgentOrchestratorSection** (9-stage autonomous agent, mode control `off`/`assist`/`approval`/`auto`, attention triage) |
| `agency` | **Agency Portfolio / View** | Overview | Multi-client agency portfolio switcher, delegated workspace metrics |
| `integrations` | **Connected Accounts** | Overview | 11-provider OAuth connection hub, popup authorization, token health & disconnect |
| `setup` | **Setup & Settings** | Account | Onboarding readiness checklist, embedded OAuth, CRM/Calendar/X BYOK/SEO setup |
| `billing` | **Subscription & Billing** | Account | Active plan, Stripe/Razorpay checkout, usage metering, invoices |
| `support` | **Support** | Account | Diagnostic support ticket creation & paginated ticket history |
| `businesses` | **Businesses & Brand** | Workspace | Multi-location businesses, `BusinessBrandProfile`, brand colors/logos |
| `workspace` | **Workspace & Team** | Workspace | Member invitations, RBAC role management (`OWNER`..`VIEWER`) |
| `ai_studio` | **AI Creative Studio** | Studio & Ops | AI copy/image/template wizard, visual editor, C2PA provenance |
| `campaigns` | **Campaigns** | Studio & Ops | 6-step omnichannel campaign wizard, detail sub-tabs, UTM builder, budget alerts |
| `crm` | **CRM & Leads** | Studio & Ops | Contacts, companies, leads, Kanban pipeline, activities, segments, import/export, settings |
| `automations` | **Marketing Automation** | Studio & Ops | Visual graph workflow builder, revisions, branch execution, pause/resume/cancel/retry |
| `calendar` | **Content Calendar** | Studio & Ops | Calendar views, composer modal, publishing queue, publishing history |
| `approvals` | **Content Approvals** | Studio & Ops | 8-category approval inbox, review drawer, delegations, guarded bulk actions |
| `inbox` | **Unified Inbox** | Studio & Ops | 3-panel omnichannel inbox, internal notes, AI reply drafts, review analytics |
| `telephony` | **Cloud Telephony & Live Ops** | Studio & Ops | Floating WebRTC Softphone, call logs with masked numbers & AI sentiment, `User Live Status`, DID & Sticky Agent routing |
| `white_label` | **White-Label & Domain** | Account | Org-level custom domain, logos, and theme overrides (PostgreSQL RLS isolated) |
| `gbp` | **Google Business** | Channels | Verified locations, GBP posts, reviews & replies |
| `meta` | **Meta Social** | Channels | Facebook Pages & Instagram Business publishing, container polling, insights |
| `linkedin` | **LinkedIn** | Channels | Organization pages, posts, engagement analytics |
| `x` | **X (Twitter)** | Channels | BYOK credentials, posts/threads, engagement metrics |
| `youtube` | **YouTube** | Channels | Channel sync, video calendar, playlists, analytics |
| `pinterest` | **Pinterest** | Channels | Boards, pins, visual publishing |
| `whatsapp` | **WhatsApp** | Channels | WABA senders, approved templates, 24h CSW messaging, prepaid wallet |
| `analytics` | **Analytics & BI** | Growth | Unified cross-channel KPIs and custom report builder |
| `seo` | **SEO & SMO** | Growth | Site audits, keyword tracking, backlinks, growth reports |
| `google_ads` | **Google Ads** | Growth | Campaigns, ad groups, spend safeguards, micros formatting |
| `google_analytics` | **Google Analytics (GA4)** | Growth | GA4 properties, `keyEvents`, realtime & attribution |

---

## 5. Mobile App Screens (`apps/mobile/app/`)

Expo SDK 58 + Expo Router + NativeWind:
- `/(auth)/login`: Secure session sign-in (`expo-secure-store`)
- `/(tabs)/index`: Mobile Dashboard overview
- `/(tabs)/accounts`: Connected social accounts
- `/(tabs)/analytics`: Analytics & BI summary
- `/(tabs)/approvals`: Content approvals queue
- `/(tabs)/calendar`: Content calendar & schedule
- `/(tabs)/campaigns`: Campaigns list & status
- `/(tabs)/creative`: AI Creative Studio drafts
- `/(tabs)/crm`: CRM contacts & leads
- `/(tabs)/inbox`: Unified inbox messages
- `/(tabs)/seo`: SEO audit & keywords
- `/automations/index`: Automation workflows & runs

---

## 6. Reusable `@socion/ui` Components (`packages/ui/src/`)

| Component / Hook | Purpose |
| :--- | :--- |
| `AppShell` | Grouped desktop sidebar with `lucide-react` icons, `Ctrl+K` command palette, sticky acrylic header, mobile bottom nav rail |
| `ThemeToggle` | Single `Light Mode` / `Dark Mode` toggle button synced across `localStorage` and `socionai-theme` cookie |
| `UserMenu` | Account avatar dropdown with email, role/status badge, workspace quick links, and Sign Out |
| `BrandLogo` | Automatic SocionAI primary (`logo.png`) / knockout white (`socionai-logo-white.png`) switcher |
| `DataTable`, `Pagination`, `PageSizeSelector`, `TableToolbar` | `40px` touch-target pagination (`10`/`20`/`50`/`100`), sorting, empty/error/skeleton states |
| `LoadingStates` (`PageLoader`, `TableSkeleton`, `SkeletonLoader`, `LoadingSpinner`, `EmptyState`, `ErrorState`) | Unified loading & state surfaces |
| `ConfirmDialog`, `FormPrimitives`, `FilterControls`, `LazyMedia`, `PulseCard`, `StatusBadge`, `EnvironmentBanner`, `AnalyticsCharts` | Accessible Radix/Tailwind primitives enforcing SocionAI solid-fill palette |

---

## 7. Backend Modules (`apps/backend/app/modules/`)

`ai_engine`, `analytics`, `approvals`, `automation` (including `agent_orchestrator.py`), `billing`, `branding` (`service_registry.py`), `business`, `campaigns`, `cms`, `creative_studio`, `crm`, `health`, `identity`, `inbox`, `integrations`, `notifications`, `platform_ops`, `publishing`, `sample_jobs`, `seo`, `telephony`, `tenancy`.

---

## 5. Progressive Web App (PWA) Support

- **Web Admin (`:3000`) & Web Customer (`:3001`):** Serve `/manifest.webmanifest` (`display: "standalone"`, `theme_color: "#E32200"`) and `/sw.js` (static shell caching for `/icon.svg`, `/branding/logo.png`, `/branding/socionai-logo-white.png` while bypassing `/api/`). Registered via `PwaRegistrar` in `@socion/ui`.
- **Mobile App (`apps/mobile`):** Configured in `app.config.ts` (`web.display: "standalone"`, `web.shortName: "SocionAI"`, `web.themeColor: "#E32200"`).
