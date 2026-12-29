# Verified Meta WhatsApp Business Platform (Cloud API) Capabilities, Scopes & Restrictions

> **Verification Basis:** Official Meta for Developers WhatsApp Business Platform documentation — Cloud API (`v25.0`), WhatsApp Business Management API, Embedded Signup, Per-Message Pricing Model (effective July 1, 2025), Webhooks, Interactive Messages, WhatsApp Flows, Business Portfolio Limits, and WhatsApp Business Messaging Policies.

---

## 1. Capability Verification Matrix

| Capability | Provider Identifier | API Endpoint / Mechanism | Supported | Rate Limit / Window | Verified Constraints & Policy Notes |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **Embedded Signup & OAuth Onboarding** | `whatsapp_business` | `FB.login` + `config_id` (`WA_EMBEDDED_SIGNUP`), `GET /v25.0/oauth/access_token`, System User / OAuth tokens | YES | Meta App Review + Business Verification | Supports Embedded Signup authorization code exchange returning `waba_id`, `phone_number_id`, and scoped tokens; also supports Meta System User / OAuth flows. Keeps WhatsApp assets and permissions strictly isolated from Facebook/Instagram Page flows. |
| **WABA Subscription & Phone Registration** | `whatsapp_business` | `POST /{waba_id}/subscribed_apps`, `POST /{phone_number_id}/register` | YES | **14-day window** from Embedded Signup | Phone number obtained via Embedded Signup MUST be registered with a 6-digit two-step PIN within **14 days** (`{"messaging_product": "whatsapp", "pin": "######"}`). PIN is transmitted ephemerally to Meta and NEVER stored in plaintext in SocionAI. |
| **Business Account & Phone Discovery** | `whatsapp_business` | `GET /me/businesses`, `GET /{biz_id}/owned_whatsapp_business_accounts`, `GET /{waba_id}/phone_numbers`, `GET /{phone_number_id}/whatsapp_business_profile` | YES | Graph API tier limits | Exposes WABA review/ownership status, Business Portfolio messaging tier (`250` / `2K` / `10K` / `100K` / `UNLIMITED`), phone quality rating (`GREEN`/`YELLOW`/`RED`), display name approval state, and throughput (`80 MPS` default, auto-upgrade `1,000 MPS`, `20 MPS` for Coexistence). |
| **Send Free-Form & Interactive Messages (Inside 24h Window)** | `whatsapp_business` | `POST /{phone_number_id}/messages` (`text`, `image`, `video`, `audio`, `document`, `sticker`, `location`, `contacts`, `interactive`) | YES | **80 MPS** default (**1,000 MPS** eligible; **20 MPS** Coexistence) | Strictly allowed **only while the 24-hour Customer Service Window is active** (`last_inbound_at + 24h`) or within an active **72-hour Free Entry Point** (`ctwa_clid`/CTA referral). Interactive Reply Buttons: max **3 buttons**, title <= **20 chars**; Interactive Lists: max **10 rows total** across max **10 sections**, button <= **20 chars**. |
| **Send Approved Template Messages (Inside or Outside 24h)** | `whatsapp_business` | `POST /{phone_number_id}/messages` (`type=template`) | YES | Shared **Business Portfolio** daily unique-recipient tier | Outside the 24h window, **only Meta `APPROVED` templates** (`MARKETING`, `UTILITY`, `AUTHENTICATION`) may be sent. Sending non-approved templates or free-form outside 24h fails (`131047`). Template dispatches enforce **131049** per-user marketing frequency suppression (no immediate auto-retry; unbilled). |
| **Message Template Lifecycle** | `whatsapp_business` | `GET`/`POST`/`DELETE /{waba_id}/message_templates` | YES | Business WABA quota | Supports `HEADER` (`TEXT`/`IMAGE`/`VIDEO`/`DOCUMENT`/`LOCATION`), `BODY` (`{{1}}` placeholders), `FOOTER`, `BUTTONS` (`QUICK_REPLY`, `URL`, `PHONE_NUMBER`, `COPY_CODE`/OTP, `FLOW`, `CAROUSEL`). Tracks async Meta approval statuses (`PENDING`, `APPROVED`, `REJECTED`, `PAUSED`, `DISABLED`). Template deletion requires human confirmation. |
| **Media Upload & Inbound Retrieval** | `whatsapp_business` | S3 Presigned staging -> `POST /{phone_number_id}/media`, `GET /{media_id}` | YES | Size & MIME enforced pre-flight | Official limits: Image (`.jpeg`/`.png`, <= **5 MB**), Video (`.mp4`/`.3gp`, <= **16 MB**), Audio (`aac`/`amr`/`mp3`/`m4a`/`ogg` OPUS, <= **16 MB**), Document (`pdf`/Office/`txt`, <= **100 MB**), Sticker (`webp`, <= **100 KB** static / **500 KB** animated). Inbound Meta download URLs validated for SSRF. |
| **Opt-In Consent & Campaign Broadcasts** | `whatsapp_business` | SocionAI Opt-In Registry + Scheduled Celery Campaign Worker -> `/{phone_number_id}/messages` | YES | Consent & Quality Pacing | Explicit opt-in consent (`OPTED_IN`) required before sending `MARKETING` templates or campaign broadcasts. Inbound keywords (`STOP`, `UNSUBSCRIBE`, `CANCEL`, `END`, `QUIT`) automatically transition contacts to `OPTED_OUT` and cancel pending campaign sends. |
| **Per-Message Pricing Analytics & Wallet Metering** | `whatsapp_business` | `GET /{waba_id}?fields=pricing_analytics.start(...).end(...).granularity(DAY)` | YES | Per-delivered-message (July 2025+) | Replaces legacy `conversation_analytics` (sunsetted Nov 1, 2026). SocionAI enforces two-phase quota + optional prepaid wallet **RESERVE** pre-send, **SETTLE** on dispatch/delivery webhook, and **RELEASE** on failure (`131049` is never billed). |
| **Real-Time Webhooks** | `whatsapp_business` | `GET`/`POST /api/v1/integrations/whatsapp/webhooks` & `/api/v1/integrations/webhooks/whatsapp_business` | YES | `X-Hub-Signature-256` + 5-min replay + Redis dedup | Handles `messages`, `statuses` (`sent`, `delivered`, `read`, `failed`), `message_template_status_update`, `phone_number_quality_update`, `account_update`, `account_alerts`, and `referral` (CTWA 72h FEP). |
| **Personal WhatsApp / Standard Mobile App Without Coexistence** | `whatsapp_business` | N/A | **NO** (`422`) | Policy Prohibited | Consumer personal WhatsApp accounts cannot connect directly via Cloud API. Standalone WhatsApp Business App numbers must migrate or use Meta Coexistence onboarding (`20 MPS` cap). |
| **Unsolicited Free-Form Messages Outside 24h Window** | `whatsapp_business` | N/A | **NO** (`422`) | Blocked (`131047`) | Free-form text, media, and interactive payloads outside an open 24h Customer Service Window are rejected pre-flight (`131047`). |
| **Personal WhatsApp Group Chat Creation/Broadcast** | `whatsapp_business` | N/A | **NO** (`422`) | Unsupported in Cloud API | Cloud API business numbers do not support consumer group management or unofficial group scraping/spamming. |
| **Client-Side Unauthenticated / Unencrypted Token Storage** | `whatsapp_business` | N/A | **NO** (`422`) | Security Law | Tokens/PINs are never returned in API DTOs or stored in client local storage; all tokens use server-side AES-256-GCM with unique 12-byte IVs. |

