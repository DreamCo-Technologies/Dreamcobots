"""Generate the canonical, public-safe DreamCo command-center data bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
COMMAND_DATA = ROOT / "command-center" / "data"
WEBSITE_DATA = ROOT / "website" / "data" / "command-center"
REGISTRY = ROOT / "config" / "master_bot_registry.json"
BENCHMARK_INDEX = ROOT / "config" / "buddy-benchmark-index.json"
FLEET_E2E = ROOT / "website" / "data" / "bot-fleet-e2e.json"
ARENA_EVIDENCE_DB = ROOT / "artifacts" / "telemetry" / "buddy_evidence.db"

EVIDENCE_TAXONOMY = [
    "catalogued",
    "implemented",
    "sandbox_verified",
    "benchmark_verified",
    "regression_verified",
    "production_verified",
]
GENERATED_NAMES = [
    "repository-inventory.json",
    "bootcamp-readiness.json",
    "repository-browser.json",
    "legacy-bots.json",
    "project-coverage.json",
    "bots.json",
    "divisions.json",
    "capabilities.json",
    "benchmarks.json",
    "workflows.json",
    "system-health.json",
    "release-readiness.json",
    "index.json",
    "data-observability.json",
]
IGNORED_PARTS = {
    ".git",
    ".pytest_cache",
    "node_modules",
    "dist",
    ".cache",
    "__pycache__",
}
SECRET_NAME = re.compile(
    r"(^|/)(\.env($|\.)|.*\.(pem|p12|pfx|key)$|id_(rsa|ed25519)$)", re.IGNORECASE
)

AREA_RULES = {
    ".github": (
        "delivery",
        "GitHub collaboration, agents, and CI/CD",
        "workflow and repository maintainers",
    ),
    "App_bots": (
        "fleet_catalog",
        "canonical large bot profile catalog",
        "fleet registry maintainers",
    ),
    "original-bots": (
        "legacy_preserved",
        "historical bot sources retained for provenance and recovery",
        "legacy recovery pipeline",
    ),
    "bots": (
        "fleet_catalog",
        "curated human-readable specialist profiles",
        "fleet registry maintainers",
    ),
    "buddy": (
        "orchestration",
        "Buddy learning, frontier, sandbox, and autonomy packages",
        "Buddy orchestration maintainers",
    ),
    "buddy_os": (
        "runtime",
        "governed Buddy runtime, contracts, execution, and intelligence",
        "Buddy runtime maintainers",
    ),
    "server": ("runtime", "backend services and API routes", "backend maintainers"),
    "client": ("product_ui", "React product application", "frontend maintainers"),
    "website": (
        "public_ui",
        "static GitHub Pages experience and public-safe generated data",
        "public web maintainers",
    ),
    "shared": (
        "contracts",
        "cross-runtime types, schemas, and reusable contracts",
        "platform contract maintainers",
    ),
    "framework": (
        "shared_implementation",
        "reusable learning and orchestration primitives",
        "platform maintainers",
    ),
    "dreamco_platform": ("platform", "domain platform modules", "platform maintainers"),
    "config": (
        "configuration",
        "versioned policies, registries, and generated evidence",
        "registry and policy maintainers",
    ),
    "tools": (
        "tooling",
        "deterministic generators, audits, and validators",
        "developer tooling maintainers",
    ),
    "tests": (
        "verification",
        "automated regression, policy, integration, and contract evidence",
        "quality maintainers",
    ),
    "benchmarks": (
        "verification",
        "benchmark fixtures and task definitions",
        "evaluation maintainers",
    ),
    "evidence": (
        "evidence",
        "preserved benchmark and runtime evidence",
        "evaluation maintainers",
    ),
    "docs": (
        "documentation",
        "architecture, operations, and contributor guidance",
        "documentation maintainers",
    ),
    "command-center": (
        "generated_evidence",
        "canonical generated command-center artifacts",
        "command-center generator",
    ),
    "attached_assets": (
        "legacy_preserved",
        "repository assets retained at their referenced paths",
        "asset provenance maintainers",
    ),
    "DreamPayments": (
        "domain_runtime",
        "payment-domain implementation with strict approval gates",
        "payments maintainers",
    ),
    "money": (
        "legacy_preserved",
        "historical money-domain sources",
        "finance consolidation maintainers",
    ),
    "money_os": (
        "domain_runtime",
        "governed money-domain application",
        "finance maintainers",
    ),
}


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"Expected a JSON object: {path.relative_to(ROOT)}")
    return payload


def source_digest(paths: Iterable[Path]) -> str:
    checksum = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.as_posix()):
        checksum.update(path.relative_to(ROOT).as_posix().encode())
        checksum.update(b"\0")
        checksum.update(path.read_bytes())
        checksum.update(b"\0")
    return checksum.hexdigest()


def repository_files() -> list[Path]:
    """Return reproducible evidence files, excluding machine-local ignored data."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        candidates = [
            ROOT / value.decode("utf-8")
            for value in result.stdout.split(b"\0")
            if value
        ]
    except (FileNotFoundError, subprocess.CalledProcessError, UnicodeDecodeError):
        # Source archives may intentionally omit Git metadata.
        candidates = list(ROOT.rglob("*"))
    return sorted(
        (
            path
            for path in candidates
            if path.is_file()
            and not any(part in IGNORED_PARTS for part in path.relative_to(ROOT).parts)
            and COMMAND_DATA not in path.parents
            and WEBSITE_DATA not in path.parents
        ),
        key=lambda path: path.relative_to(ROOT).as_posix(),
    )


