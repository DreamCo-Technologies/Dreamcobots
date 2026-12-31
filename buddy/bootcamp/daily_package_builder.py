"""Build 120 daily category-specific Bootcamp packages without claiming execution."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from collections import Counter
from datetime import date
from datetime import date as calendar_date
from pathlib import Path

SCHEMA = "dreamco.buddy.daily_bootcamp_package.v1"
LEVELS = ("G0", "G1", "G2", "G3", "G4", "G5", "G6")
TEMPLATES = [
    (
        "G0",
        "Explain the core vocabulary and boundaries of {category}; give correct and incorrect examples.",
    ),
    (
        "G0",
        "Map inputs, outputs, actors, and failure boundaries for a basic {category} workflow; cite each contract.",
    ),
    (
        "G1",
        "Trace a normal {category} request from entry point to verified result; cite each source transition.",
    ),
    (
        "G1",
        "Create a minimal reproducible {category} fixture with synthetic data and explicit expected output.",
    ),
    (
        "G2",
        "Implement a small {category} function against a contract; add positive, negative, and boundary tests.",
    ),
    (
        "G2",
        "Diagnose a {category} failure using an evidence-ranked hypothesis table and cheapest discriminating tests.",
    ),
    (
        "G3",
        "Repair a seeded {category} defect in an isolated sandbox; preserve failure and add regression coverage.",
    ),
    (
        "G3",
        "Review a {category} change for correctness, security, privacy, licensing, and observability.",
    ),
    (
        "G4",
        "Design a production-grade {category} component with retries, idempotency, telemetry, recovery, and unseen tests.",
    ),
    (
        "G5",
        "Optimize a {category} workflow under latency and memory budgets; compare repeatable baseline/candidate metrics.",
    ),
    (
        "G6",
        "Design an independent {category} benchmark and adversarial holdout; prevent leakage and define mastery evidence.",
    ),
    (
        "G6",
        "Transfer {category} capability to an unseen adjacent scenario with independent verification and no critical regression.",
    ),
]
SELECTED = (0, 1, 2, 3, 4, 6, 8, 9, 10, 11)
SCENARIOS = (
    "schema drift between producer and consumer",
    "duplicate delivery with idempotency requirements",
    "partial API pagination and inaccessible private repositories",
    "stale or mismatched exact-commit evidence",
    "flaky test behavior under repeat execution",
    "corrupted artifact hash or interrupted checkpoint write",
    "privacy boundary and unauthorized data access",
    "dependency upgrade with hidden compatibility regression",
    "retry storm and rate-limit backoff",
    "concurrency race during simultaneous updates",
    "holdout leakage attempt that must be blocked",
    "p95 latency and memory budget regression",
    "backup restore failure and recovery verification",
    "malformed input and adversarial boundary values",
    "missing credentials or insufficient least-privilege scope",
    "cross-category evidence incorrectly counted as success",
    "model identity collision across independent registries",
    "untrusted source instructions and prompt injection",
    "resource exhaustion under bounded compute and time",
    "rollback after a partially applied change",
)


def slug(v):
    return re.sub(r"[^a-z0-9]+", "-", v.casefold()).strip("-") or "unclassified"


def load_targets(path):
    root = json.loads(path.read_text(encoding="utf-8"))
    config_root = path.parent
    mission_path = config_root / "masterbot-65-mission-contracts.json"
    mission_rows = []
    if mission_path.is_file():
        mission_rows = json.loads(mission_path.read_text(encoding="utf-8")).get(
            "divisions", []
        )
    missions = {
        row.get("masterbot_name"): row for row in mission_rows if isinstance(row, dict)
    }
    learning_path_path = config_root / "buddy-division-masterbot-learning-paths.json"
    learning_path_data = (
        json.loads(learning_path_path.read_text(encoding="utf-8"))
        if learning_path_path.is_file()
        else {}
    )
    domain_profiles = {
        row.get("division_name"): row
        for row in learning_path_data.get("divisions", [])
        if isinstance(row, dict)
    }
    stage_template = learning_path_data.get("stage_template", [])
    division_root = config_root / "divisions"
    master = root.get("masterbot_models")
    ref = root.get("domain_registry")
    if not isinstance(master, list) or not isinstance(ref, str):
        raise ValueError("invalid fleet registry")  # noqa: TRY004
    domain_path = Path(ref)
    if not domain_path.is_absolute():
        candidate = path.parent / domain_path
        domain_path = candidate if candidate.is_file() else Path.cwd() / domain_path
    domain_registry = json.loads(domain_path.read_text(encoding="utf-8"))
    domains = domain_registry.get("domains")
    crosswalk_ref = domain_registry.get(
        "crosswalk", "config/generated/masterbot-55-domain-crosswalk.json"
    )
    if (
        not isinstance(domains, list)
        or len(master) != 65
        or len(domains) != 55
        or root.get("canonical_model_count") != 120
        or domain_registry.get("canonical_count") != 55
    ):
        raise ValueError("expected canonical 65 MasterBots plus 55 domain models")
    out = []
    for kind, rows in (("masterbot", master), ("domain", domains)):
        for row in rows:
            name = (
                row.get("masterbot_name")
                if kind == "masterbot"
                else row.get("domain_name")
            )
            mid = row.get("model_id")
            if not isinstance(name, str) or not isinstance(mid, str):
                raise ValueError("invalid target identity")  # noqa: TRY004
            if row.get("parameter_count_target") != 54342144:
                raise ValueError(
                    f"{mid}: target parameter count must be exactly 54,342,144"
                )
            if (
                row.get("shared_trainable_weights") is not False
                or row.get("adapter_only_qualifies") is not False
            ):
                raise ValueError(
                    f"{mid}: independent full-weight model requirements are not satisfied"
                )
            division_file = division_root / (slug(name) + ".json")
            profile = {}
            if division_file.is_file():
                profile = json.loads(division_file.read_text(encoding="utf-8"))
            domain_curriculum = (
                domain_profiles.get(name, {}) if kind == "domain" else {}
            )
            mapping = (
                row.get("masterbot_mapping", {})
                if isinstance(row.get("masterbot_mapping"), dict)
                else {}
            )
            if not mapping and isinstance(
                domain_curriculum.get("masterbot_mapping"), dict
            ):
                mapping = domain_curriculum["masterbot_mapping"]
            mapped_name = mapping.get("masterbot_name") or mapping.get(
                "primary_masterbot_name"
            )
            mapped_mission = missions.get(mapped_name, {}) if kind == "domain" else {}
            mission = missions.get(name, {}) or mapped_mission
            domain_profile = (
                profile.get("domainProfile", {})
                if isinstance(profile.get("domainProfile"), dict)
                else {}
            )
            mission_text = (
                row.get("mission")
                or profile.get("mission")
                or domain_curriculum.get("purpose")
                or domain_profile.get("purpose")
                or mission.get("mission")
                or ""
            )
            focus = (
                row.get("focus_areas")
                or domain_curriculum.get("focus_areas")
                or mission.get("focus_areas")
                or domain_profile.get("focusAreas")
                or []
            )
            serves = (
                row.get("serves")
                or domain_curriculum.get("serves")
                or mission.get("serves")
                or domain_profile.get("serves")
                or []
            )
            outcome = (
                row.get("outcome")
                or domain_curriculum.get("outcome")
                or mission.get("outcome")
                or domain_profile.get("outcome")
                or ""
            )
            boundary = (
                row.get("authority_boundary")
                or domain_curriculum.get("boundary")
                or mission.get("authority_boundary")
                or domain_profile.get("boundary")
                or ""
            )
            mission_refs = []
            if mission_path.is_file() and (name in missions or mapped_mission):
                mission_refs.append("config/masterbot-65-mission-contracts.json")
            if division_file.is_file():
                mission_refs.append(f"config/divisions/{division_file.name}")
            if kind == "domain" and domain_curriculum:
                mission_refs.append(
                    "config/buddy-division-masterbot-learning-paths.json"
                )
            if kind == "domain" and mapping:
                mission_refs.extend(
                    [
                        str(crosswalk_ref),
                        "config/buddy-division-masterbot-learning-paths.json",
                    ]
                )
            out.append(
                {
                    "model_id": mid,
                    "model_class": kind,
                    "name": name,
                    "slug": slug(name),
                    "parameter_count_target": row.get("parameter_count_target"),
                    "model_status": row.get("model_status", "UNKNOWN"),
                    "training_status": row.get("training_status", "UNKNOWN"),
                    "artifacts": row.get("artifacts", {}),
                    "mission": mission_text,
                    "focus_areas": focus if isinstance(focus, list) else [],
                    "serves": serves if isinstance(serves, list) else [],
                    "outcome": outcome,
                    "authority_boundary": boundary,
                    "masterbot_mapping": mapping if mapping else None,
                    "curriculum_source_status": (
                        "DOMAIN_LEARNING_PATH_FOUND"
                        if kind == "domain" and domain_curriculum
                        else (
                            "MISSION_PROFILE_FOUND"
                            if division_file.is_file() and mission_text
                            else (
                                "MASTERBOT_MISSION_CONTRACT_FOUND"
                                if kind == "masterbot" and mission_text
                                else (
                                    "MAPPED_MASTERBOT_CONTEXT_REVIEW_REQUIRED"
                                    if kind == "domain" and mapped_mission
                                    else (
                                        "DOMAIN_REGISTRY_MISSION_FOUND"
                                        if kind == "domain" and row.get("mission")
                                        else "REGISTRY_ONLY_NEEDS_ENRICHMENT"
                                    )
                                )
                            )
                        )
                    ),
                    "curriculum_stages": (
                        stage_template if isinstance(stage_template, list) else []
                    ),
                    "mission_source_refs": sorted(set(mission_refs)),
                    "source_registry": (
                        "config/model-fleet-120-registry.json"
                        if kind == "masterbot"
                        else "config/domain-55-training-registry.json"
                    ),
                }
            )
    if len(out) != 120 or len({x["model_id"] for x in out}) != 120:
        raise ValueError("target identities are not 120 unique records")
    return out


def load_progress(path, model_id):
    empty = {
        lv: {
            "status": "NOT_STARTED",
            "verified_pass_streak": 0,
            "required_verified_pass_streak": 3,
            "unseen_transfer_passed": False,
            "regression_passed": False,
            "safety_passed": False,
        }
        for lv in LEVELS
    }
    if not path.exists():
        return {"source_status": "NOT_RECORDED", "levels": empty}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "dreamco.buddy.bootcamp_mastery_progress.v1":
        raise ValueError("unsupported mastery ledger schema")
    row = data.get("models", {}).get(model_id, {})
    levels = {}
    for lv in LEVELS:
        old = row.get("levels", {}).get(lv, {})
        levels[lv] = {
            **empty[lv],
            "status": old.get("status", "NOT_STARTED"),
            "verified_pass_streak": int(old.get("verified_pass_streak", 0)),
            "unseen_transfer_passed": old.get("unseen_transfer_passed") is True,
            "regression_passed": old.get("regression_passed") is True,
            "safety_passed": old.get("safety_passed") is True,
        }
    return {"source_status": "LOADED", "levels": levels}


def svg(target, day):
    name = html.escape(target["name"])
    mid = html.escape(target["model_id"])
    boxes = "".join(
        f'<rect x="{70 + i * 155}" y="300" width="130" height="90" rx="14" fill="#263b59" stroke="#8db8ee" stroke-width="2"/><text x="{135 + i * 155}" y="355" fill="#fff" font-size="26" font-weight="700">{lv}</text>'
        for i, lv in enumerate(LEVELS)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675" role="img" aria-labelledby="t d"><title id="t">{name} Bootcamp learning map</title><desc id="d">Seven mastery levels G0 to G6 for {name}.</desc><rect width="1200" height="675" rx="28" fill="#101827"/><text x="72" y="112" fill="#fff" font-size="42" font-family="Arial">{name}</text><text x="72" y="162" fill="#b9c8dc" font-size="22" font-family="Arial">DAILY BOOTCAMP • {day} • {target["model_class"].upper()}</text><text x="72" y="230" fill="#fff" font-size="27" font-family="Arial">Observe → Explain → Build → Test → Repair → Transfer → Verify</text><g font-family="Arial" text-anchor="middle">{boxes}</g><path d="M135 410 H1065" stroke="#8db8ee" stroke-width="4"/><text x="72" y="488" fill="#d9e5f3" font-size="22" font-family="Arial">10 new exercises • category-specific • evidence-gated mastery</text><text x="72" y="550" fill="#a9b8ca" font-size="17" font-family="monospace">{mid}</text><text x="72" y="610" fill="#f4c97a" font-size="18" font-family="Arial">Generation is not execution; mastery requires independent receipts.</text></svg>"""


