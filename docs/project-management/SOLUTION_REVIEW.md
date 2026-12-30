# SocionAI solution review

This review describes the current workspace and the local DEV deployment. The [page inventory](../Inventory.md) contains page-level records and the [API operation inventory](API_OPERATION_INVENTORY.md) lists the registered HTTP operations from the DEV OpenAPI schema. The [implementation status](IMPLEMENTATION_STATUS.md) tracks milestones. An endpoint or screen being present does not establish that every external provider or device has been verified.

## Architecture

| Layer | Responsibility | Source |
| --- | --- | --- |
| Web | Separate Customer, Partner and Admin Next.js portals | [apps](../../apps/) |
| Mobile | Android and iOS apps for each of the three experiences, using shared Expo components | [mobile core](../../packages/mobile-core/) |
| Shared UI | App shell, authentication controls, branding, tables, forms and hooks | [UI package](../../packages/ui/) |
| API | FastAPI modular monolith with versioned routes, request validation and authorization | [application entry point](../../apps/backend/app/main.py) |
| Data | PostgreSQL, SQLAlchemy and Alembic; tenant-scoped transactions and RLS | [database core](../../apps/backend/app/core/database.py), [migrations](../../apps/backend/alembic/) |
| Background work | Celery workers and Beat, Redis broker/cache and leased scheduling | [Celery configuration](../../apps/backend/app/core/celery_app.py), [scheduler](../../apps/backend/app/core/scheduler.py) |
| Storage and email | S3-compatible object storage, local DEV mail capture | [DEV Compose overlay](../../infrastructure/docker/docker-compose.dev.yml) |
| Security | Session cookies and JWT validation, tenant and business permissions, encrypted OAuth tokens and outbound URL controls | [authorization](../../apps/backend/app/core/authorization.py), [security](../../apps/backend/app/core/security.py), [SSRF controls](../../apps/backend/app/core/ssrf.py) |
| Delivery | DEV, QA and PROD configuration and governed promotion gates | [environment matrix](../deployment/ENVIRONMENT_MATRIX.md), [release governance](../deployment/CI_CD_AND_RELEASE_GOVERNANCE.md) |

Requests pass from a portal through the API to authorized domain services and tenant-scoped data. Scheduled work uses Celery and Redis. Integrations use provider adapters and sandbox behavior in DEV. See the [architecture document](../architecture/SAD.md) and [ADRs](../adr/) for decisions and constraints.

## Functional areas

