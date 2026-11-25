# Secure Credential & Token Vault

**Document ID:** `INT-VAULT-2026-001`  
**Service:** `apps/backend/app/modules/integrations/vault.py` (`TokenVaultService`)

---

## 1. Cryptographic Design (`ARB-SEC-002` Compliant)

- **Cipher:** AES-256-GCM (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`).
- **Per-Write Nonce Uniqueness:** Every call to `encrypt_aes_256_gcm()` generates an independent 12-byte (96-bit) cryptographically random IV via `os.urandom(12)`. Static or sequential IVs are strictly prohibited.
- **Tenant & Connection AAD Binding:** Every ciphertext is authenticated with Additional Authenticated Data `b"org:<organization_id>|conn:<connection_id>"`, preventing encrypted blobs from ever decrypting if transplanted across tenants or connections.
- **Envelope Format:** `<key_version>:<base64url(iv_12B + ciphertext + auth_tag_16B)>`.

---

## 2. Key Management Provider & Production Warning

- `KeyManagementProvider` abstracts active/historical key retrieval.
- Locally (`INTEGRATION_KMS_PROVIDER=local_env`), `LocalEnvKeyManagementProvider` reads `AES_SECRET_KEY`, `AES_KEY_VERSION`, and optional `AES_ROTATION_KEYS`.
- **Production Deployment Mandate:** Local development env defaults MUST NOT be used in production (`Settings.validate_production_configuration()` rejects defaults at startup). Production clusters must inject high-entropy 32-byte keys or a managed KMS integration (AWS KMS / GCP Cloud KMS).

---

## 3. Lifecycle Methods & Key Rotation

- `store_credentials()` — Encrypts and persists access/refresh/ID tokens with fresh 12-byte IVs.
- `retrieve_credentials()` — Decrypts tokens for authorized backend services only (`DecryptedCredentialBundle` redacts fields in `__repr__`).
- `refresh_credentials()` — Exchanges valid refresh tokens and rotates credentials atomically.
- `revoke_credentials()` — Calls upstream revocation when supported and wipes ciphertext columns (`revoked_at = now`).
- `rotate_encryption_key()` — Re-encrypts stored non-revoked tenant credentials from historical keys in `AES_ROTATION_KEYS` onto the current `AES_KEY_VERSION` (`POST /api/v1/integrations/vault/rotate-key`).
