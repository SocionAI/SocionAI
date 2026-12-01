# ADR 0028: Durable tenant-scoped marketing workflows

Date: December 1, 2026. Status: accepted for the approved implementation.

The critical DEV audit gate passed before automation development. The repository
has reusable domain services but no durable common event delivery or workflow
runtime. An in-process modular monolith remains the architecture.

Workflow definitions use a bounded directed acyclic graph and immutable published
versions. Executions pin a version and original actor. Workers re-resolve active
membership, business access and action permissions; no synthetic administrator
principal is permitted. Delays are saved timestamps, not sleeping workers.
Tenant-level transaction locks bound quotas and concurrent claims. Idempotent
domain actions receive stable run/node keys. Uncertain external effects must be
held for review instead of replayed automatically. No exactly-once claim is made.

A common transactional event outbox permits domain services to emit events
without importing automation internals. Fan-out and per-workflow event identity
are persisted. Root-event lineage and finite depth prevent feedback loops.
Payloads are small allowlisted business facts, never credentials or message bodies.

Existing isolation uses organizations and `app.current_organization_id`. New
tables retain that convention and additionally store `tenant_id` constrained to
equal `organization_id`. There is no new tenant identity namespace. Composite
tenant/parent constraints prevent cross-organization references. Every new table
enables and forces RLS, including writes, and indexes tenant creation order and
foreign keys. Module boundaries continue to use public services, not cross-module
SQL from the workflow engine.

Migration rollback must preserve workflow/event/history data. A logical downgrade
disables new entry points through the older application while retaining additive
tables; re-upgrade checks schema compatibility. Removing these tables requires a
separate explicit data-retention decision. Tests verify upgrade/downgrade/upgrade.

The capability registry is authoritative. Unsupported integration and consent
paths are unavailable, with user-readable reasons. Sandbox guards remain active.
This decision does not approve remote deployment, live provider actions or QA/PROD.


Commercial executions check the existing entitlement engine and record one usage
unit when the run is accepted. The billing service supports an optional flush-only
mode so the run and its idempotent usage record commit together. Existing billing
callers retain their default commit behavior. Internal enterprise deployments
without a subscription retain bounded internal execution; sandbox execution uses
explicit daily and concurrent resource limits. Each worker step rechecks access.

Approval completion retains the originating event lineage. Archiving a workflow
cancels unfinished runs while preserving their step history. Only the activating
actor's explicitly delegated permissions are accepted for agency execution.
