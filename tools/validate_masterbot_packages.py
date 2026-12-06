"""Validate all 65 MasterBot package manifests against canonical mission contracts."""
from __future__ import annotations
import json
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parents[1]
def main() -> int:
    contracts=json.loads((ROOT/"config/masterbot-65-mission-contracts.json").read_text(encoding="utf-8"))
    registry=json.loads((ROOT/"config/masterbot-65-registry.json").read_text(encoding="utf-8"))
    schema=json.loads((ROOT/"config/schemas/masterbot-package-manifest.schema.json").read_text(encoding="utf-8"))
    errors=[]
    rows=contracts.get("divisions",[])
    expected=[(x["id"],x["name"]) for x in registry.get("divisions",[])]
    actual=[(x["masterbot_id"],x["masterbot_name"]) for x in rows]
    if len(rows)!=65 or actual!=expected: errors.append("mission contract identities do not match the 65-entry canonical registry")
    slugs=[x["slug"] for x in rows]
    if len(slugs)!=len(set(slugs)): errors.append("duplicate package slug")
    for row in rows:
        path=ROOT/row["package"]["path"]/"manifest.json"
        if not path.is_file():
            errors.append(f"{row['masterbot_name']}: missing {path.relative_to(ROOT)}")
            continue
        manifest=json.loads(path.read_text(encoding="utf-8"))
        for issue in Draft202012Validator(schema).iter_errors(manifest):
            errors.append(f"{row['masterbot_name']}: {issue.message}")
        if manifest.get("masterbot_id")!=row["masterbot_id"] or manifest.get("masterbot_name")!=row["masterbot_name"] or manifest.get("slug")!=row["slug"]:
            errors.append(f"{row['masterbot_name']}: package identity mismatch")
        if manifest.get("status")!="SPEC_ONLY" or manifest.get("runtime",{}).get("dispatch_enabled") is not False:
            errors.append(f"{row['masterbot_name']}: package readiness must remain fail-closed")
    print(json.dumps({"status":"invalid" if errors else "valid","package_count":len(rows),"errors":errors},indent=2))
    return 1 if errors else 0
if __name__=="__main__": raise SystemExit(main())
