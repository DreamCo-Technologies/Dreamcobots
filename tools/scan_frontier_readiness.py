#!/usr/bin/env python3
"""Evidence-based readiness scanner for DreamCo's existing frontier/model stack.

This is an inventory tool, not a certification engine. File presence is reported
as evidence of a source location only; it never proves runtime readiness.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Iterable

SKIP_DIRS = {
    ".git", ".pytest_cache", ".mypy_cache", ".ruff_cache", "__pycache__",
    "node_modules", ".venv", "venv", "dist", "build", ".next",
}

REQUIRED_DIRS = [
    "buddy", "buddy_os", "framework", "schemas", "benchmarks", "evidence",
    ".github/workflows",
]

CAPABILITY_GROUPS = {
    "capability_manifests": [
        ".dreamco/capability.json",
        "capabilities",
        "buddy/autonomy/pr_capability_manifest.json",
        "buddy_os/assets/digital_asset_registry.py",
    ],
    "rights_and_zero_cost_guard": [
        "buddy/content/rights.py",
        "server/data-rights-policy.ts",
        "config/buddy-source-rights-manifest.json",
        "config/buddy-deployment-cost-policy.json",
        "tools/check_deployment_cost_policy.py",
    ],
    "tokenizer_and_weights": [
        "stages/05_model_foundry/train_tokenizer.py",
        "stages/05_model_foundry/pack_tokens.py",
        "stages/05_model_foundry/train_weights.py",
    ],
    "self_play_alignment": [
        "stages/05_model_foundry/generate_self_play_pairs.py",
        "stages/05_model_foundry/generate_self_play_rollouts.py",
    ],
    "holdout_graduation_gate": [
        "buddy/datasets/private_holdout_runner.py",
        "tools/validate_ai_college_graduation_evidence.py",
    ],
}

WORKFLOW_ALIASES = {
    "Repository Test Matrix": [
        ".github/workflows/repository-test-matrix.yml",
    ],
    "Frontier Claim Trust Gate": [
        ".github/workflows/frontier-claim-trust-gate.yml",
    ],
    "DreamCo 500-Model Benchmark System": [
        ".github/workflows/benchmark_500_matrix.yml",
        ".github/workflows/buddy-500-model-governance.yml",
    ],
    "Buddy Bootcamp Scheduled Curriculum Refresh": [
        ".github/workflows/buddy-bootcamp-curriculum-refresh.yml",
    ],
}

MODEL_ARTIFACT_SUFFIXES = {".gguf", ".onnx", ".safetensors"}
OTHER_WEIGHT_SUFFIXES = {".pt", ".pth", ".ckpt"}
QUANT_EXPORT_MARKERS = ("quantiz", "export_gguf", "export_onnx", "convert_gguf", "convert_onnx")
TASK_LEAD_LABELS = ("[AI_LEAD]", "[ROBOT_LEAD]", "[HUMAN_LEAD]", "[COLLABORATIVE]")


def _walk_files(root: Path) -> list[str]:
    found: list[str] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        base = Path(current)
        for name in files:
            path = base / name
            try:
                found.append(path.relative_to(root).as_posix())
            except ValueError:
                continue
    return sorted(found)


def _exists(root: Path, relative: str, files: set[str]) -> bool:
    if relative in files:
        return True
    candidate = root / relative
    return candidate.is_dir() if relative in {"capabilities", "governance"} else False


def _matches_group(root: Path, files: list[str], targets: Iterable[str]) -> list[str]:
    file_set = set(files)
    matches: list[str] = []
    for target in targets:
        if target == "capabilities":
            manifest_files = [
                path for path in files
                if path.startswith("capabilities/") and path.endswith(".capability.json")
            ]
            matches.extend(manifest_files)
            if not manifest_files and (root / target).is_dir():
                matches.append("capabilities/ (directory only)")
            continue
        if target == "governance":
            if (root / target).is_dir():
                matches.append(target + "/")
            continue
        if target in file_set:
            matches.append(target)
    return sorted(set(matches))


def scan_repo(root: Path) -> dict:
    root = root.resolve()
    files = _walk_files(root)
    file_set = set(files)
    report = {
        "schema": "dreamco.frontier_readiness_scan.v1",
        "root": root.name,
        "file_count": len(files),
        "missing_directories": [],
        "capability_status": {},
        "workflow_coverage": {},
        "readiness_signals": {},
        "model_artifacts": {"gguf": [], "onnx": [], "safetensors": [], "other_weights": []},
        "frontier_gaps": [],
        "limitations": [
            "This scan checks repository inventory, not whether code executes correctly.",
            "A model artifact's presence does not prove quality, license eligibility, or production readiness.",
            "External specialist repositories and private artifact stores are outside this checkout.",
        ],
    }

    for directory in REQUIRED_DIRS:
        if not (root / directory).is_dir():
            report["missing_directories"].append(directory)

    for capability, targets in CAPABILITY_GROUPS.items():
        matched = _matches_group(root, files, targets)
        if capability in {"tokenizer_and_weights", "holdout_graduation_gate"}:
            expected = targets
            found = [p for p in expected if p in file_set]
            status = "FOUND" if len(found) == len(expected) else ("PARTIAL" if found else "MISSING")
            matched = found
        elif capability == "rights_and_zero_cost_guard":
            rights_evidence = {
                "buddy/content/rights.py",
                "server/data-rights-policy.ts",
                "config/buddy-source-rights-manifest.json",
            }
            cost_evidence = {
                "config/buddy-deployment-cost-policy.json",
                "tools/check_deployment_cost_policy.py",
            }
            has_rights = bool(rights_evidence.intersection(file_set))
            has_cost = bool(cost_evidence.intersection(file_set))
            status = "FOUND" if has_rights and has_cost else ("PARTIAL" if has_rights or has_cost else "MISSING")
        else:
            status = "FOUND" if matched else "MISSING"
        report["capability_status"][capability] = {
            "status": status,
            "matched_files_or_directories": matched,
            "expected": targets,
        }
        if status in {"MISSING", "PARTIAL"}:
            report["frontier_gaps"].append(
                f"{capability}: {status.lower()} inventory match; inspect canonical owners and required components"
            )

    for workflow, paths in WORKFLOW_ALIASES.items():
        matched = [path for path in paths if path in file_set]
        report["workflow_coverage"][workflow] = {
            "status": "FOUND" if matched else "MISSING",
            "matched_files": matched,
            "expected_paths": paths,
        }
        if not matched:
            report["frontier_gaps"].append(f"Missing workflow coverage: {workflow}")

    artifacts = report["model_artifacts"]
    for path in files:
        suffix = Path(path).suffix.lower()
        if suffix in MODEL_ARTIFACT_SUFFIXES:
            artifacts[suffix[1:]].append(path)
        elif suffix in OTHER_WEIGHT_SUFFIXES:
            artifacts["other_weights"].append(path)

    quant_scripts = [
        path for path in files
        if Path(path).suffix.lower() in {".py", ".sh", ".ts", ".js"}
        and any(marker in path.lower() for marker in QUANT_EXPORT_MARKERS)
    ]
    report["readiness_signals"]["quantization_export"] = {
        "status": "ARTIFACTS_AND_SCRIPT_FOUND" if quant_scripts and any(artifacts[k] for k in ("gguf", "onnx")) else
                 "SCRIPT_FOUND_NO_EXPORTED_ARTIFACT" if quant_scripts else
                 "ARTIFACTS_FOUND_NO_DETECTED_SCRIPT" if any(artifacts[k] for k in ("gguf", "onnx")) else
                 "NO_REPOSITORY_EVIDENCE",
        "export_scripts": quant_scripts,
        "gguf_count": len(artifacts["gguf"]),
        "onnx_count": len(artifacts["onnx"]),
    }
    if not quant_scripts and not artifacts["gguf"] and not artifacts["onnx"]:
        report["frontier_gaps"].append("No GGUF/ONNX export script or exported artifact detected in this checkout.")

    holdout_paths = [p for p in files if "holdout" in p.lower() and (p.startswith("eval/") or p.startswith("buddy/") or p.startswith("tests/") or p.startswith(".github/workflows/"))]
    report["readiness_signals"]["holdout_inventory"] = {
        "status": "FOUND" if holdout_paths else "MISSING",
        "matched_paths": holdout_paths[:100],
        "match_count": len(holdout_paths),
    }

    taxonomy_candidates = [
        "config/ai-college-task-routing-policy.json",
        "config/ai-college-task-assignments.json",
        "schemas/onet-task-index.schema.json",
        "tools/build_ai_college_task_routing.py",
    ]
    taxonomy_text = ""
    taxonomy_found = []
    for relative in taxonomy_candidates:
        path = root / relative
        if path.is_file():
            taxonomy_found.append(relative)
            try:
                taxonomy_text += path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
    tier_ids = (
        "tier_1_ai",
        "tier_2_robot",
        "tier_3_swarm_collaboration",
        "tier_4_human_mandatory",
    )
    present_tiers = [tier for tier in tier_ids if tier in taxonomy_text]
    report["readiness_signals"]["four_tier_task_lead_taxonomy"] = {
        "status": "FOUND" if len(present_tiers) == len(tier_ids) else ("PARTIAL" if present_tiers else "MISSING"),
        "tier_ids_found": present_tiers,
        "candidate_manifests": taxonomy_found,
        "note": "These are the repository's current four execution tiers; they are not literal [AI_LEAD]/[ROBOT_LEAD] tags.",
    }

    assignment_path = root / "config/ai-college-task-assignments.json"
    assignment_summary = {
        "status": "MISSING",
        "lane_count": 0,
        "assignments_by_tier": {tier: 0 for tier in tier_ids},
    }
    if assignment_path.is_file():
        try:
            assignment_data = json.loads(assignment_path.read_text(encoding="utf-8"))
            lanes = assignment_data.get("lanes", {})
            assignment_summary["lane_count"] = len(lanes) if isinstance(lanes, dict) else 0
            for tier in tier_ids:
                assignment_summary["assignments_by_tier"][tier] = sum(
                    len(value.get(tier, []))
                    for value in lanes.values()
                    if isinstance(value, dict) and isinstance(value.get(tier, []), list)
                ) if isinstance(lanes, dict) else 0
            total_assignments = sum(assignment_summary["assignments_by_tier"].values())
            assignment_summary["status"] = "ASSIGNMENTS_PRESENT" if total_assignments else "POLICY_DEFINED_ASSIGNMENTS_EMPTY"
        except (OSError, ValueError, TypeError):
            assignment_summary["status"] = "INVALID_ASSIGNMENT_FILE"
    report["readiness_signals"]["four_tier_task_assignment_coverage"] = assignment_summary
    if assignment_summary["status"] == "POLICY_DEFINED_ASSIGNMENTS_EMPTY":
        report["frontier_gaps"].append(
            f"Four-tier task routing policy exists, but {assignment_summary['lane_count']} lanes have zero assigned tasks."
        )

    onet_path = root / "config/buddy-onet-content-model-curriculum.json"
    onet_summary = {"status": "MISSING", "task_statement_rows_declared": None, "task_index_status": None}
    if onet_path.is_file():
        try:
            onet_data = json.loads(onet_path.read_text(encoding="utf-8"))
            source_rows = onet_data.get("source_files", [])
            task_rows = next((item.get("rows") for item in source_rows
                              if isinstance(item, dict) and item.get("name") == "Task Statements"), None)
            onet_summary = {
                "status": "CURRICULUM_DEFINED",
                "task_statement_rows_declared": task_rows,
                "task_index_status": (onet_data.get("task_index") or {}).get("status"),
            }
        except (OSError, ValueError, TypeError):
            onet_summary["status"] = "INVALID_CURRICULUM_FILE"
    report["readiness_signals"]["onet_task_inventory"] = onet_summary
    if onet_summary.get("task_index_status") == "refresh_pipeline_defined_awaiting_first_verified_generated_snapshot":
        report["frontier_gaps"].append(
            "O*NET task-index refresh is defined but the first verified generated task-index snapshot is still pending."
        )

    task_index_path = root / "data/onet/onet-task-index.json"
    assignment_path = root / "config/ai-college-task-assignments.json"
    task_tier_ids = (
        "tier_1_ai",
        "tier_2_robot",
        "tier_3_swarm_collaboration",
        "tier_4_human_mandatory",
    )
    task_coverage = {
        "status": "TASK_INDEX_NOT_GENERATED",
        "task_index_count": 0,
        "assigned_task_count": 0,
        "pending_task_count": None,
        "unknown_assignment_count": 0,
        "duplicate_assignment_count": 0,
        "invalid_assignment_identity_count": 0,
        "rights_unapproved_count": 0,
        "execution_controls_missing_count": 0,
        "coverage_percent": None,
        "index_complete": False,
    }
    if task_index_path.is_file():
        try:
            index_data = json.loads(task_index_path.read_text(encoding="utf-8"))
            indexed_tasks = index_data.get("tasks", [])
            indexed_keys = {
                (str(row.get("occupation_code", "")).strip(), str(row.get("task_id", "")).strip())
                for row in indexed_tasks if isinstance(row, dict)
                and str(row.get("occupation_code", "")).strip()
                and str(row.get("task_id", "")).strip()
            } if isinstance(indexed_tasks, list) else set()
            assigned_keys = set()
            assignment_count = 0
            duplicate_count = 0
            invalid_identity_count = 0
            rights_unapproved_count = 0
            execution_controls_missing_count = 0
            if assignment_path.is_file():
                assignment_data = json.loads(assignment_path.read_text(encoding="utf-8"))
                lanes = assignment_data.get("lanes", {})
                if isinstance(lanes, dict):
                    for lane in lanes.values():
                        if not isinstance(lane, dict):
                            continue
                        for tier in task_tier_ids:
                            tasks = lane.get(tier, [])
                            if not isinstance(tasks, list):
                                continue
                            for task in tasks:
                                assignment_count += 1
                                source = task.get("source", {}) if isinstance(task, dict) else {}
                                identity = (
                                    str(source.get("occupation_code", "")).strip(),
                                    str(source.get("record_id", "")).strip(),
                                ) if isinstance(source, dict) else ("", "")
                                if not identity[0] or not identity[1]:
                                    invalid_identity_count += 1
                                    continue
                                if source.get("rights_review_status") != "approved":
                                    rights_unapproved_count += 1
                                controls = task.get("execution_controls") if isinstance(task, dict) else None
                                if not isinstance(controls, dict) or not controls:
                                    execution_controls_missing_count += 1
                                if identity in assigned_keys:
                                    duplicate_count += 1
                                assigned_keys.add(identity)
            unknown_count = len(assigned_keys - indexed_keys)
            pending_count = len(indexed_keys - assigned_keys)
            coverage_percent = round((len(assigned_keys & indexed_keys) / len(indexed_keys)) * 100, 2) if indexed_keys else 0.0
            index_complete = bool((index_data.get("inventory") or {}).get("complete"))
            task_coverage.update({
                "status": "COMPLETE" if indexed_keys and pending_count == 0 and unknown_count == 0
                          and duplicate_count == 0 and invalid_identity_count == 0
                          and rights_unapproved_count == 0 and execution_controls_missing_count == 0 and index_complete
                          else "PARTIAL_OR_REVIEW_REQUIRED" if indexed_keys else "EMPTY_TASK_INDEX",
                "task_index_count": len(indexed_keys),
                "assigned_task_count": len(assigned_keys & indexed_keys),
                "pending_task_count": pending_count,
                "unknown_assignment_count": unknown_count,
                "duplicate_assignment_count": duplicate_count,
                "invalid_assignment_identity_count": invalid_identity_count,
                "rights_unapproved_count": rights_unapproved_count,
                "execution_controls_missing_count": execution_controls_missing_count,
                "coverage_percent": coverage_percent,
                "index_complete": index_complete,
            })
        except (OSError, ValueError, TypeError):
            task_coverage["status"] = "INVALID_TASK_INDEX_OR_ASSIGNMENTS"
    report["readiness_signals"]["onet_task_assignment_coverage"] = task_coverage
    if task_coverage["status"] != "COMPLETE":
        report["frontier_gaps"].append(
            "O*NET task-level four-tier assignment coverage is not complete; indexed tasks must be mapped with source identity, rights approval, execution controls, and review evidence."
        )

    curriculum_summary = {
        "college_domain_count": None,
        "onet_subject_inventory_count": None,
        "onet_content_model_area_count": None,
        "universal_department_count": None,
        "technical_tier_count": None,
        "requested_eight_departments_and_six_technical_tiers": "NOT_EXPLICITLY_VERIFIED",
    }
    college_path = root / "config/buddy-college-curriculum.json"
    if college_path.is_file():
        try:
            college_data = json.loads(college_path.read_text(encoding="utf-8"))
            domains = college_data.get("domains", [])
            curriculum_summary["college_domain_count"] = len(domains) if isinstance(domains, list) else None
            departments = college_data.get("universal_departments", college_data.get("departments"))
            if isinstance(departments, list):
                curriculum_summary["universal_department_count"] = len(departments)
        except (OSError, ValueError, TypeError):
            pass
    if onet_path.is_file():
        try:
            onet_data = json.loads(onet_path.read_text(encoding="utf-8"))
            subjects = onet_data.get("subject_inventory", [])
            areas = onet_data.get("content_model_areas", [])
            curriculum_summary["onet_subject_inventory_count"] = len(subjects) if isinstance(subjects, list) else None
            curriculum_summary["onet_content_model_area_count"] = len(areas) if isinstance(areas, list) else None
        except (OSError, ValueError, TypeError):
            pass
    department_tier_path = root / "config/buddy-universal-departments-and-technical-tiers.json"
    curriculum_summary["universal_department_manifest_status"] = "MISSING"
    curriculum_summary["technical_tier_manifest_status"] = "MISSING"
    if department_tier_path.is_file():
        try:
            department_tier_data = json.loads(department_tier_path.read_text(encoding="utf-8"))
            departments = department_tier_data.get("universal_departments", [])
            technical_tiers = department_tier_data.get("technical_tiers", [])
            curriculum_summary["universal_department_count"] = len(departments) if isinstance(departments, list) else None
            curriculum_summary["technical_tier_count"] = len(technical_tiers) if isinstance(technical_tiers, list) else None
            curriculum_summary["universal_department_manifest_status"] = department_tier_data.get("status", "present")
            curriculum_summary["technical_tier_manifest_status"] = department_tier_data.get("status", "present")
        except (OSError, ValueError, TypeError):
            curriculum_summary["universal_department_manifest_status"] = "INVALID"
            curriculum_summary["technical_tier_manifest_status"] = "INVALID"
    if curriculum_summary["universal_department_count"] == 8 and curriculum_summary["technical_tier_count"] == 6:
        curriculum_summary["requested_eight_departments_and_six_technical_tiers"] = "MANIFEST_DEFINED_OWNER_REVIEW_AND_COVERAGE_PENDING"
        report["frontier_gaps"].append(
            "Eight universal departments and six technical tiers are now explicitly defined, but domain crosswalks, lessons, labs, and independent assessments still need coverage evidence and owner review."
        )
    else:
        report["frontier_gaps"].append(
            "The canonical curriculum manifest does not yet verify the requested eight universal departments and six technical training tiers."
        )
    report["readiness_signals"]["curriculum_coverage"] = curriculum_summary

    report["readiness_signals"]["checkpoint_inventory"] = {
        "status": "FOUND" if any(artifacts.values()) else "NO_CHECKPOINT_FILES_TRACKED",
        "gguf": len(artifacts["gguf"]),
        "onnx": len(artifacts["onnx"]),
        "safetensors": len(artifacts["safetensors"]),
        "other_weight_files": len(artifacts["other_weights"]),
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root (default: current directory)")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when inventory gaps are detected")
    parser.add_argument("--output", type=Path, help="Optional path to write the JSON report")
    args = parser.parse_args()
    report = scan_repo(args.root)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 1 if args.strict and report["frontier_gaps"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
