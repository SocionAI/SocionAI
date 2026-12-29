# API Architecture & Contract Standards

Prompt 33 billing correction: non-sandbox subscription checkout and payment
webhook processing return `503 BILLING_PROVIDER_UNAVAILABLE` while live provider
execution is absent. DEV/testing/sandbox provider selections always use the mock
gateway. No successful external payment or refund is synthesized through the API.

Prompt 33 correction: `/api/v1/platform/deployments` and `/rollbacks` record
pending requests. QUEUED and DISPATCHED do not prove execution. No environment,
promotion, release or backup is marked complete without verified execution.
See [ADR-0014](../adr/0014-audit-evidence-and-release-execution-truth.md).

**Document ID:** `ARCH-API-001`  
**Classification:** Backend RESTful Interface & Communication Specification  
**Framework:** FastAPI + OpenAPI 3.1 + Pydantic v2  

---

## 1. REST API Design Principles

1. **Strict Versioning:** All public endpoints reside under `/api/v1/`. Breaking changes mandate a major version increment (`/api/v2/`).
2. **Resource-Oriented URI Design:** Clean, noun-based RESTful resources:
   - `GET /api/v1/publishing/posts`
   - `POST /api/v1/publishing/posts`
   - `GET /api/v1/publishing/posts/{id}`
   - `PATCH /api/v1/publishing/posts/{id}`
   - `DELETE /api/v1/publishing/posts/{id}`
3. **Stateless Authentication:** Bearer JWT tokens in the `Authorization` header.
4. **Idempotency Support:** High-impact mutation endpoints (`POST /api/v1/publishing/posts`) require an `Idempotency-Key: <UUID>` header to prevent duplicate execution during network retries.

---

## 2. Standardized Response Envelope

All API endpoints return JSON payloads conforming to a standardized response contract:

### 2.1 Success Response Envelope
```json
{
  "success": true,
  "data": {
    "id": "e2f7b8a1-3c4d-4e5f-a6b7-8c9d0e1f2a3b",
    "status": "SCHEDULED",
    "scheduled_at": "2026-12-01T14:00:00Z"
  },
  "meta": {
    "request_id": "req_01HP8X2ABC...",
    "timestamp": "2026-11-24T21:40:00Z"
  }
}
```

### 2.2 Error Response Envelope (RFC 7807 Aligned)
```json
{
  "success": false,
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Monthly AI token budget has been exhausted for this tenant.",
    "details": [
      {
        "field": "prompt",
        "issue": "Tenant token cap reached (Limit: 500,000, Consumed: 500,210)"
      }
    ]
  },
  "meta": {
    "request_id": "req_01HP8X2DEF...",
    "timestamp": "2026-11-24T21:40:05Z"
  }
}
```

---

## 3. Core API Endpoint Catalog

```mermaid
flowchart TD
    subgraph API_V1["/api/v1/ Endpoints"]
        AUTH["/auth/*<br/>login, refresh, logout, me"]
        TEN["/tenancy/*<br/>tenants, organizations, businesses, locations"]
        CHAN["/channels/*<br/>providers, authorize, callback, accounts"]
        PUB["/publishing/*<br/>posts, media, calendar, approvals"]
        REP["/reputation/*<br/>reviews, replies, sentiment, sync"]
        AI["/ai/*<br/>generate-copy, generate-image, prompts, usage"]
        ANLY["/analytics/*<br/>overview, channels, attribution"]
        BILL["/billing/*<br/>subscription, plans, invoices, portal"]
    end
```

---

## 4. Rate Limiting & Abuse Prevention

- Rate limits are enforced at the API Gateway using a **Redis Token Bucket** algorithm.
- **Standard User Tiers:** 120 requests / minute.
- **Public Auth Endpoints (`/auth/login`):** 5 requests / minute per IP (brute-force defense).
- Exceeded limits return HTTP status code `429 Too Many Requests` with a `Retry-After: <seconds>` header.

---

## 5. LinkedIn Integration Endpoint Surface (`/api/v1/integrations/linkedin/*`)

Mounted inside the modular monolith API router (`apps/backend/app/modules/integrations/linkedin/router.py`), enforcing Prompt 14/16 RBAC, Prompt 17 OAuth/Vault/Webhook reuse, and Prompt 11 `StandardResponseEnvelope`:

