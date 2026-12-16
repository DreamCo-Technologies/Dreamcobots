from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.arena_sandbox import DockerSandbox


def test_docker_command_uses_valid_writable_bind_mount_and_isolation(tmp_path: Path):
    image_id = "sha256:" + "a" * 64
    with patch("scripts.arena_sandbox.shutil.which", return_value="/usr/bin/docker"):
        sandbox = DockerSandbox(image_id)
        command = sandbox.build_command(
            ["python3", str(tmp_path / "solution.py")],
            tmp_path,
            "dreamco-arena-test",
        )

    mount_index = command.index("--mount") + 1
    mount = command[mount_index]
    assert mount == f"type=bind,src={tmp_path.resolve()},dst=/workspace"
    assert ",rw" not in mount
    assert "--interactive" in command
    assert "--network" in command and command[command.index("--network") + 1] == "none"
    assert "--read-only" in command
    assert command[command.index("--cap-drop") + 1] == "ALL"
    assert command[command.index("--user") + 1] == "10001:10001"
    assert command[command.index("--memory") + 1] == "512m"
    assert command[command.index("--memory-swap") + 1] == "512m"
    assert command[command.index("--ulimit") + 1] == "fsize=67108864:67108864"
    assert command[command.index("--cpus") + 1] == "1"
    assert command[command.index("--pids-limit") + 1] == "64"
    assert "/workspace/solution.py" in command
    assert image_id in command
    wrapper = command[command.index("-c") + 1]
    assert "ulimit -f 65536" in wrapper


def test_docker_sandbox_rejects_mutable_or_invalid_image_ids():
    with pytest.raises(ValueError, match="immutable sha256"):
        DockerSandbox("swift:latest")


def test_docker_sandbox_rejects_invalid_container_names(tmp_path: Path):
    with patch("scripts.arena_sandbox.shutil.which", return_value="/usr/bin/docker"):
        sandbox = DockerSandbox("sha256:" + "b" * 64)
        with pytest.raises(ValueError, match="container name"):
            sandbox.build_command(["python3", "solution.py"], tmp_path, "bad name")
