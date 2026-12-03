"""
Backup Validation, Guarded Restore Safeguards, Disaster Recovery Readiness,
Runtime Operational Configuration & Release Comparison Service for Prompt 38.
"""

from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.modules.identity.models import User
from app.modules.platform_ops.models import (
    BackupStatus,
    PlatformBackupRecord,
    PlatformOperationalConfig,
    PlatformOpsAuditLog,
    PlatformRelease,
    PlatformRestoreRecord,
    RestoreStatus,
)

_DISALLOWED_CONFIG_KEYS = ("secret", "password", "token", "api_key", "private_key", "jwt", "aes")


async def validate_backup_record(
    db: AsyncSession, *, backup_id: uuid.UUID, actor: User
) -> dict[str, Any]:
    rec = (
        await db.execute(select(PlatformBackupRecord).where(PlatformBackupRecord.id == backup_id))
    ).scalar_one_or_none()
    if rec is None:
        raise ResourceNotFoundException("PlatformBackupRecord", str(backup_id))

    checks: list[dict[str, Any]] = []
    valid = True

    has_checksum = bool(
        rec.checksum_sha256 and re.fullmatch(r"[0-9a-fA-F]{64}", rec.checksum_sha256)
    )
    checks.append({"check": "sha256_format", "passed": has_checksum})
    if not has_checksum:
        valid = False

    has_size = rec.file_size_bytes > 0
    checks.append({"check": "nonzero_size", "passed": has_size})
    if not has_size:
        valid = False

    has_rev = bool(rec.alembic_revision)
    checks.append({"check": "alembic_revision_recorded", "passed": has_rev})

    local_file_checked = False
    if not rec.storage_location.startswith(("s3://", "gs://", "https://")):
        p = Path(rec.storage_location)
        if not p.is_absolute():
            p = Path(os.getcwd()) / p
        exists = p.is_file()
        local_file_checked = True
        checks.append({"check": "local_artifact_exists", "passed": exists})
        if not exists:
            valid = False
    else:
        checks.append(
            {
                "check": "remote_artifact_verification",
                "passed": rec.status == BackupStatus.VERIFIED.value,
                "note": "Remote object storage verification depends on external storage access.",
            }
        )

    now = datetime.now(timezone.utc)
    if valid:
        rec.status = BackupStatus.VERIFIED.value
        rec.verified_at = now
    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=rec.environment_key,
            actor_user_id=actor.id,
            actor_role=getattr(actor, "platform_role", None) or "OPS_ADMIN",
            action="platform.backup.validated",
            resource_type="PlatformBackupRecord",
            resource_id=str(rec.id),
            details_json={"valid": valid, "local_file_checked": local_file_checked},
        )
    )
    await db.flush()
    return {
        "backup_id": str(rec.id),
        "status": rec.status,
        "valid": valid,
        "checks": checks,
    }


async def request_restore_operation(
    db: AsyncSession, *, dto_data: dict[str, Any], actor: User
) -> PlatformRestoreRecord:
    """
    Records and validates a restore request with fail-closed safeguards.
    Never overwrites PROD data without explicit confirmation phrase AND verified backup,
    and explicitly flags remote execution as BLOCKED until an authorized executor completes it.
    """
    env_key = dto_data["environment_key"]
    backup_id = dto_data["backup_id"]
    phrase = dto_data.get("confirmation_phrase")
    expected_phrase = f"RESTORE-{env_key}"

    if env_key == "PROD" and phrase != expected_phrase:
        raise ValidationException(
            f"PROD restore requires exact confirmation_phrase='{expected_phrase}'."
        )

    backup = (
        await db.execute(select(PlatformBackupRecord).where(PlatformBackupRecord.id == backup_id))
    ).scalar_one_or_none()
    if backup is None:
        raise ResourceNotFoundException("PlatformBackupRecord", str(backup_id))
    if backup.environment_key != env_key:
        raise ValidationException(
            f"Cross-environment restore blocked: backup belongs to {backup.environment_key}, not {env_key}."
        )
    if backup.status != BackupStatus.VERIFIED.value:
        raise ValidationException("Restore blocked: target backup must be VERIFIED first.")

    now = datetime.now(timezone.utc)
    rec = PlatformRestoreRecord(
        id=uuid.uuid4(),
        environment_key=env_key,
        backup_id=backup.id,
        requested_by_user_id=actor.id,
        approved_by_user_id=None,
        status=RestoreStatus.BLOCKED.value,
        confirmation_phrase_verified=(phrase == expected_phrase),
        verification_notes=dto_data["verification_notes"].strip(),
        steps_log_json=[
            {"step": "backup_verified_check", "status": "PASSED", "detail": str(backup.id)},
            {
                "step": "confirmation_phrase_check",
                "status": "PASSED" if phrase == expected_phrase else "SKIPPED_NON_PROD",
            },
            {
                "step": "restore_executor",
                "status": "BLOCKED",
                "detail": "Automated live DB overwrite via API is blocked; execute via enterprise.ps1 (DEV) or authorized runbook.",
            },
        ],
        started_at=now,
        completed_at=None,
    )
    db.add(rec)
    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=env_key,
            actor_user_id=actor.id,
            actor_role=getattr(actor, "platform_role", None) or "OPS_ADMIN",
            action="platform.restore.requested",
            resource_type="PlatformRestoreRecord",
            resource_id=str(rec.id),
            details_json={"backup_id": str(backup.id), "status": rec.status},
        )
    )
    await db.flush()
    return rec


