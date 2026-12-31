"""Buddy's global programming-language catalog retrieval and curriculum adapter.

Metadata-only and internal-first: no package installation, network fetch, code
execution, hardware action, model training or automatic mastery promotion.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = ROOT / "config/buddy-global-programming-language-catalog.json"


def _flatten_strings(value: Any) -> list[str]:
    """Flatten nested catalog values into strings without assuming list depth."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        result: list[str] = []
        for key, item in value.items():
            result.extend(_flatten_strings(key))
            result.extend(_flatten_strings(item))
        return result
    if isinstance(value, (list, tuple)):
        result: list[str] = []
        for item in value:
            result.extend(_flatten_strings(item))
        return result
    return []


def load_catalog(root: Path = ROOT) -> dict[str, Any]:
    data = json.loads(
        (root / "config/buddy-global-programming-language-catalog.json").read_text(
            encoding="utf-8"
        )
    )
    if data.get("schema") != "dreamco.buddy_global_programming_language_catalog.v1":
        raise ValueError("unsupported programming-language catalog")
    languages = data.get("languages")
    if not isinstance(languages, list) or data.get("language_count") != len(languages):
        raise ValueError("programming-language inventory count mismatch")
    required_summaries = {
        "ai",
        "robotics_and_hardware",
        "human_professionals",
        "future_directions",
    }
    seen_ids: set[str] = set()
    for row in languages:
        if not isinstance(row, dict):
            raise TypeError("every language profile must be an object")
        identifier = row.get("id")
        if (
            not isinstance(identifier, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", identifier)
            or identifier in seen_ids
        ):
            raise ValueError("language identifiers must be unique safe filename tokens")
        seen_ids.add(identifier)
        if (
            row.get("training_eligibility") != "not_authorized_by_catalog_entry"
            or row.get("capability_evidence_status")
            != "catalog_summary_unverified_for_mastery"
        ):
            raise ValueError("language catalog cannot grant training or mastery")
        summaries = row.get("capability_summaries")
        if not isinstance(summaries, dict) or not required_summaries.issubset(
            summaries
        ):
            raise ValueError(
                f"language profile has incomplete capability summaries: {row.get('id')}"
            )
        if any(
            not isinstance(summaries[key], str) or len(summaries[key].strip()) < 20
            for key in required_summaries
        ):
            raise ValueError(
                f"language profile has a non-substantive capability summary: {row.get('id')}"
            )
        for field in (
            "core_ecosystem",
            "strengths",
            "limitations",
            "division_candidates",
        ):
            values = row.get(field)
            if not isinstance(values, list) or any(
                not isinstance(item, str) for item in values
            ):
                raise ValueError(
                    f"language profile field {field} must be a flat string list: {row.get('id')}"
                )
    return data


def list_languages(
    *, category: str | None = None, root: Path = ROOT
) -> list[dict[str, Any]]:
    rows = load_catalog(root)["languages"]
    if category:
        rows = [row for row in rows if row["language_kind"] == category]
    return rows


def get_language(language_id_or_name: str, root: Path = ROOT) -> dict[str, Any] | None:
    needle = language_id_or_name.casefold().strip()
    for row in load_catalog(root)["languages"]:
        if row["id"].casefold() == needle or row["name"].casefold() == needle:
            return row
    return None


def search_capabilities(
    query: str, *, root: Path = ROOT, limit: int = 20
) -> list[dict[str, Any]]:
    terms = {
        token
        for token in re.findall(r"[a-z0-9+#.-]+", query.casefold())
        if len(token) > 1
    }
    if not terms:
        return []
    ranked = []
    for row in load_catalog(root)["languages"]:
        summaries = row["capability_summaries"]
        haystack = " ".join(
            [
                row["name"],
                row["language_kind"],
                row["paradigm"],
                *_flatten_strings(row.get("core_ecosystem", [])),
                *_flatten_strings(row.get("strengths", [])),
                *_flatten_strings(row.get("limitations", [])),
                *_flatten_strings(summaries),
            ]
        ).casefold()
        score = sum(1 for term in terms if term in haystack)
        if score:
            ranked.append((score, row["name"].casefold(), row))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [row for _, _, row in ranked[: max(1, limit)]]


def recommend_languages(
    task_description: str, *, root: Path = ROOT, limit: int = 10
) -> list[dict[str, Any]]:
    """Return evidence-pending candidates; never assert a benchmark winner."""
    candidates = search_capabilities(task_description, root=root, limit=limit)
    return [
        {
            "language_id": row["id"],
            "language": row["name"],
            "reasons": row["strengths"],
            "limitations": row["limitations"],
            "division_candidates": row["division_candidates"],
            "status": "candidate_recommendation_not_benchmark_proof",
            "next_step": "Run a parity-controlled task benchmark with rights, safety, quality, cost and reproducibility gates.",
        }
        for row in candidates
    ]


def curriculum_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    """Return original, review-gated language lessons for the shared scheduler."""
    rows = []
    for language in load_catalog(root)["languages"]:
        caps = language["capability_summaries"]
        rows.append(
            {
                "id": f"language-{language['id']}",
                "title": f"Global programming language: {language['name']}",
                "objective": (
                    f"Study {language['name']} ({language['language_kind']}; {language['paradigm']}) "
                    f"and its ecosystem: {', '.join(_flatten_strings(language['core_ecosystem']))}. "
                    f"AI execution: {caps['ai']} "
                    f"Robotics and hardware: {caps['robotics_and_hardware']} "
                    f"Human professional work: {caps['human_professionals']} "
                    f"Future directions (projections, not guarantees): {caps['future_directions']}"
                ),
                "practice": (
                    f"Create an original {language['name']} implementation. Compare its strengths "
                    f"({'; '.join(_flatten_strings(language['strengths']))}) and limitations "
                    f"({'; '.join(_flatten_strings(language['limitations']))}); document setup, tests, threat model, "
                    "dependencies, license evidence and an alternative-language baseline."
                ),
                "assessment": (
                    "Pass language-specific correctness, security, performance, unseen holdout and "
                    "regression checks. Demonstrate the AI/robotics/human task split. Human review "
                    "is required for high-impact and physical actions."
                ),
                "benchmark": "Task-specific parity benchmark with safety, rights, privacy and reproducibility gates.",
                "source_url": "",
                "content_status": "authored_review_required",
                "learner_visible": False,
                "review_status": "draft_needs_source_review",
                "training_eligibility": "not_eligible_pending_separate_training_review",
                "rights_mode": "original_summary_source_review_required",
            }
        )
    task_catalog_path = root / "config/buddy-language-task-selection-curriculum.json"
    if not task_catalog_path.is_file():
        raise ValueError("missing language task-selection curriculum")
    if task_catalog_path.is_file():
        task_catalog = json.loads(task_catalog_path.read_text(encoding="utf-8"))
        if (
            task_catalog.get("schema")
            != "dreamco.buddy_language_task_selection_curriculum.v1"
        ):
            raise ValueError("unsupported language task-selection curriculum")
        for task in task_catalog.get("task_families", []):
            task_id, language_ids, rationale = task
            rows.append(
                {
                    "id": f"language-task-{task_id}",
                    "title": f"Language selection lab: {task_id.replace('_', ' ').title()}",
                    "objective": (
                        f"Choose among {', '.join(language_ids)} for {task_id.replace('_', ' ')}. "
                        f"Decision rationale: {rationale} "
                        "Compare task correctness, safety, supported platform, ecosystem, measured performance, "
                        "team skill, lifecycle cost and maintainability."
                    ),
                    "practice": (
                        "Build equivalent small implementations or adapters where feasible. Pin source and dependency "
                        "versions, record hardware/compiler/runtime, run correctness and security checks, and document "
                        "why rejected alternatives are unsuitable for this task."
                    ),
                    "assessment": (
                        "Pass an equivalent-task benchmark, unseen holdout and regression suite. No language is "
                        "declared a winner without reproducible measurements and safety/rights review."
                    ),
                    "benchmark": "Task-specific language parity benchmark with quality, latency, memory, cost and safety gates.",
                    "source_url": "",
                    "content_status": "authored_review_required",
                    "learner_visible": False,
                    "review_status": "draft_needs_source_review",
                    "training_eligibility": "not_eligible_pending_separate_training_review",
                    "rights_mode": "original_lesson_source_review_required",
                }
            )
        clone = task_catalog.get("clone_repository_lessons", {})
        rows.append(
            {
                "id": "language-repository-cloning-and-benchmark-labs",
                "title": clone.get(
                    "title", "Repository cloning, provenance and benchmark labs"
                ),
                "objective": (
                    "Learn when to clone, fork, mirror, vendor or reference a repository; evaluate license, provenance, "
                    "maintenance, security, commit identity and the difference between source access and reuse rights. "
                    + "; ".join(clone.get("objectives", []))
                ),
                "practice": (
                    "Design a read-only, pinned reference mirror and an isolated benchmark adapter. Record commit SHA, "
                    "license, retrieval time, dependency lockfile and security review. Do not run clone scripts or "
                    "workflows automatically. Metrics: "
                    + ", ".join(clone.get("efficiency_metrics", []))
                ),
                "assessment": (
                    "Demonstrate a reproducible comparison, clean-room sandbox, provenance record and explicit approval "
                    "for any redistribution, package execution or hardware test. Cloning alone grants no rights."
                ),
                "benchmark": "Repository provenance, sandbox isolation and reproducible benchmark acceptance suite.",
                "source_url": "",
                "content_status": "authored_review_required",
                "learner_visible": False,
                "review_status": "draft_needs_source_review",
                "training_eligibility": "not_eligible_pending_separate_training_review",
                "rights_mode": "no_clone_execution_or_redistribution_authorized_by_lesson",
            }
        )
    return rows


def recommend_repositories(task_family: str, root: Path = ROOT) -> list[dict[str, str]]:
    """Return explicit ownership hints, never a dispatch or benchmark promotion."""
    plan = json.loads(
        (
            root / "config/dreamco-multi-repository-language-engineering-plan.json"
        ).read_text(encoding="utf-8")
    )
    if plan.get("schema") != "dreamco.multi_repository_language_engineering_plan.v1":
        raise ValueError("unsupported repository engineering plan")
    registry = json.loads(
        (root / "config/specialist-repository-registry.json").read_text(
            encoding="utf-8"
        )
    )
    allowed = {"DreamCo-Technologies/Dreamcobots"}
    allowed.update(
        f"DreamCo-Technologies/{row['repository']}"
        for row in registry["specialist_repositories"]
        if row.get("repository_exists") is True
    )
    # The separate language-labs baseline is an owner-reviewed repository, not a dispatch target.
    allowed.add("DreamCo-Technologies/dreamco-language-labs")
    candidates = plan["task_repository_candidates"].get(task_family, [])
    if not isinstance(candidates, list) or any(
        item not in allowed for item in candidates
    ):
        raise ValueError("task repository hint is not registered")
    return [
        {
            "repository": name,
            "task_family": task_family,
            "status": "ownership_candidate_not_dispatch_authorization",
        }
        for name in candidates
    ]
