"""Business Operations Suite: Appointments, Orders/Loyalty, Review Requests & Call Center (Phase 3).

Revision ID: 20261217_0035
Revises: 20261217_0034
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261217_0035"
down_revision = "20261217_0034"
branch_labels = None
depends_on = None

_TABLES = [
    (
        "appointment_bookings",
        """CREATE TABLE appointment_bookings (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            title VARCHAR(200) NOT NULL,
            customer_name VARCHAR(160) NOT NULL,
            customer_email VARCHAR(255),
            meeting_provider VARCHAR(32) NOT NULL DEFAULT 'ZOOM',
            meeting_url VARCHAR(500),
            scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL,
            duration_minutes INTEGER NOT NULL DEFAULT 30,
            status VARCHAR(32) NOT NULL DEFAULT 'CONFIRMED',
            notes TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_appt_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_appt_org ON appointment_bookings (organization_id)",
            "CREATE INDEX ix_appt_org_sched ON appointment_bookings (organization_id, scheduled_at DESC)",
        ],
    ),
    (
        "customer_orders",
        """CREATE TABLE customer_orders (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            order_number VARCHAR(64) NOT NULL,
            customer_name VARCHAR(160) NOT NULL,
            customer_email VARCHAR(255),
            item_summary VARCHAR(300) NOT NULL,
            amount_cents INTEGER NOT NULL DEFAULT 0,
            currency VARCHAR(12) NOT NULL DEFAULT 'USD',
            status VARCHAR(32) NOT NULL DEFAULT 'CONFIRMED',
            loyalty_points_earned INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_cust_orders_org_num UNIQUE (organization_id, order_number),
            CONSTRAINT ck_cust_orders_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_cust_orders_org ON customer_orders (organization_id)",
            "CREATE INDEX ix_cust_orders_org_created ON customer_orders (organization_id, created_at DESC)",
        ],
    ),
    (
        "review_request_campaigns",
        """CREATE TABLE review_request_campaigns (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            recipient_name VARCHAR(160) NOT NULL,
            recipient_contact VARCHAR(255) NOT NULL,
            channel VARCHAR(32) NOT NULL DEFAULT 'EMAIL',
            platform VARCHAR(48) NOT NULL DEFAULT 'GOOGLE',
            status VARCHAR(32) NOT NULL DEFAULT 'SENT',
            sent_at TIMESTAMP WITH TIME ZONE NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_rev_req_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_rev_req_org ON review_request_campaigns (organization_id)",
            "CREATE INDEX ix_rev_req_org_created ON review_request_campaigns (organization_id, created_at DESC)",
        ],
    ),
    (
        "call_records",
        """CREATE TABLE call_records (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            direction VARCHAR(16) NOT NULL DEFAULT 'OUTGOING',
            phone_number VARCHAR(40) NOT NULL,
            contact_name VARCHAR(160),
            duration_seconds INTEGER NOT NULL DEFAULT 0,
            status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
            transcript_summary TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_call_rec_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_call_rec_org ON call_records (organization_id)",
            "CREATE INDEX ix_call_rec_org_created ON call_records (organization_id, created_at DESC)",
        ],
    ),
]


def _apply_rls(table_name: str) -> None:
    op.execute(text(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY"))
    op.execute(text(f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY"))
    op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {table_name}"))
    op.execute(
        text(
            f"CREATE POLICY tenant_isolation_policy ON {table_name} "
            f"FOR ALL USING (organization_id = current_setting('app.current_organization_id', true)::uuid)"
        )
    )


def upgrade() -> None:
    if context.is_offline_mode():
        for name, ddl, indexes in _TABLES:
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
            _apply_rls(name)
        return

    bind = op.get_bind()
    inspector = inspect(bind)
    for name, ddl, indexes in _TABLES:
        if not inspector.has_table(name):
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
        _apply_rls(name)


def downgrade() -> None:
    for name, _, _ in reversed(_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
