# ADR-0023: Recognize payment configuration without enabling provider execution

Date: December 1, 2026

Status: Accepted for approved configuration readiness; live billing remains unavailable.

## Context

Payment names in environment templates were ignored by `Settings`. Operators
could supply configuration without the application recognizing it. The existing
Stripe and Razorpay adapters also generate simulated results, so recognizing keys
must not make those adapters available as live payment integrations.

## Decision

Recognize `DEFAULT_PAYMENT_PROVIDER` with the values `mock`, `stripe` and
`razorpay`, defaulting to `mock`. Recognize these optional credential fields:

- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_PUBLISHABLE_KEY`
- `RAZORPAY_KEY_ID`
- `RAZORPAY_KEY_SECRET`
- `RAZORPAY_WEBHOOK_SECRET`

All credentials default to empty strings. The four private fields are
`SecretStr`, omitted from settings representation and serialization. The public
Stripe publishable key and Razorpay key ID remain strings. Validation error text
hides supplied input values. Do not print raw settings inputs or extract private
values for diagnostics.

When supplied, API keys must match their environment: non-production environments
accept test prefixes and production accepts live prefixes. Stripe accepts secret
or restricted API keys; its webhook signing secret uses a separate `whsec_`
field. A supplied Razorpay API secret requires its key ID to identify the mode.
Webhook secrets must be isolated per environment; their contents do not establish
the originating account or mode. Prefix checks do not authenticate credentials,
verify permissions or contact a provider.

Keep credentials blank in `.env.example`, `.env.dev.example`, `.env.qa.example`
and `.env.production.example`. Approved values may later be supplied through an
ignored private environment file or resolved from an environment-specific secret
manager. Resolve secret references before populating these settings; a reference
URI is not an API key. Existing real environment files are unchanged by this work.
Compose passes the recognized fields only to `backend`, `worker` and `beat`.

The factory behavior is unchanged. DEV, testing and sandbox always use the
sandbox mock; explicit sandbox mode also uses it. Outside sandbox operation,
every provider selection, including `mock`, fails with
`503 BILLING_PROVIDER_UNAVAILABLE`. Credentials and provider selection do not
activate the simulated Stripe/Razorpay adapters or authorize live payments.

## Verification and consequences

Focused configuration and existing gateway tests cover empty defaults, recognized
environment values, test/live key rejection, private-field redaction, template
contents, backend-only pass-through and unchanged factory refusal. The explicit
valid-production settings fixture is isolated from local DEV environment input.
No SDK dependency, provider request, charge, refund or webhook registration was
added or performed.

Actual provider execution remains a separate implementation and verification
requirement. Live credentials and approvals alone cannot satisfy it. See the
[billing configuration contract](../product/BILLING_AND_ENTITLEMENTS.md#payment-configuration-readiness)
and [environment matrix](../deployment/ENVIRONMENT_MATRIX.md#3-payment-configuration-readiness).
