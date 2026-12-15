"""Privacy-safe, evidence-linked engineering action traces for Buddy.

The ledger records observable tool/action facts and outcomes, never hidden
reasoning, credentials, raw Gmail bodies, or unrelated private content.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Mapping

_SCHEMA_VERSION = "dreamco.engineering_action_trace.v1"
_ALLOWED_STATUSES = {"PROPOSED", "UNVERIFIED", "FAILED", "BLOCKED", "VERIFIED"}
_ALLOWED_GMAIL_ACTIONS = {"search_threads", "get_thread"}
_SENSITIVE_KEY = re.compile(
    r"(?:password|passwd|secret|credential|authorization|cookie|private.?key|"
    r"api.?key|(?:^|[_-])token(?:$|[_-])|plaintext.?body|html.?body|message.?body|email.?body|attachment|raw.?email|"
    r"chain.?of.?thought|reasoning|prompt|instruction|"
    r"^body$|^content$|^query$)", re.IGNORECASE
)
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])")
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_TOKEN = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,})\b")
_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL)
_SHA = re.compile(r"^[0-9a-f]{40}$")


def _scrub_text(value: str, limit: int = 1000) -> str:
    value = _EMAIL.sub("[REDACTED_EMAIL]", value)
    value = _BEARER.sub("Bearer [REDACTED]", value)
    value = _TOKEN.sub("[REDACTED_TOKEN]", value)
    value = _PEM.sub("[REDACTED_PRIVATE_KEY]", value)
    value = re.sub(r"(?i)([?&](?:token|key|password|secret)=)[^&\s]+", r"\1[REDACTED]", value)
    return value[:limit]


def sanitize_mapping(value: Mapping[str, Any]) -> dict[str, Any]:
    """Copy a JSON-like mapping while dropping sensitive fields recursively."""
    if not isinstance(value, Mapping):
        raise ValueError("sanitized inputs must be a mapping")

    def clean(item: Any, depth: int = 0) -> Any:
        if depth > 8:
            return "[DEPTH_LIMIT]"
        if item is None or isinstance(item, (bool, int, float)):
            return item
        if isinstance(item, str):
            return _scrub_text(item, 512)
        if isinstance(item, Mapping):
            result = {}
            for key, child in item.items():
                if not isinstance(key, str):
                    continue
                if _SENSITIVE_KEY.search(key):
                    continue
                result[key[:80]] = clean(child, depth + 1)
            return result
        if isinstance(item, (list, tuple)):
            return [clean(child, depth + 1) for child in item[:100]]
        return "[UNSUPPORTED_VALUE]"

    return clean(value)


@dataclass(frozen=True)
class EngineeringActionTrace:
    event_id: str
    occurred_at: str
    repository: str
    branch: str
    commit_sha: str
    action_type: str
    tool_name: str
    input_summary: Mapping[str, Any]
    outcome_summary: str
    status: str
    file_refs: tuple[Mapping[str, str], ...] = ()
    curriculum_refs: tuple[str, ...] = ()
    workflow_ref: Mapping[str, str] = field(default_factory=dict)
    gmail_ref: Mapping[str, str] = field(default_factory=dict)
    evidence_refs: tuple[str, ...] = ()
    split: str = "excluded"
    permission_approved: bool = False
    source_rights_verified: bool = False
    privacy_reviewed: bool = False
    independent_holdout_id: str = ""
    reviewer_label: str = "unknown"
    recovery_event_id: str = ""


def _validate_event(event: EngineeringActionTrace) -> dict[str, Any]:
    if not isinstance(event, EngineeringActionTrace):
        raise ValueError("event must be an EngineeringActionTrace")
    for value, label in ((event.event_id, "event_id"), (event.repository, "repository"),
                         (event.branch, "branch"), (event.action_type, "action_type"),
                         (event.tool_name, "tool_name"), (event.outcome_summary, "outcome_summary")):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} is required")
    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{8,200}", event.event_id):
        raise ValueError("event_id must be a stable, non-sensitive identifier")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", event.repository):
        raise ValueError("repository must be owner/name")
    if not isinstance(event.commit_sha, str) or (event.commit_sha and not _SHA.fullmatch(event.commit_sha)):
        raise ValueError("commit_sha must be empty or a full lowercase 40-character SHA")
    if not isinstance(event.status, str) or event.status not in _ALLOWED_STATUSES:
        raise ValueError("status must be one of " + ", ".join(sorted(_ALLOWED_STATUSES)))
    if not isinstance(event.occurred_at, str):
        raise ValueError("occurred_at must be an ISO-8601 timestamp")
    try:
        timestamp = datetime.fromisoformat(event.occurred_at.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("occurred_at must be an ISO-8601 timestamp") from exc
    if timestamp.tzinfo is None:
        raise ValueError("occurred_at must include a timezone")
    if not isinstance(event.split, str) or event.split not in {"train", "holdout", "excluded"}:
        raise ValueError("split must be train, holdout, or excluded")
    if not isinstance(event.reviewer_label, str) or event.reviewer_label not in {"correct", "incorrect", "unknown"}:
        raise ValueError("reviewer_label must be correct, incorrect, or unknown")

    if not isinstance(event.gmail_ref, Mapping) or not isinstance(event.workflow_ref, Mapping):
        raise ValueError("gmail_ref and workflow_ref must be mappings")
    if any(type(flag) is not bool for flag in (event.permission_approved, event.source_rights_verified, event.privacy_reviewed)):
        raise ValueError("permission, rights, and privacy flags must be JSON booleans")
    if not isinstance(event.input_summary, Mapping):
        raise ValueError("input_summary must be a mapping")
    if not isinstance(event.file_refs, (tuple, list)) or not isinstance(event.curriculum_refs, (tuple, list)) or not isinstance(event.evidence_refs, (tuple, list)):
        raise ValueError("file_refs, curriculum_refs, and evidence_refs must be sequences")
    gmail = dict(event.gmail_ref)
    if gmail:
        if len(event.outcome_summary) > 240:
            raise ValueError("Gmail outcome_summary must be a short classification, not message content")
        action = gmail.get("action", "")
        if action not in _ALLOWED_GMAIL_ACTIONS:
            raise ValueError("Gmail traces are restricted to read-only search_threads/get_thread")
        classification = gmail.get("classification", "")
        if not isinstance(classification, str) or not re.fullmatch(r"[a-z0-9_]{1,80}", classification):
            raise ValueError("Gmail trace requires a short machine-readable classification")
        if event.outcome_summary != classification:
            raise ValueError("Gmail outcome_summary must equal its classification; message text is not stored")
        # Gmail thread IDs are private evidence pointers; they are never exported to training.
        gmail = {
            "action": action,
            "classification": classification,
            "thread_id": _scrub_text(str(gmail.get("thread_id", "")), 120),
        }

    files = []
    for ref in event.file_refs:
        if not isinstance(ref, Mapping):
            raise ValueError("file_refs entries must be mappings")
        path = ref.get("path", "")
        digest = ref.get("sha256", "")
        operation = ref.get("operation", "read")
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in Path(path).parts:
            raise ValueError("file reference path must be repository-relative")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("file reference sha256 must be a full lowercase digest")
        if operation not in {"read", "created", "updated", "deleted"}:
            raise ValueError("unsupported file reference operation")
        files.append({"path": _scrub_text(path, 240), "sha256": digest, "operation": operation})

    payload = {
        "schema": _SCHEMA_VERSION,
        "event_id": event.event_id,
        "occurred_at": timestamp.astimezone(timezone.utc).isoformat(),
        "repository": event.repository,
        "branch": _scrub_text(event.branch, 160),
        "commit_sha": event.commit_sha,
        "action_type": _scrub_text(event.action_type, 80),
        "tool_name": _scrub_text(event.tool_name, 120),
        "input_summary": sanitize_mapping(event.input_summary),
        "outcome_summary": _scrub_text(event.outcome_summary),
        "status": event.status,
        "file_refs": files,
        "curriculum_refs": [_scrub_text(str(x), 160) for x in event.curriculum_refs[:100]],
        "workflow_ref": sanitize_mapping(event.workflow_ref),
        "gmail_ref": gmail,
        "evidence_refs": [_scrub_text(str(x), 500) for x in event.evidence_refs[:100]],
        "split": event.split,
        "permission_approved": bool(event.permission_approved),
        "source_rights_verified": bool(event.source_rights_verified),
        "privacy_reviewed": bool(event.privacy_reviewed),
        "independent_holdout_id": _scrub_text(event.independent_holdout_id, 160),
        "reviewer_label": event.reviewer_label,
        "recovery_event_id": _scrub_text(event.recovery_event_id, 200),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    payload["trace_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return payload


def _connect(database: str | Path) -> sqlite3.Connection:
    path = Path(database).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS engineering_action_traces (
            event_id TEXT PRIMARY KEY,
            occurred_at TEXT NOT NULL,
            repository TEXT NOT NULL,
            status TEXT NOT NULL,
            trace_json TEXT NOT NULL,
            trace_sha256 TEXT NOT NULL
        )
    """)
    connection.execute("CREATE INDEX IF NOT EXISTS idx_action_trace_repo_time ON engineering_action_traces(repository, occurred_at)")
    return connection


