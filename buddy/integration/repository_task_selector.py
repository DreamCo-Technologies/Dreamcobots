"""Read-only, evidence-gated task routing; never issues repository dispatches."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from buddy.integration.cross_repo_dispatcher import CAPABILITY_TO_SPECIALIST_REPO

MAIN = "DreamCo-Technologies/Dreamcobots"
NATIVE_PROFILES = {
    MAIN: ("python",),
    CAPABILITY_TO_SPECIALIST_REPO["dreamco.c_embedded"]: ("c",),
    CAPABILITY_TO_SPECIALIST_REPO["dreamco.cpp_inference"]: ("cpp",),
    CAPABILITY_TO_SPECIALIST_REPO["dreamco.rust_runtime"]: ("rust",),
    CAPABILITY_TO_SPECIALIST_REPO["dreamco.swift_platform"]: ("swift",),
}
KNOWN = frozenset({MAIN, *CAPABILITY_TO_SPECIALIST_REPO.values()})
OWNERSHIP_HINTS = {
    "dreamco.orchestration": MAIN,
    "dreamco.embedded_control": CAPABILITY_TO_SPECIALIST_REPO["dreamco.c_embedded"],
    "dreamco.inference": CAPABILITY_TO_SPECIALIST_REPO["dreamco.cpp_inference"],
    "dreamco.memory_safe_systems": CAPABILITY_TO_SPECIALIST_REPO[
        "dreamco.rust_runtime"
    ],
    "dreamco.apple_ui": CAPABILITY_TO_SPECIALIST_REPO["dreamco.swift_platform"],
}
TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}")
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
LANGUAGES = frozenset(
    {"python", "c", "cpp", "rust", "swift", "kotlin", "go", "typescript", "javascript"}
)
PLATFORMS = frozenset(
    {"linux", "macos", "ios", "windows", "android", "embedded", "wasm"}
)


@dataclass(frozen=True)
class TaskRequirements:
    capability: str
    platform: str
    hardware_cohort: str
    workload_sha256: str
    protocol_sha256: str
    feature_ids: tuple[str, ...]
    languages: tuple[str, ...]
    max_p95_ns: int | None = None


EvidenceVerifier = Callable[[str, str, TaskRequirements], Mapping[str, Any] | None]


def _valid_token(value: Any) -> bool:
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def _validate(task: TaskRequirements) -> None:
    if not isinstance(task, TaskRequirements):
        raise TypeError("task must be structured requirements")
    if (
        not _valid_token(task.capability)
        or not isinstance(task.platform, str)
        or task.platform not in PLATFORMS
        or not _valid_token(task.hardware_cohort)
        or not isinstance(task.workload_sha256, str)
        or not DIGEST.fullmatch(task.workload_sha256)
        or not isinstance(task.protocol_sha256, str)
        or not DIGEST.fullmatch(task.protocol_sha256)
    ):
        raise ValueError("invalid task comparison contract")
    for values in (task.feature_ids, task.languages):
        if (
            not isinstance(values, tuple)
            or not 1 <= len(values) <= 64
            or any(not _valid_token(value) for value in values)
            or len(set(values)) != len(values)
        ):
            raise ValueError("invalid or duplicated task requirement")
    if not set(task.languages) <= LANGUAGES:
        raise ValueError("unknown target language")
    if task.max_p95_ns is not None and (
        type(task.max_p95_ns) is not int or not 0 < task.max_p95_ns <= 10**15
    ):
        raise ValueError("invalid latency limit")


def select_repository(
    task: TaskRequirements,
    *,
    authorized_repositories: frozenset[str],
    current_revisions: Mapping[str, str],
    evidence_verifier: EvidenceVerifier | None = None,
) -> dict[str, Any]:
    """Rank only comparable trusted receipts, not arbitrary request-supplied evidence.

    The service caller must derive authorized repositories and revisions from its
    authenticated owner/user policy and trusted repository inventory. It must
    install an independent verifier that returns task-bound measured evidence,
    or leave it unset. Selection is advisory; existing dispatch authorization
    remains separate and mandatory.
    """
    _validate(task)
    if (
        not isinstance(authorized_repositories, frozenset)
        or not authorized_repositories <= KNOWN
    ):
        raise ValueError("authorization inventory contains unknown repositories")
    if not isinstance(current_revisions, Mapping) or set(current_revisions) - KNOWN:
        raise ValueError("revision inventory contains unknown repositories")
    # Include the core as well as known native languages without asserting that
    # either implements the requested task; the verifier must prove capability.
    candidates = sorted(
        repo
        for repo in authorized_repositories
        if (
            repo in NATIVE_PROFILES
            and set(task.languages).intersection(NATIVE_PROFILES[repo])
        )
        or (
            repo not in NATIVE_PROFILES
            and repo == CAPABILITY_TO_SPECIALIST_REPO.get(task.capability)
        )
    )
    preferred = OWNERSHIP_HINTS.get(
        task.capability, CAPABILITY_TO_SPECIALIST_REPO.get(task.capability)
    )
    results = []
    for repo in candidates:
        revision = current_revisions.get(repo)
        result: dict[str, Any] = {
            "repository": repo,
            "status": "CANDIDATE_ONLY",
            "revision": None,
        }
        if not isinstance(revision, str) or not SHA.fullmatch(revision):
            result["status"] = "CURRENT_REVISION_REQUIRED"
        else:
            result["revision"] = revision
            try:
                evidence = (
                    evidence_verifier(repo, revision, task)
                    if evidence_verifier
                    else None
                )
                if not isinstance(evidence, Mapping):
                    result["status"] = "TRUSTED_EVIDENCE_REQUIRED"
                elif _matches(evidence, repo, revision, task):
                    result.update(
                        status="VERIFIED_TASK_CANDIDATE",
                        p95_ns=evidence["p95_ns"],
                        evidence_sha256=evidence["evidence_sha256"],
                        language=evidence["language"],
                    )
                else:
                    result["status"] = "EVIDENCE_INCOMPATIBLE_OR_FAILED"
            except Exception:  # noqa: BLE001
                result["status"] = "EVIDENCE_VERIFICATION_FAILED"
        results.append(result)
    ranked = sorted(
        (row for row in results if row["status"] == "VERIFIED_TASK_CANDIDATE"),
        key=lambda row: (row["p95_ns"], row["repository"]),
    )
    # A verified candidate isn't necessarily the best if other eligible repos
    # lack matching evidence. No tie is represented as a universal winner.
    complete = len(ranked) == len(results) and bool(ranked)
    tied = len(ranked) > 1 and ranked[0]["p95_ns"] == ranked[1]["p95_ns"]
    if not ranked:
        status = "ABSTAIN_NO_VERIFIED_CANDIDATE"
    elif not complete:
        status = "VERIFIED_CANDIDATE_COMPARISON_INCOMPLETE"
    elif tied:
        status = "VERIFIED_TIE"
    else:
        status = "BEST_MEASURED_AUTHORIZED_CANDIDATE"
    return {
        "schema": "dreamco.repository_task_selection.v1",
        "status": status,
        "selected_repository": ranked[0]["repository"] if ranked and not tied else None,
        "ownership_candidate": (
            {
                "repository": preferred,
                "capability": task.capability,
                "status": "DECLARED_SCOPE_ONLY_NOT_MEASURED_OR_AUTHORIZED",
                "reason": "Canonical specialist ownership or native-language task-fit hint; requires actual feature, build, runtime, safety and benchmark evidence.",
            }
            if preferred in candidates
            else None
        ),
        "eligible_count": len(results),
        "verified_count": len(ranked),
        "ranked_verified": ranked,
        "candidates": results,
        "execution_authorized": False,
        "provider_call_executed": False,
    }


def _matches(
    evidence: Mapping[str, Any], repo: str, revision: str, task: TaskRequirements
) -> bool:
    features = evidence.get("verified_feature_ids")
    language = evidence.get("language")
    latency = evidence.get("p95_ns")
    digest = evidence.get("evidence_sha256")
    return (
        evidence.get("repository") == repo
        and evidence.get("revision") == revision
        and evidence.get("capability") == task.capability
        and evidence.get("platform") == task.platform
        and evidence.get("hardware_cohort") == task.hardware_cohort
        and evidence.get("workload_sha256") == task.workload_sha256
        and evidence.get("protocol_sha256") == task.protocol_sha256
        and isinstance(language, str)
        and language in task.languages
        and (repo not in NATIVE_PROFILES or language in NATIVE_PROFILES[repo])
        and isinstance(features, (tuple, list))
        and len(features) <= 256
        and all(_valid_token(value) for value in features)
        and set(task.feature_ids) <= set(features)
        and all(
            evidence.get(gate) is True
            for gate in (
                "build_passed",
                "runtime_passed",
                "correctness_passed",
                "security_passed",
                "feature_retention_passed",
                "independent_holdout_passed",
            )
        )
        and _valid_token(evidence.get("toolchain_id"))
        and isinstance(digest, str)
        and DIGEST.fullmatch(digest) is not None
        and type(evidence.get("measured_repetitions")) is int
        and evidence["measured_repetitions"] >= 5
        and type(latency) is int
        and 0 < latency <= 10**15
        and (task.max_p95_ns is None or latency <= task.max_p95_ns)
    )
