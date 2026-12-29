#!/usr/bin/env python3
"""Compile explicit DreamCo Markdown capability blocks into reviewable candidates.

Never executes generated code, edits canonical source files, or grants mastery.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
FENCE = re.compile(
    r"^\x60\x60\x60dreamco-capability-json\s*$\n(.*?)^\x60\x60\x60\s*$",
    re.MULTILINE | re.DOTALL,
)
CAPABILITY_ID = re.compile(r"^[a-z0-9]+(?:[.][a-z0-9_-]+){2,}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
ALLOWED_SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".json", ".sql"}
REQUIRED = {
    "capabilityId",
    "ownerDivision",
    "version",
    "contract",
    "permissions",
    "evidence",
}


class CompileError(ValueError):
    """Invalid or unsafe capability specification."""


def load_registry(path: Path = REGISTRY) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    divisions = payload.get("divisions", [])
    if payload.get("canonical_count") != 65 or len(divisions) != 65:
        raise CompileError(
            "canonical_masterbot_registry_must_contain_exactly_65_entries"
        )
    names, ids = [x.get("name") for x in divisions], [x.get("id") for x in divisions]
    if len(set(names)) != 65 or len(set(ids)) != 65 or any(not x for x in names):
        raise CompileError(
            "canonical_masterbot_registry_has_duplicate_or_missing_identity"
        )
    return payload


def extract_specs(markdown: str, source_path: str = "<memory>") -> list[dict[str, Any]]:
    specs = []
    for index, match in enumerate(FENCE.finditer(markdown), 1):
        try:
            spec = json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            raise CompileError(
                f"{source_path}: capability block {index}: invalid JSON: {exc}"
            ) from exc
        if not isinstance(spec, dict):
            raise CompileError(
                f"{source_path}: capability block {index} must be a JSON object"
            )
        specs.append(spec)
    return specs


def validate_spec(
    spec: dict[str, Any],
    division_names: set[str],
    source_path: str,
    source_sha256: str = "",
) -> dict[str, Any]:
    allowed = REQUIRED | {
        "implementation",
        "example",
        "costProfile",
        "latencyProfile",
        "reliability",
        "benchmarkEvidence",
        "securityClassification",
        "compatibleConsumers",
    }
    unknown = sorted(set(spec) - allowed)
    if unknown:
        raise CompileError(f"{source_path}: unsupported capability fields: {unknown}")
    missing = sorted(REQUIRED - set(spec))
    if missing:
        raise CompileError(
            f"{source_path}: missing required fields: {', '.join(missing)}"
        )
    if "example" in spec and not isinstance(spec["example"], bool):
        raise CompileError(f"{source_path}: example must be a boolean")
    ident = spec["capabilityId"]
    if not isinstance(ident, str) or not CAPABILITY_ID.fullmatch(ident):
        raise CompileError(f"{source_path}: invalid capabilityId")
    if spec["ownerDivision"] not in division_names:
        raise CompileError(
            f"{source_path}: ownerDivision is not in canonical 65-lane registry"
        )
    if not isinstance(spec["version"], str) or not SEMVER.fullmatch(spec["version"]):
        raise CompileError(f"{source_path}: version must be semantic version X.Y.Z")
    contract = spec["contract"]
    if (
        not isinstance(contract, dict)
        or not isinstance(contract.get("inputs"), list)
        or not isinstance(contract.get("outputs"), list)
    ):
        raise CompileError(
            f"{source_path}: contract.inputs and contract.outputs must be arrays"
        )
    if not contract["inputs"] or not contract["outputs"]:
        raise CompileError(
            f"{source_path}: contract inputs and outputs cannot be empty"
        )
    if not isinstance(spec["permissions"], list) or not all(
        isinstance(x, str) and x.strip() for x in spec["permissions"]
    ):
        raise CompileError(f"{source_path}: permissions must be non-empty strings")
    if not isinstance(spec["evidence"], list):
        raise CompileError(f"{source_path}: evidence must be an array")
    implementation = spec.get("implementation", {})
    if not isinstance(implementation, dict):
        raise CompileError(f"{source_path}: implementation must be an object")
    files = implementation.get("files", {})
    if not isinstance(files, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in files.items()
    ):
        raise CompileError(
            f"{source_path}: implementation.files must map paths to source strings"
        )
    safe_files = {}
    for name, content in files.items():
        rel = Path(name)
        if (
            rel.is_absolute()
            or ".." in rel.parts
            or not rel.parts
            or rel.parts[0] not in {"src", "tests"}
        ):
            raise CompileError(
                f"{source_path}: generated file must stay under src/ or tests/: {name}"
            )
        if rel.suffix.lower() not in ALLOWED_SUFFIXES or not content.strip():
            raise CompileError(
                f"{source_path}: unsupported or empty generated file: {name}"
            )
        safe_files[rel.as_posix()] = content
    source_files = [p for p in safe_files if p.startswith("src/")]
    test_files = [p for p in safe_files if p.startswith("tests/")]
    normalized = dict(spec)
    normalized["implementation"] = {"files": safe_files}
    normalized.update(
        {
            "compiler_status": (
                "candidate_ready_for_isolated_execution"
                if source_files and test_files
                else "specification_only"
            ),
            "source_markdown": source_path,
            "source_markdown_sha256": source_sha256,
            "generated_source_count": len(source_files),
            "generated_test_count": len(test_files),
            "mastery_claimed": False,
            "production_ready": False,
        }
    )
    return normalized


def discover_markdown(root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.md", "*.mdx"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    excluded = {".git", "node_modules", "vendor", "study_packs", "archive"}
    paths = []
    for raw in result.stdout.decode().split("\0"):
        if raw and not excluded.intersection(Path(raw).parts):
            path = root / raw
            if path.is_file():
                paths.append(path)
    return sorted(paths)


def compile_repository(
    root: Path = ROOT, output_dir: Path | None = None, write: bool = False
) -> dict[str, Any]:
    registry = load_registry(root / "config/masterbot-65-registry.json")
    names = {str(row["name"]) for row in registry["divisions"]}
    documents, records, errors, seen = discover_markdown(root), [], [], set()
    examples_ignored = 0
    for path in documents:
        relative = path.relative_to(root).as_posix()
        try:
            markdown_text = path.read_text(encoding="utf-8")
            markdown_hash = hashlib.sha256(markdown_text.encode("utf-8")).hexdigest()
            for spec in extract_specs(markdown_text, relative):
                if spec.get("example") is True:
                    examples_ignored += 1
                    continue
                record = validate_spec(spec, names, relative, markdown_hash)
                ident = record["capabilityId"]
                if ident in seen:
                    raise CompileError(
                        f"duplicate capabilityId across Markdown sources: {ident}"
                    )
                seen.add(ident)
                records.append(record)
        except (OSError, UnicodeError, CompileError) as exc:
            errors.append({"source": relative, "error": str(exc)})
    result = {
        "schema": "dreamco.markdown_capability_compilation.v1",
        "registry": "config/masterbot-65-registry.json",
        "canonical_lane_count": len(names),
        "markdown_documents_scanned": len(documents),
        "specifications_found": len(records) + len(errors),
        "valid_specifications": len(records),
        "example_blocks_ignored": examples_ignored,
        "candidate_ready": sum(
            x["compiler_status"] == "candidate_ready_for_isolated_execution"
            for x in records
        ),
        "specification_only": sum(
            x["compiler_status"] == "specification_only" for x in records
        ),
        "errors": errors,
        "mastery_claimed": False,
        "execution_performed": False,
        "release_authorized": False,
        "records": [
            {k: v for k, v in x.items() if k != "implementation"} for x in records
        ],
    }
    if write:
        if output_dir is None:
            raise CompileError("--write requires --output-dir")
        requested_output = output_dir if output_dir.is_absolute() else root / output_dir
        target_root, repo_root = requested_output.resolve(), root.resolve()
        if repo_root not in target_root.parents:
            raise CompileError("output directory must be inside repository")
        for record in records:
            target = target_root / record["capabilityId"]
            if target.exists():
                raise CompileError(
                    f"refusing to overwrite existing candidate: {target}"
                )
            target.mkdir(parents=True, exist_ok=False)
            (target / "capability.json").write_text(
                json.dumps(
                    {k: v for k, v in record.items() if k != "implementation"}, indent=2
                )
                + "\n"
            )
            for name, content in record["implementation"]["files"].items():
                destination = target / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(content, encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        result = compile_repository(
            args.repo_root.resolve(), args.output_dir, args.write
        )
    except (
        CompileError,
        OSError,
        subprocess.CalledProcessError,
        json.JSONDecodeError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(result, indent=2) + "\n"
    if args.report:
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
