#!/usr/bin/env python3
"""Privacy-minimized, deduplicated Buddy complaint intake from GitHub issues."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SCHEMA = "dreamco.buddy.complaint_operations.v1"
COMPLAINT_MASTERBOT_ROUTES = {
    "workflow": [41, 63],
    "integration": [4, 41],
    "security": [24, 56],
    "runtime": [4, 19],
    "data": [7, 41],
    "quality": [63, 41],
    "product": [62, 41],
    "unclassified": [62, 41],
    "other": [62, 41],
}
MAX_ISSUES = 5000
MAX_TEXT = 100_000
_REDACTIONS = [
    (re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"), "[REDACTED_SECRET]"),
    (re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password)\s*[:=]\s*[^\s,;]+"), "[REDACTED_CREDENTIAL]"),
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)"), "[REDACTED_PHONE]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_IDENTIFIER]"),
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.I), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9_-]{16,}\b", re.I), "[REDACTED_STRIPE_KEY]"),
    (re.compile(r"\bsk-(?:proj|ant)-[A-Za-z0-9_-]{16,}\b", re.I), "[REDACTED_MODEL_API_KEY]"),
    (re.compile(r"\b(?:xox[baprs])-[A-Za-z0-9-]{10,}\b", re.I), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"\b(?:glpat-[A-Za-z0-9_-]{20,}|npm_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,})\b", re.I), "[REDACTED_PROVIDER_TOKEN]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    (re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?):\/\/[^\s]+", re.I), "[REDACTED_CONNECTION_STRING]"),
]

def _text(value: Any) -> str:
    value = str(value or "")[:MAX_TEXT]
    for pattern, replacement in _REDACTIONS:
        value = pattern.sub(replacement, value)
    return re.sub(r"\s+", " ", value).strip().lower()

def _fingerprint(repository: str, title: str, body: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", f"{title} {body}")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return hashlib.sha256(f"{repository.lower()}|{normalized}".encode()).hexdigest()[:24]

def _classify(text: str) -> tuple[str, str, str]:
    rules = (
        ("security", ("security", "credential", "secret leak", "unauthorized", "permission", "exploit")),
        ("data", ("data loss", "corrupt", "corruption", "migration", "deleted data", "privacy breach")),
        ("runtime", ("crash", "outage", "unavailable", "timeout", "does not start", "won't start")),
        ("integration", ("api", "webhook", "connector", "provider", "authentication", "oauth")),
        ("workflow", ("github actions", "workflow", "ci failure", "build failed", "deployment")),
        ("quality", ("regression", "slow", "performance", "accessibility", "test failed")),
        ("product", ("broken", "not working", "doesn't work", "does not work", "bug", "error")),
    )
    for family, terms in rules:
        if any(term in text for term in terms):
            severity = "sev0" if family == "security" or any(x in text for x in ("data loss", "corruption", "privacy breach")) else (
                "sev1" if any(x in text for x in ("outage", "unavailable", "crash", "cannot log in", "can't log in")) else "sev2")
            return family, severity, {"sev0":"P0","sev1":"P1","sev2":"P2"}[severity]
    return "unclassified", "sev3", "P3"

def _issue_url(issue: dict[str, Any], repository: str) -> str:
    url = str(issue.get("html_url") or issue.get("url") or "")
    parsed = urlparse(url)
    expected_path = f"/{repository}/issues/{issue.get('number')}"
    if (
        parsed.scheme != "https"
        or parsed.netloc != "github.com"
        or parsed.path != expected_path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("issue must include its exact canonical GitHub issue URL for its repository")
    if issue.get("pull_request"):
        raise ValueError("pull requests are not complaint issues")
    return url

def build_report(issues: list[dict[str, Any]], repository: str, generated_at: str = "") -> dict[str, Any]:
    if not isinstance(issues, list) or len(issues) > MAX_ISSUES:
        raise ValueError(f"issues must be an array containing at most {MAX_ISSUES} records")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("repository must be owner/name")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for issue in issues:
        if not isinstance(issue, dict) or issue.get("state", "open") != "open" or issue.get("pull_request"):
            continue
        number = issue.get("number")
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            continue
        title = _text(issue.get("title"))
        body = _text(issue.get("body"))
        raw_comments = issue.get("comments")
        comment_text = " ".join(
            _text(comment)
            for comment in raw_comments
            if isinstance(comment, str)
        ) if isinstance(raw_comments, list) else ""
        triggering_comment = _text(issue.get("triggering_comment"))
        triage_context = _text(" ".join((body, comment_text, triggering_comment)))
        fingerprint = _fingerprint(repository, title, body)
        family, severity, priority = _classify(f"{title} {triage_context}")
        raw_labels = issue.get("labels")
        labels = [
            str(label.get("name", ""))
            for label in raw_labels
            if isinstance(label, dict)
        ] if isinstance(raw_labels, list) else []
        grouped[fingerprint].append({
            "number": number, "url": _issue_url(issue, repository), "title": title[:240],
            "created_at": str(issue.get("created_at") or ""), "updated_at": str(issue.get("updated_at") or ""),
            "labels": [_text(label)[:80] for label in labels[:30]], "failure_family": family, "severity": severity, "priority": priority,
        })
    cases = []
    for fingerprint, sources in sorted(grouped.items()):
        sources.sort(key=lambda x: x["number"])
        first = sources[0]
        cases.append({
            "case_id": f"BC-{fingerprint}", "fingerprint": fingerprint, "repository": repository,
            "source_issues": sources, "source_count": len(sources), "failure_family": first["failure_family"],
            "severity": first["severity"], "priority": first["priority"],
            "primary_masterbot_id": COMPLAINT_MASTERBOT_ROUTES[first["failure_family"]][0],
            "collaborating_masterbot_ids": COMPLAINT_MASTERBOT_ROUTES[first["failure_family"]][1:],
            "lifecycle": "detected",
            "next_action": "reproduce_and_confirm_root_cause",
            "reproduction": {"status": "not_attempted", "evidence": []},
            "repair": {"status": "not_started", "pull_request": None, "commit_sha": None},
            "verification": {"targeted_regression": "not_run", "dependent_checks": "not_run", "live_verification": "not_run"},
            "training": {"eligible": False, "reason": "Untrusted complaint text requires privacy, rights, and human review."},
            "automatic_source_mutation_allowed": False, "issue_closure_allowed": False,
        })
    bootcamp_tasks = [{
        "task_id": case["case_id"], "repository": repository,
        "source_url": case["source_issues"][0]["url"], "source_issue": case["source_issues"][0]["url"],
        "source_title": case["source_issues"][0]["title"], "failure_family": case["failure_family"],
        "severity": case["severity"], "priority": case["priority"], "training_eligible": False,
        "rights_status": "REVIEW_REQUIRED",
        "learning_objective": "Reproduce and diagnose the user-reported defect with an isolated regression test.",
    } for case in cases]
    return {
        "schema": SCHEMA, "repository": repository, "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "case_count": len(cases), "source_issue_count": sum(c["source_count"] for c in cases),
        "deduplicated_count": sum(max(0, c["source_count"] - 1) for c in cases),
        "coverage": {"source": "GitHub open issues", "complete": True, "limit": MAX_ISSUES},
        "cases": cases,
        "bootcamp_learning_queue": {"schema": "dreamco.buddy.portfolio_bootcamp_queue.v1", "tasks": bootcamp_tasks},
        "truth_boundary": "Intake is not diagnosis, reproduction, repair, test pass, deployment, or production verification. Issue text is never executed.",
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--out", type=Path, default=Path("reports/buddy-complaint-operations.json"))
    parser.add_argument("--bootcamp-out", type=Path, default=Path("reports/buddy-complaint-learning-queue.json"))
    args = parser.parse_args()
    issues = json.loads(args.input.read_text(encoding="utf-8"))
    report = build_report(issues, args.repository)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.bootcamp_out.parent.mkdir(parents=True, exist_ok=True)
    args.bootcamp_out.write_text(json.dumps(report["bootcamp_learning_queue"], indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("repository", "case_count", "source_issue_count", "deduplicated_count")}, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
