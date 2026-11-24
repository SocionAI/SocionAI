---
name: db-migration-guardian
description: Safeguards database integrity, enforces Alembic migration best practices, and prevents accidental data loss.
---

# Database Migration Guardian Skill

## Purpose
Enforces database change governance across PostgreSQL 16, SQLAlchemy 2.0, and Alembic.

## Critical Rules
1. **Never drop tables or columns in production without multi-stage migration.**
   - Stage 1: Add new column (nullable or with default).
   - Stage 2: Deploy code writing to both old and new columns.
   - Stage 3: Backfill historical data.
   - Stage 4: Deploy code reading exclusively from new column.
   - Stage 5: Remove old column in a separate, verified migration.
2. **Every migration file must implement both `upgrade()` and `downgrade()`.**
3. **Always ensure `tenant_id` foreign key and b-tree indexes are created for any tenant-scoped table.**
4. **Always enable PostgreSQL Row-Level Security on newly created tenant tables.**
