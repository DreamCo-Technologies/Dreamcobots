#!/usr/bin/env python3
"""Guarded, local-first repository workbench for Buddy.

This module intentionally provides deterministic tools, not an implicit LLM agent.
Reasoning providers and write-capable GitHub actions must be explicit adapters.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from buddy.review.code_reviewer import review_diff as deterministic_review_diff


IGNORED_DIRS = {
    ".git", ".venv", "venv", "__pycache__", "node_modules", ".mypy_cache",
    ".pytest_cache", ".ruff_cache", "artifacts", "checkpoints", "dist", "build",
}
SOURCE_SUFFIXES = {".py", ".md", ".json", ".yml", ".yaml", ".toml", ".sh", ".js", ".ts", ".tsx"}
MAX_READ_BYTES = 1_000_000
MAX_PATCH_BYTES = 2_000_000
MAX_PATCH_FILES = 20
MAX_OUTPUT_CHARS = 12_000
PROTECTED_PREFIXES = (
    ".github/workflows/", ".github/actions/", "migrations/", "secrets/",
    "keys/", "certificates/", "artifacts/telemetry/", "artifacts/model-fleet/",
)
PROTECTED_EXACT = {
    "scripts/verify_build_state.py",
    "scripts/buddy_self_healer.py",
    "tools/buddy_safe_repair.py",
    "tools/pr_recovery_engine.py",
    "config/model-fleet-120-registry.json",
    "config/masterbot-65-registry.json",
    "config/domain-55-training-registry.json",
}
DEFAULT_WRITE_ROOTS = ("buddy/", "tests/", "docs/", "BUDDY.md")
SAFE_TERMINAL_PREFIXES = (
    ("python", "-m", "pytest"),
    ("python3", "-m", "pytest"),
    ("python", "-m", "ruff"),
    ("python3", "-m", "ruff"),
    ("ruff", "check"),
    ("ruff", "format", "--check"),
    ("git", "status"),
    ("git", "diff"),
    ("git", "log"),
    ("git", "show"),
    ("git", "rev-parse"),
)


class WorkbenchError(RuntimeError):
    """A requested workbench operation was rejected or could not complete."""


def normalized_repo_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\x00" in value or "\\" in value:
        raise WorkbenchError("Repository path must be a non-empty POSIX relative path.")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise WorkbenchError("Absolute paths and traversal segments are forbidden.")
    return path.as_posix()


def resolve_repo_path(root: Path, value: str, *, must_exist: bool = False) -> Path:
    rel = normalized_repo_path(value)
    root = root.resolve()
    candidate = root.joinpath(*PurePosixPath(rel).parts)
    current = root
    for part in PurePosixPath(rel).parts:
        current = current / part
        if current.is_symlink():
            raise WorkbenchError("Symlink traversal is forbidden.")
    resolved = candidate.resolve(strict=must_exist)
    if resolved != root and root not in resolved.parents:
        raise WorkbenchError("Resolved path escapes the repository.")
    return resolved


def is_protected_path(rel: str) -> bool:
    return rel in PROTECTED_EXACT or any(rel.startswith(prefix) for prefix in PROTECTED_PREFIXES)


@dataclass(frozen=True)
class Symbol:
    kind: str
    name: str
    line: int
    signature: str
    parent: str | None = None


class _SymbolVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.symbols: list[Symbol] = []
        self.imports: list[str] = []
        self.calls: list[tuple[str, int]] = []
        self.scope: list[str] = []

    def visit_Import(self, node: ast.Import) -> None:
        self.imports.extend(alias.name for alias in node.names)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        prefix = "." * (node.level or 0) + (node.module or "")
        self.imports.append(prefix)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        parent = self.scope[-1] if self.scope else None
        self.symbols.append(Symbol("class", node.name, node.lineno, node.name, parent))
        self.scope.append(node.name)
        for child in node.body:
            self.visit(child)
        self.scope.pop()

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, kind: str) -> None:
        parent = self.scope[-1] if self.scope else None
        args = [arg.arg for arg in node.args.posonlyargs + node.args.args]
        if node.args.vararg:
            args.append("*" + node.args.vararg.arg)
        args.extend(arg.arg for arg in node.args.kwonlyargs)
        if node.args.kwarg:
            args.append("**" + node.args.kwarg.arg)
        signature = f"{node.name}({', '.join(args)})"
        self.symbols.append(Symbol(kind, node.name, node.lineno, signature, parent))
        self.scope.append(node.name)
        for child in node.body:
            self.visit(child)
        self.scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node, "function")

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node, "async_function")

    def visit_Call(self, node: ast.Call) -> None:
        name = node.func.id if isinstance(node.func, ast.Name) else (
            node.func.attr if isinstance(node.func, ast.Attribute) else "<dynamic>"
        )
        self.calls.append((name, getattr(node, "lineno", 1)))
        self.generic_visit(node)


class RepoIntelligence:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def iter_source_files(self) -> Iterable[Path]:
        for base, dirs, names in os.walk(self.root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS and not (Path(base) / d).is_symlink())
            for name in sorted(names):
                path = Path(base) / name
                if path.suffix.lower() in SOURCE_SUFFIXES and not path.is_symlink():
                    yield path

    def load_project_instructions(self, max_bytes_each: int = 20_000) -> dict[str, str]:
        result: dict[str, str] = {}
        for rel in ("BUDDY.md", "CLAUDE.md", ".github/copilot-instructions.md"):
            try:
                path = resolve_repo_path(self.root, rel, must_exist=True)
                raw = path.read_bytes()
                if len(raw) > max_bytes_each:
                    result[rel] = raw[:max_bytes_each].decode("utf-8", errors="replace")
                else:
                    result[rel] = raw.decode("utf-8", errors="replace")
            except (OSError, WorkbenchError):
                continue
        return result

    def build_symbol_map(self, max_files: int = 500) -> dict[str, Any]:
        files: dict[str, Any] = {}
        callers: dict[str, list[dict[str, Any]]] = {}
        scanned = 0
        syntax_errors: list[dict[str, Any]] = []
        for path in self.iter_source_files():
            if path.suffix.lower() != ".py":
                continue
            scanned += 1
            if scanned > max_files:
                break
            rel = path.relative_to(self.root).as_posix()
            try:
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source, filename=rel)
            except (OSError, UnicodeError) as exc:
                syntax_errors.append({"path": rel, "error": str(exc)})
                continue
            except SyntaxError as exc:
                syntax_errors.append({"path": rel, "line": exc.lineno, "error": exc.msg})
                continue
            visitor = _SymbolVisitor()
            visitor.visit(tree)
            files[rel] = {
                "symbols": [asdict(item) for item in visitor.symbols],
                "imports": sorted(set(visitor.imports)),
            }
            for name, line in visitor.calls:
                callers.setdefault(name, []).append({"path": rel, "line": line})
        return {
            "schema": "dreamco.repo_symbol_map.v1",
            "files_scanned": min(scanned, max_files),
            "files": files,
            "callers_by_name": callers,
            "syntax_errors": syntax_errors,
        }

    def search_repo(self, pattern: str, max_hits: int = 100) -> list[dict[str, Any]]:
        if max_hits < 1 or max_hits > 1000:
            raise WorkbenchError("max_hits must be between 1 and 1000.")
        try:
            rx = re.compile(pattern)
        except re.error as exc:
            raise WorkbenchError(f"Invalid regular expression: {exc}") from exc
        hits: list[dict[str, Any]] = []
        for path in self.iter_source_files():
            rel = path.relative_to(self.root).as_posix()
            try:
                with path.open("r", encoding="utf-8", errors="replace") as stream:
                    for line_no, line in enumerate(stream, 1):
                        if rx.search(line):
                            hits.append({"path": rel, "line": line_no, "text": line.rstrip()[:300]})
                            if len(hits) >= max_hits:
                                return hits
            except OSError:
                continue
        return hits

    def read_file(self, rel: str, start_line: int = 1, end_line: int | None = None) -> str:
        path = resolve_repo_path(self.root, rel, must_exist=True)
        if not path.is_file() or path.stat().st_size > MAX_READ_BYTES:
            raise WorkbenchError("File is not regular or exceeds the 1 MB read limit.")
        lines = path.read_text(encoding="utf-8").splitlines()
        start = max(1, int(start_line))
        end = min(len(lines), int(end_line or start + 200))
        if end < start:
            raise WorkbenchError("end_line must be greater than or equal to start_line.")
        return "\n".join(f"{n}: {lines[n - 1]}" for n in range(start, end + 1))


class SurgicalEditor:
    """Atomic multi-file SEARCH/REPLACE editor with deny-by-default write roots."""

    def __init__(self, root: Path, write_roots: tuple[str, ...] = DEFAULT_WRITE_ROOTS) -> None:
        self.root = root.resolve()
        self.write_roots = write_roots

    def _target(self, rel: str, *, must_exist: bool) -> tuple[str, Path]:
        normalized = normalized_repo_path(rel)
        if is_protected_path(normalized):
            raise WorkbenchError(f"Protected path requires a separate maintainer workflow: {normalized}")
        if not any(normalized == item or normalized.startswith(item) for item in self.write_roots):
            raise WorkbenchError(f"Path is outside configured write roots: {normalized}")
        target = resolve_repo_path(self.root, normalized, must_exist=must_exist)
        if must_exist and not target.is_file():
            raise WorkbenchError("Edit target must be a regular file.")
        return normalized, target

    def apply_multi_file(self, edits: list[dict[str, str]]) -> list[str]:
        if not edits or len(edits) > MAX_PATCH_FILES:
            raise WorkbenchError(f"Provide between 1 and {MAX_PATCH_FILES} file edits.")
        staged: list[tuple[str, Path, bytes, bytes]] = []
        seen: set[str] = set()
        total = 0
        for edit in edits:
            rel, target = self._target(edit["path"], must_exist=True)
            if rel in seen:
                raise WorkbenchError(f"Duplicate target in one transaction: {rel}")
            seen.add(rel)
            original = target.read_bytes()
            search = edit["search"].encode("utf-8")
            replacement = edit["replace"].encode("utf-8")
            if not search or original.count(search) != 1:
                raise WorkbenchError(f"SEARCH block must occur exactly once in {rel}.")
            updated = original.replace(search, replacement, 1)
            total += len(updated)
            if total > MAX_PATCH_BYTES:
                raise WorkbenchError("Patch transaction exceeds the 2 MB limit.")
            if target.suffix == ".py":
                ast.parse(updated.decode("utf-8"), filename=rel)
            staged.append((rel, target, original, updated))

        temp_paths: list[tuple[Path, Path]] = []
        committed: list[tuple[Path, bytes]] = []
        try:
            for rel, target, _original, updated in staged:
                fd, temp_name = tempfile.mkstemp(prefix=".buddy-patch-", dir=str(target.parent))
                temp_path = Path(temp_name)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(updated)
                    stream.flush()
                    os.fsync(stream.fileno())
                temp_paths.append((target, temp_path))
            for (rel, target, original, _updated), (_target, temp_path) in zip(staged, temp_paths):
                os.replace(temp_path, target)
                committed.append((target, original))
            return [rel for rel, _target, _original, _updated in staged]
        except Exception:
            for target, original in reversed(committed):
                fd, temp_name = tempfile.mkstemp(prefix=".buddy-rollback-", dir=str(target.parent))
                with os.fdopen(fd, "wb") as stream:
                    stream.write(original)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temp_name, target)
            raise
        finally:
            for _target, temp_path in temp_paths:
                if temp_path.exists():
                    temp_path.unlink()

    def write_new_file(self, rel: str, content: str) -> str:
        normalized, target = self._target(rel, must_exist=False)
        if target.exists():
            raise WorkbenchError("write_new_file never overwrites an existing file.")
        raw = content.encode("utf-8")
        if len(raw) > MAX_PATCH_BYTES:
            raise WorkbenchError("New file exceeds the 2 MB limit.")
        if target.suffix == ".py":
            ast.parse(content, filename=normalized)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=".buddy-new-", dir=str(target.parent))
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_name, target)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        return normalized


class EvidenceLedger:
    """Append-only hash-chained local event ledger; not a training receipt."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS buddy_workbench_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE
                )
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS buddy_workbench_events_no_update
                BEFORE UPDATE ON buddy_workbench_events BEGIN
                    SELECT RAISE(ABORT, 'append-only evidence table');
                END
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS buddy_workbench_events_no_delete
                BEFORE DELETE ON buddy_workbench_events BEGIN
                    SELECT RAISE(ABORT, 'append-only evidence table');
                END
            """)

    def append(self, event_type: str, payload: dict[str, Any]) -> str:
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT event_hash FROM buddy_workbench_events ORDER BY sequence DESC LIMIT 1").fetchone()
            previous = row[0] if row else "GENESIS"
            digest = hashlib.sha256((previous + "\n" + event_type + "\n" + encoded).encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT INTO buddy_workbench_events(event_type,payload_json,previous_hash,event_hash) VALUES(?,?,?,?)",
                (event_type, encoded, previous, digest),
            )
        return digest


class GuardedTerminal:
    """Runs only explicit read/test/lint commands; never invokes a shell."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    @staticmethod
    def _allowed(argv: list[str]) -> bool:
        if not argv or any("\x00" in item for item in argv):
            return False
        return any(tuple(argv[:len(prefix)]) == prefix for prefix in SAFE_TERMINAL_PREFIXES)

    def run(self, argv: list[str], timeout: int = 120) -> dict[str, Any]:
        if not isinstance(argv, list) or not all(isinstance(x, str) for x in argv):
            raise WorkbenchError("Terminal input must be an argv list, never a shell string.")
        if not self._allowed(argv):
            raise WorkbenchError("Command is not in the read/test/lint allowlist.")
        if timeout < 1 or timeout > 300:
            raise WorkbenchError("Timeout must be between 1 and 300 seconds.")
        safe_env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": os.environ.get("HOME", str(self.root)),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
            "PYTHONPATH": str(self.root),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        proc = subprocess.run(
            argv, cwd=self.root, env=safe_env, capture_output=True, text=True,
            timeout=timeout, check=False, shell=False,
        )
        return {
            "argv": argv,
            "exit_code": proc.returncode,
            "stdout": proc.stdout[-MAX_OUTPUT_CHARS:],
            "stderr": proc.stderr[-MAX_OUTPUT_CHARS:],
        }


