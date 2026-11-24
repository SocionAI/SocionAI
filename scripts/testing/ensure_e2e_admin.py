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

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.modules.identity.models import User
from app.modules.tenancy.models import (
    MembershipStatus,
    Organization,
    OrganizationMembership,
    RoleName,
)


async def ensure_admin(email: str, password: str) -> dict[str, str]:
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if not user:
            user = User(
                id=uuid.uuid4(),
                email=email,
                password_hash=hash_password(password),
                full_name="Playwright Platform Admin",
                is_active=True,
                is_verified=True,
                is_platform_admin=True,
            )
            db.add(user)
            org = Organization(
                id=uuid.uuid4(),
                name="DAMCO Platform Administration",
                org_type="ENTERPRISE",
                primary_email=email,
                status="ACTIVE",
                is_verified=True,
                created_by=user.id,
            )
            db.add(org)
            membership = OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=org.id,
                user_id=user.id,
                role=RoleName.OWNER.value,
                status=MembershipStatus.ACTIVE.value,
            )
            db.add(membership)
            await db.commit()
            return {"email": email, "organization_id": str(org.id)}

        if not user.is_platform_admin:
            user.is_platform_admin = True
        user.password_hash = hash_password(password)
        mem = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == user.id,
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()
        org_id = str(mem.organization_id) if mem else ""
        await db.commit()
        return {"email": email, "organization_id": org_id}


def main() -> None:
    email = sys.argv[1] if len(sys.argv) > 1 else "pw-admin@damco.local"
    password = sys.argv[2] if len(sys.argv) > 2 else "DamcoAdmin!2026"
    result = asyncio.run(ensure_admin(email, password))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
