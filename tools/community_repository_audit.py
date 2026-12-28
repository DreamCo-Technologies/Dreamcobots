"""Read-only static inspection of an explicitly authorized local Git clone."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import selectors
import shutil
import stat
import subprocess
import time
import tomllib
from pathlib import Path, PurePosixPath

MAX_FILES = 20_000
MAX_BLOB = 512_000
MAX_TOTAL = 32_000_000
SHA = re.compile(r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")


class AuditError(Exception):
    """An incomplete or unsafe repository cannot receive an audit receipt."""


def git(root: Path, *args: str, limit: int = MAX_TOTAL) -> bytes:
    binary = shutil.which("git")
    if not binary:
        raise AuditError("Git is unavailable")
    env = {
        "PATH": os.defpath,
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_ALLOW_PROTOCOL": "",
    }
    command = [
        binary,
        "--git-dir",
        str(root / ".git"),
        "--work-tree",
        str(root),
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.untrackedCache=false",
        *args,
    ]
    with subprocess.Popen(
        command, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        assert proc.stdout is not None
        output = bytearray()
        end = time.monotonic() + 15
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            try:
                while True:
                    remaining = end - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise AuditError("Git read timed out")
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > limit:
                        raise AuditError("Git output exceeds inspection budget")
                if proc.wait(timeout=max(0.1, end - time.monotonic())):
                    raise AuditError("Git metadata could not be read")
                return bytes(output)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


def check_metadata(root: Path) -> None:
    meta = root / ".git"
    if meta.is_symlink() or not meta.is_dir():
        raise AuditError("Only standalone local clones are accepted")
    count = 0

    def onerror(_):
        raise AuditError("Git metadata could not be inspected")

    for directory, dirs, files in os.walk(meta, followlinks=False, onerror=onerror):
        for name in dirs + files:
            count += 1
            if count > 100_000:
                raise AuditError("Git metadata exceeds inspection budget")
            p = Path(directory) / name
            if (
                p.is_symlink()
                or name in {"alternates", "commondir", "gitdir", "config.worktree"}
                or name.endswith(".promisor")
            ):
                raise AuditError("External or linked Git metadata is unsupported")
            if not (p.is_file() or p.is_dir()):
                raise AuditError("Unsafe Git metadata file type")
    config = meta / "config"
    if config.exists():
        with config.open("rb") as stream:
            raw = stream.read(65537)
        if (
            len(raw) > 65536
            or b"\\\n" in raw
            or re.search(
                rb"(?im)^\s*\[\s*(?:include|includeif|filter|extensions|diff|core\s+)",
                raw,
            )
        ):
            raise AuditError(
                "Unsupported Git configuration; use an ordinary standalone clone"
            )
        if re.search(
            rb"(?im)^\s*(?:worktree|fsmonitor|partialclone|promisor)\s*=", raw
        ):
            raise AuditError("Unsupported Git configuration")


def category(path: str) -> str:
    p = PurePosixPath(path)
    name = p.name.lower()
    parts = set(p.parts)
    if path.startswith(".github/workflows/"):
        return "workflow"
    if name == "skill.md" or "skills" in parts:
        return "skill"
    if "bots" in parts or "masterbots" in parts:
        return "bot"
    if name.startswith("test_") or "tests" in parts or ".test." in name:
        return "test"
    if name in {
        "package.json",
        "pyproject.toml",
        "cargo.toml",
        "package.swift",
        "cmakelists.txt",
        "makefile",
    } or name.startswith("requirements"):
        return "dependency-build"
    if parts & {"scripts", "tools"}:
        return "tool"
    if p.suffix in {".py", ".js", ".ts", ".c", ".cpp", ".rs", ".swift"}:
        return "source"
    return "documentation" if p.suffix == ".md" else "other"


def inspect(path: str, data: bytes) -> tuple[str, str, str]:
    suffix = PurePosixPath(path).suffix.lower()
    if suffix not in {".json", ".toml", ".py", ".yaml", ".yml"}:
        return (
            "UNTESTED",
            "discovery-only",
            "Review locally; runtime tests were not executed.",
        )
    parse_errors = (ValueError, SyntaxError, UnicodeError, RecursionError, MemoryError)
    try:
        content = data.decode("utf-8")
        if suffix == ".json":

            def pairs(values):
                result = {}
                for key, value in values:
                    if key in result:
                        raise ValueError("duplicate key")
                    result[key] = value
                return result

            def invalid_constant(_):
                raise ValueError("nonfinite number")

            json.loads(
                content, object_pairs_hook=pairs, parse_constant=invalid_constant
            )
        elif suffix == ".toml":
            tomllib.loads(content)
        elif suffix == ".py":
            ast.parse(content, filename="<repository-file>")
        else:
            try:
                import yaml
            except ImportError:
                return (
                    "BLOCKED",
                    "yaml-static",
                    "Install trusted PyYAML separately; no network access was requested.",
                )
            parse_errors += (yaml.YAMLError,)
            for i, token in enumerate(yaml.scan(content, Loader=yaml.SafeLoader)):
                if i > 50_000 or isinstance(
                    token, (yaml.AliasToken, yaml.AnchorToken, yaml.TagToken)
                ):
                    return (
                        "BLOCKED",
                        "yaml-static",
                        "Review complex YAML manually; aliases and custom tags are not evaluated.",
                    )
            node = yaml.compose(content, Loader=yaml.SafeLoader)
            pending = [node] if node is not None else []
            while pending:
                current = pending.pop()
                if isinstance(current, yaml.MappingNode):
                    seen = set()
                    for key, value in current.value:
                        if not isinstance(key, yaml.ScalarNode) or key.value in seen:
                            raise ValueError("unsupported or duplicate mapping key")
                        seen.add(key.value)
                        pending.append(value)
                elif isinstance(current, yaml.SequenceNode):
                    pending.extend(current.value)
            if path.startswith(".github/workflows/"):
                if not isinstance(node, yaml.MappingNode):
                    raise ValueError("workflow must be a mapping")
                keys = {
                    key.value
                    for key, _ in node.value
                    if isinstance(key, yaml.ScalarNode)
                }
                if not {"on", "jobs"} <= keys:
                    raise ValueError("missing workflow fields")
                jobs = next(value for key, value in node.value if key.value == "jobs")
                if not isinstance(jobs, yaml.MappingNode) or not jobs.value:
                    raise ValueError("empty or invalid jobs")
    except parse_errors:
        return (
            "FAIL",
            "static-parse",
            "Correct malformed syntax or duplicate keys and rerun the audit.",
        )
    return (
        "PASS",
        "static-parse",
        "Static syntax only; run authorized isolated runtime tests separately.",
    )


def audit(root: Path, query: str = "") -> dict:
    root = root.absolute()
    if root.resolve() != root:
        raise AuditError("Symlinked clone paths are unsupported")
    check_metadata(root)
    commit = (
        git(root, "rev-parse", "--verify", "HEAD^{commit}", limit=128).decode().strip()
    )
    tree = (
        git(root, "rev-parse", "--verify", commit + "^{tree}", limit=128)
        .decode()
        .strip()
    )
    if not SHA.fullmatch(commit) or not SHA.fullmatch(tree):
        raise AuditError("Invalid commit/tree")
    started = time.monotonic()
    raw = git(root, "ls-tree", "-r", "-z", "--long", tree)
    entries = raw.split(b"\0")
    if len(entries) > MAX_FILES + 1:
        raise AuditError("Too many committed files; report incomplete")
    items = []
    total = 0
    expected = {}
    for entry in entries:
        if time.monotonic() - started > 120:
            raise AuditError("Audit time budget exceeded")
        if not entry:
            continue
        header, path_bytes = entry.split(b"\t", 1)
        mode, obj_type, oid, size = header.decode("ascii").split()
        path = path_bytes.decode("utf-8", errors="strict")
        if (
            not path
            or path.startswith("/")
            or any(part in {"", ".", "..", ".git"} for part in path.split("/"))
            or any(ord(c) < 32 for c in path)
        ):
            raise AuditError("Unsafe tree path")
        expected[path] = (mode, oid, size)
        kind = category(path)
        suffix = PurePosixPath(path).suffix.lower()
        if mode not in {"100644", "100755"} or obj_type != "blob":
            status, check, remediation = (
                "BLOCKED",
                "entry-type",
                "Symlinks/submodules are not followed.",
            )
        elif suffix not in {".json", ".toml", ".py", ".yaml", ".yml"}:
            status, check, remediation = (
                "UNTESTED",
                "discovery-only",
                "Review locally; runtime tests were not executed.",
            )
        elif (
            not SHA.fullmatch(oid)
            or int(size) > MAX_BLOB
            or total + int(size) > MAX_TOTAL
        ):
            status, check, remediation = (
                "BLOCKED",
                "resource-limit",
                "Review separately within resource limits.",
            )
        else:
            data = git(root, "cat-file", "blob", oid, limit=MAX_BLOB)
            total += len(data)
            object_bytes = f"blob {len(data)}\0".encode("ascii") + data
            algorithm = "sha1" if len(oid) == 40 else "sha256"
            if (
                len(data) != int(size)
                or hashlib.new(
                    algorithm, object_bytes, usedforsecurity=False
                ).hexdigest()
                != oid
            ):
                raise AuditError("Object changed during inspection")
            status, check, remediation = inspect(path, data)
        items.append(
            {
                "path": path,
                "kind": kind,
                "status": status,
                "check": check,
                "remediation": remediation,
            }
        )
    # Read only the Git index metadata, not the filtered worktree.
    # A clean assertion is intentionally withheld: ignored, untracked and
    # modified contents are outside this committed snapshot audit.
    dirty = False
    index = git(root, "ls-files", "--stage", "-z")
    staged = {}
    for entry in index.split(b"\0"):
        if entry:
            header, path_bytes = entry.split(b"\t", 1)
            mode, oid, stage = header.decode("ascii").split()
            if stage != "0":
                dirty = True
            staged[path_bytes.decode("utf-8")] = (mode, oid)
    if staged != {path: (mode, oid) for path, (mode, oid, _) in expected.items()}:
        dirty = True
    for path in expected:
        p = root
        parts = path.split("/")
        for offset, part in enumerate(parts):
            p = p / part
            try:
                mode = p.lstat().st_mode
            except FileNotFoundError:
                dirty = True
                break
            if stat.S_ISLNK(mode):
                if offset < len(parts) - 1 or expected[path][0] != "120000":
                    dirty = True
                break  # Never traverse a working-tree symlink.
        if dirty:
            break
    if (
        git(root, "rev-parse", "--verify", "HEAD^{commit}", limit=128).decode().strip()
        != commit
    ):
        raise AuditError("HEAD changed during inspection")
    report = {
        "schema_version": 1,
        "kind": "community-repository-static-audit",
        "commit": commit,
        "tree": tree,
        "worktree_status": "dirty" if dirty else "unknown",
        "complete": True,
        "items": items,
        "production_ready": False,
        "execution_performed": False,
        "training_eligible": False,
    }
    if query:
        needle = query.casefold()
        report["search_matches"] = [
            i["path"]
            for i in items
            if any(needle in i[k].casefold() for k in ("path", "kind", "status"))
        ]
    report["receipt_sha256"] = hashlib.sha256(
        json.dumps(
            report, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
    ).hexdigest()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    parser.add_argument(
        "--authorized",
        action="store_true",
        required=True,
        help="Confirm authorization to inspect this existing clone.",
    )
    parser.add_argument(
        "--query", default="", help="Search local component names, kinds and statuses."
    )
    args = parser.parse_args()
    try:
        receipt = audit(args.clone, args.query)
    except (AuditError, OSError, UnicodeError, ValueError):
        print(
            json.dumps(
                {
                    "complete": False,
                    "error": "Incomplete or unsupported clone; no audit receipt issued.",
                }
            )
        )
        return 2
    print(json.dumps(receipt, sort_keys=True))
    return 1 if any(i["status"] == "FAIL" for i in receipt["items"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
