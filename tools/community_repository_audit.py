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


MAX_DISCOVERY_BYTES = 1_000_000
MAX_LEADS = 500
REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
REVIEW_LICENSES = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "MPL-2.0",
    "GPL-2.0-only",
    "GPL-3.0-only",
    "AGPL-3.0-only",
    "CC0-1.0",
}


def valid_repo(value):
    return (
        isinstance(value, str)
        and len(value) <= 200
        and REPO_NAME.fullmatch(value)
        and all(part not in {".", ".."} for part in value.split("/"))
    )


def load_discovery(path: Path) -> dict:
    """Bounded local metadata only; no source downloads or video transcripts."""
    with path.open("rb") as stream:
        raw = stream.read(MAX_DISCOVERY_BYTES + 1)
    if len(raw) > MAX_DISCOVERY_BYTES:
        raise AuditError("Discovery metadata exceeds bound")

    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise AuditError("Duplicate discovery field")
            result[key] = value
        return result

    def reject_constant(_):
        raise AuditError("Invalid discovery number")

    return json.loads(
        raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject_constant
    )


def discovery_queue(data: dict) -> dict:
    """Accept radar observations and explicit owner-supplied video references."""
    if not isinstance(data, dict):
        raise AuditError("Discovery input must be an object")
    if "top" in data:
        if set(data) != {"week", "observed", "final", "metric", "top"}:
            raise AuditError("Invalid radar snapshot")
        data = {"github": data["top"], "youtube": []}
    if (
        set(data) != {"github", "youtube"}
        or not all(isinstance(data[k], list) for k in data)
        or sum(map(len, data.values())) > MAX_LEADS
    ):
        raise AuditError("Invalid discovery metadata envelope")
    candidates = {}
    for row in data["github"]:
        if not isinstance(row, dict) or set(row) not in (
            {"repo", "url", "stars"},
            {"repo", "url", "stars", "revision", "license", "license_path"},
        ):
            raise AuditError("Invalid GitHub lead fields")
        repo = row["repo"]
        if (
            not valid_repo(repo)
            or row["url"] != "https://github.com/" + repo
            or type(row["stars"]) is not int
            or row["stars"] < 0
        ):
            raise AuditError("Invalid GitHub metadata")
        revision = row.get("revision")
        license_id = row.get("license")
        license_path = row.get("license_path")
        if "revision" in row and (
            not isinstance(revision, str)
            or not SHA.fullmatch(revision)
            or not isinstance(license_id, str)
            or license_id not in REVIEW_LICENSES
            or not isinstance(license_path, str)
            or not re.fullmatch(
                r"(?:LICENSE|COPYING)(?:[._-][A-Za-z0-9_-]+)?", license_path
            )
        ):
            raise AuditError("Invalid reviewed revision or license metadata")
        ident = "github:" + repo.lower() + ":" + (revision or "unresolved")
        candidate = {
            "id": ident,
            "source": "github",
            "repo": repo,
            "url": row["url"],
            "stars": row["stars"],
            "revision": revision,
            "reported_license": license_id,
            "license_path": license_path,
            "status": "BLOCKED",
            "reason": (
                "Owner authorization and matching local clone required"
                if revision
                else "Exact revision and license review required"
            ),
        }
        if ident in candidates and candidates[ident] != candidate:
            raise AuditError("Conflicting duplicate GitHub lead")
        candidates[ident] = candidate
    for row in data["youtube"]:
        if not isinstance(row, dict) or set(row) != {"video_id", "url", "repo"}:
            raise AuditError("Invalid YouTube metadata fields")
        video_id = row["video_id"]
        if (
            not isinstance(video_id, str)
            or not VIDEO_ID.fullmatch(video_id)
            or row["url"] != "https://www.youtube.com/watch?v=" + video_id
            or (row["repo"] is not None and not valid_repo(row["repo"]))
        ):
            raise AuditError("Invalid YouTube reference")
        ident = "youtube:" + video_id
        candidate = {
            "id": ident,
            "source": "youtube",
            "url": row["url"],
            "repo": row["repo"],
            "status": "BLOCKED",
            "reason": "Metadata lead only; review authorized repository separately",
        }
        if ident in candidates and candidates[ident] != candidate:
            raise AuditError("Conflicting duplicate video lead")
        candidates[ident] = candidate
    return {
        "schema_version": 1,
        "kind": "discovery-to-test-queue",
        "candidates": [candidates[key] for key in sorted(candidates)],
        "network_used": False,
        "execution_performed": False,
        "production_ready": False,
        "training_eligible": False,
    }


