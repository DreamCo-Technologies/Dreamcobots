"""Fail-closed owner-reviewed Gitleaks occurrence gate; no secret values in evidence.

Only exact, individually signed NON_SECRET provenance reviews are eligible.
The pinned scanner always runs on both current tree and full history. Reviews
never change scanner rules, finding counts, or scanner exit status.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

from buddy.certification.signed_evidence import canonical_bytes
from tools.triage_gitleaks_findings import build_triage

VERSION = "v8.24.2"
POLICY = "dreamco.gitleaks.v8.24.2.marker-only.strict.v1"
CONFIG_SHA256 = "9a019c7809909a9a7eac1434e4c267865896662a1a1c4748fa57a544393f9bde"
CONFIG_BLOB = "c00347c7e28e4df0b4989f40054c91afa6d28979"
REVIEW_SCHEMA = "dreamco.gitleaks.individual_review.v1"
MANIFEST_SCHEMA = "dreamco.gitleaks.review_manifest.v1"
REPORT_SCHEMA = "dreamco.gitleaks.review_gate.v1"
REPOSITORY = "DreamCo-Technologies/Dreamcobots"
MODES = ("current_tree", "history")
SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA64 = re.compile(r"^[0-9a-f]{64}$")
KEY_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
SAFE_PATH = re.compile(r"^[A-Za-z0-9_./ -]{1,512}$")
JSON_PAIR = re.compile(rb'("(?:\\.|[^"\\])*")\s*:\s*("(?:\\.|[^"\\])*")')
OUTCOMES = {
    "blocked",
    "reference_only",
    "approved_for_private_use",
    "approved_for_sale",
}
MANIFEST = "study_packs/career_pathways/evidence/GENERATED_MANIFEST.json"
GATE_SUMMARY = "study_packs/career_pathways/evidence/gate_summary.txt"
REGISTRY = "registry/google_bootcamp_track.json"
RECOVERY = "config/engineering-recovery-findings.json"
CAPABILITY_SOURCE = "server/seed-codelabs.ts"
CAPABILITY_MIRRORS = {
    "website/data/bot-fleet/DreamCodeLab.json",
    "website/data/dreamco-search-index.js",
    "website/data/run-prospectus-bots.json",
}
MASK = "REDACTED"
MAX_BLOB_BYTES = 16 * 1024 * 1024
MAX_REPORT_BYTES = 64 * 1024 * 1024
CURRENT_SCAN_TIMEOUT = 600
HISTORY_SCAN_TIMEOUT = 5400


class ReviewError(ValueError):
    """Error codes are fixed strings; never interpolate untrusted data."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ReviewError(code)


def unique_json(data: str | bytes) -> Any:
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result

    try:
        return json.loads(data, object_pairs_hook=pairs)
    except (TypeError, UnicodeError, ValueError):
        raise ReviewError("malformed_or_duplicate_json") from None


def digest(value: Any) -> str:
    # Only canonical NON-SECRET metadata enters this function.
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def exact_keys(value: Any, keys: set[str], code: str) -> None:
    require(isinstance(value, dict) and set(value) == keys, code)


def safe_path(value: Any) -> str:
    require(isinstance(value, str) and bool(SAFE_PATH.fullmatch(value)), "unsafe_path")
    path = PurePosixPath(value)
    require(
        not path.is_absolute()
        and str(path) == value
        and all(part not in {".git", "..", "."} for part in path.parts),
        "unsafe_path",
    )
    return value


def sha40(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA40.fullmatch(value))


