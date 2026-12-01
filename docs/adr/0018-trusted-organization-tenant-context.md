# ADR-0018: Bind tenant context at trusted organization entry points

Date: November 30, 2026

Status: Accepted for approved audit stabilization; real-role verification is required.

## Context

The restricted application role exposed account registration failures that a
privileged database account concealed. Organization creation attempted to insert
an organization audit record without a tenant context. Registration also committed
the user before its organization was created, leaving partial accounts on failure.
Transaction-local context expires when a transaction commits.

## Decision

Organization creation binds its new, server-generated organization identifier
before creating tenant-scoped child and audit records. Its default transaction
behavior remains compatible with existing callers. Registration owns one commit
for the new user and organization, so audit or organization failures roll back the
account rather than returning an error after partially saving it.

Other identity entry points bind the target organization only after their existing
checks establish authority: invitation acceptance verifies its token and recipient,
and organization lifecycle actions verify the owner or administrator permission.
Generic audit logging cannot select an arbitrary tenant on a caller's behalf.

No RLS policy, database role, or bypass capability is relaxed. Application access
continues to require the restricted role defined in ADR-0015. No database migration
or API response contract changes are needed for this service correction.

## Verification

Focused regressions cover binding order, transaction boundaries and rollback on
audit failure. Real-service tests must use the restricted application role, exercise
registration and subsequent authenticated operations, and verify isolation across
two tenants. Mocked sessions or a superuser connection cannot establish completion.
The timestamped test manifests remain the authority for the current result.

## Consequences

Anonymous organization bootstrap is an explicit trusted service operation. It does
not acquire a request tenant from unverified input. Existing transaction boundaries
must continue to bind context before protected writes in each new transaction.