def artifact(schema: str, sources: list[Path], **values: Any) -> dict[str, Any]:
    return {
        "schema": schema,
        "evidence_taxonomy": EVIDENCE_TAXONOMY,
        "source_sha256": source_digest(sources),
        **values,
    }


def normalized_status(value: str, evidence_refs: list[str]) -> str:
    token = value.lower().strip()
    if token in EVIDENCE_TAXONOMY:
        status = token
    elif (
        "production" in token
        and ("verified" in token or "ready" in token)
        or any(
            word in token
            for word in ("runtime", "ready", "active", "implemented", "generated")
        )
    ):
        status = "implemented"
    else:
        status = "catalogued"
    if status != "catalogued" and not evidence_refs:
        return "catalogued"
    return status


def build_repository_inventory(files: list[Path]) -> dict[str, Any]:
    extensions = Counter((path.suffix.lower() or "[none]") for path in files)
    top_level = Counter(path.relative_to(ROOT).parts[0] for path in files)
    secret_named = sorted(
        path.relative_to(ROOT).as_posix()
        for path in files
        if SECRET_NAME.search(path.relative_to(ROOT).as_posix())
        and path.name != ".env.example"
    )
    sources = [ROOT / "AGENTS.md", ROOT / "package.json"]
    area_records = []
    for area, count in sorted(top_level.items()):
        kind, responsibility, owner = AREA_RULES.get(
            area,
            (
                "supporting",
                "supporting repository area; inspect local documentation and consumers before changing",
                "repository maintainers",
            ),
        )
        area_records.append(
            {
                "path": area,
                "file_count": count,
                "kind": kind,
                "responsibility": responsibility,
                "canonical_owner": owner,
                "change_rule": "preserve paths and consumers; change the canonical source and regenerate derived artifacts",
                "preservation": "preserve_in_place",
            }
        )
    return artifact(
        "dreamco.command_center.repository_inventory.v2",
        sources,
        summary={
            "tracked_and_untracked_files_scanned": len(files),
            "top_level_areas": len(top_level),
            "secret_named_files": len(secret_named),
        },
        files_by_extension=dict(sorted(extensions.items())),
        files_by_top_level_area=dict(sorted(top_level.items())),
        organization={
            "coverage": "all_scanned_files",
            "destructive_reorganization_allowed": False,
            "classified_file_count": sum(row["file_count"] for row in area_records),
            "areas": area_records,
        },
        security_observations={"secret_named_files": secret_named},
        status="implemented",
        evidence_refs=[
            "tools/generate_command_center_data.py",
            "tests/test_command_center_data.py",
        ],
    )