- `GET /status`, `GET /capabilities`
- `POST /oauth/authorize`, `POST /oauth/callback`
- `POST /discover`, `GET /members`, `GET /organizations`
- `GET /mappings`, `POST /mappings`, `DELETE /mappings/{mapping_id}`
- `POST /media/presign-upload`, `GET /posts`, `POST /posts`, `PATCH /posts/{post_id}`, `POST /posts/{post_id}/schedule`, `POST /posts/{post_id}/publish`, `DELETE /posts/{post_id}`
- `POST /comments/sync`, `GET /comments`, `POST /comments/{comment_id}/reply`, `DELETE /comments/{comment_id}`
- `POST /analytics/sync`, `GET /analytics/snapshots`, `POST /sync`, `GET /sync-logs`
- `GET /webhooks` (LinkedIn `challengeCode` HMAC JSON handshake) & `POST /webhooks` (`X-LI-Signature` verified ingestion)

---

## 6. X (Twitter) API v2 Integration Endpoint Surface (`/api/v1/integrations/x/*`)

Mounted inside the modular monolith API router (`apps/backend/app/modules/integrations/x/router.py`), enforcing Prompt 14/16 RBAC, Prompt 17 OAuth 2.0 PKCE + AES-GCM BYOK Vault reuse, and Prompt 11 `StandardResponseEnvelope`:

- `GET /status`, `GET /capabilities`
- `POST /oauth/authorize`, `POST /oauth/callback`, `PUT /connections/{connection_id}/byok`
- `POST /accounts/discover`, `GET /accounts`, `PATCH /accounts/{x_account_db_id}/sync-policy`
- `GET /mappings`, `POST /mappings`, `DELETE /mappings/{mapping_id}`
- `POST /media/presign-upload`, `POST /media/register`
- `GET /posts`, `POST /posts`, `PATCH /posts/{post_id}`, `POST /posts/{post_id}/schedule`, `POST /posts/{post_id}/publish`, `POST /posts/{post_id}/retry`, `DELETE /posts/{post_id}`
- `POST /mentions/sync`, `GET /mentions`, `GET /conversations/{conversation_id}`, `POST /mentions/{mention_id}/reply`
- `POST`/`DELETE /tweets/{tweet_id}/like`, `POST`/`DELETE /tweets/{tweet_id}/repost`
- `POST /search/recent`, `POST /search/monitors`, `GET /search/monitors`, `POST /search/monitors/{monitor_id}/run`, `DELETE /search/monitors/{monitor_id}`
- `POST /analytics/sync`, `GET /analytics`, `GET /sync-logs`
- `GET /webhooks` (`crc_token` Base64 HMAC-SHA256 `response_token`) & `POST /webhooks` (`X-Twitter-Webhooks-Signature` verified ingestion)

### Unified Cross-Platform & YouTube Endpoints (`/api/v1/integrations`)

- `GET /calendar` — Aggregated multi-channel publishing timeline (`PinterestPin`, `YouTubeVideo`, `XPost`, `LinkedInPost`, `MetaSocialPost`, `GoogleBusinessPost`).
- `POST /youtube/oauth/authorize` & `/youtube/oauth/callback` — Google OAuth 2.0 + PKCE + `select_account` + separated Google OIDC identity.
- `POST /youtube/media/presign` & `/media/{id}/complete` — S3 pre-signed media ingestion (256 KB aligned).
- `POST/GET/PATCH/DELETE /youtube/videos` (+ `/submit-approval`, `/approve`, `/schedule`, `/publish-now`, `/retry`, `/cancel`, `/refresh-status`, `/thumbnail`, `/captions`) — Resumable upload, 9-state lifecycle, `confirm=true` delete guard.
- `POST/GET /youtube/comments*`, `/youtube/playlists*`, `/youtube/analytics*`, `/youtube/sync*`, and `/youtube/unsupported/*` (`422 UNSUPPORTED_PROVIDER_OPERATION`).

## 7. Pinterest API v5 Integration Endpoint Surface (`/api/v1/integrations/pinterest/*`)

Mounted inside the modular monolith API router (`apps/backend/app/modules/integrations/pinterest/router.py`), enforcing Prompt 14/16 RBAC, Prompt 17 OAuth 2.0 PKCE + continuous rotating refresh token vault, and Prompt 11 `StandardResponseEnvelope`:

