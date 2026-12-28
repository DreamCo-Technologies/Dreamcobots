#!/usr/bin/env python3
"""Generate deterministic manifests for the proposed 65-lane DreamCo curriculum."""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config/proposed-65-lane-curriculum.json"
CANONICAL = ROOT / "config/masterbot-65-registry.json"
DEFAULT_OUTPUT = ROOT / "stages/02_curriculum/manifests"
MODULES = [
("M1","Occupational foundations and task decomposition",["onet_task_ontology","domain_terminology","deterministic_rules"],"Map real occupational tasks; separate verified facts from assumptions.","onet_task_mapping"),
("M2","Engineering foundations and tool workflows",["software_engineering","tool_calling","error_recovery"],"Implement an original bounded workflow and prove behavior with deterministic tests.","unit_and_contract_tests"),
("M3","Machine-learning specialization and evaluation",["ml_task_adaptation","dataset_quality","holdout_benchmark"],"Plan rights-cleared task data, evaluate a baseline, and document limitations.","independent_holdout_evaluation"),
("M4","Authorized clean-room reverse engineering",["authorized_analysis","behavior_specification","clean_room_implementation"],"Analyze only owned or authorized targets; write an independent specification before implementation.","authorization_and_spec_review"),
("M5","Knowledge and skill distillation",["teacher_student_design","trajectory_verification","distillation_evaluation"],"Design a permissioned teacher/student experiment; do not train on unlicensed outputs or claim weight changes without a run.","teacher_student_quality_gate"),
("M6","Autonomous vibe coding and release discipline",["task_decomposition","code_generation","sandbox_execution","release_evidence"],"Turn a user goal into reviewed implementation, original code, sandbox tests and reproducible release evidence.","sandbox_regression_and_release_gate"),
]
def canonical_json(v: Any) -> bytes:
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def digest(v: Any) -> str:
    return hashlib.sha256(canonical_json(v)).hexdigest()
def read_obj(p: Path) -> dict:
    v=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(v,dict): raise ValueError(f"{p} must contain an object")
    return v
def load_lanes(path: Path=CATALOG) -> list[dict]:
    data=read_obj(path)
    if data.get("schema")!="dreamco.proposed_65_lane_blueprint.v1": raise ValueError("unsupported lane catalog schema")
    lanes=data.get("lanes")
    if not isinstance(lanes,list) or len(lanes)!=65: raise ValueError("catalog must contain exactly 65 lanes")
    ids=set(); names=set()
    for x in lanes:
        if not isinstance(x,dict): raise ValueError("lane must be an object")
        i,n,s,r=(x.get(k) for k in ("lane_id","name","specialty","role"))
        if not isinstance(i,int) or isinstance(i,bool) or not 1<=i<=65: raise ValueError("lane IDs must be 1..65")
        if i in ids or not isinstance(n,str) or not n.strip() or n in names: raise ValueError("lane IDs and names must be unique")
        if not isinstance(s,str) or not s.strip(): raise ValueError(f"lane {i} needs a specialty")
        if r!=("domain_division" if i<=45 else "shared_masterbot"): raise ValueError(f"lane {i} has incorrect role")
        ids.add(i); names.add(n)
    if ids!=set(range(1,66)): raise ValueError("catalog must cover IDs 1..65")
    return sorted(lanes,key=lambda x:x["lane_id"])
def canonical_map(path: Path=CANONICAL) -> dict[int,str]:
    rows=read_obj(path).get("divisions")
    if not isinstance(rows,list) or len(rows)!=65: raise ValueError("canonical registry must contain 65 divisions")
    out={}
    for row in rows:
        i,n=row.get("id"),row.get("name")
        if not isinstance(i,int) or isinstance(i,bool) or not 1<=i<=65 or i in out: raise ValueError("invalid canonical ID")
        if not isinstance(n,str) or not n.strip(): raise ValueError("invalid canonical name")
        out[i]=n
    if set(out)!=set(range(1,66)): raise ValueError("canonical registry must cover IDs 1..65")
    return out
