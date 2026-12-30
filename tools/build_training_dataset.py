"""Compile provenance-tagged original/approved records into filtered mixtures.

Input is JSONL. Synthetic records are accepted only when their teacher/output rights,
generator provenance, human/automated quality checks, and source lineage are explicit.
This compiler does not grant rights or create synthetic data by itself.
"""
from __future__ import annotations
import argparse, hashlib, json, random
from collections import Counter
from pathlib import Path
from typing import Any

REQUIRED = ("record_id","prompt","response","division_id","source_kind","source_ref","rights_status","training_permission","rights_evidence_ref","approved_by","source_sha256")
def sha256(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()
def validate_record(row:dict[str,Any])->list[str]:
    """Validate one JSON object without allowing malformed enum values to crash ingestion."""
    if not isinstance(row, dict):
        return ["record_must_be_object"]
    errors=[f"missing_{k}" for k in REQUIRED if row.get(k) in (None,"")]
    source_kind = row.get("source_kind")
    allowed_source_kinds = {"dreamco_original","approved_contributor","licensed","synthetic"}
    if not isinstance(source_kind, str) or source_kind not in allowed_source_kinds:
        errors.append("invalid_source_kind")
    if row.get("rights_status")!="APPROVED" or row.get("training_permission")!="GRANTED" or row.get("ai_training_allowed") is not True: errors.append("rights_not_approved")
    if row.get("source_sha256") and (len(str(row["source_sha256"]))!=64 or any(ch not in "0123456789abcdef" for ch in str(row["source_sha256"]).lower())): errors.append("invalid_source_sha256")
    if isinstance(row.get("division_id"),bool) or not isinstance(row.get("division_id"),int) or not 1<=row.get("division_id",0)<=65: errors.append("invalid_division_id")
    if source_kind == "synthetic":
        for k in ("teacher_model_id","teacher_output_rights_ref","generator_version","quality_review"):
            if not row.get(k): errors.append(f"synthetic_missing_{k}")
        quality_review = row.get("quality_review")
        if not isinstance(quality_review, str) or quality_review not in {"PASS","HUMAN_APPROVED"}: errors.append("synthetic_quality_not_passed")
    return errors
def compile_mixture(input_path:Path, output_path:Path, *, division_id:int|None=None, weights:dict[str,float]|None=None, seed:int=42)->dict:
    weights=weights or {"dreamco_original":.70,"approved_contributor":.10,"licensed":.10,"synthetic":.10}
    if any(v<0 for v in weights.values()) or abs(sum(weights.values())-1)>1e-6: raise ValueError("mixture weights must be non-negative and sum to 1")
    accepted=[]; rejected=[]; seen=set()
    for n,line in enumerate(input_path.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        row=json.loads(line); errors=validate_record(row)
        if division_id is not None and row.get("division_id")!=division_id: errors.append("wrong_division")
        rid=str(row.get("record_id",""))
        if rid in seen: errors.append("duplicate_record_id")
        if row.get("prompt") and row.get("response") and len(str(row["response"]).strip())<12: errors.append("low_information_response")
        if errors: rejected.append({"line":n,"record_id":rid,"reasons":sorted(set(errors))})
        else: seen.add(rid); accepted.append(row)
    by_kind={k:[r for r in accepted if r["source_kind"]==k] for k in weights}
    available={k:len(v) for k,v in by_kind.items()}
    if not any(available.values()): raise ValueError("no approved training records remain after filtering")
    # Preserve representation from every available source category, then use deterministic weighted resampling.
    active={k:v for k,v in weights.items() if available[k] and v>0}
    if not active: raise ValueError("no available source category has a positive mixture weight")
    total_weight=sum(active.values()); active={k:v/total_weight for k,v in active.items()}
    target=max(len(accepted),len(active)); raw={k:target*v for k,v in active.items()}
    quotas={k:max(1,int(raw[k])) for k in active}
    while sum(quotas.values())>target:
        candidates=[k for k in quotas if quotas[k]>1]
        if not candidates: break
        chosen=min(candidates,key=lambda k:(raw[k]-int(raw[k]),active[k],k)); quotas[chosen]-=1
    while sum(quotas.values())<target:
        chosen=max(active,key=lambda k:(raw[k]-int(raw[k]),active[k],k)); quotas[chosen]+=1; raw[chosen]=int(raw[chosen])
    rng=random.Random(seed); selected=[]
    for k in active:
        pool=by_kind[k][:]; rng.shuffle(pool)
        draws=rng.choices(pool,k=quotas[k])
        for draw_index,row in enumerate(draws):
            selected.append({**row,"_mixture_draw_index":draw_index})
    rng.shuffle(selected)
    output_path.parent.mkdir(parents=True,exist_ok=True)
    with output_path.open("w",encoding="utf-8") as f:
        for row in selected: f.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+"\n")
    counts=Counter(r["source_kind"] for r in selected)
    return {"schema":"dreamco.filtered_training_dataset.v1","input_sha256":sha256(input_path),"output_sha256":sha256(output_path),
            "division_id":division_id,"input_records":sum(available.values()),"accepted_records":len(accepted),
            "output_records":len(selected),"rejected_records":len(rejected),"rejection_reasons":dict(Counter(reason for x in rejected for reason in x["reasons"])),
            "mixture_counts":dict(counts),"requested_weights":weights,"effective_weights":active,"seed":seed,
            "rights_boundary":"All records require prior explicit rights approval; compiler does not grant rights.",
            "rejected_sample":rejected[:100]}
def main():
    p=argparse.ArgumentParser(); p.add_argument("--input",type=Path,required=True); p.add_argument("--output",type=Path,required=True); p.add_argument("--division-id",type=int); p.add_argument("--seed",type=int,default=42)
    a=p.parse_args(); report=compile_mixture(a.input,a.output,division_id=a.division_id,seed=a.seed)
    report_path=a.output.with_suffix(a.output.suffix+".report.json"); report_path.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"output":str(a.output),"records":report["output_records"],"rejected":report["rejected_records"],"report":str(report_path)}))
if __name__=="__main__": main()
