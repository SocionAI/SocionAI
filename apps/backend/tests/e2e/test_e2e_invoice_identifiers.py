"""Persist concurrent invoices under isolated restricted-role tenant transactions."""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.database import assert_connection_role_safe
from app.modules.billing.models import BillingProfile, Invoice
from app.modules.billing.services import generate_invoice
from tests.e2e.conftest import EvidenceRecorder, TrackedClient


async def test_concurrent_invoices_persist_across_tenants_without_counter_collisions(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    name = "test_concurrent_invoices_persist_across_tenants_without_counter_collisions"
    organizations = []
    for suffix in ("a", "b"):
        response = api_client.request(
            "POST",
            "/api/v1/auth/register",
            test_name=name,
            summary="Create invocation-owned invoice test organization",
            json_body={
                "email": f"invoice-{suffix}-{run_id}@example.com",
                "password": f"InvoicePassword!{run_id}",
                "full_name": "Invoice Owner",
                "organization_name": f"Invoice {suffix} {run_id}",
            },
        )
        assert response.status_code == 201
        organizations.append(UUID(response.json()["data"]["default_organization_id"]))
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    bind = text("SELECT set_config('app.current_organization_id', :org_id, true)")
    profiles = [uuid4(), uuid4()]
    legacy_number = f"INV-1999-{int(run_id, 16):010d}"
    try:
        async with engine.connect() as connection:
            await assert_connection_role_safe(connection)
        for index, organization_id in enumerate(organizations):
            async with sessions() as db:
                await db.execute(bind, {"org_id": str(organization_id)})
                db.add(
                    BillingProfile(
                        id=profiles[index],
                        organization_id=organization_id,
                        legal_name="Isolated Invoice Organization",
                        billing_email="invoice@example.com",
                    )
                )
                await db.flush()
                if index == 0:
                    db.add(
                        Invoice(
                            id=uuid4(),
                            organization_id=organization_id,
                            billing_profile_id=profiles[index],
                            invoice_number=legacy_number,
                            due_date=datetime.now(timezone.utc),
                        )
                    )
                await db.commit()
        barrier = asyncio.Barrier(4)

        async def create(index: int) -> tuple[UUID, str]:
            tenant = index % 2
            async with sessions() as db:
                await db.execute(bind, {"org_id": str(organizations[tenant])})
                await asyncio.wait_for(barrier.wait(), timeout=30)
                invoice = await generate_invoice(
                    db,
                    organizations[tenant],
                    profiles[tenant],
                    [
                        {
                            "description": "Concurrent isolated invoice",
                            "quantity": 2,
                            "unit_price": "12.50",
                        }
                    ],
                    tax_rate_percent=Decimal("10.00"),
                )
                assert invoice.total_amount == Decimal("27.50")
                return invoice.id, invoice.invoice_number

        results = await asyncio.gather(
            *(create(index) for index in range(4)), return_exceptions=True
        )
        invoices = []
        for result in results:
            if isinstance(result, BaseException):
                raise result
            invoices.append(result)
        assert len({identifier for identifier, _ in invoices}) == 4
        assert len({number for _, number in invoices}) == 4
        for index, organization_id in enumerate(organizations):
            async with sessions() as db:
                await db.execute(bind, {"org_id": str(organization_id)})
                own = list((await db.execute(select(Invoice.invoice_number))).scalars().all())
                other = list(
                    (
                        await db.execute(
                            select(Invoice.invoice_number).where(
                                Invoice.organization_id == organizations[1 - index]
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                assert len(own) == (3 if index == 0 else 2)
                assert other == []
                if index == 0:
                    assert legacy_number in own
    finally:
        await engine.dispose()
    evidence.record_infra(
        "Concurrent tenant-independent invoice persistence",
        "PASSED",
        "Four simultaneous invoices persisted across two restricted tenant sessions; legacy identity and isolation remained intact.",
    )
