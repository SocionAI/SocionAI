# ADR-0019: Reapply authorized organization context for each transaction

Date: November 30, 2026

Status: Accepted for approved audit stabilization; real-role verification is required.

## Context

Restricted-role integration tests reproduced subscription checkout failures after
commit: refreshing the saved subscription could no longer see its row. Request
authorization and the shared worker wrapper set organization context locally in
only the first transaction. PostgreSQL correctly discards that setting at commit.
Services can legitimately start another transaction in the same authorized scope.

## Decision

A shared explicit binder validates an organization UUID and binds it only after
membership, delegation, invitation, administrative authority or server-generated
organization creation has established trust. It remembers the identifier only
after the database accepts the initial transaction-local setting.

Owned SQLAlchemy sessions retain this authorized identifier per session. Their
after_begin event uses the event connection to reapply the local setting before
queries in each subsequent transaction. Commit and rollback retain the authorized
scope. Close, reset and invalidate clear it, including when a session is reused.
The API session factory and shared worker factory use the same lifecycle behavior.
Verified webhook ingestion also invokes the binder after signature, replay-window
and database routing checks, using the routing row's organization UUID. The earlier
local setting used to retrieve a signing secret does not remember authorization.
Invalid signatures, stale timestamps and absent routes never persist a scope.
No arbitrary SQL interception or generic audit-log tenant switching is introduced.

Existing role checks and pooled connection reset hooks remain active. Context is
never stored as shared engine or pooled connection authorization state. No RLS
policy, database privilege, schema or public response contract is relaxed.

## Verification

Regressions exercise real SQLAlchemy transaction events, initial binding failure,
commit and rollback, authorized scope changes, and clearing across all session
teardown paths. Real PostgreSQL tests must demonstrate protected refreshes and
subsequent queries, worker services with internal commits, and isolation between
independent tenant sessions using the restricted application role.

## Consequences

Trusted binding is an explicit service boundary. New worker factories must adopt
the owned session lifecycle if they call services that open multiple transactions.
Raw transaction-local settings continue to expire normally at transaction end.
