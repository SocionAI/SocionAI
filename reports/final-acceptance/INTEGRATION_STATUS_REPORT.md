# INTEGRATION STATUS REPORT

All external integrations implement `IntegrationProviderAdapterPort` (`apps/backend/app/modules/integrations/ports/base.py`), `TokenVaultService` (AES-256-GCM), `WebhookRoutingIndex` + `WebhookEvent` deduplication, `ProviderRateLimitState`, and `IntegrationAuditLog`.

**Important:** In `development`, `testing`, and `sandbox` modes (`ENABLE_SANDBOX_MODE=true`), `get_integration_adapter()` routes to deterministic sandbox simulation without calling external vendor APIs. **No live vendor credentials were connected or verified in this audit.**

---

## 1. Social, Local, Messaging, Ads & SEO Providers (11 Catalogue Providers)

| # | Provider | Adapter Class | Auth & Scopes | Webhook / Sync | Rate-Limit & Retry | Verification Status |
|---|---|---|---|---|---|---|
| 1 | **Google Business Profile** | `GoogleBusinessProfileAdapter` | OAuth 2.0 + PKCE (`business.manage`) | Pub/Sub push + bidirectional location sync | 300 QPM tracked; Celery retry | **Implemented; Sandbox Verified; Live Unconnected** |
| 2 | **Meta — Facebook** | `MetaChannelAdapter` | OAuth 2.0 + PKCE (`pages_manage_posts`, `pages_read_engagement`) | `X-Hub-Signature-256` webhook + 5-min replay | 200 RPH tracked; exponential backoff | **Implemented; Sandbox Verified; Live Unconnected** |
| 3 | **Meta — Instagram** | `MetaChannelAdapter` | OAuth 2.0 + PKCE (`instagram_basic`, `instagram_content_publish`) | `X-Hub-Signature-256` webhook + container polling | 50 posts/24h cap enforced | **Implemented; Sandbox Verified; Live Unconnected** |
| 4 | **LinkedIn** | `LinkedInAdapter` | OAuth 2.0 + PKCE (`w_organization_social`, `r_organization_social`) | LinkedIn webhook + sync worker | 1,000 RPD tracked | **Implemented; Sandbox Verified; Live Unconnected** |
| 5 | **X (Twitter)** | `XAdapter` | OAuth 2.0 + PKCE + Tenant BYOK (`tweet.read`, `tweet.write`, `users.read`) | `crc_token` + `X-Twitter-Webhooks-Signature` HMAC | 1800s default poll cadence (Starter); `parse_x_rate_limit_headers` | **Implemented; Sandbox Verified; Live Unconnected** |
| 6 | **YouTube** | `YouTubeAdapter` | OAuth 2.0 + PKCE (`youtube.upload`, `yt-analytics.readonly`) | WebSub (PubSubHubbub) + resumable upload | Daily quota unit tracking | **Implemented; Sandbox Verified; Live Unconnected** |
| 7 | **Pinterest** | `PinterestAdapter` | OAuth 2.0 + PKCE + rotating refresh token (`pins:write`, `boards:read`) | Sync worker | Rate-limit state tracked | **Implemented; Sandbox Verified; Live Unconnected** |
| 8 | **WhatsApp Business** | `WhatsAppBusinessAdapter` | OAuth 2.0 (`whatsapp_business_management`, `whatsapp_business_messaging`) | `X-Hub-Signature-256` webhook + template/wallet gate | Prepaid wallet + rate-limit state | **Implemented; Sandbox Verified; Live Unconnected** |
| 9 | **Google Ads** | `GoogleAdsAdapter` | OAuth 2.0 + Developer Token (`adwords`) | Sync worker | Rate-limit state tracked | **Implemented; Sandbox Verified; Live Unconnected** |
| 10 | **Google Analytics 4** | `GoogleAnalyticsAdapter` | OAuth 2.0 (`analytics.readonly`) | Sync worker | Data API quota tracked | **Implemented; Sandbox Verified; Live Unconnected** |
| 11 | **Google Search Console** | `GoogleSearchConsoleAdapter` | OAuth 2.0 (`webmasters.readonly`) | Sync worker | Rate-limit state tracked | **Implemented; Sandbox Verified; Live Unconnected** |

---

## 2. AI Providers (`apps/backend/app/modules/ai_engine/`)

| Provider | Role | Sandbox Behavior | Verification Status |
|---|---|---|---|
| **Google Gemini** | Primary text/multimodal | `SandboxDeterministicAiAdapter` | **Implemented; Sandbox Verified; Live Key Unverified** |
| **OpenAI (GPT-4o / Image)** | Fallback text / image | `SandboxDeterministicAiAdapter` | **Implemented; Sandbox Verified; Live Key Unverified** |
| **Anthropic (Claude)** | Fallback text | `SandboxDeterministicAiAdapter` | **Implemented; Sandbox Verified; Live Key Unverified** |
| **Stability AI** | Image generation | `SandboxDeterministicAiAdapter` | **Implemented; Sandbox Verified; Live Key Unverified** |
| **Replicate** | Media / Video | Refuses fake video renders honestly | **Implemented; Sandbox Verified; Live Key Unverified** |

---

## 3. Payment & Email Gateways

| Gateway | Status | Notes |
|---|---|---|
| **Stripe / Razorpay** | **BLOCKED (Live = HTTP 503)** | `billing/gateways/factory.py` runs `SandboxMockPaymentGatewayAdapter` in DEV/sandbox and fails closed (`503 BILLING_PROVIDER_UNAVAILABLE`) in non-sandbox environments until live SDK execution is implemented. |
| **Email (Mailpit / SMTP)** | **DEV Verified / Prod Unconfigured** | `local_capture` verified against Mailpit (`:1025` / `:8025`); production SMTP relay requires live credentials. |
