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
        "framework/dreamco_source_learning/pipeline.py",
        "governance",
        "buddy/models/provider_runtime.py",
        "buddy/models/native_provider_runtime.py",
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
        "tools/validate_dreamco_mastery_registry.py",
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
        if target in {"capabilities", "governance"}:
            if (root / target).is_dir():
                matches.append(target + "/")
            continue
        if target in file_set:
            matches.append(target)
            continue
        if target == "capabilities":
            matches.extend(path for path in files if path.startswith("capabilities/") and path.endswith(".capability.json"))
    return sorted(set(matches))


def scan_repo(root: Path) -> dict:
    root = root.resolve()
    files = _walk_files(root)
    file_set = set(files)
    report = {
        "schema": "dreamco.frontier_readiness_scan.v1",
        "root": str(root),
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
        if capability == "tokenizer_and_weights":
            expected = targets
            found = [p for p in expected if p in file_set]
            status = "FOUND" if len(found) == len(expected) else ("PARTIAL" if found else "MISSING")
            matched = found
        elif capability == "holdout_graduation_gate":
            expected = targets
            found = [p for p in expected if p in file_set]
            status = "FOUND" if len(found) == len(expected) else ("PARTIAL" if found else "MISSING")
            matched = found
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
        "config/universal_task_capability_contract.json",
        "config/dreamco-universal-capability-taxonomy.json",
        "config/universal-capability-domains.json",
        "stages/02_curriculum/capability_collaboration_matrix.schema.json",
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
    present_labels = [label for label in TASK_LEAD_LABELS if label in taxonomy_text]
    report["readiness_signals"]["four_tier_task_lead_taxonomy"] = {
        "status": "FOUND" if len(present_labels) == len(TASK_LEAD_LABELS) else ("PARTIAL" if present_labels else "MISSING"),
        "labels_found": present_labels,
        "candidate_manifests": taxonomy_found,
    }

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
