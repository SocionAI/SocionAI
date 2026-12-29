# SaaS Billing & Financial Engine Architecture Specification

> **Platform:** Enterprise AI Business Growth & Marketing Automation Platform (SocionAI)  
> **Module:** `apps/backend/app/modules/billing/`  
> **Schema Migration:** `apps/backend/alembic/versions/20261125_0003_saas_subscription_billing_schema.py`  
> **Precedence:** Subordinate to [AGENTS.md](../../AGENTS.md) and [SAD.md](../architecture/SAD.md)  

---

## 1. Executive Summary & Design Principles

The SaaS Billing and Financial Engine provides commercial monetization, multi-tenant subscription management, dynamic pricing tiers, granular usage metering, financial ledgers, and multi-gateway payment processing.

### Key Architectural Tenets:
1. **Multi-Tenancy Architecture Tenancy Model:**
   - Agency subscriptions cover agency-level operations (e.g. client workspace management, white-label reporting) without co-mingling financial liability.
   - Client organizations maintain independent commercial subscriptions, billing profiles, and invoices.
2. **Fixed-Point Financial Arithmetic:**
   - Absolute prohibition against floating-point math (`float`).
   - Python `decimal.Decimal` and PostgreSQL `NUMERIC(12, 2)` enforced across all price, subtotal, tax, discount, and total attributes.
   - Standard commercial rounding: `ROUND_HALF_UP` to two decimal places.
3. **Strict Multi-Tenant Partitioning:**
   - All financial entities (`BillingProfile`, `CustomerSubscription`, `Invoice`, `UsageRecord`) are partitioned by `organization_id: UUID`.
   - Cross-tenant inspection or mutation is blocked via RBAC and PostgreSQL Row-Level Security (RLS).
4. **Idempotent Gateway Processing:**
   - All inbound webhooks (Stripe, Razorpay, Mock) are deduplicated against `PaymentWebhookEvent.event_id` with HMAC signature validation before executing state transitions.

---

## 2. Entity-Relationship & Relational Architecture

The financial database architecture is defined across 17 relational tables:

```mermaid
erDiagram
    SubscriptionPlan ||--o{ PlanFeature : "defines"
    FeatureCatalogue ||--o{ PlanFeature : "catalogues"
    SubscriptionPlan ||--o{ CustomerSubscription : "subscribes"
    CustomerSubscription ||--o{ SubscriptionHistory : "audits"
    CustomerSubscription ||--o{ SubscriptionEntitlementOverride : "overrides"
    CustomerSubscription ||--o{ Invoice : "bills"
    CustomerSubscription ||--o{ UsageAggregate : "aggregates"
    CustomerSubscription ||--o{ UsageRecord : "meters"
    CustomerSubscription ||--o{ UsageReservation : "reserves"
    
    BillingProfile ||--o{ BillingAddress : "locates"
    BillingProfile ||--o{ Invoice : "receives"
    Invoice ||--o{ InvoiceLineItem : "contains"
    Invoice ||--o{ PaymentTransaction : "records"
    
    Coupon ||--o{ CouponRedemption : "redeems"
```

