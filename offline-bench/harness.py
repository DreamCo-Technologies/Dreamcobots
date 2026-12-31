"""Trusted-local, zero-dependency repository readiness and performance runner.

This is not an untrusted-code sandbox or production certification. Execute only
reviewed local commands. Network isolation is separately verified or reported
as unavailable; no cloud services, installs, or credentials are used by this tool.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "dreamco.offline_repo_benchmark.v1"
ENV_KEYS = (
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "TMPDIR",
    "TEMP",
    "VIRTUAL_ENV",
    "CARGO_HOME",
    "RUSTUP_HOME",
    "SDKROOT",
    "DEVELOPER_DIR",
    "PKG_CONFIG_PATH",
    "CC",
    "CXX",
    "CMAKE_PREFIX_PATH",
    "LANG",
    "LC_ALL",
    "SYSTEMROOT",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha_json(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def digest_file(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def offline_env():
    result = {key: os.environ[key] for key in ENV_KEYS if key in os.environ}
    result.update(
        OFFLINE_MODE="1",
        CARGO_NET_OFFLINE="true",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        PIP_NO_INDEX="1",
        GIT_TERMINAL_PROMPT="0",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONHASHSEED="0",
        TZ="UTC",
    )
    return result


def select_guard(env):
    """Require an available OS policy; Linux verifies a distinct net namespace."""
    if sys.platform.startswith("linux") and shutil.which("unshare"):
        prefix = [
            shutil.which("unshare"),
            "--user",
            "--map-current-user",
            "--net",
            "--",
        ]
        probe = [
            sys.executable,
            "-c",
            "import os;print(os.readlink('/proc/self/ns/net'))",
        ]
        try:
            outer = os.readlink("/proc/self/ns/net")
            result = subprocess.run(
                prefix + probe,
                env=env,
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if (
                result.returncode == 0
                and result.stdout.strip().startswith("net:[")
                and result.stdout.strip() != outer
            ):
                return prefix, "linux_network_namespace"
        except (OSError, subprocess.SubprocessError):
            pass
    if sys.platform == "darwin" and shutil.which("sandbox-exec"):
        prefix = [
            shutil.which("sandbox-exec"),
            "-p",
            "(version 1)(allow default)(deny network*)",
        ]
        try:
            result = subprocess.run(
                prefix + ["/usr/bin/true"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=5,
            )
            if result.returncode == 0:
                return prefix, "macos_sandbox_deny_network"
        except (OSError, subprocess.SubprocessError):
            pass
    return [], "unverified"


def command(value):
    if (
        not isinstance(value, list)
        or not value
        or not all(
            isinstance(part, str) and part and "\x00" not in part for part in value
        )
    ):
        raise ValueError("commands must be nonempty argv arrays")
    return value


def finite_number(value, name, minimum, maximum):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not minimum <= value <= maximum
    ):
        raise ValueError(f"invalid {name}")
    return value


def positive_int(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"invalid {name}")
    return value


def validate_config(cfg):
    if not isinstance(cfg, dict):
        raise TypeError("configuration must be an object")
    finite_number(
        cfg.get("regression_threshold_pct", 10), "regression threshold", 0, 1000
    )
    positive_int(cfg.get("default_runs", 5), "run count", 1, 100)
    positive_int(cfg.get("warmup_runs", 2), "warmup count", 0, 100)
    finite_number(cfg.get("timeout_seconds", 300), "timeout", 0.01, 3600)
    repos = cfg.get("repos")
    if not isinstance(repos, list) or not repos:
        raise ValueError("at least one repository/tool target is required")
    seen = set()
    for repo in repos:
        if (
            not isinstance(repo, dict)
            or not isinstance(repo.get("name"), str)
            or not repo["name"].strip()
            or repo["name"] in seen
        ):
            raise ValueError("target names must be nonempty and unique")
        seen.add(repo["name"])
        if not isinstance(repo.get("path"), str) or not repo["path"]:
            raise ValueError("target path is required")
        checks = repo.get("checks")
        if not isinstance(checks, list) or not checks:
            raise ValueError("target must declare checks")
        check_names = set()
        phases = set()
        for check in checks:
            if not isinstance(check, dict) or check.get("phase") not in (
                "readiness",
                "build",
                "test",
            ):
                raise ValueError("invalid check phase")
            if (
                not isinstance(check.get("name"), str)
                or not check["name"]
                or check["name"] in check_names
            ):
                raise ValueError("check names must be nonempty and unique per target")
            check_names.add(check["name"])
            phases.add(check["phase"])
            command(check.get("cmd"))
        if "readiness" not in phases or "test" not in phases:
            raise ValueError("readiness and test checks are required")
        workloads = repo.get("workloads")
        if not isinstance(workloads, list) or not workloads:
            raise ValueError("at least one workload is required per target")
        names = set()
        for work in workloads:
            if (
                not isinstance(work, dict)
                or not isinstance(work.get("name"), str)
                or not work["name"]
                or work["name"] in names
            ):
                raise ValueError(
                    "workload names must be nonempty and unique per target"
                )
            names.add(work["name"])
            command(work.get("cmd"))
            positive_int(work.get("expected_exit", 0), "expected exit", 0, 255)
            if work.get("stdin_path") is not None and not isinstance(
                work["stdin_path"], str
            ):
                raise ValueError("stdin_path must be a path string")
    return cfg


def run_once(argv, cwd, env, prefix, timeout, stdin_path=None, fingerprint=False):
    """Per-command POSIX wait4 accounting, never cumulative RUSAGE_CHILDREN maxrss."""
    exe = argv[0]
    if not (
        shutil.which(exe, path=env.get("PATH"))
        if "/" not in exe
        else (cwd / exe).is_file() and os.access(cwd / exe, os.X_OK)
    ):
        return {"status": "MISSING_TOOL", "exit_code": None}
    try:
        with (
            stdin_path.open("rb") if stdin_path is not None else nullcontext(None)
        ) as input_handle:
            if fingerprint:
                with tempfile.TemporaryFile() as output_handle:
                    return _execute(
                        argv, cwd, env, prefix, timeout, input_handle, output_handle
                    )
            return _execute(argv, cwd, env, prefix, timeout, input_handle, None)
    except OSError:
        return {"status": "EXEC_ERROR", "exit_code": None}


def _execute(argv, cwd, env, prefix, timeout, input_handle, output_handle):
    start = time.perf_counter()
    process = None
    try:
        process = subprocess.Popen(
            prefix + argv,
            cwd=cwd,
            env=env,
            stdin=input_handle or subprocess.DEVNULL,
            stdout=output_handle or subprocess.DEVNULL,
            stderr=output_handle or subprocess.DEVNULL,
            start_new_session=True,
        )
        usage = None
        timed_out = False
        if hasattr(os, "wait4"):
            while True:
                pid, status, usage = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    process.returncode = os.waitstatus_to_exitcode(status)
                    break
                if time.perf_counter() - start >= timeout:
                    timed_out = True
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    _, status, usage = os.wait4(process.pid, 0)
                    process.returncode = os.waitstatus_to_exitcode(status)
                    break
                time.sleep(0.001)
        else:
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()
        raw = usage.ru_maxrss if usage is not None else None
        rss = (
            raw
            if sys.platform == "darwin"
            else (
                raw * 1024
                if (raw is not None and sys.platform.startswith("linux"))
                else None
            )
        )
        result = {
            "status": "TIMEOUT" if timed_out else "EXECUTED",
            "exit_code": process.returncode,
            "wall_ms": (time.perf_counter() - start) * 1000,
            "cpu_ms": (
                (usage.ru_utime + usage.ru_stime) * 1000 if usage is not None else None
            ),
            "peak_rss_bytes": rss,
        }
        if output_handle:
            output_handle.seek(0)
            result["output_sha256"] = hashlib.file_digest(
                output_handle, "sha256"
            ).hexdigest()
        return result
    finally:
        if process is not None and process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()


def git_state(cwd, env, prefix):
    """No local paths or raw git status returned; dirty snapshots are not baselines."""
    try:
        commands = [["git", "rev-parse", "HEAD"], ["git", "status", "--porcelain"]]
        results = [
            subprocess.run(
                prefix + cmd,
                cwd=cwd,
                env=env,
                capture_output=True,
                timeout=10,
                check=False,
            )
            for cmd in commands
        ]
        if any(result.returncode for result in results):
            return {"revision": None, "state": "UNAVAILABLE"}
        revision = results[0].stdout.decode("ascii").strip()
        return {
            "revision": revision,
            "state": "DIRTY" if results[1].stdout else "CLEAN",
        }
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return {"revision": None, "state": "UNAVAILABLE"}


def summarize(samples):
    walls = sorted(sample["wall_ms"] for sample in samples)
    cpus = [sample["cpu_ms"] for sample in samples]
    memory = [sample["peak_rss_bytes"] for sample in samples]
    return {
        "wall_median_ms": statistics.median(walls),
        "wall_p95_ms": walls[math.ceil(0.95 * len(walls)) - 1],
        "wall_min_ms": walls[0],
        "wall_max_ms": walls[-1],
        "cpu_median_ms": (
            statistics.median(cpus) if all(x is not None for x in cpus) else None
        ),
        "peak_rss_bytes": max(memory) if all(x is not None for x in memory) else None,
    }


def benchmark(work, cwd, config_dir, env, prefix, timeout, warmup, runs, tool_identity):
    row = {"name": work["name"], "status": "PASS", "runs": runs, "warmup_runs": warmup}
    stdin_path = (
        (config_dir / work["stdin_path"]).resolve() if work.get("stdin_path") else None
    )
    if stdin_path is not None and not stdin_path.is_file():
        return row | {"status": "MISSING_INPUT"}
    row["workload_identity"] = sha_json(
        {
            "argv": work["cmd"],
            "expected_exit": work.get("expected_exit", 0),
            "stdin_sha256": digest_file(stdin_path) if stdin_path else None,
            "warmups": warmup,
            "runs": runs,
            "toolchain": tool_identity,
        }
    )
    samples = []
    for idx in range(warmup + runs):
        sample = run_once(work["cmd"], cwd, env, prefix, timeout, stdin_path)
        if sample["status"] != "EXECUTED":
            return row | {"status": sample["status"], "failed_sample": idx + 1}
        if sample["exit_code"] != work.get("expected_exit", 0):
            return row | {
                "status": "FAIL",
                "failed_sample": idx + 1,
                "exit_code": sample["exit_code"],
            }
        if idx >= warmup:
            samples.append(sample)
    return row | summarize(samples)


def compare(report, baseline, threshold):
    """No cross-host/guard/workload comparisons, no silently passing missing baseline data."""
    prior = (
        {}
        if baseline is None
        else {
            (repo["name"], work["name"]): work
            for repo in baseline["repos"]
            for work in repo["workloads"]
            if work["status"] == "PASS"
        }
    )
    compatible = baseline is not None and report["environment"] == baseline.get(
        "environment"
    )
    for repo in report["repos"]:
        for work in repo["workloads"]:
            old = prior.get((repo["name"], work["name"]))
            if work["status"] != "PASS":
                work["comparison"] = "NOT_APPLICABLE"
            elif baseline is None:
                work["comparison"] = "NO_BASELINE"
            elif (
                not compatible
                or not old
                or old.get("workload_identity") != work["workload_identity"]
                or not isinstance(old.get("wall_median_ms"), (float, int))
                or not math.isfinite(old["wall_median_ms"])
                or old["wall_median_ms"] <= 0
            ):
                work["comparison"] = "INCOMPARABLE"
            else:
                delta = (work["wall_median_ms"] / old["wall_median_ms"] - 1) * 100
                work.update(
                    delta_pct=delta,
                    comparison="REGRESSION" if delta > threshold else "PASS",
                )


def run_report(cfg, config_dir, args):
    env = offline_env()
    if os.name != "posix":
        return {
            "schema": SCHEMA,
            "timestamp": datetime.now(UTC).isoformat(),
            "status": "BLOCKED_UNSUPPORTED_HOST",
            "environment": {},
            "repos": [],
        }
    prefix, guard = select_guard(env)
    if guard == "unverified" and not args.allow_unisolated:
        return {
            "schema": SCHEMA,
            "timestamp": datetime.now(UTC).isoformat(),
            "status": "BLOCKED_NETWORK_GUARD",
            "environment": {"network_guard": guard},
            "repos": [],
        }
    report = {
        "schema": SCHEMA,
        "timestamp": datetime.now(UTC).isoformat(),
        "environment": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "label": args.environment_id,
            "network_guard": guard,
        },
        "metric_scope": "wall includes launch/guard overhead; POSIX child-accounted CPU and peak RSS, not whole process-tree peak",
        "truth_boundary": "local trusted checkout checks/workloads only, not end-to-end production certification",
        "repos": [],
    }
    timeout = cfg.get("timeout_seconds", 300)
    for repo in cfg["repos"]:
        if args.repo and repo["name"] not in args.repo:
            continue
        cwd = (config_dir / repo["path"]).resolve()
        row = {
            "name": repo["name"],
            "language": repo.get("language", "tool"),
            "checks": [],
            "workloads": [],
        }
        report["repos"].append(row)
        if not cwd.is_dir():
            row["status"] = "MISSING_PATH"
            continue
        before = git_state(cwd, env, prefix)
        row["source_before"] = before
        failed, skipped, identities = False, False, []
        for check in repo["checks"]:
            phase = check["phase"]
            result = {"step": check["name"], "phase": phase}
            if (phase == "build" and args.skip_build) or (
                phase == "test" and args.skip_tests
            ):
                result["status"] = "SKIP"
                skipped = True
            elif failed:
                result["status"] = "BLOCKED_PREREQUISITE"
            else:
                sample = run_once(
                    check["cmd"],
                    cwd,
                    env,
                    prefix,
                    timeout,
                    fingerprint=(phase == "readiness"),
                )
                result.update(sample)
                if sample["status"] == "EXECUTED":
                    result["status"] = "PASS" if sample["exit_code"] == 0 else "FAIL"
                if result["status"] != "PASS":
                    failed = True
                if phase == "readiness" and result["status"] == "PASS":
                    identities.append(
                        {"cmd": check["cmd"], "output": result["output_sha256"]}
                    )
            row["checks"].append(result)
        identity = sha_json(identities)
        checks_failed = failed
        for work in repo["workloads"]:
            result = (
                {"name": work["name"], "status": "BLOCKED_PREREQUISITE"}
                if checks_failed
                else benchmark(
                    work,
                    cwd,
                    config_dir,
                    env,
                    prefix,
                    timeout,
                    cfg.get("warmup_runs", 2),
                    cfg.get("default_runs", 5),
                    identity,
                )
            )
            row["workloads"].append(result)
            if result["status"] != "PASS":
                failed = True
        after = git_state(cwd, env, prefix)
        row["source_after"] = after
        row["status"] = "FAIL" if failed else "INCOMPLETE" if skipped else "PASS"
        if before != after:
            row["status"] = "SOURCE_CHANGED"
    report["status"] = (
        "INCOMPLETE_UNVERIFIED_NETWORK"
        if guard == "unverified"
        else (
            "PASS"
            if report["repos"]
            and all(row["status"] == "PASS" for row in report["repos"])
            else "FAIL"
        )
    )
    return report


def write_json_atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(json.dumps(value, indent=2, allow_nan=False) + "\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=Path(__file__).with_name("targets.json")
    )
    parser.add_argument(
        "--reports-dir", type=Path, default=Path(__file__).with_name("reports")
    )
    parser.add_argument(
        "--environment-id",
        required=True,
        help="nonsecret stable machine/runner profile label",
    )
    parser.add_argument(
        "--trusted-local",
        action="store_true",
        help="acknowledge reviewed commands and local checkout access",
    )
    parser.add_argument(
        "--allow-unisolated",
        action="store_true",
        help="diagnostic only; never certifies offline",
    )
    parser.add_argument("--save-baseline", action="store_true")
    parser.add_argument("--repo", action="append")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--skip-tests", action="store_true")
    args = parser.parse_args(argv)
    if not args.trusted_local:
        parser.error(
            "review config and pass --trusted-local; untrusted code requires the Arena sandbox"
        )
    try:
        cfg = validate_config(json.loads(args.config.read_text(encoding="utf-8")))
        if args.repo and set(args.repo) - {row["name"] for row in cfg["repos"]}:
            raise ValueError("unknown target selection")
        baseline_path = args.reports_dir / "baseline.json"
        baseline = (
            json.loads(baseline_path.read_text()) if baseline_path.exists() else None
        )
        if baseline is not None and (
            baseline.get("schema") != SCHEMA or baseline.get("status") != "PASS"
        ):
            raise ValueError("invalid baseline schema or status")
        report = run_report(cfg, args.config.resolve().parent, args)
        compare(report, baseline, cfg.get("regression_threshold_pct", 10))
        bad = [
            work
            for repo in report["repos"]
            for work in repo["workloads"]
            if work.get("comparison") in ("REGRESSION", "INCOMPARABLE")
        ]
        if report["status"] == "PASS" and bad:
            report["status"] = "REGRESSION_OR_INCOMPARABLE"
        if args.save_baseline:
            clean = all(
                row.get("source_before", {}).get("state") == "CLEAN"
                and row.get("source_after", {}).get("state") == "CLEAN"
                for row in report["repos"]
            )
            if report["status"] != "PASS" or args.repo or not clean:
                report["baseline_saved"] = False
                if report["status"] == "PASS":
                    report["status"] = "BASELINE_NOT_SAVED"
            else:
                write_json_atomic(baseline_path, report)
                report["baseline_saved"] = True
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        path = args.reports_dir / f"run-{stamp}-{uuid.uuid4().hex[:8]}.json"
        write_json_atomic(path, report)
        print(f"{report['status']}: {path}")
        return 0 if report["status"] == "PASS" else 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        # Error type only: file paths/command output may include sensitive values.
        print(f"INVALID_OR_UNAVAILABLE_INPUT: {type(error).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
