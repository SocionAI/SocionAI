# Subscription Engine Architecture

**Document ID:** `PROD-SUB-001`  
**Classification:** Commercial Monetization & Billing Engine Specification  
**Payment Gateway:** Stripe Billing API (v2024-11) + Webhook Sync  

---

## 1. Subscription Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> TRIALING: Self-Serve Signup (14-Day Trial)
    TRIALING --> ACTIVE: Payment Method Added & First Invoice Paid
    TRIALING --> EXPIRED: Trial Ends Without Payment
    ACTIVE --> PAST_DUE: Payment Failed (Grace Period: 7 Days)
    PAST_DUE --> ACTIVE: Retry Payment Succeeds
    PAST_DUE --> SUSPENDED: Grace Period Exhausted (Read-Only Mode)
    ACTIVE --> CANCELED: User Cancels Subscription (Retains Access Until Period End)
    SUSPENDED --> CANCELED: 30 Days Suspended Without Rectification
    CANCELED --> [*]
```

---

## 2. Stripe Webhook Synchronization Pipeline

The platform relies on idempotent webhook processing to guarantee that database subscription states match Stripe truth in real time:

```mermaid
sequenceDiagram
    autonumber
    participant Stripe as Stripe Billing Engine
    participant API as FastAPI Webhook Ingress
    participant Val as Stripe Signature Guard
    participant DB as PostgreSQL (tenants & subscriptions)
    participant Redis as Redis Cache (Entitlements)

    Stripe->>API: POST /api/v1/billing/webhooks (event: customer.subscription.updated)
    API->>Val: Verify stripe-signature header using webhook secret
    Val-->>API: Valid signature
    API->>DB: Upsert tenant_subscriptions (status, current_period_end)
    API->>Redis: Invalidate tenant entitlement cache key
    API-->>Stripe: HTTP 200 OK (Processed)
```

---

## 3. Supported Webhook Events & Handlers

| Stripe Event Name | Handled State Transition | System Action |
| :--- | :--- | :--- |
| `checkout.session.completed` | Initial provision ➔ `ACTIVE` | Activates tenant account, sets plan tier, credits initial AI token quota. |
| `invoice.paid` | Renewal ➔ `ACTIVE` | Extends subscription period, resets monthly usage counters in Redis. |
| `invoice.payment_failed` | `ACTIVE` ➔ `PAST_DUE` | Triggers dunning email, starts 7-day grace period countdown. |
| `customer.subscription.deleted`| `*` ➔ `CANCELED` | Locks publishing composer; downgrades workspace to read-only access. |
