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
        errors.append("untrusted code execution must remain disabled")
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
    if set(implemented) != {"RE-BIN-001", "VC-INDEX-001"}:
        errors.append("only RE-BIN-001 and VC-INDEX-001 may be marked implemented until other runners exist")
    if "VC-LOG-001" not in ids or "VC-INDEX-001" not in ids or "RE-AST-001" not in ids:
        errors.append("required initial benchmark families are missing")
    return errors


def main() -> int:
    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    errors = validate_catalog(payload)
    if errors:
        raise SystemExit("\n".join(errors))
    print(json.dumps({"ok": True, "challenge_count": 10,
                      "implemented_count": 2, "spec_only_count": 8}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
