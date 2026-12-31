"""Repository-wide implementation quality inventory and changed-code regression gate."""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
POLICY = "config/implementation-quality-allowlist.json"
CODE_SUFFIXES = {
    ".py",
    ".js",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
    ".swift",
    ".sh",
}
HIGH_PATTERNS = [
    (re.compile(r"\bNotImplementedError\b"), "explicit_not_implemented", "high"),
    (
        re.compile(
            r"\b(?:PLACEHOLDER|PLACEHOLDER_IMPLEMENTATION|STUB_IMPLEMENTATION|MOCK_IMPLEMENTATION)\b",
            re.IGNORECASE,
        ),
        "explicit_placeholder_marker",
        "high",
    ),
    (
        re.compile(
            r"\bTODO\s*:\s*(?:implement|replace|wire|connect|finish|complete)\b",
            re.IGNORECASE,
        ),
        "implementation_todo",
        "high",
    ),
    (
        re.compile(
            r"\b(?:coming soon|not implemented yet|implementation required)\b",
            re.IGNORECASE,
        ),
        "unfinished_implementation_marker",
        "high",
    ),
]
MEDIUM_PATTERN = re.compile(r"\b(?:TODO|FIXME|XXX)\b", re.IGNORECASE)


class QualityGateError(ValueError):
    pass


def _git_environment() -> dict[str, str]:
    """Avoid accidentally running a temporary-repo check against a parent checkout."""
    env = os.environ.copy()
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_PREFIX",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    ):
        env.pop(key, None)
    return env


def git_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
        env=_git_environment(),
    )
    return sorted(x for x in result.stdout.decode().split("\0") if x)


def changed_files(root: Path, base_ref: str) -> set[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMR", f"{base_ref}...HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        env=_git_environment(),
    )
    return {x.strip() for x in result.stdout.splitlines() if x.strip()}


def is_test(path: str) -> bool:
    return bool(
        re.search(
            r"(^|/)(tests?|__tests__)/|(^|/)[^/]*(test|spec)[^/]*\.(py|js|mjs|cjs|ts|tsx|jsx)$",
            path,
            re.IGNORECASE,
        )
    )


def is_generated(path: str) -> bool:
    parts = Path(path).parts
    return (
        any(
            path.startswith(prefix)
            for prefix in (
                "website/data/",
                "config/generated/",
                "reports/",
                "artifacts/",
                "build/",
                "dist/",
            )
        )
        or "node_modules" in parts
    )


def is_production_source(path: str) -> bool:
    return (
        not is_test(path)
        and not is_generated(path)
        and Path(path).suffix.lower() in CODE_SUFFIXES
    )


def load_allowlist(root: Path) -> list[dict[str, str]]:
    path = root / POLICY
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "dreamco.implementation_quality_allowlist.v1":
        raise QualityGateError("implementation quality allowlist schema mismatch")
    entries = payload.get("entries", [])
    if not isinstance(entries, list):
        raise QualityGateError("allowlist entries must be an array")
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or not entry.get("pattern")
            or not entry.get("reason")
        ):
            raise QualityGateError("each allowlist entry requires pattern and reason")
        if ("code" in entry or "source_line" in entry) and (
            not isinstance(entry.get("code"), str)
            or not entry["code"]
            or not isinstance(entry.get("source_line"), str)
            or not entry["source_line"].strip()
            or not isinstance(entry.get("line"), str)
            or not entry["line"].isdecimal()
            or int(entry["line"]) < 1
            or any(char in entry["pattern"] for char in "*?[")
        ):
            raise QualityGateError(
                "exact selectors require literal path, positive line, code and full source line"
            )
    return entries


def allowed(
    path: str,
    line: int,
    code: str,
    entries: list[dict[str, str]],
    *,
    source_line: str = "",
) -> bool:
    for row in entries:
        if not row.get("reason", "").strip():
            continue
        if "code" in row or "source_line" in row:
            if (
                path == row["pattern"]
                and row.get("line") == str(line)
                and row.get("code") == code
                and row.get("source_line") == source_line
            ):
                return True
        elif fnmatch.fnmatch(path, row["pattern"]) and (
            not row.get("line") or int(row["line"]) == line
        ):
            return True
    return False


