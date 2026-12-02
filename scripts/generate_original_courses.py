#!/usr/bin/env python3
"""Generate deterministic, review-gated DreamCo course scaffolds from the canonical taxonomy.

This tool creates structured curriculum drafts. It does not certify originality,
commercial rights, course completeness, learner mastery, or model training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

GENERATOR_ID = "dreamco-original-course-generator-v1"
TAXONOMY_SCHEMA = "DREAMCO-TAXONOMY-v1"
COURSE_SCHEMA = "DREAMCO-COURSE-SCAFFOLD-v1"
CATALOG_SCHEMA = "DREAMCO-COURSE-CATALOG-v1"
EXPECTED_COUNTS = {
    "software_engineering": 14,
    "occupational_domains": 12,
    "ai_modalities": 8,
}
PILLAR_DIVISION_MAP = {
    "software_engineering": "DreamCodeLab",
    "occupational_domains": "DreamEducation",
    "ai_modalities": "DreamAIInfra",
}


def canonical_json(value: Any) -> bytes:
    """Serialize JSON deterministically for stable content hashes."""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    if not slug:
        raise ValueError(f"Category cannot be converted to a safe slug: {text!r}")
    return slug


def validate_taxonomy(taxonomy: Any) -> dict[str, list[str]]:
    if not isinstance(taxonomy, dict):
        raise ValueError("Taxonomy root must be a JSON object.")
    if taxonomy.get("schema_version") != TAXONOMY_SCHEMA:
        raise ValueError(f"Expected taxonomy schema {TAXONOMY_SCHEMA!r}.")
    pillars = taxonomy.get("pillars")
    if not isinstance(pillars, dict) or set(pillars) != set(EXPECTED_COUNTS):
        raise ValueError("Taxonomy must contain exactly the three canonical pillars.")
    policy = taxonomy.get("provenance_policy")
    required_policy_fields = (
        "authoring_method",
        "external_source_use",
        "commercial_release_gate",
        "course_content_rule",
    )
    if not isinstance(policy, dict) or any(
        not isinstance(policy.get(field), str) or not policy[field].strip()
        for field in required_policy_fields
    ):
        raise ValueError("Taxonomy requires complete provenance and commercial-review safeguards.")
    if "do not copy" not in policy["external_source_use"].lower():
        raise ValueError("Taxonomy must prohibit copying third-party course content.")
    if "legal approval" not in policy["commercial_release_gate"].lower():
        raise ValueError("Taxonomy must require legal approval before exclusivity claims.")
    if "100% proprietary" in str(taxonomy.get("ip_ownership", "")).lower():
        raise ValueError("Taxonomy cannot make an unreviewed exclusive-ownership guarantee.")
    seen_labels: set[str] = set()
    seen_slugs: set[str] = set()
    validated: dict[str, list[str]] = {}
    for pillar, expected_count in EXPECTED_COUNTS.items():
        categories = pillars[pillar]
        if not isinstance(categories, list) or len(categories) != expected_count:
            raise ValueError(
                f"{pillar} must contain exactly {expected_count} category labels."
            )
        validated_categories: list[str] = []
        for category in categories:
            if not isinstance(category, str) or not category.strip():
                raise ValueError(f"{pillar} contains a blank or non-string category.")
            label = category.strip()
            normalized = label.casefold()
            slug = slugify(label)
            if normalized in seen_labels:
                raise ValueError(f"Duplicate category label: {label!r}")
            if slug in seen_slugs:
                raise ValueError(f"Category slug collision for: {label!r}")
            seen_labels.add(normalized)
            seen_slugs.add(slug)
            validated_categories.append(label)
        validated[pillar] = validated_categories
    return validated


def build_role_matrix(pillar: str, category: str) -> dict[str, Any]:
    if pillar == "software_engineering":
        return {
            "human_responsibilities": [
                f"Define user needs, threat boundaries, and acceptance criteria for {category}.",
                "Review architecture, accessibility, security, and release evidence; retain production accountability.",
            ],
            "ai_agent_responsibilities": [
                f"Assist with research, implementation drafts, test design, and defect analysis for {category}.",
                "Run only authorized tools in isolated environments and report reproducible evidence.",
            ],
            "robotics_responsibilities": [
                "Participate only when the system has a genuine physical sensing or actuation component.",
                "Use approved hardware-in-the-loop tests, physical interlocks, and emergency-stop procedures.",
            ],
            "collaboration_workflow": (
                "Human defines requirements and boundaries -> AI drafts and tests in isolation -> "
                "independent checks evaluate evidence -> human approves any release."
            ),
        }
    if pillar == "occupational_domains":
        return {
            "human_responsibilities": [
                f"Provide professional judgment, context, ethical decisions, and accountable oversight in {category}.",
                "Handle exceptions, regulated decisions, customer relationships, and final approvals.",
            ],
            "ai_agent_responsibilities": [
                f"Support research, documentation, scheduling, analysis, and workflow coordination in {category}.",
                "Show sources, uncertainty, permissions, and escalation paths; never impersonate a licensed professional.",
            ],
            "robotics_responsibilities": [
                "Perform physical tasks only where the occupation genuinely requires approved robotic equipment.",
                "Operate within documented safety envelopes, human supervision rules, and emergency-stop controls.",
            ],
            "collaboration_workflow": (
                "Human defines the service and accountability -> AI supports information work -> "
                "authorized equipment assists physical work where applicable -> human reviews consequential outcomes."
            ),
        }
    return {
        "human_responsibilities": [
            f"Approve data rights, evaluation design, safety boundaries, and deployment criteria for {category}.",
            "Review model cards, benchmark limitations, and deployment tickets.",
        ],
        "ai_agent_responsibilities": [
            f"Assist with data preparation, model development, evaluation, and inference workflows for {category}.",
            "Record dataset lineage, compute costs, reproducibility details, and held-out results.",
        ],
        "robotics_responsibilities": [
            f"Use {category} outputs on physical devices only when the application requires embodied sensing or action.",
            "Report sensor feedback and safety-state telemetry without bypassing human-defined limits.",
        ],
        "collaboration_workflow": (
            "Human governs rights and safety -> AI develops and evaluates models -> "
            "robotic systems apply approved capabilities where appropriate -> human reviews evidence."
        ),
    }


def _lesson(
    course_id: str,
    number: int,
    title: str,
    summary: str,
    objectives: list[str],
    concepts: list[str],
    activity: str,
    assessment: str,
) -> dict[str, Any]:
    return {
        "lesson_id": f"{course_id}_L{number:02d}",
        "title": title,
        "summary": summary,
        "learning_objectives": objectives,
        "key_concepts": concepts,
        "guided_activity": activity,
        "assessment": assessment,
        "content_status": "STRUCTURED_DRAFT_REQUIRES_FACULTY_REVIEW",
    }


def generate_course_payload(pillar: str, index: int, category: str) -> dict[str, Any]:
    slug = slugify(category)
    course_id = f"dco_{pillar[:4]}_{index:02d}_{slug}"
    role_matrix = build_role_matrix(pillar, category)
    if pillar == "software_engineering":
        lab_type = "sandbox_software"
        lab_objective = (
            f"Design and implement a small, deterministic {category} component with "
            "documented interfaces, validation, tests, and failure handling."
        )
        lab_deliverables = ["src/course_lab.py", "tests/test_course_lab.py", "evidence/lab_report.json"]
    elif pillar == "occupational_domains":
        lab_type = "supervised_workflow_simulation"
        lab_objective = (
            f"Map a representative {category} workflow, identify decision rights and risks, "
            "then build a supervised simulation with documented escalation paths."
        )
        lab_deliverables = ["workflow/process_map.json", "workflow/decision_log.json", "evidence/lab_report.json"]
    else:
        lab_type = "model_evaluation_sandbox"
        lab_objective = (
            f"Build a reproducible {category} evaluation exercise using authorized sample data, "
            "separate development and holdout sets, and report limitations."
        )
        lab_deliverables = ["experiments/evaluation.py", "experiments/model_card.json", "evidence/lab_report.json"]

    lessons = [
        _lesson(
            course_id, 1, f"First Principles of {category}",
            f"Establish the purpose, vocabulary, system boundaries, and practical context of {category}.",
            [f"Explain the purpose and scope of {category}.", "Identify inputs, outputs, assumptions, and failure modes."],
            [f"Core concepts in {category}", "System boundaries and invariants", "Evidence, uncertainty, and responsible practice"],
            f"Create a concept map for a realistic {category} scenario and annotate its assumptions.",
            "Submit the concept map with a short explanation of two failure modes and mitigations.",
        ),
        _lesson(
            course_id, 2, f"Methods and Operational Workflows in {category}",
            f"Break down a representative {category} workflow into observable, reviewable steps.",
            ["Describe a complete workflow from intake to verification.", "Identify quality controls and escalation points."],
            ["Workflow decomposition", "Inputs and outputs", "Quality controls and exception handling"],
            f"Model a representative {category} process with actors, artifacts, and decision gates.",
            "Review the workflow against a checklist of completeness, safety, and traceability.",
        ),
        _lesson(
            course_id, 3, f"Human, AI, and Robotics Collaboration in {category}",
            f"Apply role boundaries and human approval requirements to {category}.",
            ["Allocate tasks to people, AI agents, and physical systems appropriately.", "Identify decisions that require human accountability."],
            ["Human accountability", "AI permissions and limits", "Physical safety and applicability"],
            "Create a responsibility matrix and a supervised handoff scenario.",
            "Defend each task assignment and identify at least one escalation condition.",
        ),
        _lesson(
            course_id, 4, f"Applied Practice and Verification for {category}",
            f"Apply the course concepts to a bounded practical challenge in {category}.",
            ["Produce a verifiable work product.", "Test positive, negative, and boundary cases.", "Document limitations and next steps."],
            ["Reproducibility", "Adversarial and edge-case checks", "Audit trail and evidence quality"],
            f"Complete the associated {lab_type.replace('_', ' ')} lab and record the results.",
            "Submit deliverables, test evidence, a limitations note, and a teach-back explanation.",
        ),
    ]
    course: dict[str, Any] = {
        "schema_version": COURSE_SCHEMA,
        "generator_id": GENERATOR_ID,
        "course_id": course_id,
        "pillar": pillar,
        "category": category,
        "lead_division": PILLAR_DIVISION_MAP[pillar],
        "title": f"DreamCo Applied Studies: {category}",
        "course_status": "DRAFT_SCAFFOLD_REQUIRES_SUBJECT_MATTER_AND_FACULTY_REVIEW",
        "content_authorship_status": "TEMPLATE_GENERATED_NOT_YET_CERTIFIED_AS_COMPLETE_ORIGINAL_COURSEWORK",
        "rights_status": "PENDING_SOURCE_PROVENANCE_AND_LEGAL_REVIEW",
        "human_review_required": True,
        "learning_outcomes": [
            f"Explain foundational concepts and boundaries in {category}.",
            f"Analyze a representative {category} workflow and its risks.",
            "Allocate work safely across humans, AI agents, and physical systems where applicable.",
            "Produce and defend an evidence-backed practical work product.",
        ],
        "lessons": lessons,
        "human_ai_robot_matrix": role_matrix,
        "coding_labs": [
            {
                "lab_id": f"{course_id}_LAB01",
                "lab_type": lab_type,
                "title": f"Applied {category} Practice Lab",
                "objective": lab_objective,
                "deliverables": lab_deliverables,
                "constraints": [
                    "No pass-only stubs, fabricated outputs, or unlabelled mocks.",
                    "Use only authorized data, dependencies, and execution environments.",
                    "Include positive, negative, and boundary-case evidence.",
                    "Do not deploy or operate physical systems without documented safety approval.",
                ],
            },
            {
                "lab_id": f"{course_id}_LAB02",
                "lab_type": "human_ai_robot_workflow_review",
                "title": f"Multi-Actor Governance and Teach-Back: {category}",
                "objective": f"Apply the responsibility matrix to a bounded {category} scenario and justify human approval gates.",
                "deliverables": ["workflow/actor_matrix.json", "workflow/escalation_policy.json", "evidence/teach_back.json"],
                "constraints": [
                    "Human approval is required for consequential or production actions.",
                    "AI and robotics permissions must be explicit and least-privilege.",
                    "Record uncertainty, limitations, and escalation decisions.",
                ],
            },
        ],
        "grading_rubric": {
            "passing_score_percent": 90,
            "criteria": [
                {"criterion": "Conceptual understanding and domain accuracy", "weight_percent": 25, "verification_method": "Faculty-reviewed assessment and teach-back."},
                {"criterion": "Practical deliverable and workflow completeness", "weight_percent": 30, "verification_method": "Rubric-scored artifact inspection and reproducible demonstration."},
                {"criterion": "Testing, safety, and edge-case handling", "weight_percent": 25, "verification_method": "Positive, negative, boundary, and applicable safety tests."},
                {"criterion": "Human/AI/robotics boundaries and evidence quality", "weight_percent": 20, "verification_method": "Responsibility matrix, escalation review, and evidence audit."},
            ],
        },
        "provenance": {
            "taxonomy_schema_version": TAXONOMY_SCHEMA,
            "source_policy": "Use independently authored DreamCo instructional content; retain provenance and licenses for any external materials.",
            "hash_algorithm": "SHA-256",
            "hash_scope": "Canonical UTF-8 JSON payload excluding course_sha256.",
            "originality_status": "NOT_CERTIFIED_BY_HASH",
        },
    }
    course["course_sha256"] = sha256_bytes(canonical_json(course))
    return course


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise FileExistsError(f"Refusing to replace non-JSON file: {path}") from exc
        if existing == payload:
            return
        if existing.get("generator_id") != GENERATOR_ID:
            raise FileExistsError(f"Refusing to overwrite a file not owned by this generator: {path}")
        raise FileExistsError(
            f"Refusing to overwrite modified generated output: {path}. "
            "Use a new output directory and preserve the reviewed version."
        )
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def generate_all_courses(
    taxonomy_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    raw_taxonomy = taxonomy_path.read_bytes()
    taxonomy = json.loads(raw_taxonomy.decode("utf-8"))
    pillars = validate_taxonomy(taxonomy)
    taxonomy_sha256 = sha256_bytes(raw_taxonomy)
    output_dir.mkdir(parents=True, exist_ok=True)
    catalog_entries: list[dict[str, str]] = []
    course_hashes: dict[str, str] = {}
    for pillar, categories in pillars.items():
        for index, category in enumerate(categories, start=1):
            course = generate_course_payload(pillar, index, category)
            relative_path = Path(pillar) / f"{course['course_id']}.json"
            course_path = output_dir / relative_path
            _write_json(course_path, course)
            catalog_entries.append({
                "course_id": course["course_id"],
                "pillar": pillar,
                "category": category,
                "lead_division": course["lead_division"],
                "file_path": relative_path.as_posix(),
                "course_sha256": course["course_sha256"],
            })
            course_hashes[relative_path.as_posix()] = course["course_sha256"]

    catalog: dict[str, Any] = {
        "schema_version": CATALOG_SCHEMA,
        "generator_id": GENERATOR_ID,
        "taxonomy_sha256": taxonomy_sha256,
        "total_courses": len(catalog_entries),
        "course_status": "DRAFT_SCAFFOLDS_REQUIRING_REVIEW",
        "rights_status": "PENDING_SOURCE_PROVENANCE_AND_LEGAL_REVIEW",
        "courses": catalog_entries,
    }
    catalog["catalog_sha256"] = sha256_bytes(canonical_json(catalog))
    manifest: dict[str, Any] = {
        "schema_version": "DREAMCO-COURSE-PROVENANCE-MANIFEST-v1",
        "generator_id": GENERATOR_ID,
        "hash_algorithm": "SHA-256",
        "taxonomy_path": taxonomy_path.name,
        "taxonomy_sha256": taxonomy_sha256,
        "total_courses": len(course_hashes),
        "course_hashes": course_hashes,
        "catalog_sha256": catalog["catalog_sha256"],
        "verification_scope": "Integrity only; does not establish authorship, licensing, originality, or mastery.",
    }
    manifest["manifest_sha256"] = sha256_bytes(canonical_json(manifest))
    _write_json(output_dir / "master_course_catalog.json", catalog)
    _write_json(output_dir / "provenance_manifest.json", manifest)
    return {
        "status": "SUCCESS",
        "total_courses_generated": len(catalog_entries),
        "taxonomy_sha256": taxonomy_sha256,
        "catalog_sha256": catalog["catalog_sha256"],
        "manifest_sha256": manifest["manifest_sha256"],
        "output_dir": output_dir.as_posix(),
        "course_status": catalog["course_status"],
        "rights_status": catalog["rights_status"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate deterministic, review-gated DreamCo course scaffolds."
    )
    parser.add_argument("--taxonomy", type=Path, default=Path("data/sources/category_taxonomy.json"))
    parser.add_argument("--out", type=Path, default=Path("bootcamp_courses"))
    args = parser.parse_args()
    result = generate_all_courses(args.taxonomy, args.out)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
