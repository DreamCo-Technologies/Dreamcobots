"""Bridge selected, rights-reviewed Bootcamp sources into the local DatasetHub.

Discovery records are metadata-only. Training ingestion accepts only a separately
reviewed clean-room JSONL lesson dataset and still passes DatasetHub's own
license, privacy, quality, ownership, and lane gates.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

from buddy.datasets.hub import DatasetHub, DatasetPolicyError
from buddy.bootcamp.source_registry import (
    SourceKind, SourceRecord, SourceUse, evaluate_source,
)


TRAINING_CATEGORIES = {"study_guides", "verified_trajectories", "general_replay"}
TRAINING_SPLITS = {"train", "validation", "test"}


def _https(value: str) -> bool:
    parsed = urlparse(str(value or ""))
    return parsed.scheme == "https" and bool(parsed.netloc)


def _evidence_reference(value: str) -> bool:
    value = str(value or "").strip()
    return _https(value) or any(
        value.startswith(prefix) and len(value) > len(prefix)
        for prefix in ("rights-review:", "dreamco-authorship:", "inbound-license:")
    )


def _hash_rows(rows: list[dict[str, Any]]) -> str:
    canonical = "".join(
        json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n"
        for row in rows
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _source_kind_name(kind: SourceKind) -> str:
    return {
        SourceKind.BOOTCAMP: "dreamco_authored",
        SourceKind.HUGGING_FACE: "huggingface",
        SourceKind.WIKIPEDIA: "wikipedia",
        SourceKind.GOOGLE: "google_search",
        SourceKind.OTHER: "other",
    }[kind]


def record_source_candidate(
    hub: DatasetHub,
    source: SourceRecord,
    masterbot_id: int,
    query: str,
    *,
    commercial_training: bool = True,
) -> dict[str, Any]:
    """Persist source metadata only; never store fetched source bytes as training data."""
    if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
        raise DatasetPolicyError("source candidates require a canonical integer MasterBot ID")
    if not isinstance(source.kind, SourceKind):
        raise DatasetPolicyError("source candidates require a recognized source kind")
    if not _https(source.uri) or not isinstance(source.source_id, str) or not source.source_id.strip():
        raise DatasetPolicyError("source candidates require a non-empty ID and HTTPS URL")
    decision = evaluate_source(source, commercial_training=commercial_training)
    candidate_status = {
        SourceUse.DISCOVERY_ONLY: "DISCOVERY_ONLY",
        SourceUse.BLOCKED: "BLOCKED",
        SourceUse.TRAINING_CANDIDATE: "TRAINING_CANDIDATE",
        SourceUse.TRAINING_APPROVED: "TRAINING_CANDIDATE",
    }[decision.use]
    candidate = {
        "source": _source_kind_name(source.kind),
        "id": source.source_id,
        "url": source.uri,
        "name": source.title,
        "license": source.license_id,
        "rights_status": candidate_status,
        "metadata": {
            "content_sha256": source.content_sha256,
            "revision_id": source.revision_id,
            "owner_or_author": source.owner_or_author,
            "rights_basis": source.rights_basis,
            "permission_evidence": source.permission_evidence,
            "retrieved_at": source.retrieved_at,
            "terms_reviewed_at": source.terms_reviewed_at,
            "commercial_use": source.commercial_use,
            "redistribution_allowed": source.redistribution_allowed,
            "access_gated": source.access_gated,
            "gated_access_approved": source.gated_access_approved,
            "share_alike_required": source.share_alike_required,
            "share_alike_review_evidence": source.share_alike_review_evidence,
            "policy_decision": decision.use.value,
            "policy_reasons": list(decision.reasons),
            "policy_obligations": list(decision.obligations),
            "commercial_training": commercial_training,
            "content_stored": False,
        },
    }
    key = hub.record_external_candidate(candidate, masterbot_id, query)
    return {"candidate_key": key, "policy_decision": decision.use.value,
            "reasons": list(decision.reasons), "obligations": list(decision.obligations),
            "content_stored": False}


def record_google_discoveries(
    hub: DatasetHub,
    results: Iterable[dict[str, Any]],
    masterbot_id: int,
    query: str,
) -> list[dict[str, Any]]:
    """Record Google search results as discovery-only candidates, never training grants."""
    if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
        raise DatasetPolicyError("Google discovery requires a canonical integer MasterBot ID")
    recorded = []
    for item in results:
        uri = str(item.get("uri", "")).strip()
        if not _https(uri):
            continue
        candidate = {
            "source": "google_search",
            "id": uri,
            "url": uri,
            "name": str(item.get("title") or uri),
            "license": "",
            "rights_status": "DISCOVERY_ONLY",
            "metadata": {
                "publisher": str(item.get("publisher") or ""),
                "notice": "Search result metadata only; review the original publisher and license.",
                "content_stored": False,
            },
        }
        key = hub.record_external_candidate(candidate, masterbot_id, query)
        recorded.append({"candidate_key": key, "url": uri, "rights_status": "DISCOVERY_ONLY"})
    return recorded


def register_clean_room_lesson(
    hub: DatasetHub,
    source: SourceRecord,
    division_id: int,
    lesson_jsonl: str | Path,
    card: dict[str, Any],
    *,
    commercial_training: bool = True,
    max_bytes: int = 512 * 1024 * 1024,
) -> dict[str, Any]:
    """Register reviewed clean-room lesson rows after source and dataset approvals.

    Raw source bytes are never passed to DatasetHub. The JSONL must contain
    lesson rows carrying source/revision/hash and review references for each
    train, validation, and test record.
    """
    if isinstance(division_id, bool) or not isinstance(division_id, int) or not 1 <= division_id <= 65:
        raise DatasetPolicyError("clean-room lesson requires a canonical integer division ID")
    decision = evaluate_source(source, commercial_training=commercial_training)
    if decision.use is not SourceUse.TRAINING_APPROVED:
        raise DatasetPolicyError("source policy did not approve training: " + decision.use.value)

    if not isinstance(card, dict):
        raise DatasetPolicyError("clean-room dataset card must be an object")
    clean_room_review_id = str(card.get("clean_room_review_id", "")).strip()
    if not clean_room_review_id.startswith("clean-room-review:"):
        raise DatasetPolicyError("a distinct clean-room review reference is required")
    required = (
        "name", "owner", "license_url", "rights_evidence", "owner_approval_id",
    )
    missing = [field for field in required if not str(card.get(field, "")).strip()]
    if missing:
        raise DatasetPolicyError("missing clean-room approval fields: " + ", ".join(missing))
    if not _https(card["license_url"]) or not _https(source.uri):
        raise DatasetPolicyError("source and license references must be HTTPS")
    if card.get("source_id") != source.source_id or card.get("source_url") != source.uri:
        raise DatasetPolicyError("dataset card must bind the exact selected source identity and URL")
    if card.get("source_content_sha256") != source.content_sha256:
        raise DatasetPolicyError("dataset card must bind the exact selected source content hash")
    if card.get("source_revision", "") != source.revision_id:
        raise DatasetPolicyError("dataset card must bind the exact selected source revision")
    primary_id = card.get("primary_masterbot_id")
    if isinstance(primary_id, bool) or not isinstance(primary_id, int) or primary_id != division_id:
        raise DatasetPolicyError("dataset owner must match the explicitly selected canonical division")
    if not str(card.get("owner_approval_id", "")).startswith("owner-approval:"):
        raise DatasetPolicyError("an explicit owner-approval reference is required")
    if not _evidence_reference(card.get("rights_evidence", "")):
        raise DatasetPolicyError("rights_evidence must be an HTTPS URL or a controlled rights-review reference")
    if card.get("training_approved") is not True or card.get("rights_status") != "VERIFIED":
        raise DatasetPolicyError("training requires explicit approval and verified rights")
    if card.get("ai_training_allowed") is not True or card.get("content_rights_verified") is not True:
        raise DatasetPolicyError("explicit AI-training permission and content-rights verification are required")
    if card.get("privacy_review") != "PASSED":
        raise DatasetPolicyError("a passed privacy review is required")
    if card.get("owner_assignment_verified") is not True or card.get("contributor_rights_verified") is not True:
        raise DatasetPolicyError("owner assignment and contributor rights must be verified")

    path = Path(lesson_jsonl).expanduser()
    if path.is_symlink():
        raise DatasetPolicyError("clean-room lesson file must not be a symlink")
    path = path.resolve()
    if not path.is_file() or path.suffix.lower() != ".jsonl":
        raise DatasetPolicyError("clean-room lessons must be a local JSONL file")
    if max_bytes <= 0 or path.stat().st_size > max_bytes:
        raise DatasetPolicyError("clean-room lesson file exceeds configured size limit")

    collaborating = card.get("collaborating_masterbot_ids", [])
    if (not isinstance(collaborating, list)
            or any(isinstance(item, bool) or not isinstance(item, int) or not 1 <= item <= 65
                   for item in collaborating)
            or len(collaborating) != len(set(collaborating))
            or division_id in collaborating):
        raise DatasetPolicyError("collaborating MasterBot IDs must be unique canonical integers")
    try:
        max_duplicate_rate = float(card.get("max_duplicate_rate", 0.01))
    except (TypeError, ValueError) as exc:
        raise DatasetPolicyError("max_duplicate_rate must be numeric") from exc
    if not 0 <= max_duplicate_rate <= 0.01:
        raise DatasetPolicyError("clean-room training duplicate threshold cannot exceed 1 percent")

    by_split: dict[str, list[dict[str, Any]]] = {name: [] for name in TRAINING_SPLITS}
    lesson_ids: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetPolicyError(f"invalid clean-room JSONL line {line_number}") from exc
        if not isinstance(row, dict):
            raise DatasetPolicyError("clean-room lesson rows must be JSON objects")
        split = row.get("split")
        if split not in TRAINING_SPLITS:
            raise DatasetPolicyError("every clean-room lesson row must declare train, validation, or test split")
        if (isinstance(row.get("masterbot_id"), bool)
                or row.get("masterbot_id") != division_id):
            raise DatasetPolicyError("every clean-room lesson row must belong to the selected division")
        if row.get("source_id") != source.source_id:
            raise DatasetPolicyError("every clean-room lesson row must retain the source ID")
        if row.get("source_revision", "") != source.revision_id:
            raise DatasetPolicyError("every clean-room lesson row must retain the source revision")
        if row.get("source_content_sha256") != source.content_sha256:
            raise DatasetPolicyError("every clean-room lesson row must retain the source content hash")
        if row.get("clean_room_review_id") != clean_room_review_id:
            raise DatasetPolicyError("every clean-room lesson row must bind the approved clean-room review")
        lesson_id = str(row.get("clean_room_lesson_id", "")).strip()
        if not lesson_id or lesson_id in lesson_ids:
            raise DatasetPolicyError("every row requires a unique clean-room lesson ID")
        lesson_ids.add(lesson_id)
        if row.get("category") not in TRAINING_CATEGORIES:
            raise DatasetPolicyError("lesson category must be study_guides, verified_trajectories, or general_replay")
        text_value = row.get("content") or row.get("text") or row.get("title")
        messages = row.get("messages")
        has_messages = isinstance(messages, list) and any(
            isinstance(message, dict) and str(message.get("content", "")).strip()
            for message in messages
        )
        if not (isinstance(text_value, str) and text_value.strip()) and not has_messages:
            raise DatasetPolicyError("clean-room lesson row must contain non-empty teachable text or messages")
        if any(key in row for key in ("raw_source_text", "verbatim_source", "source_dump")):
            raise DatasetPolicyError("raw source dumps cannot be registered as clean-room lessons")
        by_split[split].append(row)

    if any(not by_split[split] for split in TRAINING_SPLITS):
        raise DatasetPolicyError("clean-room lesson dataset requires non-empty train, validation, and test splits")
    split_manifest = {
        f"{split}_sha256": _hash_rows(by_split[split])
        for split in ("train", "validation", "test")
    }

    internal_owned = (
        source.kind is SourceKind.BOOTCAMP
        and source.license_id.strip().lower() in {"proprietary", "all rights reserved", "dreamco_internal_owned", "dreamco-internal-owned"}
    )
    normalized_card = {
        **card,
        "source": "dreamco_authored" if internal_owned else _source_kind_name(source.kind),
        "license": "DREAMCO_INTERNAL_OWNED" if internal_owned else source.license_id,
        "data_plane": "dreamco_owned_training" if internal_owned else "licensed_training",
        "source_id": source.source_id,
        "source_url": source.uri,
        "source_revision": source.revision_id,
        "source_content_sha256": source.content_sha256,
        "primary_masterbot_id": division_id,
        "split_manifest": split_manifest,
        "training_approved": True,
        "rights_status": "VERIFIED",
        "holdout": False,
        "ai_training_allowed": True,
        "content_rights_verified": True,
        "privacy_review": "PASSED",
        "owner_assignment_verified": True,
        "contributor_rights_verified": True,
        "collaborating_masterbot_ids": collaborating,
        "max_duplicate_rate": max_duplicate_rate,
    }
    return hub.register(normalized_card, source_file=path)