### Table Definitions & Primary Keys:
| Table Name | Responsibility | Primary Key | Key Indexes |
| :--- | :--- | :--- | :--- |
| `feature_catalogue` | Global registry of capabilities and metered units | `UUID` | `feature_key` (Unique) |
| `subscription_plans` | Administrative commercial tiers (Starter, Pro, Agency, etc.) | `UUID` | `code` (Unique), `tier_level` |
| `plan_features` | Allowances, reset periods, and unlimited flags per plan | `UUID` | `(plan_id, feature_key)` (Unique) |
| `customer_subscriptions` | Active organization commercial contracts | `UUID` | `organization_id`, `status` |
| `subscription_history` | Immutable transition audit trail | `UUID` | `subscription_id`, `created_at` |
| `subscription_entitlement_overrides` | Enterprise custom exceptions & allowances | `UUID` | `subscription_id`, `feature_key` |
| `billing_profiles` | Legal entity, tax ID, and default gateway identity | `UUID` | `organization_id` (Unique) |
| `billing_addresses` | Physical postal address for regional tax calculation | `UUID` | `billing_profile_id`, `is_primary` |
| `invoices` | Sequential tax invoices with monetary totals | `UUID` | `invoice_number` (Unique), `organization_id` |
| `invoice_line_items` | Itemized charges, quantities, and line totals | `UUID` | `invoice_id` |
| `payment_transactions` | Immutable transaction ledger for payment attempts | `UUID` | `invoice_id`, `gateway_transaction_id` |
| `payment_webhook_events` | Idempotency store for external payment callbacks | `UUID` | `event_id` (Unique), `is_processed` |
| `coupons` | Promotional vouchers with percentage or fixed discount | `UUID` | `code` (Unique), `valid_until` |
| `coupon_redemptions` | Prevents duplicate voucher redemption per tenant | `UUID` | `(coupon_id, organization_id)` (Unique) |
| `usage_records` | Immutable log of atomic consumption events | `UUID` | `organization_id`, `idempotency_key` |
| `usage_aggregates` | Billing period roll-ups for high-throughput quota checks | `UUID` | `(subscription_id, feature_key, period_start)` (Unique) |
| `usage_reservations` | Two-phase quota reservations for async operations | `UUID` | `organization_id`, `status`, `expires_at` |

---

## 3. Invoicing & Sequential Numbering

Invoices are issued with legal tax numbering:
$$\text{Invoice Number} = \text{INV}-\{YYYY\}-\{SEQ:06d\}$$

- **Example:** `INV-2026-000042`
- **Concurrency Safety:** Evaluated dynamically against year prefix using database indexing.
- **Financial Calculation Pipeline:**
  1. Subtotal: $\sum (\text{unit\_price} \times \text{quantity})$
  2. Taxable Amount: $\max(0, \text{subtotal} - \text{discount\_amount})$
  3. Tax Amount: $\text{Taxable} \times \frac{\text{tax\_rate\_percent}}{100}$, quantized to `0.01` with `ROUND_HALF_UP`.
  4. Total Amount: $\text{Taxable} + \text{Tax Amount}$.

---

## 4. Payment Gateway Abstraction & Ingress

All payment provider interactions are mediated by the `PaymentGatewayPort` interface (`apps/backend/app/modules/billing/gateways/`):

```mermaid
flowchart TD
    API["FastAPI Billing Endpoints"] --> PORT["PaymentGatewayPort (Interface)"]
    PORT --> MOCK["SandboxMockPaymentGatewayAdapter<br/>(Deterministic zero-cost testing)"]
    PORT --> STRIPE["StripePaymentGatewayAdapter<br/>(Stripe Checkout & Webhooks)"]
    PORT --> RAZOR["RazorpayPaymentGatewayAdapter<br/>(Razorpay Orders & Signatures)"]
```

### Gateway Implementations:
- **`SandboxMockPaymentGatewayAdapter`:** Generates deterministic session tokens (`mock_cs_...`) and computes HMAC-SHA256 signatures for zero-cost automated tests and offline sandboxes.
- **`StripePaymentGatewayAdapter`:** Direct Stripe Checkout Sessions, subscription synchronization, and webhook secret verification via `stripe-python`.
- **`RazorpayPaymentGatewayAdapter`:** Razorpay Orders, customer tokens, and webhook signature validation (`X-Razorpay-Signature`).
- **Factory:** Resolved at runtime via `get_payment_gateway(provider: str)`.

---

## 5. Webhook Ingress & Idempotency Pipeline

1. **Signature Verification:** Validates raw request bytes using provider-specific cryptographic signatures (`Stripe-Signature`, `X-Razorpay-Signature`, or `X-Webhook-Signature`). Rejects invalid requests with HTTP 400 (`INVALID_SIGNATURE`).
2. **Idempotency Check:** Checks `PaymentWebhookEvent` table by `event_id`. If `is_processed=True`, returns HTTP 200 with status `already_processed`.
3. **Execution & Audit:**
   - Event `invoice.paid`: Transitions subscription to `ACTIVE`, clears grace period.
   - Event `invoice.payment_failed`: Transitions subscription to `PAST_DUE`, triggers 7-day read-only grace period.
   - Event `customer.subscription.deleted`: Transitions subscription to `CANCELLED`.
4. **Finalization:** Marks `is_processed=True`, sets `processed_at=now()`, commits transaction.
