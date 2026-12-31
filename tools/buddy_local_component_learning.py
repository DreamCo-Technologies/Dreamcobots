"""Local-only, opt-in component test observations. Never upload or train on these."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

SCHEMA = "dreamco.local_component_lessons.v1"
INPUT = "dreamco.local_component_observation.v1"
CATEGORIES = {
    "tool",
    "workflow",
    "skill",
    "bot",
    "test",
    "dependency",
    "doc",
    "build",
    "other",
}
OUTCOMES = {"PASS", "FAIL", "BLOCKED", "UNAVAILABLE", "UNTESTED"}
ERROR_CLASSES = {
    "none",
    "syntax",
    "schema",
    "assertion",
    "dependency",
    "timeout",
    "policy",
    "execution",
    "unknown",
}
DIGEST = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
MAX_ROWS = 1000
MAX_BYTES = 2 * 1024 * 1024
FIELDS = {
    "schema",
    "owner_scope",
    "repository_hash",
    "revision",
    "component_hash",
    "category",
    "outcome",
    "error_class",
    "evidence_hash",
    "error_fingerprint",
}
ROW_FIELDS = FIELDS | {
    "receipt_id",
    "lesson_candidate",
    "independently_verified",
    "training_eligible",
}


def _hex(value, pattern=DIGEST):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _observation(value, scope, repo):
    if not isinstance(value, dict) or set(value) != FIELDS or value["schema"] != INPUT:
        raise ValueError("Unexpected observation fields")
    if (
        not _hex(scope)
        or not _hex(repo)
        or value["owner_scope"] != scope
        or value["repository_hash"] != repo
    ):
        raise ValueError("Observation outside local owner/repository scope")
    if not _hex(value["revision"], REVISION) or not all(
        _hex(value[key]) for key in ("component_hash", "evidence_hash")
    ):
        raise ValueError("Invalid revision or evidence identity")
    if (
        value["category"] not in CATEGORIES
        or value["outcome"] not in OUTCOMES
        or value["error_class"] not in ERROR_CLASSES
    ):
        raise ValueError("Unknown component observation class")
    if value["outcome"] == "FAIL":
        if value["error_class"] == "none" or not _hex(value["error_fingerprint"]):
            raise ValueError("Failure requires normalized error fingerprint")
    elif value["error_class"] != "none" or value["error_fingerprint"] is not None:
        raise ValueError("Unexpected non-failure error evidence")
    return dict(value)


def _id(value):
    # Evidence is excluded from identity so conflicting observations for the same
    # exact component/revision cannot silently replace an existing outcome.
    keys = ("owner_scope", "repository_hash", "revision", "component_hash", "category")
    return hashlib.sha256("|".join(value[k] for k in keys).encode()).hexdigest()


def empty(scope, repo):
    if not _hex(scope) or not _hex(repo):
        raise ValueError("Expected local scope and repository digests")
    return {
        "schema": SCHEMA,
        "owner_scope": scope,
        "repository_hash": repo,
        "receipts": [],
    }


def validate(ledger, scope, repo):
    if not isinstance(ledger, dict) or set(ledger) != {
        "schema",
        "owner_scope",
        "repository_hash",
        "receipts",
    }:
        raise ValueError("Invalid local ledger")
    if (
        ledger["schema"] != SCHEMA
        or ledger["owner_scope"] != scope
        or ledger["repository_hash"] != repo
    ):
        raise ValueError("Ledger scope mismatch")
    rows = ledger["receipts"]
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("Ledger capacity exceeded")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != ROW_FIELDS:
            raise ValueError("Unexpected local receipt fields")
        obs = _observation({k: row[k] for k in FIELDS}, scope, repo)
        key = _id(obs)
        if (
            row["receipt_id"] != key
            or key in seen
            or row["lesson_candidate"] is not (obs["outcome"] == "FAIL")
            or row["independently_verified"] is not False
            or row["training_eligible"] is not False
        ):
            raise ValueError("Invalid or duplicate local receipt")
        seen.add(key)
    return ledger


def reconcile(
    ledger, observation, *, scope, repo, authorized=False, rights_confirmed=False
):
    if authorized is not True or rights_confirmed is not True:
        raise ValueError(
            "Explicit local owner authorization and data-rights confirmation required"
        )
    validate(ledger, scope, repo)
    obs = _observation(observation, scope, repo)
    key = _id(obs)
    row = {
        **obs,
        "receipt_id": key,
        "lesson_candidate": obs["outcome"] == "FAIL",
        "independently_verified": False,
        "training_eligible": False,
    }
    rows = {r["receipt_id"]: r for r in ledger["receipts"]}
    if key in rows and rows[key] != row:
        raise ValueError("Conflicting evidence for exact local component")
    rows[key] = row
    return validate(
        {**ledger, "receipts": sorted(rows.values(), key=lambda r: r["receipt_id"])},
        scope,
        repo,
    )


LAB_SCHEMA = "dreamco.offline_component_lab.v1"
LAB_CATEGORIES = {
    "workflow": "workflow",
    "skill": "skill",
    "bot": "bot",
    "tests": "test",
    "dependency_manifest": "dependency",
    "documentation": "doc",
    "native_source": "build",
    "toolchain_configuration": "build",
    "tool_or_script": "tool",
    "source": "other",
    "configuration": "other",
    "other_review_required": "other",
}
LAB_CHECKS = {
    "python_ast": "syntax",
    "json_parse": "syntax",
    "toml_parse": "syntax",
    "markdown_utf8": "schema",
    "yaml_syntax": "syntax",
}


def import_component_lab(
    ledger,
    value,
    *,
    digest,
    expected_revision,
    scope,
    repo,
    authorized=False,
    rights_confirmed=False,
):
    """Import only advisory static failures from an explicitly selected lab report.

    The digest detects mismatches, not authenticity or actual execution.
    Entries lacking a parser/check result never become candidate lessons.
    Raw paths and unsalted input hashes are not stored.
    """
    if authorized is not True or rights_confirmed is not True:
        raise ValueError("Explicit local authorization and data rights required")
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "revision",
        "rows",
        "counts",
        "production_ready",
        "training_verified",
    }:
        raise ValueError("Unexpected component lab shape")
    raw = (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode()
    if (
        value["schema"] != LAB_SCHEMA
        or not _hex(expected_revision, REVISION)
        or value["revision"] != expected_revision
        or not _hex(digest)
        or hashlib.sha256(raw).hexdigest() != digest
        or value["production_ready"] is not False
        or value["training_verified"] is not False
        or len(raw) > MAX_BYTES
    ):
        raise ValueError("Lab digest, revision or claims rejected")
    rows = value["rows"]
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("Lab row capacity exceeded")
    current = validate(ledger, scope, repo)
    observed = {}
    seen_paths = set()
    pending = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "path",
            "path_sha256",
            "categories",
            "static_status",
            "static_check",
            "execution_status",
            "sha256",
        }:
            raise ValueError("Unexpected lab row fields")
        path_hash, status, check, categories = (
            row["path_sha256"],
            row["static_status"],
            row["static_check"],
            row["categories"],
        )
        if (
            not _hex(path_hash)
            or path_hash in seen_paths
            or status not in OUTCOMES
            or row["execution_status"] != "UNTESTED"
            or not isinstance(categories, list)
            or not categories
            or any(
                not isinstance(c, str) or c not in LAB_CATEGORIES for c in categories
            )
            or (row["path"] is not None and not isinstance(row["path"], str))
            or (row["sha256"] is not None and not _hex(row["sha256"]))
        ):
            raise ValueError("Invalid or duplicate lab row")
        seen_paths.add(path_hash)
        observed[status] = observed.get(status, 0) + 1
        if status != "FAIL":
            continue
        if check not in LAB_CHECKS or not _hex(row["sha256"]):
            # A static FAIL without known concrete probe/input cannot be a lesson.
            continue

        def scoped(*parts):
            return hashlib.sha256("|".join((scope, repo, *parts)).encode()).hexdigest()

        category = next(
            (
                LAB_CATEGORIES[c]
                for c in ("skill", "bot", "workflow")
                if c in categories
            ),
            LAB_CATEGORIES[categories[0]],
        )
        pending.append(
            {
                "schema": INPUT,
                "owner_scope": scope,
                "repository_hash": repo,
                "revision": expected_revision,
                "component_hash": scoped(path_hash),
                "category": category,
                "outcome": "FAIL",
                "error_class": LAB_CHECKS[check],
                "evidence_hash": scoped(digest, path_hash, row["sha256"]),
                "error_fingerprint": scoped(path_hash, check, row["sha256"]),
            }
        )
    counts = value["counts"]
    if (
        not isinstance(counts, dict)
        or any(
            k not in OUTCOMES or type(v) is not int or v < 0 for k, v in counts.items()
        )
        or {k: v for k, v in counts.items() if v} != observed
    ):
        raise ValueError("Lab count mismatch")
    for observation in pending:
        current = reconcile(
            current,
            observation,
            scope=scope,
            repo=repo,
            authorized=True,
            rights_confirmed=True,
        )
    return current


COMMUNITY_CATEGORIES = {
    "workflow": "workflow",
    "skill": "skill",
    "bot": "bot",
    "test": "test",
    "dependency-build": "dependency",
    "tool": "tool",
    "source": "other",
    "documentation": "doc",
    "other": "other",
}


def import_community_lab(
    ledger,
    value,
    *,
    digest,
    expected_revision,
    scope,
    repo,
    authorized=False,
    rights_confirmed=False,
):
    """Accept complete local static reports as unverified candidates only."""
    if authorized is not True or rights_confirmed is not True:
        raise ValueError("Explicit local authorization and data rights required")
    if not isinstance(value, dict) or set(value) != {
        "schema_version",
        "kind",
        "commit",
        "tree",
        "worktree_status",
        "complete",
        "items",
        "production_ready",
        "execution_performed",
        "training_eligible",
        "receipt_sha256",
    }:
        raise ValueError("Expected complete community static report")
    payload = {k: v for k, v in value.items() if k != "receipt_sha256"}
    raw = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode()
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or value["kind"] != "community-repository-static-audit"
        or not _hex(expected_revision, REVISION)
        or value["commit"] != expected_revision
        or not _hex(value["tree"], REVISION)
        or value["worktree_status"] not in ("dirty", "unknown", "clean")
        or value["complete"] is not True
        or not _hex(digest)
        or digest != value["receipt_sha256"]
        or hashlib.sha256(raw).hexdigest() != digest
        or len(raw) > MAX_BYTES
        or any(
            value[k] is not False
            for k in ("production_ready", "execution_performed", "training_eligible")
        )
    ):
        raise ValueError("Community receipt identity or claims rejected")
    items = value["items"]
    if not isinstance(items, list) or len(items) > MAX_ROWS:
        raise ValueError("Community report exceeds row capacity")
    current = validate(ledger, scope, repo)
    seen = set()
    for item in items:
        if not isinstance(item, dict) or set(item) != {
            "path",
            "kind",
            "status",
            "check",
            "remediation",
        }:
            raise ValueError("Unexpected community row fields")
        path, kind, status, check = (
            item["path"],
            item["kind"],
            item["status"],
            item["check"],
        )
        if (
            not isinstance(path, str)
            or not path
            or len(path) > 4096
            or path in seen
            or kind not in COMMUNITY_CATEGORIES
            or status not in OUTCOMES
            or check
            not in (
                "static-parse",
                "yaml-static",
                "discovery-only",
                "entry-type",
                "resource-limit",
            )
            or not isinstance(item["remediation"], str)
        ):
            raise ValueError("Invalid or duplicate community row")
        seen.add(path)
        if status != "FAIL" or check not in ("static-parse", "yaml-static"):
            continue

        def scoped(*parts):
            return hashlib.sha256("|".join((scope, repo, *parts)).encode()).hexdigest()

        observation = {
            "schema": INPUT,
            "owner_scope": scope,
            "repository_hash": repo,
            "revision": expected_revision,
            "component_hash": scoped(path),
            "category": COMMUNITY_CATEGORIES[kind],
            "outcome": "FAIL",
            "error_class": "syntax",
            "evidence_hash": scoped(digest, path),
            "error_fingerprint": scoped(path, check),
        }
        current = reconcile(
            current,
            observation,
            scope=scope,
            repo=repo,
            authorized=True,
            rights_confirmed=True,
        )
    return current


def _strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def read_json(path):
    # The chosen owner-controlled file is read-only; a symlink or special file
    # cannot be used to import arbitrary content or block on a FIFO.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Expected a regular local file")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Local file exceeds byte bound")
    return json.loads(raw, object_pairs_hook=_strict_pairs)


def load(path, scope, repo):
    if not path.exists() and not path.is_symlink():
        return empty(scope, repo)
    return validate(read_json(path), scope, repo)


def save(path, ledger, scope, repo):
    validate(ledger, scope, repo)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Unsafe output checkpoint")
    raw = (json.dumps(ledger, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > MAX_BYTES:
        raise ValueError("Checkpoint exceeds byte bound")
    fd, name = tempfile.mkstemp(prefix=".local-learning-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--observation", type=Path)
    source.add_argument("--component-lab", type=Path)
    source.add_argument("--community-lab", type=Path)
    parser.add_argument("--component-lab-digest")
    parser.add_argument("--expected-revision")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--owner-scope", required=True)
    parser.add_argument("--repository-hash", required=True)
    parser.add_argument("--authorize-local-learning", action="store_true")
    parser.add_argument("--confirm-data-rights", action="store_true")
    args = parser.parse_args()
    if not args.authorize_local_learning or not args.confirm_data_rights:
        parser.error("Explicit local authorization and rights confirmation required")
    try:
        ledger = load(args.ledger, args.owner_scope, args.repository_hash)
        if args.component_lab or args.community_lab:
            reader = (
                import_component_lab if args.component_lab else import_community_lab
            )
            ledger = reader(
                ledger,
                read_json(args.component_lab or args.community_lab),
                digest=args.component_lab_digest,
                expected_revision=args.expected_revision,
                scope=args.owner_scope,
                repo=args.repository_hash,
                authorized=True,
                rights_confirmed=True,
            )
        else:
            ledger = reconcile(
                ledger,
                read_json(args.observation),
                scope=args.owner_scope,
                repo=args.repository_hash,
                authorized=True,
                rights_confirmed=True,
            )
        save(args.ledger, ledger, args.owner_scope, args.repository_hash)
    except (ValueError, OSError, TypeError, KeyError):
        parser.error("Local observation or checkpoint rejected")
    print(
        json.dumps({"receipts": len(ledger["receipts"]), "training_performed": False})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