def _decorator_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def scan_file(
    root: Path, relative: str, allowlist: list[dict[str, str]]
) -> list[dict[str, Any]]:
    path = root / relative
    if not path.is_file() or path.stat().st_size > 2_000_000:
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeError, OSError):
        return []
    findings = []
    test_file = is_test(relative)
    if not text.strip():
        marker_module = Path(relative).name == "__init__.py"
        findings.append(
            {
                "path": relative,
                "line": 1,
                "code": "empty_source_file",
                "severity": "info" if test_file or marker_module else "high",
                "excerpt": "",
            }
        )
    if Path(relative).suffix.lower() == ".py":
        try:
            tree = ast.parse(text, filename=relative)
        except SyntaxError as exc:
            findings.append(
                {
                    "path": relative,
                    "line": exc.lineno or 1,
                    "code": "python_syntax_error",
                    "severity": "high",
                    "excerpt": (exc.msg or "syntax error")[:200],
                }
            )
            tree = None
        if tree:
            for node in ast.walk(tree):
                if isinstance(node, ast.Raise) and node.exc is not None:
                    raised = (
                        node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                    )
                    raised_name = None
                    if isinstance(raised, ast.Name):
                        raised_name = raised.id
                    elif isinstance(raised, ast.Attribute):
                        raised_name = raised.attr
                    if raised_name == "NotImplementedError":
                        findings.append(
                            {
                                "path": relative,
                                "line": node.lineno,
                                "code": "explicit_not_implemented",
                                "severity": "info" if test_file else "high",
                                "excerpt": "raise NotImplementedError(...)",
                            }
                        )
                if (
                    isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and len(node.body) == 1
                    and isinstance(node.body[0], ast.Pass)
                ):
                    abstract = any(
                        _decorator_name(dec) == "abstractmethod"
                        for dec in node.decorator_list
                    )
                    if not abstract:
                        line = node.lineno
                        findings.append(
                            {
                                "path": relative,
                                "line": line,
                                "code": "pass_only_function",
                                "severity": "high" if not test_file else "info",
                                "excerpt": f"def {node.name}(...) contains only pass",
                            }
                        )
    source_lines = text.splitlines()
    for line_no, line in enumerate(source_lines, 1):
        # HTML's standard lowercase placeholder="..." input attribute is UI
        # hint text, not an unfinished-code marker.
        scan_line = re.sub(r"\bplaceholder\s*=", "input_hint=", line)
        # Likewise the Tailwind variant that styles such hints, e.g. "placeholder:text-muted".
        scan_line = re.sub(r"\bplaceholder:(?=[a-z]+-)", "input_hint:", scan_line)
        for pattern, code, severity in HIGH_PATTERNS:
            # Python string templates are data, not executable raises. Real
            # NotImplementedError raises are detected structurally via the AST.
            if (
                code == "explicit_not_implemented"
                and Path(relative).suffix.lower() == ".py"
            ):
                continue
            if pattern.search(scan_line):
                findings.append(
                    {
                        "path": relative,
                        "line": line_no,
                        "code": code,
                        "severity": "info" if test_file else severity,
                        "excerpt": line.strip()[:220],
                    }
                )
        if MEDIUM_PATTERN.search(scan_line) and not any(
            p.search(scan_line) for p, _, _ in HIGH_PATTERNS
        ):
            findings.append(
                {
                    "path": relative,
                    "line": line_no,
                    "code": "unfinished_work_marker",
                    "severity": "info" if test_file else "medium",
                    "excerpt": line.strip()[:220],
                }
            )
    return [
        item
        for item in findings
        if not allowed(
            relative,
            item["line"],
            item["code"],
            allowlist,
            source_line=(
                source_lines[item["line"] - 1]
                if 0 < item["line"] <= len(source_lines)
                else ""
            ),
        )
    ]


def run(root: Path, paths: list[str], scope: str, fail_on_high: bool) -> dict[str, Any]:
    allowlist = load_allowlist(root)
    scanned = [
        p
        for p in paths
        if Path(p).suffix.lower() in CODE_SUFFIXES and not is_generated(p)
    ]
    findings = []
    for relative in scanned:
        findings.extend(scan_file(root, relative, allowlist))
    counts = {
        level: sum(x["severity"] == level for x in findings)
        for level in ("high", "medium", "info")
    }
    gate_passed = not (fail_on_high and counts["high"])
    return {
        "schema": "dreamco.implementation_quality_gate.v1",
        "scope": scope,
        "files_scanned": len(scanned),
        "finding_counts": counts,
        "gate_passed": gate_passed,
        "findings": findings,
        "truth_boundary": "Static signals require human review; absence of findings does not prove correctness, runtime behavior, security, mastery or production readiness.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument(
        "--all", action="store_true", help="inventory every tracked source file"
    )
    parser.add_argument(
        "--changed-only", action="store_true", help="gate only changed source files"
    )
    parser.add_argument("--base-ref", default="origin/main")
    parser.add_argument("--fail-on-high", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    root = args.repo_root.resolve()
    try:
        if args.changed_only:
            paths, scope = (
                sorted(changed_files(root, args.base_ref)),
                f"changed:{args.base_ref}...HEAD",
            )
        else:
            paths, scope = git_files(root), "repository-wide"
        result = run(root, paths, scope, args.fail_on_high)
    except (
        OSError,
        subprocess.CalledProcessError,
        json.JSONDecodeError,
        QualityGateError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(result, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    summary = {k: v for k, v in result.items() if k != "findings"}
    summary["high_finding_locations"] = [
        {"path": x["path"], "line": x["line"], "code": x["code"]}
        for x in result["findings"]
        if x["severity"] == "high"
    ]
    print(json.dumps(summary, indent=2))
    return 0 if result["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
