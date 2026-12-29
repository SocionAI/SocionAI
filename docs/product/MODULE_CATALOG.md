# Module Catalog & Service Boundaries

**Document ID:** `MOD-CAT-001`  
**Classification:** Modular Monolith Architecture Specification  
**Implementation Target:** `apps/backend/app/modules/`  
**Comprehensive Services, Apps & Packages Catalog:** [SERVICES_AND_APPS_CATALOG.md](../architecture/SERVICES_AND_APPS_CATALOG.md)  

---

## 1. Modular Monolith Architecture Overview

To balance development velocity with long-term architectural cleanliness, the platform is structured as an **in-process Modular Monolith**. Each domain represents a self-contained module with private internal models and public service contracts.

```mermaid
flowchart TD
    subgraph ModularMonolith["FastAPI Backend Modular Monolith"]
        MOD_TENANT["1. Tenancy Module<br/>`app/modules/tenancy/`"]
        MOD_IDENTITY["2. Identity & Access Module<br/>`app/modules/identity/`"]
        MOD_CHANNELS["3. Channels & OAuth Module<br/>`app/modules/channels/`"]
        MOD_AI["4. AI Engine Module<br/>`app/modules/ai_engine/`"]
        MOD_PUBLISH["5. Publishing & Workflow Module<br/>`app/modules/publishing/`"]
        MOD_REPUTATION["6. Reputation & CRM Module<br/>`app/modules/reputation/`"]
        MOD_ANALYTICS["7. Analytics & Insights Module<br/>`app/modules/analytics/`"]
        MOD_BILLING["8. Billing & Subscriptions Module<br/>`app/modules/billing/`"]
    end

    MOD_IDENTITY --> MOD_TENANT
    MOD_PUBLISH --> MOD_CHANNELS
    MOD_PUBLISH --> MOD_AI
    MOD_REPUTATION --> MOD_CHANNELS
    MOD_REPUTATION --> MOD_AI
    MOD_ANALYTICS --> MOD_CHANNELS
    MOD_BILLING --> MOD_TENANT
```

---

## 2. Detailed Module Catalog

### Module 1: Tenancy (`app/modules/tenancy/`)
- **Objective:** Manage platform accounts, multi-layered hierarchies (Tenant, Organization, Business, Location), and country settings.
- **Key Entities:** `Tenant`, `Organization`, `Business`, `Location`, `TenantSetting`.
- **Public API:** `TenancyService.get_tenant_context(tenant_id)`, `TenancyService.create_business(data)`.
- **Extraction Feasibility:** High (pure metadata store).

### Module 2: Identity & Access Management (`app/modules/identity/`)
- **Objective:** Authenticate users, issue JWT tokens, manage roles/permissions (RBAC), and validate session status.
- **Key Entities:** `User`, `Role`, `Permission`, `UserRoleAssignment`, `ApiKey`.
- **Public API:** `AuthService.authenticate_user(email, password)`, `AuthService.verify_permission(user_id, perm)`.
- **Extraction Feasibility:** High (can become an independent OAuth/OIDC microservice).

