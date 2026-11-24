# Stripe Webhook Catalog & State Transition Matrix

| Stripe Webhook Event | Expected Action in Platform | State Machine Transition |
| :--- | :--- | :--- |
| `checkout.session.completed` | Provision initial tenant quotas, initialize customer ID | `*` ➔ `ACTIVE` |
| `invoice.paid` | Extend `current_period_end`, reset monthly usage meters | `*` ➔ `ACTIVE` |
| `invoice.payment_failed` | Start 7-day dunning grace period, send payment alert | `ACTIVE` ➔ `PAST_DUE` |
| `customer.subscription.updated` | Handle plan upgrade/downgrade, update feature flags | Dynamic entitlement update |
| `customer.subscription.deleted` | Revoke write access, convert workspace to read-only | `*` ➔ `CANCELED` |