def default_database_path() -> Path:
    """Keep private operational traces outside the repository by default."""
    return Path.home() / ".dreamco" / "engineering_action_traces.sqlite3"


def record_trace(event: EngineeringActionTrace, database: str | Path | None = None) -> bool:
    """Insert one immutable trace. Returns False for an already-recorded event ID."""
    payload = _validate_event(event)
    target = database or default_database_path()
    connection = _connect(target)
    try:
        with connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO engineering_action_traces(event_id, occurred_at, repository, status, trace_json, trace_sha256) VALUES (?, ?, ?, ?, ?, ?)",
                (payload["event_id"], payload["occurred_at"], payload["repository"], payload["status"],
                 json.dumps(payload, sort_keys=True, ensure_ascii=False), payload["trace_sha256"]),
            )
            return cursor.rowcount == 1
    finally:
        connection.close()


def list_traces(database: str | Path | None = None, repository: str | None = None) -> list[dict[str, Any]]:
    target = database or default_database_path()
    if not Path(target).expanduser().exists():
        return []
    connection = _connect(target)
    try:
        if repository:
            rows = connection.execute(
                "SELECT trace_json FROM engineering_action_traces WHERE repository = ? ORDER BY occurred_at, event_id",
                (repository,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT trace_json FROM engineering_action_traces ORDER BY occurred_at, event_id"
            ).fetchall()
    finally:
        connection.close()
    return [json.loads(row[0]) for row in rows]


def build_training_examples(database: str | Path | None = None, repository: str | None = None) -> list[dict[str, Any]]:
    """Export only independently reviewed, permissioned, privacy-safe train-split traces."""
    examples = []
    for event in list_traces(database, repository):
        if not (
            event["status"] == "VERIFIED"
            and event["split"] == "train"
            and event["permission_approved"]
            and event["source_rights_verified"]
            and event["privacy_reviewed"]
            and event["independent_holdout_id"]
            and event["reviewer_label"] == "correct"
        ):
            continue
        gmail_action = event["gmail_ref"].get("action", "")
        examples.append({
            "schema": "dreamco.buddy.engineering_action_example.v1",
            "example_id": event["event_id"],
            "task": {
                "action_type": event["action_type"],
                "tool_name": event["tool_name"],
                "input_summary": event["input_summary"],
            },
            "observed_result": event["outcome_summary"],
            "repository": event["repository"],
            "branch": event["branch"],
            "commit_sha": event["commit_sha"],
            "files": event["file_refs"],
            "curriculum_refs": event["curriculum_refs"],
            "workflow_ref": event["workflow_ref"],
            "gmail_tool_category": gmail_action,
            "evidence_refs": event["evidence_refs"],
            "trace_sha256": event["trace_sha256"],
        })
    return examples



def build_failure_recovery_examples(database: str | Path | None = None,
                                    repository: str | None = None) -> list[dict[str, Any]]:
    """Pair a reviewed failure with its independently verified corrective action."""
    events = list_traces(database, repository)
    by_id = {event["event_id"]: event for event in events}
    pairs = []
    for failed in events:
        if not (
            failed["status"] == "FAILED"
            and failed["split"] == "excluded"
            and failed["reviewer_label"] == "incorrect"
            and failed["permission_approved"]
            and failed["source_rights_verified"]
            and failed["privacy_reviewed"]
            and failed["independent_holdout_id"]
        ):
            continue
        recovery = by_id.get(failed.get("recovery_event_id", ""))
        if not recovery or not (
            recovery["status"] == "VERIFIED"
            and recovery["repository"] == failed["repository"]
            and recovery["split"] == "train"
            and recovery["permission_approved"]
            and recovery["source_rights_verified"]
            and recovery["privacy_reviewed"]
            and recovery["independent_holdout_id"]
            and recovery["reviewer_label"] == "correct"
        ):
            continue

        def public_step(event: dict[str, Any]) -> dict[str, Any]:
            return {
                "action_type": event["action_type"],
                "tool_name": event["tool_name"],
                "input_summary": event["input_summary"],
                "outcome_summary": event["outcome_summary"],
                "status": event["status"],
                "commit_sha": event["commit_sha"],
                "files": event["file_refs"],
                "workflow_ref": event["workflow_ref"],
                "gmail_tool_category": event["gmail_ref"].get("action", ""),
            }

        pairs.append({
            "schema": "dreamco.buddy.engineering_action_recovery.v1",
            "failure_event_id": failed["event_id"],
            "corrective_event_id": recovery["event_id"],
            "failed_step": public_step(failed),
            "verified_recovery": public_step(recovery),
            "recovery_evidence_sha256": recovery["trace_sha256"],
        })
    return pairs

def export_training_examples(output: str | Path, database: str | Path | None = None,
                             repository: str | None = None) -> int:
    examples = build_training_examples(database, repository)
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps({
        "schema": "dreamco.buddy.engineering_action_dataset.v1",
        "example_count": len(examples),
        "examples": examples,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, destination)
    return len(examples)
