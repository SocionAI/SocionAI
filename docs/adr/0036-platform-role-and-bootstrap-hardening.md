# ADR 0036 — Platform role and bootstrap hardening

- **Status** — Accepted for local implementation
- **Date** — 2026-12-30

## Decision

Require a recognized explicit platform role for administrator access. Restrict
role assignment to Super Admins and prohibit changes to the actor's own role.
Require an operator-provided bootstrap token, disabled by default, and serialize
initial administrator creation with a PostgreSQL transaction advisory lock.

Migration 0050 makes the previously effective Super Admin role explicit for
legacy administrator records with null roles. Unknown roles remain unchanged
and cannot access administrator endpoints.

## Consequences

Operators must review legacy administrator accounts before deployment and remove
the bootstrap secret after provisioning. Downgrade retains explicit roles to
avoid restoring ambiguous authorization or overwriting subsequent assignments.
The isolated DEV verifier uses a generated bootstrap token and disables request
throttling only for its private test stack.
