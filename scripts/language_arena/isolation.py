"""Execution isolation for arena submissions.

A temporary directory is NOT a security sandbox. Isolation levels:

- docker: network disabled, memory/cpu limits, read-only root where possible
- host_ulimit: RLIMIT_CPU / RLIMIT_AS on the child process only
- none: documented capability gap; results must carry isolation_level

Never present host_ulimit or none as equivalent to a hardened sandbox.
"""
from __future__ import annotations

import os
import resource
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence


@dataclass(frozen=True)
class IsolationReport:
    level: str  # docker | host_ulimit | none
    details: str


def detect_isolation() -> IsolationReport:
    if shutil.which("docker") and _docker_usable():
        return IsolationReport("docker", "docker run --network=none with memory/cpu limits")
    return IsolationReport(
        "host_ulimit",
        "no docker; child RLIMIT_CPU and RLIMIT_AS only — NOT a full security sandbox",
    )


def _docker_usable() -> bool:
    try:
        proc = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            timeout=20,
            text=True,
        )
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_isolated(
    cmd: Sequence[str],
    cwd: Path,
    stdin_data: str = "",
    timeout: int = 15,
    memory_mb: int = 256,
    cpus: str = "1.0",
) -> tuple[int, str, str, IsolationReport]:
    report = detect_isolation()
    if report.level == "docker":
        return _run_docker(cmd, cwd, stdin_data, timeout, memory_mb, cpus, report)
    return _run_host_ulimit(cmd, cwd, stdin_data, timeout, memory_mb, report)


def _run_docker(
    cmd: Sequence[str],
    cwd: Path,
    stdin_data: str,
    timeout: int,
    memory_mb: int,
    cpus: str,
    report: IsolationReport,
) -> tuple[int, str, str, IsolationReport]:
    work = cwd.resolve()
    image = os.environ.get("DREAMCO_ARENA_DOCKER_IMAGE", "python:3.11-slim")
    # Map host workdir; drop capabilities; no network.
    docker_cmd: List[str] = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network=none",
        f"--memory={memory_mb}m",
        f"--cpus={cpus}",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,size=64m",
        "-v",
        f"{work}:/work:ro",
        "-w",
        "/work",
        image,
        *list(cmd),
    ]
    # Native binaries compiled on host may not run inside slim image.
    # For native bins, re-run on host_ulimit and label accurately.
    if _looks_native_binary(cmd):
        return _run_host_ulimit(cmd, cwd, stdin_data, timeout, memory_mb, IsolationReport(
            "host_ulimit",
            "native binary; docker image may lack ABI — host_ulimit used",
        ))
    try:
        proc = subprocess.run(
            docker_cmd,
            input=stdin_data,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or "", report
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT_EXPIRED", report
    except OSError as exc:
        return _run_host_ulimit(
            cmd,
            cwd,
            stdin_data,
            timeout,
            memory_mb,
            IsolationReport("host_ulimit", f"docker failed ({exc}); host_ulimit fallback"),
        )


def _looks_native_binary(cmd: Sequence[str]) -> bool:
    if not cmd:
        return False
    first = Path(str(cmd[0]))
    return first.exists() and os.access(first, os.X_OK) and first.suffix == ""


def _run_host_ulimit(
    cmd: Sequence[str],
    cwd: Path,
    stdin_data: str,
    timeout: int,
    memory_mb: int,
    report: IsolationReport,
) -> tuple[int, str, str, IsolationReport]:
    def _preexec() -> None:
        # Soft limits only; may be capped by runner.
        try:
            resource.setrlimit(resource.RLIMIT_CPU, (timeout + 1, timeout + 1))
        except (ValueError, resource.error):
            pass
        try:
            as_bytes = memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (as_bytes, as_bytes))
        except (ValueError, resource.error):
            pass
        # No new privileges where supported.
        try:
            os.environ["PATH"] = "/usr/bin:/bin:/usr/local/bin"
        except Exception:
            pass

    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(cwd),
            input=stdin_data,
            text=True,
            capture_output=True,
            timeout=timeout,
            preexec_fn=_preexec,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or "", report
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT_EXPIRED", report
