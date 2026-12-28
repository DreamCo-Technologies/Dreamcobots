"""Run deterministic teacher/student comparisons on a signed evaluation-only holdout."""
from __future__ import annotations
import argparse,hashlib,importlib,json,re,time
from pathlib import Path
from typing import Any
from guardrails import iter_authorized_records,verify_signed_manifest
def load_predictor(spec:str):
    if ":" not in spec: raise ValueError("predictor must be module:function")
    module_name,function_name=spec.split(":",1); fn=getattr(importlib.import_module(module_name),function_name)
    if not callable(fn): raise TypeError("predictor entry point is not callable")
    return fn
def normalize(text:str)->str: return " ".join(re.sub(r"\s+"," ",text.casefold()).split())
def evaluate(predictor,model_path:str,rows:list[dict[str,Any]])->dict[str,Any]:
    exact=0; contains=0; latency=[]; outputs=[]
    for row in rows:
        start=time.perf_counter(); prediction=predictor(row["prompt"],model_path=model_path); elapsed=time.perf_counter()-start
        if not isinstance(prediction,str): raise TypeError("predictor must return a string")
        expected=normalize(str(row.get("expected_answer",""))); actual=normalize(prediction)
        exact+=int(bool(expected) and actual==expected); contains+=int(bool(expected) and expected in actual); latency.append(elapsed)
        outputs.append({"task_id":str(row.get("task_id") or row.get("id") or ""),"prediction":prediction,"prediction_sha256":hashlib.sha256(prediction.encode()).hexdigest()})
    count=len(rows)
    return {"examples":count,"exact_match":exact/count if count else 0.0,"answer_contains":contains/count if count else 0.0,"mean_latency_seconds":sum(latency)/count if count else 0.0,"outputs":outputs}
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--manifest",type=Path,required=True); p.add_argument("--signature",type=Path,required=True); p.add_argument("--public-key",type=Path,required=True); p.add_argument("--teacher-predictor",required=True); p.add_argument("--student-predictor",required=True); p.add_argument("--teacher-model",required=True); p.add_argument("--student-model",required=True); p.add_argument("--output",type=Path,required=True); a=p.parse_args()
    manifest=verify_signed_manifest(a.manifest,a.signature,a.public_key,verify_dataset_hashes=True)
    rows=list(iter_authorized_records(manifest,categories={"holdout_benchmarks"},splits={"holdout"}))
    if not rows: raise ValueError("signed manifest contains no authorized holdout benchmark rows")
    teacher=evaluate(load_predictor(a.teacher_predictor),a.teacher_model,rows); student=evaluate(load_predictor(a.student_predictor),a.student_model,rows)
    result={"schema":"dreamco.foundry.teacher_student_benchmark.v1","source_manifest_sha256":manifest["_source_manifest_sha256"],"holdout_used_for_training":False,"teacher":teacher,"student":student,"student_minus_teacher_exact_match":student["exact_match"]-teacher["exact_match"],"independent_verification":"NOT_YET_ATTESTED","commercial_release_eligible":False}
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8"); print(json.dumps({k:v for k,v in result.items() if k not in {"teacher","student"}},sort_keys=True))
if __name__=="__main__": main()