- `GET /status`, `GET /capabilities`
- `POST /oauth/authorize` (comma-separated scopes + PKCE), `POST /oauth/callback`
- `POST /discover`, `GET /accounts`, `GET /accounts/{account_db_id}`, `GET /accounts/{account_db_id}/health`, `POST /accounts/{account_db_id}/disconnect`, `DELETE /accounts/{account_db_id}`
- `POST/GET/DELETE /mappings*`
- `POST /boards/sync`, `GET/POST/PATCH /boards*`, `GET /boards/{board_db_id}/pins`
- `GET /media`, `POST /media/presign`, `POST /media/{media_upload_id}/complete`, `GET /media/{media_upload_id}` (3-step `/v5/media` + S3 without Bearer token; `s3_key` redacted)
- `POST/GET/PATCH/DELETE /pins*` (+ `/submit`, `/approve`, `/schedule`, `/publish-now`, `/retry`, `/cancel`, `confirm=true` delete guard)
- `POST /analytics` (Account, Pin & Derived Board Rollup scopes; Business account + 90-day validation), `GET /analytics`
- `POST /sync`, `GET /sync/logs`, and `POST /unsupported/{operation}` (`422 UNSUPPORTED_PROVIDER_OPERATION` for comments, messaging, organic webhooks, native scheduling, native board analytics)

## 8. WhatsApp Business Platform Cloud API Surface (`/api/v1/integrations/whatsapp/*`)

Mounted under `apps/backend/app/modules/integrations/whatsapp/router.py`, reusing Prompt 17 OAuth/Vault/Webhook infrastructure and strictly separated from Facebook/Instagram Page flows:

- `GET /status`, `GET /capabilities`
- `POST /oauth/authorize`, `POST /oauth/callback`, `POST /embedded-signup/complete` (Embedded Signup & System User onboarding + `/{waba_id}/subscribed_apps` + ephemeral 6-digit PIN `/{phone_number_id}/register`)
- `POST /wabas/discover`, `GET /wabas`, `GET /phone-numbers`, `POST /phone-numbers/{phone_db_id}/register`, `PATCH /phone-numbers/{phone_db_id}/profile`, `POST/GET /mappings`
- `POST /templates/sync`, `GET/POST /templates`, `DELETE /templates/{template_id}` (`confirm=true` guard)
- `POST/GET /contacts`, `GET /conversations`, `PATCH /conversations/{conversation_id}`, `GET /conversations/{conversation_id}/messages` (24h CSW & 72h CTWA Free Entry Point state, STOP opt-out automation)
- `POST /media/presign`, `POST /media/{media_asset_id}/complete` (S3 staging + Cloud API `/media` upload with MIME/byte caps and redacted `s3_key`)
- `POST /messages/send` (`Idempotency-Key`, pre-flight 24h CSW vs APPROVED template guard `131047`, interactive Reply Buttons `<=3` / Lists `<=10 rows`, two-phase wallet reserve/settle)
- `POST/GET /campaigns`, `POST /campaigns/{campaign_id}/dispatch`, `GET /campaigns/{campaign_id}/recipients` (explicit `OPTED_IN` check + `131049` frequency cap tracking)
- `GET /wallet`, `POST /wallet/top-up`, `POST /analytics/pricing/query` (`pricing_analytics`)
- `GET /notifications`, `POST /notifications/{notification_id}/read`, `GET /sync-logs`
- `GET /webhooks` (`hub.challenge`), `POST /webhooks` (`X-Hub-Signature-256`), and `POST /unsupported-actions` (`422 UNSUPPORTED_PROVIDER_OPERATION`)

## 9. Google Ads API v26 Integration Endpoint Surface (`/api/v1/integrations/google-ads/*`)

Mounted under `apps/backend/app/modules/integrations/google_ads/router.py`, reusing Prompt 17 OAuth 2.0 PKCE + AES-256-GCM TokenVault and enforcing Prompt 14/16 RBAC, Prompt 15 entitlements, and spend-affecting confirmations:

