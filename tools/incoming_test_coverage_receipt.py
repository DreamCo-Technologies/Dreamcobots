"""Record exact incoming Git source coverage and scoped test outcomes.

This supplements the existing Repository Test Matrix, not a new verification
runner. A complete file inventory and passing named steps are not per-feature,
native parity, or production certification evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path, PurePosixPath

if __package__:
    from .offline_component_lab import capture_component_lab
else:
    from offline_component_lab import capture_component_lab

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "dreamco.incoming_test_coverage.v1"
SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
OUTCOMES = {
    "success",
    "failure",
    "cancelled",
    "skipped",
    "unavailable",
    "not_applicable",
    "pending",
}
JOB_OUTCOMES = {"success", "failure", "cancelled", "skipped", "unavailable"}
STEP_NAMES = (
    "offline_harness_contract",
    "documentation_source_check",
    "python_dependency_install_and_check",
    "npm_locked_install",
    "actions_health",
    "universal_verification",
)
TOOLS = (
    "git",
    "python3",
    "node",
    "npm",
    "cc",
    "c++",
    "cmake",
    "ctest",
    "cargo",
    "rustc",
    "swift",
    "swiftc",
    "docker",
    "unshare",
    "sandbox-exec",
    "actionlint",
)
DEPENDENCIES = {
    "package.json",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "bun.lockb",
    "pyproject.toml",
    "uv.lock",
    "poetry.lock",
    "pipfile",
    "pipfile.lock",
    "cargo.toml",
    "cargo.lock",
    "package.swift",
    "package.resolved",
    "go.mod",
    "go.sum",
    "gemfile",
    "gemfile.lock",
    "composer.json",
    "composer.lock",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "gradle.lockfile",
}
TOOL_CONFIG = {
    "makefile",
    "cmakelists.txt",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    ".python-version",
    ".node-version",
    ".tool-versions",
    "rust-toolchain.toml",
    "rust-toolchain",
    "setup.cfg",
    "tox.ini",
    "ruff.toml",
    ".ruff.toml",
}
SENSITIVE_PATH = re.compile(
    r"(?:^|[./_-])(?:private|credentials?|secrets?|vault|memory|"
    r"customer[s]?|holdouts?|personal)(?:$|[./_-])|"
    r"github_pat_[A-Za-z0-9_]{16,}|gh[pousr]_[A-Za-z0-9_]{16,}|"
    r"(?:sk|rk)_live_[A-Za-z0-9]{16,}",
    re.IGNORECASE,
)
GATES = {
    "dependency_manifest": (
        "Dependency Review",
        "Release Supply Chain Evidence",
        "Repository Test Matrix",
    ),
    "workflow": ("Actions Health", "Dependency Review", "Repository Test Matrix"),
    "toolchain_configuration": ("Repository Test Matrix", "Actions Health"),
    "tool_or_script": ("Code Trust Gate", "Repository Test Matrix"),
    "tests": ("Repository Test Matrix",),
    "source": ("Code Trust Gate", "DreamCo Safe Formatter", "Repository Test Matrix"),
    "documentation": ("Repository Documentation Catalog", "Repository Test Matrix"),
    "configuration": ("Repository Test Matrix",),
    "other_review_required": ("Repository Test Matrix", "manual path-specific review"),
}


def canonical(payload):
    return (
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
        + "\n"
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, timeout=60
    ).stdout


def exact_commit(root, value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("missing or malformed exact commit SHA")
    actual = (
        git(root, "rev-parse", "--verify", value + "^{commit}").decode("ascii").strip()
    )
    if actual != value:
        raise ValueError("commit identity mismatch")
    return actual


def head(root, expected, *, require_clean):
    actual = git(root, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    if exact_commit(root, expected) != actual:
        raise ValueError("checked-out HEAD does not match expected event HEAD")
    clean = not bool(git(root, "status", "--porcelain", "--untracked-files=no"))
    if require_clean and not clean:
        raise ValueError("tracked source is dirty")
    return clean


def category(path):
    p = path.casefold()
    name = PurePosixPath(p).name
    if (
        p.startswith(".github/workflows/") and name.endswith((".yml", ".yaml"))
    ) or p == ".github/dependabot.yml":
        return "workflow"
    if (
        name in DEPENDENCIES
        or re.fullmatch(r"requirements[^/]*\.txt", name)
        or name.endswith((".csproj", ".fsproj", ".vbproj", ".nuspec", ".sln"))
    ):
        return "dependency_manifest"
    if name in TOOL_CONFIG or name.startswith("dockerfile."):
        return "toolchain_configuration"
    if name.endswith((".md", ".mdx")):
        return "documentation"
    if p.startswith("tests/") or "/tests/" in p or name.startswith("test_"):
        return "tests"
    if p.startswith(("tools/", "scripts/", "offline-bench/", ".github/agents/")):
        return "tool_or_script"
    if p.startswith(("config/", "schemas/")) or name.endswith(
        (".json", ".yaml", ".yml", ".toml")
    ):
        return "configuration"
    if name.endswith(
        (
            ".py",
            ".js",
            ".mjs",
            ".cjs",
            ".ts",
            ".tsx",
            ".rs",
            ".c",
            ".h",
            ".cpp",
            ".hpp",
            ".swift",
            ".html",
            ".css",
            ".sql",
            ".sh",
        )
    ):
        return "source"
    return "other_review_required"


def display_path(path):
    if (
        re.fullmatch(r"[A-Za-z0-9_./-]+", path)
        and not SENSITIVE_PATH.search(path)
        and not any(
            part in ("..", ".") or part.startswith(".env")
            for part in PurePosixPath(path).parts
        )
    ):
        return path
    return None


def record(path, status, before, after, old_mode, new_mode):
    kind = category(path)
    return {
        "path": display_path(path),
        "path_sha256": digest(path.encode("utf-8", "surrogateescape")),
        "category": kind,
        "change_status": status,
        "before_git_object": before,
        "after_git_object": after,
        "before_mode": old_mode,
        "after_mode": new_mode,
        "expected_verification_lanes": list(GATES[kind]),
        "per_path_execution_verified": False,
    }


def read_diff(root, compare_base, expected):
    # No rename heuristics: incoming renames account for both removed/added paths.
    fields = git(
        root,
        "diff",
        "--raw",
        "--no-renames",
        "-z",
        "--abbrev=64",
        compare_base,
        expected,
        "--",
    ).split(b"\0")
    if fields[-1] != b"" or len(fields[:-1]) % 2:
        raise ValueError("invalid NUL-delimited Git diff")
    records = []
    for header, raw_path in zip(fields[:-1:2], fields[1:-1:2], strict=True):
        old_mode, new_mode, before, after, status = (
            header.decode("ascii").removeprefix(":").split()
        )
        if (
            not SHA.fullmatch(before)
            or not SHA.fullmatch(after)
            or status not in {"A", "D", "M", "T"}
        ):
            raise ValueError("unknown Git diff object or status")
        records.append(
            record(
                raw_path.decode("utf-8", "surrogateescape"),
                status,
                before,
                after,
                old_mode,
                new_mode,
            )
        )
    return records


def read_tree(root, expected):
    records = []
    for entry in git(root, "ls-tree", "-r", "-z", expected).split(b"\0"):
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        mode, _kind, oid = header.decode("ascii").split()
        if not SHA.fullmatch(oid):
            raise ValueError("unknown Git tree object")
        records.append(
            record(
                raw_path.decode("utf-8", "surrogateescape"),
                "SNAPSHOT",
                None,
                oid,
                None,
                mode,
            )
        )
    return records


def tool_status():
    """Availability only: no install, subprocess tool invocation, or credential access."""
    return [
        {
            "tool": tool,
            "state": "present_on_path" if shutil.which(tool) else "unavailable",
            "execution_verified": False,
        }
        for tool in TOOLS
    ]


def network_guard_status():
    # Import the same offline contract as the actual local harness; no duplicated guard.
    import importlib.util

    path = ROOT / "offline-bench/harness.py"
    spec = importlib.util.spec_from_file_location("dreamco_offline_harness", path)
    if spec is None or spec.loader is None:
        raise ValueError("offline harness unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _prefix, status = module.select_guard(module.offline_env())
    return status


def capture(root, expected, event, base):
    if event not in {"pull_request", "push", "schedule", "workflow_dispatch", "local"}:
        raise ValueError("unsupported source event")
    clean = head(root, expected, require_clean=True)
    base_commit = compare_base = None
    if event == "pull_request":
        base_commit = exact_commit(root, base)
        compare_base = (
            git(root, "merge-base", base_commit, expected).decode("ascii").strip()
        )
        exact_commit(root, compare_base)
        scope = "pull_request_merge_base_diff"
        rows = read_diff(root, compare_base, expected)
    elif event == "push" and base not in {"0" * 40, "0" * 64}:
        base_commit = exact_commit(root, base)
        compare_base = base_commit
        scope = "push_exact_predecessor_diff"
        rows = read_diff(root, compare_base, expected)
    elif event == "local" and base:
        base_commit = exact_commit(root, base)
        compare_base = base_commit
        scope = "local_exact_base_diff"
        rows = read_diff(root, compare_base, expected)
    else:
        if event == "push" and not base:
            raise ValueError("push predecessor unavailable")
        scope = "full_tracked_snapshot"
        rows = read_tree(root, expected)
    hashes = [row["path_sha256"] for row in rows]
    if len(set(hashes)) != len(hashes):
        raise ValueError("duplicate path identity")
    counts = Counter(row["category"] for row in rows)
    governed_required = scope == "full_tracked_snapshot" or any(
        row["category"] != "documentation" for row in rows
    )
    if scope == "full_tracked_snapshot":
        plan = "full_snapshot"
    elif governed_required:
        plan = "governed_incoming"
    elif rows:
        plan = "targeted_documentation"
    else:
        plan = "targeted_empty_diff"
    if not governed_required:
        universal_mode = "not_applicable"
    elif event in {"schedule", "workflow_dispatch"}:
        universal_mode = "full"
    elif event in {"pull_request", "push"}:
        universal_mode = "ci"
    else:
        universal_mode = "local_scope"
    coverage_identity = {
        "source_commit": expected,
        "event_base_commit": base_commit,
        "comparison_base_commit": compare_base,
        "coverage_scope": scope,
        "paths": rows,
    }
    inventory = {
        "event": event,
        "expected_head": expected,
        "source_commit": expected,
        "planned_universal_verification_mode": universal_mode,
        "verification_plan": plan,
        "governed_required": governed_required,
        "source_coverage_sha256": digest(canonical(coverage_identity)),
        "event_base_commit": base_commit,
        "comparison_base_commit": compare_base,
        "coverage_scope": scope,
        "tracked_source_clean_before_tests": clean,
        "path_count": len(rows),
        "category_counts": dict(sorted(counts.items())),
        "manual_review_path_count": counts["other_review_required"],
        "withheld_path_count": sum(row["path"] is None for row in rows),
        "paths": rows,
        "tool_availability": tool_status(),
        "offline_network_guard_probe": network_guard_status(),
    }
    lab = capture_component_lab(root, expected, rows)
    return {
        "schema": SCHEMA,
        "component_lab": lab,
        "component_lab_sha256": digest(canonical(lab)),
        "inventory_status": "complete",
        "inventory": inventory,
        "inventory_sha256": digest(canonical(inventory)),
        "test_outcomes": {key: "unavailable" for key in STEP_NAMES},
        "status": "inventory_only_not_tested",
        "job_status": "unavailable",
        "native_repository_parity_verified": False,
        "production_ready": False,
        "truth_boundary": "Expected lanes are not run evidence. Scoped observed step outcomes do not prove every changed path or native repository executed.",
    }


def finalize(root, payload, expected, outcomes, job_status, stage="governed"):
    if payload.get("schema") != SCHEMA or payload.get("inventory_status") != "complete":
        raise ValueError("valid complete incoming inventory required")
    inventory = payload["inventory"]
    if digest(canonical(inventory)) != payload.get("inventory_sha256"):
        raise ValueError("incoming inventory digest mismatch")
    if inventory["source_commit"] != expected or inventory["expected_head"] != expected:
        raise ValueError("receipt source does not match event head")
    lab = payload.get("component_lab")
    if (
        not isinstance(lab, dict)
        or lab.get("revision") != expected
        or digest(canonical(lab)) != payload.get("component_lab_sha256")
    ):
        raise ValueError("component lab receipt digest or revision mismatch")
    after_clean = head(root, expected, require_clean=False)
    if (
        set(outcomes) != set(STEP_NAMES)
        or any(value not in OUTCOMES for value in outcomes.values())
        or job_status not in JOB_OUTCOMES
        or stage not in {"admission", "governed"}
    ):
        raise ValueError("unknown test outcome")
    governed = inventory["governed_required"]
    docs_required = inventory["verification_plan"] == "targeted_documentation"
    if stage == "admission":
        own_steps = {"offline_harness_contract", "documentation_source_check"}
        if any(
            outcomes[key] != "unavailable" for key in STEP_NAMES if key not in own_steps
        ):
            raise ValueError("admission may record only its own scoped checks")
        if not docs_required:
            outcomes["documentation_source_check"] = "not_applicable"
        passed = (
            outcomes["offline_harness_contract"] == "success"
            and job_status == "success"
            and (
                not docs_required or outcomes["documentation_source_check"] == "success"
            )
        )
        if governed and passed:
            fill = "pending"
        elif not governed:
            fill = "not_applicable"
        else:
            fill = "unavailable"
        outcomes = {
            key: outcomes[key] if key in own_steps else fill for key in STEP_NAMES
        }
        status = (
            (
                "admission_contract_passed_governed_pending"
                if governed
                else "targeted_contract_passed_governed_not_applicable"
            )
            if passed
            else "admission_contract_not_passed"
        )
    else:
        governed_outcomes = {
            key: value
            for key, value in outcomes.items()
            if key != "documentation_source_check"
        }
        if not governed or any(
            value in {"pending", "not_applicable"}
            for value in governed_outcomes.values()
        ):
            raise ValueError("governed receipt requires applicable observed outcomes")
        outcomes["documentation_source_check"] = "not_applicable"
        all_pass = (
            all(value == "success" for value in governed_outcomes.values())
            and job_status == "success"
        )
        status = (
            "scoped_named_steps_passed"
            if all_pass
            else "scoped_named_steps_not_all_passed"
        )
    return payload | {
        "test_outcomes": outcomes,
        "job_status": job_status,
        "stage": stage,
        "tracked_source_clean_after_tests": after_clean,
        "status": status,
        "native_repository_parity_verified": False,
        "production_ready": False,
    }


def atomic_write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        out.write(canonical(value))
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "tmp/dreamco-verification/incoming-test-coverage.json",
    )
    mode = parser.add_subparsers(dest="mode", required=True)
    inventory = mode.add_parser("capture")
    inventory.add_argument("--expected-head", required=True)
    inventory.add_argument("--event", required=True)
    inventory.add_argument("--base-sha", default="")
    inventory.add_argument("--github-output", type=Path)
    inventory.add_argument("--expected-coverage-sha256")
    completed = mode.add_parser("finalize")
    completed.add_argument("--expected-head", required=True)
    completed.add_argument("--job-status", default="unavailable")
    completed.add_argument(
        "--stage", choices=("admission", "governed"), default="governed"
    )
    for name in STEP_NAMES:
        completed.add_argument("--" + name.replace("_", "-"), default="unavailable")
    args = parser.parse_args(argv)
    try:
        if args.mode == "capture":
            result = capture(
                args.repo_root, args.expected_head, args.event, args.base_sha
            )
            summary = result["inventory"]
            if (
                args.expected_coverage_sha256 is not None
                and summary["source_coverage_sha256"] != args.expected_coverage_sha256
            ):
                raise ValueError("governed source coverage does not match admission")
        else:
            result = finalize(
                args.repo_root,
                json.loads(args.output.read_bytes()),
                args.expected_head,
                {name: getattr(args, name) or "unavailable" for name in STEP_NAMES},
                args.job_status or "unavailable",
                args.stage,
            )
        atomic_write(args.output, result)
        if args.mode == "capture" and args.github_output is not None:
            with args.github_output.open("a", encoding="utf-8") as output:
                output.write(
                    f"governed={'true' if summary['governed_required'] else 'false'}\n"
                )
                output.write(f"coverage_sha256={summary['source_coverage_sha256']}\n")
                output.write(
                    f"documentation={'true' if summary['verification_plan'] == 'targeted_documentation' else 'false'}\n"
                )
        print(
            json.dumps(
                {
                    "status": result["status"],
                    "source_commit": result["inventory"]["source_commit"],
                    "path_count": result["inventory"]["path_count"],
                }
            )
        )
        return 0
    except (
        ValueError,
        OSError,
        UnicodeError,
        subprocess.SubprocessError,
        KeyError,
        TypeError,
        AttributeError,
        ImportError,
    ) as exc:
        # Preserve an explicit non-pass capture receipt. No raw exception or paths are published.
        if args.mode == "capture":
            atomic_write(
                args.output,
                {
                    "schema": SCHEMA,
                    "inventory_status": "incomplete",
                    "status": "blocked_inventory",
                    "reason_type": type(exc).__name__,
                    "production_ready": False,
                    "native_repository_parity_verified": False,
                },
            )
        print("Incoming test coverage could not be verified.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
