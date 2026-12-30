from __future__ import annotations

"""Daily, fail-closed capability audit for the DreamCo Media Studio package.

This runner reports only checks it actually executes. A passing CPU contract suite
is not evidence that optional GPU models, consent flows, or production integrations
are available or production-ready.
"""

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = REPO_ROOT / "media_studio"
TEST_ROOT = PACKAGE_ROOT / "tests"
EVIDENCE_ROOT = REPO_ROOT / "evidence" / "daily"
EXCLUDED_PARTS = {".git", ".venv", "venv", "__pycache__", "build", "dist"}


_NOT_IMPLEMENTED_EXCEPTION = "NotImplemented" + "Error"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_for_placeholders(root: Path) -> list[dict[str, Any]]:
    """Find empty production functions without treating Protocol declarations as implementations."""
    violations: list[dict[str, Any]] = []
    if not root.is_dir():
        return [{"path": str(root), "line": 0, "rule": "missing_package_root"}]

    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if any(
            part in EXCLUDED_PARTS or part.lower() in {"tests", "test"}
            for part in relative.parts
        ):
            continue
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
        except (OSError, UnicodeError, SyntaxError) as exc:
            violations.append(
                {
                    "path": str(path.relative_to(REPO_ROOT)),
                    "line": getattr(exc, "lineno", 0) or 0,
                    "rule": "source_unreadable_or_invalid_python",
                    "detail": str(exc),
                }
            )
            continue

        parents: dict[ast.AST, ast.AST] = {}
        for parent in ast.walk(tree):
            for child in ast.iter_child_nodes(parent):
                parents[child] = parent

        protocol_names = {"Protocol"}
        typing_modules = {"typing"}
        for statement in tree.body:
            if isinstance(statement, ast.ImportFrom) and statement.module in {
                "typing",
                "typing_extensions",
            }:
                for alias in statement.names:
                    if alias.name == "Protocol":
                        protocol_names.add(alias.asname or alias.name)
            elif isinstance(statement, ast.Import):
                for alias in statement.names:
                    if alias.name == "typing":
                        typing_modules.add(alias.asname or alias.name)

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            owner = parents.get(node)
            is_protocol_method = False
            if isinstance(owner, ast.ClassDef):
                for base in owner.bases:
                    if (
                        isinstance(base, ast.Name)
                        and base.id in protocol_names
                        or (
                            isinstance(base, ast.Attribute)
                            and base.attr == "Protocol"
                            and isinstance(base.value, ast.Name)
                            and base.value.id in typing_modules
                        )
                    ):
                        is_protocol_method = True

            body = node.body
            if (
                not is_protocol_method
                and len(body) == 1
                and (
                    isinstance(body[0], ast.Pass)
                    or (
                        isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)
                        and body[0].value.value is Ellipsis
                    )
                )
            ):
                violations.append(
                    {
                        "path": str(path.relative_to(REPO_ROOT)),
                        "line": node.lineno,
                        "rule": "empty_function_body",
                        "function": node.name,
                    }
                )
            for child in ast.walk(node):
                if isinstance(child, ast.Raise) and child.exc is not None:
                    raised = (
                        child.exc.func if isinstance(child.exc, ast.Call) else child.exc
                    )
                    name = (
                        raised.id
                        if isinstance(raised, ast.Name)
                        else (raised.attr if isinstance(raised, ast.Attribute) else "")
                    )
                    if name == _NOT_IMPLEMENTED_EXCEPTION:
                        violations.append(
                            {
                                "path": str(path.relative_to(REPO_ROOT)),
                                "line": child.lineno,
                                "rule": "not_implemented_raise",
                                "function": node.name,
                            }
                        )
    return violations


def media_test_environment() -> dict[str, str]:
    """Resolve the standalone Studio packages before unrelated repository namespaces."""
    env = os.environ.copy()
    paths = [str(PACKAGE_ROOT), str(REPO_ROOT)]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    return env


