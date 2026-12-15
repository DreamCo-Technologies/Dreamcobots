"""Privacy-minimized, append-only AI engineering trajectory evidence.

Only structured action metadata is accepted. Raw email bodies, prompts, secrets,
credentials, personal identifiers, and private user content are rejected.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SCHEMA = "dreamco.buddy.engineering_trajectory.v1"
ACTION_KINDS = {
    "repository_inventory", "branch_verify", "file_inspect", "curriculum_validate",
    "workflow_inspect", "job_log_review", "email_alert_correlate", "root_cause_classify",
    "patch_create", "test_execute", "sandbox_execute", "ci_verify", "pr_update",
    "security_triage", "tokenizer_train", "model_weight_train", "model_evaluate",
    "report_grade", "blocker_classify",
}
OUTCOMES = {"success", "failure", "blocked", "partial"}
SOURCES = {"github", "gmail", "local_ci", "sandbox"}
RIGHTS = {"approved", "pending", "not_applicable", "blocked"}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SOURCE_REF = re.compile(r"^(github:(commit|pr|run|issue)/[A-Za-z0-9_./-]+|gmail:(thread|message)/[A-Za-z0-9_-]+|local_ci:[A-Za-z0-9_.:/-]+|sandbox:[A-Za-z0-9_.:/-]+)$")
_SENSITIVE = (
    re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~-]{12,}"),
    re.compile(r"(?i)\b(?:password|secret|api[_ -]?key|access[_ -]?token)\s*[:=]\s*\S+"),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
)


class TrajectoryPolicyError(ValueError):
    """An event violates privacy, provenance, or evidence policy."""


def _safe_text(value: str, field: str, limit: int = 500) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise TrajectoryPolicyError(f"{field} must be non-empty text of at most {limit} characters")
    if any(pattern.search(value) for pattern in _SENSITIVE):
        raise TrajectoryPolicyError(f"{field} contains a secret or personal identifier; store only redacted metadata")
    return value.strip()


@dataclass(frozen=True)
class EngineeringEvent:
    task_id: str
    source_system: str
    source_ref: str
    action_kind: str
    actor: str
    outcome: str
    summary: str
    lesson: str
    evidence_refs: tuple[str, ...]
    repository: str = ""
    branch: str = ""
    commit_sha: str = ""
    workflow_run_id: str = ""
    job_id: str = ""
    input_schema_sha256: str = ""
    rights_status: str = "pending"
    privacy_reviewed: bool = False
    owner_training_consent: bool = False
    shared_training_allowed: bool = False
    reviewer_id: str = ""
    reviewer_independence_verified: bool = False

    def validate(self) -> None:
        _safe_text(self.task_id, "task_id", 128)
        _safe_text(self.source_ref, "source_ref", 200)
        if self.source_system not in SOURCES or self.action_kind not in ACTION_KINDS:
            raise TrajectoryPolicyError("unknown source_system or action_kind")
        if not _SOURCE_REF.fullmatch(self.source_ref):
            raise TrajectoryPolicyError("source_ref must be a metadata-only GitHub, Gmail, CI, or sandbox identifier")
        if self.outcome not in OUTCOMES or self.rights_status not in RIGHTS:
            raise TrajectoryPolicyError("unknown outcome or rights status")
        if self.actor not in {"ai_assistant", "buddy", "human_reviewer", "ci"}:
            raise TrajectoryPolicyError("actor must be a controlled role")
        _safe_text(self.summary, "summary")
        _safe_text(self.lesson, "lesson")
        if self.repository and not _REPO.fullmatch(self.repository):
            raise TrajectoryPolicyError("repository must use owner/name form")
        if self.commit_sha and not _COMMIT.fullmatch(self.commit_sha):
            raise TrajectoryPolicyError("commit_sha must be a full 40-character Git SHA")
        for value, label in ((self.workflow_run_id, "workflow_run_id"), (self.job_id, "job_id")):
            if value and not value.isdigit():
                raise TrajectoryPolicyError(f"{label} must contain digits only")
        if self.input_schema_sha256 and not _SHA256.fullmatch(self.input_schema_sha256):
            raise TrajectoryPolicyError("input_schema_sha256 must be a SHA-256 digest")
        if not isinstance(self.evidence_refs, tuple) or len(self.evidence_refs) > 20:
            raise TrajectoryPolicyError("evidence_refs must be a tuple of at most 20 metadata references")
        for ref in self.evidence_refs:
            _safe_text(ref, "evidence_ref", 200)
            if not _SOURCE_REF.fullmatch(ref):
                raise TrajectoryPolicyError("evidence_refs must be metadata-only source identifiers")
        if self.shared_training_allowed and not (
            self.source_system in {"github", "local_ci", "sandbox"}
            and self.rights_status == "approved"
            and self.privacy_reviewed
        ):
            raise TrajectoryPolicyError("shared training requires approved source rights and privacy review")
        if self.source_system == "gmail" and self.shared_training_allowed:
            raise TrajectoryPolicyError("Gmail-derived events are private-owner only and cannot enter shared training")
        if self.owner_training_consent and not self.privacy_reviewed:
            raise TrajectoryPolicyError("owner-private training requires explicit privacy review")
        if self.reviewer_independence_verified and not self.reviewer_id:
            raise TrajectoryPolicyError("independent reviewer identity is required")


class EngineeringTrajectoryLedger:
    """Append-only SQLite ledger storing redacted action metadata and evidence refs."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS engineering_events (
                    event_id TEXT PRIMARY KEY,
                    schema TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    source_system TEXT NOT NULL,
                    source_ref TEXT NOT NULL,
                    action_kind TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    event_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS engineering_events_no_update
                BEFORE UPDATE ON engineering_events BEGIN
                    SELECT RAISE(ABORT, 'engineering trajectory ledger is append-only');
                END
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS engineering_events_no_delete
                BEFORE DELETE ON engineering_events BEGIN
                    SELECT RAISE(ABORT, 'engineering trajectory ledger is append-only');
                END
            """)

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def append(self, event: EngineeringEvent) -> dict[str, Any]:
        event.validate()
        payload = asdict(event)
        payload["evidence_refs"] = list(event.evidence_refs)
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        event_id = hashlib.sha256((SCHEMA + "\n" + canonical).encode("utf-8")).hexdigest()
        with self._connect() as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO engineering_events "
                "(event_id, schema, task_id, source_system, source_ref, action_kind, actor, outcome, event_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (event_id, SCHEMA, event.task_id, event.source_system, event.source_ref,
                 event.action_kind, event.actor, event.outcome, canonical),
            )
        return {"event_id": event_id, "inserted": cursor.rowcount == 1, "schema": SCHEMA}

    def list_events(self, *, training_scope: str = "all") -> list[dict[str, Any]]:
        if training_scope not in {"all", "shared", "owner_private"}:
            raise ValueError("training_scope must be all, shared, or owner_private")
        with self._connect() as db:
            rows = db.execute("SELECT event_json FROM engineering_events ORDER BY created_at, event_id").fetchall()
        events = [json.loads(row[0]) for row in rows]
        if training_scope == "shared":
            return [row for row in events if row["shared_training_allowed"] is True]
        if training_scope == "owner_private":
            return [row for row in events if row["owner_training_consent"] is True]
        return events

    def export_verified_trajectories(self, destination: str | Path) -> dict[str, Any]:
        """Export only reviewed, rights-approved, explicitly shared engineering records."""
        rows = self.list_events(training_scope="shared")
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps({"schema": "dreamco.verified_engineering_trajectory.v1", **row},
                            sort_keys=True, ensure_ascii=False) for row in rows]
        content = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
        destination.write_bytes(content)
        return {"path": destination.as_posix(), "records": len(rows),
                "sha256": hashlib.sha256(content).hexdigest(),
                "private_gmail_records_exported": 0}
