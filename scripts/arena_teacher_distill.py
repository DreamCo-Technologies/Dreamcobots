#!/usr/bin/env python3
"""Dual-teacher Arena collection; sandbox verification only, never automatic training."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
POLICY_PATH = ROOT / "config/language_arena/teacher-provider-policy.json"
PERMISSIONS_PATH = ROOT / "config/buddy-teacher-permissions.json"
ENDPOINTS = {"openai": "https://api.openai.com/v1/chat/completions", "xai": "https://api.x.ai/v1/chat/completions"}
API_KEYS = {"openai": "OPENAI_API_KEY", "xai": "XAI_API_KEY"}
LANGUAGES = ("python", "c", "rust", "swift")
MAX_CODE_BYTES, MAX_TASKS_HARD_LIMIT, MAX_CASES = 100_000, 25, 32
BANNED_LICENSE_PATTERNS = (
    r"SPDX-License-Identifier", r"Copyright\s+\(c\)", r"All rights reserved",
    r"GNU General Public License", r"Apache License", r"MIT License", r"BSD \d-Clause",
)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_policy(path: Path = POLICY_PATH) -> dict[str, Any]:
    policy = json.loads(path.read_text(encoding="utf-8"))
    if policy.get("schema") != "dreamco.language_arena_teacher_provider_policy.v1":
        raise ValueError("unsupported teacher provider policy schema")
    execution = policy.get("execution_policy", {})
    if execution.get("manual_dispatch_only") is not True or execution.get("sandbox_required") is not True:
        raise PermissionError("manual dispatch and mandatory sandbox policy are required")
    if execution.get("automatic_weight_training") is not False:
        raise PermissionError("teacher collection must not automatically train weights")
    return policy


def approved_providers(
    policy: dict[str, Any],
    environ: dict[str, str] | None = None,
    permissions_path: Path = PERMISSIONS_PATH,
) -> list[dict[str, str]]:
    env = os.environ if environ is None else environ
    permissions = json.loads(permissions_path.read_text(encoding="utf-8"))
    if permissions.get("schema") != "dreamco.buddy_teacher_permissions.v1" or permissions.get("default") != "DENY":
        raise PermissionError("canonical Buddy teacher permission policy is missing or not default-deny")
    blocked = set(permissions.get("blocked_teachers", []))
    if "*" in blocked:
        raise PermissionError("canonical Buddy teacher policy still blocks all teacher models")
    grants = permissions.get("approved_teachers", [])
    if not isinstance(grants, list):
        raise PermissionError("approved_teachers must be a list")
    approved = []
    for name, entry in policy.get("providers", {}).items():
        if name not in ENDPOINTS or not isinstance(entry, dict) or entry.get("enabled") is not True:
            continue
        model_id = entry.get("model_id")
        reviewed_at = entry.get("terms_reviewed_at")
        reference = entry.get("terms_review_reference")
        owner_approval_id = entry.get("owner_approval_id")
        if (
            entry.get("terms_reviewed") is not True
            or entry.get("output_training_permitted") is not True
            or not owner_approval_id
            or not isinstance(model_id, str) or not model_id.strip()
            or not isinstance(reviewed_at, str)
            or not isinstance(reference, str) or not reference.strip()
        ):
            raise PermissionError(f"{name} is enabled without complete model-specific terms and owner approval")
        if name in blocked or model_id in blocked:
            raise PermissionError(f"{name}/{model_id} is blocked by canonical Buddy teacher policy")
        matching_grant = next((grant for grant in grants if isinstance(grant, dict)
            and grant.get("provider_id") == name
            and grant.get("model_id") == model_id
            and grant.get("teacher_output_training_permitted") is True
            and grant.get("license_reviewed") is True
            and grant.get("terms_review_reference") == reference
            and grant.get("owner_approval_id") == owner_approval_id), None)
        if matching_grant is None:
            raise PermissionError(f"{name}/{model_id} has no matching canonical Buddy teacher permission grant")
        try:
            parsed = datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError("timezone required")
        except ValueError as exc:
            raise PermissionError(f"{name} terms review timestamp must be timezone-aware") from exc
        key_name = API_KEYS[name]
        if not env.get(key_name):
            raise PermissionError(f"{key_name} is required for enabled provider {name}")
        approved.append({
            "provider": name,
            "model_id": model_id.strip(),
            "endpoint": ENDPOINTS[name],
            "api_key": env[key_name],
            "terms_review_reference": reference,
            "owner_approval_id": str(owner_approval_id),
        })
    if len(approved) != 2:
        raise PermissionError("both OpenAI and xAI require explicit model-specific approval before dual-teacher runs")
    return approved

def validate_task(task: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(task, dict):
        return ["task_not_object"]
    task_id = task.get("task_id")
    if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,95}", task_id):
        errors.append("invalid_task_id")
    if task.get("domain") not in {"vibe_coding", "reverse_engineering"}:
        errors.append("invalid_domain")
    if not isinstance(task.get("prompt"), str) or not task.get("prompt", "").strip():
        errors.append("invalid_prompt")
    if task.get("source_rights_status") not in {"dreamco_owned", "dreamco_commissioned_with_assignment"}:
        errors.append("source_rights_not_approved")
    if task.get("permission_to_derive") is not True:
        errors.append("permission_to_derive_missing")
    if task.get("holdout") is not False or task.get("contains_answer_key") is not False:
        errors.append("holdout_or_answer_key_not_excluded")
    if task.get("sensitive") is not False:
        errors.append("sensitive_data_not_excluded")
    languages = task.get("languages", list(LANGUAGES))
    if (not isinstance(languages, list) or not languages or any(not isinstance(x, str) or x not in LANGUAGES for x in languages) or len(set(languages)) != len(languages)):
        errors.append("invalid_languages")
    examples = task.get("examples")
    hidden = task.get("hidden_test_cases", [])
    if not isinstance(examples, list) or not 1 <= len(examples) <= 5:
        errors.append("invalid_public_examples")
    if not isinstance(hidden, list) or len(hidden) > MAX_CASES - 5:
        errors.append("invalid_hidden_test_cases")
    cases = (examples if isinstance(examples, list) else []) + (hidden if isinstance(hidden, list) else [])
    if len(cases) > MAX_CASES:
        errors.append("too_many_total_test_cases")
    for index, case in enumerate(cases):
        if not isinstance(case, dict) or not isinstance(case.get("stdin"), str) or not isinstance(case.get("expected_stdout"), str):
            errors.append(f"invalid_test_case_{index}")
    return errors


def load_tasks(path: Path, max_tasks: int) -> list[dict[str, Any]]:
    resolved = path.resolve()
    allowed_roots = (ROOT / "config/language_arena", ROOT / "arena/prompts")
    allowed_files = { (ROOT / "arena/telemetry/failed_tasks.jsonl").resolve() }
    if resolved not in allowed_files and not any(resolved.is_relative_to(root.resolve()) for root in allowed_roots):
        raise PermissionError("prompt file must be inside config/language_arena, arena/prompts, or the approved failed_tasks.jsonl file")
    path = resolved
    if not 1 <= max_tasks <= MAX_TASKS_HARD_LIMIT:
        raise ValueError(f"max_tasks must be between 1 and {MAX_TASKS_HARD_LIMIT}")
    tasks, seen = [], set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        task = json.loads(line)
        errors = validate_task(task)
        if errors:
            raise ValueError(f"prompt line {line_number} rejected: {','.join(errors)}")
        if task["task_id"] in seen:
            raise ValueError(f"duplicate task_id: {task['task_id']}")
        seen.add(task["task_id"])
        tasks.append(task)
        if len(tasks) >= max_tasks:
            break
    if not tasks:
        raise ValueError("no eligible non-holdout prompts found")
    return tasks


def merge_hidden_tests(tasks: list[dict[str, Any]], path: Path | None) -> None:
    if path is None:
        return
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("hidden test secret must be a JSON object keyed by task_id")
    known_ids = {task["task_id"] for task in tasks}
    unknown_ids = set(payload) - known_ids
    if unknown_ids:
        raise ValueError("hidden test secret contains task IDs absent from the public prompt batch")
    for task in tasks:
        extra = payload.get(task["task_id"], [])
        if not isinstance(extra, list):
            raise ValueError(f"hidden tests for {task['task_id']} must be a list")
        current = task.get("hidden_test_cases", [])
        if len(current) + len(extra) > MAX_CASES - len(task["examples"]):
            raise ValueError(f"hidden test count exceeds limit for {task['task_id']}")
        task["hidden_test_cases"] = current + extra
        errors = validate_task(task)
        if errors:
            raise ValueError(f"hidden tests rejected for {task['task_id']}: {','.join(errors)}")


def teacher_prompt(task: dict[str, Any], language: str) -> tuple[str, str]:
    system = (
        f"You are a clean-room {language.upper()} programming instructor. "
        "Write one self-contained program using only the language standard library. "
        "Read input from stdin and emit exactly the required stdout. Do not use network access, "
        "external packages, copied third-party code, license headers, copyright notices, or prose. Return source code only."
    )
    user = (
        f"Task ID: {task['task_id']}\nDomain: {task['domain']}\nSpecification:\n{task['prompt']}\n\n"
        "The following are public training examples, not private holdouts:\n"
        + json.dumps(task["examples"], ensure_ascii=False)
        + "\nReturn only source code."
    )
    return system, user


def call_teacher(provider: dict[str, str], system: str, user: str, timeout: int = 60) -> str:
    payload = {
        "model": provider["model_id"],
        "temperature": 0.2,
        "max_tokens": 4096,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    request = urllib.request.Request(
        provider["endpoint"],
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {provider['api_key']}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("provider returned no text content")
        return content
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, TypeError, json.JSONDecodeError, TimeoutError) as exc:
        raise RuntimeError(f"teacher request failed for {provider['provider']} ({type(exc).__name__})") from exc


def extract_code(raw: str, language: str) -> str:
    aliases = {"python": ("python", "py"), "c": ("c", "h"), "rust": ("rust", "rs"), "swift": ("swift",)}[language]
    fence = re.escape(chr(96) * 3)
    blocks = re.findall(fence + r"([A-Za-z0-9_+-]*)\s*\n(.*?)" + fence, raw, re.DOTALL)
    matching = [body.strip() for label, body in blocks if not label or label.lower() in aliases]
    if len(matching) > 1:
        raise ValueError("teacher returned multiple code blocks")
    code = matching[0] if matching else raw.strip()
    if len(code.encode("utf-8")) > MAX_CODE_BYTES:
        raise ValueError("teacher source exceeds size limit")
    if not code:
        raise ValueError("teacher returned empty source")
    return code


def clean_room_check(code: str) -> tuple[bool, str]:
    if not code or len(code.strip()) < 10:
        return False, "empty_or_too_short"
    for pattern in BANNED_LICENSE_PATTERNS:
        if re.search(pattern, code, re.IGNORECASE):
            return False, "license_or_copyright_marker"
    return True, "no_known_license_marker_detected"


def evaluate_candidate(engine: Any, task: dict[str, Any], language: str, code: str, include_repair_errors: bool = False) -> dict[str, Any]:
    clean, clean_reason = clean_room_check(code)
    examples = task["examples"]
    hidden = task.get("hidden_test_cases", [])
    if not clean:
        return {
            "passed": False, "passed_cases": 0, "total_cases": len(examples) + len(hidden),
            "mean_score": -100.0, "environment": "clean_room_gate",
            "public_example_count": len(examples), "hidden_test_count": len(hidden),
            "hidden_tests_present": bool(hidden), "clean_room_passed": False,
            "clean_room_reason": clean_reason, "cases": [],
        }
    case_results = []
    all_cases = [(case, "public_example") for case in examples] + [(case, "hidden_test") for case in hidden]
    for index, (case, visibility) in enumerate(all_cases):
        result = engine.evaluate_submission(
            challenge_id=task["task_id"],
            track=task["domain"],
            language=language,
            source_code=code,
            test_input=case["stdin"],
            validator_fn=lambda actual, expected=case["expected_stdout"]: actual == expected,
            source_commit="",
            sandbox_required=True,
        )
        case_row = {
            "case_index": index, "visibility": visibility,
            "passed": bool(result.passed_tests), "compiled": bool(result.compiled),
            "score": float(result.score), "environment": result.environment, "error_present": bool(result.error),
            "error_sha256": sha256(result.error or ""),
            "source_sha256": result.source_sha256, "test_input_sha256": result.test_input_sha256,
        }
        if include_repair_errors:
            case_row["repair_error"] = result.error or ""
        case_results.append(case_row)
        if result.error == "SANDBOX_REQUIRED":
            break
    passed = len(case_results) == len(all_cases) and all(row["passed"] for row in case_results)
    scores = [row["score"] for row in case_results]
    return {
        "passed": passed, "passed_cases": sum(1 for row in case_results if row["passed"]),
        "total_cases": len(all_cases),
        "public_example_count": len(examples),
        "hidden_test_count": len(hidden),
        "hidden_tests_present": bool(hidden),
        "clean_room_passed": True, "clean_room_reason": clean_reason,
        "mean_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
        "environment": case_results[0]["environment"] if case_results else "unknown",
        "cases": case_results,
    }


def compiler_error_text(sandbox: dict[str, Any]) -> str | None:
    excluded = ("sandbox_required", "docker", "toolchain", "image_not_found", "permission denied")
    for case in sandbox.get("cases", []):
        error = str(case.get("repair_error") or "")
        if case.get("compiled") is False and error and not any(token in error.lower() for token in excluded):
            return error[:8000]
    return None


def build_repair_prompt(task: dict[str, Any], language: str, code: str, compiler_stderr: str) -> tuple[str, str]:
    system = (
        f"You are a minimal compiler-error repair specialist for {language.upper()}. "
        "Fix only the reported compile or syntax error. Preserve the specified behavior, use only the standard library, "
        "do not add dependencies, do not refactor unrelated code, and return the complete corrected source only."
    )
    user = (
        f"Task:\n{task['prompt']}\n\nPublic examples:\n{json.dumps(task['examples'], ensure_ascii=False)}\n\n"
        f"Current source:\n{code}\n\nCompiler diagnostic:\n{compiler_stderr}\n\n"
        "Return only the complete corrected source. Hidden tests and their expected outputs are not included."
    )
    return system, user


def build_preferences(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in records:
        grouped.setdefault((row["task_id"], row["language"]), []).append(row)
    pairs = []
    for (task_id, language), candidates in sorted(grouped.items()):
        if len(candidates) != 2 or len({x["sandbox"]["environment"] for x in candidates}) != 1:
            continue
        if not all(row["sandbox"].get("clean_room_passed", True) for row in candidates):
            continue
        ordered = sorted(
            candidates,
            key=lambda row: (bool(row["sandbox"]["passed"]), row["sandbox"]["mean_score"]),
            reverse=True,
        )
        if ordered[0]["code_sha256"] == ordered[1]["code_sha256"]:
            continue
        pairs.append({
            "task_id": task_id, "language": language,
            "provisional_chosen_teacher": ordered[0]["teacher"],
            "provisional_rejected_teacher": ordered[1]["teacher"],
            "chosen_code_sha256": ordered[0]["code_sha256"],
            "rejected_code_sha256": ordered[1]["code_sha256"],
            "evidence_basis": "isolated_sandbox_correctness_then_same_environment_score",
            "status": "preference_candidate_requires_human_review",
            "training_eligible": False,
        })
    return pairs


def run(args: argparse.Namespace) -> dict[str, Any]:
    policy = load_policy(args.policy)
    tasks = load_tasks(args.prompts, args.max_tasks)
    merge_hidden_tests(tasks, args.hidden_tests)
    providers = approved_providers(policy, permissions_path=args.permissions)
    from scripts.language_arena_competition import LanguageArenaEngine

    engine = LanguageArenaEngine(
        db_path=str(args.evidence_db),
        sft_out_path=str(args.output_dir / "not_used_for_training.jsonl"),
        timeout_seconds=15,
    )
    records = []
    compiler_fix_records = []
    repair_teacher = next(provider for provider in providers if provider["provider"] == "openai")
    for task in tasks:
        for language in task.get("languages", list(LANGUAGES)):
            system, user = teacher_prompt(task, language)
            for provider in providers:
                raw = call_teacher(provider, system, user)
                code = extract_code(raw, language)
                initial_code = code
                sandbox = evaluate_candidate(engine, task, language, code, include_repair_errors=True)
                repair_attempts = 0
                while repair_attempts < 3:
                    compiler_stderr = compiler_error_text(sandbox)
                    if not compiler_stderr:
                        break
                    repair_system, repair_user = build_repair_prompt(task, language, code, compiler_stderr)
                    repaired = extract_code(call_teacher(repair_teacher, repair_system, repair_user), language)
                    if repaired == code:
                        break
                    repair_attempts += 1
                    repaired_sandbox = evaluate_candidate(engine, task, language, repaired, include_repair_errors=True)
                    compiler_fix_records.append({
                        "task_id": task["task_id"], "language": language,
                        "original_teacher": provider["provider"], "repair_teacher": "openai",
                        "attempt": repair_attempts, "broken_code_sha256": sha256(code),
                        "repaired_code_sha256": sha256(repaired),
                        "compiler_error_sha256": sha256(compiler_stderr),
                        "repair_compiled": all(case["compiled"] for case in repaired_sandbox["cases"]),
                        "repair_passed_all_tests": repaired_sandbox["passed"],
                        "broken_code": code if sandbox.get("clean_room_passed", True) else None,
                        "repaired_code": repaired if repaired_sandbox.get("clean_room_passed", True) else None,
                        "status": "compiler_fix_candidate_requires_human_review" if repaired_sandbox.get("clean_room_passed", True) else "blocked_clean_room_gate",
                        "training_eligible": False,
                    })
                    code, sandbox = repaired, repaired_sandbox
                    if sandbox["passed"] or not compiler_error_text(sandbox):
                        break
                for case in sandbox["cases"]:
                    case.pop("repair_error", None)
                records.append({
                    "task_id": task["task_id"], "domain": task["domain"], "language": language,
                    "teacher": provider["provider"], "model_id": provider["model_id"],
                    "owner_approval_id": provider["owner_approval_id"],
                    "terms_review_reference": provider["terms_review_reference"],
                    "prompt_sha256": sha256(task["prompt"]),
                    "initial_code_sha256": sha256(initial_code), "code_sha256": sha256(code),
                    "repair_attempts": repair_attempts, "code": code if sandbox.get("clean_room_passed", True) else None, "sandbox": sandbox,
                    "provenance_status": "requires_independent_review",
                    "clean_room_status": "requires_human_review" if sandbox.get("clean_room_passed", True) else "blocked_license_marker",
                    "training_eligible": False, "training_status": "not_authorized_for_training",
                })
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "teacher_candidates.jsonl").open("w", encoding="utf-8") as handle:
        for row in records:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    pairs = build_preferences(records)
    with (args.output_dir / "compiler_fix_candidates.jsonl").open("w", encoding="utf-8") as handle:
        for row in compiler_fix_records:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    with (args.output_dir / "preference_candidates.jsonl").open("w", encoding="utf-8") as handle:
        for row in pairs:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    # The Arena engine persists stdout/error details for local debugging. Do not
    # publish that raw database because stdout can echo private hidden-test inputs.
    args.evidence_db.unlink(missing_ok=True)
    summary = {
        "schema": "dreamco.arena_teacher_distill_run.v1", "task_count": len(tasks),
        "candidate_count": len(records), "sandbox_passed": sum(1 for row in records if row["sandbox"]["passed"]),
        "preference_candidate_count": len(pairs), "compiler_fix_candidate_count": len(compiler_fix_records), "training_started": False,
        "weights_changed": False, "checkpoint_promoted": False,
        "committed_to_repository": False, "status": "review_queue_only",
    }
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--policy", type=Path, default=POLICY_PATH)
    parser.add_argument("--permissions", type=Path, default=PERMISSIONS_PATH)
    parser.add_argument("--hidden-tests", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/teacher-distill"))
    parser.add_argument("--evidence-db", type=Path, default=Path("artifacts/telemetry/teacher-evidence.db"))
    parser.add_argument("--max-tasks", type=int, default=10)
    args = parser.parse_args()
    summary = run(args)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