def test_lead(queue: dict, candidate_id: str, clone: Path, *, authorized: bool) -> dict:
    """Run the existing static auditor on an explicitly authorized exact clone."""
    candidates = [row for row in queue["candidates"] if row["id"] == candidate_id]
    if not authorized or len(candidates) != 1:
        raise AuditError("Exact candidate and explicit authorization required")
    row = candidates[0]
    if row["source"] != "github" or not row["revision"]:
        raise AuditError("Only reviewed immutable GitHub candidates can be audited")
    clone = clone.absolute()
    if clone.resolve() != clone:
        raise AuditError("Unsafe clone location")
    check_metadata(clone)
    origins = (
        git(clone, "config", "--local", "--get-all", "remote.origin.url", limit=1024)
        .decode("utf-8")
        .splitlines()
    )
    if origins not in ([row["url"]], [row["url"] + ".git"]):
        raise AuditError("Local origin metadata does not match candidate")
    commit = (
        git(clone, "rev-parse", "--verify", "HEAD^{commit}", limit=128).decode().strip()
    )
    if commit != row["revision"]:
        raise AuditError("Local revision does not match candidate")
    license_blob = git(
        clone, "cat-file", "blob", commit + ":" + row["license_path"], limit=MAX_BLOB
    )
    if not license_blob.strip():
        raise AuditError("Reported license file is empty")
    report = audit(clone)
    if report["commit"] != commit or report["worktree_status"] == "dirty":
        raise AuditError("Clone changed; no result admitted")
    counts = {
        key: sum(item["status"] == key for item in report["items"])
        for key in ("PASS", "FAIL", "BLOCKED", "UNTESTED")
    }
    status = "PASS"
    if counts["FAIL"]:
        status = "FAIL"
    elif counts["BLOCKED"] or not counts["PASS"]:
        status = "BLOCKED"
    return {
        "schema_version": 1,
        "kind": "discovery-static-audit",
        "candidate": candidate_id,
        "commit": commit,
        "tree": report["tree"],
        "reported_license": row["reported_license"],
        "license_blob_sha256": hashlib.sha256(license_blob).hexdigest(),
        "license_independently_verified": False,
        "origin_independently_verified": False,
        "static_status": status,
        "counts": counts,
        "audit_receipt_sha256": report["receipt_sha256"],
        "runtime_status": "UNTESTED",
        "execution_performed": False,
        "production_ready": False,
        "training_eligible": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path, nargs="?")
    parser.add_argument(
        "--discovery", type=Path, help="Read local radar or authorized source metadata"
    )
    parser.add_argument(
        "--candidate", help="Exact discovery candidate ID to statically inspect"
    )
    parser.add_argument(
        "--authorized",
        action="store_true",
        help="Confirm authorization to inspect this existing clone.",
    )
    parser.add_argument(
        "--query", default="", help="Search local component names, kinds and statuses."
    )
    args = parser.parse_args()
    try:
        if args.discovery:
            queue = discovery_queue(load_discovery(args.discovery))
            if args.candidate or args.clone:
                if not args.candidate or not args.clone:
                    raise AuditError("Both candidate and local clone required")
                receipt = test_lead(
                    queue, args.candidate, args.clone, authorized=args.authorized
                )
                print(json.dumps(receipt, sort_keys=True))
                return {"FAIL": 1, "BLOCKED": 2, "PASS": 0}[receipt["static_status"]]
            print(json.dumps(queue, sort_keys=True))
            return 0
        if not args.clone or not args.authorized or args.candidate:
            raise AuditError("Explicit authorized local clone required")
        receipt = audit(args.clone, args.query)
    except (AuditError, OSError, UnicodeError, ValueError, RecursionError):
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
