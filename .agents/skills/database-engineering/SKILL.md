---
name: database-engineering
description: Enforces PostgreSQL 16 schema design, SQLAlchemy 2.0 declarative models, Alembic zero-downtime migrations, Row-Level Security (RLS) multi-tenancy, and indexing standards.
---

# Database Engineering & Data Governance Skill

## Purpose
Governs all database schema design, migration lifecycles, Row-Level Security (RLS) enforcement, and connection pooling across PostgreSQL 16, SQLAlchemy 2.0, and Alembic.

## When to Use
- When creating or modifying database models in `apps/backend/app/modules/*/models/`.
- When generating, editing, or testing Alembic migrations (`apps/backend/alembic/`).
- When defining PostgreSQL Row-Level Security (RLS) policies or connection pooling hooks.
- When optimizing SQL queries, composite B-tree indexes, or table partitioning.

## When Not to Use
- For writing API route handlers (use `python-fastapi`).
- For high-level architectural domain partitioning (use `solution-architecture`).

## Required Documentation References
- [`docs/database/DATABASE_DESIGN.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATABASE_DESIGN.md)
- [`docs/database/DATA_DICTIONARY.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATA_DICTIONARY.md)
- [`docs/database/DATA_RETENTION.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATA_RETENTION.md)
- [`.agents/rules/security.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/security.md)

---

## Step-by-Step Database Engineering Workflow

```mermaid
flowchart TD
    REQ["Schema Change Requirement"] --> DESIGN["1. Design Normalized SQLAlchemy 2.0 Model (Mapped[...])"]
    DESIGN --> RLS_VERIFY["2. Enforce tenant_id & Row-Level Security (RLS) Policy"]
    RLS_VERIFY --> INDEX["3. Declare Foreign Keys & Composite B-Tree Indexes"]
    INDEX --> GEN_MIG["4. Generate Alembic Migration Script"]
    GEN_MIG --> SAFE_VERIFY["5. Verify Expand-and-Contract Safety (Zero Data Loss)"]
    SAFE_VERIFY --> TEST_CYCLE["6. Execute Migration Upgrade & Downgrade Cycle"]
    TEST_CYCLE --> DOC_SYNC["7. Sync docs/database/DATA_DICTIONARY.md"]
```

### Critical Database Engineering Laws
1. **Mandatory Expand-and-Contract Migrations:** Never alter column types or drop tables in a single step. All schema updates must support zero-downtime rolling deployments.
2. **Every Migration Must Have a Working Downgrade:** `alembic upgrade head` followed by `alembic downgrade -1` must execute cleanly without data corruption.
3. **Mandatory Row-Level Security (RLS):**
   ```sql
   ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;
   ALTER TABLE <table_name> FORCE ROW LEVEL SECURITY;
   CREATE POLICY tenant_isolation_policy ON <table_name>
       FOR ALL USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid);
   ```
4. **Connection Pool Sanitization:** Ensure connection checkout/checkin lifecycle hooks execute `DISCARD ALL` to prevent dirty `app.current_tenant_id` session settings across recycled pool connections.
5. **Zero Data Loss Prohibition:** Never execute unconstrained `DELETE`, `DROP TABLE`, or `TRUNCATE` in migrations.
6. **Pagination & Filtering Index Discipline:** Every tenant-scoped paginated table must index `(organization_id, created_at DESC)` alongside selective status/foreign-key indexes so `COUNT(*)` and keyset/offset sorting stay index-backed at scale.
7. **Credential & OTP Challenge Hashing:** Never add plaintext OTP or token columns; OTP challenges must store `otp_hash` (`VARCHAR(128)`), `expires_at`, `attempts_count`, `max_attempts`, and `consumed_at`.

## Testing & Verification Commands
- Generate migration: `uv run alembic revision --autogenerate -m "description"`
- Apply migration: `uv run alembic upgrade head`
- Rollback migration: `uv run alembic downgrade -1`
