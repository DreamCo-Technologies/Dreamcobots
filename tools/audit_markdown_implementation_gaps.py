#!/usr/bin/env python3
"""Audit Git-tracked Markdown plans against repository implementation references."""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.markdown_capability_compiler import compile_repository

POLICY_PATH = ROOT / "config/buddy/markdown-implementation-gap-policy.json"
JSON_OUTPUT = ROOT / "config/generated/markdown-implementation-gap-audit.json"
WEB_OUTPUT = ROOT / "website/data/markdown-implementation-gap-audit.json"
REPORT_OUTPUT = ROOT / "reports/MARKDOWN_IMPLEMENTATION_GAP_AUDIT.md"
PATH_SUFFIXES = {
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".json",
    ".yml",
    ".yaml",
    ".html",
    ".css",
    ".sh",
    ".toml",
    ".sql",
}


def now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def tracked_markdown(root: Path = ROOT) -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--", "*.md", "*.mdx"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    policy = json.loads(
        (root / "config/buddy/markdown-implementation-gap-policy.json").read_text(
            encoding="utf-8"
        )
    )
    excluded = set(policy["excluded_path_segments"])
    excluded_paths = set(policy.get("excluded_paths", []))
    return sorted(
        root / line
        for line in result.stdout.splitlines()
        if line
        and line not in excluded_paths
        and not excluded.intersection(Path(line).parts)
    )


def _reference_tokens(text: str) -> set[tuple[str, bool]]:
    """Retain link-vs-inline context and explicit relative prefixes."""
    candidates = {(value, False) for value in re.findall(r"`([^`]+)`", text)}
    candidates.update((value, True) for value in re.findall(r"\]\(([^)]+)\)", text))
    tokens = set()
    for value, is_link in candidates:
        parts = value.strip().split()
        if not parts:
            continue
        token = parts[0].lstrip("([")
        token = token.rstrip(".,;:()[]")
        if token.startswith(("https://", "http://", "mailto:", "#")):
            continue
        tokens.add((token, is_link))
    return tokens


def _candidate_tokens(text: str) -> set[str]:
    # Public inventory helpers retain the historical normalized spelling.
    return {token.removeprefix("./") for token, _ in _reference_tokens(text)}


def candidate_path_templates(text: str) -> set[str]:
    """Return path patterns that intentionally contain placeholders or globs."""
    return {
        token
        for token in _candidate_tokens(text)
        if any(marker in token for marker in ("<", ">", "{", "}", "*"))
        and "/" in token
        and Path(token.rstrip("}])>,;")).suffix.lower() in PATH_SUFFIXES
    }


def candidate_external_paths(text: str) -> set[str]:
    """Return machine-local absolute paths, not repository-relative references."""
    roots = ("/home/", "/workspace/", "/mnt/", "/tmp/", "/Users/", "/root/")
    return {token for token in _candidate_tokens(text) if token.startswith(roots)}


def candidate_paths(text: str) -> set[str]:
    """Return concrete repository-relative paths, excluding templates and local paths."""
    output = set()
    templates = candidate_path_templates(text)
    external = candidate_external_paths(text)
    for token in _candidate_tokens(text):
        if token in templates or token in external:
            continue
        if token.startswith("/"):
            token = token.lstrip("/")
        suffix = Path(token).suffix.lower()
        if suffix not in PATH_SUFFIXES:
            continue
        if "/" not in token and not token.startswith(".github/"):
            continue
        output.add(token)
    return output


def classify_reference(path: str, policy: dict[str, Any]) -> str:
    for kind, roots in policy["path_roots"].items():
        if any(path.startswith(root) for root in roots):
            return kind
    if path.startswith(".github/workflows/"):
        return "workflows"
    return "other"


def inventory_count_claims(text: str, policy: dict[str, Any]) -> list[dict[str, Any]]:
    units = sorted(
        {str(value) for value in policy.get("inventory_count_units", [])},
        key=len,
        reverse=True,
    )
    if not units:
        return []
    unit_pattern = "|".join(re.escape(value) for value in units)
    count_pattern = re.compile(
        rf"\b\d[\d,]*(?:\+)?\s+(?:{unit_pattern})\b", re.IGNORECASE
    )
    range_pattern = re.compile(
        r"^\s*#{1,6}\s+\d+\s*[–-]\s*\d+\b|\b\d[\d,]*\s*[-–]\s*category\b", re.IGNORECASE
    )
    claims = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        matches = [match.group(0) for match in count_pattern.finditer(line)]
        matches.extend(match.group(0) for match in range_pattern.finditer(line))
        for matched in matches:
            claims.append(
                {
                    "line": line_number,
                    "match": matched,
                    "excerpt": line.strip()[:280],
                    "review_required": True,
                }
            )
    return claims


