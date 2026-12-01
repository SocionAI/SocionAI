# ADR-0015: Separate application and migration database roles

Date: November 30, 2026

Status: Accepted for approved audit stabilization; deployment remains gated.

## Context

PostgreSQL superusers and roles with BYPASSRLS can bypass tenant policies, even
when tables use FORCE ROW LEVEL SECURITY. The previous Compose definition passed
its bootstrap administrator identity to the API, worker and scheduler. Policy
flags alone therefore did not establish tenant isolation.

## Decision

Application connections must use a role without superuser or BYPASSRLS privileges.
API and background-process startup verify role safety, and pooled connection
checkout verifies the active and session identities. Missing or unreadable role
evidence fails closed. Tests must exercise refusal as well as safe connections.

Alembic accepts a separate `MIGRATION_DATABASE_URL`; QA and PROD require an
explicit migration connection. Compose confines the administrator URL to a
one-shot migration service, while runtime services use `APP_POSTGRES_USER` and
`APP_POSTGRES_PASSWORD`. The initialization script creates a restricted application
role and grants DML privileges on current and future public tables and sequences.
It runs only when PostgreSQL initializes a new data directory.

Existing databases and credentials are preserved. Before restarting an existing
installation, an operator must provision a separate restricted role, grant the
required DML privileges, and configure its application connection. Do not delete
or recreate an existing database volume to trigger initialization. The supplied
initialization script deliberately refuses an existing role rather than silently
changing its password or privileges. Migration credentials belong only in the
migration job, not in API or worker environment settings.

Isolated DEV integration tests create their own database and restricted role.
Passing mocked connection checks or inspecting RLS flags does not establish
successful real tenant workflows. Native mobile, remote deployment and provider
capabilities remain separate verification gates.

## Consequences

Old deployments using privileged application credentials will refuse startup
after this change until safely configured. No existing role, table or tenant data
is altered automatically. Runtime DDL privileges are intentionally absent.
