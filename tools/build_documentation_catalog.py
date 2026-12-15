#!/usr/bin/env python3
"""Inventory every tracked Markdown file without making unsupported readiness claims.

A document is "tested" only when its explicit evidence record names the exact
checked-out commit SHA and a successful test run. Missing evidence is never a pass.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs" / "documentation-status-register.json"
OUTPUT = ROOT / "command-center" / "data" / "documentation-catalog.json"
CATEGORIES = ("plan_only", "needs_work", "tested", "needs_testing", "catalogued")
PLAN_NAME = re.compile(r"(?:^|[/_-])(plan|roadmap|proposal|strategy|vision|concept)(?:[/_.-]|$)", re.I)
WORK_MARKERS = re.compile(r"\b(TODO|TBD|NOT IMPLEMENTED|IMPLEMENTATION PENDING|BLOCKED:|NEEDS OWNER)\b", re.I)
CODE_REF = re.compile(r"`((?:buddy|server|client|scripts|tools|stages|config|tests|shared|contracts)/[^ `]+)`")


def _git(args: list[str]) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def _tracked_markdown() -> list[Path]:
    raw = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True).stdout
    return sorted(
        (ROOT / value.decode("utf-8") for value in raw.split(b"\0") if value and value.decode("utf-8").lower().endswith(".md")),
        key=lambda path: path.relative_to(ROOT).as_posix().casefold()
    )


def _load_register() -> dict[str, Any]:
    if not REGISTER.exists():
        return {"schema": "dreamco.documentation_status_register.v1", "entries": {}}
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    if data.get("schema") != "dreamco.documentation_status_register.v1" or not isinstance(data.get("entries"), dict):
        raise ValueError("documentation status register has an invalid schema")
    return data


def _frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    result = {}
    for line in text[4:end].splitlines():
        match = re.match(r"^([a-zA-Z0-9_-]+):\s*['\"]?([^'\"]+)['\"]?\s*$", line)
        if match:
            result[match.group(1).lower()] = match.group(2).strip()
    return result


def _classify(path: Path, text: str, register: dict[str, Any], document_sha: str) -> tuple[str, str, list[str], str | None]:
    rel = path.relative_to(ROOT).as_posix()
    explicit = register.get("entries", {}).get(rel, {})
    metadata = _frontmatter(text)
    status = explicit.get("status") or metadata.get("lifecycle_status") or metadata.get("status")
    refs = explicit.get("evidence_refs", [])
    verified_sha = explicit.get("verified_commit_sha")
    test_run_sha = explicit.get("test_run_sha")
    exact_document = explicit.get("document_sha256") == document_sha
    exact_run = isinstance(verified_sha, str) and bool(re.fullmatch(r"[0-9a-f]{40}", verified_sha)) and test_run_sha == verified_sha
    check_url = explicit.get("test_run_url", "")
    if status == "tested":
        valid_refs = isinstance(refs, list) and bool(refs) and all(isinstance(ref, str) and ref.strip() for ref in refs)
        if exact_document and exact_run and explicit.get("check_status") == "success" and isinstance(check_url, str) and check_url.startswith("https://") and valid_refs:
            return "tested", "document_hash_and_exact_successful_test_commit_verified", refs, verified_sha
        return "needs_testing", "test_claim_lacks_matching_document_hash_exact_commit_success_and_evidence_refs", list(refs), None
    if status in CATEGORIES:
        return status, "explicit_documentation_status", list(refs), None
    if PLAN_NAME.search(rel):
        return "plan_only", "plan_or_roadmap_named_document_without_verified_completion_receipt", [], None
    if WORK_MARKERS.search(text):
        return "needs_work", "explicit_incomplete_work_marker_requires_owner_triage", [], None
    references = CODE_REF.findall(text)
    existing = [ref for ref in references if (ROOT / ref.rstrip(".,;)")).exists()]
    test_refs = [ref for ref in existing if ref.startswith("tests/")]
    implementation_refs = [ref for ref in existing if not ref.startswith("tests/")]
    if implementation_refs and (test_refs or "implementation" in text.lower() or "implemented" in text.lower()):
        return "needs_testing", "implementation_reference_found_but_no_exact_commit_test_receipt", existing[:20], None
    return "catalogued", "no_verified_lifecycle_metadata_or_conclusive_implementation_reference", [], None


def build_catalog() -> dict[str, Any]:
    files = _tracked_markdown()
    register = _load_register()
    counts = Counter()
    rows = []
    source_hash = hashlib.sha256()
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        raw = path.read_bytes()
        source_hash.update(rel.encode("utf-8") + b"\0" + raw + b"\0")
        text = raw.decode("utf-8", errors="replace")
        document_sha = hashlib.sha256(raw).hexdigest()
        status, reason, refs, verified_sha = _classify(path, text, register, document_sha)
        counts[status] += 1
        rows.append({
            "path": rel,
            "status": status,
            "reason": reason,
            "bytes": len(raw),
            "sha256": document_sha,
            "evidence_refs": refs,
            "verified_commit_sha": verified_sha
        })
    register_bytes = REGISTER.read_bytes() if REGISTER.exists() else b"{}"
    source_hash.update(b"status-register\\0" + register_bytes)
    total = len(rows)
    percentages = {name: round((counts[name] / total * 100), 2) if total else 0.0 for name in CATEGORIES}
    return {
        "schema": "dreamco.command_center.documentation_catalog.v1",
        "source_sha256": source_hash.hexdigest(),
        "status_register_sha256": hashlib.sha256(register_bytes).hexdigest(),
        "status_register": "docs/documentation-status-register.json",
        "summary": {
            "markdown_files": total,
            "classified_files": sum(counts.values()),
            "counts": {name: counts[name] for name in CATEGORIES},
            "percentages": percentages,
            "tested_requires_exact_document_hash_and_test_commit_sha": True,
            "unverified_documents_are_not_marked_tested": True
        },
        "rules": {
            "plan_only": "Plan, roadmap, proposal, strategy, vision, or concept document; not evidence of implementation.",
            "needs_work": "Explicit incomplete-work marker requiring owner triage.",
            "needs_testing": "Implementation references exist but no exact-commit successful test receipt exists.",
            "tested": "Explicit register entry has exact current 40-character commit SHA, successful check status, and HTTPS run URL.",
            "catalogued": "Indexed but insufficient evidence for another lifecycle category."
        },
        "files": rows
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build_catalog()
    rendered = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not args.output.exists() or args.output.read_text(encoding="utf-8") != rendered:
            raise SystemExit("documentation catalog is stale or missing")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(json.dumps(payload["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