---

## 2. OAuth Scopes & Permissions Matrix

| Scope | Requirement | Role |
| :--- | :--- | :--- |
| `whatsapp_business_management` | Required | Discover WABAs, register phone numbers, manage webhook subscriptions, create/sync templates, update business profiles, fetch `pricing_analytics`. |
| `whatsapp_business_messaging` | Required | Send Cloud API messages (`text`, `template`, `interactive`, media), upload/fetch media (`/{media_id}`), mark messages read. |
| `business_management` | Optional (Recommended for Embedded Signup) | Enumerate Business Portfolios (`/{user_id}/businesses`), inspect system user/WABA ownership grants. |

> **Meta App Review & Business Verification Prerequisites:** Live production customer onboarding and higher messaging limits require completing **Meta Business Portfolio Verification**, **App Review Advanced Access** for `whatsapp_business_management` and `whatsapp_business_messaging`, and **Display Name Review** per phone number. All development/CI tests operate deterministically via SocionAI's sandbox adapter with zero external Meta API traffic.

---

## 3. Webhook Event & Error Code Reference

| Error Code | Meaning | SocionAI Handling |
| :--- | :--- | :--- |
| `131047` | Re-engagement error: outside 24h Customer Service Window | Pre-flight guard rejects non-template sends with HTTP `422 WHATSAPP_24H_WINDOW_CLOSED`; webhook failure releases wallet reservation and alerts inbox operator. |
| `131049` | Per-user marketing frequency limit exceeded across Meta ecosystem | Do **NOT** auto-retry; stamp `marketing_cooldown_until = now + 24h`, record campaign suppression, **never bill/settle** wallet debit. |
| `130429` | Cloud API throughput exceeded (`80 MPS` / `1,000 MPS` / `20 MPS` Coexistence) | Exponential backoff retry in Celery (`publishing` queue) + `ProviderRateLimitState` telemetry. |
| `131057` | Account in throughput auto-upgrade transition (~1 min) | Short jittered backoff retry (`<= 90s`), non-fatal. |
| `190` | Expired / invalidated OAuth or System User token | Transition `IntegrationConnection` to `REAUTHORIZATION_REQUIRED`, emit notification alert, block automated sends until reauthenticated. |

---

## 4. Official Meta WhatsApp Groups API — Research & Feature-Flag Gate

> **Feature Flag:** `WHATSAPP_OFFICIAL_GROUPS_API_ENABLED` (default: `false`).
> **Status:** Researched against official Meta WhatsApp Business Platform Cloud API Groups documentation (`developers.facebook.com`). Consumer group scraping/broadcasting remains **blocked** (`422`).

| Requirement / Limit | Official Meta Specification | SocionAI Handling |
| :--- | :--- | :--- |
| **Account Eligibility** | **Official Business Account (OBA)** badge required; active **Cloud API** phone number only. | Gated behind `WHATSAPP_OFFICIAL_GROUPS_API_ENABLED=false`; API returns `422` eligibility notice when disabled. |
| **Exclusions** | Not available for consumer/standard WhatsApp Business mobile app numbers or Multi-solution Conversations. | Surfaced in `/api/v1/integrations/whatsapp/groups/eligibility` and UI badge. |
| **Join Model** | **Invite-only** via invite links (cannot forcibly add users programmatically). | Enforces consent-first model; no automated phone scraping. |
| **Participant & Group Limits** | Max **8 participants** per group; max **10,000 groups** per business phone number. | Documented & capped in eligibility metadata. |
| **Required Webhook Fields** | `group_lifecycle_update`, `group_participants_update`, `group_settings_update`, `group_status_update` + `whatsapp_business_messaging`. | Checked before enabling flag in production environments. |
| **Unsupported Inside Groups** | Calling API, disappearing messages, view-once media, authentication templates, commerce messages, interactive messages. | Validated pre-flight when flag is enabled. |
