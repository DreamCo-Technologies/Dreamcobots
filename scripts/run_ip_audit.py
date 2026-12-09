#!/usr/bin/env python3
"""Run DreamCo's existing offline rights tests and clean-room screening.

Reuses tools/license_provenance_gate.py and stages/02_clean_room_synth/clean_room.py.
It does not create a second license engine, download Hub assets, or certify legal originality.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TEST_PATHS = ("tests/test_license_provenance_gate.py", "tests/test_cleanroom_gate.py", "tests/test_run_ip_audit.py")
TEXT_SUFFIXES = {".md", ".mdx", ".txt", ".rst", ".html", ".json", ".jsonl"}
GUIDE_SUFFIXES = {".json", ".jsonl"}


def load_clean_room():
    import importlib.util
    path = ROOT / "stages" / "02_clean_room_synth" / "clean_room.py"
    spec = importlib.util.spec_from_file_location("dreamco_existing_clean_room", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load existing clean-room gate: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_step(name: str, command: list[str]) -> dict[str, Any]:
    print(f"\n=== {name} ===", flush=True)
    print("$ " + " ".join(command), flush=True)
    try:
        proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    except OSError as exc:
        return {"name": name, "passed": False, "returncode": None, "error": str(exc)}
    if proc.stdout:
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
    if proc.stderr:
        print(proc.stderr, file=sys.stderr, end="" if proc.stderr.endswith("\n") else "\n")
    return {"name": name, "passed": proc.returncode == 0, "returncode": proc.returncode}


def validate_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"status": "not_configured", "detail": f"No manifest at {path}; no Hub assets declared."}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return {"status": "failed", "detail": f"Manifest unreadable or invalid JSON: {exc}"}
    if not isinstance(value, list):
        return {"status": "failed", "detail": "Manifest must be a JSON list."}
    if not value:
        return {
            "status": "passed",
            "entries": 0,
            "errors": [],
            "detail": "Empty allowlist: no Hugging Face models or datasets are approved for ingestion.",
        }
    errors, seen = [], set()
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f"entry {index}: expected an object")
            continue
        repo_id = item.get("repo_id")
        repo_type = item.get("type", "model")
        valid_repo_id = isinstance(repo_id, str) and bool(repo_id.strip()) and "/" in repo_id
        if not valid_repo_id:
            errors.append(f"entry {index}: repo_id must be a non-empty namespace/name")
        if repo_type not in ("model", "dataset"):
            errors.append(f"entry {index}: type must be model or dataset")
        if valid_repo_id and repo_type in ("model", "dataset"):
            key = (repo_type, repo_id)
            if key in seen:
                errors.append(f"entry {index}: duplicate asset {repo_type}:{repo_id}")
            seen.add(key)
        if "expected_license" in item and not isinstance(item["expected_license"], str):
            errors.append(f"entry {index}: expected_license must be a string")
    return {
        "status": "passed" if not errors else "failed",
        "entries": len(value),
        "errors": errors,
        "detail": "Manifest syntax and structure only; license metadata is not verified offline.",
    }


def walk_files(root: Path, suffixes: set[str]) -> list[Path]:
    if not root.exists():
        return []
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"expected a real directory: {root}")
    files = []
    for path in sorted(root.rglob("*")):
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        if path.is_symlink():
            raise ValueError(f"symlink not allowed in audit corpus: {path}")
        if path.is_file() and path.suffix.lower() in suffixes:
            files.append(path)
    return files


def load_references(root: Path) -> list[str]:
    files = walk_files(root, TEXT_SUFFIXES)
    if not files:
        raise ValueError(f"reference corpus is missing or contains no supported text files: {root}")
    texts = []
    for path in files:
        try:
            value = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"cannot read reference file {path}: {exc}") from exc
        if not value.strip():
            raise ValueError(f"empty reference file (fail-closed): {path}")
        texts.append(value)
    return texts


def normalize_guide_record(record: dict[str, Any]) -> dict[str, Any]:
    """Adapt the repository's proprietary exercise records to the existing guide contract.

    All original string fields (including starter code and target solutions) are
    retained so the similarity gate screens the complete stored record.
    """
    guide = dict(record)
    guide.setdefault("guide_id", record.get("id"))
    guide.setdefault("title", record.get("title"))
    title = record.get("title")
    if "learning_objectives" not in guide:
        guide["learning_objectives"] = (
            [f"Demonstrate the competency described by: {title}"]
            if isinstance(title, str) and title.strip() else []
        )
    guide.setdefault("lesson", record.get("instruction", record.get("prompt", "")))
    guide.setdefault("practice_lab", record.get("starter_code", record.get("exercise", "")))
    guide.setdefault("assessment", record.get("rubric", ""))
    guide.setdefault(
        "safety_notes",
        ["Use synthetic/local fixtures only; do not run untrusted code or access production systems."],
    )
    return guide


def load_guides(root: Path) -> list[tuple[str, dict[str, Any]]]:
    files = walk_files(root, GUIDE_SUFFIXES)
    if not files:
        raise ValueError(f"proprietary curriculum directory contains no JSON/JSONL guides: {root}")
    guides = []
    for path in files:
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"cannot read proprietary curriculum file {path}: {exc}") from exc
        if path.suffix.lower() == ".jsonl":
            for line_number, line in enumerate(raw.splitlines(), start=1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"invalid JSONL at {path}:{line_number}: {exc}") from exc
                if not isinstance(item, dict):
                    raise ValueError(f"guide at {path}:{line_number} must be a JSON object")
                guides.append((f"{path}:{line_number}", normalize_guide_record(item)))
        else:
            try:
                item = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at {path}: {exc}") from exc
            # Curriculum catalogs (for example, track/syllabus manifests) are
            # source metadata, not individual lesson guides. Keep them out of the
            # guide similarity screen instead of normalizing empty fields into
            # records with a null guide_id.
            if (isinstance(item, dict) and not (item.get("guide_id") or item.get("id"))
                    and isinstance(item.get("tracks"), list)
                    and ("schema_version" in item or "division_ownership" in item)):
                continue
            items = item if isinstance(item, list) else [item]
            if not items or any(not isinstance(guide, dict) for guide in items):
                raise ValueError(f"guides in {path} must be a non-empty object or list of objects")
            for guide in items:
                normalized = normalize_guide_record(guide)
                if not normalized.get("guide_id") or not normalized.get("title"):
                    raise ValueError(f"guide in {path} must include a stable ID and title")
                guides.append((str(path), normalized))
    if not guides:
        raise ValueError(f"proprietary curriculum corpus contains no guide records: {root}")
    return guides


def run_cleanroom(proprietary: Path, references: Path, threshold: float) -> dict[str, Any]:
    if not proprietary.exists():
        return {"status": "not_configured", "detail": f"No proprietary curriculum at {proprietary}."}
    guides = load_guides(proprietary)
    reference_texts = load_references(references)
    gate = load_clean_room()
    results = []
    for source_id, guide in guides:
        result = gate.clean_room_gate(guide, reference_texts, threshold=threshold)
        results.append({
            "source_id": source_id,
            "accepted_by_heuristic": result["accepted"],
            "validation_errors": result["validation_errors"],
            "max_ngram_jaccard": result["max_ngram_jaccard"],
            "threshold": result["threshold"],
            "requires_human_rights_review": True,
        })
    violations = [row for row in results if not row["accepted_by_heuristic"]]
    return {
        "status": "passed" if not violations else "failed",
        "guides_scanned": len(results),
        "reference_documents": len(reference_texts),
        "violations": violations,
        "human_review_required": True,
        "limitation": "A heuristic pass is not proof of originality, non-infringement, or legal clearance.",
    }



def changed_curriculum_paths() -> list[str]:
    """Find changed or untracked curriculum/reference paths; fail closed on Git errors."""
    base = os.environ.get("GITHUB_BASE_REF")
    commands = (
        [["git", "diff", "--name-only", f"origin/{base}...HEAD"]]
        if base
        else [
            ["git", "diff", "--name-only"],
            ["git", "diff", "--cached", "--name-only"],
            ["git", "ls-files", "--others", "--exclude-standard"],
        ]
    )
    changed = []
    for command in commands:
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
        if result.returncode:
            raise RuntimeError(f"cannot determine changed paths for --tests-only: {result.stderr.strip()}")
        changed.extend(line for line in result.stdout.splitlines() if line)
    return sorted(set(path for path in changed if path.startswith(("data/bootcamp/", "data/external_refs/"))))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-hub", action="store_true",
                        help="Explicitly skip live Hugging Face metadata checks; no model/data files are downloaded.")
    parser.add_argument("--tests-only", action="store_true",
                        help="Run regression tests and manifest structure checks without scanning curriculum. Use only when curriculum/reference files are not part of the change.")
    parser.add_argument("--manifest", type=Path, default=Path("data/hf_manifest.json"))
    parser.add_argument("--proprietary", type=Path, default=Path("data/bootcamp"))
    parser.add_argument("--reference", type=Path,
                        default=Path(os.environ.get("DREAMCO_CLEANROOM_REFERENCE_DIR", "data/external_refs")))
    parser.add_argument("--threshold", type=float, default=0.18)
    parser.add_argument("--artifacts-dir", type=Path, default=Path("artifacts/ip_audit"))
    args = parser.parse_args(argv)

    if not args.skip_hub:
        print("FAIL-CLOSED: live Hugging Face metadata verification is not implemented in this runner. "
              "Use --skip-hub for an explicitly offline audit; this does not approve Hub assets.", file=sys.stderr)
        return 2
    if not 0 <= args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1")
    if args.tests_only:
        try:
            changed_curriculum = changed_curriculum_paths()
        except RuntimeError as exc:
            print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
            return 2
        if changed_curriculum:
            print(
                "FAIL-CLOSED: --tests-only is not permitted when curriculum/reference content changes: "
                + ", ".join(changed_curriculum),
                file=sys.stderr,
            )
            return 2

    def rooted(path: Path) -> Path:
        return path if path.is_absolute() else ROOT / path

    artifacts = rooted(args.artifacts_dir)
    artifacts.mkdir(parents=True, exist_ok=True)
    stages: dict[str, Any] = {}
    stages["offline_regression_tests"] = run_step(
        "Offline rights and clean-room regression tests",
        [sys.executable, "-m", "pytest", "-q", *TEST_PATHS],
    )
    stages["hf_manifest_structure"] = validate_manifest(rooted(args.manifest))
    stages["hub_metadata_verification"] = {
        "status": "skipped",
        "detail": "Explicit --skip-hub; no live metadata lookup and no license clearance inferred.",
    }
    if args.tests_only:
        stages["cleanroom_screen"] = {
            "status": "not_run_by_scope",
            "detail": "--tests-only was selected because no curriculum/reference content is in the change. "
                      "This is not a clean-room clearance.",
        }
    else:
        try:
            stages["cleanroom_screen"] = run_cleanroom(rooted(args.proprietary), rooted(args.reference), args.threshold)
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            stages["cleanroom_screen"] = {"status": "failed", "detail": str(exc)}

    cleanroom_ok = (
        stages["cleanroom_screen"].get("status") == "not_run_by_scope"
        if args.tests_only
        else stages["cleanroom_screen"].get("status") in ("passed", "not_configured")
    )
    passed = (
        stages["offline_regression_tests"]["passed"]
        and stages["hf_manifest_structure"].get("status") in ("passed", "not_configured")
        and cleanroom_ok
    )
    payload = {
        "schema": "dreamco.ip_audit_summary.v1",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "overall_passed": passed,
        "stages": stages,
        "truth_boundary": (
            "Offline checks only. Hub metadata was skipped; no license, training, ownership, originality, "
            "or production-readiness clearance is implied. Human rights review remains required."
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["summary_sha256"] = hashlib.sha256(canonical).hexdigest()
    report = artifacts / "ip_audit_summary.json"
    report.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    print(f"Offline IP audit: {'PASSED' if passed else 'FAILED'}; receipt: {report}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