def _resolve_concrete_reference(
    root: Path,
    document: str,
    token: str,
    is_link: bool,
    tracked_paths: set[str] | None,
) -> tuple[str | None, str]:
    """Resolve root, document-local and unique package-local references safely.

    Explicit ./ and ../ are document-relative. Markdown links first use
    their document directory; a repository-relative spelling remains a
    reference for compatibility. Bare inline code retains root priority;
    only a unique existing ancestor-relative file is accepted as a package
    reference when the root form is absent. No outside or untracked file is
    accepted as repository evidence.
    """
    root = root.resolve()
    if document.startswith("/") or posixpath.normpath(document).startswith("../"):
        return None, token
    directory = posixpath.dirname(document)

    def normalize(candidate: str) -> str:
        return posixpath.normpath(candidate)

    def inside(candidate: str) -> bool:
        if candidate in (".", "..") or candidate.startswith(("../", "/")):
            return False
        try:
            return (root / candidate).resolve().is_relative_to(root)
        except (OSError, RuntimeError):
            return False

    def existing(candidate: str) -> bool:
        if not inside(candidate):
            return False
        target = root / candidate
        if tracked_paths is not None and (
            candidate not in tracked_paths
            or target.resolve().relative_to(root).as_posix() not in tracked_paths
        ):
            return False
        return target.is_file()

    if token.startswith(("./", "../")):
        target = normalize(posixpath.join(directory, token))
        return (
            (target, target)
            if existing(target)
            else (None, target if inside(target) else token)
        )
    if token.startswith("/"):
        target = normalize(token.lstrip("/"))
        return (target, target) if existing(target) else (None, target)

    repository_path = normalize(token)
    document_path = normalize(posixpath.join(directory, token))
    if is_link and existing(document_path):
        return document_path, document_path
    if existing(repository_path):
        return repository_path, repository_path
    if not is_link:
        ancestors = []
        folder = directory
        while folder and folder != ".":
            candidate = normalize(posixpath.join(folder, token))
            if existing(candidate):
                ancestors.append(candidate)
            folder = posixpath.dirname(folder)
        if len(set(ancestors)) == 1:
            return ancestors[0], ancestors[0]
    return None, repository_path


def analyze_document(
    relative: str,
    text: str,
    policy: dict[str, Any],
    root: Path = ROOT,
    tracked_paths: set[str] | None = None,
) -> dict[str, Any]:
    path_templates = sorted(candidate_path_templates(text))
    external_paths = sorted(candidate_external_paths(text))
    concrete = candidate_paths(text)
    root = root.resolve()
    existing_paths: set[str] = set()
    missing_paths: set[str] = set()
    for token, is_link in _reference_tokens(text):
        normalized = token.removeprefix("./")
        if normalized in path_templates or normalized in external_paths:
            continue
        if normalized.lstrip("/") not in concrete:
            continue
        resolved, unresolved = _resolve_concrete_reference(
            root, relative, token, is_link, tracked_paths
        )
        if resolved is None:
            missing_paths.add(unresolved)
        else:
            existing_paths.add(resolved)
    existing = sorted(existing_paths)
    missing = sorted(missing_paths)
    buckets: dict[str, list[str]] = {key: [] for key in policy["path_roots"]}
    for path in existing:
        kind = classify_reference(path, policy)
        if kind in buckets:
            buckets[kind].append(path)
    count_claims = inventory_count_claims(text, policy)
    actionable_lines = [
        line.strip()
        for line in text.splitlines()
        if re.search(
            r"\b(must|should|shall|required|needs to|implement|build|create|support|enable|provide|automate|verify|test|deploy)\b",
            line,
            re.IGNORECASE,
        )
        and line.strip()
    ]
    if missing:
        status = "broken_path_references"
        next_action = (
            "Repair or explicitly supersede the missing repository path references."
        )
    elif not buckets["implementation"]:
        status = (
            "implementation_reference_missing" if actionable_lines else "reference_only"
        )
        next_action = "Find or build the implementation, or record why the requirement is intentionally documentation-only."
    elif not buckets["tests"]:
        status = "test_reference_missing"
        next_action = "Add focused tests and acceptance evidence for the referenced implementation."
    else:
        status = "implementation_and_test_paths_referenced_not_verified"
        next_action = "Run the linked tests and attach CI, benchmark, regression, and runtime evidence before promotion."
    return {
        "path": relative,
        "title": next(
            (
                line.lstrip("# ").strip()
                for line in text.splitlines()
                if line.startswith("#")
            ),
            Path(relative).stem,
        ),
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "actionable_claim_lines": len(actionable_lines),
        "numeric_inventory_claims": count_claims,
        "count_claim_review_required": bool(count_claims),
        "referenced_paths": existing,
        "missing_paths": missing,
        "path_templates": path_templates,
        "external_paths": external_paths,
        "implementation_paths": sorted(buckets["implementation"]),
        "test_paths": sorted(buckets["tests"]),
        "workflow_paths": sorted(buckets["workflows"]),
        "configuration_paths": sorted(buckets["configuration"]),
        "documentation_paths": sorted(buckets["documentation"]),
        "gap_status": status,
        "next_action": next_action,
        "execution_verified": False,
    }


