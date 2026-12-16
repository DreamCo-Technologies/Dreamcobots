"""Hardened Docker command construction for untrusted arena submissions."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path


_IMAGE_ID = re.compile(r"^sha256:[0-9a-f]{64}$")
_CONTAINER_NAME = re.compile(r"^[a-zA-Z0-9_.-]{1,120}$")


class DockerSandbox:
    """Run one command in a digest-addressed, no-network, resource-limited container."""

    def __init__(self, image_id: str) -> None:
        if not _IMAGE_ID.fullmatch(image_id):
            raise ValueError("sandbox image must be an immutable sha256 image ID")
        self.image_id = image_id
        self.docker = shutil.which("docker")

    @property
    def available(self) -> bool:
        return self.docker is not None

    def build_command(self, command: list[str], workdir: Path, container_name: str) -> list[str]:
        if not self.available:
            raise RuntimeError("Docker CLI is unavailable")
        if not _CONTAINER_NAME.fullmatch(container_name):
            raise ValueError("invalid sandbox container name")
        workdir = workdir.resolve()
        workdir.chmod(0o777)
        mapped = [arg.replace(str(workdir), "/workspace") for arg in command]
        return [
            self.docker, "run", "--rm", "--init", "--interactive", "--name", container_name,
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true",
            "--pids-limit", "64",
            "--memory", "512m",
            "--memory-swap", "512m",
            "--cpus", "1",
            "--ulimit", "fsize=67108864:67108864",
            "--ulimit", "nofile=64:64",
            "--ulimit", "core=0:0",
            "--user", "10001:10001",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=64m",
            "--mount", f"type=bind,src={workdir},dst=/workspace",
            "--workdir", "/workspace",
            "--env", "HOME=/tmp",
            "--env", "PYTHONHASHSEED=0",
            "--env", "LANG=C.UTF-8",
            "--env", "LC_ALL=C.UTF-8",
            "--env", "TZ=UTC",
            "--env", "SWIFT_MODULECACHE_PATH=/tmp/swift-module-cache",
            "--env", "CLANG_MODULE_CACHE_PATH=/tmp/clang-module-cache",
            self.image_id,
            "/usr/bin/time", "-f", "DREAMCO_RSS_KB:%M",
            "/bin/bash", "-c",
            'ulimit -f 65536; exec 3> >(head -c 1048576); out_pid=$!; exec 4> >(head -c 1048576 >&2); err_pid=$!; "$@" >&3 2>&4; status=$?; exec 3>&- 4>&-; wait "$out_pid" "$err_pid"; exit "$status"',
            "arena-command",
            *mapped,
        ]

    def terminate(self, container_name: str) -> None:
        if not self.available or not _CONTAINER_NAME.fullmatch(container_name):
            return
        subprocess.run(
            [self.docker, "kill", container_name],
            text=True, capture_output=True, timeout=5, check=False,
        )
