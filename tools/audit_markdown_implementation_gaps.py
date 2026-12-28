"""Audit Git-tracked Markdown plans against repository implementation references."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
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


def tracked_markdown_inventory(root: Path = ROOT) -> tuple[list[Path], list[str]]:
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
    excluded_segments = set(policy["excluded_path_segments"])
    excluded_paths = set(policy.get("excluded_paths", []))
    derived_paths = set(policy.get("derived_markdown_paths", []))
    derived_prefixes = tuple(policy.get("derived_markdown_prefixes", []))
    source, derived = [], []
    for relative in result.stdout.splitlines():
        if not relative or excluded_segments.intersection(Path(relative).parts):
            continue
        if relative in derived_paths or relative.startswith(derived_prefixes):
            derived.append(relative)
        elif relative not in excluded_paths:
            source.append(root / relative)
    return sorted(source), sorted(derived)


def tracked_markdown(root: Path = ROOT) -> list[Path]:
    return tracked_markdown_inventory(root)[0]


def _candidate_tokens(text: str) -> set[str]:
    candidates = set(re.findall(r"`([^`]+)`", text))
    candidates.update(re.findall(r"\]\(([^)]+)\)", text))
    tokens = set()
    for value in candidates:
        parts = value.strip().split()
        if not parts:
            continue
        token = parts[0].lstrip("([")
        token = token.rstrip(".,;:()[]")
        token = token.removeprefix("./")
        if token.startswith(("https://", "http://", "mailto:", "#")):
            continue
        tokens.add(token)
    return tokens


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


def analyze_document(
    relative: str, text: str, policy: dict[str, Any], root: Path = ROOT
) -> dict[str, Any]:
    refs = sorted(candidate_paths(text))
    path_templates = sorted(candidate_path_templates(text))
    external_paths = sorted(candidate_external_paths(text))
    existing = [path for path in refs if (root / path).is_file()]
    missing = [path for path in refs if not (root / path).is_file()]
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
    documents = []
    sources, derived = tracked_markdown_inventory(root)
    for path in sources:
        relative = path.relative_to(root).as_posix()
        documents.append(
            analyze_document(
                relative,
                path.read_text(encoding="utf-8", errors="replace"),
                policy,
                root,
            )
        )
    counts = Counter(row["gap_status"] for row in documents)
    return {
        "schema": "dreamco.buddy.markdown_implementation_gap_audit.v1",
        "generated_at": now_iso(),
        "inventory_mode": policy["inventory_mode"],
        "document_count": len(documents),
        "tracked_markdown_accounted_count": len(documents) + len(derived),
        "derived_markdown_count": len(derived),
        "derived_markdown_paths": derived,
        "derived_markdown_scope": policy.get("derived_markdown_scope", ""),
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
        "This is a live inventory of Git-tracked source Markdown requirements and their linked repository paths. Counts are computed from the current Git tree; no document, claim, or reference count is a fixed ceiling.",
        "",
        "## Current derived summary",
        "",
        f"- Source Markdown documents scanned: {data['document_count']}",
        f"- Derived Markdown views separately accounted: {data.get('derived_markdown_count', 0)}",
        f"- Total Markdown paths accounted: {data.get('tracked_markdown_accounted_count', data['document_count'])}",
        f"- Actionable claim lines detected: {data['actionable_claim_lines']}",
        f"- Documents with missing path references: {data['documents_with_missing_paths']}",
        f"- Path-template references (not concrete repository paths): {data.get('path_template_reference_count', 0)} across {data.get('documents_with_path_templates', 0)} documents",
        f"- Machine-local absolute paths (not repository paths): {data.get('external_path_reference_count', 0)} across {data.get('documents_with_external_paths', 0)} documents",
        f"- Documents without implementation references: {data['documents_without_implementation_references']}",
        f"- Documents with implementation references but no test references: {data['documents_without_test_references']}",
        f"- Documents with inventory count claims: {data['documents_with_count_claims']}",
        f"- Inventory count claims requiring review: {data['numeric_inventory_claim_count']}",
        "",
    ]
    if data.get("derived_markdown_paths"):
        lines.extend(
            [
                "## Derived Markdown inventory (not independent source requirements)",
                "",
                data["derived_markdown_scope"],
                "",
                *(f"- {path}" for path in data["derived_markdown_paths"]),
                "",
            ]
        )
    lines.extend(["## Fixed-count claims requiring review", ""])
    for row in data["documents"]:
        for claim in row.get("numeric_inventory_claims", []):
            # A source excerpt is evidence, not a link relative to this report.
            # Keep the source text in JSON and render its brackets literally.
            excerpt = (
                html.escape(claim["excerpt"], quote=False)
                .replace("[", "&#91;")
                .replace("]", "&#93;")
            )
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
    lines.extend(["## Truth boundary", "", data["truth_boundary"], ""])
    # Keep generated Markdown clean under git diff --check.
    return "\n".join(line.rstrip() for line in lines).rstrip() + "\n"


def preserve_generation_timestamp(
    data: dict[str, Any], previous: dict[str, Any], *, check: bool
) -> None:
    """Do not churn timestamps on a byte-identical source/reference inventory."""
    timestamp = previous.get("generated_at")
    if not isinstance(timestamp, str):
        return

    def without_time(payload: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in payload.items() if key != "generated_at"}

    if check or without_time(data) == without_time(previous):
        data["generated_at"] = timestamp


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
    if JSON_OUTPUT.exists():
        try:
            previous = json.loads(JSON_OUTPUT.read_text(encoding="utf-8"))
            if isinstance(previous, dict):
                preserve_generation_timestamp(data, previous, check=args.check)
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