def build(root: Path = ROOT) -> dict[str, Any]:
    policy = json.loads(
        (root / "config/buddy/markdown-implementation-gap-policy.json").read_text(
            encoding="utf-8"
        )
    )
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True, text=True
    )
    tracked_paths = set(tracked.stdout.split("\0"))
    documents = []
    for path in tracked_markdown(root):
        relative = path.relative_to(root).as_posix()
        documents.append(
            analyze_document(
                relative,
                path.read_text(encoding="utf-8", errors="replace"),
                policy,
                root,
                tracked_paths,
            )
        )
    counts = Counter(row["gap_status"] for row in documents)
    capability = compile_repository(root)
    capability_summary = {
        "schema": capability["schema"],
        "canonical_lane_count": capability["canonical_lane_count"],
        "markdown_documents_scanned": capability["markdown_documents_scanned"],
        "specifications_found": capability["specifications_found"],
        "valid_specifications": capability["valid_specifications"],
        "candidate_ready": capability["candidate_ready"],
        "specification_only": capability["specification_only"],
        "example_blocks_ignored": capability.get("example_blocks_ignored", 0),
        "errors": capability["errors"],
        "execution_performed": False,
        "mastery_claimed": False,
        "release_authorized": False,
    }
    return {
        "schema": "dreamco.buddy.markdown_implementation_gap_audit.v1",
        "generated_at": now_iso(),
        "inventory_mode": policy["inventory_mode"],
        "document_count": len(documents),
        "actionable_claim_lines": sum(
            row["actionable_claim_lines"] for row in documents
        ),
        "documents_with_count_claims": sum(
            row["count_claim_review_required"] for row in documents
        ),
        "numeric_inventory_claim_count": sum(
            len(row["numeric_inventory_claims"]) for row in documents
        ),
        "gap_status_counts": dict(sorted(counts.items())),
        "structured_capability_compilation": capability_summary,
        "documents_with_missing_paths": sum(
            bool(row["missing_paths"]) for row in documents
        ),
        "documents_with_path_templates": sum(
            bool(row["path_templates"]) for row in documents
        ),
        "path_template_reference_count": sum(
            len(row["path_templates"]) for row in documents
        ),
        "documents_with_external_paths": sum(
            bool(row["external_paths"]) for row in documents
        ),
        "external_path_reference_count": sum(
            len(row["external_paths"]) for row in documents
        ),
        "documents_without_implementation_references": sum(
            not row["implementation_paths"] for row in documents
        ),
        "documents_without_test_references": sum(
            bool(row["implementation_paths"]) and not row["test_paths"]
            for row in documents
        ),
        "documents": documents,
        "truth_boundary": "This report maps documentation references to repository paths. It does not prove that code implements the full requirement, that tests pass, or that a feature is production-ready.",
    }


