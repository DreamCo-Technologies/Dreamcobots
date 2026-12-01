"""Fail-closed repository contract scanner.

A PASS means only that the checked repository contracts pass. It does not mean
the model is trained or the specialist repositories are production-certified.
"""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ".dreamco/capability.json", "schemas/curriculum.schema.json",
    "schemas/specialist_registry.schema.json", "config/specialist_repositories.json",
    "data/curriculum/universal_train.jsonl", "data/curriculum/universal_holdout.jsonl",
]

def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))

def main():
    errors, warnings = [], []
    missing = [p for p in REQUIRED if not (ROOT / p).is_file()]
    counts = {"train": 0, "holdout": 0}
    if missing:
        errors.append({"code": "MISSING_REQUIRED_FILE", "paths": missing})
    else:
        try:
            import jsonschema
            jsonschema.validate(load(".dreamco/capability.json"), {
                "type":"object", "required":["schema_version","repository","role","maturity_state","capabilities","contracts"]
            })
            registry = load("config/specialist_repositories.json")
            jsonschema.validate(registry, load("schemas/specialist_registry.schema.json"))
            ids = {"train": set(), "holdout": set()}
            schema = load("schemas/curriculum.schema.json")
            for split in ("train", "holdout"):
                path = ROOT / f"data/curriculum/universal_{split}.jsonl"
                for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    jsonschema.validate(row, schema)
                    if row["split"] != split:
                        raise ValueError(f"{path}:{line_no}: split label mismatch")
                    if row["id"] in ids[split]:
                        raise ValueError(f"duplicate ID in {split}: {row['id']}")
                    ids[split].add(row["id"])
                    counts[split] += 1
            overlap = ids["train"] & ids["holdout"]
            if overlap:
                errors.append({"code":"HOLDOUT_ID_OVERLAP","count":len(overlap)})
            if len(registry["repositories"]) != 14:
                errors.append({"code":"SPECIALIST_COUNT_MISMATCH","actual":len(registry["repositories"]),"expected":14})
            not_certified = [r["name"] for r in registry["repositories"] if r["state"] != "production-verified"]
            if not_certified:
                warnings.append({"code":"SPECIALISTS_NOT_CERTIFIED","repositories":not_certified})
        except Exception as exc:
            errors.append({"code":"VALIDATION_ERROR","message":str(exc)})
    evidence = {
        "status": "PASS" if not errors else "FAIL",
        "scope": "repository_contracts_only",
        "counts": counts,
        "specialist_repositories": 14 if not missing and "registry" in locals() else None,
        "warnings": warnings,
        "errors": errors,
    }
    evidence_dir = ROOT / "evidence"
    evidence_dir.mkdir(exist_ok=True)
    payload = json.dumps(evidence, indent=2, sort_keys=True)
    (evidence_dir / "frontier_readiness.json").write_text(payload + "\n", encoding="utf-8")
    (evidence_dir / "frontier_readiness.sha256").write_text(
        hashlib.sha256(payload.encode()).hexdigest() + "  frontier_readiness.json\n", encoding="utf-8"
    )
    print(payload)
    return 0 if evidence["status"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main())
