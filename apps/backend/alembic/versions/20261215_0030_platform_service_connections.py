"""Platform Service & OAuth App Vault Schema.

Revision ID: 20261215_0030
Revises: 20261203_0029
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261215_0030"
down_revision = "20261203_0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_create = """CREATE TABLE platform_service_configs (
        id UUID NOT NULL,
        service_key VARCHAR(64) NOT NULL UNIQUE,
        display_name VARCHAR(160) NOT NULL,
        category VARCHAR(32) NOT NULL,
        mode VARCHAR(24) NOT NULL DEFAULT 'SANDBOX',
        is_enabled BOOLEAN NOT NULL DEFAULT true,
        config_json JSON NOT NULL DEFAULT '{}'::json,
        primary_secret_encrypted TEXT,
        primary_secret_hint VARCHAR(32),
        secondary_secret_encrypted TEXT,
        secondary_secret_hint VARCHAR(32),
        last_tested_at TIMESTAMP WITH TIME ZONE,
        last_test_status VARCHAR(32),
        last_test_message VARCHAR(400),
        updated_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
        created_at TIMESTAMP WITH TIME ZONE NOT NULL,
        updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
        PRIMARY KEY (id)
    )"""
    indexes = [
        "CREATE INDEX ix_platform_svc_configs_key ON platform_service_configs (service_key)",
        "CREATE INDEX ix_platform_svc_configs_cat ON platform_service_configs (category)",
    ]
    if context.is_offline_mode():
        op.execute(text(sql_create))
        for idx in indexes:
            op.execute(text(idx))
        return

    bind = op.get_bind()
    inspector = inspect(bind)
    if not inspector.has_table("platform_service_configs"):
        op.execute(text(sql_create))
        for idx in indexes:
            op.execute(text(idx))


def downgrade() -> None:
    op.execute(text("DROP TABLE IF EXISTS platform_service_configs CASCADE"))