### Module 3: Integrations Hub & Channel Providers (`app/modules/integrations/`)
- **Objective:** Centralized OAuth 2.0 PKCE + AES-256-GCM TokenVault, signed webhook ingestion, sandbox mocks, and 10 provider sub-modules (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`, `google_ads`, `google_analytics`).
- **Key Entities:** `ProviderCatalog`, `IntegrationConnection`, `OAuthStateToken`, `WebhookEvent`, and provider-specific account/mapping/campaign entities.
- **Supported Providers:** GBP, Meta (FB/IG), LinkedIn, X, YouTube, Pinterest, WhatsApp Business, Google Ads, GA4.
- **Public API:** `services.get_connections_overview()`, `services.initiate_oauth_authorization()`, `services.list_provider_capabilities()`.
- **Extraction Feasibility:** Medium (contains provider adapters & Celery sync/dispatch tasks).

### Module 4: AI Orchestration Engine (`app/modules/ai_engine/`)
- **Objective:** Multi-provider LLM routing, prompt template interpolation, safety guardrails, token usage tracking, and image/video dispatch.
- **Key Entities:** `AiPromptTemplate`, `AiGenerationLog`, `AiModelConfig`, `AiBudgetCap`.
- **Public API:** `AiOrchestratorService.generate_copy(prompt, context)`, `AiOrchestratorService.moderate_content(text)`.
- **Extraction Feasibility:** Very High (ideal candidate for an independent AI worker service).

### Module 5: Publishing & Content Operations (`app/modules/publishing/`)
- **Objective:** Post composer state, media attachments, schedule calendar, multi-step approval workflow, and Celery dispatch.
- **Key Entities:** `Post`, `PostMedia`, `PostTarget`, `PostApproval`, `PublishingLog`.
- **Public API:** `PublishingService.schedule_post(post_data)`, `PublishingService.approve_post(post_id)`.
- **Extraction Feasibility:** Medium (tightly coupled with Celery workers).

### Module 6: Reputation & Unified Social Inbox (`app/modules/inbox/`)
- **Objective:** Unify customer engagement across GBP reviews, Meta comments/app-review-gated DMs, LinkedIn comments, X mentions, YouTube comments, and WhatsApp Business messages with verified capability guards, internal team notes, business-hours SLA escalations, draft-only AI assistance, and approval workflows.
- **Key Entities:** `InboxConversation`, `InboxItem`, `InboxContact`, `InboxInternalNote`, `InboxSlaPolicy`, `InboxAiDraft`, `InboxLabel`, `InboxSavedView`, `InboxSavedReply`, `InboxAuditLog`.
- **Public API:** `service.sync_inbox_from_channels()`, `service.reply_to_conversation()`, `normalizer.project_*()`, `capability_guard.assert_platform_action_permitted()`, `sla.scan_and_escalate_slas()`.
- **Extraction Feasibility:** Medium.

### Module 7: Analytics & Reporting (`app/modules/analytics/`)
- **Objective:** Aggregate impressions, reach, clicks, review trends, and attribution metrics across all connected channels.
- **Key Entities:** `DailyMetricSnapshot`, `ChannelPerformanceRecord`, `AttributionLeadRecord`.
- **Public API:** `AnalyticsService.get_aggregate_dashboard(business_id, start_date, end_date)`.
- **Extraction Feasibility:** High (can transition to an OLAP/ClickHouse data pipeline).

### Module 8: Billing & Subscription Engine (`app/modules/billing/`)
- **Objective:** Handle customer subscription tiers, feature flags, usage-based meter aggregation, and Stripe customer portals.
- **Key Entities:** `SubscriptionPlan`, `TenantSubscription`, `UsageMeterRecord`, `Invoice`.
- **Public API:** `BillingService.check_entitlement(tenant_id, feature_key)`, `BillingService.record_usage()`.
- **Extraction Feasibility:** High.

### Module 9: Campaign Management & Orchestration (`app/modules/campaigns/`)
- **Objective:** Coordinate omnichannel campaigns (`12` objectives, `11`-state gated lifecycle, 6-step wizard, AI/publishing asset linkage, consent-filtered Inbox/WhatsApp audience segments, planned-vs-actual budget ledger & threshold alerts, UTM builder, calendar, attribution analytics & CSV/JSON exports, and team task/comment collaboration).
- **Key Entities:** `Campaign`, `CampaignChannel`, `CampaignAssetLink`, `CampaignAudienceSegment`, `CampaignAudienceLink`, `CampaignBudget`, `CampaignBudgetAllocation`, `CampaignUtmConfig`, `CampaignMetricSnapshot`, `CampaignStatusHistory`, `CampaignTask`, `CampaignComment`, `CampaignActivity`.
- **Public API:** `service.create_campaign()`, `service.submit_campaign_for_approval()`, `service.handle_campaign_approval_transition()`, `service.update_campaign_budget()`, `tasks.run_campaigns_lifecycle_sweep_task()`.
- **Extraction Feasibility:** Medium (integrates across `approvals`, `publishing`, `inbox`, `integrations`, `ai_engine`, and `billing`).

### Modules 10–14: Business, Approvals, Platform Control Plane & Utility Services
- **Module 10 (`app/modules/business/`):** Multi-business profiles, brand kits, S3 logos, 7-day operating/special hours, product catalogs, industry/category taxonomy, and verification (`52` OpenAPI operations).
- **Module 11 (`app/modules/approvals/`):** Multi-stage sequential/parallel/conditional approval engine, workflow builder, non-chaining delegations, `@mention` comments, content diff/restore, SLA reminders, and fail-closed `gatekeeper.py` (`33` OpenAPI operations, `10` ORM models).
- **Module 12 (`app/modules/platform_ops/`):** DEV/QA/PROD release governance, Change Impact Analysis (`analyzer.py`), pre-deploy backup verification, deployment rollbacks, monitoring alerts, feature flags, audit logs, and tenant support tickets (`31` OpenAPI operations, `11` ORM models).
- **Module 13 (`app/modules/notifications/`):** Windows native DEV SMTP & web inbox capture helper (`dev_mail_server.py`) complementing Docker Mailpit and `app/common/email.py`.
- **Module 14 (`app/modules/health/` & `app/modules/sample_jobs/`):** Liveness/readiness probes across Postgres, Redis, Silo S3, and Celery worker ping plus validation worker jobs (`10` combined OpenAPI operations).

> For full endpoint counts, Celery Beat schedules, Docker Compose services, Next.js Admin/Customer portal panels, Expo Mobile tabs, `@socion/ui` shared components/hooks, and seeded DEV accounts, see [SERVICES_AND_APPS_CATALOG.md](../architecture/SERVICES_AND_APPS_CATALOG.md).


## Marketing Automation (Prompt 33)

Implementation is undergoing final DEV verification after the critical audit gate.
The `automation` module owns versioned workflow graphs, runs, steps and command
receipts. Common transactional business facts connect existing producers without
cross-module queries. Published versions are immutable and execution rechecks the
activating actor's current business and action permissions.

Customer and native interfaces provide workflow authoring and execution monitoring;
platform administrators receive aggregate monitoring. Supported nodes are triggers,
conditions, actions, delays, human approvals, completion and failure. Six actions
reuse public campaign, contact, notification, AI and publishing services. The
existing approval engine owns reviewer decisions. Unsupported external and consent
capabilities remain unavailable. See [the acceptance plan](MARKETING_AUTOMATION.md)
and [ADR 0028](../adr/0028-durable-marketing-workflows.md).
