# 03. Customer Workspace, Publishing & Channels

**Portal:** `apps/customer-portal` (`:3001`)  
**Mobile:** `apps/customer-android-app`, `apps/customer-ios-app` (`CustomerMobileApp`)

## Key Capabilities
- **Omnichannel Publishing & Approvals:** Compose, schedule, and route posts for approval across Google Business Profile, Meta (Facebook/Instagram), LinkedIn, X, YouTube, and Pinterest.
- **Policy-Safe Automation Gate (`policy_guard.py`):** Enforces GBP `<3` star manual review approval, Instagram `50 posts/24h` cap, Meta 24h DM window, YouTube quota protection, WhatsApp opt-in/template checks, and sandbox isolation in non-production environments.
- **Creative Studio & AI Engine:** Multi-provider text/image/video failover (Gemini -> GPT-4o -> Claude) with two-phase Redis-to-PostgreSQL FinOps token accounting.
- **Mobile Parity:** Dashboard overview, Publishing queue, Unified Inbox & CRM, Interactive Support Tickets, Visual Workflows, and MFA/Session Security.
