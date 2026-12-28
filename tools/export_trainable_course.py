"""Export a custom course into a rights-checked, trainer-ready package."""
from __future__ import annotations
import argparse, hashlib, json, shlex, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parents[1]
TRAINER = ROOT / "stages/05_model_foundry/train_weights.py"

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _file(value: str, label: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{label} missing: {path}")
    return path

def _dir(value: str, label: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"{label} missing: {path}")
    return path

def build_course_package(request: dict[str, Any], *, output_dir: Path,
                         python_executable: str = sys.executable,
                         run_preflight: bool = True) -> dict[str, Any]:
    if request.get("schema") != "dreamco.trainable_course_package_request.v1":
        raise ValueError("unsupported course package schema")
    course, training = request.get("course") or {}, request.get("training") or {}
    inputs, budget, rights = request.get("inputs") or {}, request.get("compute_budget") or {}, request.get("rights_review") or {}
    if not course.get("course_id") or not course.get("title") or not course.get("learning_objectives"):
        raise ValueError("course ID, title, and learning objectives are required")
    if course.get("division_id") is not None and not 1 <= int(course["division_id"]) <= 65:
        raise ValueError("division_id must be null or between 1 and 65")
    stage = training.get("stage")
    if stage not in {"sft", "dpo", "pretrain", "all"}:
        raise ValueError("unsupported training stage")
    if rights.get("training_permission") != "APPROVED_BY_SIGNED_DATASET_MANIFEST":
        raise PermissionError("explicit signed-manifest training permission is required")
    if not rights.get("review_ticket") or not rights.get("reviewer"):
        raise PermissionError("rights review ticket and reviewer identity are required")
    if float(budget.get("max_cost_usd", -1)) < 0 or float(budget.get("max_wall_hours", 0)) <= 0 or not budget.get("accelerator"):
        raise ValueError("a non-negative cost ceiling, positive time limit, and accelerator are required")
    manifest = _file(inputs.get("manifest", ""), "signed dataset manifest")
    signature = _file(inputs.get("signature", ""), "dataset signature")
    public_key = _file(inputs.get("public_key", ""), "trusted policy public key")
    recipe = _file(training.get("recipe", ""), "training recipe")
    tokenizer = _dir(training.get("tokenizer", ""), "tokenizer")
    command = [python_executable, str(TRAINER), "--stage", stage, "--manifest", str(manifest),
               "--signature", str(signature), "--public-key", str(public_key),
               "--recipe", str(recipe), "--tokenizer", str(tokenizer)]
    if training.get("input_checkpoint"):
        command += ["--input-checkpoint", str(_dir(training["input_checkpoint"], "input checkpoint"))]
    if stage in {"pretrain", "all"}:
        shards = _dir(inputs.get("token_shards") or "", "token shard directory")
        shard_manifest = _file(inputs.get("shard_manifest") or "", "signed token shard manifest")
        shard_signature = _file(inputs.get("shard_signature") or "", "token shard signature")
        command += ["--token-shards", str(shards), "--shard-manifest", str(shard_manifest),
                    "--shard-signature", str(shard_signature)]
    preflight = {"status": "NOT_RUN", "weight_updates_started": False}
    if run_preflight:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False, timeout=1800)
        if result.returncode:
            raise RuntimeError("training preflight failed; no optimizer steps started: " + (result.stderr.strip() or result.stdout.strip()))
        try:
            preflight = json.loads(result.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError) as exc:
            raise RuntimeError("trainer preflight returned invalid JSON") from exc
        if preflight.get("weight_updates_started") is not False:
            raise RuntimeError("preflight violated no-training invariant")
    output_dir.mkdir(parents=True, exist_ok=True)
    package = {
        "schema": "dreamco.trainable_course_package.v1",
        "package_id": str(course["course_id"]),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "PREFLIGHT_PASSED_READY_FOR_EXPLICIT_GPU_JOB_APPROVAL" if run_preflight else "EXPORTED_PREFLIGHT_NOT_RUN",
        "course": course,
        "training": {"stage": stage, "recipe_path": str(recipe), "recipe_sha256": sha256(recipe), "tokenizer_path": str(tokenizer)},
        "authorized_data": {"manifest_path": str(manifest), "manifest_sha256": sha256(manifest),
                            "signature_sha256": sha256(signature), "trusted_public_key_sha256": sha256(public_key),
                            "data_is_copied": False, "signed_manifest_is_unchanged": True},
        "compute_budget": budget,
        "rights_review": {"review_ticket": rights["review_ticket"], "reviewer": rights["reviewer"], "permission_source": "signed_dataset_manifest"},
        "preflight": preflight, "trainer_command": command,
        "execution_command_template": command + ["--execute", "--authorize-weight-updates", "--authorization-reference", "<approved-run-ticket>"],
        "truth_boundary": {"training_started": False, "weights_updated": False, "evaluation_passed": False, "certified": False, "sellable": False},
        "release_requirements": ["checkpoint_manifest.json", "independent_holdout_report.json", "safety_report.json", "model_card.json", "deployment_and_rollback_test.json"]
    }
    (output_dir / "course-package.json").write_text(json.dumps(package, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    readme = ["# Trainable course package: " + str(course["title"]), "",
              "- Package status: " + package["status"], "- Course ID: " + str(course["course_id"]),
              "- Division ID: " + str(course.get("division_id")), "- Training stage: " + stage,
              "- Compute ceiling: " + str(budget["max_cost_usd"]) + " USD / " + str(budget["max_wall_hours"]) + " hours",
              "- Accelerator: " + str(budget["accelerator"]),
              "- Training has NOT started. This export only performs preflight.",
              "- Review GPU availability and cost ceiling, then run the explicit execution command with an approved run ticket.",
              "", "## Execution command", "", shlex.join(package["execution_command_template"]), "",
              "## Required release evidence"] + ["- " + item for item in package["release_requirements"]]
    (output_dir / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
    return package

def main() -> int:
    parser = argparse.ArgumentParser(description="Export a custom course as a rights-checked DreamCo training package")
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--skip-preflight", action="store_true")
    args = parser.parse_args()
    request = json.loads(args.request.read_text(encoding="utf-8"))
    package = build_course_package(request, output_dir=args.out, run_preflight=not args.skip_preflight)
    print(json.dumps({"status": package["status"], "package": str(args.out / "course-package.json"),
                      "course_id": package["package_id"], "training_started": False}, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
