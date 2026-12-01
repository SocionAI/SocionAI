"""Real restricted-role registration audits, transaction boundaries and rollback."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.modules.identity import services as identity_services
from app.modules.identity.models import User
from app.modules.identity.schemas import UserRegisterDTO
from app.modules.tenancy import services as tenancy_services
from app.modules.tenancy.models import Organization
from tests.e2e.conftest import EvidenceRecorder, TrackedClient


async def test_registration_audit_requires_fresh_transaction_scope(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    name = "test_registration_audit_requires_fresh_transaction_scope"
    accounts = []
    for suffix in ("owner", "outsider"):
        registered = api_client.request(
            "POST",
            "/api/v1/auth/register",
            test_name=name,
            summary="Register isolated owner with required organization audit",
            json_body={
                "email": f"rls-{suffix}-{run_id}@example.com",
                "password": f"RlsPassword!{run_id}",
                "full_name": "RLS Registration Owner",
                "organization_name": f"RLS {suffix} {run_id}",
            },
        )
        assert registered.status_code == 201
        accounts.append(registered.json()["data"])
    owner, outsider = accounts
    own_id = owner["default_organization_id"]
    other_id = outsider["default_organization_id"]
    audit_path = f"/api/v1/organizations/{own_id}/audit-logs"
    audit = api_client.request(
        "GET",
        audit_path,
        test_name=name,
        summary="Read committed registration audit as its owner",
        token=owner["access_token"],
        org_id=own_id,
    )
    assert audit.status_code == 200
    assert any(
        row["action"] == "organization:created" and row["actor_user_id"] == owner["user"]["id"]
        for row in audit.json()["data"]
    )
    denied = api_client.request(
        "GET",
        audit_path,
        test_name=name,
        summary="Reject unrelated organization's audit access",
        token=outsider["access_token"],
        org_id=other_id,
    )
    assert denied.status_code == 403

    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    count = text("SELECT count(*) FROM organization_audit_logs WHERE organization_id = :org_id")
    bind = text("SELECT set_config('app.current_organization_id', :org_id, true)")
    try:
        async with engine.connect() as connection:
            role = (
                await connection.execute(
                    text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
                )
            ).one()
            assert tuple(role) == (False, False)
            assert (await connection.execute(count, {"org_id": UUID(own_id)})).scalar_one() == 0
            await connection.commit()
            await connection.execute(bind, {"org_id": own_id})
            assert (await connection.execute(count, {"org_id": UUID(own_id)})).scalar_one() == 1
            assert (await connection.execute(count, {"org_id": UUID(other_id)})).scalar_one() == 0
            await connection.commit()
            # A new transaction must not inherit the previous organization's local binding.
            assert (await connection.execute(count, {"org_id": UUID(own_id)})).scalar_one() == 0
            await connection.rollback()
            with pytest.raises(DBAPIError) as rejected:
                async with connection.begin():
                    await connection.execute(bind, {"org_id": own_id})
                    await connection.execute(
                        text(
                            "INSERT INTO organization_audit_logs (organization_id, action, resource_type) "
                            "VALUES (:org_id, 'regression:denied', 'organization')"
                        ),
                        {"org_id": UUID(other_id)},
                    )
            assert rejected.value.orig.sqlstate == "42501"
    finally:
        await engine.dispose()
    evidence.record_infra(
        "Restricted-role registration and transaction scope",
        "PASSED",
        "Registration audit persisted; unrelated reads/writes and unbound transactions remained denied.",
    )


async def test_registration_rolls_back_account_when_real_rls_rejects_audit(
    monkeypatch: pytest.MonkeyPatch,
    run_id: str,
    evidence: EvidenceRecorder,
) -> None:
    email = f"rls-rollback-{run_id}@example.com"
    org_name = f"RLS rollback {run_id}"
    original = tenancy_services.record_audit_log

    async def wrong_boundary(db: AsyncSession, **kwargs: object) -> object:
        # Deliberately write an unrelated tenant audit to exercise actual PostgreSQL rejection.
        kwargs["organization_id"] = uuid4()
        return await original(db, **kwargs)

    monkeypatch.setattr(tenancy_services, "record_audit_log", wrong_boundary)
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    try:
        async with sessions() as db:
            with pytest.raises(DBAPIError) as rejected:
                await identity_services.register_user(
                    db,
                    UserRegisterDTO(
                        email=email,
                        password=f"RollbackPassword!{run_id}",
                        full_name="Rollback Owner",
                        organization_name=org_name,
                    ),
                )
            assert rejected.value.orig.sqlstate == "42501"
            await db.rollback()
        async with sessions() as db:
            assert (
                await db.execute(select(func.count(User.id)).where(User.email == email))
            ).scalar_one() == 0
            assert (
                await db.execute(
                    select(func.count(Organization.id)).where(Organization.name == org_name)
                )
            ).scalar_one() == 0
    finally:
        await engine.dispose()
    evidence.record_infra(
        "Atomic registration under real RLS rejection",
        "PASSED",
        "A rejected cross-organization audit rolled back the new account and organization.",
    )
