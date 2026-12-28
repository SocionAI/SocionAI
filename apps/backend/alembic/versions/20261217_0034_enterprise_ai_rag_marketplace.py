"""Enterprise AI Knowledge Base, RAG Chunks & AI Marketplace Schema (Phase 2).

Revision ID: 20261217_0034
Revises: 20261217_0033
"""

from sqlalchemy import inspect, text

from alembic import context, op

revision = "20261217_0034"
down_revision = "20261217_0033"
branch_labels = None
depends_on = None

_TENANT_TABLES = [
    (
        "ai_knowledge_bases",
        """CREATE TABLE ai_knowledge_bases (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            name VARCHAR(160) NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            embedding_model VARCHAR(120) NOT NULL DEFAULT 'socionai-tfidf-v1',
            status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ai_kb_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ai_kb_org ON ai_knowledge_bases (organization_id)",
            "CREATE INDEX ix_ai_kb_org_created ON ai_knowledge_bases (organization_id, created_at DESC)",
        ],
    ),
    (
        "ai_documents",
        """CREATE TABLE ai_documents (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            knowledge_base_id UUID NOT NULL REFERENCES ai_knowledge_bases(id) ON DELETE CASCADE,
            title VARCHAR(240) NOT NULL,
            source_type VARCHAR(48) NOT NULL DEFAULT 'TEXT',
            content_text TEXT NOT NULL,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            status VARCHAR(32) NOT NULL DEFAULT 'INDEXED',
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ai_docs_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ai_docs_org ON ai_documents (organization_id)",
            "CREATE INDEX ix_ai_docs_kb ON ai_documents (knowledge_base_id)",
            "CREATE INDEX ix_ai_docs_org_created ON ai_documents (organization_id, created_at DESC)",
        ],
    ),
    (
        "ai_document_chunks",
        """CREATE TABLE ai_document_chunks (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            knowledge_base_id UUID NOT NULL REFERENCES ai_knowledge_bases(id) ON DELETE CASCADE,
            document_id UUID NOT NULL REFERENCES ai_documents(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL DEFAULT 0,
            content_text TEXT NOT NULL,
            embedding_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            token_count INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT ck_ai_chunks_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ai_chunks_org ON ai_document_chunks (organization_id)",
            "CREATE INDEX ix_ai_chunks_kb ON ai_document_chunks (knowledge_base_id)",
            "CREATE INDEX ix_ai_chunks_doc ON ai_document_chunks (document_id)",
        ],
    ),
    (
        "ai_marketplace_installations",
        """CREATE TABLE ai_marketplace_installations (
            id UUID NOT NULL PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL,
            item_id UUID NOT NULL REFERENCES ai_marketplace_items(id) ON DELETE CASCADE,
            installed_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'INSTALLED',
            config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
            CONSTRAINT uq_ai_mkt_org_item UNIQUE (organization_id, item_id),
            CONSTRAINT ck_ai_mkt_inst_tenant CHECK (tenant_id = organization_id)
        )""",
        [
            "CREATE INDEX ix_ai_mkt_inst_org ON ai_marketplace_installations (organization_id)",
            "CREATE INDEX ix_ai_mkt_inst_item ON ai_marketplace_installations (item_id)",
        ],
    ),
]

_GLOBAL_TABLES = [
    (
        "ai_marketplace_items",
        """CREATE TABLE ai_marketplace_items (
            id UUID NOT NULL PRIMARY KEY,
            slug VARCHAR(120) NOT NULL UNIQUE,
            name VARCHAR(180) NOT NULL,
            category VARCHAR(64) NOT NULL,
            description TEXT NOT NULL,
            system_prompt TEXT NOT NULL,
            default_model VARCHAR(120) NOT NULL DEFAULT 'gemini-2.5-flash',
            icon_name VARCHAR(64) NOT NULL DEFAULT 'Sparkles',
            is_active BOOLEAN NOT NULL DEFAULT true,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE NOT NULL
        )""",
        [
            "CREATE INDEX ix_ai_mkt_items_cat ON ai_marketplace_items (category)",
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
        for _, ddl, indexes in _GLOBAL_TABLES:
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
        for name, ddl, indexes in _TENANT_TABLES:
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
            _apply_rls(name)
        return

    bind = op.get_bind()
    inspector = inspect(bind)
    for name, ddl, indexes in _GLOBAL_TABLES:
        if not inspector.has_table(name):
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
    for name, ddl, indexes in _TENANT_TABLES:
        if not inspector.has_table(name):
            op.execute(text(ddl))
            for idx in indexes:
                op.execute(text(idx))
        _apply_rls(name)


def downgrade() -> None:
    for name, _, _ in reversed(_TENANT_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
    for name, _, _ in reversed(_GLOBAL_TABLES):
        op.execute(text(f"DROP TABLE IF EXISTS {name} CASCADE"))
