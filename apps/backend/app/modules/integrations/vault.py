"""
Secure Credential & Token Vault Service with KMS Abstraction & Encryption Key Rotation.
Enforces AES-256-GCM authenticated encryption with unique 12-byte CSPRNG IVs,
tenant-bound Additional Authenticated Data (AAD), and zero plaintext secret leakage.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BasePlatformException, ResourceNotFoundException
from app.core.logging import get_logger
from app.core.security import decrypt_aes_256_gcm, derive_aes_256_key, encrypt_aes_256_gcm
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    HealthCheckStatus,
    IntegrationAuditLog,
    IntegrationConnection,
    IntegrationCredential,
    IntegrationProvider,
)

logger = get_logger("socionai.integrations.vault")

_SENSITIVE_KEY_MARKERS = frozenset(
    {
        "access_token",
        "refresh_token",
        "id_token",
        "oauth_token",
        "client_secret",
        "code_verifier",
        "authorization_code",
        "api_key",
        "secret_key",
        "password",
        "bearer_token",
        "private_key",
        "signing_secret",
        "developer_token",
    }
)


def redact_sensitive_fields(data: Any) -> Any:
    """Recursively redacts sensitive credential keys before logging or auditing."""
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for k, v in data.items():
            key_lower = str(k).lower().strip()
            if key_lower in _SENSITIVE_KEY_MARKERS or any(
                marker in key_lower for marker in ("token", "secret", "password", "verifier")
            ):
                sanitized[str(k)] = "[REDACTED]"
            else:
                sanitized[str(k)] = redact_sensitive_fields(v)
        return sanitized
    if isinstance(data, list):
        return [redact_sensitive_fields(item) for item in data]
    return data


@dataclass
class DecryptedCredentialBundle:
    """In-memory decrypted credential bundle restricted to backend services only."""

    connection_id: uuid.UUID
    organization_id: uuid.UUID
    access_token: str
    refresh_token: str | None = None
    id_token: str | None = None
    token_type: str = "Bearer"
    token_expires_at: datetime | None = None
    key_version: str = "v1"

    def __repr__(self) -> str:
        return (
            f"DecryptedCredentialBundle(connection_id={self.connection_id}, "
            f"organization_id={self.organization_id}, access_token='[REDACTED]', "
            f"has_refresh={bool(self.refresh_token)}, key_version={self.key_version!r})"
        )


class KeyManagementProvider(ABC):
    """Abstraction allowing seamless swap between local env keys and Cloud KMS in production."""

    @property
    @abstractmethod
    def active_key_version(self) -> str:
        pass

    @property
    @abstractmethod
    def kms_key_ref(self) -> str:
        pass

    @abstractmethod
    def get_active_key(self) -> tuple[str, bytes]:
        pass

    @abstractmethod
    def get_key_ring(self) -> dict[str, bytes]:
        pass


class LocalEnvKeyManagementProvider(KeyManagementProvider):
    """
    Development/Sandbox Key Management Provider backed by Pydantic Settings.
    Production deployments MUST override encryption keys via KMS or cloud secret manager.
    """

    def __init__(
        self,
        *,
        active_secret: str | None = None,
        active_version: str | None = None,
        rotation_keys: dict[str, str] | None = None,
    ) -> None:
        settings = get_settings()
        self._active_version = active_version or settings.AES_KEY_VERSION or "v1"
        self._active_secret = active_secret or settings.AES_SECRET_KEY
        self._rotation_keys = (
            dict(rotation_keys) if rotation_keys is not None else dict(settings.AES_ROTATION_KEYS)
        )
        self._provider_name = settings.INTEGRATION_KMS_PROVIDER

    @property
    def active_key_version(self) -> str:
        return self._active_version

    @property
    def kms_key_ref(self) -> str:
        return f"{self._provider_name}:AES_SECRET_KEY:{self._active_version}"

    def get_active_key(self) -> tuple[str, bytes]:
        return self._active_version, derive_aes_256_key(self._active_secret)

    def get_key_ring(self) -> dict[str, bytes]:
        ring: dict[str, bytes] = {}
        for ver, raw_val in self._rotation_keys.items():
            if raw_val:
                ring[ver] = derive_aes_256_key(raw_val)
        ring[self._active_version] = derive_aes_256_key(self._active_secret)
        return ring


class TokenVaultService:
    """Backend service encapsulating encrypted credential persistence, refresh, revocation, and rotation."""

    def __init__(self, kms_provider: KeyManagementProvider | None = None) -> None:
        self._kms = kms_provider or LocalEnvKeyManagementProvider()

    @staticmethod
    def _build_aad(organization_id: uuid.UUID, connection_id: uuid.UUID) -> bytes:
        return f"org:{organization_id}|conn:{connection_id}".encode("utf-8")

    def encrypt_secret(self, plaintext: str, *, aad: bytes | None = None) -> tuple[str, str]:
        version, key = self._kms.get_active_key()
        return encrypt_aes_256_gcm(plaintext, key, key_version=version, aad=aad), version

    def decrypt_secret(self, envelope: str, *, aad: bytes | None = None) -> tuple[str, str]:
        ring = self._kms.get_key_ring()
        return decrypt_aes_256_gcm(envelope, ring, aad=aad)

    async def store_credentials(
        self,
        db: AsyncSession,
        *,
        organization_id: uuid.UUID,
        connection: IntegrationConnection,
        access_token: str,
        refresh_token: str | None = None,
        id_token: str | None = None,
        token_type: str = "Bearer",
        expires_in_seconds: int | None = None,
        refresh_expires_in_seconds: int | None = None,
        actor_user_id: uuid.UUID | None = None,
    ) -> IntegrationCredential:
        if connection.organization_id != organization_id:
            raise ResourceNotFoundException("IntegrationConnection", str(connection.id))

        now = datetime.now(timezone.utc)
        token_expires_at = (
            now + timedelta(seconds=expires_in_seconds) if expires_in_seconds is not None else None
        )
        refresh_expires_at = (
            now + timedelta(seconds=refresh_expires_in_seconds)
            if refresh_expires_in_seconds is not None
            else None
        )

        aad = self._build_aad(organization_id, connection.id)
        enc_access, version = self.encrypt_secret(access_token, aad=aad)
        enc_refresh = self.encrypt_secret(refresh_token, aad=aad)[0] if refresh_token else None
        enc_id = self.encrypt_secret(id_token, aad=aad)[0] if id_token else None

        existing_stmt = select(IntegrationCredential).where(
            IntegrationCredential.connection_id == connection.id,
            IntegrationCredential.organization_id == organization_id,
        )
        cred = (await db.execute(existing_stmt)).scalar_one_or_none()
        if cred is None:
            cred = IntegrationCredential(
                id=uuid.uuid4(),
                organization_id=organization_id,
                connection_id=connection.id,
            )
            db.add(cred)

        cred.key_version = version
        cred.kms_key_ref = self._kms.kms_key_ref
        cred.encrypted_access_token = enc_access
        if enc_refresh is not None:
            cred.encrypted_refresh_token = enc_refresh
        if enc_id is not None:
            cred.encrypted_id_token = enc_id
        cred.token_type = token_type
        cred.token_expires_at = token_expires_at
        if refresh_expires_at is not None:
            cred.refresh_expires_at = refresh_expires_at
        cred.revoked_at = None

        connection.token_expires_at = token_expires_at

        db.add(
            IntegrationAuditLog(
                id=uuid.uuid4(),
                organization_id=organization_id,
                connection_id=connection.id,
                business_id=connection.business_id,
                actor_user_id=actor_user_id,
                action="vault:credentials_stored",
                resource_type="integration_credential",
                resource_id=str(cred.id),
                payload={
                    "key_version": version,
                    "has_refresh_token": bool(cred.encrypted_refresh_token),
                    "access_token": "[REDACTED]",
                },
            )
        )
        await db.flush()
        return cred

    async def retrieve_credentials(
        self,
        db: AsyncSession,
        *,
        organization_id: uuid.UUID,
        connection_id: uuid.UUID,
    ) -> DecryptedCredentialBundle:
        stmt = select(IntegrationCredential).where(
            IntegrationCredential.connection_id == connection_id,
            IntegrationCredential.organization_id == organization_id,
        )
        cred = (await db.execute(stmt)).scalar_one_or_none()
        if not cred or cred.revoked_at is not None or not cred.encrypted_access_token:
            raise BasePlatformException(
                message="Connection credentials are missing or revoked. Reauthorization is required.",
                code="CREDENTIALS_UNAVAILABLE",
                status_code=401,
            )

        aad = self._build_aad(organization_id, connection_id)
        try:
            access_plain, key_ver = self.decrypt_secret(cred.encrypted_access_token, aad=aad)
            refresh_plain = (
                self.decrypt_secret(cred.encrypted_refresh_token, aad=aad)[0]
                if cred.encrypted_refresh_token
                else None
            )
            id_plain = (
                self.decrypt_secret(cred.encrypted_id_token, aad=aad)[0]
                if cred.encrypted_id_token
                else None
            )
        except Exception as exc:
            logger.error(f"Credential decryption failed for connection={connection_id}")
            raise BasePlatformException(
                message="Unable to decrypt connection credentials under current key configuration.",
                code="VAULT_DECRYPTION_FAILED",
                status_code=500,
            ) from exc

        return DecryptedCredentialBundle(
            connection_id=connection_id,
            organization_id=organization_id,
            access_token=access_plain,
            refresh_token=refresh_plain,
            id_token=id_plain,
            token_type=cred.token_type,
            token_expires_at=cred.token_expires_at,
            key_version=key_ver,
        )

    async def refresh_credentials(
        self,
        db: AsyncSession,
        *,
        organization_id: uuid.UUID,
        connection: IntegrationConnection,
        provider: IntegrationProvider,
        token_url: str,
        client_id: str,
        client_secret: str,
        actor_user_id: uuid.UUID | None = None,
    ) -> IntegrationCredential:
        bundle = await self.retrieve_credentials(
            db, organization_id=organization_id, connection_id=connection.id
        )
        if not provider.supports_refresh_token or not bundle.refresh_token:
            connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            connection.reauthorization_required_at = datetime.now(timezone.utc)
            connection.sanitized_last_error = "Provider or grant does not support refresh tokens; manual reauthorization required."
            await db.flush()
            raise BasePlatformException(
                message=connection.sanitized_last_error,
                code="REAUTHORIZATION_REQUIRED",
                status_code=401,
            )

        adapter = get_integration_adapter(provider.provider_key)
        try:
            refreshed = await adapter.refresh_token(
                provider_key=provider.provider_key,
                token_url=token_url,
                refresh_token=bundle.refresh_token,
                client_id=client_id,
                client_secret=client_secret,
            )
        except Exception as exc:
            connection.status = ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
            connection.health_status = HealthCheckStatus.UNHEALTHY.value
            connection.reauthorization_required_at = datetime.now(timezone.utc)
            connection.sanitized_last_error = f"Token refresh failed: {type(exc).__name__}"
            db.add(
                IntegrationAuditLog(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    connection_id=connection.id,
                    business_id=connection.business_id,
                    actor_user_id=actor_user_id,
                    action="vault:refresh_failed",
                    resource_type="integration_connection",
                    resource_id=str(connection.id),
                    payload={
                        "provider": provider.provider_key,
                        "status": "REAUTHORIZATION_REQUIRED",
                    },
                )
            )
            await db.flush()
            raise BasePlatformException(
                message="Upstream OAuth refresh failed; connection marked for reauthorization.",
                code="OAUTH_REFRESH_FAILED",
                status_code=401,
            ) from exc

        cred = await self.store_credentials(
            db,
            organization_id=organization_id,
            connection=connection,
            access_token=refreshed.access_token,
            refresh_token=refreshed.refresh_token or bundle.refresh_token,
            id_token=refreshed.id_token,
            token_type=refreshed.token_type,
            expires_in_seconds=refreshed.expires_in_seconds,
            refresh_expires_in_seconds=refreshed.refresh_expires_in_seconds,
            actor_user_id=actor_user_id,
        )
        connection.status = ConnectionLifecycleStatus.CONNECTED.value
        connection.health_status = HealthCheckStatus.HEALTHY.value
        connection.sanitized_last_error = None
        connection.reauthorization_required_at = None
        db.add(
            IntegrationAuditLog(
                id=uuid.uuid4(),
                organization_id=organization_id,
                connection_id=connection.id,
                business_id=connection.business_id,
                actor_user_id=actor_user_id,
                action="vault:credentials_refreshed",
                resource_type="integration_credential",
                resource_id=str(cred.id),
                payload={
                    "provider": provider.provider_key,
                    "rotated_refresh": bool(refreshed.refresh_token),
                },
            )
        )
        await db.flush()
        return cred

    async def revoke_credentials(
        self,
        db: AsyncSession,
        *,
        organization_id: uuid.UUID,
        connection: IntegrationConnection,
        provider: IntegrationProvider,
        revoke_url: str | None,
        client_id: str,
        client_secret: str,
        actor_user_id: uuid.UUID | None = None,
    ) -> bool:
        stmt = select(IntegrationCredential).where(
            IntegrationCredential.connection_id == connection.id,
            IntegrationCredential.organization_id == organization_id,
        )
        cred = (await db.execute(stmt)).scalar_one_or_none()
        revoked_upstream = False
        if cred and cred.encrypted_access_token and cred.revoked_at is None:
            aad = self._build_aad(organization_id, connection.id)
            try:
                access_plain, _ = self.decrypt_secret(cred.encrypted_access_token, aad=aad)
                adapter = get_integration_adapter(provider.provider_key)
                revoked_upstream = await adapter.revoke_token(
                    provider_key=provider.provider_key,
                    revoke_url=revoke_url,
                    token=access_plain,
                    client_id=client_id,
                    client_secret=client_secret,
                )
            except Exception:
                revoked_upstream = False

            now = datetime.now(timezone.utc)
            cred.encrypted_access_token = None
            cred.encrypted_refresh_token = None
            cred.encrypted_id_token = None
            cred.revoked_at = now

        connection.token_expires_at = None
        db.add(
            IntegrationAuditLog(
                id=uuid.uuid4(),
                organization_id=organization_id,
                connection_id=connection.id,
                business_id=connection.business_id,
                actor_user_id=actor_user_id,
                action="vault:credentials_revoked",
                resource_type="integration_connection",
                resource_id=str(connection.id),
                payload={
                    "provider": provider.provider_key,
                    "revoked_upstream": revoked_upstream,
                },
            )
        )
        await db.flush()
        return revoked_upstream

    async def rotate_encryption_key(
        self,
        db: AsyncSession,
        *,
        organization_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        force: bool = False,
    ) -> int:
        """
        Re-encrypts stored credentials for an organization using the active KMS key version
        and fresh 12-byte IVs.
        """
        target_version, _ = self._kms.get_active_key()
        stmt = select(IntegrationCredential).where(
            IntegrationCredential.organization_id == organization_id,
            IntegrationCredential.revoked_at.is_(None),
        )
        creds = list((await db.execute(stmt)).scalars().all())
        now = datetime.now(timezone.utc)
        rotated_count = 0

        for cred in creds:
            if not force and cred.key_version == target_version:
                continue
            aad = self._build_aad(organization_id, cred.connection_id)
            if cred.encrypted_access_token:
                plain_access, _ = self.decrypt_secret(cred.encrypted_access_token, aad=aad)
                cred.encrypted_access_token, _ = self.encrypt_secret(plain_access, aad=aad)
            if cred.encrypted_refresh_token:
                plain_refresh, _ = self.decrypt_secret(cred.encrypted_refresh_token, aad=aad)
                cred.encrypted_refresh_token, _ = self.encrypt_secret(plain_refresh, aad=aad)
            if cred.encrypted_id_token:
                plain_id, _ = self.decrypt_secret(cred.encrypted_id_token, aad=aad)
                cred.encrypted_id_token, _ = self.encrypt_secret(plain_id, aad=aad)
            cred.key_version = target_version
            cred.kms_key_ref = self._kms.kms_key_ref
            cred.last_rotated_at = now
            rotated_count += 1

        db.add(
            IntegrationAuditLog(
                id=uuid.uuid4(),
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                action="vault:encryption_key_rotated",
                resource_type="integration_credential",
                payload={
                    "target_key_version": target_version,
                    "rotated_count": rotated_count,
                },
            )
        )
        await db.flush()
        return rotated_count

    async def rotate_meta_page_tokens(
        self,
        db: AsyncSession,
        *,
        organization_id: uuid.UUID,
        force: bool = False,
    ) -> int:
        """Re-encrypts vaulted Meta Page Access Tokens using the active KMS key version."""
        from app.modules.integrations.meta.models import MetaFacebookPage

        target_version, _ = self._kms.get_active_key()
        page_rows = list(
            (
                await db.execute(
                    select(MetaFacebookPage).where(
                        MetaFacebookPage.organization_id == organization_id,
                        MetaFacebookPage.page_access_token_encrypted.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        rotated = 0
        for page in page_rows:
            if not force and page.token_key_version == target_version:
                continue
            if page.page_access_token_encrypted:
                page_aad = (
                    f"org:{organization_id}|conn:{page.connection_id}|page:{page.page_id}"
                ).encode("utf-8")
                plain_page_token, _ = self.decrypt_secret(
                    page.page_access_token_encrypted, aad=page_aad
                )
                page.page_access_token_encrypted, _ = self.encrypt_secret(
                    plain_page_token, aad=page_aad
                )
                page.token_key_version = target_version
                rotated += 1
        if rotated:
            await db.flush()
        return rotated
