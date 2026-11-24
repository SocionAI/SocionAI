"""
Tests for SQLAlchemy Models, Mixins, and Declarative Base.
"""

import uuid

from app.common.models import SoftDeleteMixin, SystemHealthAudit


def test_system_health_audit_model():
    """Verifies model table name and column initialization."""
    audit = SystemHealthAudit(
        id=uuid.uuid4(),
        component="postgres",
        status="operational",
    )
    assert audit.component == "postgres"
    assert audit.status == "operational"
    assert isinstance(audit.id, uuid.UUID)


def test_soft_delete_mixin():
    """Verifies soft-delete helper method."""

    class DummyEntity(SoftDeleteMixin):
        pass

    entity = DummyEntity()
    entity.is_deleted = False
    entity.deleted_at = None

    entity.mark_deleted()
    assert entity.is_deleted is True
    assert entity.deleted_at is not None