class GitTree:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.head = self.git("rev-parse", "HEAD").decode("ascii").strip()
        require(sha40(self.head), "invalid_head")

    def git(self, *args: str) -> bytes:
        try:
            process = subprocess.run(
                ["git", "-C", str(self.root), "--literal-pathspecs", *args],
                capture_output=True,
                timeout=30,
                check=False,
                env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ReviewError("git_unavailable") from None
        require(process.returncode == 0, "git_object_missing_or_unverified")
        require(len(process.stdout) <= MAX_BLOB_BYTES, "git_object_too_large")
        return process.stdout

    def ancestor(self, commit: str) -> bool:
        if not sha40(commit):
            return False
        try:
            self.git("merge-base", "--is-ancestor", commit, self.head)
            return True
        except ReviewError:
            return False

    def blob(self, commit: str, path: str) -> str:
        require(sha40(commit), "invalid_source_commit")
        path = safe_path(path)
        require(
            self.git("cat-file", "-t", commit).strip() == b"commit",
            "source_revision_not_commit",
        )
        raw = self.git("ls-tree", "-z", commit, "--", path)
        # One exact regular Git blob; reject symlinks, trees and pathspec tricks.
        m = re.fullmatch(rb"(?:100644|100755) blob ([a-f0-9]{40})\t([^\x00]+)\x00", raw)
        require(
            m is not None and m.group(2) == path.encode("utf-8"),
            "not_exact_regular_blob",
        )
        return m.group(1).decode("ascii")

    def current_blob(self, path: str) -> str:
        blob = self.blob(self.head, path)
        file_path = self.root / path
        require(
            file_path.is_file()
            and not file_path.is_symlink()
            and file_path.resolve().is_relative_to(self.root),
            "unsafe_working_tree_path",
        )
        # Hash a whole tracked Git blob, not a secret or matched credential.
        actual = (
            self.git("hash-object", "--no-filters", "--", path).decode("ascii").strip()
        )
        require(actual == blob, "dirty_or_untracked_finding_file")
        return blob

    def read(self, commit: str, path: str) -> bytes:
        return self.git("cat-file", "blob", self.blob(commit, path))


def finding_binding(item: dict[str, Any], mode: str, tree: GitTree) -> dict[str, Any]:
    require(mode in MODES and isinstance(item, dict), "invalid_finding")
    path = safe_path(item.get("File"))
    rule = item.get("RuleID")
    require(isinstance(rule, str) and bool(KEY_ID.fullmatch(rule)), "invalid_rule")
    coordinates = [
        item.get(k) for k in ("StartLine", "EndLine", "StartColumn", "EndColumn")
    ]
    require(
        all(type(n) is int and n > 0 for n in coordinates),
        "invalid_finding_coordinates",
    )
    start, end, col, end_col = coordinates
    require(
        end >= start and (start != end or end_col >= col), "invalid_finding_coordinates"
    )
    commit = item.get("Commit") or ""
    if mode == "current_tree":
        require(commit == "", "unexpected_current_tree_commit")
        blob = tree.current_blob(path)
    else:
        require(sha40(commit), "missing_history_commit")
        blob = tree.blob(commit, path)
    # Existing triage identity uses scanner fingerprint or location only; no
    # finding Match/Secret is copied into the signed request or persisted.
    fingerprint = item.get("Fingerprint") or ""
    require(
        isinstance(fingerprint, str)
        and len(fingerprint) <= 2048
        and not re.search(r"[\x00-\x1f]", fingerprint),
        "invalid_fingerprint",
    )
    identity_material = fingerprint or f"{rule}:{path}:{commit}:{start}"
    group = (
        "occurrence:" + hashlib.sha256(identity_material.encode("utf-8")).hexdigest()
    )
    return {
        "repository": REPOSITORY,
        "tool_version": VERSION,
        "scan_policy": POLICY,
        "config_sha256": CONFIG_SHA256,
        "mode": mode,
        "rule_id": rule,
        "path": path,
        "start_line": start,
        "end_line": end,
        "start_column": col,
        "end_column": end_col,
        "history_commit": commit,
        "git_blob_sha": blob,
        "occurrence_group": group,
    }


BINDING_KEYS = {
    "repository",
    "tool_version",
    "scan_policy",
    "config_sha256",
    "mode",
    "rule_id",
    "path",
    "start_line",
    "end_line",
    "start_column",
    "end_column",
    "history_commit",
    "git_blob_sha",
    "occurrence_group",
}


def validate_binding_shape(binding: Any) -> None:
    exact_keys(binding, BINDING_KEYS, "invalid_binding_shape")
    safe_path(binding["path"])
    require(
        binding["repository"] == REPOSITORY
        and binding["tool_version"] == VERSION
        and binding["scan_policy"] == POLICY
        and binding["config_sha256"] == CONFIG_SHA256
        and binding["mode"] in MODES
        and isinstance(binding["rule_id"], str)
        and bool(KEY_ID.fullmatch(binding["rule_id"]))
        and sha40(binding["git_blob_sha"])
        and isinstance(binding["occurrence_group"], str)
        and bool(re.fullmatch(r"occurrence:[a-f0-9]{64}", binding["occurrence_group"])),
        "invalid_binding_metadata",
    )
    require(
        all(
            type(binding[k]) is int and binding[k] > 0
            for k in ("start_line", "end_line", "start_column", "end_column")
        ),
        "invalid_binding_coordinates",
    )
    require(
        (binding["mode"] == "history" and sha40(binding["history_commit"]))
        or (binding["mode"] == "current_tree" and binding["history_commit"] == ""),
        "invalid_binding_commit",
    )


PAYLOAD_KEYS = {
    "schema",
    "repository",
    "review_id",
    "reviewer_id",
    "reviewer_role",
    "issued_at",
    "expires_at",
    "decision",
    "binding",
    "binding_sha256",
    "reviewed_source_commit",
    "proof",
}


def verify_review(envelope: Any, keys: Any, now: datetime) -> dict[str, Any]:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    exact_keys(
        envelope, {"signer_id", "payload", "signature"}, "invalid_review_envelope"
    )
    payload = envelope["payload"]
    exact_keys(payload, PAYLOAD_KEYS, "invalid_review_payload")
    key_id = envelope["signer_id"]
    require(
        isinstance(key_id, str)
        and bool(KEY_ID.fullmatch(key_id))
        and isinstance(keys, dict)
        and key_id in keys,
        "untrusted_owner_key",
    )
    trust = keys[key_id]
    exact_keys(trust, {"owner_id", "public_key"}, "invalid_owner_trust_record")
    require(
        isinstance(trust["owner_id"], str)
        and bool(KEY_ID.fullmatch(trust["owner_id"]))
        and payload["reviewer_id"] == trust["owner_id"]
        and payload["reviewer_role"] == "REPOSITORY_OWNER",
        "untrusted_reviewer",
    )
    require(
        payload["schema"] == REVIEW_SCHEMA
        and payload["repository"] == REPOSITORY
        and payload["decision"] == "NON_SECRET_FALSE_POSITIVE",
        "invalid_review_decision",
    )
    require(
        isinstance(payload["review_id"], str)
        and bool(KEY_ID.fullmatch(payload["review_id"]))
        and sha40(payload["reviewed_source_commit"]),
        "invalid_review_identity",
    )
    validate_binding_shape(payload["binding"])
    require(
        digest(payload["binding"]) == payload["binding_sha256"],
        "invalid_binding_digest",
    )
    try:
        require(
            isinstance(payload["issued_at"], str)
            and isinstance(payload["expires_at"], str),
            "invalid_review_time",
        )
        issued = datetime.fromisoformat(payload["issued_at"])
        expires = datetime.fromisoformat(payload["expires_at"])
        require(
            issued.tzinfo is not None
            and expires.tzinfo is not None
            and issued <= now < expires
            and timedelta(0) < expires - issued <= timedelta(days=30),
            "expired_or_invalid_review_time",
        )
        key = Ed25519PublicKey.from_public_bytes(
            base64.b64decode(trust["public_key"], validate=True)
        )
        key.verify(
            base64.b64decode(envelope["signature"], validate=True),
            canonical_bytes(payload),
        )
    except (TypeError, ValueError, InvalidSignature):
        raise ReviewError("invalid_owner_signature_or_time") from None
    return payload


def line_bytes(data: bytes, binding: dict[str, Any]) -> bytes:
    require(binding["start_line"] == binding["end_line"], "multiline_proof_unsupported")
    lines = data.splitlines()
    n = binding["start_line"]
    require(n <= len(lines), "source_line_missing")
    return lines[n - 1]


def direct_pair(
    data: bytes, binding: dict[str, Any], field_kind, item: dict[str, Any]
) -> tuple[str, str]:
    line = line_bytes(data, binding)
    lo = binding["start_column"] - 1
    hi = binding["end_column"]
    # For large minified records use a separately verified field proof instead
    # of treating potentially fragment-local coordinates as absolute.
    require(
        len(line) <= 100_000 and hi <= len(line) + 1, "ambiguous_direct_coordinates"
    )
    matches = []
    for m in JSON_PAIR.finditer(line):
        try:
            key = json.loads(m.group(1))
            value = json.loads(m.group(2))
        except (UnicodeError, ValueError):
            continue
        if (
            field_kind(key)
            and lo >= m.start() - 1
            and hi <= m.end() + 2
            and lo <= m.start(2) + 1
            and hi >= m.end(2) - 1
        ):
            matches.append((key, value))
    require(len(matches) == 1, "ambiguous_or_unverified_json_field")
    require(compatible_direct_span(line, binding, item), "scanner_context_mismatch")
    return matches[0]


def compatible_direct_span(
    line: bytes, binding: dict[str, Any], item: dict[str, Any]
) -> bool:
    start, end = binding["start_column"], binding["end_column"]
    return any(
        0 <= a < b <= len(line) and masked_compatible(line[a:b], item)
        for a in (start - 2, start - 1, start)
        for b in (end - 1, end, end + 1)
    )


def masked_compatible(span: bytes, report_item: dict[str, Any]) -> bool:
    # Gitleaks --redact=100 emits exactly REDACTED for the secret group.
    # The contextual Match is consumed in memory only, never persisted or hashed.
    if report_item.get("Secret") != MASK:
        return False
    match = report_item.get("Match")
    if not isinstance(match, str) or match.count(MASK) != 1 or len(match) > 512:
        return False
    prefix, suffix = (p.encode("utf-8") for p in match.split(MASK))
    return (
        bool(prefix or suffix)
        and span.startswith(prefix)
        and span.endswith(suffix)
        and len(span) > len(prefix) + len(suffix)
    )


def public_capability_proof(
    tree: GitTree,
    commit: str,
    data: bytes,
    binding: dict[str, Any],
    proof: dict[str, Any],
    item: dict[str, Any],
) -> bool:
    exact_keys(
        proof,
        {
            "kind",
            "source_blob_sha",
            "source_line",
            "source_start_column",
            "source_end_column",
        },
        "invalid_public_capability_proof",
    )
    path = binding["path"]
    require(
        path == CAPABILITY_SOURCE or path in CAPABILITY_MIRRORS,
        "unsupported_capability_path",
    )
    require(
        proof["source_blob_sha"] == tree.blob(commit, CAPABILITY_SOURCE),
        "source_blob_mismatch",
    )
    start, col, end = (
        proof["source_line"],
        proof["source_start_column"],
        proof["source_end_column"],
    )
    require(
        all(type(k) is int and k > 0 for k in (start, col, end)) and col <= end,
        "invalid_source_coordinates",
    )
    source_lines = tree.read(commit, CAPABILITY_SOURCE).splitlines()
    require(start <= len(source_lines), "missing_capability_source")
    source = source_lines[start - 1]
    require(
        source.isascii()
        and source.lstrip().startswith(b"cl(")
        and b"\x00" not in source
        and end <= len(source),
        "invalid_capability_source",
    )
    first = source.find(b"[")
    second = source.find(b"[", first + 1)
    require(
        first >= 0 and second > first and first < col - 1 < end < second,
        "not_capability_array",
    )
    labels = list(re.finditer(rb"(['\"])([A-Za-z0-9 ._()/&+:-]{1,64})\1", source))
    matching = [m for m in labels if m.start() < end and m.end() > col - 1]
    require(
        len(matching) == 2
        and all(
            len(m.group(2).split()) >= 2
            and not re.search(rb"[A-Za-z0-9]{17,}", m.group(2))
            for m in matching
        ),
        "not_controlled_public_capability_words",
    )
    expected = source[col - 1 : end]
    require(
        abs(len(expected) - (binding["end_column"] - binding["start_column"] + 1)) <= 1,
        "scanner_span_length_mismatch",
    )
    require(masked_compatible(expected, item), "scanner_context_mismatch")
    line = line_bytes(data, binding)
    # Pinned scanner fragments first 125k, then 100k on newline-free files.
    # For minified mirrors, reject any ambiguous occurrence consistent with the
    # same redacted context and fragment-local coordinates.
    if len(line) > 100_000:
        require(
            binding["mode"] == "current_tree"
            and binding["start_line"] == 1
            and data.rstrip(b"\r\n") == line,
            "unsupported_fragment_coordinates",
        )
        fragments = [0, *range(125_000, len(line), 100_000)]
    else:
        fragments = [0]
    candidates = set()
    for offset in fragments:
        for shift in (-1, 0):
            i = offset + binding["start_column"] + shift
            e = i + len(expected)
            if 0 <= i < e <= len(line) and masked_compatible(line[i:e], item):
                candidates.add((i, e))
    require(len(candidates) == 1, "ambiguous_scanner_context")
    lo, hi = next(iter(candidates))
    return line[lo:hi] == expected


def typed_proof(
    tree: GitTree,
    commit: str,
    binding: dict[str, Any],
    proof: Any,
    item: dict[str, Any],
) -> bool:
    require(binding["rule_id"] == "generic-api-key", "credential_rule_never_reviewable")
    require(isinstance(proof, dict), "missing_typed_proof")
    path = binding["path"]
    data = tree.read(commit, path)
    kind = proof.get("kind")
    if kind == "git_blob_reference":
        exact_keys(
            proof,
            {"kind", "referenced_commit", "referenced_path"},
            "invalid_git_reference_proof",
        )
        require(
            path == RECOVERY
            and proof["referenced_path"] == "reverse_engineer/parsers/api.py"
            and sha40(proof["referenced_commit"]),
            "unsupported_git_reference",
        )
        key, value = direct_pair(
            data, binding, lambda k: k in {"api", "api_parser_blob_sha"}, item
        )
        require(sha40(value), "not_git_blob_reference")
        return tree.blob(proof["referenced_commit"], proof["referenced_path"]) == value
    if kind == "artifact_sha256":
        exact_keys(proof, {"kind", "artifact_path"}, "invalid_sha256_proof")
        artifact = safe_path(proof["artifact_path"])
        if path == MANIFEST:
            key, value = direct_pair(
                data,
                binding,
                lambda k: (
                    isinstance(k, str)
                    and bool(re.fullmatch(r"study_plans/[A-Za-z0-9_./-]+\.md", k))
                ),
                item,
            )
            expected = "study_packs/career_pathways/" + key
        else:
            require(
                bool(
                    re.fullmatch(
                        r"reports/buddy-study-evidence/\d{4}-\d{2}-\d{2}/session-\d+/session-index.json",
                        path,
                    )
                ),
                "unsupported_sha256_source",
            )
            key, value = direct_pair(
                data,
                binding,
                lambda k: (
                    k
                    in {
                        "tokenizer_artifact_sha256",
                        "tokenizer_sha256",
                        "tokenizer.json",
                        "tokenizer-training.json",
                    }
                ),
                item,
            )
            name = (
                "tokenizer-training.json"
                if key == "tokenizer-training.json"
                else "tokenizer.json"
            )
            expected = str(PurePosixPath(path).parent / name)
        require(
            artifact == expected and bool(SHA64.fullmatch(value)),
            "invalid_artifact_reference",
        )
        return hashlib.sha256(tree.read(commit, artifact)).hexdigest() == value
    if kind == "controlled_gate_outcome":
        exact_keys(proof, {"kind"}, "invalid_outcome_proof")
        require(path == GATE_SUMMARY, "unsupported_outcome_source")
        line = line_bytes(data, binding)
        m = re.match(
            rb"([A-Za-z0-9_.-]+):?\s+outcome=([a-z_]+)\s+ceiling=([a-z_]+)\s+failed=",
            line,
        )
        require(
            m is not None
            and binding["start_column"] <= len(m.group(1)) + 1
            and binding["end_column"] < m.end() - len(b"failed="),
            "span_not_controlled_outcome",
        )
        require(compatible_direct_span(line, binding, item), "scanner_context_mismatch")
        stem, outcome, ceiling = (x.decode("ascii") for x in m.groups())
        manifest = unique_json(tree.read(commit, MANIFEST))
        value = manifest["study_plans"].get(f"study_plans/{stem}.md")
        return (
            isinstance(value, str)
            and bool(SHA64.fullmatch(value))
            and outcome in OUTCOMES
            and ceiling in OUTCOMES
        )
    if kind == "registry_selector":
        exact_keys(proof, {"kind", "module_id"}, "invalid_registry_proof")
        require(
            path == REGISTRY
            and isinstance(proof["module_id"], str)
            and bool(re.fullmatch(r"GCAP-0(?:0[1-9]|1[0-5])", proof["module_id"])),
            "unsupported_registry_source",
        )
        _, value = direct_pair(
            data, binding, lambda k: k == "requested_division_key", item
        )
        require(
            bool(re.fullmatch(r"\d{1,3}_[a-z]{1,16}(?:_[a-z]{1,16}){1,3}", value)),
            "not_controlled_selector",
        )
        catalog = unique_json(data)
        matches = [m for m in catalog["modules"] if m["id"] == proof["module_id"]]
        return (
            len(matches) == 1
            and matches[0]["requested_division_key"] == value
            and matches[0]["canonical_mapping_status"]
            == "not_in_current_main_registry_review_required"
        )
    if kind == "public_capability_pair":
        return public_capability_proof(tree, commit, data, binding, proof, item)
    # No shape-only acceptance of commitments, arbitrary public strings,
    # external sources, unsupported history fragments, or missing artifacts.
    raise ReviewError("unsupported_or_unverified_provenance")


def evaluate(
    scans: dict[str, Any],
    manifest: Any,
    keys: Any,
    tree: GitTree,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    blockers: list[str] = []
    if not isinstance(scans, dict) or set(scans) != set(MODES):
        blockers.append("missing_or_unexpected_scan_modes")
    reviews: dict[str, dict[str, Any]] = {}
    review_ids: set[str] = set()
    try:
        exact_keys(manifest, {"schema", "reviews"}, "invalid_review_manifest")
        require(
            manifest["schema"] == MANIFEST_SCHEMA
            and isinstance(manifest["reviews"], list),
            "invalid_review_manifest",
        )
        for raw in manifest["reviews"]:
            p = verify_review(raw, keys, now)
            key = p["binding_sha256"]
            require(
                key not in reviews and p["review_id"] not in review_ids,
                "duplicate_review_scope",
            )
            reviews[key] = p
            review_ids.add(p["review_id"])
    except (
        ReviewError,
        KeyError,
        TypeError,
        ValueError,
        RuntimeError,
        AttributeError,
        IndexError,
        OverflowError,
    ):
        blockers.append("invalid_owner_review_manifest_or_receipt")
    findings: list[dict[str, Any]] = []
    mode_status: dict[str, Any] = {}
    seen: set[str] = set()
    approved: set[str] = set()
    for mode in MODES:
        scan = scans.get(mode, {})
        records = scan.get("findings")
        count = len(records) if isinstance(records, list) else None
        valid = (
            scan.get("ran") is True
            and scan.get("tool_version") == VERSION
            and scan.get("scanned_commit_sha") == tree.head
            and scan.get("policy") == POLICY
            and scan.get("config_sha256") == CONFIG_SHA256
            and scan.get("config_ok") is True
            and (mode != "history" or scan.get("history_scope_verified") is True)
            and type(scan.get("exit_code")) is int
            and count is not None
            and (
                (scan["exit_code"] == 0 and count == 0)
                or (scan["exit_code"] == 2 and count > 0)
            )
        )
        mode_status[mode] = {
            "completed": valid,
            "exit_code": scan.get("exit_code"),
            "finding_count": count,
            "tool_version_verified": scan.get("tool_version") == VERSION,
            "config_verified": scan.get("config_ok") is True,
            "elapsed_seconds": scan.get("elapsed_seconds"),
            **(
                {
                    "history_scope": scan.get("history_scope"),
                    "history_scope_verified": scan.get("history_scope_verified")
                    is True,
                }
                if mode == "history"
                else {}
            ),
        }
        if not valid:
            blockers.append(f"{mode}_scan_missing_failed_or_inconsistent")
            # Even an unverified scan can report observed redacted occurrences.
            # Preserve their count as unresolved, but never grant review credit.
            if isinstance(records, list):
                findings.extend(
                    {"mode": mode, "approved": False, "blocker": "scan_unverified"}
                    for _ in records
                )
            continue
        for item in records:
            row: dict[str, Any] = {"mode": mode, "approved": False}
            try:
                b = finding_binding(item, mode, tree)
                key = digest(b)
                row.update({"binding": b, "binding_sha256": key})
                require(key not in seen, "duplicate_occurrence_scope")
                seen.add(key)
                p = reviews.get(key)
                require(
                    p is not None and p["binding"] == b, "unreviewed_exact_occurrence"
                )
                commit = p["reviewed_source_commit"]
                require(
                    (mode == "history" and commit == b["history_commit"])
                    or (mode == "current_tree" and tree.ancestor(commit)),
                    "wrong_reviewed_source_commit",
                )
                require(
                    tree.blob(commit, b["path"]) == b["git_blob_sha"],
                    "changed_reviewed_blob",
                )
                require(
                    typed_proof(tree, commit, b, p["proof"], item),
                    "provenance_verification_failed",
                )
                row["approved"] = True
                approved.add(key)
            except (
                ReviewError,
                KeyError,
                TypeError,
                ValueError,
                UnicodeError,
                RuntimeError,
                AttributeError,
                IndexError,
                OverflowError,
            ):
                # Never expose exception text containing source or credentials.
                row["blocker"] = "unapproved_or_invalid_exact_provenance"
                blockers.append("unapproved_or_invalid_exact_provenance")
            findings.append(row)
    return {
        "schema": REPORT_SCHEMA,
        "repository": REPOSITORY,
        "tool_version": VERSION,
        "scan_policy": POLICY,
        "config_sha256": CONFIG_SHA256,
        "scanned_commit_sha": tree.head,
        "pass": not blockers,
        "scans": mode_status,
        "findings": findings,
        "finding_count": len(findings),
        "approved_count": len(approved),
        "unresolved_count": len(findings) - len(approved),
        "blockers": sorted(set(blockers)),
    }


def scan_command(mode: str, report_path: Path) -> list[str]:
    require(mode in MODES, "invalid_scan_mode")
    return [
        "gitleaks",
        "detect",
        "--source",
        ".",
        *(["--no-git"] if mode == "current_tree" else ["--log-opts=--all"]),
        "--config",
        ".gitleaks.toml",
        "--report-format",
        "json",
        "--report-path",
        str(report_path),
        "--no-banner",
        "--redact=100",
        "--exit-code=2",
        "--ignore-gitleaks-allow",
    ]


def scan_once(
    tree: GitTree, env: dict[str, str], mode: str
) -> tuple[int, list[dict[str, Any]] | None]:
    # Gitleaks 8.24.2 writes JSON to a regular report file, not /dev/stdout.
    # The private temporary directory is outside the checkout and deleted
    # before returning, even on parser errors. Only fully redacted reports
    # are accepted. Never print scanner output/stderr or retain Match context.
    try:
        with tempfile.TemporaryDirectory(prefix="dreamco-gitleaks-") as directory:
            d = Path(directory)
            os.chmod(d, 0o700)
            report = d / "redacted-scan.json"
            result = subprocess.run(
                scan_command(mode, report),
                cwd=tree.root,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=(
                    CURRENT_SCAN_TIMEOUT
                    if mode == "current_tree"
                    else HISTORY_SCAN_TIMEOUT
                ),
                check=False,
            )
            if (
                not report.is_file()
                or report.is_symlink()
                or report.stat().st_size > MAX_REPORT_BYTES
            ):
                return result.returncode, None
            os.chmod(report, 0o600)
            records = unique_json(report.read_bytes())
            if not isinstance(records, list) or not all(
                isinstance(x, dict) and x.get("Secret") == MASK for x in records
            ):
                return result.returncode, None
            return result.returncode, records
    except (OSError, subprocess.TimeoutExpired, ReviewError, ValueError, TypeError):
        return -1, None


def config_verified(tree: GitTree) -> bool:
    try:
        config = tree.root / ".gitleaks.toml"
        ignore = tree.root / ".gitleaksignore"
        return (
            config.is_file()
            and not config.is_symlink()
            and not ignore.exists()
            and not ignore.is_symlink()
            and config.stat().st_size <= 1024
            and hashlib.sha256(config.read_bytes()).hexdigest() == CONFIG_SHA256
            and tree.current_blob(".gitleaks.toml") == CONFIG_BLOB
            and tree.git("rev-parse", "--is-shallow-repository").strip() == b"false"
        )
    except (OSError, ReviewError, TypeError, ValueError):
        return False


def history_scope(tree: GitTree) -> dict[str, Any]:
    """Fingerprint the complete locally fetched ref set without exposing names."""
    head = tree.git("rev-parse", "HEAD").decode("ascii").strip()
    require(head == tree.head, "history_head_changed")
    require(
        tree.git("rev-parse", "--is-shallow-repository").strip() == b"false",
        "history_shallow",
    )
    refs = tree.git(
        "for-each-ref", "--sort=refname", "--format=%(objectname)%09%(refname)"
    )
    count = int(tree.git("rev-list", "--all", "--count").strip())
    require(count > 0, "history_empty")
    return {
        "head": head,
        "ref_count": len(refs.splitlines()),
        "reachable_commit_count": count,
        "ref_snapshot_sha256": hashlib.sha256(
            head.encode("ascii") + b"\n" + refs
        ).hexdigest(),
    }


def get_history_scope(tree: GitTree) -> dict[str, Any] | None:
    try:
        return history_scope(tree)
    except (OSError, ReviewError, ValueError, TypeError):
        return None


def run_scans(tree: GitTree, output: Path) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    unexpected_config = any(
        k in env for k in ("GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML")
    )
    for key in (
        "GITLEAKS_CONFIG",
        "GITLEAKS_CONFIG_TOML",
        "DREAMCO_GITLEAKS_OWNER_PUBLIC_KEYS",
        "DREAMCO_GITLEAKS_REVIEW_MANIFEST",
    ):
        env.pop(key, None)
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    try:
        version = subprocess.run(
            ["gitleaks", "version"],
            cwd=tree.root,
            env=env,
            capture_output=True,
            timeout=15,
            check=False,
        )
        version_ok = version.returncode == 0 and bool(
            re.fullmatch(rb"v?8\.24\.2\s*", version.stdout)
        )
    except (OSError, subprocess.TimeoutExpired):
        version_ok = False
    config_ok = version_ok and config_verified(tree) and not unexpected_config
    scans = {}
    for mode in MODES:
        state = {
            "ran": False,
            "tool_version": VERSION if version_ok else "unverified",
            "scanned_commit_sha": tree.head,
            "policy": POLICY,
            "config_ok": config_ok,
            "config_sha256": CONFIG_SHA256 if config_ok else None,
            "exit_code": None,
            "findings": None,
        }
        before = get_history_scope(tree) if mode == "history" else None
        started = time.monotonic()
        try:
            status, records = scan_once(tree, env, mode)
            state["ran"] = status >= 0
            state["exit_code"] = status
            if records is not None:
                state["findings"] = records
                safe, triage = build_triage(records, tree.root, tree.head, VERSION)
                prefix = "gitleaks-current" if mode == "current_tree" else "gitleaks"
                (output / f"{prefix}.json").write_text(
                    json.dumps(safe, indent=2) + "\n", encoding="utf-8"
                )
                (output / f"{prefix}-triage.json").write_text(
                    json.dumps(triage, indent=2) + "\n", encoding="utf-8"
                )
        except (
            OSError,
            ReviewError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            IndexError,
            OverflowError,
        ):
            # Always attempt the other scan, and never emit exception payloads.
            state["findings"] = None
        state["elapsed_seconds"] = round(time.monotonic() - started, 3)
        if mode == "history":
            after = get_history_scope(tree)
            state["history_scope"] = before
            state["history_scope_verified"] = before is not None and before == after
        scans[mode] = state
    return scans


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, default=Path("."))
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        tree = GitTree(args.repository_root)
        # Both pinned scanner modes run before receipt/trust validation.
        scans = run_scans(tree, args.output)
        try:
            review_env = os.environ.get("DREAMCO_GITLEAKS_REVIEW_MANIFEST")
            manifest = unique_json(
                review_env if review_env else args.reviews.read_bytes()
            )
            keys = unique_json(
                os.environ.get("DREAMCO_GITLEAKS_OWNER_PUBLIC_KEYS") or "{}"
            )
        except (OSError, ReviewError):
            manifest, keys = None, None
        result = evaluate(scans, manifest, keys, tree)
        if (
            os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
        ):
            result["pass"] = False
            result["blockers"].append("unexpected_repository_context")
        (args.output / "gitleaks-reviewed-gate.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in (
                        "pass",
                        "finding_count",
                        "approved_count",
                        "unresolved_count",
                        "scans",
                        "blockers",
                    )
                }
            )
        )
        return 0 if result["pass"] else 1
    except (
        OSError,
        ReviewError,
        RuntimeError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        OverflowError,
    ):
        print(
            "Gitleaks reviewed evidence gate unavailable or invalid; release blocked."
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
