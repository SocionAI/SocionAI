"""Fix fail-open RLS, wrong GUC name, and missing NULLIF casts.

Revision ID: 20261230_0047
Revises: 20261228_0046
Create Date: 2026-12-30 01:55:00
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op

revision: str = "20261230_0047"
down_revision: str | Sequence[str] | None = "20261228_0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tables created with wrong GUC (`app.current_tenant_id`) in 0031, 0032, 0037-0041,
# plus missing NULLIF(..., '') before ::uuid casts in 0028, 0029, 0031, 0033-0036, 0041.
_ORG_ID_GUC_SQL_QUOTED = (
    "NULLIF(current_setting(''app.current_organization_id'', true), '''')::uuid"
)


def upgrade() -> None:
    # 1. Fix every existing `tenant_isolation_policy` on public tables that:
    #    - references the unset GUC `app.current_tenant_id` (including the fail-open
    #      `OR ... IS NULL` clause on `url_threat_analyses`), OR
    #    - casts `current_setting('app.current_organization_id', true)::uuid` without NULLIF.
    op.execute(
        text(
            f"""
            DO $$
            DECLARE
                pol record;
                col_name text;
                policy_sql text;
            BEGIN
                FOR pol IN
                    SELECT schemaname, tablename, policyname, qual
                    FROM pg_policies
                    WHERE schemaname = 'public'
                      AND policyname = 'tenant_isolation_policy'
                      AND (
                          qual LIKE '%app.current_tenant_id%'
                          OR (
                              qual LIKE '%app.current_organization_id%'
                              AND qual NOT LIKE '%NULLIF%'
                          )
                      )
                LOOP
                    SELECT c.column_name
                    INTO col_name
                    FROM information_schema.columns c
                    WHERE c.table_schema = pol.schemaname
                      AND c.table_name = pol.tablename
                      AND c.column_name IN ('organization_id', 'tenant_id')
                    ORDER BY CASE c.column_name WHEN 'organization_id' THEN 1 ELSE 2 END
                    LIMIT 1;

                    IF col_name IS NULL THEN
                        CONTINUE;
                    END IF;

                    EXECUTE format(
                        'DROP POLICY IF EXISTS %I ON %I.%I',
                        pol.policyname, pol.schemaname, pol.tablename
                    );
                    EXECUTE format(
                        'ALTER TABLE %I.%I ENABLE ROW LEVEL SECURITY',
                        pol.schemaname, pol.tablename
                    );
                    EXECUTE format(
                        'ALTER TABLE %I.%I FORCE ROW LEVEL SECURITY',
                        pol.schemaname, pol.tablename
                    );
                    policy_sql := format(
                        'CREATE POLICY %I ON %I.%I FOR ALL USING (%I = {_ORG_ID_GUC_SQL_QUOTED}) WITH CHECK (%I = {_ORG_ID_GUC_SQL_QUOTED})',
                        pol.policyname,
                        pol.schemaname,
                        pol.tablename,
                        col_name,
                        col_name
                    );
                    EXECUTE policy_sql;
                END LOOP;
            END $$;
            """
        )
    )


def downgrade() -> None:
    # Intentionally preserve the fail-closed `app.current_organization_id` RLS binding
    # rather than re-introducing the fail-open `url_threat_analyses` policy or broken
    # `app.current_tenant_id` GUC on downgrade. Revert only FORCE on 0031/0032/0037-0041
    # would weaken security; keep downgrade as a safe no-op for data isolation.
    pass
