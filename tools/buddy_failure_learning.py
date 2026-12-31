#!/usr/bin/env python3
"""Failure classification, MasterBot routing, and verified lesson candidates for Buddy."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MEMORY = ROOT / "artifacts" / "failure-learning-memory.json"
SAFE_CLASSES = {
    "documentation",
    "formatting",
    "generated-index",
    "deterministic-test-fixture",
}
GATED_CLASSES = {
    "security",
    "permissions",
    "secrets",
    "production",
    "data-migration",
    "dependency-major",
    "billing",
}
ROUTES = {
    "security": [24, 56],
    "permissions": [56, 24],
    "secrets": [56, 24],
    "dependency-major": [4, 41],
    "generated-index": [41, 63],
    "formatting": [41, 63],
    "documentation": [41, 48],
    "deterministic-test-fixture": [63, 41],
    "test": [63, 41],
    "data": [7, 41],
    "database": [7, 4],
    "deployment": [4, 19],
    "infrastructure": [4, 19],
    "benchmark": [47, 63],
    "unknown": [62, 41],
}


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def fingerprint(observation: dict[str, Any]) -> str:
    parts = [
        _clean(observation.get(k))
        for k in ("repository", "workflow", "job", "failed_step")
    ]
    parts += [
        _clean(observation.get("failure_class", "unknown")),
        _clean(observation.get("error_signature")),
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]


def classify(observation: dict[str, Any]) -> str:
    explicit = _clean(observation.get("failure_class"))
    if explicit:
        return explicit.replace(" ", "-")
    text = " ".join(
        _clean(observation.get(k))
        for k in ("workflow", "job", "failed_step", "error_signature")
    )
    rules = [
        (
            "security",
            ("secret", "permission", "codeql", "vulnerability", "unauthorized"),
        ),
        (
            "dependency-major",
            ("dependency", "lockfile", "package version", "pip resolver"),
        ),
        (
            "generated-index",
            (
                "prospectus",
                "generated index",
                "inventory mismatch",
                "stale generated",
                "dataset route",
                "route index",
                "division model fleet",
                "generated artifact",
                "verify repaired indexes",
                "stale shard",
                "index drift",
            ),
        ),
        ("documentation", ("markdown", "link check", "documentation")),
        ("formatting", ("formatter", "format", "lint", "ruff", "black", "prettier")),
        ("deployment", ("deploy", "pages", "release")),
        ("database", ("database", "migration", "sql", "postgres", "sqlite")),
        ("data", ("dataset", "data pipeline", "etl", "schema drift")),
        ("benchmark", ("benchmark", "eval", "score regression")),
        ("test", ("assertion", "pytest", "unittest", "test failed")),
    ]
    for label, needles in rules:
        if any(n in text for n in needles):
            return label
    return "unknown"


def route_masterbots(kind: str) -> list[int]:
    return ROUTES.get(kind, ROUTES["unknown"])


def historical_candidates(
    observation: dict[str, Any], index: dict[str, Any], limit: int = 5
) -> list[dict[str, Any]]:
    """Return ranked history leads only; never mark or apply them as verified fixes."""
    if limit < 1:
        return []
    query = " ".join(
        _clean(observation.get(k))
        for k in ("workflow", "job", "failed_step", "error_signature", "failure_class")
    )
    terms = set(re.findall(r"[a-z0-9][a-z0-9_.-]{2,}", query.lower()))
    ranked = []
    for record in index.get("records", []):
        if (
            record.get("verified_fix") is not False
            or record.get("training_eligible") is not False
        ):
            continue
        record_terms = set(record.get("search_terms", []))
        overlap = terms & record_terms
        if not overlap:
            continue
        score = len(overlap)
        ranked.append((score, record))
    ranked.sort(key=lambda item: (-item[0], item[1].get("commit", "")))
    return [
        {
            "commit": record.get("commit", ""),
            "subject": record.get("subject", ""),
            "changed_paths": record.get("changed_paths", []),
            "test_paths": record.get("test_paths", []),
            "match_score": score,
            "learning_state": "HISTORICAL_CANDIDATE_REQUIRES_VERIFICATION",
            "verified_fix": False,
            "training_eligible": False,
            "investigation_only": True,
            "auto_apply_allowed": False,
        }
        for score, record in ranked[:limit]
    ]


def group_failure_observations(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Group exact sanitized log signatures across jobs without claiming causality.

    Workflow, job, failed-step, and classifier labels are context, not identity.
    Only an exact sanitized error-log digest within the same repository forms a
    candidate group. Raw logs and digest values are never copied into the report.
    """
    groups: dict[str, dict[str, Any]] = {}
    ungrouped: list[dict[str, Any]] = []
    for observation in observations:
        repository = _clean(observation.get("repository"))
        signature = _clean(observation.get("sanitized_error_signature"))
        signature_source = observation.get("signature_source")
        pr_number = observation.get("pr_number")
        head_sha = str(observation.get("head_sha") or "")
        if signature_source != "sanitized_job_log_sha256" or not re.fullmatch(
            r"[0-9a-f]{16,64}", signature
        ):
            ungrouped.append(
                {
                    "pr_number": pr_number,
                    "head_sha": head_sha or None,
                    "disposition": "NEEDS_TRUSTED_SANITIZED_LOG_SIGNATURE",
                }
            )
            continue
        kind = classify(observation)
        material = f"{repository}|{signature}"
        group_id = "rc-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:20]
        group = groups.setdefault(
            group_id,
            {
                "group_id": group_id,
                "repository": repository,
                "failure_class": kind,
                "failure_classes": [],
                "match_basis": "EXACT_NORMALIZED_SANITIZED_ERROR_SIGNATURE",
                "root_cause_status": "UNCONFIRMED_SHARED_SIGNATURE_CANDIDATE",
                "observation_count": 0,
                "pull_requests": [],
                "head_shas": [],
                "checks": [],
                "automatic_merge_allowed": False,
            },
        )
        group["observation_count"] += 1
        if kind not in group["failure_classes"]:
            group["failure_classes"].append(kind)
        if len(group["failure_classes"]) > 1:
            group["failure_class"] = "multiple"
        if pr_number is not None and pr_number not in group["pull_requests"]:
            group["pull_requests"].append(pr_number)
        if head_sha and head_sha not in group["head_shas"]:
            group["head_shas"].append(head_sha)
        check = {
            "workflow": str(observation.get("workflow") or "")[:160],
            "job": str(observation.get("job") or "")[:160],
            "failed_step": str(observation.get("failed_step") or "")[:200],
        }
        if check not in group["checks"]:
            group["checks"].append(check)
    ordered = sorted(
        groups.values(), key=lambda row: (-row["observation_count"], row["group_id"])
    )
    for group in ordered:
        group["failure_classes"].sort()
        group["pull_requests"].sort()
        group["head_shas"].sort()
        group["checks"].sort(
            key=lambda row: (row["workflow"], row["job"], row["failed_step"])
        )
    return {
        "schema": "dreamco.buddy_root_cause_candidates.v1",
        "grouping_policy": "Exact normalized sanitized error-signature matching within a repository; groups are investigation candidates, not confirmed root causes.",
        "groups": ordered,
        "ungrouped": ungrouped,
        "automatic_code_change_allowed": False,
        "automatic_merge_allowed": False,
    }


