"""Bounded offline comparison of authorized abstract contracts, not execution."""

import argparse
import hashlib
import json
import os
import stat
from collections import Counter
from pathlib import Path

from .policy_gate import PolicyGate
from .service import analyze

MAX_BYTES = 512 * 1024
MAX_ITEMS = 2048
FIELDS = ("inputs", "outputs", "state_transitions", "dependencies")
PERMITTED_KINDS = {"user_owned", "open_source"}


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def _extract(filename, content, permission):
    if (
        not isinstance(permission, dict)
        or permission.get("target_kind") not in PERMITTED_KINDS
    ):
        raise PermissionError(
            "Only user-owned or permissively licensed artifacts are accepted."
        )
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Artifact exceeds the bounded UTF-8 input contract.")
    # Check before parsing: redacted text may no longer parse, which would hide the cause.
    # Denied permissions fall through so that analyze() raises its PermissionError.
    gate = PolicyGate().authorize_and_scrub(content, permission)
    if gate.allowed and gate.findings:
        raise ValueError(
            "Redaction was required; review and remove sensitive inputs before comparison."
        )
    try:
        blueprint = analyze(filename, content, permission, "Local contract audit")
    except PermissionError:
        raise
    except (
        ValueError,
        TypeError,
        SyntaxError,
        RecursionError,
        RuntimeError,
        KeyError,
        AttributeError,
        OverflowError,
    ):
        # Parser messages may contain identifiers, file text or other data.
        raise ValueError(
            "Static contract extraction failed; review the local input."
        ) from None
    if blueprint["artifact_type"] not in {"code", "api", "data"}:
        raise ValueError("Unsupported static contract type.")
    if blueprint.get("policy", {}).get("redaction_findings"):
        raise ValueError(
            "Redaction was required; review and remove sensitive inputs before comparison."
        )
    for field in FIELDS:
        rows = blueprint.get(field)
        if not isinstance(rows, list) or len(rows) > MAX_ITEMS:
            raise ValueError("Static contract exceeds the item limit.")
    return blueprint


def _fingerprints(rows):
    return Counter(hashlib.sha256(_canonical(row).encode()).hexdigest() for row in rows)


def compare_contracts(
    reference_name,
    reference_content,
    reference_permission,
    candidate_name,
    candidate_content,
    candidate_permission,
):
    """Return only aggregate static deltas and opaque deterministic contract digests."""
    reference = _extract(reference_name, reference_content, reference_permission)
    candidate = _extract(candidate_name, candidate_content, candidate_permission)
    if (reference["artifact_type"], reference.get("language")) != (
        candidate["artifact_type"],
        candidate.get("language"),
    ):
        raise ValueError(
            "Contract types or languages differ; manual comparison required."
        )
    sections = {}
    for field in FIELDS:
        left, right = _fingerprints(reference[field]), _fingerprints(candidate[field])
        sections[field] = {
            "reference_count": sum(left.values()),
            "candidate_count": sum(right.values()),
            "matched_count": sum((left & right).values()),
            "missing_count": sum((left - right).values()),
            "additional_count": sum((right - left).values()),
            "reference_contract_sha256": hashlib.sha256(
                _canonical(left).encode()
            ).hexdigest(),
            "candidate_contract_sha256": hashlib.sha256(
                _canonical(right).encode()
            ).hexdigest(),
        }
    gap = any(
        row["missing_count"] or row["additional_count"] for row in sections.values()
    )
    has_contract = any(
        row["reference_count"] or row["candidate_count"] for row in sections.values()
    )
    status = "no_contract_evidence"
    if gap:
        status = "static_gap"
    elif has_contract:
        status = "static_match_unverified"
    return {
        "schema": "dreamco.reverse_engineering.contract_gap.v1",
        "artifact_type": reference["artifact_type"],
        "language": reference.get("language"),
        "status": status,
        "sections": sections,
        "runtime_verified": False,
        "production_ready": False,
        "source_text_retained": False,
        "scope": "Static structure only. No semantics, equivalent behavior, or runtime evidence inferred.",
    }


def _read(path):
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise ValueError("Safe no-follow local reads are unavailable on this host.")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError(
                "Select a regular local file, not a symbolic link or other device."
            )
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Artifact exceeds the byte limit.")
    return data.decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--authorized-user-owned", action="store_true", required=True)
    args = parser.parse_args()
    permission = {"authorized": args.authorized_user_owned, "target_kind": "user_owned"}
    try:
        result = compare_contracts(
            args.reference.name,
            _read(args.reference),
            permission,
            args.candidate.name,
            _read(args.candidate),
            permission,
        )
    except (OSError, ValueError, PermissionError):
        parser.exit(
            2,
            "Authorized static comparison unavailable. Verify local inputs and size.\n",
        )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
