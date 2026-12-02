#!/usr/bin/env python3
"""Run the focused Media Studio CAP-11 checks and emit inspectable evidence.

The evidence manifest is a SHA-256 integrity manifest, not a signature. GitHub
Actions separately attests the evidence files using GitHub artifact attestations.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = ROOT / "evidence" / f"cap11-{stamp}"
    out_dir.mkdir(parents=True, exist_ok=False)
    checks: dict[str, dict] = {}

    server_dir = ROOT / "media_studio" / "server"
    ast_violations = []
    syntax_errors = []
    for source in sorted(server_dir.rglob("*.py")):
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            for node in ast.walk(tree):
                if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
                    if isinstance(node.exc.func, ast.Name) and node.exc.func.id == "NotImplementedError":
                        ast_violations.append(f"{source.relative_to(ROOT)}:{node.lineno}:NotImplementedError")
        except (OSError, SyntaxError) as exc:
            syntax_errors.append(f"{source.relative_to(ROOT)}:{exc}")
    checks["server_ast"] = {
        "status": "PASSED" if not ast_violations and not syntax_errors else "FAILED",
        "not_implemented_errors": ast_violations,
        "syntax_errors": syntax_errors,
    }

    compile_result = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", str(server_dir)],
        cwd=ROOT, text=True, capture_output=True,
    )
    checks["compileall"] = {
        "status": "PASSED" if compile_result.returncode == 0 else "FAILED",
        "return_code": compile_result.returncode,
        "stderr": compile_result.stderr[-8000:],
    }

    test_result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "media_studio/tests",
         f"--junitxml={out_dir / 'junit.xml'}"],
        cwd=ROOT, text=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    test_log = out_dir / "pytest.log"
    test_log.write_text(
        "$ python -m pytest -q media_studio/tests\n\n"
        + test_result.stdout + "\n" + test_result.stderr,
        encoding="utf-8",
    )
    checks["pytest"] = {
        "status": "PASSED" if test_result.returncode == 0 else "FAILED",
        "return_code": test_result.returncode,
        "stdout_tail": test_result.stdout[-12000:],
        "stderr_tail": test_result.stderr[-12000:],
    }

    lockfile = ROOT / "models" / "weights_lock.json"
    verifier = ROOT / "scripts" / "fetch_and_verify_weights.py"
    if lockfile.exists():
        if not verifier.is_file():
            checks["model_weights"] = {
                "status": "FAILED",
                "reason": "weights_lock_exists_but_trusted_verifier_script_is_missing",
            }
        else:
            verify = subprocess.run(
                [sys.executable, str(verifier), "--verify-only", "--lockfile", str(lockfile)],
                cwd=ROOT, text=True, capture_output=True,
            )
            checks["model_weights"] = {
                "status": "PASSED" if verify.returncode == 0 else "FAILED",
                "return_code": verify.returncode,
                "stdout_tail": verify.stdout[-8000:],
                "stderr_tail": verify.stderr[-8000:],
            }
    else:
        checks["model_weights"] = {
            "status": "NOT_EVALUATED",
            "reason": "no_checkpoint_lockfile_present_on_runner",
        }

    required_ok = all(
        checks[name]["status"] == "PASSED"
        for name in ("server_ast", "compileall", "pytest")
    ) and checks["model_weights"]["status"] != "FAILED"
    summary = {
        "schema_version": 1,
        "status": "PASSED" if required_ok else "FAILED",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "repository": os.getenv("GITHUB_REPOSITORY"),
        "commit": os.getenv("GITHUB_SHA"),
        "workflow_run_id": os.getenv("GITHUB_RUN_ID"),
        "checks": checks,
        "limitations": [
            "A passing run does not establish production model quality or production readiness.",
            "The current API is consent-only; biometric enrollment, generation, and MP4 export are disabled.",
            "A SHA-256 manifest is not a digital signature; the workflow creates a separate GitHub artifact attestation.",
            "Model weights are NOT_EVALUATED when no lockfile is present.",
        ],
    }
    summary_path = out_dir / "audit_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {}
    for path in sorted(out_dir.rglob("*")):
        if path.is_file() and path.name != "sha256_manifest.json":
            manifest[str(path.relative_to(ROOT))] = sha256(path)
    (out_dir / "sha256_manifest.json").write_text(
        json.dumps({"algorithm": "sha256", "files": manifest}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"evidence_dir": str(out_dir.relative_to(ROOT)), "status": summary["status"]}, indent=2))
    return 0 if required_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
