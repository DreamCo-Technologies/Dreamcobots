"""Encrypted, portable .buddyvault bundle codec over the canonical vault store.

This module owns no database and never persists plaintext. Callers provide the
canonical vault's selected objects, an owner-scoped key provider, and an atomic
restore writer. The archive contains encrypted object payloads and an encrypted
manifest; all object bytes and metadata are authenticated before restore.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import os
import io
from pathlib import PurePosixPath
import uuid
import zipfile
from typing import Callable, Iterable

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_MAGIC = b"BUDDYVAULT1"
_OBJECT_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class BuddyVaultIntegrityError(ValueError):
    pass


class BuddyVaultBundleCodec:
    def __init__(self, key_provider: Callable[[str], bytes]):
        if key_provider is None:
            raise RuntimeError("FAIL-CLOSED: owner-scoped vault key provider is required.")
        self.key_provider = key_provider

    @staticmethod
    def _key(owner_id: str, key_provider: Callable[[str], bytes]) -> bytes:
        key = key_provider(owner_id)
        if not isinstance(key, bytes) or len(key) != 32:
            raise RuntimeError("FAIL-CLOSED: vault key provider must return a 256-bit data key.")
        return key

    @staticmethod
    def _aad(owner_id: str, object_id: str) -> bytes:
        return f"dreamco.buddyvault.v1:{owner_id}:{object_id}".encode("utf-8")

    def export_bundle(self, owner_id: str, objects: Iterable[dict]) -> bytes:
        if not owner_id:
            raise ValueError("Authenticated owner ID is required.")
        key = self._key(owner_id, self.key_provider)
        aead = AESGCM(key)
        manifest = {"schema": "dreamco.buddyvault.v1", "owner_id": owner_id, "objects": []}
        encrypted_objects: list[tuple[str, bytes]] = []
        seen: set[str] = set()
        for item in objects:
            object_id = str(item.get("object_id", ""))
            data = item.get("data")
            metadata = item.get("metadata", {})
            if not _OBJECT_ID.fullmatch(object_id) or object_id in seen:
                raise ValueError("Object IDs must be safe, unique identifiers.")
            if not isinstance(data, bytes) or not isinstance(metadata, dict):
                raise ValueError("Vault objects require byte content and object metadata.")
            seen.add(object_id)
            nonce = __import__("os").urandom(12)
            aad = self._aad(owner_id, object_id)
            ciphertext = aead.encrypt(nonce, data, aad)
            encrypted_objects.append((f"objects/{object_id}.enc", _MAGIC + nonce + ciphertext))
            manifest["objects"].append({
                "object_id": object_id,
                "metadata": metadata,
                "plaintext_sha256": hashlib.sha256(data).hexdigest(),
                "ciphertext_sha256": hashlib.sha256(ciphertext).hexdigest(),
                "nonce_b64": base64.b64encode(nonce).decode("ascii"),
                "encrypted_path": f"objects/{object_id}.enc",
            })
        manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest_nonce = __import__("os").urandom(12)
        manifest_ciphertext = aead.encrypt(manifest_nonce, manifest_bytes, self._aad(owner_id, "manifest"))
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.enc", _MAGIC + manifest_nonce + manifest_ciphertext)
            for name, payload in encrypted_objects:
                archive.writestr(name, payload)
        bundle = output.getvalue()
        self.verify_bundle(bundle, expected_owner_id=owner_id)
        return bundle

    def verify_bundle(self, bundle: bytes, *, expected_owner_id: str) -> dict:
        if not bundle or not expected_owner_id:
            raise ValueError("Bundle and expected owner are required.")
        key = self._key(expected_owner_id, self.key_provider)
        aead = AESGCM(key)
        try:
            with zipfile.ZipFile(io.BytesIO(bundle), "r") as archive:
                names = archive.namelist()
                if len(names) != len(set(names)) or "manifest.enc" not in names:
                    raise BuddyVaultIntegrityError("Bundle manifest is missing or archive paths are duplicated.")
                manifest_envelope = archive.read("manifest.enc")
                if not manifest_envelope.startswith(_MAGIC) or len(manifest_envelope) < len(_MAGIC) + 12 + 16:
                    raise BuddyVaultIntegrityError("Invalid encrypted manifest envelope.")
                nonce_start = len(_MAGIC)
                nonce = manifest_envelope[nonce_start:nonce_start + 12]
                manifest_plain = aead.decrypt(nonce, manifest_envelope[nonce_start + 12:],
                                               self._aad(expected_owner_id, "manifest"))
                manifest = json.loads(manifest_plain.decode("utf-8"))
                if manifest.get("schema") != "dreamco.buddyvault.v1" or manifest.get("owner_id") != expected_owner_id:
                    raise BuddyVaultIntegrityError("Bundle owner or schema mismatch.")
                records = manifest.get("objects")
                if not isinstance(records, list):
                    raise BuddyVaultIntegrityError("Bundle object manifest is invalid.")
                expected_paths = {"manifest.enc"}
                for record in records:
                    object_id = record.get("object_id", "")
                    path = record.get("encrypted_path", "")
                    if not _OBJECT_ID.fullmatch(object_id) or path != f"objects/{object_id}.enc":
                        raise BuddyVaultIntegrityError("Unsafe object path in manifest.")
                    if path in expected_paths or path not in names:
                        raise BuddyVaultIntegrityError("Bundle object is missing or duplicated.")
                    expected_paths.add(path)
                    envelope = archive.read(path)
                    if not envelope.startswith(_MAGIC) or len(envelope) < len(_MAGIC) + 12 + 16:
                        raise BuddyVaultIntegrityError("Invalid object encryption envelope.")
                    object_nonce = envelope[len(_MAGIC):len(_MAGIC) + 12]
                    ciphertext = envelope[len(_MAGIC) + 12:]
                    if hashlib.sha256(ciphertext).hexdigest() != record.get("ciphertext_sha256"):
                        raise BuddyVaultIntegrityError("Encrypted object checksum mismatch.")
                    plaintext = aead.decrypt(object_nonce, ciphertext, self._aad(expected_owner_id, object_id))
                    if hashlib.sha256(plaintext).hexdigest() != record.get("plaintext_sha256"):
                        raise BuddyVaultIntegrityError("Decrypted object checksum mismatch.")
                if set(names) != expected_paths:
                    raise BuddyVaultIntegrityError("Archive contains unmanifested files.")
                return {"verified": True, "owner_id": expected_owner_id,
                        "object_count": len(records),
                        "manifest_sha256": hashlib.sha256(manifest_plain).hexdigest()}
        except BuddyVaultIntegrityError:
            raise
        except Exception as exc:
            raise BuddyVaultIntegrityError("Bundle authentication or integrity verification failed.") from exc

    def restore_bundle(self, bundle: bytes, *, target_owner_id: str,
                       atomic_restore_writer) -> dict:
        """Restore through a transaction-capable canonical vault writer."""
        required_methods = ("begin", "write", "commit", "rollback")
        if atomic_restore_writer is None or any(
            not callable(getattr(atomic_restore_writer, name, None)) for name in required_methods
        ):
            raise RuntimeError("FAIL-CLOSED: canonical vault restore writer must implement begin/write/commit/rollback.")
        verification = self.verify_bundle(bundle, expected_owner_id=target_owner_id)
        key = self._key(target_owner_id, self.key_provider)
        aead = AESGCM(key)
        restored = 0
        atomic_restore_writer.begin(target_owner_id)
        try:
            with zipfile.ZipFile(io.BytesIO(bundle), "r") as archive:
                envelope = archive.read("manifest.enc")
                nonce = envelope[len(_MAGIC):len(_MAGIC) + 12]
                manifest_bytes = aead.decrypt(nonce, envelope[len(_MAGIC) + 12:],
                                              self._aad(target_owner_id, "manifest"))
                manifest = json.loads(manifest_bytes.decode("utf-8"))
                for record in manifest["objects"]:
                    item = archive.read(record["encrypted_path"])
                    item_nonce = item[len(_MAGIC):len(_MAGIC) + 12]
                    plaintext = aead.decrypt(item_nonce, item[len(_MAGIC) + 12:],
                                             self._aad(target_owner_id, record["object_id"]))
                    atomic_restore_writer.write(
                        target_owner_id, record["object_id"], plaintext, record["metadata"]
                    )
                    restored += 1
            atomic_restore_writer.commit()
        except Exception:
            atomic_restore_writer.rollback()
            raise
        return {"restored": restored, "owner_id": target_owner_id,
                "manifest_sha256": verification["manifest_sha256"]}

class BuddyVaultArchiveWriter:
    """Encrypt each authorized provider-export member before canonical-vault storage."""

    def __init__(self, *, key_provider: Callable[[str], bytes], encrypted_vault_writer: Callable,
                 max_object_bytes: int = 256_000_000, key_id_provider: Callable[[str], str] | None = None):
        if key_provider is None or encrypted_vault_writer is None:
            raise RuntimeError("FAIL-CLOSED: owner-scoped key provider and canonical encrypted-vault writer are required.")
        if max_object_bytes < 1:
            raise ValueError("max_object_bytes must be positive.")
        self.key_provider = key_provider
        self.encrypted_vault_writer = encrypted_vault_writer
        self.max_object_bytes = max_object_bytes
        self.key_id_provider = key_id_provider

    @staticmethod
    def _object_aad(owner_id: str, source_id: str, relative_path: str) -> bytes:
        return f"dreamco.buddyvault.object.v1:{owner_id}:{source_id}:{relative_path}".encode("utf-8")

    def __call__(self, owner_id: str, source_id: str, relative_path: str,
                 plaintext_stream, metadata: dict) -> None:
        path = PurePosixPath(relative_path)
        if not owner_id or not source_id or path.is_absolute() or ".." in path.parts or "\\" in relative_path:
            raise PermissionError("BLOCKED: unsafe owner, source, or archive object path.")
        plaintext = plaintext_stream.read(self.max_object_bytes + 1)
        if len(plaintext) > self.max_object_bytes:
            raise ValueError("Provider export object exceeds the configured size limit.")
        key = self.key_provider(owner_id)
        if not isinstance(key, bytes) or len(key) != 32:
            raise RuntimeError("FAIL-CLOSED: owner-scoped vault key must be 256 bits.")
        nonce = os.urandom(12)
        aad = self._object_aad(owner_id, source_id, relative_path)
        ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)
        envelope = _MAGIC + nonce + ciphertext
        encryption_metadata = {
            "algorithm": "AES-256-GCM",
            "nonce_b64": base64.b64encode(nonce).decode("ascii"),
            "plaintext_sha256": hashlib.sha256(plaintext).hexdigest(),
            "ciphertext_sha256": hashlib.sha256(ciphertext).hexdigest(),
            "aad_sha256": hashlib.sha256(aad).hexdigest(),
            "key_id": self.key_id_provider(owner_id) if self.key_id_provider else "owner-scoped-key-provider",
        }
        safe_metadata = dict(metadata)
        safe_metadata["training_allowed"] = False
        safe_metadata["encryption"] = encryption_metadata
        self.encrypted_vault_writer(
            owner_id, source_id, relative_path, io.BytesIO(envelope), safe_metadata
        )

    def decrypt_object(self, owner_id: str, source_id: str, relative_path: str,
                       encrypted_envelope: bytes, metadata: dict) -> bytes:
        encryption = metadata.get("encryption", {})
        if encryption.get("algorithm") != "AES-256-GCM":
            raise BuddyVaultIntegrityError("Unsupported or missing vault object encryption metadata.")
        if not encrypted_envelope.startswith(_MAGIC) or len(encrypted_envelope) < len(_MAGIC) + 12 + 16:
            raise BuddyVaultIntegrityError("Invalid encrypted vault object envelope.")
        nonce = encrypted_envelope[len(_MAGIC):len(_MAGIC) + 12]
        try:
            recorded_nonce = base64.b64decode(encryption.get("nonce_b64", ""), validate=True)
        except (ValueError, TypeError):
            raise BuddyVaultIntegrityError("Vault object nonce metadata is invalid.")
        if recorded_nonce != nonce:
            raise BuddyVaultIntegrityError("Vault object nonce metadata does not match its envelope.")
        ciphertext = encrypted_envelope[len(_MAGIC) + 12:]
        aad = self._object_aad(owner_id, source_id, relative_path)
        if hashlib.sha256(aad).hexdigest() != encryption.get("aad_sha256"):
            raise BuddyVaultIntegrityError("Vault object owner/path binding mismatch.")
        if hashlib.sha256(ciphertext).hexdigest() != encryption.get("ciphertext_sha256"):
            raise BuddyVaultIntegrityError("Vault object ciphertext checksum mismatch.")
        key = self.key_provider(owner_id)
        if not isinstance(key, bytes) or len(key) != 32:
            raise RuntimeError("FAIL-CLOSED: owner-scoped vault key must be 256 bits.")
        try:
            plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
        except Exception as exc:
            raise BuddyVaultIntegrityError("Vault object authentication failed.") from exc
        if hashlib.sha256(plaintext).hexdigest() != encryption.get("plaintext_sha256"):
            raise BuddyVaultIntegrityError("Vault object plaintext checksum mismatch.")
        return plaintext
