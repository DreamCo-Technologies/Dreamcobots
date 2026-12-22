"""Generate safe, deterministic Python AST and bytecode inspection evidence.

The tool parses and compiles source text but never imports or executes the inspected
modules. It is intentionally limited to the selected source root.
"""

from __future__ import annotations

import argparse
import ast
import dis
import hashlib
import json
import platform
import sys
import types
from pathlib import Path
from typing import TextIO


def nested_code_objects(code: types.CodeType):
    yield code
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            yield from nested_code_objects(constant)


def inspect_file(path: Path, root: Path, ast_out: TextIO, bytecode_out: TextIO):
    source = path.read_text(encoding="utf-8")
    relative = path.relative_to(root).as_posix()
    tree = ast.parse(source, filename=relative)
    compiled = compile(tree, relative, "exec", dont_inherit=True, optimize=0)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    ast_out.write(f"===== {relative} =====\n")
    ast_out.write(ast.dump(tree, indent=2, include_attributes=True))
    ast_out.write("\n")

    bytecode_out.write(f"===== {relative} =====\n")
    for code in nested_code_objects(compiled):
        bytecode_out.write(
            f"--- code object: {code.co_qualname} "
            f"(first line {code.co_firstlineno}) ---\n"
        )
        dis.dis(code, file=bytecode_out)

    return {
        "path": relative,
        "sha256": digest,
        "source_bytes": len(source.encode("utf-8")),
        "top_level_nodes": len(tree.body),
    }


def discover_sources(root: Path) -> list[Path]:
    """Return regular Python files physically contained by the source root."""
    files = []
    for path in root.rglob("*.py"):
        if path.is_symlink() or not path.is_file():
            continue
        resolved = path.resolve()
        if resolved.is_relative_to(root):
            files.append(path)
    return sorted(files, key=lambda path: path.relative_to(root).as_posix())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("reverse_engineer"))
    parser.add_argument("--output", type=Path, default=Path("build/re"))
    args = parser.parse_args()

    root = args.root.resolve()
    output = args.output.resolve()
    if not root.is_dir():
        parser.error(f"source root does not exist: {root}")

    files = discover_sources(root)
    if not files:
        parser.error(f"no Python source files found under {root}")

    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    with (
        (output / "ast.txt").open("w", encoding="utf-8") as ast_out,
        (output / "bytecode.txt").open("w", encoding="utf-8") as bytecode_out,
    ):
        for path in files:
            manifest.append(inspect_file(path, root, ast_out, bytecode_out))

    report = {
        "schema": "dreamco.python.reverse_engineering.v1",
        "python_version": sys.version,
        "platform": platform.platform(),
        "source_root": root.name,
        "file_count": len(manifest),
        "files": manifest,
    }
    (output / "manifest.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Inspected {len(manifest)} Python files; artifacts: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# buddy-format-scope: included in the shared reverse-engineering formatter repair.
