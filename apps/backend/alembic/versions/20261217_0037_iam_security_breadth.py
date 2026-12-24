"""IAM, Auth & Security Breadth Schema (Phase 1).

Revision ID: 20261217_0037
Revises: 20261217_0036
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261217_0037"
down_revision = "20261217_0036"
branch_labels = None
depends_on = None

_GLOBAL_TABLES = [
    (
        "mfa_secrets",
        """CREATE TABLE mfa_secrets (
            id UUID NOT NULL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            secret_encrypted VARCHAR(512) NOT NULL,
            is_enabled BOOLEAN NOT NULL DEFAULT false,
            recovery_codes_hashes JSONB NOT NULL DEFAULT '[]'::jsonb,
            verified_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_mfa_secrets_user UNIQUE (user_id)
        )""",
        ["CREATE INDEX ix_mfa_secrets_user_id ON mfa_secrets (user_id)"],
    ),
    (
        "password_histories",
        """CREATE TABLE password_histories (
            id UUID NOT NULL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        ["CREATE INDEX ix_password_histories_user_id ON password_histories (user_id)"],
    ),
    (
        "user_sessions",
        """CREATE TABLE user_sessions (
            id UUID NOT NULL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            session_token_hash VARCHAR(128) NOT NULL,
            device_name VARCHAR(160) NOT NULL DEFAULT 'Web Browser',
            ip_address VARCHAR(64),
            user_agent VARCHAR(512),
            is_revoked BOOLEAN NOT NULL DEFAULT false,
            revoked_at TIMESTAMP WITH TIME ZONE,
            last_active_at TIMESTAMP WITH TIME ZONE NOT NULL,
            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [
            "CREATE INDEX ix_user_sessions_user_id ON user_sessions (user_id)",
            "CREATE INDEX ix_user_sessions_token_hash ON user_sessions (session_token_hash)",
        ],
    ),
    (
        "user_external_identities",
        """CREATE TABLE user_external_identities (
            id UUID NOT NULL PRIMARY KEY,
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            provider VARCHAR(48) NOT NULL,
            provider_subject VARCHAR(255) NOT NULL,
            email VARCHAR(255),
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_external_identity_provider_sub UNIQUE (provider, provider_subject)
        )""",
        ["CREATE INDEX ix_user_external_identities_user_id ON user_external_identities (user_id)"],
    ),
]

_RLS_TABLES = [
    (
        "password_policy_configs",
        """CREATE TABLE password_policy_configs (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            min_length INTEGER NOT NULL DEFAULT 8,
            require_uppercase BOOLEAN NOT NULL DEFAULT true,
            require_lowercase BOOLEAN NOT NULL DEFAULT true,
            require_digit BOOLEAN NOT NULL DEFAULT true,
            require_special BOOLEAN NOT NULL DEFAULT false,
            history_count INTEGER NOT NULL DEFAULT 5,
            max_age_days INTEGER,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_password_policy_org UNIQUE (organization_id),
            CONSTRAINT ck_password_policy_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_password_policy_org ON password_policy_configs (organization_id)",
            "CREATE INDEX ix_password_policy_tenant ON password_policy_configs (tenant_id)",
        ],
    ),
]


def upgrade() -> None:
    op.execute(
        text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "mfa_enabled BOOLEAN NOT NULL DEFAULT false"
        )
    )
    existing = (
        set()
        if context.is_offline_mode()
        else set(inspect(op.get_bind()).get_table_names())
    )
    for name, ddl, idx_list in _GLOBAL_TABLES + _RLS_TABLES:
        if name not in existing:
            op.execute(text(ddl))
            for idx_ddl in idx_list:
                op.execute(text(idx_ddl))

    for name, _, _ in _RLS_TABLES:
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
    for name, _, _ in reversed(_RLS_TABLES):
        op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {name}"))
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
    for name, _, _ in reversed(_GLOBAL_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
    op.execute(text("ALTER TABLE users DROP COLUMN IF EXISTS mfa_enabled"))
