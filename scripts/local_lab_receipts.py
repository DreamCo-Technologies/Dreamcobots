"""Validate and search offline lab metadata locally; never upload, execute or promote it."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter

from scripts.coding_agent_coordination import unique_keys

STATUSES = ("PASS", "FAIL", "BLOCKED", "UNAVAILABLE", "UNTESTED")
MAX_BYTES = 16_000_000
MAX_ITEMS = 20_000
HEX = re.compile(r"[0-9a-f]{64}")
SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
KIND = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


def digest(document):
    return hashlib.sha256(
        (
            json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
        ).encode()
    ).hexdigest()


def require(condition):
    if not condition:
        raise ValueError("invalid or inconsistent local lab receipt")


def read_receipt(path):
    with path.open("rb") as source:
        raw = source.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES)
    return json.loads(raw, object_pairs_hook=unique_keys)


def path_id(path):
    require(
        isinstance(path, str)
        and 0 < len(path) <= 1024
        and all(part not in ("", ".", "..") for part in path.split("/"))
        and not any(c in path for c in ("\\", ":", "\0", "\n", "\r"))
    )
    return hashlib.sha256(path.encode("utf-8", "surrogateescape")).hexdigest()


def inspect(document, revision, expected_digest, authorized, kind=None, status=None):
    """Explicit operator-pinned receipt; a local hash is not a trusted attestation."""
    require(
        authorized is True and isinstance(revision, str) and SHA.fullmatch(revision)
    )
    require(isinstance(expected_digest, str) and HEX.fullmatch(expected_digest))
    require(isinstance(document, dict) and digest(document) == expected_digest)
    require(kind is None or isinstance(kind, str) and KIND.fullmatch(kind))
    require(status is None or status in STATUSES)
    if "component_lab" in document:
        lab = document["component_lab"]
        require(isinstance(lab, dict))
        require(lab.get("schema") == "dreamco.offline_component_lab.v1")
        require(document.get("component_lab_sha256") == digest(lab))
        require(lab.get("revision") == revision)
        require(
            lab.get("production_ready") is False
            and lab.get("training_verified") is False
        )
        items = lab["rows"]
        expected_counts = lab["counts"]
        complete = False
        community = False
    else:
        require(document.get("schema_version") == 1)
        declared = document.get("receipt_sha256")
        unsigned = {k: v for k, v in document.items() if k != "receipt_sha256"}
        actual = hashlib.sha256(
            json.dumps(
                unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()
        ).hexdigest()
        require(declared == actual)
        require(document.get("kind") == "community-repository-static-audit")
        require(
            document.get("commit") == revision
            and SHA.fullmatch(document.get("tree", ""))
        )
        require(document.get("worktree_status") in {"clean", "dirty", "unknown"})
        require(type(document.get("complete")) is bool)
        require(
            all(
                document.get(flag) is False
                for flag in (
                    "production_ready",
                    "execution_performed",
                    "training_eligible",
                )
            )
        )
        items = document["items"]
        complete = document["complete"] and document["worktree_status"] == "clean"
        community = True
    require(isinstance(items, list) and len(items) <= MAX_ITEMS)
    rows = []
    seen = set()
    counts = Counter()
    for item in items:
        require(isinstance(item, dict))
        if community:
            identity = path_id(item["path"])
            categories = [item["kind"]]
            result = item["status"]
        else:
            identity = item["path_sha256"]
            require(isinstance(identity, str) and HEX.fullmatch(identity))
            if item["path"] is not None:
                require(path_id(item["path"]) == identity)
            categories = item["categories"]
            result = item["static_status"]
            require(item["execution_status"] == "UNTESTED")
            sha = item["sha256"]
            require(sha is None or isinstance(sha, str) and HEX.fullmatch(sha))
        require(isinstance(categories, list) and 0 < len(categories) <= 16)
        require(all(isinstance(c, str) and KIND.fullmatch(c) for c in categories))
        require(len(set(categories)) == len(categories))
        require(result in STATUSES and identity not in seen)
        seen.add(identity)
        counts[result] += 1
        if (kind is None or kind in categories) and (
            status is None or status == result
        ):
            rows.append(
                {
                    "component_id": identity,
                    "categories": sorted(categories),
                    "static_status": result,
                    "execution_status": "UNTESTED",
                    "next_step": (
                        "review_static_failure_locally"
                        if result == "FAIL"
                        else "review_missing_execution_evidence"
                    ),
                }
            )
    if not community:
        require(isinstance(expected_counts, dict))
        require(set(expected_counts) <= set(STATUSES))
        require(all(type(v) is int and v >= 0 for v in expected_counts.values()))
        require(all(counts[s] == expected_counts.get(s, 0) for s in STATUSES))
    return {
        "schema": "dreamco.local_lab_search.v1",
        "revision": revision,
        "coverage_complete": False,
        "producer_declared_scope_complete": complete,
        "authority": "local_operator_pinned_metadata_not_independently_verified",
        "rights_verified": False,
        "production_ready": False,
        "training_verified": False,
        "execution_authorized": False,
        "merge_authorized": False,
        "counts": {s: counts[s] for s in STATUSES},
        "matching_count": len(rows),
        "rows": sorted(rows, key=lambda row: row["component_id"]),
    }
