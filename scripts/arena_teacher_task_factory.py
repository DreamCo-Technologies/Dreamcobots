#!/usr/bin/env python3
"""Generate bounded Arena task/reference candidates with ChatGPT + Grok; sandbox only."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.arena_teacher_distill import (
    LANGUAGES, approved_providers, build_preferences, build_repair_prompt,
    call_teacher, compiler_error_text, evaluate_candidate, extract_code,
    load_policy, sha256, teacher_prompt, validate_task,
)

MAX_CHALLENGES = 8
CATALOG = ROOT / "config/language_arena/challenges.json"

ALLOWED_SOURCE_RIGHTS = {"dreamco_owned", "dreamco_commissioned_with_assignment"}


def validate_challenge_provenance(challenge: dict[str, Any]) -> tuple[str, str, str]:
    """Require explicit catalog provenance before deriving a teacher task."""
    rights = challenge.get("source_rights_status")
    permission = challenge.get("permission_to_derive")
    reference = challenge.get("provenance_reference")
    approval = challenge.get("owner_approval_id")
    if rights not in ALLOWED_SOURCE_RIGHTS or permission is not True:
        raise PermissionError("challenge source rights and permission_to_derive must be explicitly approved in the catalog")
    if not isinstance(reference, str) or not reference.strip():
        raise PermissionError("challenge provenance_reference is required")
    if not isinstance(approval, str) or not approval.strip():
        raise PermissionError("challenge owner_approval_id is required")
    return rights, reference.strip(), approval.strip()


def parse_json_response(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    fence = chr(96) * 3
    if fence in raw:
        for segment in raw.split(fence):
            candidate = segment.strip()
            if candidate.lower().startswith("json"):
                candidate = candidate.split("\n", 1)[1] if "\n" in candidate else ""
            if candidate.startswith("{"):
                try:
                    value = json.loads(candidate)
                    if isinstance(value, dict):
                        return value
                except json.JSONDecodeError:
                    pass
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("teacher response must be one JSON object")
    return value


def build_task_generation_prompt(challenge: dict[str, Any]) -> tuple[str, str]:
    system = (
        "You are a clean-room coding benchmark architect. Create one original, bounded, "
        "deterministic training task from the supplied DreamCo challenge specification. "
        "Use only each language's standard library. Do not copy third-party code or include licenses. "
        "Return one strict JSON object, no markdown or commentary."
    )
    brief = {key: challenge.get(key) for key in (
        "id", "track", "title", "objective", "input_contract", "output_contract", "correctness_dimensions"
    )}
    user = (
        "Create a small executable instance of this challenge, not its large-scale production target.\n"
        + json.dumps(brief, ensure_ascii=False)
        + "\nReturn exactly these keys: prompt, examples, reference_solutions. "
        "examples must contain 1-5 objects with string stdin and expected_stdout. "
        "reference_solutions must contain complete standalone source strings for exactly python, c, rust, swift. "
        "Every implementation must read stdin and print the exact expected stdout, use only its standard library, "
        "and implement the same behavior. Keep examples public. Do not include hidden tests or answer keys."
    )
    return system, user


def build_adversarial_test_prompt(task: dict[str, Any]) -> tuple[str, str]:
    system = (
        "You are an adversarial systems-testing instructor. Generate compact hidden stdin/stdout test cases "
        "for the supplied coding task. Focus on boundary conditions, malformed inputs, overflow boundaries, "
        "empty values, duplicate records, and parser edge cases where relevant. Do not generate exploit payloads "
        "that target a real system. Return one strict JSON object and no commentary."
    )
    user = (
        f"Task specification:\n{task['prompt']}\n\n"
        f"Public examples:\n{json.dumps(task['examples'], ensure_ascii=False)}\n\n"
        "Return exactly one key named hidden_test_cases containing 1-27 objects with string stdin and "
        "expected_stdout. These are hidden assertions: do not repeat them in the response commentary."
    )
    return system, user


def validate_generated_payload(payload: dict[str, Any]) -> None:
    if not isinstance(payload.get("prompt"), str) or not payload["prompt"].strip():
        raise ValueError("generated task prompt is missing")
    if not isinstance(payload.get("examples"), list) or not 1 <= len(payload["examples"]) <= 5:
        raise ValueError("generated task must contain 1-5 public examples")
    refs = payload.get("reference_solutions")
    if not isinstance(refs, dict) or set(refs) != set(LANGUAGES):
        raise ValueError("reference_solutions must contain exactly Python, C, Rust, and Swift")
    if any(not isinstance(refs[lang], str) or not refs[lang].strip() for lang in LANGUAGES):
        raise ValueError("one or more reference solutions are empty")


def repair_and_evaluate(
    engine: Any,
    task: dict[str, Any],
    language: str,
    code: str,
    repair_teacher: dict[str, str],
    origin_teacher: str,
    origin_kind: str,
    compiler_fix_records: list[dict[str, Any]],
) -> tuple[str, dict[str, Any], int]:
    initial = code
    sandbox = evaluate_candidate(engine, task, language, code, include_repair_errors=True)
    attempts = 0
    while attempts < 3:
        stderr = compiler_error_text(sandbox)
        if not stderr:
            break
        system, user = build_repair_prompt(task, language, code, stderr)
        repaired = extract_code(call_teacher(repair_teacher, system, user), language)
        if repaired == code:
            break
        attempts += 1
        repaired_sandbox = evaluate_candidate(engine, task, language, repaired, include_repair_errors=True)
        compiler_fix_records.append({
            "task_id": task["task_id"], "language": language, "origin_kind": origin_kind,
            "origin_teacher": origin_teacher, "repair_teacher": "openai", "attempt": attempts,
            "broken_code_sha256": sha256(code), "repaired_code_sha256": sha256(repaired),
            "compiler_error_sha256": sha256(stderr),
            "repair_compiled": all(case["compiled"] for case in repaired_sandbox["cases"]),
            "repair_passed_all_tests": repaired_sandbox["passed"],
            "broken_code": code if sandbox.get("clean_room_passed", True) else None,
            "repaired_code": repaired if repaired_sandbox.get("clean_room_passed", True) else None,
            "status": "compiler_fix_candidate_requires_human_review" if repaired_sandbox.get("clean_room_passed", True) else "blocked_clean_room_gate", "training_eligible": False,
        })
        code, sandbox = repaired, repaired_sandbox
        if sandbox["passed"] or not compiler_error_text(sandbox):
            break
    for case in sandbox["cases"]:
        case.pop("repair_error", None)
    return code, sandbox, attempts


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def run(args: argparse.Namespace) -> dict[str, Any]:
    policy = load_policy(args.policy)
    providers = approved_providers(policy, permissions_path=args.permissions)
    openai = next(provider for provider in providers if provider["provider"] == "openai")
    xai = next(provider for provider in providers if provider["provider"] == "xai")
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    eligible = [
        item for item in catalog.get("challenges", [])
        if item.get("status") == "spec_only" and item.get("four_language_execution_status") == "NOT_IMPLEMENTED"
    ]
    if args.challenge_ids:
        wanted = set(args.challenge_ids)
        eligible = [item for item in eligible if item.get("id") in wanted]
        if wanted != {item.get("id") for item in eligible}:
            raise ValueError("one or more requested challenge IDs are not eligible spec-only catalog entries")
    if not 1 <= args.max_challenges <= MAX_CHALLENGES:
        raise ValueError(f"max_challenges must be between 1 and {MAX_CHALLENGES}")
    challenges = eligible[:args.max_challenges]
    if not challenges:
        raise ValueError("no eligible spec-only challenges were selected")
    challenge_provenance = {item["id"]: validate_challenge_provenance(item) for item in challenges}

    from scripts.language_arena_competition import LanguageArenaEngine
    args.output_dir.mkdir(parents=True, exist_ok=True)
    engine = LanguageArenaEngine(
        db_path=str(args.evidence_db),
        sft_out_path=str(args.output_dir / "not_used_for_training.jsonl"),
        timeout_seconds=15,
    )
    generated_rows: list[dict[str, Any]] = []
    reference_rows: list[dict[str, Any]] = []
    candidate_rows: list[dict[str, Any]] = []
    compiler_fix_rows: list[dict[str, Any]] = []

    for challenge in challenges:
        task_id = f"{challenge['id']}-TEACHER-{args.batch_id}"
        gen_system, gen_user = build_task_generation_prompt(challenge)
        generated = parse_json_response(call_teacher(openai, gen_system, gen_user))
        validate_generated_payload(generated)
        task: dict[str, Any] = {
            "task_id": task_id,
            "domain": challenge["track"],
            "prompt": generated["prompt"],
            "source_rights_status": challenge_provenance[challenge["id"]][0],
            "permission_to_derive": True,
            "provenance_reference": challenge_provenance[challenge["id"]][1],
            "owner_approval_id": challenge_provenance[challenge["id"]][2],
            "holdout": False,
            "contains_answer_key": False,
            "sensitive": False,
            "languages": list(LANGUAGES),
            "examples": generated["examples"],
            "hidden_test_cases": [],
        }
        adversarial_system, adversarial_user = build_adversarial_test_prompt(task)
        adversarial = parse_json_response(call_teacher(xai, adversarial_system, adversarial_user))
        hidden = adversarial.get("hidden_test_cases")
        if not isinstance(hidden, list):
            raise ValueError(f"Grok did not return hidden_test_cases for {challenge['id']}")
        task["hidden_test_cases"] = hidden
        errors = validate_task(task)
        if errors:
            raise ValueError(f"generated task {task_id} rejected: {','.join(errors)}")

        reference_verified = True
        task_reference_rows = []
        for language in LANGUAGES:
            code = extract_code(generated["reference_solutions"][language], language)
            code, sandbox, repair_attempts = repair_and_evaluate(
                engine, task, language, code, openai, "openai", "reference_solution", compiler_fix_rows
            )
            reference_verified = reference_verified and sandbox["passed"]
            row = {
                "task_id": task_id, "challenge_id": challenge["id"], "language": language,
                "teacher": "openai", "model_id": openai["model_id"],
                "code": code if sandbox.get("clean_room_passed", True) else None,
                "clean_room_status": "requires_human_review" if sandbox.get("clean_room_passed", True) else "blocked_license_marker",
                "code_sha256": sha256(code), "repair_attempts": repair_attempts,
                "sandbox": sandbox, "reference_verified": sandbox["passed"],
                "training_eligible": False,
            }
            reference_rows.append(row)
            task_reference_rows.append(row)

        if reference_verified:
            for language in LANGUAGES:
                system, user = teacher_prompt(task, language)
                for provider in providers:
                    code = extract_code(call_teacher(provider, system, user), language)
                    code, sandbox, repair_attempts = repair_and_evaluate(
                        engine, task, language, code, openai, provider["provider"], "teacher_solution", compiler_fix_rows
                    )
                    candidate_rows.append({
                        "task_id": task_id, "domain": task["domain"], "language": language,
                        "teacher": provider["provider"], "model_id": provider["model_id"],
                        "owner_approval_id": provider["owner_approval_id"],
                        "terms_review_reference": provider["terms_review_reference"],
                        "prompt_sha256": sha256(task["prompt"]), "code_sha256": sha256(code),
                        "repair_attempts": repair_attempts,
                        "code": code if sandbox.get("clean_room_passed", True) else None,
                        "clean_room_status": "requires_human_review" if sandbox.get("clean_room_passed", True) else "blocked_license_marker",
                        "sandbox": sandbox,
                        "provenance_status": "requires_independent_review",
                        "training_eligible": False, "training_status": "not_authorized_for_training",
                    })

        hidden_hashes = [
            sha256(case["stdin"] + "\0" + case["expected_stdout"])
            for case in task["hidden_test_cases"]
        ]
        generated_rows.append({
            "task_id": task_id, "challenge_id": challenge["id"], "challenge_title": challenge["title"],
            "domain": task["domain"], "prompt": task["prompt"], "examples": task["examples"],
            "source_rights_status": task["source_rights_status"],
            "permission_to_derive": task["permission_to_derive"],
            "provenance_reference": task["provenance_reference"],
            "owner_approval_id": task["owner_approval_id"],
            "provenance_status": "requires_independent_review",
            "clean_room_status": "requires_human_review",
            "permission_to_derive": True, "hidden_test_count": len(hidden),
            "hidden_test_hashes": hidden_hashes,
            "reference_verified": reference_verified,
            "reference_solution_hashes": {row["language"]: row["code_sha256"] for row in task_reference_rows},
            "catalog_scale_target": challenge.get("scale"),
            "scale_target_verified": False,
            "challenge_status_change_authorized": False,
            "training_eligible": False,
        })

    pairs = build_preferences(candidate_rows)
    write_jsonl(args.output_dir / "generated_task_candidates.jsonl", generated_rows)
    write_jsonl(args.output_dir / "reference_solutions.jsonl", reference_rows)
    write_jsonl(args.output_dir / "teacher_candidates.jsonl", candidate_rows)
    write_jsonl(args.output_dir / "preference_candidates.jsonl", pairs)
    write_jsonl(args.output_dir / "compiler_fix_candidates.jsonl", compiler_fix_rows)
    args.evidence_db.unlink(missing_ok=True)
    summary = {
        "schema": "dreamco.arena_teacher_task_factory_run.v1",
        "challenge_count": len(challenges),
        "generated_task_count": len(generated_rows),
        "reference_verified_count": sum(1 for row in generated_rows if row["reference_verified"]),
        "teacher_candidate_count": len(candidate_rows),
        "sandbox_passed_candidate_count": sum(1 for row in candidate_rows if row["sandbox"]["passed"]),
        "preference_candidate_count": len(pairs),
        "compiler_fix_candidate_count": len(compiler_fix_rows),
        "hidden_test_values_written": False,
        "training_started": False, "weights_changed": False, "checkpoint_promoted": False,
        "challenge_catalog_changed": False, "status": "review_queue_only",
    }
    (args.output_dir / "task_factory_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--policy", type=Path, default=ROOT / "config/language_arena/teacher-provider-policy.json")
    parser.add_argument("--permissions", type=Path, default=ROOT / "config/buddy-teacher-permissions.json")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/teacher-distill"))
    parser.add_argument("--evidence-db", type=Path, default=Path("artifacts/telemetry/task-factory-evidence.db"))
    parser.add_argument("--max-challenges", type=int, default=2)
    parser.add_argument("--challenge-ids", nargs="*", default=[])
    parser.add_argument("--batch-id", default="B1")
    args = parser.parse_args()
    print(json.dumps(run(args), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
