"""Generate review-pending synthetic training candidates from approved DreamCo seeds.

Requires explicit teacher-output rights. Every generated record remains excluded from
training until a human rights/quality reviewer approves it and a signed manifest covers it.
"""
from __future__ import annotations
import argparse,hashlib,json,os,urllib.request
from pathlib import Path

def generate(input_path:Path,output_path:Path,*,endpoint:str,model:str,api_key:str,teacher_output_rights_ref:str,limit:int=100)->dict:
    if not teacher_output_rights_ref.strip(): raise PermissionError("teacher output training-rights evidence reference is required")
    out=[]; rejected=[]
    for n,line in enumerate(input_path.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        seed=json.loads(line)
        if seed.get("rights_status")!="APPROVED" or seed.get("training_permission")!="GRANTED" or not seed.get("source_ref") or not isinstance(seed.get("division_id"),int) or not 1<=seed.get("division_id",0)<=65:
            rejected.append({"line":n,"reason":"seed lacks approved rights, training permission, provenance, or valid division"}); continue
        if len(out)>=limit: break
        prompt=("Create one original educational example and answer based only on this approved DreamCo source. "
                "Do not quote large passages; preserve factual meaning and include a concise explanation.\n\n"
                +str(seed.get("prompt") or seed.get("content") or ""))
        payload=json.dumps({"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0.2}).encode()
        request=urllib.request.Request(endpoint.rstrip("/")+"/chat/completions",data=payload,
            headers={"Content-Type":"application/json","Authorization":"Bearer "+api_key})
        with urllib.request.urlopen(request,timeout=120) as response: result=json.loads(response.read().decode())
        text=str(result["choices"][0]["message"]["content"]).strip()
        if len(text)<30: rejected.append({"line":n,"reason":"generated answer failed minimum length"}); continue
        record_id="synthetic-"+hashlib.sha256((str(seed.get("record_id"))+text).encode()).hexdigest()[:20]
        out.append({"record_id":record_id,"prompt":str(seed.get("prompt") or seed.get("content") or ""),
            "response":text,"division_id":seed["division_id"],"source_kind":"synthetic",
            "source_ref":seed["source_ref"],"source_record_id":seed.get("record_id"),
            "rights_status":"PENDING_REVIEW","training_permission":"NOT_GRANTED",
            "teacher_model_id":model,"teacher_output_rights_ref":teacher_output_rights_ref,
            "generator_version":"dreamco-synthetic-candidates.v1","quality_review":"PENDING",
            "review_required":True})
    output_path.parent.mkdir(parents=True,exist_ok=True)
    with output_path.open("w",encoding="utf-8") as f:
        for row in out: f.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+"\n")
    return {"schema":"dreamco.synthetic_candidate_batch.v1","generated_candidates":len(out),"rejected_seeds":len(rejected),
            "output_sha256":hashlib.sha256(output_path.read_bytes()).hexdigest(),
            "status":"REVIEW_REQUIRED_NOT_TRAINABLE","teacher_model_id":model,
            "teacher_output_rights_ref":teacher_output_rights_ref,"rejected":rejected[:100],
            "truth_boundary":{"training_permission_granted":False,"signed_manifest_created":False}}
def main():
    p=argparse.ArgumentParser(); p.add_argument("--input",type=Path,required=True); p.add_argument("--output",type=Path,required=True); p.add_argument("--endpoint",required=True); p.add_argument("--model",required=True); p.add_argument("--api-key-env",default="DREAMCO_TEACHER_API_KEY"); p.add_argument("--teacher-output-rights-ref",required=True); p.add_argument("--limit",type=int,default=100)
    a=p.parse_args(); key=os.environ.get(a.api_key_env)
    if not key: raise PermissionError("teacher API key environment variable is not set")
    report=generate(a.input,a.output,endpoint=a.endpoint,model=a.model,api_key=key,teacher_output_rights_ref=a.teacher_output_rights_ref,limit=a.limit)
    a.output.with_suffix(a.output.suffix+".report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"generated":report["generated_candidates"],"rejected":report["rejected_seeds"]}))
if __name__=="__main__": main()
