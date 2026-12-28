"""Offline documentary competitor and Markdown evidence queue.

Reads immutable Git objects only. References are observations of official
documentation, never benchmark permission, executions, rankings or training.
Private queue pages contain opaque requirement locators; public summary counts
never expose Markdown paths, excerpts, or internal IDs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CATALOG = "config/generated/canonical-120-division-catalog.json"
FLEET = "config/model-fleet-120-registry.json"
SEED = "config/division-documentary-reference-seed.json"
AUDIT = "config/markdown-requirements-audit.json"
GAP = "config/generated/markdown-implementation-gap-audit.json"
POLICY = "config/buddy/markdown-implementation-gap-policy.json"
BASELINES = "baselines/competitor_registry.json"
MAX_PAGE = 1000
MAX_DOC_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024
MAX_DOCUMENTS = 15_000
MAX_CLAIMS = 250_000
WITHHELD_SEGMENTS = {
    ".agents",
    ".git",
    "attached_assets",
    "private",
    "secrets",
    "logs",
    "memory",
}
SHA = re.compile(r"[a-f0-9]{40}\Z")
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")
SAFETY = re.compile(
    r"\b(?:weapon|weapons|missile|missiles|attack drone|targeting|fire.control|warhead|ammunition|bomb|explosive|ballistic|torpedo)\b",
    re.IGNORECASE,
)


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def _git(root, *args):
    env = {
        **os.environ,
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", *args],
        cwd=root,
        env=env,
        check=True,
        capture_output=True,
        timeout=15,
    ).stdout


def _tree(root, revision):
    entries = {}
    for item in _git(root, "ls-tree", "-r", "-l", "-z", revision).split(b"\0"):
        if not item:
            continue
        data, path = item.split(b"\t", 1)
        mode, typ, sha, size = data.decode("ascii").split()
        path = path.decode("utf-8", errors="strict")
        if path in entries:
            raise ValueError("duplicate tracked path")
        entries[path] = (mode, typ, sha, int(size) if size != "-" else 0)
    return entries


def _blob(root, entry, maximum):
    mode, typ, sha, size = entry
    if mode not in {"100644", "100755"} or typ != "blob" or size > maximum:
        raise ValueError("unsupported or oversized tracked blob")
    payload = _git(root, "cat-file", "blob", sha)
    if (
        len(payload) != size
        or hashlib.sha1(
            b"blob " + str(size).encode() + b"\0" + payload, usedforsecurity=False
        ).hexdigest()
        != sha
    ):
        raise ValueError("tracked blob digest mismatch")
    return payload


def _json_blob(root, tree, path):
    return json.loads(
        _blob(root, tree[path], 16 * MAX_DOC_BYTES), object_pairs_hook=_object_pairs
    )


def _validate_divisions(catalog, fleet):
    rows = catalog["divisions"]
    if len(rows) != 120 or catalog["canonical_division_count"] != 120:
        raise ValueError("canonical 120 division catalog required")
    expected = {
        **{
            f"masterbot-{row['masterbot_id']:03d}": (
                row["masterbot_name"],
                row["model_id"],
                "masterbot",
            )
            for row in fleet["masterbot_models"]
        },
        **{
            f"domain-{row['domain_id']}": (
                row["domain_name"],
                row["model_id"],
                "domain",
            )
            for row in fleet["domain_models"]
        },
    }
    if (
        len(fleet["masterbot_models"]) != 65
        or len(fleet["domain_models"]) != 55
        or len(expected) != 120
    ):
        raise ValueError("65 + 55 independent identity registry required")
    actual = {}
    for row in rows:
        key = row["division_id"]
        if key in actual:
            raise ValueError("duplicate canonical division")
        actual[key] = (row["division_name"], row["model_id"], row["division_type"])
    if expected != actual or len({value[1] for value in actual.values()}) != 120:
        raise ValueError("catalog identity or model crosswalk mismatch")
    return sorted(rows, key=lambda row: row["division_id"])


def _references(seed, groups, catalog_blob):
    if (
        seed.get("schema") != "dreamco.division_documentary_reference_seed.v1"
        or seed.get("source_repo") != "DreamCo-Technologies/Dreamcobots"
        or seed.get("catalog_blob") != catalog_blob
        or not SHA.fullmatch(seed.get("source_commit", ""))
    ):
        raise ValueError("documentary seed must match exact canonical catalog")
    refs = {}
    for item in seed["research"]:
        if set(item) - {
            "id",
            "name",
            "source",
            "feature",
            "test_contract",
            "observed_at",
            "evidence_kind",
            "competitor_execution",
            "buddy_parity",
            "training_use",
            "rights_and_safety",
            "local_constraints",
        }:
            raise ValueError("unknown documentary reference fields")
        ident = item["id"]
        parsed = urlsplit(item["source"])
        if (
            not ID.fullmatch(ident)
            or ident in refs
            or parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or (
                parsed.query
                and (parsed.hostname, parsed.path, parsed.query)
                not in {
                    ("www.phoronix-test-suite.com", "/index.php", "k=features"),
                    (
                        "help.asana.com",
                        "/s/article/all-asana-features",
                        "language=en_US",
                    ),
                }
            )
            or (
                parsed.fragment
                and (parsed.hostname, parsed.path, parsed.fragment)
                != (
                    "spdx.dev",
                    "/wp-content/uploads/sites/31/2024/12/SPDX-3.0.1-1.pdf",
                    "page=1",
                )
            )
        ):
            raise ValueError("duplicate or invalid documentary reference")
        if any(
            item.get(key) != value
            for key, value in {
                "evidence_kind": "official_public_documentation",
                "competitor_execution": "NOT_RUN",
                "buddy_parity": "UNVERIFIED",
                "training_use": "NOT_AUTHORIZED",
            }.items()
        ):
            raise ValueError("documentary seed may not claim execution/parity/training")
        if not all(
            isinstance(item.get(key), str) and 0 < len(item[key]) <= 1000
            for key in ("name", "feature", "test_contract", "observed_at")
        ):
            raise ValueError(
                "bounded documentary feature and original acceptance contract required"
            )
        refs[ident] = item
    assignments = seed["groups"]
    if not isinstance(assignments, dict) or not set(assignments) <= set(groups):
        raise ValueError("unknown canonical research group")
    used = set()
    for group, ids in assignments.items():
        if (
            not isinstance(ids, list)
            or len(ids) > 10
            or len(set(ids)) != len(ids)
            or not set(ids) <= set(refs)
        ):
            raise ValueError("invalid documentary reference assignments")
        if "military" in group and ids:
            raise ValueError(
                "military references require separate administrative-only review"
            )
        used.update(ids)
    if used != set(refs):
        raise ValueError("unassigned documentary reference")
    return refs, assignments


def _queue_divisions(divisions, refs, assignments):
    rows = []
    for division in divisions:
        ident = division["division_id"]
        group = division["division_name"].casefold()
        selected = assignments.get(group, [])
        for slot in range(1, 11):
            reference = selected[slot - 1] if slot <= len(selected) else None
            military = "military" in group
            row = {
                "kind": "division_reference",
                "work_id": _digest(["division", ident, slot, reference]),
                "division_id": ident,
                "research_group": group,
                "slot": slot,
                "status": (
                    "DOCUMENTED_REQUIRES_ORIGINAL_TEST"
                    if reference
                    else (
                        "BLOCKED_ADMINISTRATIVE_ONLY_REVIEW"
                        if military
                        else "UNKNOWN_REFERENCE"
                    )
                ),
                "scope": (
                    "administration_and_logistics_only"
                    if military
                    else "documentary_feature_research_only"
                ),
                "reference": refs.get(reference),
                "competitor_execution": "NOT_RUN",
                "buddy_parity": "UNVERIFIED",
                "training_use": "NOT_AUTHORIZED",
            }
            rows.append(row)
    return rows


def _index_unique(rows):
    result = {}
    for row in rows:
        path = row["path"]
        if path in result:
            raise ValueError("duplicate Markdown audit record")
        result[path] = row
    return result


def _queue_markdown(root, tree, audit, gap, policy, divisions):
    audit_index = _index_unique(audit["items"])
    gap_index = _index_unique(gap["documents"])
    paths = sorted(p for p in tree if p.lower().endswith((".md", ".mdx")))
    if len(paths) > MAX_DOCUMENTS:
        raise ValueError("Markdown document budget exceeded")
    allowed = {}
    for division in divisions:
        allowed.setdefault(division["division_name"].casefold(), []).append(
            division["division_id"]
        )
    pattern = re.compile(
        r"\b(?:"
        + "|".join(re.escape(v) for v in sorted(allowed, key=len, reverse=True))
        + r")\b",
        re.IGNORECASE,
    )
    actionable = re.compile(
        r"\b(?:"
        + "|".join(re.escape(v) for v in policy["actionable_language"])
        + r")\b",
        re.IGNORECASE,
    )
    count_claim = re.compile(
        r"\b\d[\d,]*(?:\+)?\s+(?:"
        + "|".join(re.escape(v) for v in policy["inventory_count_units"])
        + r")\b",
        re.IGNORECASE,
    )
    excluded = {
        part.casefold() for part in policy["excluded_path_segments"]
    } | WITHHELD_SEGMENTS
    military_ids = {
        row["division_id"]
        for row in divisions
        if "military" in row["division_name"].casefold()
    }
    excluded_paths = set(policy.get("excluded_paths", []))
    rows, consumed, claims = [], 0, 0
    for path in paths:
        entry = tree[path]
        doc_id = _digest(["markdown", path, entry[2]])
        audit_row = audit_index.get(path)
        doc = {
            "kind": "markdown_document",
            "work_id": doc_id,
            "audit_state": (
                "MISSING"
                if audit_row is None
                else (
                    "STALE"
                    if audit_row.get("blob_sha") != entry[2]
                    else "EXACT_BLOB_RECORDED"
                )
            ),
            "gap_state": "MISSING" if path not in gap_index else "UNVERIFIED",
            "candidate_count": 0,
        }
        if (
            excluded.intersection(part.casefold() for part in PurePosixPath(path).parts)
            or path in excluded_paths
        ):
            doc["status"] = "BLOCKED_WITHHELD_OR_GENERATED"
        elif entry[0] not in {"100644", "100755"} or entry[1] != "blob":
            doc["status"] = "BLOCKED_UNSUPPORTED_TRACKED_TYPE"
        elif entry[3] > MAX_DOC_BYTES or consumed + entry[3] > MAX_TOTAL_BYTES:
            doc["status"] = "BLOCKED_BYTE_BUDGET"
        else:
            try:
                raw = _blob(root, entry, MAX_DOC_BYTES)
                consumed += len(raw)
                content = raw.decode("utf-8", errors="strict")
            except (UnicodeError, ValueError, subprocess.SubprocessError):
                doc["status"] = "BLOCKED_UNREADABLE"
            else:
                gap_row = gap_index.get(path)
                if gap_row:
                    same = hashlib.sha256(raw).hexdigest() == gap_row.get("sha256")
                    allowed_gap = set(policy["status_policy"])
                    doc["gap_state"] = (
                        gap_row["gap_status"]
                        if same and gap_row.get("gap_status") in allowed_gap
                        else "STALE_OR_UNKNOWN"
                    )
                # Private local queue has path/blob/line but never source text.
                doc["source_path"], doc["blob_sha"] = path, entry[2]
                doc["status"] = "SEMANTIC_REVIEW_REQUIRED"
                reqs = []
                doc["nonblank_lines_not_classified"] = 0
                for number, line in enumerate(content.splitlines(), 1):
                    if not (
                        actionable.search(line)
                        or count_claim.search(line)
                        or re.match(r"\s*[-*+]\s+\[[ xX]\]", line)
                    ):
                        if line.strip():
                            doc["nonblank_lines_not_classified"] += 1
                        continue
                    digest = hashlib.sha256(line.encode()).hexdigest()
                    matches = sorted(
                        {
                            key
                            for hit in pattern.findall(line)
                            for key in allowed[hit.casefold()]
                        }
                    )
                    safety = bool(SAFETY.search(line)) or bool(
                        military_ids.intersection(matches)
                    )
                    if claims >= MAX_CLAIMS:
                        doc["status"] = "BLOCKED_CLAIM_BUDGET"
                        break
                    claims += 1
                    reqs.append(
                        {
                            "kind": "markdown_requirement_candidate",
                            "work_id": _digest([doc_id, number, digest]),
                            "document_id": doc_id,
                            "line": number,
                            "line_sha256": digest,
                            "candidate_division_ids": [] if safety else matches,
                            "status": (
                                "BLOCKED_SAFETY_SCOPE_REVIEW"
                                if safety
                                else (
                                    "CANDIDATE_OWNER_REVIEW"
                                    if matches
                                    else "UNKNOWN_OWNER"
                                )
                            ),
                            "parity": "UNVERIFIED",
                        }
                    )
                doc["candidate_count"] = len(reqs)
                rows.append(doc)
                rows.extend(reqs)
                continue
        rows.append(doc)
    return rows


def build(root: Path, revision: str):
    if (
        not SHA.fullmatch(revision)
        or _git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
        != revision
    ):
        raise ValueError("exact commit SHA required")
    tree = _tree(root, revision)
    catalog = _json_blob(root, tree, CATALOG)
    fleet = _json_blob(root, tree, FLEET)
    divisions = _validate_divisions(catalog, fleet)
    groups = {row["division_name"].casefold() for row in divisions}
    refs, assignments = _references(
        _json_blob(root, tree, SEED), groups, tree[CATALOG][2]
    )
    rows = _queue_divisions(divisions, refs, assignments)
    rows.extend(
        _queue_markdown(
            root,
            tree,
            _json_blob(root, tree, AUDIT),
            _json_blob(root, tree, GAP),
            _json_blob(root, tree, POLICY),
            divisions,
        )
    )
    counts = {}
    for kind in (
        "division_reference",
        "markdown_document",
        "markdown_requirement_candidate",
    ):
        counts[kind] = dict(
            sorted(
                Counter(row["status"] for row in rows if row["kind"] == kind).items()
            )
        )
    documented = counts["division_reference"].get(
        "DOCUMENTED_REQUIRES_ORIGINAL_TEST", 0
    )
    summary = {
        "schema": "dreamco.division_competitor_queue_summary.v1",
        "commit": revision,
        "divisions": len(divisions),
        "distinct_research_groups": len(groups),
        "required_reference_slots": 1200,
        "documented_reference_pairs": documented,
        "distinct_documented_references": len(refs),
        "actual_competitor_runs": 0,
        "parity_verified_pairs": 0,
        "markdown_documents": sum(counts["markdown_document"].values()),
        "markdown_requirement_candidates": sum(
            counts["markdown_requirement_candidate"].values()
        ),
        "counts": counts,
        "markdown_audit_coverage": dict(
            sorted(
                Counter(
                    row["audit_state"]
                    for row in rows
                    if row["kind"] == "markdown_document"
                ).items()
            )
        ),
        "markdown_gap_coverage": dict(
            sorted(
                Counter(
                    row["gap_state"]
                    for row in rows
                    if row["kind"] == "markdown_document"
                ).items()
            )
        ),
        "nonblank_lines_not_classified": sum(
            row.get("nonblank_lines_not_classified", 0)
            for row in rows
            if row["kind"] == "markdown_document"
        ),
        "semantic_requirement_review_complete": False,
        "baseline_execution_registry_count": len(
            _json_blob(root, tree, BASELINES)["competitors"]
        ),
        "training_authorized": False,
        "production_ready": False,
    }
    return rows, summary


def page(rows, summary, *, limit=100, cursor=None):
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE:
        raise ValueError("page size exceeds bound")
    fingerprint = _digest([summary, rows])
    start = 0
    if cursor is not None:
        if not re.fullmatch(r"[a-f0-9]{64}:[0-9]{1,7}", cursor):
            raise ValueError("invalid queue cursor")
        digest, offset = cursor.split(":")
        start = int(offset)
        if digest != fingerprint or start >= len(rows):
            raise ValueError("stale or out-of-range queue cursor")
    end = min(len(rows), start + limit)
    return {
        "schema": "dreamco.division_competitor_evidence_queue.v1",
        "queue_sha256": fingerprint,
        "summary": summary,
        "rows": rows[start:end],
        "next_cursor": f"{fingerprint}:{end}" if end < len(rows) else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--cursor")
    parser.add_argument("--public-summary", action="store_true")
    args = parser.parse_args()
    rows, summary = build(ROOT, args.revision)
    print(
        json.dumps(
            (
                summary
                if args.public_summary
                else page(rows, summary, limit=args.limit, cursor=args.cursor)
            ),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
