"""Rebuild the governed Markdown knowledge-base catalog and category indexes."""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "docs/knowledge-base/catalog.json"
GENERATED_PREFIX = "docs/knowledge-base/"
CLASSIFICATION_METHOD = "repository_path_and_filename_rules_v1"
BT = chr(96)
FENCE = BT * 3


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, text=True, capture_output=True, check=False
    )
    if result.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def read_tree(root: Path, commit: str) -> tuple[dict[str, dict[str, Any]], int]:
    raw = subprocess.run(
        ["git", "ls-tree", "-r", "-l", "-z", commit],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if raw.returncode:
        raise RuntimeError(
            f"git ls-tree failed: {raw.stderr.decode('utf-8', 'replace')}"
        )
    blobs: dict[str, dict[str, Any]] = {}
    for entry in raw.stdout.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        fields = metadata.decode("ascii").split()
        if len(fields) < 4 or fields[1] != "blob":
            continue
        path = raw_path.decode("utf-8", "surrogateescape")
        blobs[path] = {"sha": fields[2], "size_bytes": int(fields[3])}
    return blobs, len(blobs)


def read_index(root: Path) -> dict[str, str]:
    raw = subprocess.run(
        ["git", "ls-files", "-s", "-z"], cwd=root, capture_output=True, check=False
    )
    if raw.returncode:
        raise RuntimeError(
            f"git ls-files failed: {raw.stderr.decode('utf-8', 'replace')}"
        )
    entries: dict[str, str] = {}
    for entry in raw.stdout.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        fields = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8", "surrogateescape")
        if path.lower().endswith(".md") and not path.startswith(GENERATED_PREFIX):
            entries[path] = fields[1]
    return entries


def classify_new_document(path: str) -> tuple[str, str, str, list[str]]:
    """Use conservative path rules; unknown material goes to human review."""
    lower = path.lower()
    if lower.startswith("reports/"):
        category, artifact_type, lifecycle = "reports-evidence", "report", "report"
    elif any(
        token in lower
        for token in ("onet", "training", "bootcamp", "curriculum", "course", "study")
    ):
        category, artifact_type, lifecycle = (
            "training-education",
            "implementation-guide",
            "learn",
        )
    elif any(
        token in lower
        for token in (
            "workflow",
            "github_actions",
            "github-actions",
            "triage",
            "concurrency",
            "ci-",
        )
    ):
        category = "infrastructure-devops"
        artifact_type = "policy" if "policy" in lower else "runbook"
        lifecycle = "govern" if "policy" in lower else "operate"
    else:
        category, artifact_type, lifecycle = (
            "other-review",
            "reference-document",
            "reference",
        )
    tags = []
    for token in re.findall(r"[a-z0-9]+", lower):
        if token not in {"docs", "reports", "buddy", "md", "mdx"} and token not in tags:
            tags.append(token)
    return category, artifact_type, lifecycle, tags[:10]


def build_catalog(
    existing: dict[str, Any],
    source_entries: dict[str, dict[str, Any]],
    source_commit: str,
    source_tree_sha: str,
    generated_at: str,
) -> dict[str, Any]:
    categories = [dict(category) for category in existing.get("categories", [])]
    category_by_key = {category["key"]: category for category in categories}
    old_documents = {item["path"]: item for item in existing.get("documents", [])}
    removed = sorted(set(old_documents) - set(source_entries))
    if removed:
        raise ValueError(
            "source documents disappeared; review removals before regenerating: "
            + ", ".join(removed[:10])
        )
    documents = []
    for path in sorted(source_entries):
        metadata = source_entries[path]
        if path in old_documents:
            document = dict(old_documents[path])
            document["source_blob_sha"] = metadata["sha"]
            document["size_bytes"] = metadata["size_bytes"]
        else:
            category, artifact_type, lifecycle, tags = classify_new_document(path)
            if category not in category_by_key:
                category = "other-review"
            document = {
                "path": path,
                "category": category,
                "artifact_type": artifact_type,
                "documentation_lifecycle_intent": lifecycle,
                "evidence_status": "not_assessed",
                "classification_method": CLASSIFICATION_METHOD,
                "source_blob_sha": metadata["sha"],
                "size_bytes": metadata["size_bytes"],
                "tags": tags,
            }
        if document.get("evidence_status") != "not_assessed":
            raise ValueError(
                f"{path}: evidence_status must remain not_assessed until independently reviewed"
            )
        if document.get("category") not in category_by_key:
            raise ValueError(f"{path}: unknown category {document.get('category')!r}")
        document["classification_method"] = CLASSIFICATION_METHOD
        documents.append(document)
    counts: dict[str, int] = defaultdict(int)
    blobs: dict[str, list[str]] = defaultdict(list)
    for document in documents:
        counts[document["category"]] += 1
        blobs[document["source_blob_sha"]].append(document["path"])
    for category in categories:
        category["count"] = counts[category["key"]]
    duplicates = [
        {"blob_sha": sha, "paths": sorted(paths)}
        for sha, paths in sorted(blobs.items())
        if len(paths) > 1
    ]
    catalog = dict(existing)
    catalog["source_branch"] = "main"
    catalog["source_commit"] = source_commit
    catalog["source_tree_sha"] = source_tree_sha
    catalog["generated_at"] = generated_at
    catalog["total_markdown_documents"] = len(documents)
    catalog["classification_method"] = CLASSIFICATION_METHOD
    catalog["categories"] = categories
    catalog["duplicate_blob_groups"] = duplicates
    catalog["documents"] = documents
    return catalog


def render_category_index(
    category: dict[str, Any], documents: list[dict[str, Any]]
) -> str:
    parent = posixpath.dirname(category["index_path"])
    lines = [
        f"# {category['name']}",
        "",
        category["description"],
        "",
        f"**Documents:** {category['count']}",
        "",
        "**Classification:** deterministic path/title heuristic; review the catalog before treating this assignment as authoritative.",
        "",
        "## Documents",
        "",
    ]
    for document in documents:
        relative = posixpath.relpath(document["path"], parent)
        target = relative
        label = document["path"].replace(BT, "")
        lines.append(
            f"- [{BT}{label}{BT}]({target}) — {BT}{document['artifact_type']}{BT}; "
            f"lifecycle intent: {BT}{document['documentation_lifecycle_intent']}{BT}; "
            f"{document['size_bytes']} bytes"
        )
    return "\n".join(lines) + "\n"


def render_readme(catalog: dict[str, Any], repository_file_count: int) -> str:
    categories = catalog["categories"]
    total = catalog["total_markdown_documents"]
    duplicates = len(catalog["duplicate_blob_groups"])
    review_count = next(
        (c["count"] for c in categories if c["key"] == "other-review"), 0
    )
    lines = [
        "# DreamCo Markdown Knowledge Base",
        "",
        "This is the navigational and analytical index for the repository's Markdown corpus.",
        "",
        "- [Taxonomy and governance rules](TAXONOMY.md)",
        "- [Machine-readable document catalog](catalog.json)",
        "- [Classification distribution and data-quality report](QUALITY_REPORT.md)",
        "",
        "## Corpus snapshot",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Markdown files indexed | {total:,} |",
        f"| Repository tracked files scanned | {repository_file_count:,} |",
        f"| Primary categories | {len(categories)} |",
        f"| Duplicate-content groups flagged | {duplicates} |",
        f"| Documents awaiting classification review | {review_count} |",
        f"| Source snapshot | {BT}{catalog['source_commit']}{BT} |",
        "",
        "## Browse by domain",
        "",
    ]
    for category in categories:
        relative = posixpath.relpath(category["index_path"], "docs/knowledge-base")
        lines.append(
            f"- [{category['name']}]({relative}) — {category['count']:,} documents"
        )
    lines.extend(
        [
            "",
            "## Important interpretation",
            "",
            "This is a **path- and filename-derived first-pass classification**. It does not claim that all documents have been semantically read, that their requirements are implemented, or that their evidence is verified. The catalog records each source path and Git blob SHA so later audits can detect changes and preserve provenance. Every document remains "
            + BT
            + "not_assessed"
            + BT
            + " until independently reviewed.",
            "",
            "## Preservation and governance",
            "",
            "Original Markdown files remain at their current paths. Category pages link to source documents rather than moving them, preserving relative links, registry paths, workflow references, and automation contracts. Duplicate groups are review candidates only; nothing is deleted or merged automatically.",
            "",
            "## Validation",
            "",
            "Run the repository-backed provenance and index checks from the repository root:",
            "",
            FENCE + "bash",
            "python scripts/build_markdown_knowledge_base.py",
            "python -m unittest tests.test_markdown_knowledge_base",
            "python -m unittest tests.test_markdown_knowledge_base_validator",
            "python scripts/validate_markdown_knowledge_base.py",
            FENCE,
            "",
            "The validator checks source commit/tree identity, all tracked Markdown paths, blob hashes and sizes, category counts and links, evidence-status defaults, and duplicate groups. The quality report documents class imbalance and where content-based semantic review is still needed.",
            "",
        ]
    )
    return "\n".join(lines)


def render_taxonomy(catalog: dict[str, Any]) -> str:
    lines = [
        "# Markdown Knowledge Taxonomy",
        "",
        "## Purpose",
        "",
        "This taxonomy organizes the repository's Markdown corpus as a governed knowledge base. It separates subject domain from artifact type, intended lifecycle stage, and evidence status so documentation can support discovery, analytics, engineering traceability, and audits.",
        "",
        "## Primary domains",
        "",
        "| Category key | Domain | Scope | Documents |",
        "|---|---|---|---:|",
    ]
    for category in catalog["categories"]:
        description = category["description"].replace("|", "\\|")
        lines.append(
            f"| {BT}{category['key']}{BT} | {category['name']} | {description} | {category['count']:,} |"
        )
    lines.extend(
        [
            "",
            "## Metadata dimensions",
            "",
            "- **Primary domain (category):** one controlled category from the table above.",
            "- **Artifact type (artifact_type):** what the document is, such as bot profile, specification, curriculum, benchmark, report, or runbook.",
            "- **Documentation lifecycle intent:** the stage the document primarily supports: design, build, validate, operate, govern, learn, report, or reference. This is inferred from location and title; it is not a project status.",
            "- **Evidence status:** initialized to "
            + BT
            + "not_assessed"
            + BT
            + ". A document's existence is not proof that an implementation, test, dataset, model, or deployment exists.",
            "- **Tags:** normalized filename/path tokens for filtering and search.",
            "- **Provenance:** source path, Git blob SHA, and byte size.",
            "",
            "## Classification and governance rules",
            "",
            "1. Original Markdown files remain at their current paths in this first pass. Category pages link to source documents rather than moving them, preserving existing relative links, automation paths, bot registries, and external references.",
            "2. Every tracked Markdown file outside "
            + BT
            + "docs/knowledge-base/"
            + BT
            + " appears exactly once in "
            + BT
            + "catalog.json"
            + BT
            + " and exactly once in a primary category index.",
            "3. Classification is deterministic and based on repository path and filename rules ("
            + BT
            + CLASSIFICATION_METHOD
            + BT
            + "); it is a first-pass assignment, not semantic review of every document's body.",
            "4. "
            + BT
            + "other-review"
            + BT
            + " is an explicit review queue, not a hidden miscellaneous bucket. New documents with insufficient path/title signals are routed there.",
            "5. Duplicate blob hashes are flagged for review. Do not delete or merge duplicates until canonical ownership, inbound links, and differing context have been checked.",
            "6. Preserve historical and reference documents. Retire or supersede them with explicit metadata and links; do not silently delete them.",
            "7. Actionable requirements must be traceable through: source document → requirement → capability → implementation → test → evidence → deployment. Never infer completion from prose alone.",
            "8. Do not claim live execution, trained weights, production integrations, or passing tests without independently inspectable evidence.",
            "",
            "## Updating the catalog",
            "",
            "Run "
            + BT
            + "python scripts/build_markdown_knowledge_base.py"
            + BT
            + " after Markdown additions, deletions, or renames. The generator preserves existing classifications, routes unknown new documents to "
            + BT
            + "other-review"
            + BT
            + ", and fails closed on source removals until they are reviewed. Run it in "
            + BT
            + "--check"
            + BT
            + " mode in CI to prove the committed catalog and indexes match the source snapshot.",
            "",
        ]
    )
    return "\n".join(lines)


def render_quality_report(catalog: dict[str, Any]) -> str:
    categories = catalog["categories"]
    total = catalog["total_markdown_documents"]
    duplicates = len(catalog["duplicate_blob_groups"])
    review_count = next(
        (c["count"] for c in categories if c["key"] == "other-review"), 0
    )
    ordered = sorted(categories, key=lambda c: (-c["count"], c["name"]))
    data_count = next(
        (c["count"] for c in categories if c["key"] == "data-analytics"), 0
    )
    lines = [
        "# Markdown Knowledge-Base Quality Report",
        "",
        "## Snapshot",
        "",
        "| Measure | Result |",
        "|---|---:|",
        f"| Tracked source Markdown documents | {total:,} |",
        f"| Primary categories | {len(categories)} |",
        f"| Exact duplicate-content groups | {duplicates} |",
        f"| Documents in classification review | {review_count} ({review_count / total * 100:.1f}%) |",
        f"| Documents with evidence status {BT}not_assessed{BT} | {total:,} (100%) |",
        f"| Source snapshot | {BT}{catalog['source_commit']}{BT} |",
        "",
        "## Category distribution",
        "",
        "| Domain | Documents | Share |",
        "|---|---:|---:|",
    ]
    for category in ordered:
        lines.append(
            f"| {category['name']} | {category['count']:,} | {category['count'] / total * 100:.1f}% |"
        )
    lines.extend(
        [
            "",
            "Percentages are rounded to one decimal place and may not sum to exactly 100%.",
            "",
            "## Data-quality interpretation",
            "",
            f"1. **High class imbalance:** the largest category contains {ordered[0]['count']:,} of {total:,} documents ({ordered[0]['count'] / total * 100:.1f}%). This is a review signal, not proof that the distribution is wrong.",
            "2. **Artifact type is separate from subject domain:** a bot profile or agent instruction describes document form/ownership, not necessarily subject matter. Data science, analytics, model evaluation, trading, or education content should remain discoverable by subject-domain tags even when its artifact type is a profile.",
            f"3. **Data-science coverage requires content review:** the Data Engineering & Analytics category currently contains {data_count} documents ({data_count / total * 100:.1f}%). This is a path/title-derived first pass; dataset cards, feature engineering, metrics, experiment design, statistical methods, telemetry, and analytics material may be classified elsewhere.",
            "4. **Evidence is intentionally unassessed:** 100% of records remain "
            + BT
            + "not_assessed"
            + BT
            + ". A document's presence, title, or profile text does not prove that a capability, dataset, model, test, or deployment exists.",
            f"5. **Duplicates are review candidates only:** {duplicates} exact-blob groups are surfaced. No duplicate is deleted or merged automatically.",
            "",
            "## Recommended next classification pass",
            "",
            "- Keep "
            + BT
            + "artifact_type"
            + BT
            + ", "
            + BT
            + "division"
            + BT
            + ", "
            + BT
            + "lifecycle_intent"
            + BT
            + ", "
            + BT
            + "evidence_status"
            + BT
            + ", and "
            + BT
            + "subject_domain"
            + BT
            + " as separate dimensions.",
            "- Classify bot profiles using their Description, Capabilities, and Target Users sections—not the "
            + BT
            + "bots/"
            + BT
            + " path alone.",
            "- Add explicit data-science subtopics: data engineering, analytics/BI, experimentation and causal inference, statistics, feature engineering, data quality, evaluation, and model monitoring.",
            "- Add confidence scores and matched classification evidence; route low-confidence and conflicting matches to human review.",
            "- Review a stratified sample from the dominant category and all current review-queue records before changing primary assignments.",
            "",
            "## Reproducibility and validation",
            "",
            "The catalog records source paths, Git blob hashes, byte sizes, and the exact source commit. Run:",
            "",
            FENCE + "bash",
            "python scripts/build_markdown_knowledge_base.py",
            "python -m unittest tests.test_markdown_knowledge_base",
            "python -m unittest tests.test_markdown_knowledge_base_validator",
            "python scripts/validate_markdown_knowledge_base.py",
            FENCE,
            "",
            "The validator checks source-tree provenance, current tracked-file coverage, blob sizes, category counts, category links, evidence defaults, and completeness of duplicate groups. It does not claim semantic review of all source document bodies.",
            "",
        ]
    )
    return "\n".join(lines)


def build_outputs(
    catalog: dict[str, Any], repository_file_count: int
) -> dict[str, str]:
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for document in catalog["documents"]:
        by_category[document["category"]].append(document)
    outputs = {
        "docs/knowledge-base/catalog.json": json.dumps(
            catalog, indent=2, ensure_ascii=False
        )
        + "\n",
        "docs/knowledge-base/README.md": render_readme(catalog, repository_file_count),
        "docs/knowledge-base/TAXONOMY.md": render_taxonomy(catalog),
        "docs/knowledge-base/QUALITY_REPORT.md": render_quality_report(catalog),
    }
    for category in catalog["categories"]:
        outputs[category["index_path"]] = render_category_index(
            category, by_category[category["key"]]
        )
    return outputs


def source_markdown(blobs: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        p: m
        for p, m in blobs.items()
        if p.lower().endswith(".md") and not p.startswith(GENERATED_PREFIX)
    }


def generate(root: Path, check: bool) -> list[str]:
    catalog_path = root / "docs/knowledge-base/catalog.json"
    existing = json.loads(catalog_path.read_text(encoding="utf-8"))
    head = git(root, "rev-parse", "HEAD")
    current_source = read_index(root)
    head_blobs, head_file_count = read_tree(root, head)
    head_entries = source_markdown(head_blobs)
    if current_source != {p: m["sha"] for p, m in head_entries.items()}:
        raise ValueError(
            "tracked Markdown differs from the source snapshot; regenerate after committing source docs"
        )

    # A generated-only commit must not invalidate its own source anchor. Retain
    # the prior exact commit/tree when its complete source inventory still matches
    # HEAD. This also avoids repeatedly changing the published README and indexes.
    source_commit = head
    source_entries = head_entries
    repository_file_count = head_file_count
    previous_commit = existing.get("source_commit")
    previous_valid = isinstance(previous_commit, str) and bool(
        re.fullmatch(r"[0-9a-f]{40}", previous_commit)
    )
    if not previous_valid and check:
        raise ValueError("catalog source_commit must be a full SHA")
    if previous_valid:
        ancestor = subprocess.run(
            ["git", "merge-base", "--is-ancestor", previous_commit, head],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if ancestor.returncode:
            if check:
                raise ValueError("catalog source_commit is not an ancestor of HEAD")
        else:
            previous_blobs, previous_file_count = read_tree(root, previous_commit)
            previous_entries = source_markdown(previous_blobs)
            if previous_entries == head_entries:
                source_commit = previous_commit
                source_entries = previous_entries
                repository_file_count = previous_file_count
            elif check:
                raise ValueError(
                    "tracked Markdown differs from the source snapshot; regenerate after committing source docs"
                )
    tree_sha = git(root, "rev-parse", f"{source_commit}^{{tree}}")
    generated_at = git(root, "show", "-s", "--format=%cs", source_commit)
    catalog = build_catalog(
        existing, source_entries, source_commit, tree_sha, generated_at
    )
    outputs = build_outputs(catalog, repository_file_count)
    changed = []
    for relative, expected in outputs.items():
        path = root / relative
        actual = path.read_text(encoding="utf-8") if path.exists() else None
        if actual != expected:
            changed.append(relative)
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(expected, encoding="utf-8")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if generated files differ"
    )
    args = parser.parse_args()
    try:
        changed = generate(ROOT, args.check)
    except (OSError, json.JSONDecodeError, RuntimeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if changed and args.check:
        for path in changed:
            print(f"STALE: {path}", file=sys.stderr)
        print(
            f"Knowledge-base generation check failed: {len(changed)} stale file(s).",
            file=sys.stderr,
        )
        return 1
    if changed:
        print(f"Knowledge base regenerated: {len(changed)} file(s) updated.")
    else:
        print("Knowledge base is current.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
