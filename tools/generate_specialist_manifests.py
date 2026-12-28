"""Generate reviewable, unverified capability-manifest templates for specialist repos.

The generator never pushes to GitHub and never overwrites an existing manifest.
Templates are catalog metadata only; owners must review real entrypoints and operations.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_DEFAULT = ROOT / "config/specialist-repository-registry.json"
SCHEMA_DEFAULT = ROOT / "schemas/specialist-capability-manifest.schema.json"
MEDIA_REPOSITORY = "dreamco-media-studio"


def _title(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def build_manifest(row: dict[str, Any]) -> dict[str, Any]:
    slug = row.get("repository")
    capability_id = row.get("capability_id")
    domain = row.get("domain")
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError("invalid_repository_slug")
    if not isinstance(capability_id, str) or not re.fullmatch(r"dreamco\.[a-z0-9_]+", capability_id):
        raise ValueError("invalid_capability_id")
    if not isinstance(domain, str) or not domain.strip():
        raise ValueError("invalid_domain")
    description = (
        f"Catalogued specialist capability for the {domain.replace('_', ' ')} domain. "
        "Implementation and runtime verification remain pending owner review."
    )
    return {
        "schema": "dreamco.specialist_capability_manifest.v1",
        "manifest_version": "1.0.0",
        "repository": f"DreamCo-Technologies/{slug}",
        "name": _title(slug),
        "capability_id": capability_id,
        "domain": domain,
        "summary": description,
        "status": "catalogued",
        "implementation_status": "not_verified",
        "integration": {
            "orchestrator": "DreamCo-Technologies/Dreamcobots",
            "orchestrator_component": "Buddy OS / CommandCore",
            "orchestration_owner": "Dreamcobots",
            "local_orchestration": False,
            "routing_contract": "dreamco.specialist_task.v1",
            "result_contract": "dreamco.specialist_result.v1",
            "contract_status": "pending",
            "entrypoints": [],
            "supported_operations": [],
        },
        "capabilities": [
            {
                "id": capability_id,
                "description": description,
                "status": "catalogued",
                "evidence_refs": [],
            }
        ],
        "security": {
            "data_classification": "owner_review_required",
            "policy_check_required": True,
            "secrets": "never_commit_or_return_to_orchestrator",
            "external_side_effects": "disabled_until_explicit_approval",
            "paid_execution": "disabled_without_per_request_approval",
        },
        "verification": {
            "runtime_verified": False,
            "tests": [],
            "benchmarks": [],
            "last_verified_commit": None,
        },
        "notes": (
            "Generated from the Dreamcobots specialist catalog. This is a review template, "
            "not evidence of implementation, sandbox execution, benchmark success, or production readiness. "
            "The repository owner must replace empty entrypoints/operations with inspected source-backed values."
        ),
    }


def _validate(manifest: dict[str, Any], schema: dict[str, Any]) -> None:
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise RuntimeError("jsonschema is required: install jsonschema>=4.22,<5") from exc
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(manifest), key=lambda error: list(error.path))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise ValueError(f"manifest_schema_validation_failed: {details}")


def generate_manifests(
    catalog_path: str | Path = CATALOG_DEFAULT,
    schema_path: str | Path = SCHEMA_DEFAULT,
    output_dir: str | Path = "build/specialist-manifests",
    *,
    include_media_studio: bool = False,
    check_only: bool = False,
) -> list[Path]:
    catalog = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    if catalog.get("schema") != "dreamco.specialist_repository_registry.v1":
        raise ValueError("unsupported_specialist_registry_schema")
    rows = catalog.get("specialist_repositories", [])
    if len(rows) != 15:
        raise ValueError(f"expected_15_specialist_repositories_found_{len(rows)}")
    division_roster = set(catalog.get("division_roster", []))
    if not division_roster:
        raise ValueError("missing_canonical_division_roster")
    for row in rows:
        owners = row.get("division_owners", [])
        if not owners or set(owners) - division_roster:
            raise ValueError(f"invalid_division_owners_for_{row.get('repository', '<unknown>')}")
    destination = Path(output_dir)
    generated: list[Path] = []
    for row in rows:
        if row.get("repository") == MEDIA_REPOSITORY and not include_media_studio:
            continue
        manifest = build_manifest(row)
        _validate(manifest, schema)
        target = destination / row["repository"] / ".dreamco" / "capability.json"
        generated.append(target)
        if check_only:
            continue
        if target.exists():
            existing = json.loads(target.read_text(encoding="utf-8"))
            if existing == manifest:
                continue
            raise FileExistsError(f"refusing_to_overwrite_existing_manifest:{target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix="capability.", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(manifest, stream, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    return generated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG_DEFAULT)
    parser.add_argument("--schema", type=Path, default=SCHEMA_DEFAULT)
    parser.add_argument("--output-dir", type=Path, default=Path("build/specialist-manifests"))
    parser.add_argument("--include-media-studio", action="store_true")
    parser.add_argument("--check", action="store_true", help="Validate all templates without writing files.")
    args = parser.parse_args()
    paths = generate_manifests(
        args.catalog, args.schema, args.output_dir,
        include_media_studio=args.include_media_studio,
        check_only=args.check,
    )
    action = "Validated" if args.check else "Generated or preserved"
    print(f"{action} {len(paths)} specialist capability manifest template(s).")
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
