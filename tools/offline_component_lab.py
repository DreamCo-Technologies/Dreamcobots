"""Bounded offline static component evidence; never execute discovered code."""

from __future__ import annotations

import ast
import hashlib
import json
import stat
import tomllib
from collections import Counter
from pathlib import PurePosixPath

try:
    import yaml
except ImportError:
    yaml = None

SCHEMA = "dreamco.offline_component_lab.v1"
MAX_FILE = 1024 * 1024
MAX_BYTES = 128 * MAX_FILE
STATUSES = ("PASS", "FAIL", "BLOCKED", "UNAVAILABLE", "UNTESTED")


def categories(row):
    result = {row["category"]}
    path = row["path"]
    if path is None:
        return sorted(result)
    p = path.casefold()
    name = PurePosixPath(p).name
    if name == "skill.md" or "skills" in PurePosixPath(p).parts or "skill" in name:
        result.add("skill")
    if p.startswith(("bots/", "masterbots/", "config/bots/")) or (
        "bot" in name and "manifest" in name
    ):
        result.add("bot")
    if name.endswith((".c", ".h", ".cpp", ".hpp", ".rs", ".swift")):
        result.add("native_source")
    return sorted(result)


def check_kind(path):
    name = PurePosixPath(path.casefold()).name
    if name.endswith(".py"):
        return "python_ast"
    if name.endswith(".json"):
        return "json_parse"
    if name.endswith(".toml"):
        return "toml_parse"
    if name.endswith((".md", ".mdx")):
        return "markdown_utf8"
    if name.endswith((".yaml", ".yml")):
        return "yaml_syntax"
    return "not_supported"


def static_check(root, row, remaining):
    path, oid = row["path"], row["after_git_object"]
    if path is None:
        return "BLOCKED", "withheld_path", None, 0
    if row["change_status"] == "D":
        return "UNTESTED", "removed", None, 0
    if row["after_mode"] not in {"100644", "100755"}:
        return "BLOCKED", "nonregular_git_object", None, 0
    kind = check_kind(path)
    if kind == "not_supported":
        return "UNTESTED", kind, None, 0
    if kind == "yaml_syntax" and yaml is None:
        return "UNAVAILABLE", "yaml_parser_required", None, 0
    source = root / path
    try:
        # Reject links and parent traversal; validate exact Git blob identity before parsing.
        if source.resolve() != source or not source.is_relative_to(root):
            return "BLOCKED", "path_not_regular", None, 0
        info = source.lstat()
        if not stat.S_ISREG(info.st_mode):
            return "BLOCKED", "path_not_regular", None, 0
        limit = min(MAX_FILE, remaining)
        if info.st_size > limit:
            return "BLOCKED", "byte_budget", None, 0
        with source.open("rb") as handle:
            raw = handle.read(limit + 1)
        size = len(raw)
        if size > limit:
            return "BLOCKED", "byte_budget", None, limit
        git_blob = b"blob " + str(size).encode() + b"\0" + raw
        actual = hashlib.new(
            "sha1" if len(oid) == 40 else "sha256", git_blob
        ).hexdigest()
        if actual != oid:
            return "BLOCKED", "git_blob_mismatch", None, size
        sha = hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, TypeError):
        return "BLOCKED", "source_unavailable", None, 0
    try:
        if kind == "python_ast":
            ast.parse(raw)
        elif kind == "json_parse":
            json.loads(raw, parse_constant=reject_constant)
        elif kind == "toml_parse":
            tomllib.loads(raw.decode("utf-8"))
        elif kind == "markdown_utf8":
            raw.decode("utf-8")
        elif kind == "yaml_syntax":
            try:
                # Parse event syntax only, never construct or execute YAML values.
                for _ in yaml.parse(raw, Loader=yaml.SafeLoader):
                    pass
            except yaml.YAMLError:
                return "FAIL", kind, sha, size
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return "FAIL", kind, sha, size
    return "PASS", kind, sha, size


def reject_constant(_):
    raise ValueError("nonstandard JSON constant")


def capture_component_lab(root, revision, rows):
    root = root.resolve()
    remaining = MAX_BYTES
    results = []
    for row in rows:
        status, check, sha, consumed = static_check(root, row, remaining)
        remaining -= consumed
        results.append(
            {
                "path": row["path"],
                "path_sha256": row["path_sha256"],
                "categories": categories(row),
                "static_status": status,
                "static_check": check,
                "execution_status": "UNTESTED",
                "sha256": sha,
            }
        )
    counts = Counter(row["static_status"] for row in results)
    return {
        "schema": SCHEMA,
        "revision": revision,
        "rows": results,
        "counts": {status: counts[status] for status in STATUSES},
        "production_ready": False,
        "training_verified": False,
    }
