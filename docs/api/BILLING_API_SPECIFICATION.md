# SaaS Billing, Subscriptions & Entitlements API Specification

> **Base URL:** `/api/v1`  
> **Protocol:** RESTful over HTTPS with JSON Payloads  
> **Response Envelope:** RFC 7807 Standard Problem Details / `StandardResponseEnvelope[T]`  
> **Source Module:** `apps/backend/app/modules/billing/router.py`  

---

## 1. Authentication & Permission Scopes

All non-public endpoints require a valid JWT Bearer token and organization membership context:
- `PLANS_MANAGE`: Administrative plan authoring, pricing changes, and feature catalogue maintenance.
- `SUBSCRIPTIONS_MANAGE`: Checkout initiation, tier changes, renewals, cancellations, and overrides.
- `BILLING_VIEW`: Read-only access to subscriptions, invoices, payment profiles, and usage summaries.
- `BILLING_MANAGE`: Modifying billing profiles, addresses, tax IDs, and logging usage.
- `COUPONS_MANAGE`: Creating and configuring promotional discount vouchers.

---

## 2. API Endpoint Matrix

| Method | Endpoint | Description | Permission Required |
| :--- | :--- | :--- | :--- |
| **`GET`** | `/api/v1/plans` | List public subscription plans | *Public* |
| **`GET`** | `/api/v1/plans/{code}` | Get plan details by unique code | *Public* |
| **`POST`** | `/api/v1/admin/plans` | Create subscription plan | `PLANS_MANAGE` |
| **`PATCH`** | `/api/v1/admin/plans/{plan_id}` | Update plan pricing or features | `PLANS_MANAGE` |
| **`GET`** | `/api/v1/admin/feature-catalogue` | List all system capabilities | `PLANS_MANAGE` |
| **`POST`** | `/api/v1/admin/feature-catalogue` | Register feature catalogue entry | `PLANS_MANAGE` |
| **`GET`** | `/api/v1/subscriptions/current` | Get active tenant subscription | `BILLING_VIEW` |
| **`POST`** | `/api/v1/subscriptions/checkout` | Create hosted checkout session | `SUBSCRIPTIONS_MANAGE` |
| **`POST`** | `/api/v1/subscriptions/cancel` | Cancel subscription | `SUBSCRIPTIONS_MANAGE` |
| **`POST`** | `/api/v1/subscriptions/renew` | Extend subscription billing period | `SUBSCRIPTIONS_MANAGE` |
| **`GET`** | `/api/v1/entitlements/check/{feature_key}` | Check specific feature access | `BILLING_VIEW` |
| **`POST`** | `/api/v1/admin/subscriptions/{id}/overrides` | Create custom entitlement override | `SUBSCRIPTIONS_MANAGE` |
| **`GET`** | `/api/v1/usage/summary` | Get roll-up consumption summary | `BILLING_VIEW` |
| **`POST`** | `/api/v1/usage/record` | Log atomic consumption event | `BILLING_MANAGE` |
| **`POST`** | `/api/v1/usage/reserve` | Reserve quota before async task | `BILLING_MANAGE` |
| **`POST`** | `/api/v1/usage/confirm/{id}` | Settle quota reservation | `BILLING_MANAGE` |
| **`POST`** | `/api/v1/usage/release/{id}` | Release unused quota reservation | `BILLING_MANAGE` |
| **`GET`** | `/api/v1/billing/profile` | Get tenant billing identity | `BILLING_VIEW` |
| **`PATCH`** | `/api/v1/billing/profile` | Update billing profile/address | `BILLING_MANAGE` |
| **`GET`** | `/api/v1/invoices` | List organization invoices | `BILLING_VIEW` |
| **`GET`** | `/api/v1/invoices/{id}` | Get single invoice by UUID | `BILLING_VIEW` |
| **`POST`** | `/api/v1/coupons/validate` | Validate promotional voucher | `BILLING_VIEW` |
| **`POST`** | `/api/v1/admin/coupons` | Create promotional voucher | `COUPONS_MANAGE` |
| **`POST`** | `/api/v1/billing/webhooks/{provider}` | Webhook ingress for payment gateways | *Public (HMAC Verified)* |

---

## 3. Example Request & Response Payloads

### 3.1 Checkout Subscription (`POST /api/v1/subscriptions/checkout`)

#### Request:
```json
{
  "plan_code": "PRO_MONTHLY",
  "billing_cycle": "MONTHLY",
  "coupon_code": "SOCIONAI2026",
  "payment_provider": "stripe",
  "success_url": "https://app.socionai.com/billing/success",
  "cancel_url": "https://app.socionai.com/billing/cancel"
}
```

#### Response:
```json
{
  "success": true,
  "data": {
    "subscription_id": "8bb0920a-8671-4a11-a832-520c159048a1",
    "status": "PENDING_ACTIVATION",
    "checkout_url": "https://checkout.stripe.com/c/pay/cs_live_...",
    "session_id": "cs_live_123456789",
    "amount_due": "79.20",
    "currency": "USD",
    "discount_applied": "19.80"
  },
  "meta": {}
}
```

### 3.2 Usage Quota Summary (`GET /api/v1/usage/summary`)

#### Response:
```json
{
  "success": true,
  "data": {
    "organization_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "subscription_id": "8bb0920a-8671-4a11-a832-520c159048a1",
    "period_start": "2026-11-01T00:00:00Z",
    "period_end": "2026-12-01T00:00:00Z",
    "items": [
      {
        "feature_key": "ai.tokens.gemini",
        "allowance": 100000,
        "is_unlimited": false,
        "consumed": 85000,
        "reserved": 5000,
        "remaining": 10000,
        "warning_threshold_exceeded": true
      },
      {
        "feature_key": "social.facebook.publish",
        "allowance": null,
        "is_unlimited": true,
        "consumed": 42,
        "reserved": 0,
        "remaining": null,
        "warning_threshold_exceeded": false
      }
    ]
  },
  "meta": {}
}
```
