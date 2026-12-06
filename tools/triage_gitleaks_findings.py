#!/usr/bin/env python3
"""Create a secret-safe triage inventory from a Gitleaks JSON report.

The raw Gitleaks report is handled in memory only. Outputs contain no secret or
match values. Stable SHA-256 digests are emitted only to correlate repeated
findings without disclosing credential material.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


_REDACTED = {"redacted", "[redacted]", "<redacted>", "********", "**********"}
_FINDING_FIELDS = (
    "RuleID", "Description", "StartLine", "EndLine", "File", "Commit",
    "Link", "Entropy", "Date", "Tags", "Fingerprint",
)


def _secret_value(finding: dict[str, Any]) -> str | None:
    value = finding.get("Secret")
    if not isinstance(value, str) or not value.strip():
        return None
    if value.strip().lower() in _REDACTED:
        return None
    return value


def build_triage(
    report: Any,
    repository_root: Path | str = ".",
    scanned_commit_sha: str | None = None,
    tool_version: str = "unknown",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return a redacted Gitleaks report and a safe grouped triage inventory."""
    if isinstance(report, dict):
        findings = report.get("findings")
    else:
        findings = report
    if not isinstance(findings, list):
        raise ValueError("Gitleaks report must be a JSON array or an object with a findings array")

    if scanned_commit_sha is not None and not re.fullmatch(r"[0-9a-f]{40}", scanned_commit_sha):
        raise ValueError("scanned_commit_sha must be a full lowercase 40-character Git SHA")
    root = Path(repository_root).resolve()
    by_identity: dict[str, dict[str, Any]] = {}
    by_rule: Counter[str] = Counter()
    path_occurrences: Counter[str] = Counter()
    redacted_findings: list[dict[str, Any]] = []
    redacted_input_count = 0

    for index, item in enumerate(findings):
        if not isinstance(item, dict):
            raise ValueError(f"Gitleaks finding at index {index} must be an object")

        rule = str(item.get("RuleID") or "unknown")
        path = str(item.get("File") or "")
        commit = str(item.get("Commit") or "")
        fingerprint = str(item.get("Fingerprint") or "")
        secret = _secret_value(item)
        if secret is None:
            redacted_input_count += 1
            identity = "occurrence:" + hashlib.sha256(
                (fingerprint or f"{rule}:{path}:{commit}:{item.get('StartLine', index)}").encode("utf-8")
            ).hexdigest()
            identity_type = "redacted_occurrence_only"
            secret_hash = None
        else:
            secret_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()
            identity = "secret:" + secret_hash
            identity_type = "content_sha256"

        group = by_identity.setdefault(identity, {
            "identity": identity_type,
            "secret_sha256": secret_hash,
            "occurrences": 0,
            "rule_ids": set(),
            "files": set(),
            "commits": set(),
            "first_seen": None,
            "last_seen": None,
            "current_file_presence": set(),
            "path_presence": {},
        })
        group["occurrences"] += 1
        group["rule_ids"].add(rule)
        if path:
            group["files"].add(path)
            path_occurrences[path] += 1
            path_exists = (root / path).is_file()
            group["current_file_presence"].add(path_exists)
            group["path_presence"][path] = path_exists
        if commit:
            group["commits"].add(commit)
        date = item.get("Date")
        if isinstance(date, str) and date:
            group["first_seen"] = min(group["first_seen"], date) if group["first_seen"] else date
            group["last_seen"] = max(group["last_seen"], date) if group["last_seen"] else date
        by_rule[rule] += 1

        # Strict metadata allowlist: never copy Secret, Match, Email, or Message.
        safe = {key: item[key] for key in _FINDING_FIELDS if key in item}
        safe["Secret"] = "[REDACTED]"
        safe["Match"] = "[REDACTED]"
        redacted_findings.append(safe)

    groups = []
    for identity, group in sorted(by_identity.items(), key=lambda pair: pair[0]):
        groups.append({
            "identity": group["identity"],
            "secret_sha256": group["secret_sha256"],
            "occurrences": group["occurrences"],
            "rule_ids": sorted(group["rule_ids"]),
            "files": sorted(group["files"]),
            "commits": sorted(group["commits"]),
            "first_seen": group["first_seen"],
            "last_seen": group["last_seen"],
            "path_presence": dict(sorted(group["path_presence"].items())),
            "current_file_presence": (
                "present" if True in group["current_file_presence"]
                else "absent" if group["current_file_presence"] == {False}
                else "unknown"
            ),
            "review_status": "manual_review_required",
        })

    triage = {
        "schema": "dreamco.gitleaks.triage.v1",
        "tool": "gitleaks",
        "tool_version": tool_version,
        "scanned_commit_sha": scanned_commit_sha,
        "finding_count": len(findings),
        "content_identified_secret_count": sum(g["identity"] == "content_sha256" for g in groups),
        "redacted_occurrence_group_count": sum(g["identity"] == "redacted_occurrence_only" for g in groups),
        "redacted_input_finding_count": redacted_input_count,
        "findings_by_rule": dict(sorted(by_rule.items())),
        "findings_by_path": dict(sorted(path_occurrences.items())),
        "paths_at_scanned_tree": {path: (root / path).is_file() for path in sorted(path_occurrences)},
        "groups": groups,
        "release_policy": "Any finding blocks release until individually reviewed; no finding is auto-classified as a false positive.",
    }
    return redacted_findings, triage


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="Path to the private, unredacted Gitleaks JSON report")
    parser.add_argument("--repository-root", type=Path, default=Path("."))
    parser.add_argument("--redacted-report-output", type=Path, required=True)
    parser.add_argument("--triage-output", type=Path, required=True)
    parser.add_argument("--scanned-commit-sha")
    parser.add_argument("--tool-version", default="unknown")
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding="utf-8"))
    redacted, triage = build_triage(report, args.repository_root, args.scanned_commit_sha, args.tool_version)
    args.redacted_report_output.parent.mkdir(parents=True, exist_ok=True)
    args.triage_output.parent.mkdir(parents=True, exist_ok=True)
    args.redacted_report_output.write_text(json.dumps(redacted, indent=2) + chr(10), encoding="utf-8")
    args.triage_output.write_text(json.dumps(triage, indent=2) + chr(10), encoding="utf-8")
    print(
        "Gitleaks triage generated: "
        f"{triage['finding_count']} findings, "
        f"{triage['content_identified_secret_count']} content-identified groups, "
        f"{triage['redacted_occurrence_group_count']} redacted-only groups. "
        "No secret values were written."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
