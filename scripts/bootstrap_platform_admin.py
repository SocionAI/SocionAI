"""
Production-safe CLI script to provision the initial SocionAI Platform Administrator.

Usage (interactive password prompt — recommended):
    python scripts/bootstrap_platform_admin.py \
        --email admin@your-domain.com \
        --full-name "Platform Administrator" \
        --organization-name "SocionAI Platform Administration"

Usage (non-interactive via environment variables, never CLI password flags):
    SOCIONAI_BOOTSTRAP_ADMIN_EMAIL=admin@your-domain.com \
    SOCIONAI_BOOTSTRAP_ADMIN_PASSWORD='<strong-secret>' \
    SOCIONAI_BOOTSTRAP_ADMIN_NAME='Platform Administrator' \
    python scripts/bootstrap_platform_admin.py

Dry-run check (verifies DB connectivity and single-admin lock without writing):
    python scripts/bootstrap_platform_admin.py --dry-run

Safety guarantees:
  - No hardcoded passwords, tokens, or database URLs.
  - Serializes creation with pg_advisory_xact_lock(731924601).
  - Refuses to run when any active platform administrator already exists.
  - Requires at least a 12-character password.
  - Never prints passwords or connection strings.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "apps" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_application  # noqa: F401 — registers all ORM mappers
from app.modules.identity.models import User
from app.modules.identity.schemas import UserRegisterDTO
from app.modules.identity.services import register_user
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

ADVISORY_LOCK_ID = 731924601
DEFAULT_ORG_NAME = "SocionAI Platform Administration"
MIN_PASSWORD_LENGTH = 12


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Provision the initial SocionAI Platform Administrator via CLI.",
    )
    parser.add_argument(
        "--email",
        default=os.getenv("SOCIONAI_BOOTSTRAP_ADMIN_EMAIL", ""),
        help="Administrator email (or set SOCIONAI_BOOTSTRAP_ADMIN_EMAIL).",
    )
    parser.add_argument(
        "--full-name",
        default=os.getenv("SOCIONAI_BOOTSTRAP_ADMIN_NAME", ""),
        help="Administrator full name (or set SOCIONAI_BOOTSTRAP_ADMIN_NAME).",
    )
    parser.add_argument(
        "--organization-name",
        default=os.getenv("SOCIONAI_BOOTSTRAP_ADMIN_ORG", DEFAULT_ORG_NAME),
        help=f"Admin organization name (default: {DEFAULT_ORG_NAME!r}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Check database connectivity and whether an admin already exists without writing.",
    )
    return parser.parse_args()


def _resolve_database_url() -> str:
    dsn = (os.getenv("MIGRATION_DATABASE_URL") or os.getenv("DATABASE_URL") or "").strip()
    if not dsn:
        raise SystemExit(
            "ERROR: Set DATABASE_URL (or MIGRATION_DATABASE_URL) in the environment before running.",
        )
    if dsn.startswith("postgresql://"):
        dsn = "postgresql+asyncpg://" + dsn.removeprefix("postgresql://")
    return dsn


def _resolve_password() -> str:
    env_pw = os.getenv("SOCIONAI_BOOTSTRAP_ADMIN_PASSWORD", "")
    if env_pw:
        if len(env_pw) < MIN_PASSWORD_LENGTH:
            raise SystemExit(
                f"ERROR: SOCIONAI_BOOTSTRAP_ADMIN_PASSWORD must be at least {MIN_PASSWORD_LENGTH} characters.",
            )
        return env_pw

    if not sys.stdin.isatty():
        raise SystemExit(
            "ERROR: No password provided. Set SOCIONAI_BOOTSTRAP_ADMIN_PASSWORD or run interactively.",
        )

    pw = getpass.getpass("Enter initial administrator password (min 12 chars): ")
    if len(pw) < MIN_PASSWORD_LENGTH:
        raise SystemExit(f"ERROR: Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    confirm = getpass.getpass("Confirm password: ")
    if pw != confirm:
        raise SystemExit("ERROR: Passwords do not match.")
    return pw


async def _run(args: argparse.Namespace) -> int:
    dsn = _resolve_database_url()
    engine = create_async_engine(dsn, poolclass=NullPool, echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    try:
        async with session_factory() as db:
            await db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": ADVISORY_LOCK_ID})
            existing = (
                await db.execute(
                    select(User.email)
                    .where(
                        User.is_platform_admin.is_(True),
                        User.is_deleted.is_(False),
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()

            if existing is not None:
                print(
                    f"ABORT: A platform administrator is already configured ({existing}). "
                    "Use the Admin Console Sign In flow instead."
                )
                return 0 if args.dry_run else 1

            if args.dry_run:
                print("DRY-RUN OK: No active platform administrator found; database is ready for bootstrap.")
                return 0

            email = args.email.strip()
            full_name = args.full_name.strip()
            org_name = args.organization_name.strip() or DEFAULT_ORG_NAME
            if not email or not full_name:
                print("ERROR: --email and --full-name are required.")
                return 2

            password = _resolve_password()
            dto = UserRegisterDTO(
                email=email,
                password=password,
                full_name=full_name,
                organization_name=org_name,
                org_type="ENTERPRISE",
                requested_persona="ADMIN",
                terms_accepted=True,
                privacy_accepted=True,
                source_app="cli_bootstrap",
            )
            user, orgs = await register_user(db, dto, is_platform_admin=True)
            org_names = ", ".join(o.name for o in orgs) if orgs else org_name
            print(
                f"SUCCESS: Created initial platform administrator {user.email} "
                f"(id={user.id}, org={org_names})."
            )
            return 0
    finally:
        await engine.dispose()


def main() -> None:
    args = _parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
