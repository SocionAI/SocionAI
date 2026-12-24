"""Engagement, Support, Directory Sync, Partner Ops, Availability & IVR Schema (Phase 4).

Revision ID: 20261217_0038
Revises: 20261217_0037
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261217_0038"
down_revision = "20261217_0037"
branch_labels = None
depends_on = None

_TABLES = [
    (
        "support_tickets",
        """CREATE TABLE support_tickets (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            created_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            subject VARCHAR(200) NOT NULL,
            category VARCHAR(48) NOT NULL DEFAULT 'GENERAL',
            priority VARCHAR(24) NOT NULL DEFAULT 'NORMAL',
            status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_support_tickets_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_support_tickets_org ON support_tickets (organization_id)"],
    ),
    (
        "support_ticket_messages",
        """CREATE TABLE support_ticket_messages (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            ticket_id UUID NOT NULL REFERENCES support_tickets(id) ON DELETE CASCADE,
            sender_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            body TEXT NOT NULL,
            is_internal BOOLEAN NOT NULL DEFAULT false,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_support_ticket_msgs_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_support_ticket_msgs_org ON support_ticket_messages (organization_id)",
            "CREATE INDEX ix_support_ticket_msgs_ticket ON support_ticket_messages (ticket_id)",
        ],
    ),
    (
        "knowledge_base_articles",
        """CREATE TABLE knowledge_base_articles (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            title VARCHAR(200) NOT NULL,
            slug VARCHAR(160) NOT NULL,
            category VARCHAR(64) NOT NULL DEFAULT 'FAQ',
            content TEXT NOT NULL,
            is_published BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_kb_articles_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_kb_articles_org ON knowledge_base_articles (organization_id)"],
    ),
    (
        "customer_health_scores",
        """CREATE TABLE customer_health_scores (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            customer_email VARCHAR(255) NOT NULL,
            score INTEGER NOT NULL DEFAULT 80,
            risk_tier VARCHAR(24) NOT NULL DEFAULT 'LOW',
            signals_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            evaluated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_cust_health_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_cust_health_org ON customer_health_scores (organization_id)"],
    ),
    (
        "customer_loyalty_ledgers",
        """CREATE TABLE customer_loyalty_ledgers (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            customer_email VARCHAR(255) NOT NULL,
            points_delta INTEGER NOT NULL,
            reason VARCHAR(200) NOT NULL,
            reference_id VARCHAR(120),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_cust_loyalty_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_cust_loyalty_org ON customer_loyalty_ledgers (organization_id)"],
    ),
    (
        "business_directory_listings",
        """CREATE TABLE business_directory_listings (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            directory_key VARCHAR(64) NOT NULL,
            business_name VARCHAR(200) NOT NULL,
            address_line VARCHAR(255),
            phone VARCHAR(48),
            website_url VARCHAR(500),
            sync_status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
            last_synced_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_dir_listings_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_dir_listings_org ON business_directory_listings (organization_id)"],
    ),
    (
        "partner_verification_docs",
        """CREATE TABLE partner_verification_docs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            doc_type VARCHAR(64) NOT NULL,
            document_url VARCHAR(500) NOT NULL,
            verification_status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
            reviewer_notes VARCHAR(500),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_partner_verif_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_partner_verif_org ON partner_verification_docs (organization_id)"],
    ),
    (
        "partner_payout_ledgers",
        """CREATE TABLE partner_payout_ledgers (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            amount_usd DOUBLE PRECISION NOT NULL,
            currency VARCHAR(12) NOT NULL DEFAULT 'USD',
            payout_status VARCHAR(32) NOT NULL DEFAULT 'SCHEDULED',
            period_label VARCHAR(48) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_partner_payout_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_partner_payout_org ON partner_payout_ledgers (organization_id)"],
    ),
    (
        "staff_availability_rules",
        """CREATE TABLE staff_availability_rules (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            staff_name VARCHAR(160) NOT NULL,
            day_of_week INTEGER NOT NULL,
            start_time_hhmm VARCHAR(5) NOT NULL,
            end_time_hhmm VARCHAR(5) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_staff_avail_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_staff_avail_org ON staff_availability_rules (organization_id)"],
    ),
    (
        "ivr_queue_configs",
        """CREATE TABLE ivr_queue_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            queue_name VARCHAR(120) NOT NULL,
            greeting_prompt VARCHAR(500) NOT NULL,
            require_recording_consent BOOLEAN NOT NULL DEFAULT true,
            voice_ai_enabled BOOLEAN NOT NULL DEFAULT false,
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ivr_queue_tenant CHECK (tenant_id = organization_id)
        )""",
        ["CREATE INDEX ix_ivr_queue_org ON ivr_queue_configs (organization_id)"],
    ),
]


def upgrade() -> None:
    existing = (
        set()
        if context.is_offline_mode()
        else set(inspect(op.get_bind()).get_table_names())
    )
    for name, ddl, idx_list in _TABLES:
        if name not in existing:
            op.execute(text(ddl))
            for idx_ddl in idx_list:
                op.execute(text(idx_ddl))
        op.execute(text(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY"))
        op.execute(text(f"ALTER TABLE {name} FORCE ROW LEVEL SECURITY"))
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {name}"))
        op.execute(
            text(
                f"CREATE POLICY tenant_isolation_policy ON {name} "
                "FOR ALL USING ("
                "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
                ")"
            )
        )


def downgrade() -> None:
    for name, _, _ in reversed(_TABLES):
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {name}"))
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
