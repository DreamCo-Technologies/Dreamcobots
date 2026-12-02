"""Local consent ledger. HMAC protects integrity; it does not encrypt files."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Optional

import torch


class ConsentVaultError(RuntimeError):
    pass


class ConsentVault:
    def __init__(self, db_path: str = "data/consent_vault.db", vault_dir: str = "data/embeddings"):
        key = os.environ.get("DREAMCO_VAULT_KEY", "")
        if len(key.encode("utf-8")) < 32:
            raise ConsentVaultError("DREAMCO_VAULT_KEY must contain at least 32 bytes; no fallback key is permitted.")
        self.key = key.encode("utf-8")
        self.db_path = Path(db_path)
        self.vault_dir = Path(vault_dir)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.vault_dir, 0o700)
        except OSError:
            pass
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.execute("PRAGMA foreign_keys=ON")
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
        for label, tensor in (("face", face_emb), ("voice", voice_emb)):
            if tensor is None:
                paths[label] = hashes[label] = None
                continue
            if not isinstance(tensor, torch.Tensor) or not torch.isfinite(tensor).all():
                raise ValueError(f"{label} embedding must be a finite tensor.")
            path = self.vault_dir / f"{identity_id}_{label}.pt"
            tmp = path.with_suffix(".tmp")
            torch.save(tensor.detach().cpu(), tmp)
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
            paths[label] = str(path)
            hashes[label] = self._file_hash(path)
        created = time.time()
        fields = [identity_id, owner_id, project_id, name, kind, "verified",
                  paths["face"], paths["voice"], hashes["face"], hashes["voice"], created]
        signature = self._sign("|".join("" if x is None else str(x) for x in fields))
        try:
            with self._connect() as db:
                db.execute("INSERT INTO identities VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (*fields, signature))
        except Exception:
            for p in paths.values():
                if p:
                    Path(p).unlink(missing_ok=True)
            raise
        return identity_id

    def revoke(self, identity_id: str, actor_user_id: str, project_id: Optional[str] = None):
        """Revoke an identity only for its owner and, when supplied, its exact project."""
        with self._connect() as db:
            row = db.execute(
                "SELECT owner_id, project_id FROM identities WHERE identity_id=?",
                (identity_id,),
            ).fetchone()
            if row is None:
                raise KeyError(identity_id)
            if row[0] != actor_user_id:
                raise PermissionError("Only the enrolled identity owner may revoke this consent.")
            if project_id is not None and row[1] != project_id:
                raise PermissionError("Identity does not belong to the authorized project.")
            db.execute("UPDATE identities SET status='revoked' WHERE identity_id=?", (identity_id,))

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
        expected = self._sign("|".join("" if x is None else str(x) for x in fields))
        if not hmac.compare_digest(expected, sig):
            raise ConsentVaultError("Consent ledger signature mismatch.")
        result = {"identity_id": identity_id, "display_name": name, "identity_type": kind,
                  "face_emb": None, "voice_emb": None}
        for label, path, digest in (("face", fp, fh), ("voice", vp, vh)):
            if path:
                p = Path(path).resolve()
                if p.parent != self.vault_dir.resolve() or not p.is_file():
                    raise ConsentVaultError("Embedding path is invalid or missing.")
                if not hmac.compare_digest(self._file_hash(p), digest):
                    raise ConsentVaultError("Embedding file integrity check failed.")
                tensor = torch.load(p, map_location=device, weights_only=True)
                result[label + "_emb"] = tensor
        return result