def run_command(
    command: list[str],
    cwd: Path,
    output_path: Path,
    *,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    try:
        proc = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=1800,
        )
        output_path.write_text(
            proc.stdout + "\n--- STDERR ---\n" + proc.stderr, encoding="utf-8"
        )
        return {
            "status": "passed" if proc.returncode == 0 else "failed",
            "exit_code": proc.returncode,
            "duration_seconds": round(time.monotonic() - started, 3),
            "command": command,
            "log": str(output_path.relative_to(REPO_ROOT)),
        }
    except subprocess.TimeoutExpired as exc:
        output_path.write_text(
            (exc.stdout or "") + "\nCOMMAND TIMED OUT\n" + (exc.stderr or ""),
            encoding="utf-8",
        )
        return {
            "status": "failed",
            "exit_code": None,
            "duration_seconds": round(time.monotonic() - started, 3),
            "command": command,
            "log": str(output_path.relative_to(REPO_ROOT)),
            "error": "timeout_after_1800_seconds",
        }
    except OSError as exc:
        output_path.write_text(str(exc), encoding="utf-8")
        return {
            "status": "failed",
            "exit_code": None,
            "duration_seconds": round(time.monotonic() - started, 3),
            "command": command,
            "log": str(output_path.relative_to(REPO_ROOT)),
            "error": str(exc),
        }


def main() -> int:
    timestamp = time.strftime("%Y-%m-%dT%H-%M-%SZ", time.gmtime())
    evidence_dir = EVIDENCE_ROOT / timestamp
    evidence_dir.mkdir(parents=True, exist_ok=False)

    ast_violations = scan_for_placeholders(PACKAGE_ROOT)
    checks: dict[str, Any] = {
        "ast_placeholder_scan": {
            "status": "failed" if ast_violations else "passed",
            "violations": ast_violations,
            "files_scanned": sum(
                1
                for p in PACKAGE_ROOT.rglob("*.py")
                if not any(x in EXCLUDED_PARTS for x in p.parts)
                and "tests" not in p.parts
            ),
        }
    }

    if not TEST_ROOT.is_dir():
        checks["pytest_contract_suite"] = {
            "status": "failed",
            "error": f"test directory missing: {TEST_ROOT}",
        }
    else:
        junit = evidence_dir / "pytest-junit.xml"
        checks["pytest_contract_suite"] = run_command(
            [
                sys.executable,
                "-m",
                "pytest",
                str(TEST_ROOT),
                "-q",
                f"--junitxml={junit}",
            ],
            REPO_ROOT,
            evidence_dir / "pytest.log",
            env=media_test_environment(),
        )
        if junit.exists():
            checks["pytest_contract_suite"]["junit_sha256"] = sha256_file(junit)

    # Inventory only: availability is reported, never misrepresented as a passing test.
    tools = ["ffmpeg", "ffprobe", "ruff", "mypy", "pip-audit", "gitleaks"]
    checks["tool_inventory"] = {
        name: {
            "status": "available" if shutil.which(name) else "not_available",
            "path": shutil.which(name),
        }
        for name in tools
    }

    required = ["ast_placeholder_scan", "pytest_contract_suite"]
    failed = [name for name in required if checks[name]["status"] != "passed"]
    summary = {
        "schema_version": 1,
        "timestamp_utc": timestamp,
        "repository": os.environ.get("GITHUB_REPOSITORY", "local"),
        "commit": os.environ.get("GITHUB_SHA"),
        "status": "failed" if failed else "passed_for_executed_checks",
        "production_ready": False,
        "owner_approval_required": True,
        "scope_note": (
            "This run covers the AST empty-implementation scan and the Media Studio CPU contract "
            "suite only. Unimplemented checklist items, external services, model weights, "
            "GPU inference, consent enforcement, and production readiness are not implied."
        ),
        "required_checks": checks,
        "failed_required_checks": failed,
    }
    summary_path = evidence_dir / "audit-summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    manifest = []
    for path in sorted(evidence_dir.iterdir()):
        if path.is_file() and path.name != "evidence-manifest.json":
            manifest.append(
                {
                    "path": path.name,
                    "size_bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                }
            )
    (evidence_dir / "evidence-manifest.json").write_text(
        json.dumps({"algorithm": "sha256", "files": manifest}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