def recommend(
    observation: dict[str, Any],
    memory: dict[str, Any],
    historical_index: dict[str, Any] | None = None,
) -> dict[str, Any]:
    kind = classify(observation)
    key = fingerprint({**observation, "failure_class": kind})
    prior = next(
        (x for x in memory.get("incidents", []) if x.get("fingerprint") == key), None
    )
    verified = prior.get("verified_lesson") if prior else None
    gated = kind in GATED_CLASSES or bool(observation.get("production_impact"))
    auto = kind in SAFE_CLASSES and not gated
    return {
        "fingerprint": key,
        "failure_class": kind,
        "primary_masterbot_id": route_masterbots(kind)[0],
        "collaborating_masterbot_ids": route_masterbots(kind)[1:],
        "recurrence_count": int(prior.get("occurrence_count", 0)) + 1 if prior else 1,
        "prior_verified_lesson": verified,
        "recommended_action": (
            "reapply_verified_lesson_in_isolated_branch"
            if verified and auto
            else (
                "run_read_only_diagnostics_and_open_repair_pr"
                if auto
                else "escalate_for_human_approval_before_changes"
            )
        ),
        "automatic_code_change_allowed": bool(auto),
        "requires_human_approval": bool(gated or not auto),
        "must_verify": ["original_failure", "targeted_regression", "dependent_checks"],
        "historical_candidates": historical_candidates(
            {**observation, "failure_class": kind}, historical_index or {}
        ),
    }


