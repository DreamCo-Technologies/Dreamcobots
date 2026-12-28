#!/usr/bin/env python3
"""Review-gated Buddy study and teach-back runner for generated DreamCo courses.

The runner verifies course/catalog/manifest hashes, requires a separate faculty
approval ledger, and records only evidence-backed lab and unseen teach-back
results through the existing SQLite LearningEngine. It never trains weights.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

GENERATOR_ID = "dreamco-original-course-generator-v1"
CATALOG_SCHEMA = "DREAMCO-COURSE-CATALOG-v1"
MANIFEST_SCHEMA = "DREAMCO-COURSE-PROVENANCE-MANIFEST-v1"
APPROVAL_SCHEMA = "DREAMCO-COURSE-APPROVALS-v1"
EVIDENCE_SCHEMA = "DREAMCO-BUDDY-COURSE-EVIDENCE-v1"


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid JSON file: {path}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return payload


def _verify_self_hash(payload: dict[str, Any], field: str, label: str) -> None:
    recorded = payload.get(field)
    if not isinstance(recorded, str) or len(recorded) != 64:
        raise ValueError(f"{label} is missing a valid {field}.")
    unsigned = dict(payload)
    unsigned.pop(field)
    if sha256_bytes(canonical_json(unsigned)) != recorded:
        raise ValueError(f"{label} {field} verification failed.")


def _inside(root: Path, relative: str, label: str) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError(f"{label} path is required.")
    root_resolved = root.resolve()
    candidate = (root_resolved / relative).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise PermissionError(f"{label} path must remain inside the repository root.") from exc
    if not candidate.is_file():
        raise FileNotFoundError(f"{label} file does not exist: {relative}")
    return candidate


def verify_course_bundle(catalog_dir: Path, root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Path]]:
    catalog_path = catalog_dir / "master_course_catalog.json"
    manifest_path = catalog_dir / "provenance_manifest.json"
    catalog = load_json(catalog_path)
    manifest = load_json(manifest_path)
    if catalog.get("schema_version") != CATALOG_SCHEMA or catalog.get("generator_id") != GENERATOR_ID:
        raise ValueError("Unsupported course catalog schema or generator.")
    if manifest.get("schema_version") != MANIFEST_SCHEMA or manifest.get("generator_id") != GENERATOR_ID:
        raise ValueError("Unsupported provenance manifest schema or generator.")
    _verify_self_hash(catalog, "catalog_sha256", "Course catalog")
    _verify_self_hash(manifest, "manifest_sha256", "Provenance manifest")
    taxonomy_path = root / "data" / "sources" / "category_taxonomy.json"
    if not taxonomy_path.is_file():
        raise FileNotFoundError("Canonical data/sources/category_taxonomy.json is required.")
    taxonomy_sha256 = sha256_file(taxonomy_path)
    if (
        taxonomy_sha256 != manifest.get("taxonomy_sha256")
        or taxonomy_sha256 != catalog.get("taxonomy_sha256")
        or manifest.get("taxonomy_path") != taxonomy_path.name
    ):
        raise ValueError("Course bundle does not match the current canonical taxonomy revision.")
    if catalog.get("catalog_sha256") != manifest.get("catalog_sha256"):
        raise ValueError("Catalog and provenance manifest hashes do not agree.")
    courses = catalog.get("courses")
    hashes = manifest.get("course_hashes")
    if not isinstance(courses, list) or not isinstance(hashes, dict):
        raise ValueError("Catalog courses or manifest course_hashes are malformed.")
    if len(courses) != 34 or len(hashes) != 34 or catalog.get("total_courses") != 34:
        raise ValueError("Expected exactly 34 catalogued courses and 34 course hashes.")
    verified: dict[str, Path] = {}
    seen_ids: set[str] = set()
    for entry in courses:
        course_id = entry.get("course_id")
        relative = entry.get("file_path")
        if not isinstance(course_id, str) or course_id in seen_ids:
            raise ValueError("Course IDs must be unique non-empty strings.")
        seen_ids.add(course_id)
        course_path = _inside(catalog_dir, relative, f"Course {course_id}")
        course = load_json(course_path)
        recorded_hash = course.get("course_sha256")
        expected_hash = hashes.get(relative)
        unsigned = dict(course)
        unsigned.pop("course_sha256", None)
        actual_hash = sha256_bytes(canonical_json(unsigned))
        if not isinstance(recorded_hash, str) or recorded_hash != actual_hash or recorded_hash != expected_hash:
            raise ValueError(f"Course SHA-256 verification failed: {course_id}")
        if course.get("course_id") != course_id:
            raise ValueError(f"Course ID does not match catalog entry: {course_id}")
        verified[course_id] = course_path
    if set(hashes) != {entry["file_path"] for entry in courses}:
        raise ValueError("Manifest contains missing or unexpected course paths.")
    return catalog, manifest, verified


def _approval_for(
    approvals: dict[str, Any], course_id: str, course_sha256: str, reviewer_id: str | None = None
) -> dict[str, Any]:
    if approvals.get("schema") != APPROVAL_SCHEMA:
        raise PermissionError("A separate, reviewed course_approvals.json ledger is required.")
    records = approvals.get("approvals")
    approval = records.get(course_id) if isinstance(records, dict) else None
    if not isinstance(approval, dict):
        raise PermissionError(f"Course is awaiting faculty approval: {course_id}")
    if approval.get("status") != "approved" or approval.get("approved_for_study") is not True:
        raise PermissionError(f"Course is not approved for study: {course_id}")
    if approval.get("approved_course_sha256") != course_sha256:
        raise PermissionError("Course approval is stale; the approved content hash does not match.")
    for field in ("reviewer_id", "approval_ref", "reviewed_at"):
        if not isinstance(approval.get(field), str) or not approval[field].strip():
            raise PermissionError(f"Course approval is missing {field}.")
    authorized = approval.get("authorized_reviewers")
    if not isinstance(authorized, list) or not authorized:
        raise PermissionError("Course approval must list authorized teach-back reviewers.")
    if reviewer_id is not None and reviewer_id not in authorized:
        raise PermissionError("Teach-back reviewer is not listed in the course approval.")
    return approval


def _course_is_fully_reviewed(course: dict[str, Any]) -> bool:
    return (
        course.get("course_status") == "FACULTY_REVIEWED_APPROVED_FOR_STUDY"
        and course.get("content_authorship_status") == "FACULTY_REVIEWED_ORIGINAL_CONTENT"
        and course.get("rights_status") == "APPROVED_FOR_INTERNAL_STUDY"
        and course.get("human_review_required") is False
    )


def list_courses(catalog_dir: Path, root: Path) -> dict[str, Any]:
    catalog, manifest, paths = verify_course_bundle(catalog_dir, root)
    approvals_path = catalog_dir / "course_approvals.json"
    if approvals_path.exists():
        approvals = load_json(approvals_path)
        if approvals.get("schema") != APPROVAL_SCHEMA or not isinstance(approvals.get("approvals"), dict):
            raise ValueError("course_approvals.json has an unsupported schema or malformed approvals map.")
    else:
        approvals = {"schema": None, "approvals": {}}
    rows = []
    records = approvals.get("approvals", {}) if approvals.get("schema") == APPROVAL_SCHEMA else {}
    for entry in catalog["courses"]:
        course = load_json(paths[entry["course_id"]])
        approval = records.get(entry["course_id"], {}) if isinstance(records, dict) else {}
        approved = (
            _course_is_fully_reviewed(course)
            and approval.get("status") == "approved"
            and approval.get("approved_for_study") is True
            and approval.get("approved_course_sha256") == course["course_sha256"]
        )
        rows.append({
            "course_id": entry["course_id"],
            "title": course["title"],
            "pillar": entry["pillar"],
            "course_status": course["course_status"],
            "study_status": "approved_for_study" if approved else "awaiting_faculty_review",
        })
    return {
        "schema": "DREAMCO-BUDDY-STUDY-QUEUE-v1",
        "total_courses": len(rows),
        "approved_for_study": sum(row["study_status"] == "approved_for_study" for row in rows),
        "awaiting_faculty_review": sum(row["study_status"] != "approved_for_study" for row in rows),
        "catalog_sha256": catalog["catalog_sha256"],
        "manifest_sha256": manifest["manifest_sha256"],
        "model_weight_training_started": False,
        "courses": rows,
    }


def _load_learning_engine(root: Path):
    engine_path = root / "stages" / "03_learning_engine" / "learning_engine.py"
    spec = importlib.util.spec_from_file_location("dreamco_stage_learning_engine", engine_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load the existing DreamCo LearningEngine.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LearningEngine


def _verified_evidence_artifact(root: Path, record: dict[str, Any], label: str) -> tuple[Path, dict[str, Any]]:
    evidence_path = _inside(root, record.get("evidence_path"), f"{label} evidence")
    expected_hash = record.get("evidence_sha256")
    if not isinstance(expected_hash, str) or sha256_file(evidence_path) != expected_hash:
        raise ValueError(f"{label} evidence SHA-256 mismatch.")
    payload = load_json(evidence_path)
    return evidence_path, payload


def record_course_evidence(
    *,
    root: Path,
    catalog_dir: Path,
    evidence_path: Path,
    database_path: Path,
) -> dict[str, Any]:
    catalog, manifest, course_paths = verify_course_bundle(catalog_dir, root)
    evidence = load_json(evidence_path)
    if evidence.get("schema") != EVIDENCE_SCHEMA:
        raise ValueError(f"Evidence schema must be {EVIDENCE_SCHEMA}.")
    learner_id = evidence.get("learner_id")
    course_id = evidence.get("course_id")
    if not isinstance(learner_id, str) or not learner_id.strip():
        raise ValueError("A non-empty learner_id is required.")
    if course_id not in course_paths:
        raise ValueError("Evidence references a course not present in the verified catalog.")
    course = load_json(course_paths[course_id])
    if not _course_is_fully_reviewed(course):
        raise PermissionError(
            "Course scaffolds cannot earn course mastery; full original content, faculty review, "
            "and internal-study rights approval are required."
        )
    if evidence.get("course_sha256") != course.get("course_sha256"):
        raise ValueError("Evidence is bound to a different course revision.")
    approvals = load_json(catalog_dir / "course_approvals.json")
    lab = evidence.get("lab")
    teach_back = evidence.get("teach_back")
    if not isinstance(lab, dict) or not isinstance(teach_back, dict):
        raise ValueError("Both lab and teach_back evidence records are required.")
    reviewer_id = teach_back.get("reviewer_id")
    approval = _approval_for(approvals, course_id, course["course_sha256"], reviewer_id)
    lab_path, lab_artifact = _verified_evidence_artifact(root, lab, "Lab")
    teach_path, teach_artifact = _verified_evidence_artifact(root, teach_back, "Teach-back")
    if (
        lab_artifact.get("schema") != "DREAMCO-SANDBOX-LAB-EVIDENCE-v1"
        or lab_artifact.get("status") != "LAB_PASSED"
        or lab_artifact.get("sandbox_run_id") != lab.get("sandbox_run_id")
        or lab_artifact.get("course_id") != course_id
        or lab_artifact.get("course_sha256") != course["course_sha256"]
    ):
        raise PermissionError("Lab artifact is not a matching passed sandbox run.")
    if (
        teach_artifact.get("schema") != "DREAMCO-TEACH-BACK-SUBMISSION-v1"
        or teach_artifact.get("status") != "SUBMITTED"
        or teach_artifact.get("reviewer_id") != reviewer_id
        or teach_artifact.get("unseen_question_id") != teach_back.get("unseen_question_id")
        or teach_artifact.get("course_id") != course_id
        or teach_artifact.get("course_sha256") != course["course_sha256"]
    ):
        raise PermissionError("Teach-back submission is not bound to the approved course and unseen question.")
    lab_score = lab.get("score")
    teach_score = teach_back.get("score")
    if type(lab_score) not in (int, float) or not 0 <= lab_score <= 1:
        raise ValueError("Lab score must be a number between 0 and 1.")
    if type(teach_score) not in (int, float) or not 0 <= teach_score <= 1:
        raise ValueError("Teach-back score must be a number between 0 and 1.")
    sandbox_run_id = lab.get("sandbox_run_id")
    unseen_question_id = teach_back.get("unseen_question_id")
    if not isinstance(sandbox_run_id, str) or not sandbox_run_id.strip():
        raise ValueError("sandbox_run_id is required.")
    if not isinstance(unseen_question_id, str) or not unseen_question_id.strip():
        raise ValueError("unseen_question_id is required.")
    if not isinstance(reviewer_id, str) or not reviewer_id.strip():
        raise ValueError("reviewer_id is required.")

    database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "nt":
        os.chmod(database_path.parent, 0o700)
    engine = _load_learning_engine(root)(database_path)
    if os.name != "nt":
        os.chmod(database_path, 0o600)
    try:
        lab_state = engine.record_lab(
            learner_id.strip(), course_id, float(lab_score),
            {
                "sandbox_run_id": sandbox_run_id,
                "course_sha256": course["course_sha256"],
                "evidence_ref": lab_path.relative_to(root.resolve()).as_posix(),
                "evidence_sha256": lab["evidence_sha256"],
                "course_approval_ref": approval["approval_ref"],
                "catalog_sha256": catalog["catalog_sha256"],
                "manifest_sha256": manifest["manifest_sha256"],
            },
        )
        if lab_state != "LAB_PASSED":
            return {
                "status": "LAB_NOT_PASSED",
                "learner_id": learner_id,
                "course_id": course_id,
                "lab_state": lab_state,
                "teach_back_state": "BLOCKED_LAB_NOT_PASSED",
                "mastery_awarded": False,
                "model_weight_training_started": False,
            }
        engine.db.execute(
            """CREATE TABLE IF NOT EXISTS course_teach_back_submissions (
                learner_id TEXT NOT NULL,
                course_id TEXT NOT NULL,
                course_sha256 TEXT NOT NULL,
                reviewer_id TEXT NOT NULL,
                unseen_question_id TEXT NOT NULL,
                evidence_ref TEXT NOT NULL,
                evidence_sha256 TEXT NOT NULL,
                submitted_score REAL NOT NULL,
                status TEXT NOT NULL,
                created_at INTEGER NOT NULL,
                PRIMARY KEY (learner_id, course_id, evidence_sha256)
            )"""
        )
        engine.db.execute(
            """INSERT OR IGNORE INTO course_teach_back_submissions
            (learner_id, course_id, course_sha256, reviewer_id, unseen_question_id,
             evidence_ref, evidence_sha256, submitted_score, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CAST(strftime('%s','now') AS INTEGER))""",
            (
                learner_id.strip(), course_id, course["course_sha256"], reviewer_id,
                unseen_question_id, teach_path.relative_to(root.resolve()).as_posix(),
                teach_back["evidence_sha256"], float(teach_score),
                "PENDING_AUTHENTICATED_REVIEW",
            ),
        )
        engine.db.commit()
        return {
            "status": "LAB_PASSED_TEACH_BACK_PENDING_AUTHENTICATED_REVIEW",
            "learner_id": learner_id,
            "course_id": course_id,
            "lab_state": lab_state,
            "teach_back_state": "PENDING_AUTHENTICATED_REVIEW",
            "lab_score": float(lab_score),
            "submitted_teach_back_score": float(teach_score),
            "mastery_awarded": False,
            "model_weight_training_started": False,
            "course_approval_ref": approval["approval_ref"],
            "next_gate": "An authenticated reviewer must evaluate the submission before LearningEngine.record_teach_back can award TEACH_BACK_VERIFIED.",
        }
    finally:
        engine.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Buddy's faculty-approved study and teach-back runner.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--catalog-dir", type=Path, default=Path("bootcamp_courses"))
    parser.add_argument("--evidence", type=Path, help="Evidence JSON containing lab and unseen teach-back artifact references.")
    parser.add_argument("--db", type=Path, default=Path.home() / ".dreamco" / "private" / "learner-progress.sqlite3")
    args = parser.parse_args()
    root = args.root.resolve()
    catalog_dir = args.catalog_dir if args.catalog_dir.is_absolute() else root / args.catalog_dir
    catalog_dir = catalog_dir.resolve()
    try:
        catalog_dir.relative_to(root)
    except ValueError as exc:
        raise PermissionError("catalog directory must remain inside the repository root") from exc
    if args.evidence:
        evidence_path = args.evidence if args.evidence.is_absolute() else root / args.evidence
        database_path = args.db if args.db.is_absolute() else root / args.db
        result = record_course_evidence(
            root=root, catalog_dir=catalog_dir, evidence_path=evidence_path,
            database_path=database_path,
        )
    else:
        result = list_courses(catalog_dir, root)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
