# Database Engineering & SQLAlchemy 2.0 Standards

**Document ID:** `BACKEND-DB-2026-001`  
**Classification:** Relational Data Model & ORM Standard  
**Database:** PostgreSQL 16 (with pgvector & Row-Level Security)  
**ORM / Migration Engine:** SQLAlchemy 2.0 (asyncpg) + Alembic  

---

## 1. Asynchronous Connection Pooling

- Engine: `create_async_engine(DATABASE_URL, pool_pre_ping=True, pool_size=20, max_overflow=10)`
- **Connection Checkout/Checkin Sanitization:**
  ```python
  @event.listens_for(engine.sync_engine, "checkin")
  def receive_checkin(dbapi_connection, connection_record):
      cursor = dbapi_connection.cursor()
      cursor.execute("DISCARD ALL;")
      cursor.close()
  ```
  Ensures temporary session variables (such as `SET LOCAL app.current_tenant_id`) never bleed across pooled connections.

---

## 2. Declarative Model Mixins

All models inherit from `app.common.models.Base` and leverage standard mixins:

1. **`UUIDPrimaryKeyMixin`:**
   ```python
   id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
   ```
2. **`TimestampMixin`:**
   ```python
   created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
   updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=lambda: datetime.now(timezone.utc))
   ```
3. **`SoftDeleteMixin`:**
   ```python
   is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
   deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
   ```

---

## 3. Alembic Migration Workflow

- Always generate migrations with autogenerate review:
  ```powershell
  uv run alembic -c apps/backend/alembic.ini revision --autogenerate -m "add_table"
  ```
- Apply migrations:
  ```powershell
  uv run alembic -c apps/backend/alembic.ini upgrade head
  ```
- Rollback one migration:
  ```powershell
  uv run alembic -c apps/backend/alembic.ini downgrade -1
  ```