def update_memory(
    memory: dict[str, Any], observation: dict[str, Any], verification: dict[str, Any]
) -> dict[str, Any]:
    if (
        verification.get("original_failure") is not True
        or verification.get("regressions") is not True
    ):
        raise ValueError(
            "A lesson can only be stored after original failure and regression checks pass."
        )
    result = dict(memory)
    incidents = list(result.get("incidents", []))
    kind = classify(observation)
    key = fingerprint({**observation, "failure_class": kind})
    item = next((x for x in incidents if x.get("fingerprint") == key), None)
    if item is None:
        item = {"fingerprint": key, "failure_class": kind, "occurrence_count": 0}
        incidents.append(item)
    item["occurrence_count"] = int(item.get("occurrence_count", 0)) + 1
    item["verified_lesson"] = {
        "root_cause": str(verification.get("root_cause", "")),
        "repair": str(verification.get("repair", "")),
        "evidence": list(verification.get("evidence", [])),
        "verified_at": str(verification.get("verified_at", "")),
    }
    result["schema"] = "dreamco.buddy_failure_learning_memory.v1"
    result["incidents"] = incidents
    return result


def build_training_candidate(
    observation: dict[str, Any], verification: dict[str, Any]
) -> dict[str, Any]:
    required = ("root_cause", "repair", "evidence")
    if (
        verification.get("original_failure") is not True
        or verification.get("regressions") is not True
    ):
        raise ValueError("Unverified failure repairs cannot become training examples.")
    if (
        verification.get("human_reviewed") is not True
        or verification.get("training_allowed") is not True
    ):
        raise ValueError("Human review and explicit training permission are required.")
    if (
        verification.get("contains_secrets") is not False
        or verification.get("contains_personal_data") is not False
    ):
        raise ValueError("Secrets and personal data must be affirmatively excluded.")
    if any(not verification.get(k) for k in required):
        raise ValueError("Root cause, repair and evidence are required.")
    kind = classify(observation)
    bots = route_masterbots(kind)
    return {
        "schema": "dreamco.failure_training_candidate.v1",
        "training_approved": False,
        "primary_masterbot_id": bots[0],
        "collaborating_masterbot_ids": bots[1:],
        "source_fingerprint": fingerprint({**observation, "failure_class": kind}),
        "instruction": f"Diagnose and repair this {kind} repository failure: {_clean(observation.get('error_signature'))}",
        "verified_lesson": {
            "root_cause": verification["root_cause"],
            "repair": verification["repair"],
            "evidence": list(verification["evidence"]),
        },
        "rights_status": "PENDING_DATASET_CARD_REVIEW",
        "note": "Candidate only. Register in a versioned dataset after provenance, rights, privacy, split and quality review.",
    }


