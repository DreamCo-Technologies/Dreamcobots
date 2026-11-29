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


def load_catalog(root: Path = ROOT) -> dict[str, Any]:
    data = json.loads((root / "config/buddy-global-programming-language-catalog.json").read_text(encoding="utf-8"))
    if data.get("schema") != "dreamco.buddy_global_programming_language_catalog.v1":
        raise ValueError("unsupported programming-language catalog")
    if data.get("language_count") != len(data.get("languages", [])):
        raise ValueError("programming-language inventory count mismatch")
    return data


def list_languages(*, category: str | None = None, root: Path = ROOT) -> list[dict[str, Any]]:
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


def search_capabilities(query: str, *, root: Path = ROOT, limit: int = 20) -> list[dict[str, Any]]:
    terms = {token for token in re.findall(r"[a-z0-9+#.-]+", query.casefold()) if len(token) > 1}
    if not terms:
        return []
    ranked = []
    for row in load_catalog(root)["languages"]:
        summaries = row["capability_summaries"]
        haystack = " ".join([row["name"], row["language_kind"], row["paradigm"],
                             " ".join(row["core_ecosystem"]), " ".join(row["strengths"]),
                             " ".join(row["limitations"]), *summaries.values()]).casefold()
        score = sum(1 for term in terms if term in haystack)
        if score:
            ranked.append((score, row["name"].casefold(), row))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [row for _, _, row in ranked[:max(1, limit)]]


def recommend_languages(task_description: str, *, root: Path = ROOT, limit: int = 10) -> list[dict[str, Any]]:
    """Return evidence-pending candidates; never assert a benchmark winner."""
    candidates = search_capabilities(task_description, root=root, limit=limit)
    return [{
        "language_id": row["id"],
        "language": row["name"],
        "reasons": row["strengths"],
        "limitations": row["limitations"],
        "division_candidates": row["division_candidates"],
        "status": "candidate_recommendation_not_benchmark_proof",
        "next_step": "Run a parity-controlled task benchmark with rights, safety, quality, cost and reproducibility gates."
    } for row in candidates]


def curriculum_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    """Return original, review-gated language lessons for the shared scheduler."""
    rows = []
    for language in load_catalog(root)["languages"]:
        caps = language["capability_summaries"]
        rows.append({
            "id": f"language-{language['id']}",
            "title": f"Global programming language: {language['name']}",
            "objective": (
                f"Study {language['name']} ({language['language_kind']}; {language['paradigm']}) "
                f"and its ecosystem: {', '.join(language['core_ecosystem'])}. "
                f"AI execution: {caps['ai']} "
                f"Robotics and hardware: {caps['robotics_and_hardware']} "
                f"Human professional work: {caps['human_professionals']} "
                f"Future directions (projections, not guarantees): {caps['future_directions']}"
            ),
            "practice": (
                f"Create an original {language['name']} implementation. Compare its strengths "
                f"({'; '.join(language['strengths'])}) and limitations "
                f"({'; '.join(language['limitations'])}); document setup, tests, threat model, "
                "dependencies, license evidence and an alternative-language baseline."
            ),
            "assessment": (
                "Pass language-specific correctness, security, performance, unseen holdout and "
                "regression checks. Demonstrate the AI/robotics/human task split. Human review "
                "is required for high-impact and physical actions."
            ),
            "benchmark": "Task-specific parity benchmark with safety, rights, privacy and reproducibility gates.",
            "source_url": "",
            "content_status": "authored",
            "review_status": "draft_needs_source_review",
            "training_eligibility": "not_eligible_pending_separate_training_review",
            "rights_mode": "original_summary_source_review_required"
        })
    return rows
