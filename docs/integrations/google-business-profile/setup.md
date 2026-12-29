# Google Business Profile — Google Cloud Setup & Approval Guide

---

## 1. Prerequisites for Production Activation

Before switching `ENABLE_SANDBOX_MODE=false` for live Google Business Profile connectivity:

1. **Google Cloud Project & Access Request:**
   - Create or select a Google Cloud Project.
   - Request **Google Business Profile API Basic Access** through Google's official application workflow.
   - **Important Quota Gate:** Unapproved projects receive a **0 queries per minute (0 QPM)** quota across GBP APIs until approval is granted (~300 QPM post-approval). SocionAI maps 0-QPM `RESOURCE_EXHAUSTED` responses directly to `QUOTA_EXCEEDED_0_QPM` (`HTTP 429`).
2. **Required Google Cloud APIs to Enable:**
   - My Business Account Management API (`mybusinessaccountmanagement.googleapis.com`)
   - My Business Business Information API (`mybusinessbusinessinformation.googleapis.com`)
   - My Business Notifications API (`mybusinessnotifications.googleapis.com`)
   - Business Profile Performance API (`businessprofileperformance.googleapis.com`)
   - Legacy Google My Business API (`mybusiness.googleapis.com`) where still active for v4 Reviews, Local Posts, and Media.
   - *Do not enable My Business Q&A API (`mybusinessqanda.googleapis.com`) — discontinued November 3, 2025.*
3. **Google Workspace Organizations:**
   - Customer Workspace administrators must have **Google Business Profile** enabled for their organizational unit inside Google Workspace Admin Console; otherwise Google returns `403 PERMISSION_DENIED` (`WORKSPACE_ADMIN_DISABLED`).
4. **Environment Configuration (Non-Secret vs Secrets):**
   - Configure non-secret OAuth Client ID and redirect allow-list in `.env`:
     - `GOOGLE_CLIENT_ID`
     - `OAUTH_ALLOWED_REDIRECT_URIS`
     - `GOOGLE_GBP_PUBSUB_AUDIENCE`
     - `GOOGLE_GBP_API_QPM=300`
   - Provide `GOOGLE_CLIENT_SECRET` strictly via KMS / environment variables (never in source code or DB).
5. **Cloud Pub/Sub Topic Permissions:**
   - Grant `roles/pubsub.publisher` on the target Cloud Pub/Sub topic to `mybusiness-api-pubsub@system.gserviceaccount.com`.