def render_report(data: dict[str, Any]) -> str:
    lines = [
        "# Markdown-to-Implementation Gap Audit",
        "",
        f"Generated: {data['generated_at']}",
        "",
        "This is a live inventory of Git-tracked Markdown requirements and their linked repository paths. Counts are computed from the current Git tree; no document, claim, or reference count is a fixed ceiling.",
        "",
        "## Current derived summary",
        "",
        f"- Markdown documents scanned: {data['document_count']}",
        f"- Actionable claim lines detected: {data['actionable_claim_lines']}",
        f"- Documents with missing path references: {data['documents_with_missing_paths']}",
        f"- Path-template references (not concrete repository paths): {data.get('path_template_reference_count', 0)} across {data.get('documents_with_path_templates', 0)} documents",
        f"- Machine-local absolute paths (not repository paths): {data.get('external_path_reference_count', 0)} across {data.get('documents_with_external_paths', 0)} documents",
        f"- Documents without implementation references: {data['documents_without_implementation_references']}",
        f"- Documents with implementation references but no test references: {data['documents_without_test_references']}",
        f"- Documents with inventory count claims: {data['documents_with_count_claims']}",
        f"- Inventory count claims requiring review: {data['numeric_inventory_claim_count']}",
        "",
        "## Structured Markdown-to-capability compilation",
        "",
        f"- Canonical lanes checked: {data.get('structured_capability_compilation', {}).get('canonical_lane_count', 0)}",
        f"- Explicit capability specifications: {data.get('structured_capability_compilation', {}).get('specifications_found', 0)}",
        f"- Valid specifications: {data.get('structured_capability_compilation', {}).get('valid_specifications', 0)}",
        f"- Candidate bundles with source and tests: {data.get('structured_capability_compilation', {}).get('candidate_ready', 0)}",
        f"- Specification-only records: {data.get('structured_capability_compilation', {}).get('specification_only', 0)}",
        f"- Documentation example blocks ignored: {data.get('structured_capability_compilation', {}).get('example_blocks_ignored', 0)}",
        f"- Invalid structured blocks: {len(data.get('structured_capability_compilation', {}).get('errors', []))}",
        "- Execution, mastery and release authorization: Not performed by the compiler.",
        "",
        "## Fixed-count claims requiring review",
        "",
    ]
    for row in data["documents"]:
        for claim in row.get("numeric_inventory_claims", []):
            # Quoted links are relative to their source document, so keep them literal here.
            excerpt = claim["excerpt"].replace("](", "]\\(")
            lines.append(f"- {row['path']}:{claim['line']} — {excerpt}")
    lines.extend(
        [
            "",
            "These are candidate count claims, not automatically incorrect values. Convert live inventory counts to generated values or label historical snapshots with their source and review date.",
            "",
            "## Gap inventory",
            "",
        ]
    )
    for row in data["documents"]:
        implementation = (
            ", ".join(row.get("implementation_paths", [])) or "None detected"
        )
        tests = ", ".join(row.get("test_paths", [])) or "None detected"
        missing = ", ".join(row.get("missing_paths", [])) or "None detected"
        templates = ", ".join(row.get("path_templates", [])) or "None detected"
        external = ", ".join(row.get("external_paths", [])) or "None detected"
        lines.extend(
            [
                f"### {row['path']}",
                "",
                f"- Status: {row['gap_status']}",
                f"- Actionable claim lines: {row['actionable_claim_lines']}",
                f"- Implementation paths: {implementation}",
                f"- Test paths: {tests}",
                f"- Missing paths: {missing}",
                f"- Path templates: {templates}",
                f"- Machine-local paths: {external}",
                f"- Next action: {row['next_action']}",
                "- Execution verified: No; run-specific evidence is required.",
                "",
            ]
        )
    for error in data.get("structured_capability_compilation", {}).get("errors", []):
        lines.append(
            f"- Compiler error: {error.get('source', 'unknown')}: {error.get('error', 'invalid specification')}"
        )
    lines.extend(["", "## Truth boundary", "", data["truth_boundary"], ""])
    # Keep generated Markdown clean under git diff --check.
    return "\n".join(line.rstrip() for line in lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--write",
        action="store_true",
        help="regenerate JSON, Pages mirror, and Markdown report",
    )
    mode.add_argument(
        "--check", action="store_true", help="fail when generated outputs are stale"
    )
    args = parser.parse_args()
    data = build()
    if args.check and JSON_OUTPUT.exists():
        try:
            previous = json.loads(JSON_OUTPUT.read_text(encoding="utf-8"))
            data["generated_at"] = previous.get("generated_at")
        except (json.JSONDecodeError, OSError):
            pass
    outputs = {
        JSON_OUTPUT: json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        WEB_OUTPUT: (
            json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n"
        ),
        REPORT_OUTPUT: render_report(data),
    }
    drift = [
        path
        for path, value in outputs.items()
        if not path.exists() or path.read_text(encoding="utf-8") != value
    ]
    if args.check:
        if drift:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "drift": [path.relative_to(ROOT).as_posix() for path in drift],
                    },
                    indent=2,
                )
            )
            return 1
    else:
        for path, value in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "documents": data["document_count"],
                "gaps": data["gap_status_counts"],
                "output": REPORT_OUTPUT.relative_to(ROOT).as_posix(),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
