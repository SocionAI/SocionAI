"""Invoice identity stays unique without reading tenant-visible counters."""

import asyncio
import uuid
from decimal import Decimal

from app.modules.billing import services
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


async def test_concurrent_invoice_identifiers_do_not_share_a_visible_row_counter() -> None:
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=0)
    numbers = await asyncio.gather(*(services.generate_invoice_number(db) for _ in range(1024)))
    assert len(set(numbers)) == 1024
    assert all(
        len(number) == 41 and uuid.UUID(hex=number.split("-", 2)[2]).version == 4
        for number in numbers
    )
    db.execute.assert_not_awaited()
    db.add.assert_not_called()


async def test_concurrent_invoice_creation_keeps_tenant_and_financial_identity() -> None:
    tenants = [(uuid.uuid4(), uuid.uuid4()) for _ in range(2)]
    sessions = [create_mock_db_session() for _ in range(16)]
    for db in sessions:
        # Identical empty visible counts previously generated the same invoice number.
        db.execute.return_value = create_mock_result(scalar=0)
    invoices = await asyncio.gather(
        *(
            services.generate_invoice(
                db,
                organization_id=tenants[index % 2][0],
                billing_profile_id=tenants[index % 2][1],
                line_items_data=[
                    {"description": "Concurrent service", "quantity": 2, "unit_price": "12.50"}
                ],
                tax_rate_percent=Decimal("10.00"),
            )
            for index, db in enumerate(sessions)
        )
    )
    assert len({invoice.invoice_number for invoice in invoices}) == 16
    assert len({invoice.id for invoice in invoices}) == 16
    for index, (invoice, db) in enumerate(zip(invoices, sessions, strict=True)):
        assert (invoice.organization_id, invoice.billing_profile_id) == tenants[index % 2]
        assert invoice.subtotal_amount == Decimal("25.00")
        assert invoice.tax_amount == Decimal("2.50")
        assert invoice.total_amount == Decimal("27.50")
        assert invoice.line_items[0].invoice_id == invoice.id
        db.execute.assert_not_awaited()
        db.commit.assert_awaited_once()