| Area | Functionality | Implementation |
| --- | --- | --- |
| Identity | Registration, sign-in, sessions, password recovery, MFA, OTP and access controls | [identity](../../apps/backend/app/modules/identity/) |
| Tenancy | Organizations, membership, invitations, teams and agency delegation | [tenancy](../../apps/backend/app/modules/tenancy/) |
| Business | Business profiles, branches, staff assignments, verification, catalogs and brand assets | [business](../../apps/backend/app/modules/business/) |
| Business operations | Additional business operational records and workflows | [business operations](../../apps/backend/app/modules/business_ops/) |
| Branding | Tenant branding, white-label configuration and service registry | [branding](../../apps/backend/app/modules/branding/) |
| Integrations | OAuth, connection management, sync and provider-specific APIs for Google Business, Google Ads, GA4, Meta, LinkedIn, X, YouTube, Pinterest, TikTok and WhatsApp | [integrations](../../apps/backend/app/modules/integrations/) |
| AI and creative | Generation, prompt and model management, usage tracking, creative projects, templates and brand assets | [AI engine](../../apps/backend/app/modules/ai_engine/), [creative studio](../../apps/backend/app/modules/creative_studio/) |
| Publishing | Content drafts, calendar, scheduling, dispatch and publication history | [publishing](../../apps/backend/app/modules/publishing/) |
| Approvals | Review workflows, stages, decisions, reminders and audit records | [approvals](../../apps/backend/app/modules/approvals/) |
| Campaigns | Campaign planning, lifecycle, budgets and related reporting | [campaigns](../../apps/backend/app/modules/campaigns/) |
| Marketing automation | Versioned workflows, triggers, execution, retries, approvals and run monitoring | [automation](../../apps/backend/app/modules/automation/), [acceptance plan](../product/MARKETING_AUTOMATION.md) |
| Inbox | Unified conversations, replies, routing and service-level monitoring | [inbox](../../apps/backend/app/modules/inbox/) |
| CRM | Contacts, companies, leads, scoring, opportunities, activities, segments and consent-aware outreach | [CRM](../../apps/backend/app/modules/crm/) |
| Analytics and BI | Consolidated metrics, reports, report builder, exports and scheduled delivery | [analytics](../../apps/backend/app/modules/analytics/) |
| SEO and SMO | Website verification, audits, keywords, local SEO, recommendations and social optimization | [SEO](../../apps/backend/app/modules/seo/) |
| Billing | Plans, subscriptions, entitlements, quotas and billing records | [billing](../../apps/backend/app/modules/billing/) |
| Engagement | Support, knowledge, partner operations and customer lifecycle features | [engagement](../../apps/backend/app/modules/engagement/) |
| Telephony | Call and softphone interfaces with provider boundaries | [telephony](../../apps/backend/app/modules/telephony/) |
| Ecosystem | Plugins, developer tooling, low-code definitions and enterprise search | [ecosystem](../../apps/backend/app/modules/ecosystem/) |
| Platform operations | Administration, global search, governance, audit and release records | [platform operations](../../apps/backend/app/modules/platform_ops/) |
| CMS | Public pages, blog and newsletter management | [CMS](../../apps/backend/app/modules/cms/) |
| Notifications and realtime | Notification delivery and tenant-scoped event streams | [notifications](../../apps/backend/app/modules/notifications/), [realtime](../../apps/backend/app/modules/realtime/) |
| Health and jobs | Readiness probes and background job examples | [health](../../apps/backend/app/modules/health/), [sample jobs](../../apps/backend/app/modules/sample_jobs/) |

## Experiences

| Experience | Web | Mobile | Main audience |
| --- | --- | --- | --- |
| Customer | [Customer portal](../../apps/customer-portal/) | [Android](../../apps/customer-android-app/), [iOS](../../apps/customer-ios-app/) | Tenant workspace owners and members |
| Partner | [Partner portal](../../apps/partner-portal/) | [Android](../../apps/partner-android-app/), [iOS](../../apps/partner-ios-app/) | Partner and agency operations |
| Administration | [Admin portal](../../apps/admin-portal/) | [Android](../../apps/admin-android-app/), [iOS](../../apps/admin-ios-app/) | Platform administrators and operations |

The customer, partner and administration experiences have separate entry points. Shared types and configuration live in [packages](../../packages/). Page-level acceptance and outstanding review decisions are recorded in the page inventory.

## Verification and remaining decisions

- [Latest isolated DEV run](../../reports/test-reports/backend-services-de75637146374918b2f132b669a7921d/results.json) passed 60 backend E2E tests and 43 browser tests, including restricted search and 24 responsive cases.
- [Build, type, lint and spelling checks](../../reports/test-reports/platform-checks-20261230T135554608233Z-0fec24a2/) passed for the tested source snapshot. Later documentation edits require refreshed source-bound evidence.
- Live billing provider execution remains unavailable outside sandbox modes. Remote deployment and restore execution remain gated. See the [audit guide](PROMPT_33_AUDIT.md) and [release governance](../deployment/CI_CD_AND_RELEASE_GOVERNANCE.md).
- Native APK/IPA builds and device tests require the corresponding toolchains. Web and JavaScript checks do not establish native device behavior.
- Live social provider access requires separate provider authorization and environment-specific credentials. DEV tests use sandbox adapters.
- QA and PROD promotion require separate approvals and release evidence. No promotion is implied by DEV success.

## Review sequence

Review experience boundaries and page records first, then domain behavior and API contracts, tenant isolation, background processing, provider limitations and release readiness. Record accepted gaps in the [status tracker](IMPLEMENTATION_STATUS.md).
