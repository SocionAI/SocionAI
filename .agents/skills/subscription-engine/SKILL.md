---
name: subscription-engine
description: Enforces SaaS monetization, Stripe billing integration, tiered feature entitlements, usage-based metering, dunning grace periods, and audit ledgers.
---

# Subscription Engine & Monetization Architecture Skill

## Purpose
Directs the implementation, lifecycle management, and financial auditing of commercial SaaS subscriptions, tiered feature flags, usage-based meters, and Stripe billing synchronizations.

## When to Use
- When implementing or modifying subscription plans, billing intervals (monthly/yearly), or pricing tiers.
- When gating API endpoints or UI features based on active tenant entitlements (`check_entitlement`).
- When implementing Stripe checkout sessions, customer portal redirections, and webhook handlers.
- When managing subscription state transitions (`TRIALING` ➔ `ACTIVE` ➔ `PAST_DUE` ➔ `SUSPENDED` ➔ `CANCELED`).
- When implementing dunning grace periods and overdue suspension workflows.

## When Not to Use
- For general user authentication or JWT handling (use `python-fastapi`).
- For tracking LLM token costs without billing implications (use `ai-orchestration`).

## Required Documentation References
- [`docs/product/SUBSCRIPTION_ENGINE.md`](file:///d:/scratch/Social_Media_Tool/docs/product/SUBSCRIPTION_ENGINE.md)
- [`docs/product/BILLING_AND_ENTITLEMENTS.md`](file:///d:/scratch/Social_Media_Tool/docs/product/BILLING_AND_ENTITLEMENTS.md)
- [`docs/product/BUSINESS_MODEL.md`](file:///d:/scratch/Social_Media_Tool/docs/product/BUSINESS_MODEL.md)

---

## Step-by-Step Subscription Lifecycle Workflow

```mermaid
flowchart TD
    EVENT["Stripe Webhook Event"] --> SIG_VERIFY["1. Verify stripe-signature Header"]
    SIG_VERIFY --> IDEMPOTENT{"Check Event ID in Redis (Deduplication)"}
    IDEMPOTENT -- Already Processed --> ACK["Return HTTP 200 (Duplicate Ignored)"]
    IDEMPOTENT -- New Event --> DISPATCH{"Evaluate Event Type"}
    
    DISPATCH -- "invoice.paid" --> RENEW["2. Extend Period End & Reset Monthly Meters"]
    DISPATCH -- "invoice.payment_failed" --> DUNNING["3. Transition to PAST_DUE (Start 7-Day Grace Period)"]
    DISPATCH -- "customer.subscription.deleted" --> CANCEL["4. Transition to CANCELED (Downgrade to Read-Only)"]
    DISPATCH -- "checkout.session.completed" --> PROVISION["2. Activate Tenant & Initialize Quotas"]
    
    RENEW & DUNNING & CANCEL & PROVISION --> CACHE_CLEAR["5. Invalidate Tenant Entitlement Cache in Redis"]
    CACHE_CLEAR --> LEDGER["6. Record Transaction in billing_audit_ledger"]
    LEDGER --> ACK
```

### Technical Standards & Entitlement Rules
1. **In-Memory Entitlement Checks:**
   - Endpoints must evaluate entitlements via Redis hashes (`tenant:{tenant_id}:entitlements`, TTL: 1h) to prevent database overhead.
2. **Grace Period Restrictions (`PAST_DUE`):**
   - During the 7-day payment failure grace period, freeze live social publishing and AI media generation to prevent uncollectible third-party costs while permitting read-only access to existing reports.
3. **Proration on Upgrade/Downgrade:**
   - Tier changes execute with Stripe proration enabled (`proration_behavior='create_prorations'`). Unused token quotas do not roll over unless specified in enterprise contracts.

## Testing & Quality Gates
- Test webhook replay resistance: Submit duplicate Stripe event payloads and assert single execution.
- Test entitlement gating: Verify that Starter accounts cannot access `channels.whatsapp` or `ai.image_studio`.
