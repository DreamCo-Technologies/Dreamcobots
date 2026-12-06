"""Local consent ledger with authenticated encryption for identity embeddings.

HMAC protects ledger integrity; AES-256-GCM protects embedding bytes at rest.
The master key is supplied by the deployment and is never generated or stored here.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Optional

import torch
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class ConsentVaultError(RuntimeError):
    pass


class ConsentVault:
    _ENVELOPE_MAGIC = b"DCV1"
    _NONCE_BYTES = 12
    _TAG_BYTES = 16
    _KEY_PURPOSE = b"dreamco-consent-vault-embedding-aes-256-gcm-v1"

    def __init__(self, db_path: str = "data/consent_vault.db", vault_dir: str = "data/embeddings"):
        key = os.environ.get("DREAMCO_VAULT_KEY", "")
        if len(key.encode("utf-8")) < 32:
            raise ConsentVaultError("DREAMCO_VAULT_KEY must contain at least 32 bytes; no fallback key is permitted.")
        self.key = key.encode("utf-8")
        # Domain-separated encryption key; the original key remains the ledger HMAC key.
        self.encryption_key = hmac.new(self.key, self._KEY_PURPOSE, hashlib.sha256).digest()
        self._aead = AESGCM(self.encryption_key)
        self.db_path = Path(db_path)
        self.vault_dir = Path(vault_dir)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.db_path.parent, 0o700)
            os.chmod(self.vault_dir, 0o700)
        except OSError as exc:
            raise ConsentVaultError("Consent vault directories must support restrictive permissions.") from exc
        self._init_db()
        try:
            os.chmod(self.db_path, 0o600)
        except OSError as exc:
            raise ConsentVaultError("Consent vault database must support restrictive permissions.") from exc

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA secure_delete=ON")
        return conn

    def _init_db(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS invites(
              token_hash TEXT PRIMARY KEY, requester_id TEXT NOT NULL,
              project_id TEXT NOT NULL, expires_at REAL NOT NULL,
              redeemed_at REAL, redeemed_by TEXT
            );
            CREATE TABLE IF NOT EXISTS identities(
              identity_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL,
              project_id TEXT NOT NULL, display_name TEXT NOT NULL,
              identity_type TEXT NOT NULL CHECK(identity_type IN ('self','friend','synthetic')),
              status TEXT NOT NULL CHECK(status IN ('verified','revoked')),
              face_path TEXT, voice_path TEXT, face_sha256 TEXT, voice_sha256 TEXT,
              created_at REAL NOT NULL, signature TEXT NOT NULL
            );
            """)

    def _sign(self, payload: str) -> str:
        return hmac.new(self.key, payload.encode(), hashlib.sha256).hexdigest()

    @staticmethod
    def _file_hash(path: Optional[Path]) -> Optional[str]:
        if path is None:
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def _aad(identity_id: str, label: str) -> bytes:
        return f"dreamco-consent-vault:v1:{identity_id}:{label}".encode("utf-8")

    def _encrypt_tensor(self, identity_id: str, label: str, tensor: torch.Tensor) -> bytes:
        if not isinstance(tensor, torch.Tensor) or not torch.isfinite(tensor).all():
            raise ValueError(f"{label} embedding must be a finite tensor.")
        buffer = io.BytesIO()
        torch.save(tensor.detach().cpu(), buffer)
        nonce = secrets.token_bytes(self._NONCE_BYTES)
        ciphertext = self._aead.encrypt(nonce, buffer.getvalue(), self._aad(identity_id, label))
        return self._ENVELOPE_MAGIC + nonce + ciphertext

    def _decrypt_tensor(self, identity_id: str, label: str, encrypted: bytes, device: str) -> torch.Tensor:
        minimum = len(self._ENVELOPE_MAGIC) + self._NONCE_BYTES + self._TAG_BYTES
        if len(encrypted) < minimum or not encrypted.startswith(self._ENVELOPE_MAGIC):
            raise ConsentVaultError("Embedding is not in the authenticated encrypted format; run the legacy migration.")
        offset = len(self._ENVELOPE_MAGIC)
        nonce = encrypted[offset:offset + self._NONCE_BYTES]
        ciphertext = encrypted[offset + self._NONCE_BYTES:]
        try:
            plaintext = self._aead.decrypt(nonce, ciphertext, self._aad(identity_id, label))
        except InvalidTag as exc:
            raise ConsentVaultError("Embedding authentication failed; data or associated identity metadata was altered.") from exc
        try:
            tensor = torch.load(io.BytesIO(plaintext), map_location=device, weights_only=True)
        except Exception as exc:
            raise ConsentVaultError("Authenticated embedding payload could not be decoded.") from exc
        if not isinstance(tensor, torch.Tensor) or not torch.isfinite(tensor).all():
            raise ConsentVaultError("Decrypted embedding is not a finite tensor.")
        return tensor

    def _write_private_file(self, path: Path, payload: bytes) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
            os.chmod(path, 0o600)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    def _signature_fields(self, fields) -> str:
        return self._sign("|".join("" if value is None else str(value) for value in fields))

    def create_friend_invite(self, requester_id: str, project_id: str, ttl_hours: int = 48) -> str:
        if not requester_id or not project_id or not 1 <= ttl_hours <= 168:
            raise ValueError("Valid requester, project, and TTL (1–168 hours) are required.")
        token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self._connect() as db:
            db.execute("INSERT INTO invites VALUES (?, ?, ?, ?, NULL, NULL)",
                       (digest, requester_id, project_id, time.time() + ttl_hours * 3600))
        return token

    def enroll_self(self, owner_id: str, project_id: str, display_name: str,
                    face_emb: Optional[torch.Tensor] = None,
                    voice_emb: Optional[torch.Tensor] = None,
                    explicit_consent: bool = False) -> str:
        if not explicit_consent:
            raise PermissionError("Self enrollment requires an explicit consent action.")
        return self._store(owner_id, project_id, display_name, "self", face_emb, voice_emb)

    def redeem_friend_invite(self, token: str, friend_user_id: str, display_name: str,
                             face_emb: Optional[torch.Tensor] = None,
                             voice_emb: Optional[torch.Tensor] = None,
                             explicit_consent: bool = False) -> str:
        if not explicit_consent or not friend_user_id:
            raise PermissionError("The invited friend must authenticate and explicitly consent.")
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self._connect() as db:
            row = db.execute("SELECT project_id, expires_at, redeemed_at FROM invites WHERE token_hash=?",
                             (digest,)).fetchone()
            if row is None or row[2] is not None or row[1] < time.time():
                raise PermissionError("Invite is invalid, expired, or already redeemed.")
            project_id = row[0]
            cur = db.execute("UPDATE invites SET redeemed_at=?, redeemed_by=? WHERE token_hash=? AND redeemed_at IS NULL",
                             (time.time(), friend_user_id, digest))
            if cur.rowcount != 1:
                raise PermissionError("Invite was concurrently redeemed.")
        return self._store(friend_user_id, project_id, display_name, "friend", face_emb, voice_emb)

    def _store(self, owner_id, project_id, name, kind, face_emb, voice_emb):
        if not owner_id or not project_id or not name or (face_emb is None and voice_emb is None):
            raise ValueError("Owner, project, display name, and at least one embedding are required.")
        identity_id = "id_" + secrets.token_hex(16)
        paths = {}
        hashes = {}
        written_paths = []
        try:
            for label, tensor in (("face", face_emb), ("voice", voice_emb)):
                if tensor is None:
                    paths[label] = hashes[label] = None
                    continue
                encrypted = self._encrypt_tensor(identity_id, label, tensor)
                path = self.vault_dir / f"{identity_id}_{label}.pt.enc"
                self._write_private_file(path, encrypted)
                written_paths.append(path)
                paths[label] = str(path)
                hashes[label] = self._file_hash(path)
            created = time.time()
            fields = [identity_id, owner_id, project_id, name, kind, "verified",
                      paths["face"], paths["voice"], hashes["face"], hashes["voice"], created]
            signature = self._signature_fields(fields)
            with self._connect() as db:
                db.execute("INSERT INTO identities VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (*fields, signature))
        except Exception:
            for path in written_paths:
                path.unlink(missing_ok=True)
            raise
        return identity_id

    def revoke(self, identity_id: str, actor_user_id: str):
        with self._connect() as db:
            row = db.execute("""SELECT owner_id,project_id,display_name,identity_type,status,
                face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                FROM identities WHERE identity_id=?""", (identity_id,)).fetchone()
            if row is None:
                raise KeyError(identity_id)
            owner, project, name, kind, status, face_path, voice_path, face_hash, voice_hash, created, signature = row
            fields = [identity_id, owner, project, name, kind, status,
                      face_path, voice_path, face_hash, voice_hash, created]
            if not hmac.compare_digest(self._signature_fields(fields), signature):
                raise ConsentVaultError("Consent ledger signature mismatch; revocation metadata was not trusted.")
            if owner != actor_user_id:
                raise PermissionError("Only the enrolled identity owner may revoke this consent.")
            if status == "revoked":
                return
            revoked_fields = [identity_id, owner, project, name, kind, "revoked",
                              face_path, voice_path, face_hash, voice_hash, created]
            revoked_signature = self._signature_fields(revoked_fields)
            result = db.execute(
                "UPDATE identities SET status='revoked',signature=? WHERE identity_id=? AND signature=?",
                (revoked_signature, identity_id, signature),
            )
            if result.rowcount != 1:
                raise ConsentVaultError("Identity changed during revocation; retry after reloading the record.")

    def migrate_legacy_plaintext_embeddings(self) -> dict[str, int]:
        """Encrypt legacy .pt files in place logically, then remove old plaintext files.

        Migration is explicit and idempotent. A row is updated only after every
        referenced legacy file has been authenticated against the old ledger and
        successfully written in encrypted form. Unreferenced legacy .pt leftovers
        from an interrupted prior migration are cleaned after the database commit.
        """
        with self._connect() as db:
            rows = db.execute("""SELECT identity_id,owner_id,project_id,display_name,identity_type,status,
                face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                FROM identities""").fetchall()
        migrated = 0
        for row in rows:
            identity_id, owner, project, name, kind, status, face_path, voice_path, face_hash, voice_hash, created, signature = row
            fields = [identity_id, owner, project, name, kind, status, face_path, voice_path, face_hash, voice_hash, created]
            signature_is_legacy_revocation = False
            if not hmac.compare_digest(self._signature_fields(fields), signature):
                # Older ConsentVault versions changed status to revoked without
                # re-signing the ledger. Accept only the exact prior verified record.
                if status == "revoked":
                    prior_fields = list(fields)
                    prior_fields[5] = "verified"
                    signature_is_legacy_revocation = hmac.compare_digest(
                        self._signature_fields(prior_fields), signature
                    )
                if not signature_is_legacy_revocation:
                    raise ConsentVaultError(f"Legacy consent ledger signature mismatch for {identity_id}.")
            replacements = {}
            old_paths = []
            new_paths = []
            committed = False
            try:
                for label, old_path, old_hash in (("face", face_path, face_hash), ("voice", voice_path, voice_hash)):
                    if not old_path or old_path.endswith(".pt.enc"):
                        continue
                    source = Path(old_path).resolve()
                    if source.parent != self.vault_dir.resolve() or not source.is_file():
                        raise ConsentVaultError("Legacy embedding path is invalid or missing.")
                    actual_hash = self._file_hash(source)
                    if not old_hash or not hmac.compare_digest(actual_hash, old_hash):
                        raise ConsentVaultError("Legacy embedding integrity check failed; migration stopped.")
                    tensor = torch.load(source, map_location="cpu", weights_only=True)
                    if not isinstance(tensor, torch.Tensor) or not torch.isfinite(tensor).all():
                        raise ConsentVaultError("Legacy embedding is not a finite tensor; migration stopped.")
                    target = self.vault_dir / f"{identity_id}_{label}.pt.enc"
                    encrypted = self._encrypt_tensor(identity_id, label, tensor)
                    self._write_private_file(target, encrypted)
                    new_paths.append(target)
                    replacements[f"{label}_path"] = str(target)
                    replacements[f"{label}_sha256"] = self._file_hash(target)
                    old_paths.append(source)
                if not replacements:
                    if signature_is_legacy_revocation:
                        repaired_signature = self._signature_fields(fields)
                        with self._connect() as db:
                            db.execute(
                                "UPDATE identities SET signature=? WHERE identity_id=? AND signature=?",
                                (repaired_signature, identity_id, signature),
                            )
                    continue
                next_face_path = replacements.get("face_path", face_path)
                next_voice_path = replacements.get("voice_path", voice_path)
                next_face_hash = replacements.get("face_sha256", face_hash)
                next_voice_hash = replacements.get("voice_sha256", voice_hash)
                next_fields = [identity_id, owner, project, name, kind, status,
                               next_face_path, next_voice_path, next_face_hash, next_voice_hash, created]
                next_signature = self._signature_fields(next_fields)
                with self._connect() as db:
                    result = db.execute("""UPDATE identities SET face_path=?,voice_path=?,face_sha256=?,voice_sha256=?,signature=?
                        WHERE identity_id=? AND signature=?""",
                        (next_face_path, next_voice_path, next_face_hash, next_voice_hash,
                         next_signature, identity_id, signature))
                    if result.rowcount != 1:
                        raise ConsentVaultError("Legacy identity changed during migration; no plaintext was removed.")
                committed = True
                migrated += 1
            except Exception:
                if not committed:
                    for new_path in new_paths:
                        new_path.unlink(missing_ok=True)
                raise
            # Metadata now points only to ciphertext. Cleanup failure is reported below;
            # it must never delete the newly committed encrypted files.
            for old_path in old_paths:
                try:
                    old_path.unlink(missing_ok=True)
                except OSError:
                    pass
        # Recover plaintext leftovers if a previous process stopped after committing metadata.
        with self._connect() as db:
            referenced = {Path(row[0]).resolve() for row in db.execute(
                "SELECT face_path FROM identities WHERE face_path IS NOT NULL UNION SELECT voice_path FROM identities WHERE voice_path IS NOT NULL"
            ).fetchall()}
        removed = 0
        remaining = 0
        for candidate in self.vault_dir.glob("*.pt"):
            if candidate.resolve() not in referenced:
                try:
                    candidate.unlink(missing_ok=True)
                    removed += 1
                except OSError:
                    remaining += 1
            elif not candidate.name.endswith(".pt.enc"):
                remaining += 1
        return {
            "identities_migrated": migrated,
            "orphan_plaintext_files_removed": removed,
            "legacy_plaintext_files_remaining": remaining,
        }

    def load_verified_embeddings(self, identity_id: str, project_id: str, device: str = "cpu"):
        with self._connect() as db:
            row = db.execute("""SELECT owner_id,project_id,display_name,identity_type,status,
                face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                FROM identities WHERE identity_id=?""", (identity_id,)).fetchone()
        if row is None:
            raise KeyError(identity_id)
        owner, project, name, kind, status, fp, vp, fh, vh, created, sig = row
        if status != "verified" or project != project_id:
            raise PermissionError("Identity consent is revoked or does not cover this project.")
        fields = [identity_id, owner, project, name, kind, status, fp, vp, fh, vh, created]
        expected = self._signature_fields(fields)
        if not hmac.compare_digest(expected, sig):
            raise ConsentVaultError("Consent ledger signature mismatch.")
        result = {"identity_id": identity_id, "display_name": name, "identity_type": kind,
                  "face_emb": None, "voice_emb": None}
        for label, path, digest in (("face", fp, fh), ("voice", vp, vh)):
            if path:
                p = Path(path).resolve()
                if p.parent != self.vault_dir.resolve() or not p.is_file():
                    raise ConsentVaultError("Embedding path is invalid or missing.")
                if not path.endswith(".pt.enc"):
                    raise ConsentVaultError("Legacy plaintext embedding is blocked; run migrate_legacy_plaintext_embeddings().")
                actual_hash = self._file_hash(p)
                if not digest or not hmac.compare_digest(actual_hash, digest):
                    raise ConsentVaultError("Embedding file integrity check failed.")
                result[label + "_emb"] = self._decrypt_tensor(identity_id, label, p.read_bytes(), device)
        return result
