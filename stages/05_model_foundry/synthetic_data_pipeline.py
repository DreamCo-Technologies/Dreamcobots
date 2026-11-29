"""Deterministic filtering and mixture construction for already-approved synthetic data."""
from __future__ import annotations
import argparse,hashlib,json,random,re
from collections import Counter
from pathlib import Path
from typing import Any
SECRET=re.compile(r"""(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['"]?[A-Za-z0-9_./+\-=]{12,}""")
EMAIL=re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I)
PHONE=re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
def normalize(value:str)->str: return " ".join(value.casefold().split())
def filter_records(records:list[dict[str,Any]],*,min_quality:float=.75,contamination_hashes:set[str]|None=None):
    accepted=[]; counts=Counter(); seen=set(); blocked=contamination_hashes or set()
    for row in records:
        prompt,response=row.get("prompt"),row.get("response")
        if not isinstance(prompt,str) or not prompt.strip() or not isinstance(response,str) or not response.strip(): counts["missing_prompt_or_response"]+=1; continue
        if row.get("training_permission") is not True or row.get("rights_status")!="APPROVED": counts["rights_not_approved"]+=1; continue
        if row.get("teacher_output_rights") is not True: counts["teacher_output_rights_missing"]+=1; continue
        if row.get("privacy_review")!="PASSED": counts["privacy_review_failed"]+=1; continue
        combined=prompt+"\n"+response
        if SECRET.search(combined) or EMAIL.search(combined) or PHONE.search(combined): counts["secret_or_personal_data"]+=1; continue
        digest=hashlib.sha256(normalize(combined).encode()).hexdigest()
        if digest in seen: counts["duplicate"]+=1; continue
        if digest in blocked or row.get("contamination_match") is True: counts["contamination"]+=1; continue
        try: quality=float(row.get("quality_score",0))
        except (TypeError,ValueError): quality=0
        if not 0<=quality<=1 or quality<min_quality: counts["quality_below_threshold"]+=1; continue
        division=row.get("division_id")
        if not isinstance(division,int) or not 1<=division<=65: counts["invalid_division"]+=1; continue
        seen.add(digest); accepted.append({"id":str(row.get("id") or digest),"division_id":division,"category":str(row.get("category") or "general"),"prompt":prompt.strip(),"response":response.strip(),"quality_score":quality,"source_record_id":str(row.get("source_record_id") or ""),"content_sha256":digest}); counts["accepted"]+=1
    return accepted,counts
def build_mixture(rows:list[dict[str,Any]],weights:dict[str,float],*,seed:int=42):
    if not weights or any(float(v)<0 for v in weights.values()) or sum(map(float,weights.values()))<=0: raise ValueError("mixture weights must be non-negative and have a positive sum")
    groups={name:[r for r in rows if r["category"]==name] for name in weights}; total=sum(map(len,groups.values()))
    if not total: raise ValueError("no accepted records match requested mixture categories")
    rng=random.Random(seed); output=[]
    for category,weight in weights.items():
        group=groups[category]
        if not group or float(weight)==0: continue
        quota=max(1,round(total*float(weight)/sum(map(float,weights.values()))))
        output.extend(group[i%len(group)] for i in range(quota))
    rng.shuffle(output); return output
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--input",type=Path,required=True); p.add_argument("--output",type=Path,required=True); p.add_argument("--division-id",type=int); p.add_argument("--min-quality",type=float,default=.75); p.add_argument("--seed",type=int,default=42); p.add_argument("--contamination-hashes",type=Path); p.add_argument("--weights-json",default='{"lesson":0.5,"verified_trajectory":0.3,"synthetic_exercise":0.2}'); a=p.parse_args()
    records=[json.loads(x) for x in a.input.read_text().splitlines() if x.strip()]; blocked=set(a.contamination_hashes.read_text().splitlines()) if a.contamination_hashes else set(); accepted,counts=filter_records(records,min_quality=a.min_quality,contamination_hashes=blocked)
    if a.division_id is not None: accepted=[r for r in accepted if r["division_id"]==a.division_id]
    mixture=build_mixture(accepted,json.loads(a.weights_json),seed=a.seed); a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("w",encoding="utf-8") as f:
        for row in mixture: f.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+"\n")
    print(json.dumps({"accepted_and_mixed":len(mixture),"filter_counts":dict(counts),"output_sha256":hashlib.sha256(a.output.read_bytes()).hexdigest(),"training_started":False},sort_keys=True))
if __name__=="__main__": main()