def build_fleet(
    registry: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    bots: list[dict[str, Any]] = []
    capabilities: dict[str, dict[str, Any]] = {}
    fleet_e2e = read_json(FLEET_E2E) if FLEET_E2E.exists() else {}
    division_bots: dict[str, list[str]] = defaultdict(list)
    for bot in registry.get("bots", []):
        identity = bot.get("identity", {})
        slug = identity.get("slug", "")
        division = identity.get("division", "unassigned")
        evidence_refs = sorted(
            {
                str(ref)
                for ref in bot.get("evidence", {}).values()
                if isinstance(ref, str)
            }
        )
        status = normalized_status(
            str(identity.get("catalog_status", "catalogued")), evidence_refs
        )
        bot_caps = []
        for capability in bot.get("capabilities", []):
            name = str(capability.get("name", "")).strip()
            if not name:
                continue
            cap_id = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            bot_caps.append(cap_id)
            record = capabilities.setdefault(
                cap_id,
                {
                    "id": cap_id,
                    "name": name,
                    "bot_ids": [],
                    "source_refs": [],
                    "evidence_refs": [],
                    "status": "catalogued",
                },
            )
            record["bot_ids"].append(slug)
            if capability.get("source"):
                record["source_refs"].append(str(capability["source"]))
            if capability.get("test_evidence"):
                record["evidence_refs"].append(str(capability["test_evidence"]))
            record["status"] = normalized_status(
                str(capability.get("evidence_level", "catalogued")),
                record["evidence_refs"],
            )
        bots.append(
            {
                "id": slug,
                "name": identity.get("display_name", slug),
                "division_id": division.lower().replace(" ", "-"),
                "category": identity.get("category", "uncategorized"),
                "status": status,
                "capability_ids": sorted(set(bot_caps)),
                "source_refs": sorted(
                    {
                        cap.get("source", "")
                        for cap in bot.get("capabilities", [])
                        if cap.get("source")
                    }
                ),
                "evidence_refs": evidence_refs,
            }
        )
        division_bots[division].append(slug)

    bot_by_id = {str(bot["id"]): bot for bot in bots}
    for profile in fleet_e2e.get("profiles", []):
        slug = str(profile.get("slug", "")).strip()
        division = str(profile.get("division", "unassigned")).strip()
        if not slug or not division:
            continue
        declared = int(profile.get("declaredCapabilityCount", 0))
        passed = int(profile.get("capabilityTestsPassed", 0))
        failed = int(profile.get("capabilityTestsFailed", 0))
        verified = (
            profile.get("status") == "sandbox_certified"
            and failed == 0
            and passed == declared
        )
        if slug in bot_by_id:
            bot = bot_by_id[slug]
            bot["division_id"] = division.lower().replace(" ", "-")
            bot["declared_capability_count"] = declared
            bot["capability_tests_passed"] = passed
            bot["capability_tests_failed"] = failed
            if verified:
                bot["status"] = "sandbox_verified"
                bot["source_refs"] = sorted(
                    set(
                        bot.get("source_refs", []) + ["website/data/bot-fleet-e2e.json"]
                    )
                )
                bot["evidence_refs"] = sorted(
                    set(
                        bot.get("evidence_refs", [])
                        + ["website/data/bot-fleet-e2e.json"]
                    )
                )
            continue
        bot = {
            "id": slug,
            "name": slug.replace("-", " ").title(),
            "division_id": division.lower().replace(" ", "-"),
            "category": "supplemental",
            "status": "sandbox_verified" if verified else "catalogued",
            "capability_ids": [],
            "declared_capability_count": declared,
            "capability_tests_passed": passed,
            "capability_tests_failed": failed,
            "source_refs": ["website/data/bot-fleet-e2e.json"],
            "evidence_refs": ["website/data/bot-fleet-e2e.json"] if verified else [],
        }
        bots.append(bot)
        bot_by_id[slug] = bot
        division_bots[division].append(slug)

    original_sources = sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "original-bots").rglob("*")
        if path.is_file()
    )
    for record in capabilities.values():
        record["bot_ids"] = sorted(set(record["bot_ids"]))
        record["source_refs"] = sorted(set(record["source_refs"]))
        record["evidence_refs"] = sorted(set(record["evidence_refs"]))
    bots.sort(key=lambda item: item["id"])
    capability_rows = sorted(capabilities.values(), key=lambda item: item["id"])
    if FLEET_E2E.exists():
        profiles_by_division: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for profile in fleet_e2e.get("profiles", []):
            name = str(profile.get("division", "")).strip()
            slug = str(profile.get("slug", "")).strip()
            if name and slug:
                profiles_by_division[name].append(profile)
        divisions = []
        for row in fleet_e2e.get("divisions", []):
            name = str(row.get("division", "")).strip()
            profiles = profiles_by_division.get(name, [])
            verified = bool(profiles) and all(
                profile.get("status") == "sandbox_certified"
                and int(profile.get("capabilityTestsFailed", 0)) == 0
                and int(profile.get("capabilityTestsPassed", 0))
                == int(profile.get("declaredCapabilityCount", -1))
                for profile in profiles
            )
            divisions.append(
                {
                    "id": name.lower().replace(" ", "-"),
                    "name": name,
                    "bot_ids": sorted(str(profile["slug"]) for profile in profiles),
                    "source_refs": ["website/data/bot-fleet-e2e.json"],
                    "status": "sandbox_verified" if verified else "catalogued",
                    "evidence_refs": [
                        "website/data/bot-fleet-e2e.json",
                        "reports/BOT_FLEET_E2E.md",
                    ],
                }
            )
    else:
        divisions = [
            {
                "id": str(row.get("name", "")).lower().replace(" ", "-"),
                "name": row.get("name"),
                "bot_ids": sorted(division_bots.get(str(row.get("name", "")), [])),
                "source_refs": [row.get("source")],
                "status": "implemented",
                "evidence_refs": ["config/master_bot_registry.json"],
            }
            for row in registry.get("divisions", [])
        ]
    sources = [
        REGISTRY,
        *([FLEET_E2E] if FLEET_E2E.exists() else []),
        *[ROOT / ref for ref in original_sources],
    ]
    bot_payload = artifact(
        "dreamco.command_center.bots.v1",
        sources,
        summary={
            "registered_bots": len(bots),
            "canonical_bots": len(registry.get("bots", [])),
            "supplemental_e2e_profiles": max(
                0, len(bots) - len(registry.get("bots", []))
            ),
            "declared_capability_tests": int(
                fleet_e2e.get("summary", {}).get("declaredCapabilitiesTested", 0)
            ),
            "preserved_original_bot_files": len(original_sources),
        },
        original_bot_sources=original_sources,
        items=bots,
    )
    division_payload = artifact(
        "dreamco.command_center.divisions.v1",
        [REGISTRY, FLEET_E2E] if FLEET_E2E.exists() else [REGISTRY],
        summary={"registered_divisions": len(divisions)},
        items=divisions,
    )
    capability_payload = artifact(
        "dreamco.command_center.capabilities.v1",
        [REGISTRY],
        summary={
            "unique_capabilities": len(capability_rows),
            "bot_capability_edges": sum(len(row["capability_ids"]) for row in bots),
            "declared_capability_tests": int(
                fleet_e2e.get("summary", {}).get("declaredCapabilitiesTested", 0)
            ),
            "supplemental_declared_capability_tests": max(
                0,
                int(fleet_e2e.get("summary", {}).get("declaredCapabilitiesTested", 0))
                - sum(len(row["capability_ids"]) for row in bots),
            ),
        },
        items=capability_rows,
    )
    return bot_payload, division_payload, capability_payload