- `GET /status`, `GET /capabilities` (exposes Cloud Project access tier, configured-vs-actual spend disclaimer, optional redacted developer-token config status, no secrets)
- `POST /oauth/authorize`, `POST /oauth/callback` (`adwords` scope + PKCE `access_type=offline`)
- `POST /discover`, `GET /accounts`, `GET /accounts/{account_db_id}`, `GET /accounts/{account_db_id}/hierarchy`, `GET /accounts/{account_db_id}/health`, `POST /accounts/{account_db_id}/disconnect`
- `POST/GET/DELETE /mappings*` (Customer account <-> Business/Branch mapping + optional budget cap)
- `GET/POST/PATCH /budgets*` (exact micros `CampaignBudget` management with explicit `confirm_spend_action=True` on increases)
- `GET/POST/PATCH /campaigns*`, `POST /campaigns/{campaign_db_id}/approve`, `POST /campaigns/{campaign_db_id}/activate`, `POST /campaigns/{campaign_db_id}/pause` (channel compatibility, EU political self-declaration, default `PAUSED`, `google_ads:budgets_approve` + explicit confirmation on activation)
- `GET/POST/PATCH /ad-groups*`, `GET/POST/PATCH /ads*` (RSA/RDA/Video validation, `PENDING_REVIEW` policy tracking, SSRF URL verification)
- `GET/POST/PATCH/DELETE /keywords*` (Search keywords `EXACT`/`PHRASE`/`BROAD`, negatives, geo/language/device/audience campaign targeting validation)
- `POST /conversions/sync`, `GET /conversions` (read-only GAQL `conversion_action` discovery)
- `POST /reports/query`, `GET /reports`, `GET /reports/summary` (Account/Campaign/AdGroup/Ad/Keyword GAQL reporting + period comparison, single-currency integrity + SocionAI cross-channel linkage)
- `POST /sync`, `GET /sync/checkpoints`, and `POST /unsupported/{operation}` (`422 UNSUPPORTED_PROVIDER_OPERATION`)

## 10. Google Analytics 4 (GA4) Endpoint Surface (`/api/v1/integrations/google-analytics/*`)

Mounted under `apps/backend/app/modules/integrations/google_analytics/router.py`, reusing Prompt 17 OAuth 2.0 PKCE + AES-256-GCM TokenVault and enforcing Prompt 14/16 RBAC & Prompt 15 entitlements (`ga4.*`):

- `GET /status`, `GET /capabilities` (Data & Admin API `v1beta` policy, freshness notice, quota caps, supported/unsupported capabilities)
- `POST /oauth/authorize`, `POST /oauth/callback` (`analytics.readonly` scope + PKCE), `POST /discover`, `GET /accounts`, `GET /properties`, `GET /properties/{property_db_id}`, `POST /properties/{property_db_id}/disconnect`
- `POST/GET /mappings` (Business, Branch, Website URL SSRF-checked & App mappings)
- `GET /properties/{property_db_id}/streams`, `GET /properties/{property_db_id}/admin-metadata`, `POST /properties/{property_db_id}/admin-mutate` (`422`/`403` confirmation & write-scope gate)
- `POST /reports/standard`, `POST /reports/acquisition`, `POST /reports/engagement`, `POST /reports/conversions`, `POST /reports/ecommerce`, `POST /reports/realtime` (isolated trailing-30m live API)
- `POST /reports/custom/validate`, `POST /reports/custom/execute`, `POST/GET /reports/definitions` (compatibility verification, Universal Analytics deprecation blocks & saved schedules)
- `GET /reports/google-ads-attribution`, `GET /cross-platform-summary` (source-preserving attribution comparison & 10-provider SocionAI normalized series)
- `POST /properties/{property_db_id}/sync`, `GET /freshness`, `GET /records`, `GET /exports/csv` (CSV formula neutralization)

## 8. AI Content Generation & Creative Studio Endpoints (`/api/v1/ai/*`)

- `GET /api/v1/ai/providers`, `PUT /api/v1/ai/providers/{provider_key}` (`ai:providers_manage` OWNER/ADMIN), `POST /api/v1/ai/providers/{provider_key}/test`, `GET /api/v1/ai/admin/overview` (`platform_admin`)
- `GET/POST/PATCH/DELETE /api/v1/ai/brand-voices`, `GET /api/v1/ai/businesses/{business_id}/brand-context`
- `GET/POST/PATCH/DELETE /api/v1/ai/prompts`, `GET /api/v1/ai/prompts/{prompt_id}/versions`, `POST /api/v1/ai/prompts/{prompt_id}/rollback`, `POST /api/v1/ai/prompts/{prompt_id}/test`
- `POST /api/v1/ai/generate/copy` (`Idempotency-Key`, sync & async Celery `ai_gen`), `GET /api/v1/ai/jobs`, `GET /api/v1/ai/jobs/{job_id}`
- `GET/PATCH/DELETE /api/v1/ai/contents`, `POST /api/v1/ai/contents/{content_id}/refine`, `GET /api/v1/ai/contents/{content_id}/versions`, `POST /api/v1/ai/contents/{content_id}/restore`, `POST /api/v1/ai/contents/{content_id}/duplicate`, `GET/POST/PATCH/DELETE /api/v1/ai/folders`
- `POST /api/v1/ai/generate/image-prompt`, `POST /api/v1/ai/generate/image` (S3 + C2PA metadata), `POST /api/v1/ai/generate/video` (capability-gated `422`), `GET/DELETE /api/v1/ai/media`, `POST /api/v1/ai/media/{media_id}/save-to-brand-assets`
- `GET /api/v1/ai/usage`, `GET /api/v1/ai/audit-logs`

