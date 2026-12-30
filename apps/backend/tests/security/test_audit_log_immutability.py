"""SEC-008 disposable PostgreSQL 16 security verification suite.

Spins up an isolated ephemeral pgvector/pgvector:pg16 container on an
ephemeral port (never touching shared DEV/QA/PROD), runs real Alembic
migrations (upgrade -> downgrade -> re-upgrade), and verifies:
- Role privileges, NOINHERIT, NOSUPERUSER, and credential separation
- Direct DELETE / UPDATE / TRUNCATE rejection for socionai_app and retention roles
- Function-specific guard enforcement against other SECURITY DEFINER functions
- FORCE ROW LEVEL SECURITY multi-tenant scoped & global retention behavior
- Invalid/future/non-expired cutoff rejection and guard cleanup
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import asyncpg
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
ORG_SCOPED_AUDIT_TABLES = (
    "organization_audit_logs",
    "ai_audit_logs",
    "publishing_audit_logs",
    "approval_audit_logs",
    "analytics_audit_logs",
    "seo_audit_logs",
)
ALL_AUDIT_TABLES = (
    *ORG_SCOPED_AUDIT_TABLES,
    "platform_ops_audit_logs",
)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_postgres(container_name: str, user: str, db: str, timeout_s: float = 45.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        res = subprocess.run(
            [
                "docker",
                "exec",
                container_name,
                "pg_isready",
                "-h",
                "127.0.0.1",
                "-U",
                user,
                "-d",
                db,
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            return
        time.sleep(0.5)
    raise RuntimeError(
        f"Disposable Postgres container {container_name} did not become ready in {timeout_s}s"
    )


@pytest.fixture(scope="module")
def disposable_pg16() -> dict[str, str | int]:
    port = _find_free_port()
    container_name = f"sec008_disposable_pg16_{uuid.uuid4().hex[:8]}"
    pg_password = "disp_pg_owner_secret"
    app_password = "disp_socionai_app_secret"
    ret_password = "disp_ret_svc_secret"
    db_name = "sec008_disposable"

    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            container_name,
            "-e",
            "POSTGRES_USER=postgres",
            "-e",
            f"POSTGRES_PASSWORD={pg_password}",
            "-e",
            f"POSTGRES_DB={db_name}",
            "-p",
            f"127.0.0.1:{port}:5432",
            "pgvector/pgvector:pg16",
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    try:
        _wait_for_postgres(container_name, "postgres", db_name)

        # Bootstrap socionai_app with the exact non-privileged grants from init-app-role.sh
        bootstrap_sql = f"""
        CREATE ROLE socionai_app WITH LOGIN PASSWORD '{app_password}'
            NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION;
        GRANT CONNECT ON DATABASE {db_name} TO socionai_app;
        GRANT USAGE ON SCHEMA public TO socionai_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO socionai_app;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO socionai_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO socionai_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT USAGE, SELECT ON SEQUENCES TO socionai_app;
        """
        subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                container_name,
                "psql",
                "-U",
                "postgres",
                "-d",
                db_name,
                "-v",
                "ON_ERROR_STOP=1",
            ],
            input=bootstrap_sql,
            check=True,
            capture_output=True,
            text=True,
        )

        # Run full Alembic upgrade to head (including 20261226_0043) against disposable DB only
        sync_dsn = f"postgresql://postgres:{pg_password}@127.0.0.1:{port}/{db_name}"
        async_dsn = f"postgresql+asyncpg://postgres:{pg_password}@127.0.0.1:{port}/{db_name}"
        env = os.environ.copy()
        env["DATABASE_URL"] = async_dsn
        env["DATABASE_URL_SYNC"] = sync_dsn
        env["MIGRATION_DATABASE_URL"] = async_dsn

        alembic_res = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(BACKEND_DIR),
            env=env,
            capture_output=True,
            text=True,
        )
        assert alembic_res.returncode == 0, (
            f"Alembic upgrade head failed:\n{alembic_res.stdout}\n{alembic_res.stderr}"
        )

        # Set test password on socionai_audit_retention_svc inside the disposable DB only
        subprocess.run(
            [
                "docker",
                "exec",
                container_name,
                "psql",
                "-U",
                "postgres",
                "-d",
                db_name,
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                f"ALTER ROLE socionai_audit_retention_svc WITH PASSWORD '{ret_password}';",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        yield {
            "container": container_name,
            "host": "127.0.0.1",
            "port": port,
            "db": db_name,
            "pg_password": pg_password,
            "app_password": app_password,
            "ret_password": ret_password,
        }
    finally:
        subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, text=True)


@pytest.mark.asyncio
async def test_sec008_roles_rls_immutability_and_retention(
    disposable_pg16: dict[str, str | int],
) -> None:
    host = str(disposable_pg16["host"])
    port = int(disposable_pg16["port"])
    db = str(disposable_pg16["db"])
    pg_pw = str(disposable_pg16["pg_password"])
    app_pw = str(disposable_pg16["app_password"])
    ret_pw = str(disposable_pg16["ret_password"])

    owner_conn = await asyncpg.connect(
        host=host, port=port, user="postgres", password=pg_pw, database=db
    )
    app_conn = await asyncpg.connect(
        host=host, port=port, user="socionai_app", password=app_pw, database=db
    )
    ret_conn = await asyncpg.connect(
        host=host, port=port, user="socionai_audit_retention_svc", password=ret_pw, database=db
    )

    try:
        # 1. Verify role attributes and FORCE RLS on all 7 audit tables
        roles = await owner_conn.fetch(
            """
            SELECT rolname, rolsuper, rolbypassrls, rolcanlogin, rolinherit, rolcreaterole
            FROM pg_roles
            WHERE rolname IN ('socion_audit_purge_owner', 'socion_audit_retention', 'socionai_audit_retention_svc', 'socionai_app')
            ORDER BY rolname
            """
        )
        role_map = {r["rolname"]: dict(r) for r in roles}
        assert role_map["socion_audit_purge_owner"]["rolsuper"] is False
        assert role_map["socion_audit_purge_owner"]["rolbypassrls"] is True
        assert role_map["socion_audit_purge_owner"]["rolcanlogin"] is False
        assert role_map["socion_audit_retention"]["rolsuper"] is False
        assert role_map["socion_audit_retention"]["rolbypassrls"] is False
        assert role_map["socion_audit_retention"]["rolcanlogin"] is False
        assert role_map["socionai_audit_retention_svc"]["rolsuper"] is False
        assert role_map["socionai_audit_retention_svc"]["rolbypassrls"] is False
        assert role_map["socionai_audit_retention_svc"]["rolcanlogin"] is True
        assert role_map["socionai_audit_retention_svc"]["rolinherit"] is False
        assert role_map["socionai_app"]["rolsuper"] is False
        assert role_map["socionai_app"]["rolbypassrls"] is False
        assert role_map["socionai_app"]["rolcreaterole"] is False

        rls_rows = await owner_conn.fetch(
            """
            SELECT relname, relrowsecurity, relforcerowsecurity
            FROM pg_class
            WHERE relnamespace = 'public'::regnamespace
              AND relname = ANY($1::text[])
            """,
            list(ORG_SCOPED_AUDIT_TABLES),
        )
        assert len(rls_rows) == 6
        for row in rls_rows:
            assert row["relrowsecurity"] is True, (
                f"{row['relname']} missing ENABLE ROW LEVEL SECURITY"
            )
            assert row["relforcerowsecurity"] is True, (
                f"{row['relname']} missing FORCE ROW LEVEL SECURITY"
            )

        # 1b. Verify socion_audit_purge_owner does NOT own any audit table and has NO UPDATE/TRUNCATE/INSERT
        owners = await owner_conn.fetch(
            """
            SELECT c.relname, r.rolname AS owner_name
            FROM pg_class c
            JOIN pg_roles r ON r.oid = c.relowner
            WHERE c.relnamespace = 'public'::regnamespace
              AND c.relname = ANY($1::text[])
            """,
            list(ALL_AUDIT_TABLES),
        )
        assert len(owners) == 7
        for row in owners:
            assert row["owner_name"] != "socion_audit_purge_owner"

        post_grants = await owner_conn.fetch(
            """
            SELECT table_name, grantee, privilege_type
            FROM information_schema.role_table_grants
            WHERE table_schema = 'public'
              AND table_name = ANY($1::text[])
              AND privilege_type IN ('UPDATE', 'DELETE', 'TRUNCATE')
              AND grantee IN ('PUBLIC', 'socionai_app', 'socion_audit_retention', 'socionai_audit_retention_svc')
            """,
            list(ALL_AUDIT_TABLES),
        )
        assert post_grants == []

        # 2. Seed two organizations and expired (60d) + non-expired (5d) audit rows via socionai_app
        org_a = uuid.uuid4()
        org_b = uuid.uuid4()
        now = datetime.now(timezone.utc)
        expired_ts = now - timedelta(days=60)
        recent_ts = now - timedelta(days=5)

        # socionai_app INSERT & SELECT with tenant context (verifies normal app behavior + RLS isolation)
        async with app_conn.transaction():
            await app_conn.execute(
                "SELECT set_config('app.current_organization_id', $1, true)", str(org_a)
            )
            exp_a_id = uuid.uuid4()
            rec_a_id = uuid.uuid4()
            await app_conn.execute(
                """
                INSERT INTO organization_audit_logs (id, organization_id, action, resource_type, payload, created_at)
                VALUES ($1, $2, 'org.test.expired', 'organization', '{}'::jsonb, $3),
                       ($4, $2, 'org.test.recent', 'organization', '{}'::jsonb, $5)
                """,
                exp_a_id,
                org_a,
                expired_ts,
                rec_a_id,
                recent_ts,
            )
            visible_a = await app_conn.fetchval("SELECT count(*) FROM organization_audit_logs")
            assert visible_a == 2

        async with app_conn.transaction():
            await app_conn.execute(
                "SELECT set_config('app.current_organization_id', $1, true)", str(org_b)
            )
            exp_b_id = uuid.uuid4()
            rec_b_id = uuid.uuid4()
            await app_conn.execute(
                """
                INSERT INTO organization_audit_logs (id, organization_id, action, resource_type, payload, created_at)
                VALUES ($1, $2, 'org.test.expired', 'organization', '{}'::jsonb, $3),
                       ($4, $2, 'org.test.recent', 'organization', '{}'::jsonb, $5)
                """,
                exp_b_id,
                org_b,
                expired_ts,
                rec_b_id,
                recent_ts,
            )
            visible_b = await app_conn.fetchval("SELECT count(*) FROM organization_audit_logs")
            assert visible_b == 2

        # Seed platform_ops_audit_logs (1 expired, 1 recent)
        plat_exp_id = uuid.uuid4()
        plat_rec_id = uuid.uuid4()
        await owner_conn.execute(
            """
            INSERT INTO platform_ops_audit_logs (id, environment_key, action, resource_type, details_json, created_at)
            VALUES ($1, 'dev', 'ops.expired', 'deployment', '{}'::jsonb, $2),
                   ($3, 'dev', 'ops.recent', 'deployment', '{}'::jsonb, $4)
            """,
            plat_exp_id,
            expired_ts,
            plat_rec_id,
            recent_ts,
        )

        # 3. Direct DELETE / UPDATE / TRUNCATE blocked for socionai_app
        async with app_conn.transaction():
            await app_conn.execute(
                "SELECT set_config('app.current_organization_id', $1, true)", str(org_a)
            )
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await app_conn.execute(
                    "DELETE FROM organization_audit_logs WHERE id = $1", exp_a_id
                )

        async with app_conn.transaction():
            await app_conn.execute(
                "SELECT set_config('app.current_organization_id', $1, true)", str(org_a)
            )
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await app_conn.execute(
                    "UPDATE organization_audit_logs SET action = 'tampered' WHERE id = $1", exp_a_id
                )

        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute("TRUNCATE TABLE organization_audit_logs")

        # 4. Direct DELETE blocked for socionai_audit_retention_svc (both before and after SET ROLE socion_audit_retention)
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await ret_conn.execute("DELETE FROM organization_audit_logs WHERE id = $1", exp_a_id)

        async with ret_conn.transaction():
            await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
            with pytest.raises(asyncpg.InsufficientPrivilegeError):
                await ret_conn.execute(
                    "DELETE FROM organization_audit_logs WHERE id = $1", exp_a_id
                )

        # 5. Calling purge_expired_audit_logs as socionai_app blocked; role escalation & guard table blocked
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute(
                "SELECT public.purge_expired_audit_logs('organization_audit_logs', $1)",
                now - timedelta(days=30),
            )
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute("SET ROLE socion_audit_retention")
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute("SET ROLE socion_audit_purge_owner")
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute("GRANT socion_audit_retention TO socionai_app")
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute(
                "ALTER TABLE organization_audit_logs DISABLE TRIGGER trg_organization_audit_logs_enforce_delete"
            )
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app_conn.execute("SELECT * FROM audit_internal.purge_execution_guard")
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await ret_conn.execute("SELECT * FROM audit_internal.purge_execution_guard")

        # 6. Bypass attempt via another SECURITY DEFINER function owned by postgres must fail with SQLSTATE 55000
        await owner_conn.execute(
            """
            CREATE OR REPLACE FUNCTION public.rogue_other_definer_delete(p_id uuid)
            RETURNS void
            LANGUAGE plpgsql
            SECURITY DEFINER
            AS $$
            BEGIN
                DELETE FROM public.organization_audit_logs WHERE id = p_id;
            END;
            $$;
            GRANT EXECUTE ON FUNCTION public.rogue_other_definer_delete(uuid) TO socion_audit_retention;
            """
        )
        async with ret_conn.transaction():
            await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
            with pytest.raises(asyncpg.ObjectNotInPrerequisiteStateError) as exc_info:
                await ret_conn.execute("SELECT public.rogue_other_definer_delete($1)", exp_a_id)
            assert exc_info.value.sqlstate == "55000"
        await owner_conn.execute("DROP FUNCTION public.rogue_other_definer_delete(uuid)")

        # 7. Invalid / future / non-expired retention cutoffs and unsupported table names rejected (SQLSTATE 22023)
        for bad_cutoff in (None, now + timedelta(days=1), now - timedelta(days=5)):
            async with ret_conn.transaction():
                await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
                with pytest.raises(asyncpg.InvalidParameterValueError) as bad_exc:
                    await ret_conn.execute(
                        "SELECT public.purge_expired_audit_logs('organization_audit_logs', $1)",
                        bad_cutoff,
                    )
                assert bad_exc.value.sqlstate == "22023"

        async with ret_conn.transaction():
            await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
            with pytest.raises(asyncpg.InvalidParameterValueError):
                await ret_conn.execute(
                    "SELECT public.purge_expired_audit_logs('users', $1)",
                    now - timedelta(days=30),
                )

        async with ret_conn.transaction():
            await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
            with pytest.raises(asyncpg.InvalidParameterValueError):
                await ret_conn.execute(
                    "SELECT public.purge_expired_audit_logs('platform_ops_audit_logs', $1, $2)",
                    now - timedelta(days=30),
                    org_a,
                )

        # 8. Tenant-scoped retention purge (Org A only) deletes ONLY Org A's expired row
        async with ret_conn.transaction():
            await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
            deleted_a = await ret_conn.fetchval(
                "SELECT public.purge_expired_audit_logs('organization_audit_logs', $1, $2)",
                now - timedelta(days=30),
                org_a,
            )
            assert deleted_a == 1

        remaining_ids = {
            r["id"] for r in await owner_conn.fetch("SELECT id FROM organization_audit_logs")
        }
        assert remaining_ids == {rec_a_id, exp_b_id, rec_b_id}

        # 9. Global cross-tenant retention purge across FORCE RLS deletes Org B's expired row + expired platform_ops row
        async with ret_conn.transaction():
            await ret_conn.execute("SET LOCAL ROLE socion_audit_retention")
            deleted_global = await ret_conn.fetchval(
                "SELECT public.purge_expired_audit_logs('organization_audit_logs', $1, NULL)",
                now - timedelta(days=30),
            )
            assert deleted_global == 1
            deleted_plat = await ret_conn.fetchval(
                "SELECT public.purge_expired_audit_logs('platform_ops_audit_logs', $1, NULL)",
                now - timedelta(days=30),
            )
            assert deleted_plat == 1

        remaining_ids_after_global = {
            r["id"] for r in await owner_conn.fetch("SELECT id FROM organization_audit_logs")
        }
        assert remaining_ids_after_global == {rec_a_id, rec_b_id}
        remaining_plat = {
            r["id"] for r in await owner_conn.fetch("SELECT id FROM platform_ops_audit_logs")
        }
        assert remaining_plat == {plat_rec_id}

        # Guard table must be empty after purge completion
        guard_count = await owner_conn.fetchval(
            "SELECT count(*) FROM audit_internal.purge_execution_guard"
        )
        assert guard_count == 0
    finally:
        await app_conn.close()
        await ret_conn.close()
        await owner_conn.close()


def test_sec008_alembic_downgrade_and_reupgrade(disposable_pg16: dict[str, str | int]) -> None:
    port = int(disposable_pg16["port"])
    db = str(disposable_pg16["db"])
    pg_pw = str(disposable_pg16["pg_password"])
    container_name = str(disposable_pg16["container"])

    sync_dsn = f"postgresql://postgres:{pg_pw}@127.0.0.1:{port}/{db}"
    async_dsn = f"postgresql+asyncpg://postgres:{pg_pw}@127.0.0.1:{port}/{db}"
    env = os.environ.copy()
    env["DATABASE_URL"] = async_dsn
    env["DATABASE_URL_SYNC"] = sync_dsn
    env["MIGRATION_DATABASE_URL"] = async_dsn

    down_res = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "20261226_0042"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    assert down_res.returncode == 0, (
        f"Alembic downgrade failed:\n{down_res.stdout}\n{down_res.stderr}"
    )

    # Verify socionai_app pre-0043 SELECT/INSERT/UPDATE/DELETE grants were restored without expanding privileges
    restored_grants = subprocess.run(
        [
            "docker",
            "exec",
            container_name,
            "psql",
            "-U",
            "postgres",
            "-d",
            db,
            "-tAc",
            "SELECT count(*) FROM information_schema.role_table_grants "
            "WHERE table_schema='public' AND table_name='organization_audit_logs' "
            "AND grantee='socionai_app' AND privilege_type IN ('SELECT','INSERT','UPDATE','DELETE');",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert int(restored_grants.stdout.strip()) == 4

    # Verify audit rows survived downgrade untouched
    count_res = subprocess.run(
        [
            "docker",
            "exec",
            container_name,
            "psql",
            "-U",
            "postgres",
            "-d",
            db,
            "-tAc",
            "SELECT count(*) FROM organization_audit_logs;",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert int(count_res.stdout.strip()) == 2

    reup_res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    assert reup_res.returncode == 0, (
        f"Alembic re-upgrade failed:\n{reup_res.stdout}\n{reup_res.stderr}"
    )
