"""Local consent ledger with per-record HMACs and a tamper-evident audit chain.

HMAC provides integrity/authenticity, not encryption at rest. Protect the database,
embedding directory, key, backups, and host with appropriate OS and storage controls.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

import torch


class ConsentVaultError(RuntimeError):
    """Raised when the consent ledger or an owned embedding fails integrity checks."""


class ConsentVault:
    def __init__(self, db_path: str = "data/consent_vault.db", vault_dir: str = "data/embeddings"):
        key_env = os.environ.get("DREAMCO_VAULT_KEY", "").strip()
        key_file = os.environ.get("DREAMCO_VAULT_KEY_FILE", "").strip()
        if key_env and key_file:
            raise ConsentVaultError("Set only one of DREAMCO_VAULT_KEY or DREAMCO_VAULT_KEY_FILE.")
        key = key_env
        if key_file:
            secret_path = Path(key_file).expanduser()
            try:
                if not secret_path.is_file() or secret_path.stat().st_size > 4096:
                    raise ConsentVaultError("DREAMCO_VAULT_KEY_FILE must reference a regular secret file no larger than 4096 bytes.")
                key = secret_path.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeError) as exc:
                raise ConsentVaultError("DREAMCO_VAULT_KEY_FILE could not be read.") from exc
        if len(key.encode("utf-8")) < 32:
            raise ConsentVaultError("DREAMCO_VAULT_KEY or its secret file must contain at least 32 bytes; no fallback key is permitted.")
        self.key = key.encode("utf-8")
        self.db_path = Path(db_path)
        self.vault_dir = Path(vault_dir)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            os.chmod(self.db_path.parent, 0o700)
            os.chmod(self.vault_dir, 0o700)
        self._init_db()

    @contextmanager
    def _connect(self):
        """Yield a configured SQLite connection and always commit/close it."""
        conn = sqlite3.connect(self.db_path, timeout=15)
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("PRAGMA busy_timeout=15000")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self):
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
            CREATE TABLE IF NOT EXISTS invites(
              token_hash TEXT PRIMARY KEY, requester_id TEXT NOT NULL,
              project_id TEXT NOT NULL, expires_at REAL NOT NULL,
              redeemed_at REAL, redeemed_by TEXT,
              signature TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS identities(
              identity_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL,
              project_id TEXT NOT NULL, display_name TEXT NOT NULL,
              identity_type TEXT NOT NULL CHECK(identity_type IN ('self','friend','synthetic')),
              status TEXT NOT NULL CHECK(status IN ('verified','revoked')),
              face_path TEXT, voice_path TEXT, face_sha256 TEXT, voice_sha256 TEXT,
              created_at REAL NOT NULL, signature TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_events(
              sequence INTEGER PRIMARY KEY,
              event_type TEXT NOT NULL,
              subject_id TEXT NOT NULL,
              actor_id TEXT NOT NULL,
              project_id TEXT NOT NULL,
              occurred_at REAL NOT NULL,
              previous_hash TEXT NOT NULL,
              event_hash TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS audit_events_no_update
            BEFORE UPDATE ON audit_events
            BEGIN SELECT RAISE(ABORT, 'audit_events_are_append_only'); END;
            CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
            BEFORE DELETE ON audit_events
            BEGIN SELECT RAISE(ABORT, 'audit_events_are_append_only'); END;
            """)
            invite_columns = {row[1] for row in db.execute("PRAGMA table_info(invites)").fetchall()}
            if "signature" not in invite_columns:
                db.execute("ALTER TABLE invites ADD COLUMN signature TEXT NOT NULL DEFAULT ''")

    def _sign(self, payload: str) -> str:
        return hmac.new(self.key, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    @staticmethod
    def _canonical_json(value: dict) -> str:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    def _append_audit_event(
        self, db: sqlite3.Connection, event_type: str, subject_id: str, actor_id: str,
        project_id: str, occurred_at: Optional[float] = None,
    ) -> None:
        row = db.execute("SELECT COALESCE(MAX(sequence), 0) FROM audit_events").fetchone()
        sequence = int(row[0]) + 1
        previous = db.execute(
            "SELECT event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous[0] if previous else "0" * 64
        timestamp = time.time() if occurred_at is None else float(occurred_at)
        event = {
            "sequence": sequence,
            "event_type": event_type,
            "subject_id": subject_id,
            "actor_id": actor_id,
            "project_id": project_id,
            "occurred_at": timestamp,
            "previous_hash": previous_hash,
        }
        event_hash = self._sign("audit-event:v1:" + self._canonical_json(event))
        db.execute(
            "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (sequence, event_type, subject_id, actor_id, project_id, timestamp, previous_hash, event_hash),
        )

    def verify_audit_chain(self) -> bool:
        """Verify event links, record signatures, and event coverage.

        An independent trusted head anchor is still required to detect deletion of
        a complete database tail by an attacker with database-file write access.
        """
        previous_hash = "0" * 64
        expected_sequence = 1
        with self._connect() as db:
            rows = db.execute(
                """SELECT sequence,event_type,subject_id,actor_id,project_id,
                          occurred_at,previous_hash,event_hash
                   FROM audit_events ORDER BY sequence"""
            ).fetchall()
            identities = db.execute(
                """SELECT identity_id,owner_id,project_id,display_name,identity_type,status,
                          face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                   FROM identities"""
            ).fetchall()
            invites = db.execute(
                """SELECT token_hash,requester_id,project_id,expires_at,redeemed_at,redeemed_by,signature FROM invites"""
            ).fetchall()
        event_keys = set()
        for sequence, event_type, subject_id, actor_id, project_id, occurred_at, stored_previous, stored_hash in rows:
            if sequence != expected_sequence or not hmac.compare_digest(stored_previous, previous_hash):
                return False
            event = {
                "sequence": sequence,
                "event_type": event_type,
                "subject_id": subject_id,
                "actor_id": actor_id,
                "project_id": project_id,
                "occurred_at": occurred_at,
                "previous_hash": stored_previous,
            }
            expected_hash = self._sign("audit-event:v1:" + self._canonical_json(event))
            if not hmac.compare_digest(expected_hash, stored_hash):
                return False
            event_keys.add((event_type, subject_id, actor_id, project_id))
            previous_hash = stored_hash
            expected_sequence += 1

        for row in identities:
            identity_id, owner, project, name, kind, status, face_path, voice_path, face_hash, voice_hash, created, signature = row
            fields = self._identity_fields(
                identity_id, owner, project, name, kind, status,
                face_path, voice_path, face_hash, voice_hash, created,
            )
            if not hmac.compare_digest(self._identity_signature(fields), signature):
                return False
            if ("identity_enrolled", identity_id, owner, project) not in event_keys:
                return False
            if status == "revoked" and ("identity_revoked", identity_id, owner, project) not in event_keys:
                return False
            if status not in ("verified", "revoked"):
                return False
            for path_value, digest in ((face_path, face_hash), (voice_path, voice_hash)):
                if path_value is None:
                    if digest is not None:
                        return False
                    continue
                path = Path(path_value).resolve()
                if path.parent != self.vault_dir.resolve() or not path.is_file():
                    return False
                actual = self._file_hash(path)
                if not actual or not digest or not hmac.compare_digest(actual, digest):
                    return False

        for token_hash, requester, project, expires_at, redeemed_at, redeemed_by, signature in invites:
            fields = [token_hash, requester, project, expires_at, redeemed_at, redeemed_by]
            if not hmac.compare_digest(self._invite_signature(fields), signature):
                return False
            if ("invite_created", token_hash, requester, project) not in event_keys:
                return False
            if redeemed_at is not None and (
                not redeemed_by or ("invite_redeemed", token_hash, redeemed_by, project) not in event_keys
            ):
                return False
        return True

    @staticmethod
    def _file_hash(path: Optional[Path]) -> Optional[str]:
        if path is None:
            return None
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _identity_fields(
        identity_id, owner_id, project_id, name, kind, status,
        face_path, voice_path, face_sha256, voice_sha256, created_at,
    ) -> list:
        return [
            identity_id, owner_id, project_id, name, kind, status,
            face_path, voice_path, face_sha256, voice_sha256, created_at,
        ]

    def _identity_signature(self, fields: list) -> str:
        # Canonical JSON and a domain prefix avoid ambiguous or cross-protocol encodings.
        return self._sign("identity-record:v1:" + json.dumps(fields, separators=(",", ":"), ensure_ascii=False))

    def _invite_signature(self, fields: list) -> str:
        return self._sign("invite-record:v1:" + json.dumps(fields, separators=(",", ":"), ensure_ascii=False))

    def create_friend_invite(self, requester_id: str, project_id: str, ttl_hours: int = 48) -> str:
        if (
            not requester_id or len(requester_id) > 256
            or not project_id or len(project_id) > 256
            or not 1 <= ttl_hours <= 168
        ):
            raise ValueError("Valid requester, project, and TTL (1–168 hours) are required.")
        token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        expires_at = time.time() + ttl_hours * 3600
        fields = [digest, requester_id, project_id, expires_at, None, None]
        signature = self._invite_signature(fields)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO invites (token_hash,requester_id,project_id,expires_at,redeemed_at,redeemed_by,signature) "
                "VALUES (?, ?, ?, ?, NULL, NULL, ?)",
                (digest, requester_id, project_id, expires_at, signature),
            )
            self._append_audit_event(db, "invite_created", digest, requester_id, project_id)
        return token

    def enroll_self(
        self, owner_id: str, project_id: str, display_name: str,
        face_emb: Optional[torch.Tensor] = None, voice_emb: Optional[torch.Tensor] = None,
        explicit_consent: bool = False,
    ) -> str:
        if not explicit_consent:
            raise PermissionError("Self enrollment requires an explicit consent action.")
        return self._store(owner_id, project_id, display_name, "self", face_emb, voice_emb)

    def redeem_friend_invite(
        self, token: str, friend_user_id: str, display_name: str,
        face_emb: Optional[torch.Tensor] = None, voice_emb: Optional[torch.Tensor] = None,
        explicit_consent: bool = False,
    ) -> str:
        if not explicit_consent or not friend_user_id or len(friend_user_id) > 256:
            raise PermissionError("The invited friend must authenticate and explicitly consent.")
        if not token or len(token) > 256:
            raise PermissionError("Invite is invalid, expired, or already redeemed.")
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT requester_id,project_id,expires_at,redeemed_at,redeemed_by,signature
                   FROM invites WHERE token_hash=?""",
                (digest,),
            ).fetchone()
            if row is None:
                raise PermissionError("Invite is invalid, expired, or already redeemed.")
            requester_id, project_id, expires_at, redeemed_at, redeemed_by, signature = row
            original_fields = [digest, requester_id, project_id, expires_at, redeemed_at, redeemed_by]
            if not hmac.compare_digest(self._invite_signature(original_fields), signature):
                raise ConsentVaultError("Consent invite record signature mismatch.")
            if redeemed_at is not None or expires_at < time.time():
                raise PermissionError("Invite is invalid, expired, or already redeemed.")
            new_redeemed_at = time.time()
            new_fields = [digest, requester_id, project_id, expires_at, new_redeemed_at, friend_user_id]
            new_signature = self._invite_signature(new_fields)
            cur = db.execute(
                "UPDATE invites SET redeemed_at=?, redeemed_by=?, signature=? "
                "WHERE token_hash=? AND redeemed_at IS NULL",
                (new_redeemed_at, friend_user_id, new_signature, digest),
            )
            if cur.rowcount != 1:
                raise PermissionError("Invite was concurrently redeemed.")
            self._append_audit_event(db, "invite_redeemed", digest, friend_user_id, project_id)
        try:
            return self._store(friend_user_id, project_id, display_name, "friend", face_emb, voice_emb)
        except Exception:
            # Do not permanently consume an invite if identity persistence fails.
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute(
                    "SELECT requester_id,project_id,expires_at FROM invites WHERE token_hash=? AND redeemed_by=?",
                    (digest, friend_user_id),
                ).fetchone()
                if row:
                    requester_id, project_id, expires_at = row
                    fields = [digest, requester_id, project_id, expires_at, None, None]
                    db.execute(
                        "UPDATE invites SET redeemed_at=NULL, redeemed_by=NULL, signature=? "
                        "WHERE token_hash=? AND redeemed_by=?",
                        (self._invite_signature(fields), digest, friend_user_id),
                    )
                    self._append_audit_event(db, "invite_redemption_rolled_back", digest, friend_user_id, project_id)
            raise

    def _store(self, owner_id, project_id, name, kind, face_emb, voice_emb):
        if not owner_id or not project_id or not name or (face_emb is None and voice_emb is None):
            raise ValueError("Owner, project, display name, and at least one embedding are required.")
        identity_id = "id_" + secrets.token_hex(16)
        paths = {}
        hashes = {}
        try:
            for label, tensor in (("face", face_emb), ("voice", voice_emb)):
                if tensor is None:
                    paths[label] = hashes[label] = None
                    continue
                if not isinstance(tensor, torch.Tensor) or not bool(torch.isfinite(tensor).all()):
                    raise ValueError(f"{label} embedding must be a finite tensor.")
                path = self.vault_dir / f"{identity_id}_{label}.pt"
                tmp = path.with_suffix(".tmp")
                torch.save(tensor.detach().cpu(), tmp)
                if os.name == "posix":
                    os.chmod(tmp, 0o600)
                os.replace(tmp, path)
                paths[label] = str(path)
                hashes[label] = self._file_hash(path)

            created = time.time()
            fields = self._identity_fields(
                identity_id, owner_id, project_id, name, kind, "verified",
                paths["face"], paths["voice"], hashes["face"], hashes["voice"], created,
            )
            signature = self._identity_signature(fields)
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "INSERT INTO identities VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (*fields, signature),
                )
                self._append_audit_event(db, "identity_enrolled", identity_id, owner_id, project_id, created)
        except Exception:
            for path in paths.values():
                if path:
                    Path(path).unlink(missing_ok=True)
            raise
        return identity_id

    def revoke(self, identity_id: str, actor_user_id: str, project_id: Optional[str] = None):
        """Revoke only the owner's identity in its exact authorized project."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT owner_id,project_id,display_name,identity_type,status,
                          face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                   FROM identities WHERE identity_id=?""",
                (identity_id,),
            ).fetchone()
            if row is None:
                raise KeyError(identity_id)
            owner, stored_project, name, kind, status, fp, vp, fh, vh, created, signature = row
            fields = self._identity_fields(
                identity_id, owner, stored_project, name, kind, status, fp, vp, fh, vh, created,
            )
            expected = self._identity_signature(fields)
            if not hmac.compare_digest(expected, signature):
                raise ConsentVaultError("Consent identity record signature mismatch.")
            if owner != actor_user_id:
                raise PermissionError("Only the enrolled identity owner may revoke this consent.")
            if project_id is not None and stored_project != project_id:
                raise PermissionError("Identity does not belong to the authorized project.")
            if status == "revoked":
                return
            revoked_fields = self._identity_fields(
                identity_id, owner, stored_project, name, kind, "revoked", fp, vp, fh, vh, created,
            )
            revoked_signature = self._identity_signature(revoked_fields)
            db.execute(
                "UPDATE identities SET status='revoked', signature=? WHERE identity_id=?",
                (revoked_signature, identity_id),
            )
            self._append_audit_event(db, "identity_revoked", identity_id, actor_user_id, stored_project)

    def load_verified_embeddings(self, identity_id: str, project_id: str, device: str = "cpu"):
        with self._connect() as db:
            row = db.execute(
                """SELECT owner_id,project_id,display_name,identity_type,status,
                          face_path,voice_path,face_sha256,voice_sha256,created_at,signature
                   FROM identities WHERE identity_id=?""",
                (identity_id,),
            ).fetchone()
        if row is None:
            raise KeyError(identity_id)
        owner, project, name, kind, status, fp, vp, fh, vh, created, signature = row
        fields = self._identity_fields(
            identity_id, owner, project, name, kind, status, fp, vp, fh, vh, created,
        )
        expected = self._identity_signature(fields)
        if not hmac.compare_digest(expected, signature):
            raise ConsentVaultError("Consent identity record signature mismatch.")
        if status != "verified" or project != project_id:
            raise PermissionError("Identity consent is revoked or does not cover this project.")
        result = {
            "identity_id": identity_id, "display_name": name, "identity_type": kind,
            "face_emb": None, "voice_emb": None,
        }
        for label, path, digest in (("face", fp, fh), ("voice", vp, vh)):
            if path:
                resolved = Path(path).resolve()
                if resolved.parent != self.vault_dir.resolve() or not resolved.is_file():
                    raise ConsentVaultError("Embedding path is invalid or missing.")
                actual = self._file_hash(resolved)
                if not actual or not hmac.compare_digest(actual, digest):
                    raise ConsentVaultError("Embedding file integrity check failed.")
                tensor = torch.load(resolved, map_location=device, weights_only=True)
                if not isinstance(tensor, torch.Tensor) or not bool(torch.isfinite(tensor).all()):
                    raise ConsentVaultError("Embedding tensor is invalid.")
                result[label + "_emb"] = tensor
        return result
