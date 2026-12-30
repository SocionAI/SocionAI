"""SEC-008 database-enforced audit-log immutability and restricted retention purge.

Revision ID: 20261226_0043
Revises: 20261226_0042
Create Date: 2026-12-26 16:50:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261226_0043"
down_revision: Union[str, Sequence[str], None] = "20261226_0042"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ORG_SCOPED_AUDIT_TABLES: tuple[str, ...] = (
    "organization_audit_logs",
    "ai_audit_logs",
    "publishing_audit_logs",
    "approval_audit_logs",
    "analytics_audit_logs",
    "seo_audit_logs",
)

ALL_AUDIT_TABLES: tuple[str, ...] = (
    *ORG_SCOPED_AUDIT_TABLES,
    "platform_ops_audit_logs",
)


def upgrade() -> None:
    # 1. Create restricted roles:
    #    - socion_audit_purge_owner: NOLOGIN NOSUPERUSER BYPASSRLS (owns guard + purge fn only)
    #    - socion_audit_retention: NOLOGIN NOSUPERUSER NOBYPASSRLS (capability role)
    #    - socionai_audit_retention_svc: LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT (retention job principal)
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'socion_audit_purge_owner') THEN
                    CREATE ROLE socion_audit_purge_owner
                        NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION NOINHERIT;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'socion_audit_retention') THEN
                    CREATE ROLE socion_audit_retention
                        NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION NOINHERIT;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'socionai_audit_retention_svc') THEN
                    CREATE ROLE socionai_audit_retention_svc
                        LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION NOINHERIT;
                END IF;
            END
            $$;
            """
        )
    )
    op.execute(sa.text("GRANT socion_audit_retention TO socionai_audit_retention_svc;"))

    # 2. Private guard schema & table owned by socion_audit_purge_owner
    op.execute(
        sa.text(
            "CREATE SCHEMA IF NOT EXISTS audit_internal AUTHORIZATION socion_audit_purge_owner;"
        )
    )
    op.execute(sa.text("REVOKE ALL ON SCHEMA audit_internal FROM PUBLIC;"))
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'socionai_app') THEN
                    REVOKE ALL ON SCHEMA audit_internal FROM socionai_app;
                END IF;
            END
            $$;
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE TABLE IF NOT EXISTS audit_internal.purge_execution_guard (
                txid xid8 PRIMARY KEY,
                fn_oid oid NOT NULL,
                target_table regclass NOT NULL,
                cutoff timestamptz NOT NULL,
                authorized_at timestamptz NOT NULL DEFAULT clock_timestamp()
            );
            """
        )
    )
    op.execute(
        sa.text(
            "ALTER TABLE audit_internal.purge_execution_guard OWNER TO socion_audit_purge_owner;"
        )
    )
    op.execute(sa.text("REVOKE ALL ON TABLE audit_internal.purge_execution_guard FROM PUBLIC;"))

    # Snapshot exact pre-0043 table grants so downgrade() restores the exact pre-migration state
    op.execute(
        sa.text(
            """
            CREATE TABLE IF NOT EXISTS audit_internal.pre_0043_table_grants (
                table_name text NOT NULL,
                grantee text NOT NULL,
                privilege_type text NOT NULL,
                is_grantable text NOT NULL,
                PRIMARY KEY (table_name, grantee, privilege_type)
            );
            """
        )
    )
    op.execute(
        sa.text(
            "ALTER TABLE audit_internal.pre_0043_table_grants OWNER TO socion_audit_purge_owner;"
        )
    )
    op.execute(sa.text("REVOKE ALL ON TABLE audit_internal.pre_0043_table_grants FROM PUBLIC;"))
    op.execute(
        sa.text(
            """
            INSERT INTO audit_internal.pre_0043_table_grants (table_name, grantee, privilege_type, is_grantable)
            SELECT table_name, grantee, privilege_type, is_grantable
            FROM information_schema.role_table_grants
            WHERE table_schema = 'public'
              AND table_name = ANY(ARRAY[
                  'organization_audit_logs',
                  'ai_audit_logs',
                  'publishing_audit_logs',
                  'approval_audit_logs',
                  'analytics_audit_logs',
                  'seo_audit_logs',
                  'platform_ops_audit_logs'
              ])
              AND privilege_type IN ('UPDATE', 'DELETE', 'TRUNCATE')
              AND grantee <> grantor
            ON CONFLICT (table_name, grantee, privilege_type) DO NOTHING;
            """
        )
    )

    # 3. Privilege isolation on all 7 audit tables
    op.execute(sa.text("GRANT USAGE ON SCHEMA public TO socion_audit_purge_owner;"))
    for table_name in ALL_AUDIT_TABLES:
        op.execute(
            sa.text(
                f"REVOKE UPDATE, DELETE, TRUNCATE ON TABLE public.{table_name} "
                "FROM PUBLIC, socion_audit_retention, socionai_audit_retention_svc;"
            )
        )
        op.execute(
            sa.text(
                f"GRANT SELECT, DELETE ON TABLE public.{table_name} TO socion_audit_purge_owner;"
            )
        )
        op.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'socionai_app') THEN
                        REVOKE UPDATE, DELETE, TRUNCATE ON TABLE public.{table_name} FROM socionai_app;
                    END IF;
                END
                $$;
                """
            )
        )

    # 4. Trigger functions: unconditional UPDATE & TRUNCATE block
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.prevent_audit_log_update()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION 'Audit logs are append-only: UPDATE is prohibited on %', TG_TABLE_NAME
                    USING ERRCODE = '55000';
            END;
            $$;
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.prevent_audit_log_truncate()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION 'Audit logs are append-only: TRUNCATE is prohibited on %', TG_TABLE_NAME
                    USING ERRCODE = '55000';
            END;
            $$;
            """
        )
    )

    # 5. SECURITY DEFINER retention purge function owned by socion_audit_purge_owner
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION public.purge_expired_audit_logs(
                p_table_name text,
                p_cutoff timestamptz,
                p_organization_id uuid DEFAULT NULL
            )
            RETURNS bigint
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, audit_internal, public
            AS $$
            DECLARE
                v_target_regclass regclass;
                v_fn_oid oid;
                v_deleted bigint := 0;
            BEGIN
                IF p_cutoff IS NULL OR p_cutoff > (now() - interval '30 days') THEN
                    RAISE EXCEPTION 'Invalid retention cutoff: must be non-null and at least 30 days in the past'
                        USING ERRCODE = '22023';
                END IF;

                CASE p_table_name
                    WHEN 'organization_audit_logs' THEN
                        v_target_regclass := 'public.organization_audit_logs'::regclass;
                    WHEN 'ai_audit_logs' THEN
                        v_target_regclass := 'public.ai_audit_logs'::regclass;
                    WHEN 'publishing_audit_logs' THEN
                        v_target_regclass := 'public.publishing_audit_logs'::regclass;
                    WHEN 'approval_audit_logs' THEN
                        v_target_regclass := 'public.approval_audit_logs'::regclass;
                    WHEN 'analytics_audit_logs' THEN
                        v_target_regclass := 'public.analytics_audit_logs'::regclass;
                    WHEN 'seo_audit_logs' THEN
                        v_target_regclass := 'public.seo_audit_logs'::regclass;
                    WHEN 'platform_ops_audit_logs' THEN
                        IF p_organization_id IS NOT NULL THEN
                            RAISE EXCEPTION 'platform_ops_audit_logs is platform-scoped and does not accept p_organization_id'
                                USING ERRCODE = '22023';
                        END IF;
                        v_target_regclass := 'public.platform_ops_audit_logs'::regclass;
                    ELSE
                        RAISE EXCEPTION 'Unsupported audit table: %', coalesce(p_table_name, '<null>')
                            USING ERRCODE = '22023';
                END CASE;

                v_fn_oid := 'public.purge_expired_audit_logs(text, timestamptz, uuid)'::regprocedure::oid;

                INSERT INTO audit_internal.purge_execution_guard (txid, fn_oid, target_table, cutoff)
                VALUES (pg_current_xact_id(), v_fn_oid, v_target_regclass, p_cutoff)
                ON CONFLICT (txid) DO UPDATE
                    SET fn_oid = EXCLUDED.fn_oid,
                        target_table = EXCLUDED.target_table,
                        cutoff = EXCLUDED.cutoff,
                        authorized_at = clock_timestamp();

                BEGIN
                    CASE p_table_name
                        WHEN 'organization_audit_logs' THEN
                            DELETE FROM public.organization_audit_logs
                            WHERE created_at < p_cutoff
                              AND (p_organization_id IS NULL OR organization_id = p_organization_id);
                        WHEN 'ai_audit_logs' THEN
                            DELETE FROM public.ai_audit_logs
                            WHERE created_at < p_cutoff
                              AND (p_organization_id IS NULL OR organization_id = p_organization_id);
                        WHEN 'publishing_audit_logs' THEN
                            DELETE FROM public.publishing_audit_logs
                            WHERE created_at < p_cutoff
                              AND (p_organization_id IS NULL OR organization_id = p_organization_id);
                        WHEN 'approval_audit_logs' THEN
                            DELETE FROM public.approval_audit_logs
                            WHERE created_at < p_cutoff
                              AND (p_organization_id IS NULL OR organization_id = p_organization_id);
                        WHEN 'analytics_audit_logs' THEN
                            DELETE FROM public.analytics_audit_logs
                            WHERE created_at < p_cutoff
                              AND (p_organization_id IS NULL OR organization_id = p_organization_id);
                        WHEN 'seo_audit_logs' THEN
                            DELETE FROM public.seo_audit_logs
                            WHERE created_at < p_cutoff
                              AND (p_organization_id IS NULL OR organization_id = p_organization_id);
                        WHEN 'platform_ops_audit_logs' THEN
                            DELETE FROM public.platform_ops_audit_logs
                            WHERE created_at < p_cutoff;
                    END CASE;

                    GET DIAGNOSTICS v_deleted = ROW_COUNT;
                EXCEPTION WHEN OTHERS THEN
                    DELETE FROM audit_internal.purge_execution_guard WHERE txid = pg_current_xact_id();
                    RAISE;
                END;

                DELETE FROM audit_internal.purge_execution_guard WHERE txid = pg_current_xact_id();
                RETURN v_deleted;
            END;
            $$;
            """
        )
    )
    op.execute(
        sa.text(
            "ALTER FUNCTION public.purge_expired_audit_logs(text, timestamptz, uuid) OWNER TO socion_audit_purge_owner;"
        )
    )
    op.execute(
        sa.text(
            "REVOKE ALL ON FUNCTION public.purge_expired_audit_logs(text, timestamptz, uuid) FROM PUBLIC;"
        )
    )
    op.execute(
        sa.text(
            "GRANT EXECUTE ON FUNCTION public.purge_expired_audit_logs(text, timestamptz, uuid) TO socion_audit_retention;"
        )
    )
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'socionai_app') THEN
                    REVOKE ALL ON FUNCTION public.purge_expired_audit_logs(text, timestamptz, uuid) FROM socionai_app;
                END IF;
            END
            $$;
            """
        )
    )

    # 6. Trigger function verifying BOTH session_user membership AND active purge_execution_guard row
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE FUNCTION audit_internal.enforce_audit_log_delete_policy()
            RETURNS trigger
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = pg_catalog, audit_internal, public
            AS $$
            DECLARE
                v_fn_oid oid;
            BEGIN
                v_fn_oid := 'public.purge_expired_audit_logs(text, timestamptz, uuid)'::regprocedure::oid;

                IF NOT pg_has_role(session_user, 'socion_audit_retention', 'MEMBER') THEN
                    RAISE EXCEPTION 'Audit logs are append-only: DELETE requires authorized retention role on %', TG_TABLE_NAME
                        USING ERRCODE = '55000';
                END IF;

                IF NOT EXISTS (
                    SELECT 1
                    FROM audit_internal.purge_execution_guard g
                    WHERE g.txid = pg_current_xact_id()
                      AND g.fn_oid = v_fn_oid
                      AND g.target_table = TG_RELID
                ) THEN
                    RAISE EXCEPTION 'Audit logs are append-only: DELETE permitted only via public.purge_expired_audit_logs on %', TG_TABLE_NAME
                        USING ERRCODE = '55000';
                END IF;

                RETURN OLD;
            END;
            $$;
            """
        )
    )
    op.execute(
        sa.text(
            "ALTER FUNCTION audit_internal.enforce_audit_log_delete_policy() OWNER TO socion_audit_purge_owner;"
        )
    )
    op.execute(
        sa.text(
            "REVOKE ALL ON FUNCTION audit_internal.enforce_audit_log_delete_policy() FROM PUBLIC;"
        )
    )

    # 7. Attach triggers to all 7 audit tables
    for table_name in ALL_AUDIT_TABLES:
        op.execute(
            sa.text(
                f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_update ON public.{table_name};"
            )
        )
        op.execute(
            sa.text(
                f"CREATE TRIGGER trg_{table_name}_prevent_update "
                f"BEFORE UPDATE ON public.{table_name} "
                "FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_log_update();"
            )
        )
        op.execute(
            sa.text(
                f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_truncate ON public.{table_name};"
            )
        )
        op.execute(
            sa.text(
                f"CREATE TRIGGER trg_{table_name}_prevent_truncate "
                f"BEFORE TRUNCATE ON public.{table_name} "
                "FOR EACH STATEMENT EXECUTE FUNCTION public.prevent_audit_log_truncate();"
            )
        )
        op.execute(
            sa.text(
                f"DROP TRIGGER IF EXISTS trg_{table_name}_enforce_delete ON public.{table_name};"
            )
        )
        op.execute(
            sa.text(
                f"CREATE TRIGGER trg_{table_name}_enforce_delete "
                f"BEFORE DELETE ON public.{table_name} "
                "FOR EACH ROW EXECUTE FUNCTION audit_internal.enforce_audit_log_delete_policy();"
            )
        )