## 9. Content Calendar & Omnichannel Publishing Scheduler Endpoints (`/api/v1/publishing/*`)

- `GET /api/v1/publishing/destinations` (discovers publishable connected channels across GBP, Facebook, Instagram, LinkedIn, X, YouTube, Pinterest, and WhatsApp Business with eligibility flags)
- `POST /api/v1/publishing/media/presign`, `POST /api/v1/publishing/media/{media_asset_id}/complete`, `POST /api/v1/publishing/media/import-ai`, `GET /api/v1/publishing/media` (S3 staging + AI Creative Studio asset import + `publishing.media.mb` settlement)
- `POST /api/v1/publishing/validate` (pre-flight channel capability, URL SSRF, weighted copy length, Pinterest board, and WhatsApp `APPROVED` template + `OPTED_IN` contact checks)
- `GET /api/v1/publishing/calendar` (Month / Week / Day / Agenda views with IANA timezone localization, multi-axis filters, and deduplicated merge with legacy channel items)
- `POST /api/v1/publishing/schedules` (`Idempotency-Key` safe creation across Draft, Scheduled, or Immediate fan-out execution), `GET/PATCH /api/v1/publishing/schedules/{schedule_id}`, `POST /api/v1/publishing/schedules/{schedule_id}/{reschedule|duplicate|cancel|pause|resume}`
- `POST /api/v1/publishing/targets/{target_id}/{retry|cancel|pause|resume}`, `GET /api/v1/publishing/queue`
- `GET /api/v1/publishing/history`, `GET /api/v1/publishing/audit-logs`, `GET /api/v1/publishing/notifications`, `POST /api/v1/publishing/notifications/{notification_id|read-all}`

## 10. Unified Social Inbox & Customer Engagement Endpoints (`/api/v1/inbox/*`)

- `GET /api/v1/inbox/capabilities` (verified per-platform interaction matrix, Meta App Review scope flags, 24h messaging window rules, and unsupported operation disclosures)
- `POST /api/v1/inbox/sync` (reconciles connected channel interactions into normalized `inbox_conversations` & `inbox_items`; refuses `pinterest` with `422`)
- `GET /api/v1/inbox/conversations`, `GET /api/v1/inbox/conversations/{id}?mark_read=true` (unified multi-channel queue search/filters, timeline, internal notes, assignments, and AI drafts)
- `POST /api/v1/inbox/conversations/{id}/reply` (`Idempotency-Key` safe human reply dispatch through verified channel connectors or Prompt 29 `INBOX_REPLY` approval queue), `POST /api/v1/inbox/conversations/{id}/items/{item_id}/moderate` (capability-checked hide/delete/like/repost; rejects customer GBP review deletion with `422`)
- `POST /api/v1/inbox/conversations/{id}/assign`, `PATCH /api/v1/inbox/conversations/{id}`, `POST/PATCH /api/v1/inbox/conversations/{id}/notes` (strictly private internal team collaboration + `@mention` notifications)
- `POST /api/v1/inbox/conversations/{id}/ai-assist` (draft-only AI reply suggestions, summaries, translations, tone adjustment, and lead/sentiment analysis; zero auto-send)
- `GET/POST /api/v1/inbox/labels`, `POST/DELETE /api/v1/inbox/conversations/{id}/labels/{label_id}`, `GET/PATCH/POST /api/v1/inbox/contacts*` (conservative verified identity linking), `GET/POST /api/v1/inbox/saved-views`, `GET/POST /api/v1/inbox/saved-replies`
- `GET/POST /api/v1/inbox/sla-policies`, `POST /api/v1/inbox/sla/scan` (business-hours SLA checks), `GET /api/v1/inbox/reputation/analytics`, `GET /api/v1/inbox/audit-logs`, `GET /api/v1/inbox/audit-logs/export` (CSV export)

