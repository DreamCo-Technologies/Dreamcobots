#!/usr/bin/env python3
"""Deterministic, evidence-backed PR review; no external model or write token."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SECRET_PATTERNS = (
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("OpenAI-style token", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("xAI-style token", re.compile(r"\bxai-[A-Za-z0-9_-]{24,}\b")),
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
)
PROTECTED_PREFIXES = (".github/workflows/", ".github/actions/", "migrations/", "secrets/", "keys/")
PROTECTED_EXACT = {
    "scripts/verify_build_state.py",
    "scripts/buddy_self_healer.py",
    "tools/buddy_safe_repair.py",
    "tools/pr_recovery_engine.py",
    "config/model-fleet-120-registry.json",
}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    severity: str
    rule: str
    message: str
    evidence_sha256: str


def git(root: Path, *argv: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *argv],
        text=True, capture_output=True, check=False, shell=False,
    )
    if proc.returncode:
        raise RuntimeError((proc.stderr or proc.stdout)[-2000:])
    return proc.stdout


def protected_path(path: str) -> bool:
    return path in PROTECTED_EXACT or any(path.startswith(prefix) for prefix in PROTECTED_PREFIXES)


def finding(path: str, line: int, severity: str, rule: str, message: str, evidence: str) -> Finding:
    return Finding(path, line, severity, rule, message, hashlib.sha256(evidence.encode("utf-8")).hexdigest())


def audit_python(path: str, content: str) -> list[Finding]:
    findings: list[Finding] = []
    try:
        tree = ast.parse(content, filename=path)
    except SyntaxError as exc:
        return [finding(path, exc.lineno or 1, "BLOCKING", "python.syntax", exc.msg, content)]
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(finding(path, node.lineno, "WARNING", "python.bare_except",
                                    "Bare except catches process-control exceptions; catch a specific exception.", "except:"))
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
                findings.append(finding(path, node.lineno, "WARNING", "python.dynamic_execution",
                                        f"Dynamic {node.func.id} execution needs an explicit trust-boundary review.", node.func.id))
            if isinstance(node.func, ast.Attribute) and node.func.attr in {"Popen", "run", "call"}:
                if any(keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True
                       for keyword in node.keywords):
                    findings.append(finding(path, node.lineno, "BLOCKING", "python.shell_true",
                                            "subprocess shell=True creates command-injection risk; use argv with shell=False.", "shell=True"))
    return findings


def audit_content(path: str, content: str) -> list[Finding]:
    findings: list[Finding] = []
    if protected_path(path):
        findings.append(finding(path, 1, "BLOCKING", "policy.protected_path",
                                "Protected workflow, verification, identity, or fleet-contract path changed.", path))
    for line_no, line in enumerate(content.splitlines(), 1):
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if match:
                findings.append(finding(path, line_no, "BLOCKING", "security.secret_pattern",
                                        f"Potential {label} detected. The matching value is intentionally not reproduced.", match.group(0)))
    if path.endswith(".py"):
        findings.extend(audit_python(path, content))
    return findings


def review_diff(root: Path, base: str, head: str) -> dict[str, Any]:
    changed = [item for item in git(root, "diff", "--name-only", f"{base}...{head}").splitlines() if item]
    findings: list[Finding] = []
    file_summaries: list[dict[str, Any]] = []
    for path in changed:
        if path.startswith("/") or ".." in Path(path).parts:
            findings.append(finding(path, 1, "BLOCKING", "path.invalid", "Diff contains an unsafe path.", path))
            continue
        content = git(root, "show", f"{head}:{path}")
        file_summaries.append({
            "path": path,
            "lines": len(content.splitlines()),
            "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        })
        findings.extend(audit_content(path, content))
    blocking = sum(item.severity == "BLOCKING" for item in findings)
    warnings = sum(item.severity == "WARNING" for item in findings)
    return {
        "schema": "dreamco.buddy_pr_review.v1",
        "base": base,
        "head": head,
        "changed_files": file_summaries,
        "findings": [asdict(item) for item in findings],
        "summary": {
            "files_changed": len(changed),
            "findings": len(findings),
            "blocking": blocking,
            "warnings": warnings,
            "decision": "BLOCKED" if blocking else ("REVIEW_REQUIRED" if warnings else "DETERMINISTIC_CHECKS_CLEAR"),
        },
        "limitations": [
            "This is deterministic static analysis, not a complete security audit or proof of correctness.",
            "No external LLM, GitHub review comment, approval, merge, or repair action was performed.",
            "Line-anchored GitHub review comments require separate diff-position validation and a write-authorized publisher.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Buddy deterministic PR review")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--output")
    args = parser.parse_args()
    report = review_diff(Path(args.repo).resolve(), args.base, args.head)
    encoded = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return 1 if report["summary"]["blocking"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