def downgrade() -> None:
    for table_name in ALL_AUDIT_TABLES:
        op.execute(
            sa.text(
                f"DROP TRIGGER IF EXISTS trg_{table_name}_enforce_delete ON public.{table_name};"
            )
        )
        op.execute(
            sa.text(
                f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_truncate ON public.{table_name};"
            )
        )
        op.execute(
            sa.text(
                f"DROP TRIGGER IF EXISTS trg_{table_name}_prevent_update ON public.{table_name};"
            )
        )
        op.execute(
            sa.text(
                f"REVOKE SELECT, DELETE ON TABLE public.{table_name} FROM socion_audit_purge_owner;"
            )
        )

    # Restore ONLY the exact UPDATE/DELETE/TRUNCATE grants captured prior to migration 0043
    op.execute(
        sa.text(
            """
            DO $$
            DECLARE
                rec record;
            BEGIN
                IF to_regclass('audit_internal.pre_0043_table_grants') IS NOT NULL THEN
                    FOR rec IN
                        SELECT table_name, grantee, privilege_type, is_grantable
                        FROM audit_internal.pre_0043_table_grants
                    LOOP
                        IF rec.grantee = 'PUBLIC' THEN
                            EXECUTE format(
                                'GRANT %s ON TABLE public.%I TO PUBLIC%s',
                                rec.privilege_type,
                                rec.table_name,
                                CASE WHEN rec.is_grantable = 'YES' THEN ' WITH GRANT OPTION' ELSE '' END
                            );
                        ELSIF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = rec.grantee) THEN
                            EXECUTE format(
                                'GRANT %s ON TABLE public.%I TO %I%s',
                                rec.privilege_type,
                                rec.table_name,
                                rec.grantee,
                                CASE WHEN rec.is_grantable = 'YES' THEN ' WITH GRANT OPTION' ELSE '' END
                            );
                        END IF;
                    END LOOP;
                END IF;
            END
            $$;
            """
        )
    )

    op.execute(sa.text("DROP FUNCTION IF EXISTS audit_internal.enforce_audit_log_delete_policy();"))
    op.execute(
        sa.text("DROP FUNCTION IF EXISTS public.purge_expired_audit_logs(text, timestamptz, uuid);")
    )
    op.execute(sa.text("DROP FUNCTION IF EXISTS public.prevent_audit_log_truncate();"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS public.prevent_audit_log_update();"))
    op.execute(sa.text("DROP TABLE IF EXISTS audit_internal.pre_0043_table_grants;"))
    op.execute(sa.text("DROP TABLE IF EXISTS audit_internal.purge_execution_guard;"))
    op.execute(sa.text("DROP SCHEMA IF EXISTS audit_internal;"))
