from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROGRAM_JSON = ROOT / "config/generated/buddy_success_program.json"
PUBLIC_SCRIPT = ROOT / "website/data/buddy-success-program.js"


def test_public_success_program_matches_canonical_generated_json():
    """The browser artifact must be an exact serialization of the canonical program."""
    canonical = json.loads(PROGRAM_JSON.read_text(encoding="utf-8"))
    script = PUBLIC_SCRIPT.read_text(encoding="utf-8")
    prefix = "window.BUDDY_SUCCESS_PROGRAM="
    assert script.startswith(prefix)
    payload = script[len(prefix):].strip()
    assert payload.endswith(";")
    public = json.loads(payload[:-1])
    assert public == canonical


def test_success_program_keeps_release_and_credential_truth_boundaries():
    program = json.loads(PROGRAM_JSON.read_text(encoding="utf-8"))
    trust = program["trust_and_access"]
    assert trust["raw_credentials_accepted"] is False
    assert trust["credential_handling"] == "vault_reference_only"
    assert trust["universal_control_claimed"] is False
    assert trust["connector_health_and_scope_evidence_required"] is True
    assert program["model_program"]["permanent_best_model_ranking_claimed"] is False
    assert program["organization_intelligence"]["live_benchmarks_completed"] == 0
