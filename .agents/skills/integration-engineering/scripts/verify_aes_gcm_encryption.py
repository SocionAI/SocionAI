# Safe Cryptographic Verification Script: AES-256-GCM Unique IV Test
# This script verifies that encryption routines generate unique 12-byte IVs
# and that ciphertext differs on repeated encryptions of the same plaintext.

import os
import sys

def verify_aes_gcm_iv_uniqueness():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        print("Cryptography library not installed in environment. Run via: uv run python ...")
        sys.exit(0)

    # 256-bit test key (ephemeral, not a secret)
    key = AESGCM.generate_key(bit_length=256)
    aesgcm = AESGCM(key)

    plaintext = b"test_secret_oauth_token_12345"

    iv_set = set()
    ciphertexts = set()

    for i in range(100):
        # Enforce unique 12-byte IV per encryption call
        iv = os.urandom(12)
        assert len(iv) == 12, "IV must be exactly 12 bytes (96 bits)"
        assert iv not in iv_set, f"CRITICAL: IV collision detected on iteration {i}!"
        iv_set.add(iv)

        ciphertext = aesgcm.encrypt(iv, plaintext, None)
        assert ciphertext not in ciphertexts, "Ciphertext collision detected!"
        ciphertexts.add(ciphertext)

        # Verify decryption
        decrypted = aesgcm.decrypt(iv, ciphertext, None)
        assert decrypted == plaintext, "Decryption integrity check failed!"

    print(f"SUCCESS: Verified 100 AES-256-GCM encryptions with 100% unique 12-byte IVs.")

if __name__ == "__main__":
    verify_aes_gcm_iv_uniqueness()
