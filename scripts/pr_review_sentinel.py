#!/usr/bin/env python3
"""Read-only DreamCo PR policy sentinel; never executes PR code."""
from __future__ import annotations
import argparse, json, os, re, subprocess
from pathlib import Path
from typing import Any

CONVENTIONAL = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-zA-Z0-9._/-]+\))?!?: .+")
ISSUE_CLOSER = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)\b", re.I)
LEAK_PATTERNS = (
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{20,}\b")),
)
FORBIDDEN_PATHS = (
    re.compile(r"(^|/)\.env$", re.I),
    re.compile(r"\.(?:pem|p12|pfx|key)$", re.I),
    re.compile(r"(^|/)(?:id_rsa|id_ed25519|credentials\.json|service-account\.json)$", re.I),
    re.compile(r"(^|/)(?:secrets?\.(?:json|ya?ml)|.*\.secret)$", re.I),
)
SAFE_EXAMPLES = {".env.example", ".env.sample", ".env.template"}

def run(command: list[str]) -> str:
    result = subprocess.run(command, text=True, errors="replace", capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}\n{(result.stderr or result.stdout)[-1200:]}")
    return result.stdout

def title_findings(title: str) -> list[str]:
    return [] if CONVENTIONAL.fullmatch(title.strip()) else ["PR title must follow Conventional Commits, for example feat(router): add safe routing check."]

def path_findings(paths: list[str]) -> list[str]:
    findings = []
    for path in paths:
        normalized = path.replace("\\", "/")
        if normalized in SAFE_EXAMPLES:
            continue
        if any(pattern.search(normalized) for pattern in FORBIDDEN_PATHS):
            findings.append(f"Forbidden sensitive file path: {normalized}")
    return findings

def redact(text: str) -> str:
    """Titles and paths are published in the report, so anything token-shaped in them is removed."""
    for label, pattern in LEAK_PATTERNS:
        text = pattern.sub(f"[redacted {label}]", text)
    return text

def leak_findings(diff_text: str) -> list[str]:
    """Name each kind of credential seen in the diff. The matched text itself is never returned."""
    return [f"Potential {label} detected in PR diff. Rotate it if genuine; the value is not reproduced."
            for label, pattern in LEAK_PATTERNS if pattern.search(diff_text)]

def linked_issue_numbers(body: str) -> list[int]:
    return sorted({int(number) for number in ISSUE_CLOSER.findall(body or "")})

def gh_json(endpoint: str) -> Any:
    return json.loads(run(["gh", "api", endpoint]))

def inspect_pr(event: dict[str, Any]) -> dict[str, Any]:
    pr = event.get("pull_request") or {}
    number = pr.get("number") or event.get("number")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    if not repository or not number:
        raise ValueError("Expected pull_request event and GITHUB_REPOSITORY.")
    # The checkout is GitHub's merge commit, whose first parent is the base branch. Reading it
    # locally keeps this check independent of the API rate limit and of the API's diff size limit.
    fields = [field for field in run(["git", "diff", "--no-renames", "--name-status", "-z", "HEAD^1", "HEAD"]).split("\0") if field]
    changes = list(zip(fields[1::2], fields[0::2]))
    paths = [path for path, _ in changes]
    diff_text = run(["git", "diff", "--no-renames", "--no-ext-diff", "--text", "HEAD^1", "HEAD"])
    # Only additions count: a pull request that removes a leaked key must not be blocked for it.
    kept = [path for path, status in changes if status != "D"]
    added = "\n".join(line[1:] for line in diff_text.splitlines() if line.startswith("+"))
    title, body = str(pr.get("title") or ""), str(pr.get("body") or "")
    issue_results = []
    for issue_number in linked_issue_numbers(body):
        try:
            linked = gh_json(f"repos/{repository}/issues/{issue_number}")
            issue_results.append({"number": issue_number, "exists": True, "state": linked.get("state", "unknown")})
        except (RuntimeError, ValueError, json.JSONDecodeError):
            issue_results.append({"number": issue_number, "exists": False, "state": "unavailable"})
    findings = [redact(item) for item in title_findings(title) + path_findings(kept) + leak_findings(added + "\n" + title)]
    return {
        "schema": "dreamco.pr_sentinel.v1", "repository": repository, "pr_number": int(number),
        "title": redact(title), "head_sha": (pr.get("head") or {}).get("sha"),
        "base_branch": (pr.get("base") or {}).get("ref"), "changed_files": [redact(path) for path in paths],
        "linked_issues": issue_results, "findings": findings,
        "policy_status": "FAIL" if findings else "PASS",
        "test_status": "DELEGATED_TO_REPOSITORY_REQUIRED_CHECKS",
        "truth_boundary": "This sentinel does not execute PR code or certify tests, complete secret coverage, model mastery, or production readiness."
    }

def render(report: dict[str, Any]) -> str:
    lines = ["## DreamCo PR Sentinel", "", f"- PR: #{report['pr_number']} — {report['title']}",
             f"- Policy result: {report['policy_status']}", f"- Test status: {report['test_status']}",
             f"- Changed files inspected: {len(report['changed_files'])}", "", "### Findings"]
    lines.extend([f"- {item}" for item in report["findings"]] or ["- No blocking policy findings."])
    lines.extend(["", "### Linked issues"])
    lines.extend([f"- #{item['number']}: {'found' if item['exists'] else 'not verified'} ({item['state']})"
                  for item in report["linked_issues"]] or ["- No explicit closing issue reference found; advisory only."])
    lines.extend(["", report["truth_boundary"]])
    return "\n".join(lines) + "\n"

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event-file", default=os.environ.get("GITHUB_EVENT_PATH"))
    parser.add_argument("--output-dir", default="artifacts/pr-sentinel")
    args = parser.parse_args()
    if not args.event_file:
        parser.error("--event-file or GITHUB_EVENT_PATH is required")
    event = json.loads(Path(args.event_file).read_text(encoding="utf-8"))
    report = inspect_pr(event)
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (output / "report.md").write_text(render(report), encoding="utf-8")
    print(render(report))
    return 1 if report["policy_status"] == "FAIL" else 0

if __name__ == "__main__":
    raise SystemExit(main())