async def get_dr_readiness_summary(db: AsyncSession) -> dict[str, Any]:
    backups = list(
        (
            await db.execute(
                select(PlatformBackupRecord)
                .order_by(desc(PlatformBackupRecord.created_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    restores = list(
        (
            await db.execute(
                select(PlatformRestoreRecord)
                .order_by(desc(PlatformRestoreRecord.started_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    verified_backups = [b for b in backups if b.status == BackupStatus.VERIFIED.value]
    return {
        "rpo_target": "24 hours (daily automated snapshot + pre-migration snapshot)",
        "rto_target": "4 hours (documented runbook target; not yet live-drill certified)",
        "retention_policy": {
            "dev_days": 7,
            "qa_days": 14,
            "prod_days": 30,
        },
        "recovery_targets_verified": False,
        "verification_note": (
            "Recovery targets (RPO/RTO) are documented policy targets and have NOT been "
            "live-drill verified against production infrastructure."
        ),
        "total_backups": len(backups),
        "verified_backups_count": len(verified_backups),
        "latest_verified_backup": {
            "id": str(verified_backups[0].id),
            "environment_key": verified_backups[0].environment_key,
            "backup_label": verified_backups[0].backup_label,
            "verified_at": verified_backups[0].verified_at.isoformat()
            if verified_backups[0].verified_at
            else None,
        }
        if verified_backups
        else None,
        "recent_restores": restores,
    }


async def list_operational_configs(
    db: AsyncSession, *, environment_key: str | None = None
) -> list[PlatformOperationalConfig]:
    stmt = select(PlatformOperationalConfig).order_by(
        PlatformOperationalConfig.category.asc(), PlatformOperationalConfig.config_key.asc()
    )
    if environment_key:
        stmt = stmt.where(PlatformOperationalConfig.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


async def upsert_operational_config(
    db: AsyncSession, *, dto_data: dict[str, Any], actor: User
) -> PlatformOperationalConfig:
    key_lower = dto_data["config_key"].strip().lower()
    if any(bad in key_lower for bad in _DISALLOWED_CONFIG_KEYS):
        raise ValidationException(
            "Infrastructure secrets and credentials cannot be stored in runtime operational config."
        )
    row = (
        await db.execute(
            select(PlatformOperationalConfig).where(
                PlatformOperationalConfig.config_key == dto_data["config_key"].strip(),
                PlatformOperationalConfig.environment_key == dto_data["environment_key"],
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = PlatformOperationalConfig(
            id=uuid.uuid4(),
            config_key=dto_data["config_key"].strip(),
            environment_key=dto_data["environment_key"],
            category=dto_data["category"].upper(),
            value_json=dto_data["value_json"],
            description=dto_data.get("description"),
            is_runtime_safe=True,
            updated_by_user_id=actor.id,
        )
        db.add(row)
    else:
        row.category = dto_data["category"].upper()
        row.value_json = dto_data["value_json"]
        row.description = dto_data.get("description")
        row.updated_by_user_id = actor.id

    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=row.environment_key,
            actor_user_id=actor.id,
            actor_role=getattr(actor, "platform_role", None) or "OPS_ADMIN",
            action="platform.operational_config.upserted",
            resource_type="PlatformOperationalConfig",
            resource_id=f"{row.environment_key}:{row.config_key}",
            details_json={"category": row.category},
        )
    )
    await db.flush()
    return row


async def compare_releases(
    db: AsyncSession, *, base_release_id: uuid.UUID, target_release_id: uuid.UUID
) -> dict[str, Any]:
    base = (
        await db.execute(select(PlatformRelease).where(PlatformRelease.id == base_release_id))
    ).scalar_one_or_none()
    target = (
        await db.execute(select(PlatformRelease).where(PlatformRelease.id == target_release_id))
    ).scalar_one_or_none()
    if base is None:
        raise ResourceNotFoundException("PlatformRelease", str(base_release_id))
    if target is None:
        raise ResourceNotFoundException("PlatformRelease", str(target_release_id))

    base_files = set(base.changed_files_json or [])
    target_files = set(target.changed_files_json or [])
    base_mods = set(base.impacted_modules_json or [])
    target_mods = set(target.impacted_modules_json or [])
    base_migs = set(base.migration_revisions_json or [])
    target_migs = set(target.migration_revisions_json or [])

    return {
        "base_release": {
            "id": str(base.id),
            "release_tag": base.release_tag,
            "version": base.version,
            "commit_sha": base.commit_sha,
            "risk_level": base.risk_level,
        },
        "target_release": {
            "id": str(target.id),
            "release_tag": target.release_tag,
            "version": target.version,
            "commit_sha": target.commit_sha,
            "risk_level": target.risk_level,
        },
        "added_modules": sorted(target_mods - base_mods),
        "added_migrations": sorted(target_migs - base_migs),
        "added_changed_files": sorted(target_files - base_files),
        "requires_migration_delta": bool(target_migs - base_migs),
    }
