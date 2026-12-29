# Manager Account (MCC) Hierarchy & `login-customer-id`

## How MCC Access Works

An enterprise or agency user frequently grants OAuth access through an MCC Manager Account (`customer.manager = true`) rather than logging into each individual child client Google Ads account directly.

1. **Direct Discovery:** SocionAI calls `GET /v26/customers:listAccessibleCustomers` to list every top-level customer resource (`customers/{id}`) authenticated by the OAuth token.
2. **Hierarchy Traversal:** For accessible accounts—especially MCC manager accounts—SocionAI queries:
   ```sql
   SELECT
     customer_client.id,
     customer_client.client_customer,
     customer_client.descriptive_name,
     customer_client.currency_code,
     customer_client.time_zone,
     customer_client.manager,
     customer_client.status,
     customer_client.level,
     customer_client.test_account
   FROM customer_client
   ```
3. **`login-customer-id` Header:** Whenever SocionAI executes `googleAds:search` or `*:mutate` on a child customer account accessed via a manager account, the HTTP client automatically injects `login-customer-id: <manager_customer_id>` (10 digits, hyphens stripped). Direct accounts omit or match their own `customer_id`.

## Common Pitfalls Avoided

- Do not attempt to create Search/Display campaigns directly inside an MCC Manager Account (`manager = true` accounts cannot serve ads directly; SocionAI blocks campaign creation on manager-only accounts).
- Strip dashes (`123-456-7890` -> `1234567890`) before sending HTTP URL segments or `login-customer-id` headers.