def build_manifest(lane: dict, canonical_name: str) -> dict:
    i,name=lane["lane_id"],lane["name"]
    slug=re.sub(r"[^a-z0-9_]+","_",name.lower()).strip("_")
    modules=[]
    for code,title,pillars,objective,gate in MODULES:
        modules.append({"module_id":f"{i:02d}_{slug}_{code.lower()}","module_code":code,
          "title":f"{title}: {name}","learning_objective":objective,"specialty_context":lane["specialty"],
          "pillars":pillars,"practice":"Use original DreamCo-authored exercises and synthetic or item-level rights-cleared data; record inputs, expected outputs and limitations.",
          "assessment":"Pass the named gate with retained logs, reproducible fixtures and an independently reviewed rubric.",
          "sandbox_gate":gate,"completion_status":"not_started"})
    matched=name==canonical_name
    out={"schema":"dreamco.course_manifest.v1","lane_id":i,"proposed_name":name,"canonical_name":canonical_name,
      "role":lane["role"],"specialty":lane["specialty"],"mapping_status":"matched" if matched else "needs_owner_reconciliation",
      "mapping_note":None if matched else "Proposed label differs from config/masterbot-65-registry.json; production routing and names are unchanged.",
      "target_profile":"DreamCo-Buddy-45M (aspirational profile only; no checkpoint or architecture claim)",
      "content_ownership":{"curriculum_blueprint":"DreamCo-authored original curriculum structure",
        "third_party_sources":"separate item-level license, attribution and training-rights review required","exclusive_ownership_claim":False},
      "training_controls":{"training_eligible":False,"reason":"Requires approved provenance, privacy and safety review, signed dataset manifest, human run ticket and independent evaluation.",
        "training_started":False,"checkpoint_produced":False,"benchmark_passed":False},
      "integrations":{"buddy_course_track_registry":"proposed adapter integration; canonical registry unchanged",
        "foundry":"curriculum metadata only after policy and schema validation"},"modules":modules}
    out["content_sha256"]=digest(out); out["signature_status"]="unsigned_digest_only"
    return out
def generate(output_dir: Path=DEFAULT_OUTPUT, strict_names: bool=False) -> dict:
    lanes=load_lanes(); canonical=canonical_map(); output_dir.mkdir(parents=True,exist_ok=True)
    entries=[]; mismatches=[]
    for lane in lanes:
        name=canonical[lane["lane_id"]]; manifest=build_manifest(lane,name)
        if manifest["mapping_status"]!="matched":
            mismatches.append({"lane_id":lane["lane_id"],"proposed_name":lane["name"],"canonical_name":name})
        filename=f"{lane['lane_id']:02d}_{lane['name']}.json"
        (output_dir/filename).write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        entries.append({"lane_id":lane["lane_id"],"proposed_name":lane["name"],"canonical_name":name,
          "mapping_status":manifest["mapping_status"],"path":filename,"content_sha256":manifest["content_sha256"]})
    registry={"schema":"dreamco.course_track_registry.v1","lane_count":65,"domain_division_count":45,
      "shared_masterbot_count":20,"mapping_mismatch_count":len(mismatches),"mapping_mismatches":mismatches,
      "signature_status":"unsigned_digest_only","training_started":False,"entries":entries}
    registry["registry_sha256"]=digest(registry)
    (output_dir/"course_track_registry.json").write_text(json.dumps(registry,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    if strict_names and mismatches: raise ValueError(f"{len(mismatches)} proposed names differ from canonical registry")
    return registry
def main() -> int:
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output-dir",type=Path,default=DEFAULT_OUTPUT)
    p.add_argument("--strict-canonical-names",action="store_true"); a=p.parse_args()
    r=generate(a.output_dir,a.strict_canonical_names)
    print(json.dumps({"generated_manifests":r["lane_count"],"domain_divisions":45,"shared_masterbots":20,
      "canonical_name_mismatches":r["mapping_mismatch_count"],"signature_status":r["signature_status"],
      "training_started":False,"output_dir":str(a.output_dir)},indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