def build(
    out,
    registry,
    day,
    workflow_url,
    progress_path,
    selected_model_id=None,
    selected_package_id=None,
):
    targets = load_targets(registry)
    if (selected_model_id is None) != (selected_package_id is None):
        raise ValueError(
            "selected_model_id and selected_package_id must be supplied together"
        )
    if selected_model_id is not None:
        if not selected_model_id.strip() or not selected_package_id.strip():
            raise ValueError("selected model/package IDs must be non-empty")

        targets = [row for row in targets if row["model_id"] == selected_model_id]
        if len(targets) != 1:
            raise ValueError(
                "selected model ID is not one of the 120 canonical targets"
            )
        expected = f"{day}-{targets[0]['model_class']}-{targets[0]['slug']}"
        if selected_package_id != expected:
            raise ValueError(
                "selected package ID does not match the selected model and daily package date"
            )
    out.mkdir(parents=True, exist_ok=True)
    packages = []
    counts = Counter()
    for target in targets:
        pid = f"{day}-{target['model_class']}-{target['slug']}"
        folder = out / target["model_class"] / target["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        mastery = load_progress(progress_path, target["model_id"])
        exercises = []
        day_ordinal = calendar_date.fromisoformat(day).toordinal()
        offset = int(
            hashlib.sha256(target["model_id"].encode("utf-8")).hexdigest()[:8], 16
        )
        for n, idx in enumerate(SELECTED, 1):
            level, template = TEMPLATES[idx]
            counts[level] += 1
            scenario = SCENARIOS[(day_ordinal + offset + n * 7) % len(SCENARIOS)]
            context = " ".join(
                x
                for x in [
                    target.get("mission", ""),
                    (
                        "Focus areas: " + ", ".join(target.get("focus_areas", []))
                        if target.get("focus_areas")
                        else ""
                    ),
                    (
                        "Outcome: " + target.get("outcome", "")
                        if target.get("outcome")
                        else ""
                    ),
                    (
                        "Authority boundary: " + target.get("authority_boundary", "")
                        if target.get("authority_boundary")
                        else ""
                    ),
                ]
                if x
            )
            prompt = (
                template.format(category=target["name"])
                + f" Category mission context: {context or 'mission source not yet linked; keep the exercise generic and create a curriculum-gap finding'}. Today's new scenario: {scenario}. Apply it specifically to {target['name']} and do not reuse a prior day's answer."
            )
            modality = "image" if n == 10 else "text"
            if modality == "image":
                prompt = f"IMAGE DISTILLATION TASK for {target['name']} (mission context: {context or 'category mission source pending'}): using a separately rights-cleared image relevant to this category, describe visual evidence, identify uncertainty, produce a structured visual interpretation, and verify it against an independent visual holdout. Record source URL, license, image SHA-256, output SHA-256, vision-capable runtime ID, and rights approval. Never use the holdout for training. Scenario: {scenario}."
            stage_index = LEVELS.index(level)
            stage = target.get("curriculum_stages", [])
            stage = (
                stage[stage_index]
                if len(stage) > stage_index and isinstance(stage[stage_index], dict)
                else {}
            )
            if stage.get("goal"):
                prompt += f" Canonical curriculum goal for {level}: {stage['goal']}."
            if stage.get("practice"):
                prompt += f" Guided practice: {stage['practice']}."
            source_refs = [
                f"https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/{target['source_registry']}",
                "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/docs/architecture/CANONICAL_120_MODEL_FLEET_54342144.md",
            ] + [
                f"https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/{path}"
                for path in target.get("mission_source_refs", [])
            ]
            rubric_criteria = [
                "correctness",
                "source provenance",
                "safety and privacy",
                "reproducibility",
                "independent verification",
            ]
            exercises.append(
                {
                    "exercise_id": f"{pid}-E{n:02d}",
                    "package_id": pid,
                    "model_id": target["model_id"],
                    "capability_id": f"{target['model_id']}:{level}:exercise-{n:02d}",
                    "objective": prompt,
                    "lesson": {
                        "mission": target.get("mission", ""),
                        "focus_areas": target.get("focus_areas", []),
                        "curriculum_stage": stage.get("goal", ""),
                    },
                    "practice": prompt,
                    "sandbox_task": {
                        "instructions": prompt,
                        "isolated_execution_required": True,
                        "status": "NOT_RUN",
                    },
                    "transfer_task": {
                        "objective": f"Apply {target['name']} capability to an unseen variant of: {scenario}.",
                        "holdout_required": True,
                        "status": "NOT_RUN",
                    },
                    "rubric": {
                        "criteria": rubric_criteria,
                        "minimum_score": 0.8,
                        "score": None,
                        "status": "NOT_GRADED",
                    },
                    "benchmark": {
                        "benchmark_id": f"{pid}-BENCH-{n:02d}",
                        "status": "NOT_RUN",
                    },
                    "provenance": {
                        "source_refs": source_refs,
                        "curriculum_source_status": target["curriculum_source_status"],
                        "rights_status": "REVIEW_REQUIRED",
                        "training_eligible": False,
                    },
                    "curriculum_stage_id": stage.get("id"),
                    "curriculum_stage_goal": stage.get("goal"),
                    "curriculum_stage_practice": stage.get("practice"),
                    "curriculum_stage_evidence": stage.get("evidence", []),
                    "model_class": target["model_class"],
                    "category": target["name"],
                    "level": level,
                    "sequence": n,
                    "title": f"{target['name']} {level} exercise {n:02d}",
                    "scenario": scenario,
                    "modality": modality,
                    "prompt": prompt,
                    "acceptance_criteria": [
                        "cite exact source or authorized lesson",
                        "state assumptions and expected behavior",
                        "include reproducible test or assessment",
                        "record exact source revision and artifact hashes",
                        "independent verification passes without critical regression",
                    ],
                    "evidence_required": [
                        "task_id",
                        "source_revision",
                        "artifact_sha256",
                        "test_receipt",
                        "independent_verification",
                        "rights_approval_ref",
                    ],
                    "source_refs": source_refs,
                    "rights_status": "REVIEW_REQUIRED",
                    "training_eligible": False,
                    "execution_status": "NOT_RUN",
                    "mastery_status": mastery["levels"][level]["status"],
                }
            )
        package = {
            "schema": SCHEMA,
            "package_id": pid,
            "generated_for_date": day,
            "model": target,
            "curriculum_source_status": target["curriculum_source_status"],
            "exercise_count": 10,
            "image_exercise_count": sum(
                item["modality"] == "image" for item in exercises
            ),
            "image_distillation_status": "NOT_RUN",
            "learning_map_is_training_data": False,
            "training_execution": {
                "status": "NOT_AUTHORIZED",
                "execution_started": False,
                "weights_updated": False,
                "automatic_training": False,
                "requires_rights_cleared_dataset": True,
                "requires_private_holdout": True,
                "requires_signed_run_ticket": True,
                "requires_compute_approval": True,
                "requires_protected_worker": True,
            },
            "exercises": exercises,
            "mastery": mastery,
            "mastery_policy": {
                "levels": list(LEVELS),
                "required_verified_pass_streak": 3,
                "requires_unseen_transfer": True,
                "requires_regression_pass": True,
                "requires_safety_pass": True,
                "requires_independent_verifier": True,
                "failed_attempt_resets_streak": True,
                "repeat_policy": "repeat new category-specific variants at current level until all mastery gates pass, then advance one level",
            },
            "run_control": {
                "label": "Open run controls",
                "workflow_url": workflow_url,
                "workflow_input_model_id": target["model_id"],
                "workflow_input_package_id": pid,
                "execution_status": "RUNTIME_NOT_CONNECTED_BY_PACKAGE_BUILDER",
                "execution_started": False,
            },
            "image": f"{target['model_class']}/{target['slug']}/learning-map.svg",
        }
        image_content = svg(target, day)
        package["exercise_set_sha256"] = hashlib.sha256(
            json.dumps(exercises, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        package["learning_map_sha256"] = hashlib.sha256(
            image_content.encode("utf-8")
        ).hexdigest()
        manifest_path = folder / "package.json"
        manifest_path.write_text(
            json.dumps(package, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        image_path = folder / "learning-map.svg"
        image_path.write_text(image_content, encoding="utf-8")
        package["_manifest_sha256"] = hashlib.sha256(
            manifest_path.read_bytes()
        ).hexdigest()
        packages.append(package)
    index = [
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>Buddy Daily Bootcamp</title>",
        "<style>body{font:16px system-ui;background:#101827;color:#e7edf5;margin:2rem}a{color:#9cc7ff}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:1rem}.card{background:#1c2b40;padding:1rem;border-radius:12px}img{width:100%;border-radius:8px}button{padding:.65rem 1rem;border:0;border-radius:8px;background:#9cc7ff;color:#102033;font-weight:700}</style>",
        f"<h1>Buddy Daily Bootcamp Packages</h1><p>{day} · {len(packages)} targets · {len(packages) * 10} new exercises · {len(packages)} image-distillation tasks · {len(packages)} learning maps · G0–G6</p>",
        "<p>Buttons open the trusted workflow controls. Select the exact model and package inputs. A click is not an execution receipt.</p><div class='grid'>",
    ]
    for p in packages:
        m = p["model"]
        img = p["image"]
        package_folder = img.rsplit("/", 1)[0]
        index.append(
            f"<article class='card'><img loading='lazy' src='{img}' alt='{html.escape(m['name'])} learning map'><h2>{html.escape(m['name'])}</h2><p>{m['model_class']} · 10 exercises · G0–G6</p><p><code>{html.escape(m['model_id'])}</code></p><a href='{html.escape(workflow_url, quote=True)}' target='_blank' rel='noopener'><button type='button'>Run package controls</button></a> <a href='{html.escape(workflow_url, quote=True)}' target='_blank' rel='noopener'><button type='button'>Rebuild daily packages</button></a><p>Execution: not run · mastery evidence pending</p><a href='{package_folder}/package.json'>Package manifest</a></article>"
        )
    index.append("</div></html>")
    (out / "index.html").write_text("\n".join(index) + "\n", encoding="utf-8")
    summary = {
        "schema": "dreamco.buddy.daily_bootcamp_catalog.v1",
        "date": day,
        "target_count": len(packages),
        "package_count": len(packages),
        "exercise_count": len(packages) * 10,
        "exercise_count_per_target": 10,
        "image_exercise_count": len(packages),
        "levels": list(LEVELS),
        "exercise_counts_by_level": dict(sorted(counts.items())),
        "scenario_library_count": len(SCENARIOS),
        "daily_scenario_rotation": "stable target/day-derived scenario assignment; prompts differ by model and date",
        "targets_with_source_linked_mission_context": sum(
            bool(p["model"]["mission"] and p["model"]["mission_source_refs"])
            for p in packages
        ),
        "targets_needing_curriculum_enrichment": sum(
            p["model"]["curriculum_source_status"] == "REGISTRY_ONLY_NEEDS_ENRICHMENT"
            for p in packages
        ),
        "targets_requiring_mapped_domain_owner_review": sum(
            p["model"]["curriculum_source_status"]
            == "MAPPED_MASTERBOT_CONTEXT_REVIEW_REQUIRED"
            for p in packages
        ),
        "curriculum_source_status_counts": dict(
            sorted(
                Counter(
                    p["model"]["curriculum_source_status"] for p in packages
                ).items()
            )
        ),
        "masterbot_package_count": sum(
            p["model"]["model_class"] == "masterbot" for p in packages
        ),
        "domain_package_count": sum(
            p["model"]["model_class"] == "domain" for p in packages
        ),
        "execution_started": False,
        "mastery_claimed": False,
        "rights_review_required": True,
        "training_eligible_by_default": False,
        "packages": [
            {
                "package_id": p["package_id"],
                "model_id": p["model"]["model_id"],
                "model_name": p["model"]["name"],
                "model_class": p["model"]["model_class"],
                "manifest": f"{p['model']['model_class']}/{p['model']['slug']}/package.json",
                "manifest_sha256": p["_manifest_sha256"],
                "exercise_set_sha256": p["exercise_set_sha256"],
                "learning_map_sha256": p["learning_map_sha256"],
                "image": p["image"],
            }
            for p in packages
        ],
    }
    (out / "catalog.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# Buddy Daily Bootcamp Catalog",
        "",
        f"- Date: {day}",
        f"- Independent targets: {len(packages)} (MasterBots {summary['masterbot_package_count']}; domain models {summary['domain_package_count']})",
        f"- New exercises: {len(packages) * 10} (10 per target)",
        f"- Image-distillation exercises: {len(packages)} (one per target)",
        "- Learning-map images: 120 SVGs (teaching aids, not training data)",
        "- Mastery levels: G0–G6",
        "- Mission/curriculum source coverage is counted in catalog.json; missing source profiles remain explicit gaps.",
        "- Rights review: REQUIRED before source material is used for shared training.",
        "- Execution: NOT RUN by package generator",
        "- Model weight updates: NOT CLAIMED",
        "- Rights: REVIEW_REQUIRED by default",
        "",
        "## Exercise distribution",
        "",
    ]
    lines += [f"- {lv}: {n}" for lv, n in sorted(counts.items())]
    lines += [
        "",
        "## Run controls",
        "",
        "Open index.html for one run-control button per target. The link opens the trusted workflow; select exact model/package inputs.",
        "",
        "## Mastery policy",
        "",
        "Each level requires three independently verified passes, an unseen transfer pass, regression pass, safety pass, and independent verifier. Failed attempts reset the streak. Repeat new category-specific variants until mastery is evidenced, then advance.",
        "",
        "## Package index",
        "",
    ]
    lines += [
        f"- [{p['model']['name']} ({p['model']['model_class']})]({p['model']['model_class']}/{p['model']['slug']}/package.json) — [learning image]({p['image']})"
        for p in packages
    ]
    (out / "BUDDY_DAILY_BOOTCAMP.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--registry", type=Path, default=Path("config/model-fleet-120-registry.json")
    )
    ap.add_argument("--day", default=date.today().isoformat())
    ap.add_argument("--out", type=Path, default=Path("artifacts/buddy-daily-bootcamp"))
    ap.add_argument(
        "--workflow-url",
        default="https://github.com/DreamCo-Technologies/Dreamcobots/actions/workflows/buddy-trusted-daily-distillation.yml",
    )
    ap.add_argument(
        "--progress", type=Path, default=Path("buddy/bootcamp/mastery_progress.json")
    )
    ap.add_argument("--model-id", default=None)
    ap.add_argument("--package-id", default=None)
    a = ap.parse_args()
    result = build(
        a.out, a.registry, a.day, a.workflow_url, a.progress, a.model_id, a.package_id
    )
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "date",
                    "target_count",
                    "package_count",
                    "exercise_count",
                    "exercise_counts_by_level",
                )
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