def build_training_event(
    observation: dict[str, Any], verification: dict[str, Any]
) -> dict[str, Any]:
    """Export a verified repair as a dataset-builder-compatible, review-gated event."""
    if (
        verification.get("original_failure") is not True
        or verification.get("regressions") is not True
    ):
        raise ValueError(
            "Original failure and regression checks must both be verified."
        )
    if (
        verification.get("human_reviewed") is not True
        or verification.get("training_allowed") is not True
    ):
        raise ValueError("Human review and explicit training permission are required.")
    if verification.get("rights_status") != "VERIFIED":
        raise ValueError(
            "Rights must be affirmatively verified before dataset admission."
        )
    if (
        verification.get("contains_secrets") is not False
        or verification.get("contains_personal_data") is not False
    ):
        raise ValueError("Secrets and personal data must be affirmatively excluded.")
    if verification.get("third_party_content_included") is not False:
        raise ValueError("Third-party content must be affirmatively excluded.")
    required = ("root_cause", "repair", "source_url", "source_commit", "run_id")
    if any(not str(verification.get(key) or "").strip() for key in required):
        raise ValueError(
            "Root cause, repair, source URL, immutable commit and run ID are required."
        )
    commit = str(verification["source_commit"]).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Source commit must be an immutable 40-character SHA.")
    source_url = str(verification["source_url"]).strip()
    try:
        parsed = urlsplit(source_url)
        port = parsed.port
    except ValueError:
        raise ValueError(
            "Training evidence must use a canonical DreamCo GitHub commit URL."
        )
    parts = [part for part in parsed.path.split("/") if part]
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or port not in (None, 443)
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or len(parts) != 4
        or parts[:3] != ["DreamCo-Technologies", "Dreamcobots", "commit"]
        or parts[3].lower() != commit
    ):
        raise ValueError(
            "Training evidence must use the canonical DreamCo commit URL matching source_commit."
        )
    run_id = str(verification["run_id"]).strip()
    if not re.fullmatch(r"\d{1,20}", run_id):
        raise ValueError("Verification run ID must be numeric metadata.")
    criteria = [
        str(x).strip()
        for x in verification.get("acceptance_criteria", [])
        if str(x).strip()
    ]
    evidence = [
        str(x).strip() for x in verification.get("test_evidence", []) if str(x).strip()
    ]
    if not criteria or not evidence:
        raise ValueError(
            "At least one acceptance criterion and test evidence reference are required."
        )
    kind = classify(observation)
    bots = route_masterbots(kind)
    owner = int(verification.get("primary_masterbot_id", bots[0]))
    collaborators = [
        int(x)
        for x in verification.get("collaborating_masterbot_ids", bots[1:])
        if int(x) != owner
    ]
    task = str(
        verification.get("task")
        or f"Diagnose and repair this {kind} repository failure: {observation.get('error_signature', '')}"
    ).strip()
    lesson = " ".join(
        [
            f"Root cause: {verification['root_cause']}",
            f"Verified repair: {verification['repair']}",
            "Evidence: " + "; ".join(map(str, verification.get("evidence", []))),
        ]
    )
    if len(task) < 12 or len(lesson) < 30:
        raise ValueError(
            "Training task and verified lesson must contain substantive detail."
        )
    source_fingerprint = fingerprint({**observation, "failure_class": kind})
    event_id = (
        "repair-"
        + hashlib.sha256(f"{source_fingerprint}:{commit}:{run_id}".encode()).hexdigest()
    )
    return {
        "schema": "dreamco.verified_repair_training_event.v1",
        "event_id": event_id,
        "evidence_type": "verified_bug_fix",
        "source_url": source_url,
        "source_commit": commit,
        "source_fingerprint": source_fingerprint,
        "run_id": run_id,
        "primary_masterbot_id": owner,
        "collaborating_masterbot_ids": collaborators,
        "task": task,
        "verified_lesson": lesson,
        "acceptance_criteria": criteria,
        "test_evidence": evidence,
        "verified": True,
        "human_reviewed": True,
        "training_allowed": True,
        "rights_status": "VERIFIED",
        "contains_secrets": False,
        "contains_personal_data": False,
        "third_party_content_included": False,
        "dataset_admission": "CANDIDATE_ONLY_REQUIRES_DATASET_CARD_QUALITY_AND_SPLIT_REVIEW",
        "training_approved": False,
        "weights_trained": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--observation", required=True)
    parser.add_argument("--memory", default=str(DEFAULT_MEMORY))
    parser.add_argument("--historical-index")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    obs = json.loads(Path(args.observation).read_text())
    path = Path(args.memory)
    memory = json.loads(path.read_text()) if path.exists() else {"incidents": []}
    history = (
        json.loads(Path(args.historical_index).read_text())
        if args.historical_index
        else {}
    )
    result = recommend(obs, memory, history)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
