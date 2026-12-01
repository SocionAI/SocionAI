# ADR-0020: Generate tenant-independent invoice identifiers

Date: November 30, 2026

Status: Accepted for approved audit stabilization; real-role verification is required.

## Context

The invoice number has a global uniqueness constraint. Counting invoices through
a tenant-scoped application session cannot provide a global counter: two tenants
can observe the same count, and concurrent requests can do so within one tenant.
Real-service tests reproduced duplicate invoice number failures during checkout.

## Decision

New invoice numbers include a full server-generated UUID component using existing
standard library support. Generation does not count or expose another tenant's
rows, elevate database access, or require a new service or schema migration.
The existing global uniqueness constraint remains the final database safeguard.

Existing invoice numbers are preserved. The public field remains a string; new
numbers are unique references rather than a promise of consecutive numbering.

## Verification

Tests cover independent and concurrent generation across tenant checkout paths,
preservation of existing invoice references, and compatibility with the existing
column limit. Real restricted-role checkout workflows must pass before this
finding can be marked resolved.
