"""Test a commit in a private copy, and push it only if every check passes.

This is how Buddy ships its own work: the caller's files are never touched, the
exact commit tested is the exact commit pushed, only ``buddy/`` branches can be
written, nothing is force-pushed, and a person must approve each push.

The private copy is not a security sandbox. Run only code you already trust;
use ``buddy.builder.isolated_capability_executor`` for untrusted candidates.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

BRANCH = re.compile(r"buddy/[a-z0-9][a-z0-9._-]{0,80}")
KEEP_ENV = ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "PATHEXT")
Approve = Callable[[dict[str, Any], str], bool]


class ChangeRefused(RuntimeError):
    """The change was not pushed. The message says why."""


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
        timeout=600,
    )
    if result.returncode:
        raise ChangeRefused(f"git {args[0]} failed: {result.stderr.strip()[-500:]}")
    return result.stdout.strip()


def verify(
    repo: str | Path, ref: str, checks: Sequence[Sequence[str]], *, timeout: int = 1800
) -> dict[str, Any]:
    """Run every check on a clean checkout of ``ref`` and return a receipt."""
    root = Path(repo).resolve()
    if not checks or any(not check for check in checks):
        raise ValueError("At least one check is required")
    commit = _git(
        root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"
    )
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="buddy-change-") as work:
        copy, home = Path(work) / "copy", Path(work) / "home"
        home.mkdir()
        # Checks never inherit tokens or keys from the caller.
        env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
        env.update(HOME=str(home), PYTHONDONTWRITEBYTECODE="1", CI="true")
        _git(root, "worktree", "add", "--detach", str(copy), commit)
        try:
            for check in checks:
                started = time.monotonic()
                try:
                    done = subprocess.run(
                        list(check),
                        cwd=copy,
                        env=env,
                        text=True,
                        errors="replace",
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        check=False,
                        timeout=timeout,
                    )
                    code, output = done.returncode, done.stdout
                except subprocess.TimeoutExpired:
                    code, output = None, f"Timed out after {timeout} seconds."
                except OSError as exc:
                    code, output = None, f"Could not start: {type(exc).__name__}."
                results.append(
                    {
                        "command": shlex.join(check),
                        "exit_code": code,
                        "seconds": round(time.monotonic() - started, 2),
                        "output_tail": output[-2000:],
                    }
                )
            changed = _git(copy, "status", "--porcelain").splitlines()
            moved = _git(copy, "rev-parse", "HEAD") != commit
        finally:
            _git(root, "worktree", "remove", "--force", str(copy))
    return {
        "schema": "dreamco.buddy_verified_change.v1",
        "commit": commit,
        "checks": results,
        "files_changed_by_checks": changed[:50],
        "passed": all(r["exit_code"] == 0 for r in results)
        and not changed
        and not moved,
    }


def ship(
    repo: str | Path,
    ref: str,
    checks: Sequence[Sequence[str]],
    branch: str,
    approve: Approve,
    *,
    remote: str = "origin",
    timeout: int = 1800,
) -> dict[str, Any]:
    """Verify, ask a person, then push that exact commit to a ``buddy/`` branch."""
    if (
        not BRANCH.fullmatch(branch)
        or ".." in branch
        or branch.endswith((".", ".lock"))
    ):
        raise ChangeRefused("Buddy can only push to a buddy/ branch.")
    receipt = verify(repo, ref, checks, timeout=timeout)
    if not receipt["passed"]:
        raise ChangeRefused("The checks did not pass, so nothing was pushed.")
    if approve(receipt, branch) is not True:
        raise ChangeRefused("The push was not approved.")
    _git(
        Path(repo).resolve(), "push", remote, f"{receipt['commit']}:refs/heads/{branch}"
    )
    return {**receipt, "pushed_to": branch}


def _ask(receipt: dict[str, Any], branch: str) -> bool:
    if not sys.stdin.isatty():
        return False
    short = receipt["commit"][:8]
    return (
        input(f"Every check passed. Type {short} to push it to {branch}: ").strip()
        == short
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument(
        "--check", action="append", required=True, help="repeat for more checks"
    )
    parser.add_argument(
        "--push", metavar="BRANCH", help="a buddy/ branch; asks before pushing"
    )
    args = parser.parse_args()
    checks = [shlex.split(check) for check in args.check]
    try:
        receipt = (
            ship(".", args.ref, checks, args.push, _ask)
            if args.push
            else verify(".", args.ref, checks)
        )
    except ChangeRefused as exc:
        print(json.dumps({"passed": False, "reason": str(exc)}))
        return 1
    print(json.dumps(receipt, indent=2))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
