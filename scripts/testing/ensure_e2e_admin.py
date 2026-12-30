"""
Idempotent Helper for Playwright / E2E Automation:
Ensures a deterministic Platform Admin account exists in PostgreSQL cleanly.
Outputs single JSON line with { "email": ..., "organization_id": ... }.
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "apps" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.tenancy.models import (
    MemberRole,
    MembershipStatus,
    Organization,
    OrganizationMembership,
)
from sqlalchemy import select


async def ensure_admin(email: str, password: str) -> dict[str, str]:
    """Creates or refreshes the deterministic Platform Admin user and org membership."""
    async with AsyncSessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.email == email))
        ).scalar_one_or_none()
        if not user:
            user = User(
                id=uuid.uuid4(),
                email=email,
                password_hash=hash_password(password),
                full_name="Playwright Platform Admin",
                is_active=True,
                is_verified=True,
                is_platform_admin=True,
                platform_role="SUPER_ADMIN",
            )
            db.add(user)
            await db.flush()
            org = Organization(
                id=uuid.uuid4(),
                name="SocionAI Platform Administration",
                org_type="ENTERPRISE",
                primary_email=email,
                status="ACTIVE",
                is_verified=True,
                created_by=user.id,
            )
            db.add(org)
            await db.flush()
            membership = OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=org.id,
                user_id=user.id,
                role=MemberRole.OWNER.value,
                status=MembershipStatus.ACTIVE.value,
            )
            db.add(membership)
            await db.commit()
            return {"email": email, "organization_id": str(org.id)}

        user.is_active = True
        user.is_verified = True
        user.is_platform_admin = True
        user.platform_role = "SUPER_ADMIN"
        user.password_hash = hash_password(password)
        mem = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == user.id,
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()

        if not mem:
            org = Organization(
                id=uuid.uuid4(),
                name="SocionAI Platform Administration",
                org_type="ENTERPRISE",
                primary_email=email,
                status="ACTIVE",
                is_verified=True,
                created_by=user.id,
            )
            db.add(org)
            await db.flush()
            mem = OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=org.id,
                user_id=user.id,
                role=MemberRole.OWNER.value,
                status=MembershipStatus.ACTIVE.value,
            )
            db.add(mem)

        org_id = str(mem.organization_id)
        await db.commit()
        return {"email": email, "organization_id": org_id}


def main() -> None:
    email = sys.argv[1] if len(sys.argv) > 1 else "admin@socionai.example.com"
    password = sys.argv[2] if len(sys.argv) > 2 else "AdminPass123!"
    result = asyncio.run(ensure_admin(email, password))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
