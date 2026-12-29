# SaaS Subscription Lifecycle & Entitlement Policy Specification

> **Platform:** Enterprise AI Business Growth & Marketing Automation Platform (SocionAI)  
> **Module:** `apps/backend/app/modules/billing/`  
> **Entitlement Engine:** `apps/backend/app/core/entitlements.py`  
> **Precedence:** Subordinate to [AGENTS.md](../../AGENTS.md) and [SAD.md](../architecture/SAD.md)  

---

## 1. Subscription State Machine

A tenant commercial subscription adheres to an explicit, audited finite state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING_ACTIVATION: Checkout Initiated (No Trial)
    [*] --> TRIALING: Checkout Initiated (trial_days > 0)
    
    PENDING_ACTIVATION --> ACTIVE: Payment Gateway Webhook (invoice.paid)
    TRIALING --> ACTIVE: Trial Converted / First Payment
    TRIALING --> EXPIRED: Trial Ended without Payment
    
    ACTIVE --> PAST_DUE: Payment Failed (7-Day Dunning Grace Period)
    ACTIVE --> CANCELLED: Cancellation (Immediate or End of Period)
    
    PAST_DUE --> ACTIVE: Payment Succeeded (Invoice Resolved)
    PAST_DUE --> SUSPENDED: 7-Day Grace Period Expired
    
    SUSPENDED --> ACTIVE: Delinquency Cleared
    SUSPENDED --> CANCELLED: Terminated
    
    CANCELLED --> [*]
    EXPIRED --> [*]
```

### State Policies:
| Status | Platform Access Level | Outbound Publishing & AI Generation | Dunning Policy |
| :--- | :--- | :--- | :--- |
| **`TRIALING`** | Full Plan Capabilities | Active | Free access during `trial_days`. |
| **`ACTIVE`** | Full Plan Capabilities | Active | Normal operations; metered against allowances. |
| **`PAST_DUE`** | Read-Only (Audits, Invoices, Analytics) | **FROZEN** (HTTP 403 `PAYMENT_PAST_DUE_RESTRICTION`) | 7-day grace period to update payment details. |
| **`SUSPENDED`** | Blocked | **FROZEN** (HTTP 403 `SUBSCRIPTION_INACTIVE`) | Account suspended post-grace period. |
| **`CANCELLED`** | Blocked | **FROZEN** | Access revoked immediately or at period end. |
| **`EXPIRED`** | Blocked | **FROZEN** | Contract or trial has lapsed. |

---

## 2. Centralized Entitlement Engine & Feature Gating

Feature access is governed centrally via `check_entitlement(db, org_id, feature_key, units)` and enforced via the FastAPI dependency guard:

```python
@router.post("/posts/publish")
async def publish_post_endpoint(
    tenant_context: Annotated[TenantContext, Depends(require_entitlement("social.facebook.publish", units=1))],
):
    ...
```

### Entitlement Evaluation Precedence Order:
1. **Active Subscription Existence:** Checks `customer_subscriptions` for caller's `organization_id`. If missing, raises `SUBSCRIPTION_REQUIRED` (403).
2. **Subscription Lifecycle State:**
   - If `CANCELLED`, `SUSPENDED`, `EXPIRED`: raises `SUBSCRIPTION_INACTIVE` (403).
   - If `PAST_DUE`: checks if requested feature is read-only (`.view`, `analytics`). If mutating/publishing, raises `PAYMENT_PAST_DUE_RESTRICTION` (403).
3. **Administrative Entitlement Overrides:**
   - Evaluates `subscription_entitlement_overrides` for active overrides (`valid_from <= now <= valid_until`).
   - If `override_type == 'DENY'`: raises `FEATURE_ADMINISTRATIVELY_DISABLED` (403).
   - If `override_type == 'ALLOW'` with `allowance_override == None`: immediately permits unlimited access.
4. **Subscription Plan Feature Mapping:**
   - Queries `plan_features` for `(plan_id, feature_key)`.
   - If missing or `is_enabled == False`: raises `FEATURE_NOT_INCLUDED_IN_PLAN` (403).
   - If `is_unlimited == True`: immediately permits access.
5. **Usage Quota & Allowance Evaluation:**
   - Resolves effective allowance: override allowance if present, else plan allowance.
   - Evaluates `UsageAggregate` for current billing period: $\text{total\_in\_use} = \text{consumed} + \text{reserved}$.
   - If $\text{total\_in\_use} + \text{requested\_units} > \text{allowance}$: raises `QuotaExhaustedException` (HTTP 429 Too Many Requests).
   - Else: permits access with remaining quota calculation.

---

## 3. Two-Phase Quota Reservation Lifecycle

For long-running or expensive asynchronous operations (e.g. AI batch generation, video rendering, or scheduled campaign dispatch), a concurrency-safe reservation pattern prevents race conditions and quota double-spending:

```mermaid
sequenceDiagram
    participant Worker as Background Task / Client
    participant Engine as Entitlement Engine
    participant DB as PostgreSQL 16 (Usage Ledgers)

    Note over Worker,DB: Phase 1: Pre-Execution Quota Hold
    Worker->>Engine: reserve_quota(org_id, feature_key, units=10, ttl=60m)
    Engine->>DB: check_entitlement()
    Engine->>DB: INSERT INTO usage_reservations (status='PENDING', reserved=10)
    Engine->>DB: UPDATE usage_aggregates SET units_reserved = units_reserved + 10
    Engine-->>Worker: UsageReservation(id=UUID, status='PENDING')

    Note over Worker,DB: Phase 2: Execution of Expensive Job
    Worker->>Worker: Execute Generative AI Model / Video Render

    alt Job Successful
        Note over Worker,DB: Phase 3: Confirmation & Settlement
        Worker->>Engine: confirm_usage(reservation_id, actual_units=8)
        Engine->>DB: INSERT INTO usage_records (units_consumed=8)
        Engine->>DB: UPDATE usage_reservations SET status='CONFIRMED', confirmed=8
        Engine->>DB: UPDATE usage_aggregates SET units_reserved = units_reserved - 10, units_consumed = units_consumed + 8
        Engine-->>Worker: UsageRecord(id=UUID, units_consumed=8)
    else Job Failed or Cancelled
        Note over Worker,DB: Phase 4: Zero-Penalty Release
        Worker->>Engine: release_reservation(reservation_id)
        Engine->>DB: UPDATE usage_reservations SET status='RELEASED'
        Engine->>DB: UPDATE usage_aggregates SET units_reserved = units_reserved - 10
        Engine-->>Worker: Status: RELEASED
    end
```

---

## 4. Threshold Warnings & Notifications

The usage summary endpoint (`GET /api/v1/usage/summary`) tracks capacity utilization per feature:
$$\text{Utilization} = \frac{\text{consumed} + \text{reserved}}{\text{allowance}}$$

When $\text{Utilization} \ge 0.80$ (80%), the engine flags `warning_threshold_exceeded=True`, empowering frontend interfaces to prompt operators to upgrade tiers or purchase top-up allowances prior to operational disruption.