class AgenticWorkbench:
    def __init__(self, root: Path, evidence_db: Path | None = None) -> None:
        self.root = root.resolve()
        self.intel = RepoIntelligence(self.root)
        self.editor = SurgicalEditor(self.root)
        self.terminal = GuardedTerminal(self.root)
        self.ledger = EvidenceLedger(evidence_db or self.root / "artifacts/telemetry/buddy_evidence.db")

    def execute_tool(self, call: dict[str, Any]) -> dict[str, Any]:
        tool = call.get("tool")
        if tool == "symbol_map":
            result: Any = self.intel.build_symbol_map()
        elif tool == "search_repo":
            result = self.intel.search_repo(str(call["pattern"]), int(call.get("max_hits", 100)))
        elif tool == "read_file":
            result = self.intel.read_file(str(call["path"]), int(call.get("start_line", 1)), call.get("end_line"))
        elif tool == "apply_patch":
            result = self.editor.apply_multi_file(call["edits"])
        elif tool == "write_file":
            result = self.editor.write_new_file(str(call["path"]), str(call["content"]))
        elif tool == "run_terminal":
            result = self.terminal.run(call["argv"], int(call.get("timeout", 120)))
        elif tool == "load_instructions":
            result = self.intel.load_project_instructions()
        elif tool == "review_diff":
            base = str(call.get("base", "origin/main"))
            head = str(call.get("head", "HEAD"))
            for label, ref in (("base", base), ("head", head)):
                if (
                    not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", ref)
                    or ".." in ref
                    or "//" in ref
                    or ref.endswith(("/", "."))
                    or "/." in ref
                ):
                    raise WorkbenchError(f"Unsafe Git {label} reference.")
            result = deterministic_review_diff(self.root, base, head)
        else:
            raise WorkbenchError(f"Unsupported tool: {tool}")
        event_hash = self.ledger.append("tool_execution", {"tool": tool, "result_type": type(result).__name__})
        return {"ok": True, "tool": tool, "result": result, "evidence_hash": event_hash}

    def run_mission(self, objective: str) -> dict[str, Any]:
        if not objective.strip():
            raise WorkbenchError("Mission objective cannot be empty.")
        result = {
            "status": "PLANNED_NOT_EXECUTED",
            "objective": objective,
            "reason": "No reasoning adapter is configured. Deterministic tools are available; no model call or autonomous edit was made.",
            "available_tools": ["symbol_map", "search_repo", "read_file", "apply_patch", "write_file", "run_terminal", "load_instructions", "review_diff"],
        }
        self.ledger.append("mission_plan", result)
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Buddy local-first guarded agentic workbench")
    parser.add_argument("--root", default=".")
    parser.add_argument("--symbols", action="store_true")
    parser.add_argument("--search")
    parser.add_argument("--tool-call", help="JSON object describing one deterministic tool call")
    parser.add_argument("--mission")
    args = parser.parse_args()
    workbench = AgenticWorkbench(Path(args.root))
    try:
        if args.symbols:
            print(json.dumps(workbench.intel.build_symbol_map(), indent=2))
        elif args.search is not None:
            print(json.dumps(workbench.intel.search_repo(args.search), indent=2))
        elif args.tool_call:
            print(json.dumps(workbench.execute_tool(json.loads(args.tool_call)), indent=2))
        elif args.mission:
            print(json.dumps(workbench.run_mission(args.mission), indent=2))
        else:
            parser.error("Provide --symbols, --search, --tool-call, or --mission.")
        return 0
    except (WorkbenchError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