def build_benchmarks() -> dict[str, Any]:
    source = read_json(BENCHMARK_INDEX)
    items = []
    for row in source.get("programs", []):
        evidence_refs = [
            value
            for key, value in row.items()
            if key in {"generator", "public_page", "public_data"}
            and isinstance(value, str)
        ]
        items.append(
            {
                **row,
                "status": normalized_status(
                    str(row.get("status", "catalogued")), evidence_refs
                ),
                "evidence_refs": sorted(evidence_refs),
            }
        )
    # Keep the public Command Center snapshot fail-closed when the private
    # SQLite evidence artifact has not been materialized in this checkout.
    from scripts.generate_language_arena_leaderboard import build_leaderboard

    arena = build_leaderboard(ARENA_EVIDENCE_DB)
    return artifact(
        "dreamco.command_center.benchmarks.v1",
        [BENCHMARK_INDEX, ROOT / "scripts" / "generate_language_arena_leaderboard.py"],
        summary={
            "registered_benchmark_programs": len(items),
            "executed_in_this_generation": 0,
        },
        truth="The catalog does not claim a benchmark ran; language-arena results are included only when verified SQLite evidence is available.",
        items=sorted(items, key=lambda item: str(item.get("id", ""))),
        language_arena=arena,
    )


def build_workflows() -> dict[str, Any]:
    paths = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
    items = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        name_match = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
        items.append(
            {
                "id": path.stem,
                "name": name_match.group(1).strip(" \"'") if name_match else path.stem,
                "source_refs": [path.relative_to(ROOT).as_posix()],
                "status": "implemented",
                "evidence_refs": [path.relative_to(ROOT).as_posix()],
                "execution_status": "not_checked_by_offline_generator",
            }
        )
    return artifact(
        "dreamco.command_center.workflows.v1",
        paths,
        summary={"workflow_definitions": len(items), "live_runs_checked": 0},
        items=items,
    )


