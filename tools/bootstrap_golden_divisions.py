#!/usr/bin/env python3
"""Create missing Golden Division scaffolds from the canonical 65-MasterBot registry."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config" / "masterbot-65-registry.json"
DEFAULT_OUTPUT = ROOT / "divisions"


def folder_name(number: int, name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.casefold()).strip("_")
    return f"{number:03d}_{slug}"


def render_files(number: int, name: str) -> dict[str, str]:
    division_id = folder_name(number, name)
    manifest = {
        "schema_version": "1.0.0",
        "division_id": division_id,
        "division_number": number,
        "division_name": name,
        "owner_repo": "DreamCo-Technologies/Dreamcobots",
        "lifecycle_stage": "DISCOVERED",
        "onet_tags": [],
        "capabilities": [],
        "forbidden_actions": [
            "unapproved_external_write",
            "unverified_hardware_actuation",
            "unapproved_publish_or_spend",
            "credential_or_secret_disclosure",
        ],
        "required_permissions": [],
        "entrypoint": "src.engine:DivisionEngine",
        "evidence": [],
    }
    io_contract = {
        "schema_version": "1.0.0",
        "input_schema": {
            "type": "object",
            "required": ["action"],
            "properties": {
                "action": {"type": "string"},
                "task_prompt": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "output_schema": {
            "type": "object",
            "required": ["status", "division_id", "domain_capabilities_verified"],
            "properties": {
                "status": {"type": "string"},
                "division_id": {"type": "string"},
                "domain_capabilities_verified": {"type": "boolean"},
            },
            "additionalProperties": True,
        },
    }
    engine = f'''"""Thin adapter for {name}; domain logic is intentionally not claimed."""
from pathlib import Path
from buddy.runtime.golden_division import GoldenDivisionEngine


class DivisionEngine(GoldenDivisionEngine):
    def __init__(self, division_dir: Path | None = None):
        super().__init__(division_dir or Path(__file__).resolve().parents[1])


if __name__ == "__main__":
    import json
    import sys
    payload = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {{"action": "health_check"}}
    print(json.dumps(DivisionEngine().run(payload), indent=2))
'''
    synthesizer = f'''"""Clean-room synthesis adapter for {name}; templates must be authored and rights-reviewed."""
from pathlib import Path
import json
from buddy.runtime.golden_division import generate_synthetic_examples


def generate(templates, *, seed, holdout_fraction=0.2):
    manifest_path = Path(__file__).resolve().parents[1] / ".dreamco" / "capability.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return generate_synthetic_examples(
        templates, division_id=manifest["division_id"], seed=seed,
        holdout_fraction=holdout_fraction,
    )
'''
    evaluator = '''"""Evidence-honest fixture evaluator; passing fixtures do not certify a domain."""
from buddy.runtime.golden_division import evaluate_cases


def evaluate(cases, *, evaluation_id):
    return evaluate_cases(cases, evaluation_id=evaluation_id)
'''
    contract_test = '''import json
from pathlib import Path

from buddy.runtime.golden_division import validate_json_schema

DIVISION_ROOT = Path(__file__).resolve().parents[1]


def test_manifest_and_io_contract_are_valid_objects():
    manifest = json.loads((DIVISION_ROOT / ".dreamco" / "capability.json").read_text(encoding="utf-8"))
    contract = json.loads((DIVISION_ROOT / "schemas" / "io_contract.json").read_text(encoding="utf-8"))
    assert manifest["lifecycle_stage"] == "DISCOVERED"
    assert manifest["capabilities"] == []
    assert contract["input_schema"]["type"] == "object"
    assert contract["output_schema"]["type"] == "object"
    assert validate_json_schema({"action": "health_check"}, contract["input_schema"]) == []
'''
    execution_test = '''import importlib.util
from pathlib import Path

DIVISION_ROOT = Path(__file__).resolve().parents[1]


def load_engine():
    source = DIVISION_ROOT / "src" / "engine.py"
    spec = importlib.util.spec_from_file_location(f"golden_division_{DIVISION_ROOT.name}", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DivisionEngine()


def test_baseline_health_check_is_not_domain_certification():
    receipt = load_engine().run({"action": "health_check"})
    assert receipt["status"] == "BASELINE_ONLY"
    assert receipt["output_summary"]["domain_capabilities_verified"] is False
    assert len(receipt["receipt_sha256"]) == 64


def test_unimplemented_domain_action_fails_closed():
    receipt = load_engine().run({"action": "execute_domain_task", "task_prompt": "synthetic test"})
    assert receipt["status"] == "NOT_IMPLEMENTED"
    assert receipt["output_summary"]["domain_capabilities_verified"] is False
'''
    readme = f'''# {name}

- Canonical MasterBot ID: {number:03d}
- Division folder ID: {division_id}
- Owner: DreamCo-Technologies/Dreamcobots
- Current lifecycle: DISCOVERED

This is generated baseline scaffolding, not a completed specialist implementation. The health check verifies only that the shared runtime and manifest load. Domain actions return NOT_IMPLEMENTED until an owner-reviewed implementation, domain tests, and sandbox evidence are added.

Run from the repository root:

    python divisions/{division_id}/src/engine.py '{{"action":"health_check"}}'

Synthetic examples are not approved for model training or sale by default. Holdout records must remain isolated from training and tuning.
'''
    return {
        ".dreamco/capability.json": json.dumps(manifest, indent=2) + "\n",
        "src/__init__.py": '"""Generated adapter package."""\n',
        "src/engine.py": engine,
        "src/synthesizer.py": synthesizer,
        "src/evaluator.py": evaluator,
        "schemas/io_contract.json": json.dumps(io_contract, indent=2) + "\n",
        "tests/test_contract.py": contract_test,
        "tests/test_execution.py": execution_test,
        "README.md": readme,
    }


def bootstrap(registry_path: Path, output_dir: Path, *, apply: bool = False) -> dict[str, Any]:
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    rows = data.get("divisions") if isinstance(data, dict) else None
    if not isinstance(rows, list) or data.get("canonical_count") != 65 or len(rows) != 65:
        raise ValueError("canonical MasterBot registry must contain exactly 65 declared divisions")
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("every canonical registry division must be an object")
    ids = [row.get("id") for row in rows]
    names = [row.get("name") for row in rows]
    if (
        any(not isinstance(value, int) or isinstance(value, bool) for value in ids)
        or any(not isinstance(value, str) or not value.strip() for value in names)
        or sorted(ids) != list(range(1, 66))
        or len(set(names)) != 65
    ):
        raise ValueError("canonical registry IDs and names must be unique and contiguous from 1 to 65")

    if output_dir.exists() and output_dir.is_symlink():
        raise ValueError("output directory must not be a symlink")
    root = output_dir.resolve()
    root.mkdir(parents=True, exist_ok=True) if apply else None
    created: list[str] = []
    preserved: list[str] = []
    conflicts: list[str] = []
    planned: list[str] = []
    for row in sorted(rows, key=lambda item: item["id"]):
        folder = root / folder_name(row["id"], row["name"])
        if folder.exists() and folder.is_symlink():
            conflicts.append(f"{folder}: symlinked division folder is not permitted")
            continue
        if folder.exists() and not folder.is_dir():
            conflicts.append(f"{folder}: existing path is not a directory; left untouched")
            continue
        files = render_files(row["id"], row["name"])
        for relative, content in files.items():
            target = folder / relative
            planned.append(str(target))
            parents = [target.parent, *target.parent.parents]
            if any(parent != root and parent.is_symlink() for parent in parents):
                conflicts.append(f"{target}: symlinked parent path is not permitted; left untouched")
                continue
            try:
                target.resolve(strict=False).relative_to(root)
            except ValueError:
                conflicts.append(f"{target}: path escapes output directory; left untouched")
                continue
            if target.exists() or target.is_symlink():
                if target.is_symlink() or not target.is_file():
                    conflicts.append(f"{target}: existing path is not a regular file; left untouched")
                else:
                    preserved.append(str(target))
                continue
            if apply:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                created.append(str(target))
    return {
        "schema": "dreamco.golden_division_bootstrap_report.v1",
        "status": "CONFLICT" if conflicts else ("APPLIED" if apply else "DRY_RUN"),
        "canonical_divisions": len(rows),
        "planned_files": len(planned),
        "created_files": len(created),
        "preserved_files": len(preserved),
        "conflicts": conflicts,
        "apply": apply,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--apply", action="store_true", help="write missing files; existing files are never overwritten")
    args = parser.parse_args()
    report = bootstrap(args.registry, args.output_dir, apply=args.apply)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if report["status"] == "CONFLICT" else 0


if __name__ == "__main__":
    raise SystemExit(main())
