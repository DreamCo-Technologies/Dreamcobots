"""Dual human/model teaching with fail-closed likeness consent and auditable receipts.

Media generation is deliberately adapter-driven: this module never writes fake WAV/MP4
files. A configured backend must return a real file and a matching SHA-256 digest.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import uuid
import wave
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import local
from typing import Literal

AssetType = Literal["voice", "image", "both"]
ConsentStatus = Literal["PENDING", "GRANTED", "REVOKED"]
Audience = Literal["human", "ai_model", "both"]
DatasetSplit = Literal["unassigned", "train", "validation", "holdout"]
ALLOWED_TRAINING_LICENSES = frozenset(
    {"CC0-1.0", "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC-BY-4.0"}
)


@dataclass(frozen=True)
class IdentityConsentRecord:
    consent_id: str
    owner_user_id: str
    grantee_user_id: str
    asset_type: AssetType
    asset_sha256: str
    status: ConsentStatus
    commercial_rights: bool
    created_at: float
    updated_at: float
    signature: str | None = None


@dataclass(frozen=True)
class LessonArtifact:
    lesson_id: str
    topic: str
    audience: Audience
    teacher_id: str
    human_script: str
    human_hints: list[str]
    model_training_prompt: str
    model_target_completion: str
    verification_test_code: str
    audio_output_path: str | None = None
    avatar_video_path: str | None = None
    evidence_sha256: str = ""
    dataset_split: DatasetSplit = "unassigned"
    training_rights_confirmed: bool = False
    source_license: str | None = None
    source_provenance: str | None = None
    privacy_reviewed: bool = False
    attribution_notice: str | None = None


class ConsentError(PermissionError):
    """Raised when identity permission is missing, invalid, or revoked."""


class MediaBackendError(RuntimeError):
    """Raised when a media adapter does not produce verifiable media."""


class DualTeacherEngine:
    """SQLite-backed dual pedagogy and likeness governance engine.

    Set BUDDY_CONSENT_HMAC_KEY to a high-entropy secret in production. HMAC is
    tamper-evident shared-secret signing, not a public-key/non-repudiation signature.
    The API layer must authenticate the owner before calling approve_consent().
    """

    def __init__(
        self,
        db_path: str | Path = "data/buddy_teacher_vault.db",
        output_dir: str | Path = "artifacts/lessons",
        consent_key: bytes | None = None,
        voice_backend: Callable[[str, Path, Path], Path] | None = None,
        avatar_backend: Callable[[str, Path, Path], Path] | None = None,
        asset_resolver: Callable[[str, str], Path] | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        configured = os.environ.get("BUDDY_CONSENT_HMAC_KEY")
        self._consent_key = consent_key or (configured.encode() if configured else None)
        self.voice_backend = voice_backend
        self.avatar_backend = avatar_backend
        self.asset_resolver = asset_resolver
        self._local = local()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS identity_consents (
                    consent_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    grantee_user_id TEXT NOT NULL,
                    asset_type TEXT NOT NULL CHECK(asset_type IN ('voice','image','both')),
                    asset_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('PENDING','GRANTED','REVOKED')),
                    commercial_rights INTEGER NOT NULL CHECK(commercial_rights IN (0,1)),
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    signature TEXT
                )
            """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS lesson_receipts (
                    lesson_id TEXT PRIMARY KEY,
                    topic TEXT NOT NULL,
                    audience TEXT NOT NULL,
                    teacher_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    evidence_sha256 TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
            """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS media_receipts (
                    media_id TEXT PRIMARY KEY,
                    lesson_id TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    consent_id TEXT NOT NULL,
                    output_sha256 TEXT NOT NULL,
                    output_path TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    FOREIGN KEY(lesson_id) REFERENCES lesson_receipts(lesson_id),
                    FOREIGN KEY(consent_id) REFERENCES identity_consents(consent_id)
                )
            """
            )

    @staticmethod
    def hash_bytes(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def _signature(
        self,
        consent_id: str,
        owner: str,
        grantee: str,
        asset_type: str,
        asset_hash: str,
        commercial_rights: bool,
        updated_at: float,
    ) -> str:
        if not self._consent_key or len(self._consent_key) < 32:
            raise ConsentError(
                "BUDDY_CONSENT_HMAC_KEY must be configured with at least 32 bytes"
            )
        message = json.dumps(
            [
                consent_id,
                owner,
                grantee,
                asset_type,
                asset_hash,
                commercial_rights,
                updated_at,
            ],
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
        return hmac.new(self._consent_key, message, hashlib.sha256).hexdigest()

    def register_teacher_asset(
        self,
        owner_user_id: str,
        grantee_user_id: str,
        asset_type: AssetType,
        raw_asset_bytes: bytes,
        commercial_rights: bool = False,
    ) -> IdentityConsentRecord:
        if (
            not owner_user_id.strip()
            or not grantee_user_id.strip()
            or not raw_asset_bytes
        ):
            raise ValueError("owner, grantee, and non-empty source asset are required")
        if asset_type not in ("voice", "image", "both"):
            raise ValueError("unsupported asset_type")
        now = time.time()
        record = IdentityConsentRecord(
            consent_id="cns_" + uuid.uuid4().hex,
            owner_user_id=owner_user_id,
            grantee_user_id=grantee_user_id,
            asset_type=asset_type,
            asset_sha256=self.hash_bytes(raw_asset_bytes),
            status="PENDING",
            commercial_rights=bool(commercial_rights),
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO identity_consents
                (consent_id,owner_user_id,grantee_user_id,asset_type,asset_sha256,status,
                 commercial_rights,created_at,updated_at,signature)
                VALUES (?,?,?,?,?,'PENDING',?,?,?,NULL)""",
                (
                    record.consent_id,
                    owner_user_id,
                    grantee_user_id,
                    asset_type,
                    record.asset_sha256,
                    int(record.commercial_rights),
                    now,
                    now,
                ),
            )
        return record

    def register_teacher_asset_file(
        self,
        owner_user_id: str,
        grantee_user_id: str,
        asset_type: AssetType,
        asset_path: str | Path,
        commercial_rights: bool = False,
    ) -> IdentityConsentRecord:
        """Register consent against the digest of an existing trusted source file."""
        source = Path(asset_path)
        if not source.is_file() or source.stat().st_size == 0:
            raise ValueError("source asset must be an existing non-empty file")
        return self.register_teacher_asset(
            owner_user_id,
            grantee_user_id,
            asset_type,
            source.read_bytes(),
            commercial_rights=commercial_rights,
        )

    def approve_consent(
        self, consent_id: str, owner_user_id: str, *, owner_authenticated: bool = False
    ) -> bool:
        if not owner_authenticated:
            raise ConsentError(
                "owner authentication is required before consent approval"
            )
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM identity_consents WHERE consent_id=?", (consent_id,)
            ).fetchone()
            if (
                not row
                or row["owner_user_id"] != owner_user_id
                or row["status"] != "PENDING"
            ):
                return False
            now = time.time()
            signature = self._signature(
                row["consent_id"],
                row["owner_user_id"],
                row["grantee_user_id"],
                row["asset_type"],
                row["asset_sha256"],
                bool(row["commercial_rights"]),
                now,
            )
            conn.execute(
                "UPDATE identity_consents SET status='GRANTED',updated_at=?,signature=? WHERE consent_id=? AND status='PENDING'",
                (now, signature, consent_id),
            )
            return True

    def revoke_consent(
        self, consent_id: str, owner_user_id: str, *, owner_authenticated: bool = False
    ) -> bool:
        if not owner_authenticated:
            raise ConsentError(
                "owner authentication is required before consent revocation"
            )
        with self._connect() as conn:
            row = conn.execute(
                "SELECT owner_user_id,status FROM identity_consents WHERE consent_id=?",
                (consent_id,),
            ).fetchone()
            if (
                not row
                or row["owner_user_id"] != owner_user_id
                or row["status"] == "REVOKED"
            ):
                return False
            conn.execute(
                "UPDATE identity_consents SET status='REVOKED',updated_at=?,signature=NULL WHERE consent_id=?",
                (time.time(), consent_id),
            )
            return True

    def _granted_consent(
        self, grantee: str, owner: str, required_type: str
    ) -> sqlite3.Row | None:
        if not self._consent_key:
            return None
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM identity_consents
                WHERE owner_user_id=? AND grantee_user_id=? AND status='GRANTED'
                ORDER BY updated_at DESC""",
                (owner, grantee),
            ).fetchall()
        for row in rows:
            if row["asset_type"] not in ("both", required_type) or not row["signature"]:
                continue
            expected = self._signature(
                row["consent_id"],
                row["owner_user_id"],
                row["grantee_user_id"],
                row["asset_type"],
                row["asset_sha256"],
                bool(row["commercial_rights"]),
                row["updated_at"],
            )
            if hmac.compare_digest(row["signature"], expected):
                return row
        return None

    def verify_likeness_permission(
        self, grantee_user_id: str, owner_user_id: str, required_type: str
    ) -> bool:
        if required_type not in ("voice", "image"):
            return False
        return (
            self._granted_consent(grantee_user_id, owner_user_id, required_type)
            is not None
        )

    def synthesize_teacher_media(
        self,
        lesson_id: str,
        script_text: str,
        requester_id: str,
        teacher_owner_id: str,
        *,
        use_voice: bool = True,
        use_avatar: bool = True,
        commercial_use: bool = False,
    ) -> dict[str, str | None]:
        outputs: dict[str, str | None] = {
            "audio_output_path": None,
            "avatar_video_path": None,
        }
        requests = [
            ("voice", use_voice, self.voice_backend, "audio_output_path", ".wav"),
            ("image", use_avatar, self.avatar_backend, "avatar_video_path", ".mp4"),
        ]
        for asset_type, enabled, backend, key, suffix in requests:
            if not enabled:
                continue
            consent = self._granted_consent(requester_id, teacher_owner_id, asset_type)
            if consent is None:
                raise ConsentError(
                    f"{asset_type} generation denied: valid granted consent is required"
                )
            if commercial_use and not bool(consent["commercial_rights"]):
                raise ConsentError(
                    f"{asset_type} commercial generation denied: commercial rights were not granted"
                )
            if self.asset_resolver is None:
                raise MediaBackendError(
                    "no trusted source-asset resolver is configured; likeness generation is blocked"
                )
            source_asset = Path(
                self.asset_resolver(consent["asset_sha256"], consent["owner_user_id"])
            )
            if not source_asset.is_file() or not source_asset.stat().st_size:
                raise MediaBackendError(
                    "trusted source asset is missing; likeness generation is blocked"
                )
            source_digest = hashlib.sha256(source_asset.read_bytes()).hexdigest()
            if not hmac.compare_digest(source_digest, consent["asset_sha256"]):
                raise ConsentError(
                    "source asset digest does not match the consented identity asset"
                )
            if backend is None:
                raise MediaBackendError(
                    f"no real {asset_type} synthesis backend is configured; nothing was created"
                )
            target = self.output_dir / f"{lesson_id}_{asset_type}{suffix}"
            produced = Path(backend(script_text, target, source_asset))
            if not produced.is_file() or produced.stat().st_size == 0:
                raise MediaBackendError(
                    f"{asset_type} backend did not produce a non-empty file"
                )
            if asset_type == "voice":
                try:
                    with wave.open(str(produced), "rb") as audio:
                        if (
                            audio.getnchannels() < 1
                            or audio.getframerate() < 1
                            or audio.getnframes() < 1
                        ):
                            raise MediaBackendError(
                                "voice backend output is not a playable WAV stream"
                            )
                except (wave.Error, EOFError) as exc:
                    raise MediaBackendError(
                        "voice backend output is not a valid WAV file"
                    ) from exc
            else:
                with produced.open("rb") as video:
                    header = video.read(16)
                if len(header) < 12 or header[4:8] != b"ftyp":
                    raise MediaBackendError(
                        "avatar backend output is not a valid ISO-BMFF/MP4 container"
                    )
            digest = hashlib.sha256(produced.read_bytes()).hexdigest()
            outputs[key] = str(produced)
            self._local.pending_media.append(
                (asset_type, consent["consent_id"], digest, str(produced))
            )
        return outputs

    def create_dual_lesson(
        self,
        *,
        topic: str,
        requester_id: str,
        teacher_owner_id: str,
        human_script: str,
        human_hints: list[str],
        model_training_prompt: str,
        model_target_completion: str,
        verification_test_code: str,
        audience: Audience = "both",
        use_voice: bool = False,
        use_avatar: bool = False,
        commercial_use: bool = False,
        dataset_split: DatasetSplit = "unassigned",
        training_rights_confirmed: bool = False,
        source_license: str | None = None,
        source_provenance: str | None = None,
        privacy_reviewed: bool = False,
        attribution_notice: str | None = None,
    ) -> LessonArtifact:
        if not topic.strip() or audience not in ("human", "ai_model", "both"):
            raise ValueError("topic and a supported audience are required")
        if audience in ("human", "both") and len(human_hints) != 3:
            raise ValueError("human lessons require exactly three progressive hints")
        if audience in ("ai_model", "both") and not all(
            (
                model_training_prompt.strip(),
                model_target_completion.strip(),
                verification_test_code.strip(),
            )
        ):
            raise ValueError(
                "model lessons require prompt, target completion, and executable verification code"
            )
        if dataset_split not in ("unassigned", "train", "validation", "holdout"):
            raise ValueError(
                "dataset_split must be unassigned, train, validation, or holdout"
            )
        if audience in ("ai_model", "both") and dataset_split != "unassigned":
            if not training_rights_confirmed:
                raise ValueError(
                    "model dataset export requires explicit training rights"
                )
            if source_license not in ALLOWED_TRAINING_LICENSES:
                raise ValueError(
                    "model dataset export requires a permissive commercial-use license"
                )
            if not source_provenance or not source_provenance.strip().startswith(
                "https://"
            ):
                raise ValueError(
                    "model dataset export requires an HTTPS source provenance URI"
                )
            if not privacy_reviewed:
                raise ValueError(
                    "model dataset export requires a completed privacy review"
                )
            if source_license == "CC-BY-4.0" and not (attribution_notice or "").strip():
                raise ValueError("CC-BY-4.0 model data requires an attribution notice")
        lesson_id = "lsn_" + uuid.uuid4().hex
        self._local.pending_media = []
        media = {"audio_output_path": None, "avatar_video_path": None}
        if audience in ("human", "both") and (use_voice or use_avatar):
            media = self.synthesize_teacher_media(
                lesson_id,
                human_script,
                requester_id,
                teacher_owner_id,
                use_voice=use_voice,
                use_avatar=use_avatar,
                commercial_use=commercial_use,
            )
        artifact = LessonArtifact(
            lesson_id=lesson_id,
            topic=topic,
            audience=audience,
            teacher_id=teacher_owner_id,
            human_script=human_script,
            human_hints=list(human_hints),
            model_training_prompt=model_training_prompt,
            model_target_completion=model_target_completion,
            verification_test_code=verification_test_code,
            audio_output_path=media["audio_output_path"],
            avatar_video_path=media["avatar_video_path"],
            dataset_split=dataset_split,
            training_rights_confirmed=training_rights_confirmed,
            source_license=source_license,
            source_provenance=source_provenance,
            privacy_reviewed=privacy_reviewed,
            attribution_notice=attribution_notice,
        )
        payload = json.dumps(asdict(artifact), sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(payload.encode()).hexdigest()
        artifact = LessonArtifact(**{**asdict(artifact), "evidence_sha256": digest})
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO lesson_receipts VALUES (?,?,?,?,?,?,?)",
                (
                    lesson_id,
                    topic,
                    audience,
                    teacher_owner_id,
                    json.dumps(asdict(artifact), sort_keys=True),
                    digest,
                    time.time(),
                ),
            )
            for (
                media_type,
                consent_id,
                media_hash,
                media_path,
            ) in self._local.pending_media:
                conn.execute(
                    "INSERT INTO media_receipts VALUES (?,?,?,?,?,?,?)",
                    (
                        "med_" + secrets.token_hex(12),
                        lesson_id,
                        media_type,
                        consent_id,
                        media_hash,
                        media_path,
                        time.time(),
                    ),
                )
        return artifact

    def export_sft_jsonl(
        self,
        output_jsonl_path: str | Path,
        split: Literal["train", "validation", "holdout"] = "train",
    ) -> int:
        if split not in ("train", "validation", "holdout"):
            raise ValueError(
                "SFT export requires an explicit train, validation, or holdout split"
            )
        output = Path(output_jsonl_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        count = 0
        with self._connect() as conn, output.open("w", encoding="utf-8") as stream:
            rows = conn.execute(
                "SELECT payload_json,evidence_sha256 FROM lesson_receipts ORDER BY created_at"
            ).fetchall()
            for row in rows:
                lesson = json.loads(row["payload_json"])
                if lesson["audience"] not in ("ai_model", "both"):
                    continue
                if lesson.get("dataset_split") != split:
                    continue
                if lesson.get("training_rights_confirmed") is not True:
                    continue
                if lesson.get("source_license") not in ALLOWED_TRAINING_LICENSES:
                    continue
                if (
                    not lesson.get("source_provenance", "").startswith("https://")
                    or lesson.get("privacy_reviewed") is not True
                ):
                    continue
                if (
                    lesson.get("source_license") == "CC-BY-4.0"
                    and not (lesson.get("attribution_notice") or "").strip()
                ):
                    continue
                stream.write(
                    json.dumps(
                        {
                            "messages": [
                                {
                                    "role": "system",
                                    "content": "You are Buddy, an expert AI engineer and teacher.",
                                },
                                {
                                    "role": "user",
                                    "content": lesson["model_training_prompt"],
                                },
                                {
                                    "role": "assistant",
                                    "content": lesson["model_target_completion"],
                                },
                            ],
                            "metadata": {
                                "lesson_id": lesson["lesson_id"],
                                "topic": lesson["topic"],
                                "evidence_sha256": row["evidence_sha256"],
                                "split": split,
                                "source_license": lesson["source_license"],
                                "source_provenance": lesson["source_provenance"],
                                "attribution_notice": lesson.get("attribution_notice"),
                            },
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                count += 1
        return count