def build_repository_browser() -> dict[str, Any]:
    """Index every tracked path, including generated evidence, without copying contents."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True
        )
        paths = sorted(
            {value.decode("utf-8") for value in result.stdout.split(b"\0") if value}
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        paths = sorted(
            path.relative_to(ROOT).as_posix()
            for path in ROOT.rglob("*")
            if path.is_file()
            and not any(part in IGNORED_PARTS for part in path.relative_to(ROOT).parts)
        )
    items = []
    for path in paths:
        area = path.split("/")[0] if "/" in path else "(root)"
        protected = bool(SECRET_NAME.search(path))
        kind, _description, _ = AREA_RULES.get(
            area, ("supporting", "Supporting repository file", "repository maintainers")
        )
        items.append({"path": path, "area": area, "kind": kind, "protected": protected})
    pages = [
        path[len("website/") :]
        for path in paths
        if path.startswith("website/") and path.endswith(".html")
    ]
    return {
        "schema": "dreamco.command_center.repository_browser.v1",
        "scope": "Every Git-tracked path, including generated artifacts. File existence is not execution evidence.",
        "summary": {
            "files": len(items),
            "pages": len(pages),
            "protected_paths": sum(row["protected"] for row in items),
        },
        "areas": [
            {
                "id": area,
                "description": AREA_RULES.get(
                    area,
                    (
                        "supporting",
                        "Supporting repository files",
                        "repository maintainers",
                    ),
                )[1],
            }
            for area in sorted({row["area"] for row in items})
        ],
        "items": items,
        "pages": pages,
    }


def build_bootcamp_readiness() -> dict[str, Any]:
    """Build public, source-bound curriculum evidence; never infer trained models."""
    sys.path.insert(0, str(ROOT))
    from buddy.learning.web_learning_curriculum import (
        public_summary as web_learning_summary,
    )
    from scripts.build_bootcamp_learning_maps import build as build_learning_maps
    from scripts.build_curriculum_ownership_manifest import build as build_ownership
    from scripts.build_dreamco_curriculum import SOURCE
    from scripts.build_dreamco_curriculum import build as compile_curriculum
    from scripts.validate_bootcamp_release_contract import validate_release

    catalog_path = ROOT / "config/generated/canonical-120-division-catalog.json"
    blueprint = read_json(SOURCE)
    curriculum = compile_curriculum(blueprint)
    catalog = read_json(catalog_path)
    ownership = build_ownership(curriculum)
    maps = build_learning_maps()
    errors = validate_release(blueprint, curriculum, catalog, ownership)
    rows = catalog.get("divisions", [])
    counts = Counter(row.get("division_type") for row in rows)
    # Catalog labels are descriptive only. Neither a label nor an artifact path
    # proves that a signed checkpoint, holdout evaluation, or release exists.
    known_status = {
        "SPECIFIED_NOT_TRAINED",
        "TRAINED",
        "TRAINED_VERIFIED",
        "PRODUCTION_READY",
    }
    labels = Counter()
    for row in rows:
        label = row.get("model_status")
        labels[label if label in known_status else "UNKNOWN"] += 1
    source_paths = [
        SOURCE,
        catalog_path,
        ROOT / "scripts/build_dreamco_curriculum.py",
        ROOT / "scripts/build_bootcamp_learning_maps.py",
        ROOT / "scripts/build_curriculum_ownership_manifest.py",
        ROOT / "scripts/validate_bootcamp_release_contract.py",
        ROOT / "scripts/validate_120_division_education_contract.py",
        ROOT / "scripts/validate_curriculum_completeness.py",
        ROOT / "scripts/validate_original_content.py",
        ROOT / "scripts/run_bootcamp_mastery_evaluations.py",
        ROOT / "buddy/datasets/image_distillation.py",
        ROOT / "buddy/training/vision_training.py",
        ROOT / "buddy/evaluation/vision_evaluator.py",
        ROOT / "buddy/training/training_gate.py",
        ROOT / "stages/05_model_foundry/train_weights.py",
        ROOT / "buddy/models/division_release_gate.py",
        ROOT / "tools/generate_command_center_data.py",
        ROOT / "config/buddy-web-learning-curriculum.json",
        ROOT / "buddy/learning/web_learning_curriculum.py",
        ROOT / "buddy/knowledge/authorized_web_ingestion.py",
        ROOT / "buddy/training/web_candidate_intake.py",
    ]
    present = [path for path in source_paths if path.is_file()]
    modules = {
        path.relative_to(ROOT).as_posix(): path.is_file()
        for path in source_paths
        if path.parts[-2]
        in {"datasets", "training", "evaluation", "05_model_foundry", "models"}
    }
    # The compiled ownership manifest is candidate-only; no trusted publication,
    # mastery or model-release ledger is ingested by this public generator.
    candidate_status = "BLOCKED"
    if not errors and len(present) == len(source_paths):
        candidate_status = "PASS_CANDIDATES_ONLY"
    return artifact(
        "dreamco.command_center.bootcamp_readiness.v1",
        present,
        status="catalogued",
        source_files=[
            {
                "path": path.relative_to(ROOT).as_posix(),
                "sha256": digest_bytes(path.read_bytes()),
            }
            for path in sorted(present)
        ],
        missing_source_files=[
            path.relative_to(ROOT).as_posix()
            for path in source_paths
            if not path.is_file()
        ],
        summary={
            "independent_training_targets": len(rows),
            "masterbot_targets": counts["masterbot"],
            "domain_model_targets": counts["domain"],
            "colleges": len(blueprint.get("colleges", [])),
            "levels": len(blueprint.get("levels", [])),
            "course_blueprints": curriculum["summary"]["course_count"],
            "original_lesson_drafts": curriculum["summary"]["lesson_count"],
            "candidate_ownership_assets": ownership["summary"]["asset_count"],
            "candidate_ownership_verified": ownership["summary"][
                "verified_ownership_count"
            ],
            "division_learning_map_suggestions": maps["summary"]["mapped_suggestions"],
            "division_learning_map_unmapped": maps["summary"]["unmapped"],
            "owner_approved_division_map_candidates": maps["summary"][
                "owner_approved_mappings"
            ],
            "catalog_model_status_counts": dict(sorted(labels.items())),
        },
        validation={
            "candidate_release_contract": candidate_status,
            "candidate_release_error_count": len(errors),
            "scope": "in-process curriculum, ownership candidate and catalog integrity checks; not a CI receipt",
        },
        verified_evidence={
            "published_courses": None,
            "rights_approved_assets": None,
            "originality_reviewed_assets": None,
            "course_test_execution": None,
            "mastery_awards": None,
            "trained_full_weight_models": None,
            "vision_model_training": None,
            "production_verified_targets": None,
            "availability": "NO_TRUSTED_PUBLIC_VERIFICATION_LEDGER_INGESTED",
        },
        module_presence=modules,
        web_learning_modules=web_learning_summary(),
        truth={
            "catalog_status_is_not_training_evidence": True,
            "training_jobs_started_by_generator": False,
            "private_weights_or_dataset_rows_exposed": False,
            "production_ready": False,
        },
        blockers=[
            "Rights, originality, course tests, publication, mastery, training and release require independently verified receipts.",
            "Public verification ledger data is not ingested; unavailable counts are unknown, not zero.",
            "Source module presence and candidate contract validation are not executed training or production verification.",
        ],
    )


def build_bundle() -> dict[str, dict[str, Any]]:
    files = repository_files()
    registry = read_json(REGISTRY)
    bots, divisions, capabilities = build_fleet(registry)
    sys.path.insert(0, str(ROOT))
    from tools.build_command_center_data_observability import (
        build as build_data_observability,
    )
    from tools.normalize_legacy_portfolios import build_legacy_portfolios

    legacy = build_legacy_portfolios(ROOT, registry)
    payloads = {
        "repository-inventory.json": build_repository_inventory(files),
        "bootcamp-readiness.json": build_bootcamp_readiness(),
        "repository-browser.json": build_repository_browser(),
        "legacy-bots.json": legacy,
        "project-coverage.json": read_json(
            ROOT / "config/project-feature-coverage.json"
        ),
        "bots.json": bots,
        "divisions.json": divisions,
        "capabilities.json": capabilities,
        "benchmarks.json": build_benchmarks(),
        "workflows.json": build_workflows(),
        "data-observability.json": build_data_observability(),
    }
    status_counts = Counter()
    for payload in payloads.values():
        if payload.get("status") in EVIDENCE_TAXONOMY:
            status_counts[payload["status"]] += 1
        status_counts.update(
            item.get("status")
            for item in payload.get("items", [])
            if item.get("status") in EVIDENCE_TAXONOMY
        )
    health = artifact(
        "dreamco.command_center.system_health.v1",
        [REGISTRY, BENCHMARK_INDEX, ROOT / "package.json"],
        summary={
            "status_counts": {
                status: status_counts.get(status, 0) for status in EVIDENCE_TAXONOMY
            },
            "generator_status": "sandbox_verified",
            "live_provider_checks": 0,
            "production_checks": 0,
        },
        checks=[
            {
                "id": "registry-loaded",
                "status": "sandbox_verified",
                "evidence_refs": ["tests/test_command_center_data.py"],
            },
            {
                "id": "taxonomy-enforced",
                "status": "sandbox_verified",
                "evidence_refs": ["tests/test_command_center_data.py"],
            },
            {
                "id": "deterministic-output",
                "status": "sandbox_verified",
                "evidence_refs": ["tests/test_command_center_data.py"],
            },
        ],
    )
    readiness = artifact(
        "dreamco.command_center.release_readiness.v1",
        [ROOT / "package.json", ROOT / "tools" / "production_readiness_gate.py"],
        overall_status="implemented",
        production_ready=False,
        blockers=[
            "Live provider, deployment, and production checks are outside this offline generation step.",
            "Merge-level and strict production-readiness suites must pass in CI before promotion.",
        ],
        required_commands=[
            "npm run test:command-center",
            "npm run test:repository",
            "npm run production:readiness:strict",
        ],
        evidence_refs=[
            "tools/production_readiness_gate.py",
            ".github/workflows/command-center-index.yml",
        ],
    )
    payloads["system-health.json"] = health
    payloads["release-readiness.json"] = readiness
    entries = []
    for name, payload in sorted(payloads.items()):
        body = canonical_json(payload).encode()
        entries.append(
            {
                "name": name,
                "schema": payload["schema"],
                "sha256": digest_bytes(body),
                "bytes": len(body),
            }
        )
    payloads["index.json"] = artifact(
        "dreamco.command_center.index.v1",
        [REGISTRY, BENCHMARK_INDEX, ROOT / "tools" / "generate_command_center_data.py"],
        summary={
            "artifacts": len(entries),
            "bots": bots["summary"]["registered_bots"],
            "divisions": divisions["summary"]["registered_divisions"],
            "capabilities": capabilities["summary"]["unique_capabilities"],
            "benchmark_programs": payloads["benchmarks.json"]["summary"][
                "registered_benchmark_programs"
            ],
            "workflows": payloads["workflows.json"]["summary"]["workflow_definitions"],
        },
        artifacts=entries,
    )
    return payloads


def write_or_check(payloads: dict[str, dict[str, Any]], check: bool) -> list[str]:
    stale = []
    for directory in (COMMAND_DATA, WEBSITE_DATA):
        if not check:
            directory.mkdir(parents=True, exist_ok=True)
        for name in GENERATED_NAMES:
            path = directory / name
            expected = (
                canonical_json(payloads[name])
                if directory == COMMAND_DATA or name == "data-observability.json"
                else json.dumps(
                    payloads[name],
                    separators=(",", ":"),
                    sort_keys=True,
                    ensure_ascii=False,
                )
                + "\n"
            )
            if check:
                if not path.exists() or path.read_text(encoding="utf-8") != expected:
                    stale.append(path.relative_to(ROOT).as_posix())
            else:
                path.write_text(expected, encoding="utf-8")
    return stale


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check", action="store_true", help="Fail when committed artifacts are stale"
    )
    args = parser.parse_args()
    payloads = build_bundle()
    stale = write_or_check(payloads, args.check)
    if stale:
        print("Command-center artifacts are stale or missing:", file=sys.stderr)
        print("\n".join(f"- {path}" for path in stale), file=sys.stderr)
        return 1
    action = "validated" if args.check else "generated"
    print(f"Command-center data {action}: {len(payloads)} artifacts in 2 destinations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
