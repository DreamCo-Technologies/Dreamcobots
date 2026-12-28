"""Validate the governed ten-challenge language-arena catalog."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "language_arena" / "challenges.json"
REQUIRED_TRACKS = {"vibe_coding", "reverse_engineering"}


def validate_catalog(payload: dict) -> list[str]:
    errors: list[str] = []
    if payload.get("schema") != "dreamco.language_arena_challenge_catalog.v1":
        errors.append("unsupported catalog schema")
    if payload.get("version") != 1:
        errors.append("unsupported catalog version")
    policy = payload.get("policy", {})
    for key in ("correctness_is_hard_gate", "compare_only_matching_environment",
                "missing_metrics_are_null_not_zero", "training_requires_separate_provenance_approval"):
        if policy.get(key) is not True:
            errors.append(f"required policy must be true: {key}")
    if policy.get("untrusted_code_execution_enabled") is not False:
        errors.append("untrusted code execution must remain disabled outside the sandbox")
    if policy.get("sandboxed_execution_only") is not True:
        errors.append("untrusted code must run only inside the isolated sandbox")
    challenges = payload.get("challenges")
    if not isinstance(challenges, list) or len(challenges) != 10:
        errors.append("catalog must contain exactly ten challenge records")
        return errors
    ids = [item.get("id") for item in challenges if isinstance(item, dict)]
    if len(ids) != len(challenges) or len(set(ids)) != len(ids):
        errors.append("challenge records must be objects with unique IDs")
    for item in challenges:
        if not isinstance(item, dict):
            continue
        for field in ("id", "title", "objective", "input_contract", "output_contract",
                      "correctness_dimensions", "scale"):
            if not item.get(field):
                errors.append(f"{item.get('id', '<unknown>')} missing {field}")
        if item.get("track") not in REQUIRED_TRACKS:
            errors.append(f"{item.get('id', '<unknown>')} has invalid track")
        if item.get("status") not in {"implemented", "spec_only"}:
            errors.append(f"{item.get('id', '<unknown>')} has invalid status")
    implemented = [item.get("id") for item in challenges if item.get("status") == "implemented"]
    if set(implemented) != {"RE-BIN-001", "VC-INDEX-001", "VC-LOG-001"}:
        errors.append("only RE-BIN-001, VC-INDEX-001, and sandbox-verified VC-LOG-001 may be marked implemented")
    if "VC-LOG-001" not in ids or "VC-INDEX-001" not in ids or "RE-AST-001" not in ids:
        errors.append("required initial benchmark families are missing")
    reference_ids = {"RE-AST-001", "VC-JSON-001", "VC-LEX-001", "VC-SQL-001", "RE-SCHEMA-001", "VC-CONC-001", "RE-CSV-001"}
    reference_rows = {item.get("id"): item for item in challenges if isinstance(item, dict)}
    vclog = reference_rows.get("VC-LOG-001", {})
    if vclog.get("status") != "implemented":
        errors.append("VC-LOG-001 must be implemented only after its four-language sandbox run")
    if vclog.get("reference_status") != "four_language_sandbox_verified_fixture_scale_pending":
        errors.append("VC-LOG-001 must distinguish fixture verification from pending 100000-record scale")
    if vclog.get("four_language_execution_status") != "SANDBOX_VERIFIED":
        errors.append("VC-LOG-001 requires four-language sandbox evidence")
    if vclog.get("untrusted_execution_status") != "SANDBOX_VERIFIED":
        errors.append("VC-LOG-001 untrusted submissions must be verified inside the sandbox")
    if vclog.get("scale_verification_status") != "PENDING":
        errors.append("VC-LOG-001 100000-record scale status must remain pending")
    evidence = vclog.get("verification_evidence", {})
    expected_specialists = {
        "python": "ad2e1e22b0e3cff46caa65a1e707a591c79dfdf5",
        "c": "19230f6116b6a71703ccd7f74f0f28046a549630",
        "rust": "5370458b32164150130bacc27cbe5220b44d94d7",
        "swift": "73e21c9771ab812d362981e1fe84d46af8831f84",
    }
    if evidence.get("central_repository_commit") != "157b304ccb9de66205bcdf89f3b485a66068e605":
        errors.append("VC-LOG-001 central evidence commit does not match the verified run")
    if evidence.get("workflow_run_id") != 49491096952 or evidence.get("workflow_name") != "DreamCo Four-Language Arena":
        errors.append("VC-LOG-001 workflow evidence identity is missing or incorrect")
    if evidence.get("all_language_cases_passed") is not True:
        errors.append("VC-LOG-001 must record all language cases passing")
    if evidence.get("specialist_commits") != expected_specialists:
        errors.append("VC-LOG-001 specialist revisions do not match the sandboxed PR commits")
    for challenge_id in reference_ids:
        item = reference_rows.get(challenge_id, {})
        if item.get("status") != "spec_only":
            errors.append(f"{challenge_id} must remain spec_only until four-language evidence exists")
        if item.get("reference_status") != "python_reference_available_not_four_language_complete":
            errors.append(f"{challenge_id} missing truthful Python reference status")
        if item.get("reference_runner") != "scripts/arena_reference_challenges.py" or not item.get("reference_function"):
            errors.append(f"{challenge_id} missing bounded reference runner metadata")
        elif not (ROOT / item["reference_runner"]).is_file():
            errors.append(f"{challenge_id} reference runner file is missing")
        if item.get("four_language_execution_status") != "NOT_IMPLEMENTED":
            errors.append(f"{challenge_id} must not claim four-language execution")
    return errors


def main() -> int:
    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    errors = validate_catalog(payload)
    if errors:
        raise SystemExit("\n".join(errors))
    print(json.dumps({"ok": True, "challenge_count": 10,
                      "implemented_count": 3, "spec_only_count": 7,
                      "python_reference_kernel_count": 7}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