## 11. Platform Control Center, Release Governance & Integrations Hub Endpoints

- `GET /api/v1/platform/environment` (public non-secret active tier, version, commit SHA & enabled feature flags for Admin, Customer Web & Mobile banners)
- `GET /api/v1/platform/dashboard/customer`, `GET /api/v1/platform/dashboard/agency` (Customer operational growth & Agency multi-client portfolio metrics using modular public summaries)
- `GET /api/v1/integrations/overview`, `GET /api/v1/integrations/admin/overview` (centralized tenant Social Connections Hub & Platform Admin integration fleet overview)
- `GET /api/v1/platform/admin/overview`, `GET /api/v1/platform/admin/users`, `PATCH /api/v1/platform/admin/users/{user_id}/platform-role`
- `GET /api/v1/platform/environments`, `PATCH /api/v1/platform/environments/{env_key}` (DEV / QA / PROD metadata & deployment locks)
- `POST /api/v1/platform/releases/analyze-impact`, `GET/POST /api/v1/platform/releases` (automated Change Impact Analysis & manifest registration)
- `GET/POST /api/v1/platform/promotions`, `POST /api/v1/platform/promotions/{request_id}/decision` (approval-controlled `DEV -> QA -> PROD` transitions with QA test gate & PROD dual-approval checks)
- `GET/POST /api/v1/platform/deployments`, `POST /api/v1/platform/rollbacks`, `GET/POST /api/v1/platform/backups` (approval-gated deploy dispatch, verified pre-deploy backup enforcement, and `ROLLBACK-PROD`-guarded rollback)
- `GET /api/v1/platform/tests`, `POST /api/v1/platform/tests/runs`, `GET /api/v1/platform/monitoring`, `POST /api/v1/platform/monitoring/alerts*`, `GET/PUT /api/v1/platform/feature-flags`, `GET /api/v1/platform/audit-logs`
- `GET/POST /api/v1/support/tickets`, `GET /api/v1/platform/admin/support-tickets`, `PATCH /api/v1/platform/admin/support-tickets/{organization_id}/{ticket_id}` (RLS-isolated tenant support diagnostics)
- `PUT /api/v1/ai/admin/providers/{provider_key}`, `PUT /api/v1/ai/admin/models/{model_id}`, `POST /api/v1/ai/admin/providers/{provider_key}/test` (Admin AI provider vault management with zero raw key exposure)

## 12. Email OTP Verification & Campaign Management Endpoints (Prompt 32)

- **Identity OTP & Delivery Audit (`/api/v1/auth/*`):** `POST /api/v1/auth/verify-email/send`, `POST /api/v1/auth/verify-email/confirm`, `POST /api/v1/auth/password-reset/request`, `POST /api/v1/auth/password-reset/confirm`, `GET /api/v1/auth/email-logs`.
- **Campaign Orchestration (`/api/v1/campaigns/*`):** `GET /objectives`, `GET /dashboard`, `GET /campaigns` (reusing `ListQueryParams` `page_size` `10`/`20`/`50`/`100`, allowlist sorting & filters), `POST /campaigns` (`Idempotency-Key`), `GET/PATCH/DELETE /{campaign_id}`, `POST /{campaign_id}/clone`, `POST /{campaign_id}/transition`, `POST /{campaign_id}/submit-approval`, `POST/DELETE /{campaign_id}/channels*`, `POST/DELETE /{campaign_id}/assets*`, `GET/POST /audiences`, `POST /{campaign_id}/audiences/attach`, `PUT /{campaign_id}/budget`, `POST /{campaign_id}/utms`, `GET /calendar`, `POST /{campaign_id}/metrics/sync`, `GET /{campaign_id}/analytics`, `GET /analytics/summary`, `GET /analytics/export` (`csv|json`), `POST/PATCH /{campaign_id}/tasks*`, `POST /{campaign_id}/comments`.


## Protected browser OAuth completion

POST /api/v1/integrations/oauth/callback/{provider_id} accepts the strict
OAuthCallbackRequestDTO JSON body (state, optional code/error/error_description
and redirect_uri) with protected-cookie authentication, an organization context
and an idempotency key. The existing GET remains compatible. State is consumed
under a row lock; the browser uses the customer /integrations/callback page.
See [ADR-0017](../adr/0017-authenticated-browser-oauth-returns.md).


