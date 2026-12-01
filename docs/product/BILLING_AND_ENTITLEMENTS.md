# Billing and Entitlements Management

## Prompt 33 verification correction

Live Stripe/Razorpay execution is not implemented: the existing adapter methods
generate simulated customer, checkout and refund results. Their direct unit tests
exercise those simulated contracts, not provider execution. Application billing
now always selects sandbox adapters in DEV/testing/sandbox or explicit sandbox
mode. Non-sandbox billing fails with `503 BILLING_PROVIDER_UNAVAILABLE`, including
an explicitly selected mock provider, until real provider execution is verified.
No real charge, refund or provider workflow is claimed by this repository audit.

Payment configuration is now recognized without enabling provider execution.
See [configuration readiness](#payment-configuration-readiness) and
[ADR-0023](../adr/0023-payment-configuration-readiness.md).

**Document ID:** `PROD-BIL-001`  
**Classification:** Feature Gating & Quota Management Specification  
**Integration:** Redis (Real-Time Metering) + PostgreSQL (System of Record)  

---

## 1. Feature Entitlement Matrix

| Feature Key | Description | Starter (\$49/mo) | Professional (\$149/mo) | Agency (\$499/mo) | Enterprise (Custom) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `channels.gbp` | Google Business Profile | ✅ Included | ✅ Included | ✅ Included | ✅ Included |
| `channels.meta` | Facebook & Instagram | ✅ Included | ✅ Included | ✅ Included | ✅ Included |
| `channels.linkedin` | LinkedIn Company & Personal | ❌ Disabled | ✅ Included | ✅ Included | ✅ Included |
| `channels.x` | X (Twitter) Publishing | ❌ Disabled | ✅ Included | ✅ Included | ✅ Included |
| `channels.whatsapp` | WhatsApp Business CRM | ❌ Disabled | ❌ Disabled | ✅ Included | ✅ Included |
| `ai.image_studio` | AI Image Generation Studio | ❌ Disabled | ❌ Disabled | ✅ Included | ✅ Included |
| `ai.video_studio` | AI Video Script & Render | ❌ Disabled | ❌ Disabled | ❌ Disabled | ✅ Included |
| `agency.client_portals` | Multi-Client Agency Portals| ❌ Disabled | ❌ Disabled | ✅ Included | ✅ Included |
| `security.sso_scim` | SAML SSO & SCIM Provisioning| ❌ Disabled | ❌ Disabled | ❌ Disabled | ✅ Included |

---

## 2. In-Memory Quota Checking & Metering Protocol

To avoid hammering PostgreSQL on every API call, tenant entitlements and real-time usage meters are evaluated in **Redis**:

```mermaid
flowchart TD
    REQ["Incoming API Request (e.g. POST /api/v1/ai/generate-copy)"] --> MW["FastAPI Entitlement Guard"]
    MW --> CHECK_FLAG{"Feature Flag Enabled in Plan?"}
    CHECK_FLAG -- No --> ERR_PLAN["Return HTTP 403 Forbidden<br/>(UPGRADE_REQUIRED)"]
    CHECK_FLAG -- Yes --> CHECK_QUOTA{"Redis Counter < Monthly Token Cap?"}
    CHECK_QUOTA -- No --> ERR_QUOTA["Return HTTP 429 Rate Limited<br/>(TOKEN_BUDGET_EXHAUSTED)"]
    CHECK_QUOTA -- Yes --> EXECUTE["Execute Request & Increment Redis Meter"]
```

### Redis Key Conventions:
- **Entitlements Cache:** `tenant:{tenant_id}:entitlements` (Hash set, TTL: 1 hour).
- **Monthly Token Meter:** `meter:{tenant_id}:tokens:{YYYY_MM}` (Integer counter).
- **Monthly Location Meter:** `meter:{tenant_id}:active_locations` (Integer counter).


## Invoice references

New invoice numbers use `INV-{UTC year}-{full UUID4 hex}`: a 41-character reference
that fits the existing field. Generation does not count tenant-visible rows, so
independent tenants and concurrent checkouts do not share a count-based sequence.
Existing references remain unchanged, and the database retains global uniqueness.
See [ADR-0020](../adr/0020-tenant-independent-invoice-identifiers.md).

## Payment configuration readiness

These settings prepare an approved configuration handoff. They do not establish
a working Stripe or Razorpay integration. All credential fields may remain
blank, including when a provider is selected. `DEFAULT_PAYMENT_PROVIDER` defaults
to `mock` and accepts only `mock`, `stripe` or `razorpay`.

| Setting | Handling | Validation when supplied |
| --- | --- | --- |
| `DEFAULT_PAYMENT_PROVIDER` | Provider name; default `mock` | Recognized selection only; never an execution switch |
| `STRIPE_SECRET_KEY` | Private `SecretStr`; excluded from representation and serialization | `sk_test_` or `rk_test_` outside production; `sk_live_` or `rk_live_` in production |
| `STRIPE_WEBHOOK_SECRET` | Private `SecretStr`; excluded from representation and serialization | Separate signing secret beginning `whsec_`; this prefix does not identify its mode |
| `STRIPE_PUBLISHABLE_KEY` | Public string; default blank | `pk_test_` outside production; `pk_live_` in production |
| `RAZORPAY_KEY_ID` | Public identifier; default blank | `rzp_test_` outside production; `rzp_live_` in production |
| `RAZORPAY_KEY_SECRET` | Private `SecretStr`; excluded from representation and serialization | Opaque secret; a supplied value requires `RAZORPAY_KEY_ID` |
| `RAZORPAY_WEBHOOK_SECRET` | Private `SecretStr`; excluded from representation and serialization | Separate environment-specific opaque signing secret |

The prefixes distinguish configuration modes, not credential authenticity or
provider permissions. Stripe documents its
[test/live API key types and separate webhook secrets](https://docs.stripe.com/keys).
Razorpay documents its [key ID/secret pair and separate test/live modes](https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/).
Webhook credentials must be provisioned independently for each environment.
They cannot be assigned a mode solely from their prefix or opaque contents.

The four example environment files contain blank credentials and a `mock`
default. Existing real `.env` files were not changed. Approved values can later
be stored in ignored private environment files or injected as resolved values
from an environment-specific secret manager. Keep secret references private;
resolve them before filling these fields. Never place real credentials in source,
tracked templates, logs or reports. Validation error text suppresses input values;
private settings are also excluded from normal model output.

Current Compose configuration passes these fields only to the backend API,
worker and scheduler. It does not pass them to frontend services or the migration
job. Public identifiers are recognized, but this change does not add a browser
checkout integration or expose settings through a frontend endpoint.

DEV, testing and sandbox continue to use `SandboxMockPaymentGatewayAdapter` for
every provider choice. Explicit sandbox mode behaves the same. Outside sandbox
operation, selection of `mock`, `stripe` or `razorpay` still returns
`503 BILLING_PROVIDER_UNAVAILABLE`. Supplying keys does not route production
traffic to the adapters that simulate provider results. A real integration,
verified execution and any required live approval remain outstanding.
