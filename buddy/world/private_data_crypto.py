"""Authenticated encryption for Buddy private location and itinerary payloads.

Keys are supplied by the host secret manager through an environment-injected
keyring. The active key encrypts new records; retained previous keys decrypt
older envelopes during rotation. AES-GCM authenticates ciphertext and metadata.
"""
from __future__ import annotations

import base64
import json
import os
import re
from typing import Any, Mapping

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_ID_RE = re.compile(r"[A-Za-z0-9._-]{1,64}\Z")
ENVELOPE_PREFIX = "enc:v2:"
NONCE_BYTES = 12
TAG_BYTES = 16


class PrivateDataCryptoError(ValueError):
    """Private-data encryption configuration or envelope is invalid."""


class AeadPrivateDataCodec:
    """AES-256-GCM codec with key IDs and decrypt-only rotation support."""

    def __init__(self, keys: dict[str, bytes], active_key_id: str) -> None:
        if not isinstance(keys, dict) or not 1 <= len(keys) <= 8:
            raise PrivateDataCryptoError("Private-data keyring must contain between one and eight keys.")
        if not isinstance(active_key_id, str) or not KEY_ID_RE.fullmatch(active_key_id):
            raise PrivateDataCryptoError("Active private-data key ID is invalid.")
        normalized: dict[str, bytes] = {}
        for key_id, key in keys.items():
            if not isinstance(key_id, str) or not KEY_ID_RE.fullmatch(key_id):
                raise PrivateDataCryptoError("Private-data key ID is invalid.")
            if not isinstance(key, bytes) or len(key) != 32:
                raise PrivateDataCryptoError("AES-256-GCM keys must contain exactly 32 bytes.")
            normalized[key_id] = key
        if active_key_id not in normalized:
            raise PrivateDataCryptoError("Active private-data key ID is absent from the keyring.")
        self._keys = normalized
        self.active_key_id = active_key_id

    @classmethod
    def from_environment(cls) -> "AeadPrivateDataCodec":
        raw_keyring = os.environ.get("BUDDY_WORLD_PRIVATE_DATA_KEYS", "")
        active_key_id = os.environ.get("BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID", "")
        if not raw_keyring or not active_key_id:
            raise PrivateDataCryptoError(
                "BUDDY_WORLD_PRIVATE_DATA_KEYS and BUDDY_WORLD_PRIVATE_DATA_ACTIVE_KEY_ID are required."
            )
        try:
            encoded_keys = json.loads(raw_keyring)
        except json.JSONDecodeError as exc:
            raise PrivateDataCryptoError("Private-data keyring environment value is invalid JSON.") from exc
        if not isinstance(encoded_keys, dict) or not 1 <= len(encoded_keys) <= 8:
            raise PrivateDataCryptoError("Private-data keyring must contain between one and eight keys.")
        keys: dict[str, bytes] = {}
        for key_id, encoded in encoded_keys.items():
            if not isinstance(encoded, str):
                raise PrivateDataCryptoError("Private-data key values must be base64 strings.")
            try:
                keys[key_id] = base64.b64decode(encoded, validate=True)
            except (ValueError, TypeError) as exc:
                raise PrivateDataCryptoError("Private-data key value is not valid base64.") from exc
        return cls(keys, active_key_id)

    @staticmethod
    def _aad(key_id: str, context: Mapping[str, str]) -> bytes:
        required_fields = {
            "location": ("tenant_id", "circle_id", "member_id"),
            "geofence": ("tenant_id", "circle_id", "fence_id"),
            "itinerary": ("tenant_id", "user_id", "trip_id"),
        }
        if not isinstance(context, Mapping):
            raise PrivateDataCryptoError("Private-data record context is required.")
        record_type = context.get("record_type")
        fields = required_fields.get(record_type)
        if fields is None or set(context) != {"record_type", *fields}:
            raise PrivateDataCryptoError("Private-data record context has an invalid shape.")
        normalized = {"record_type": record_type}
        for field in fields:
            value = context.get(field)
            if (
                not isinstance(value, str) or not value.strip()
                or len(value) > 128 or any(ord(char) < 32 for char in value)
            ):
                raise PrivateDataCryptoError("Private-data record context contains an invalid identity.")
            normalized[field] = value
        encoded_context = json.dumps(
            normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        return f"buddy-private-data:v2:{key_id}:{encoded_context}".encode("ascii")

    def seal(self, payload: dict[str, Any], context: Mapping[str, str]) -> str:
        if not isinstance(payload, dict):
            raise PrivateDataCryptoError("Private payload must be a JSON object.")
        try:
            plaintext = json.dumps(
                payload, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, RecursionError) as exc:
            raise PrivateDataCryptoError("Private payload must contain finite JSON-compatible values.") from exc
        if len(plaintext) > 12_000:
            raise PrivateDataCryptoError("Private payload exceeds the 12 KiB plaintext limit.")
        key_id = self.active_key_id
        nonce = os.urandom(NONCE_BYTES)
        ciphertext = AESGCM(self._keys[key_id]).encrypt(nonce, plaintext, self._aad(key_id, context))
        encoded = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii").rstrip("=")
        envelope = f"{ENVELOPE_PREFIX}{key_id}:{encoded}"
        if len(envelope) > 16_384:
            raise PrivateDataCryptoError("Encrypted private payload exceeds the storage envelope limit.")
        return envelope

    def open(self, envelope: str, context: Mapping[str, str]) -> dict[str, Any]:
        if not isinstance(envelope, str) or len(envelope) > 16_384:
            raise PrivateDataCryptoError("Private-data envelope is malformed or oversized.")
        parts = envelope.split(":", 3)
        if len(parts) != 4 or parts[0] != "enc" or parts[1] != "v2":
            raise PrivateDataCryptoError("Unsupported private-data envelope version.")
        key_id, encoded = parts[2], parts[3]
        if not KEY_ID_RE.fullmatch(key_id) or key_id not in self._keys:
            raise PrivateDataCryptoError("Private-data envelope references an unavailable key ID.")
        if not encoded or not re.fullmatch(r"[A-Za-z0-9_-]+", encoded):
            raise PrivateDataCryptoError("Private-data envelope encoding is invalid.")
        padded = encoded + "=" * (-len(encoded) % 4)
        try:
            packed = base64.b64decode(padded, altchars=b"-_", validate=True)
        except (ValueError, TypeError) as exc:
            raise PrivateDataCryptoError("Private-data envelope is not valid base64url.") from exc
        if len(packed) < NONCE_BYTES + TAG_BYTES:
            raise PrivateDataCryptoError("Private-data envelope is truncated.")
        nonce, ciphertext = packed[:NONCE_BYTES], packed[NONCE_BYTES:]
        try:
            plaintext = AESGCM(self._keys[key_id]).decrypt(nonce, ciphertext, self._aad(key_id, context))
            payload = json.loads(plaintext.decode("utf-8"))
        except Exception as exc:
            raise PrivateDataCryptoError("Private-data authentication or decryption failed.") from exc
        if not isinstance(payload, dict):
            raise PrivateDataCryptoError("Decrypted private payload must be a JSON object.")
        return payload
