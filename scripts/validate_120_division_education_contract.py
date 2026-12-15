#!/usr/bin/env python3
"""Check the approved 120 independent training targets and crosswalk invariants."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config/generated/canonical-120-division-catalog.json"


def validate(payload: dict) -> list[str]:
    errors = []
    rows = payload.get("divisions", [])
    counts = payload.get("counts", {})
    ids = [row.get("division_id") for row in rows]
    types = [row.get("division_type") for row in rows]
    if payload.get("canonical_division_count") != 120 or len(rows) != 120:
        errors.append("canonical catalog must contain 120 independent training targets")
    if len(set(ids)) != 120:
        errors.append("all 120 division IDs must be unique")
    if types.count("masterbot") != 65 or types.count("domain") != 55:
        errors.append("division split must remain 65 MasterBots plus 55 separate domain models")
    if counts.get("approved_primary_links") != 45:
        errors.append("approved primary crosswalk must contain 45 links")
    if counts.get("approved_collaborator_links") != 10:
        errors.append("approved collaborator crosswalk must contain 10 links")
    if counts.get("shared_platform_masterbots") != 20:
        errors.append("20 shared-platform MasterBots must remain distinct")
    if counts.get("unresolved_domain_mappings") != 0 or counts.get("unresolved_masterbot_mappings") != 0:
        errors.append("approved crosswalk must have zero unresolved mappings")
    for row in rows:
        if row.get("shared_trainable_weights") is not False:
            errors.append(f'{row.get("division_id")}: trainable weights must remain independent')
        if row.get("training_scope") != "all_model_parameters_full_weight":
            errors.append(f'{row.get("division_id")}: full-weight training scope missing')
    return errors


def main() -> int:
    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    errors = validate(payload)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("PASS: 120 independent targets (65 MasterBots + 55 domain models); 45 primary, 10 collaborator, 20 shared-platform links.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
