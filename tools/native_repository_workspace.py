"""Materialize and verify exact independent native Git clones inside Dreamcobots.

Only explicit owner-selected local Git object stores or explicit first-party
HTTPS fetches are used. The pinned native source is never committed here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PIN_PATH = ROOT / "config/native-repository-clone-pins.json"
SCHEMA = "dreamco.native_repository_clone_pins.v1"
NAMES = {
    "c": "dreamco-c-embedded",
    "cpp": "dreamco-cpp-inference",
    "rust": "dreamco-rust-runtime",
    "swift": "dreamco-swift-platform",
}
GIT = [
    "git",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "credential.helper=",
    "-c",
    "protocol.ext.allow=never",
    "-c",
    "protocol.file.allow=always",
]
TOOL_CHECKS = {
    "c": "command -v cmake >/dev/null && command -v ctest >/dev/null && command -v cc >/dev/null",
    "cpp": "command -v cmake >/dev/null && command -v ctest >/dev/null && command -v c++ >/dev/null",
    "rust": "command -v cargo >/dev/null && command -v rustc >/dev/null",
    "swift": "command -v swift >/dev/null",
}
COMMANDS = {
    "c": "cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --parallel 2 && ctest --test-dir build --output-on-failure",
    "cpp": "cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --parallel 2 && ctest --test-dir build --output-on-failure",
    "rust": "cargo test --offline",
    "swift": "swift test",
}


def git_env() -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", ""),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
    }


def git(path: Path, *args: str, timeout: int = 60) -> bytes:
    result = subprocess.run(
        [*GIT, "-C", str(path), *args],
        env=git_env(),
        capture_output=True,
        check=True,
        timeout=timeout,
    )
    return result.stdout


def safe_relative(value: str) -> PurePosixPath:
    if not isinstance(value, str) or "\\" in value:
        raise ValueError("unsafe native tree path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or any(part in (".", "..") or part.casefold() == ".git" for part in path.parts)
        or str(path) != value
    ):
        raise ValueError("unsafe native tree path")
    return path


def check_sha(value: Any, size: int) -> bool:
    return (
        isinstance(value, str)
        and re.fullmatch(f"[0-9a-f]{{{size}}}", value) is not None
    )


def read_pins(path: Path = PIN_PATH) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("repositories")
    if payload.get("schema") != SCHEMA or not isinstance(rows, list) or len(rows) != 4:
        raise ValueError("expected four pinned native repositories")
    seen: set[str] = set()
    for row in rows:
        lang = row.get("language")
        if lang not in NAMES or lang in seen:
            raise ValueError("unknown or duplicate language")
        seen.add(lang)
        name = NAMES[lang]
        if (
            row.get("repository") != f"DreamCo-Technologies/{name}"
            or row.get("url") != f"https://github.com/DreamCo-Technologies/{name}.git"
            or row.get("path") != f".buddy-local/native-repositories/{lang}"
            or not check_sha(row.get("commit"), 40)
            or not check_sha(row.get("tree"), 40)
        ):
            raise ValueError("invalid first-party repository pin")
        files = row.get("files")
        if not isinstance(files, list) or not 0 < len(files) <= 1000:
            raise ValueError("invalid tracked file manifest")
        paths = set()
        for entry in files:
            rel = str(safe_relative(entry["path"]))
            if (
                rel in paths
                or entry.get("mode") not in ("100644", "100755")
                or not check_sha(entry.get("git_blob"), 40)
                or not check_sha(entry.get("sha256"), 64)
                or type(entry.get("size")) is not int
                or not 0 <= entry["size"] <= 4 * 1024 * 1024
            ):
                raise ValueError("invalid native tracked file")
            paths.add(rel)
    return rows


def require_standalone(repo: Path) -> None:
    dotgit = repo / ".git"
    if repo.is_symlink() or dotgit.is_symlink() or not dotgit.is_dir():
        raise ValueError("standalone local Git clone required")
    for relative in ("objects/info/alternates", "commondir", "shallow"):
        if (dotgit / relative).exists():
            raise ValueError("alternate, linked or shallow Git source not accepted")
    config = git(repo, "config", "--local", "--no-includes", "--list").decode()
    if any(
        line.startswith(
            (
                "extensions.partialclone=",
                "remote.origin.promisor=",
                "include.",
                "includeif.",
            )
        )
        for line in config.splitlines()
    ):
        raise ValueError("external Git configuration or partial clone prohibited")


def verify_tree(repo: Path, pin: dict[str, Any], *, working_tree: bool) -> None:
    require_standalone(repo)
    commit = pin["commit"]
    if git(repo, "rev-parse", f"{commit}^{{tree}}").decode().strip() != pin["tree"]:
        raise ValueError("pinned Git tree mismatch")
    entries = {}
    for raw in git(repo, "ls-tree", "-rlz", commit).split(b"\0"):
        if not raw:
            continue
        meta, name = raw.split(b"\t", 1)
        mode, kind, blob, size = meta.decode().split()
        path = str(safe_relative(name.decode("utf-8")))
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError("non-regular native tree entries prohibited")
        entries[path] = (mode, blob, int(size))
    expected = {entry["path"]: entry for entry in pin["files"]}
    if set(entries) != set(expected):
        raise ValueError("native tracked paths differ from pinned source")
    for path, item in expected.items():
        if entries[path] != (item["mode"], item["git_blob"], item["size"]):
            raise ValueError("native tree metadata mismatch")
        data = git(repo, "cat-file", "blob", item["git_blob"])
        if (
            len(data) != item["size"]
            or hashlib.sha256(data).hexdigest() != item["sha256"]
        ):
            raise ValueError("native tracked content digest mismatch")
        if working_tree:
            current = repo
            for part in PurePosixPath(path).parts:
                current /= part
                if current.is_symlink():
                    raise ValueError("native working tree symlink prohibited")
            if (
                not current.is_file()
                or current.read_bytes() != data
                or bool(current.stat().st_mode & 0o111) != (item["mode"] == "100755")
            ):
                raise ValueError("native checkout differs from pin")
    if working_tree:
        if git(repo, "rev-parse", "HEAD").decode().strip() != commit:
            raise ValueError("native checkout is not at pinned commit")
        if git(repo, "status", "--porcelain", "--untracked-files=all", "--ignored"):
            raise ValueError("native checkout is dirty or has extra files")


def destination(root: Path, pin: dict[str, Any]) -> Path:
    target = root
    for part in safe_relative(pin["path"]).parts:
        target /= part
        if target.is_symlink():
            raise ValueError("native workspace path is a symlink")
    return target


def materialize(
    root: Path, pin: dict[str, Any], source_root: Path | None, fetch: bool
) -> Path:
    target = destination(root, pin)
    if target.exists():
        verify_tree(target, pin, working_tree=True)
        return target
    if (source_root is None) == (not fetch):
        raise ValueError("choose a local source root or explicit HTTPS fetch")
    if source_root is not None:
        source = source_root / NAMES[pin["language"]]
        verify_tree(source, pin, working_tree=False)
        origin = (
            git(
                source,
                "config",
                "--local",
                "--no-includes",
                "--get",
                "remote.origin.url",
            )
            .decode()
            .strip()
        )
        if origin not in (pin["url"], pin["url"].removesuffix(".git")):
            raise ValueError(
                "local clone origin is not the pinned first-party repository"
            )
        origin = str(source.resolve())
    else:
        origin = pin["url"]
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".native-clone-", dir=target.parent
    ) as work:
        clone = Path(work) / "checkout"
        subprocess.run(
            [
                *GIT,
                "-c",
                "protocol.https.allow=" + ("always" if fetch else "never"),
                "clone",
                "--no-checkout",
                "--no-local",
                "--no-hardlinks",
                "--single-branch",
                "--branch",
                "main",
                origin,
                str(clone),
            ],
            env=git_env(),
            check=True,
            timeout=240,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        verify_tree(clone, pin, working_tree=False)
        git(clone, "checkout", "--detach", pin["commit"], timeout=120)
        git(clone, "remote", "set-url", "origin", pin["url"])
        verify_tree(clone, pin, working_tree=True)
        if target.exists() or target.is_symlink():
            raise ValueError("target appeared during clone; refusing to replace")
        clone.rename(target)
    return target


def run_isolated(repo: Path, pin: dict[str, Any], image: str) -> str:
    verify_tree(repo, pin, working_tree=True)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("immutable locally present Docker image ID required")
    docker = shutil.which("docker")
    if not docker:
        return "BLOCKED_DOCKER_UNAVAILABLE"
    env = {"PATH": os.environ.get("PATH", "")}
    with tempfile.TemporaryDirectory(prefix="buddy-docker-config-") as docker_config:
        # Ignore user Docker contexts/registries/credentials; only the local daemon.
        command = [
            docker,
            "--config",
            docker_config,
            "--host",
            "unix:///var/run/docker.sock",
        ]
        probe = subprocess.run(
            [*command, "image", "inspect", "--format", "{{.Id}}", image],
            env=env,
            capture_output=True,
            timeout=15,
            check=False,
        )
        if probe.returncode or probe.stdout.decode().strip() != image:
            return "BLOCKED_IMAGE_OR_LOCAL_DAEMON_UNAVAILABLE"
        with tempfile.TemporaryDirectory(prefix="buddy-native-test-") as temp:
            source = Path(temp)
            source.chmod(0o755)
            for entry in pin["files"]:
                relative = safe_relative(entry["path"])
                output = source / relative
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes((repo / relative).read_bytes())
                output.chmod(0o755 if entry["mode"] == "100755" else 0o644)
            name = "buddy-native-" + Path(temp).name
            # No credentials, Git metadata, repo write access, or network in container.
            args = [
                *command,
                "run",
                "--rm",
                "--name",
                name,
                "--pull=never",
                "--network",
                "none",
                "--read-only",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges:true",
                "--pids-limit",
                "128",
                "--memory",
                "2g",
                "--cpus",
                "2",
                "--user",
                "10001:10001",
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,size=1g",
                "--env",
                "HOME=/tmp",
                "--mount",
                f"type=bind,src={source},dst=/source,readonly",
                "--entrypoint",
                "/bin/sh",
                image,
                "-ec",
                "(" + TOOL_CHECKS[pin["language"]] + ") || exit 127; "
                "mkdir /tmp/native && cp -R /source/. /tmp/native/ && cd /tmp/native && "
                + COMMANDS[pin["language"]],
            ]
            try:
                result = subprocess.run(
                    args,
                    env=env,
                    timeout=300,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if result.returncode == 0:
                    return "PASS_NATIVE_TESTS"
                if result.returncode in (125, 126, 127):
                    return "BLOCKED_SANDBOX_OR_TOOLCHAIN_UNAVAILABLE"
                return "FAIL_NATIVE_BUILD_OR_TEST"
            except subprocess.TimeoutExpired:
                subprocess.run(
                    [*command, "rm", "-f", name],
                    env=env,
                    timeout=15,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return "BLOCKED_TIMEOUT"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("verify", "materialize", "test"))
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--fetch-first-party", action="store_true")
    parser.add_argument("--authorized", action="store_true")
    parser.add_argument("--sandbox-image")
    args = parser.parse_args()
    if args.operation != "verify" and not args.authorized:
        parser.error("explicit --authorized required")
    if args.operation == "materialize" and (args.source_root is None) == (
        not args.fetch_first_party
    ):
        parser.error(
            "choose exactly one local source root or explicit first-party fetch"
        )
    if args.operation == "test" and not args.sandbox_image:
        parser.error("explicit --sandbox-image required")
    rows = []
    for pin in read_pins():
        try:
            target = destination(ROOT, pin)
            if args.operation == "materialize":
                target = materialize(
                    ROOT, pin, args.source_root, args.fetch_first_party
                )
            verify_tree(target, pin, working_tree=True)
            status = "PINNED_CLONE_VERIFIED"
            if args.operation == "test":
                status = run_isolated(target, pin, args.sandbox_image)
        except (OSError, ValueError, subprocess.SubprocessError):
            status = "BLOCKED_CLONE_OR_INTEGRITY"
        rows.append(
            {
                "language": pin["language"],
                "repository": pin["repository"],
                "commit": pin["commit"],
                "tree": pin["tree"],
                "path": pin["path"],
                "tracked_files": len(pin["files"]),
                "status": status,
            }
        )
    success = (
        "PASS_NATIVE_TESTS" if args.operation == "test" else "PINNED_CLONE_VERIFIED"
    )
    report = {
        "schema": "dreamco.native_repository_workspace_receipt.v1",
        "operation": args.operation,
        "repositories": rows,
        "source_redistributed": False,
        "production_ready": False,
    }
    print(json.dumps(report, indent=2))
    return 0 if all(row["status"] == success for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
