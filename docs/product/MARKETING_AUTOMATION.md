# Marketing Automation implementation and acceptance plan

Status: implementation in progress, December 1, 2026. Authorized by Prompt 33
and the user's instruction to proceed after the critical DEV audit gate.
The [gate manifest](../../reports/test-reports/platform-audit-20261201T095027451976Z-6125ba30/critical-gate.json)
is an immutable audit checkpoint, not evidence for subsequent automation changes.

## Delivery sequence

1. Add a bounded workflow contract, capability registry and graph validator.
   Reuse existing campaign, publishing, contact, notification, AI and approval
   service contracts. Unsupported provider/consent capabilities stay unavailable.
2. Add organization-scoped workflows, immutable versions, events, executions and
   step history. Add a transactional event publisher and connect actual business
   events. Preserve existing records and verify restricted-role isolation.
3. Add authorized CRUD, validation, duplication, activation, pause, archive,
   run controls, real summaries and paginated monitoring endpoints.
4. Execute bounded steps through Celery, with durable delays, locked claims,
   idempotency, retry limits, failure routes and loop prevention. Recheck the
   activating user's current membership, business scope and permissions.
5. Add shared, accessible workflow builder and execution views to the customer
   portal, appropriate administration monitoring and mobile capabilities.
6. Verify graphs, services, permissions, quotas, concurrency, recovery, RLS and
   migrations. Run actual portal/mobile checks, browser visual/accessibility and
   responsive/theme checks. Rerun all PowerShell entry points and Docker Compose.
   Generate fresh source-bound reports and update implementation status.

## Requirement registry

| ID | Acceptance requirement |
| --- | --- |
| AUTO-003 | Create, edit, duplicate, validate, activate, pause and archive workflows; active runs pin immutable versions |
| AUTO-004 | Accessible visual trigger, condition, action, delay, approval, branch, completion and failure editing; backend validates the same contract |
| AUTO-005 | Actual event and schedule triggers only; capability registry explains unavailable triggers/actions |
| AUTO-006 | Bounded AND/OR conditions on allowlisted event fields; reject executable expressions and invalid graphs |
| AUTO-007 | Reuse public module services, permissions, business scope, approval, consent and entitlement checks |
| AUTO-008 | Durable background execution, delays, bounded retries, deduplication, recovery, failure history and safe manual retry |
| AUTO-009 | Tenant quotas, concurrent claims, finite graphs and cross-event loop prevention |
| AUTO-010 | Actual workflow/run counts, performance, failures, pending approvals, paginated run/step history and cancellation/pause/resume |
| AUTO-011 | Restricted-role RLS, API, integration, worker recovery and browser tests; external provider calls mocked or refused |
| AUTO-012 | Shared design tokens/components, light/dark/system, keyboard access and mobile/tablet/desktop layouts |

External marketing email, WhatsApp, webhook, birthday and customer-consent
capabilities must not be advertised as working until their actual service and
verified consent contracts are connected. Payment credentials remain optional,
inactive environment placeholders. No test sends real bulk messages, publishes
real posts or spends advertising money. QA/PROD require separate approval.


## Connected development capabilities

Actual producers cover business creation, campaign creation/status, contact
creation/status updates, incoming inbox items/comments/reviews, detected potential
leads and approval decisions. Repeated projection of the same inbox item does not
emit a second event. Manual and one-time schedules are also supported.

Actions currently reuse in-app notifications, campaign creation, campaign tasks,
contact lead status, AI copy generation and content scheduling. Approval nodes use
the existing approval engine. Contact and campaign targets can use the two fixed
`$event.contact_id` and `$event.campaign_id` bindings; arbitrary expressions are
rejected. Date comparisons require explicit time zones. These capabilities do not
establish live provider readiness. Follow-up consists of saved delays and tasks.

Published versions are immutable in PostgreSQL. Daily/parallel limits are 1,000
accepted runs and 20 claimed workers per tenant, with at most 100 non-archived
workflows and 40 nodes per workflow. Commercial accepted runs also consume the
configured monthly subscription allowance atomically. Sandbox counters do not
charge a payment provider. Limits are enforced under tenant transaction locks.