### Organization bootstrap transaction boundaries

Registration creates the user, organization, membership and initial audit record
in one transaction. Organization creation binds its server-generated identifier
before tenant-scoped writes. Invitation acceptance and lifecycle actions bind
only after token/recipient or owner/admin authorization checks. These internal
service corrections preserve existing API response contracts and RLS policies;
see [ADR-0018](../adr/0018-trusted-organization-tenant-context.md).

## HTTP access log privacy

Server access logs omit query strings, including legacy OAuth callback values,
before handler formatting. Method, encoded path, protocol and response status
remain available; request processing still receives the original query. Unknown
access-record formats are not emitted. This does not verify independently
configured reverse-proxy or managed ingress logs. See
[ADR-0022](../adr/0022-private-http-access-logging.md).


## Marketing Automation contract (Prompt 33, DEV verification in progress)

`/api/v1/automations` requires a verified identity and selected organization.
Tenant view/manage/execute permissions also enforce business-wide access; branch-only
assignments cannot broaden their scope. Agency operations require explicit delegated
permissions. `Idempotency-Key: <UUID>` is required for POST and PUT; successful
command receipts bind actor, body and operation and reject conflicting key reuse.

- GET `capabilities`, `dashboard`, `workflows`, `workflows/{id}`, `runs`, `runs/{id}`.
- POST `validate`, `workflows`, `workflows/{id}/lifecycle`, `workflows/{id}/runs`,
  `runs/{id}/control`; PUT `workflows/{id}` with expected revision.
- GET `admin/overview` requires `platform:monitoring_read`. It returns aggregate
  counts only, scans up to 500 organizations and explicitly identifies partial results.

Collection endpoints reuse common pagination/sorting and return `meta.pagination`.
Runs pin a published workflow version; step labels come from that version.
Mutation errors use the common friendly error envelope; internal exception messages,
lease tokens and credentials are excluded. See [the acceptance plan](../product/MARKETING_AUTOMATION.md).

## 13. Consolidated Analytics, BI & Reporting Endpoints (Prompt 34)

- **Consolidated Analytics (`/api/v1/analytics/*`):** `GET /catalog`, `GET/PATCH /settings`, `GET /dashboard` (preset/custom dates, IANA timezone, prior-period comparison, currency isolation, strict `MetricAvailabilityStatus`), `GET /platforms/{provider_key}` (all 10 platforms), `GET /campaigns` (`ListQueryParams`), `GET /content`, `POST /content/{post_id}/reuse-candidate` (bookmark only; zero auto-republish), `GET /agency-locations` (`AgencyClientRelationship` & `restricted_business_ids` bounds), `POST /sync`, `GET /sync-runs`, `GET /insights`, `POST /insights/generate` (FinOps-tracked, toggle-gated).
- **Custom Report Builder, Export & Schedules (`/api/v1/reports/*`):** `GET /templates` (`8` reusable templates), `POST /preview`, `GET/POST /reports`, `GET/PATCH/DELETE /reports/{report_id}`, `POST /reports/{report_id}/preview`, `POST /reports/{report_id}/export` (`PDF`/`XLSX`/`CSV`), `GET /executions`, `GET /executions/{execution_id}/download` (authenticated private download only), `GET/POST /schedules`, `PATCH /schedules/{schedule_id}`, `POST /schedules/{schedule_id}/execute` (`Idempotency-Key` + `EmailService` verified-recipient delivery).
- **Platform Admin BI (`/api/v1/platform/admin/bi`):** Guarded by `PlatformPermission.ANALYTICS_PLATFORM_VIEW`, returning fleet counts, subscription totals, connection health, sync activity, report export totals, AI token usage, and storage bytes without tenant content leakage.

## 13a. Enterprise CRM, Leads & Customer Lifecycle Endpoints (Prompt 35)

