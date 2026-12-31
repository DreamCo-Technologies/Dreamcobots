"""Authenticated encryption callbacks for non-public Buddy cache payloads.

The key is supplied by the operator (base64-encoded 256-bit AES key); it is never
generated, logged, persisted, or committed by this module.
"""

from __future__ import annotations

import base64
import binascii
import os
from collections.abc import Callable

_MAGIC = b"BCA1"
_AAD = b"dreamco-buddy-cache:v1"


def build_aesgcm_callbacks(
    key_material: str | bytes,
) -> tuple[Callable[[bytes], bytes], Callable[[bytes], bytes]]:
    if isinstance(key_material, str):
        try:
            key = base64.b64decode(key_material, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError(
                "BUDDY_CACHE_ENCRYPTION_KEY must be base64-encoded 32-byte key material"
            ) from exc
    elif isinstance(key_material, bytes):
        key = key_material
    else:
        raise ValueError(  # noqa: TRY004 - callers handle one configuration error type
            "AES-GCM key material must be base64 text or bytes"
        )
    if len(key) != 32:
        raise ValueError("AES-GCM requires exactly 32 bytes of key material")
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise RuntimeError(
            "Install cryptography from requirements-cache-optional.txt for private cache encryption"
        ) from exc

    cipher = AESGCM(key)

    def protect(plaintext: bytes) -> bytes:
        if not isinstance(plaintext, bytes):
            raise TypeError("cache plaintext must be bytes")
        nonce = os.urandom(12)
        return _MAGIC + nonce + cipher.encrypt(nonce, plaintext, _AAD)

    def unprotect(payload: bytes) -> bytes:
        if not isinstance(payload, bytes) or len(payload) < len(_MAGIC) + 12 + 16:
            raise ValueError("invalid encrypted cache payload")
        if payload[: len(_MAGIC)] != _MAGIC:
            raise ValueError("unsupported encrypted cache payload version")
        nonce = payload[len(_MAGIC) : len(_MAGIC) + 12]
        ciphertext = payload[len(_MAGIC) + 12 :]
        return cipher.decrypt(nonce, ciphertext, _AAD)

    return protect, unprotect