- **Workspace & Configuration (`/api/v1/crm/*`):** `GET/PATCH /settings`, `GET/POST /lifecycle-stages`, `GET/POST /tags`, `GET/POST /custom-fields`, `GET/POST /lead-sources`, `GET/POST /assignment-rules`, `GET/POST /scoring-rules`.
- **Companies & Contacts:** `GET/POST /companies`, `PATCH /companies/{company_id}`, `GET/POST /contacts`, `GET/PATCH /contacts/{contact_id}`, `POST /contacts/{contact_id}/archive`, `GET /contacts/duplicates`, `POST /contacts/{contact_id}/merge` (operator confirmation mandatory), `POST /contacts/{contact_id}/consent`, `POST /contacts/{contact_id}/lifecycle`, `GET /contacts/{contact_id}/timeline`, `POST /contacts/{contact_id}/ai-assist`.
- **Leads & Pipelines:** `GET/POST /leads`, `GET/PATCH /leads/{lead_id}`, `POST /leads/{lead_id}/score`, `POST /leads/{lead_id}/ai-score` (advisory `requires_human_review=true`, FinOps metered), `POST /leads/{lead_id}/convert`, `GET/POST /pipelines`, `GET/PATCH /opportunities/{opportunity_id}`, `GET/POST /opportunities`, `POST /opportunities/{opportunity_id}/move-stage`, `GET /opportunities/{opportunity_id}/history`, `GET /pipelines/summary`.
- **Activities, Segments, Comms & Unified Inbox:** `GET/POST /activities`, `PATCH /activities/{activity_id}`, `GET/POST /segments`, `POST /segments/{segment_id}/recalculate`, `GET /segments/{segment_id}/history`, `GET /communications`, `POST /communications/send` (consent, opt-out & WhatsApp template verified), `POST /ai-assist`, `GET /inbox/conversation/{conversation_id}`, `POST /inbox/link` (`confirmed_match=true` required for existing contacts).
- **Bulk Data, Analytics & Governance:** `POST /imports/preview`, `POST /imports/{import_job_id}/execute`, `GET /exports`, `POST /exports`, `GET /exports/{export_job_id}/download`, `GET /analytics` (mirrored at `/api/v1/analytics/crm`), `GET /audit-logs`, `GET /admin/overview` (guarded by `PlatformPermission.ANALYTICS_PLATFORM_VIEW`, aggregate non-PII counts only).

## 14. Enterprise SEO & SMO Endpoints (Prompt 36)

- **Workspace & Websites (`/api/v1/seo/*`):** `GET /dashboard`, `GET/POST /projects`, `GET/POST /websites`, `PATCH /websites/{website_id}`, `GET/POST /domains`, `POST /domains/{domain_id}/challenge`, `POST /domains/{domain_id}/verify`.
- **Audits & Schedules:** `GET/POST /audits` (sync SSRF-hardened crawl or Celery `run_async` queued job), `GET /audits/{audit_id}`, `GET/POST /schedules`, `PATCH /schedules/{schedule_id}`.
- **Keywords & Google Search Console:** `GET/POST /keyword-groups`, `GET/POST /keywords`, `PATCH /keywords/{keyword_id}`, `POST /keywords/sync`, `GET /gsc/performance`, `POST /gsc/inspect-url`.
- **Local SEO, Competitors & Backlinks:** `GET /local`, `GET/POST /competitors`, `POST /competitors/{competitor_id}/analyze`, `GET/POST /backlinks/providers`, `GET /backlinks`, `POST /backlinks/sync`.
- **SMO, AI Content & Recommendations:** `GET /smo`, `POST /smo/analyze`, `POST /ai/optimize`, `GET /recommendations`, `PATCH /recommendations/{recommendation_id}`, `GET/PATCH /settings`, `POST /reports/export` (Prompt 34 PDF/XLSX/CSV exporter).
- **Platform Admin SEO (`/api/v1/platform/admin/seo/overview`):** Guarded by `PlatformPermission.SEO_SETTINGS_MANAGE`.

## 15. Setup & Service Connections Hub Endpoints

- **Customer Workspace Setup Readiness (`/api/v1/integrations/setup-readiness`):** Returns consolidated tenant onboarding checklist covering Business Profiles/Branches, Subscription Plan, all 11 OAuth Providers, X BYOK (`PUT /api/v1/integrations/x/connections/{connection_id}/byok`), WhatsApp templates, CRM Calendar/Meta-Lead-Ads readiness, SEO Backlinks (`POST /api/v1/seo/backlinks/providers`), and AI Gateway availability.
- **Platform Admin Service & OAuth Vault (`/api/v1/integrations/admin/service-connections*`):** `GET /service-connections` (`PlatformPermission.INTEGRATIONS_ADMIN_READ`), `PUT /service-connections/{service_key}` (`PlatformPermission.CONFIG_MANAGE` encrypting secrets via AES-256-GCM), and `POST /service-connections/{service_key}/test` (`PlatformPermission.CONFIG_MANAGE`).
