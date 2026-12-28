"""Run reproducible student/teacher comparisons against a signed holdout manifest.

Endpoints must be controlled, compatible chat-completion APIs. The benchmark dataset
is evaluation-only and is never passed to a trainer. This harness reports simple,
auditable exact/substring checks; domain owners should add rubric graders separately.
"""
from __future__ import annotations
import argparse, hashlib, json, time, urllib.request
from pathlib import Path
from typing import Any
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"stages/05_model_foundry"))
from guardrails import verify_signed_manifest, iter_authorized_records

def load_authorized_holdout(manifest_path,signature_path,public_key_path):
    manifest=verify_signed_manifest(manifest_path,signature_path,public_key_path,verify_dataset_hashes=False)
    rows=list(iter_authorized_records(manifest,categories={"holdout_benchmarks"},splits={"holdout"}))
    if not rows: raise ValueError("signed manifest contains no holdout benchmark rows")
    return rows

def call_endpoint(base_url:str,api_key:str,model:str,prompt:str,timeout:int=90)->tuple[str,float]:
    payload=json.dumps({"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0}).encode()
    req=urllib.request.Request(base_url.rstrip("/")+"/chat/completions",data=payload,headers={"Content-Type":"application/json","Authorization":"Bearer "+api_key})
    start=time.perf_counter()
    with urllib.request.urlopen(req,timeout=timeout) as response: body=json.loads(response.read().decode())
    return str(body["choices"][0]["message"]["content"]),time.perf_counter()-start

def score(output:str,row:dict[str,Any])->float:
    mode=row.get("scoring","exact")
    expected=str(row.get("expected","")).strip().casefold()
    actual=output.strip().casefold()
    if mode=="exact": return float(actual==expected)
    if mode=="contains": return float(bool(expected) and expected in actual)
    if mode=="all_terms":
        terms=[str(x).casefold() for x in row.get("required_terms",[])]
        return sum(term in actual for term in terms)/max(1,len(terms))
    raise ValueError("unsupported scoring mode")

def run_comparison(rows,student:dict,teacher:dict,api_key:str)->dict:
    results=[]
    for row in rows:
        prompt=str(row.get("prompt","")).strip()
        if not prompt or not row.get("expected") and not row.get("required_terms"): continue
        s,st=call_endpoint(student["url"],api_key,student["model"],prompt)
        t,tt=call_endpoint(teacher["url"],api_key,teacher["model"],prompt)
        results.append({"task_id":row.get("task_id") or row.get("id"),"student_score":score(s,row),"teacher_score":score(t,row),
                        "student_latency_s":round(st,4),"teacher_latency_s":round(tt,4),
                        "student_output_sha256":hashlib.sha256(s.encode()).hexdigest(),"teacher_output_sha256":hashlib.sha256(t.encode()).hexdigest()})
    if not results: raise ValueError("no scorable holdout examples were found")
    ss=sum(x["student_score"] for x in results)/len(results); ts=sum(x["teacher_score"] for x in results)/len(results)
    return {"schema":"dreamco.teacher_student_benchmark.v1","examples":len(results),"student":student,"teacher":teacher,
            "student_mean_score":ss,"teacher_mean_score":ts,"delta_student_minus_teacher":ss-ts,
            "student_mean_latency_s":sum(x["student_latency_s"] for x in results)/len(results),
            "teacher_mean_latency_s":sum(x["teacher_latency_s"] for x in results)/len(results),
            "per_example":results,"holdout_used_for_training":False,
            "promotion_recommendation":"REVIEW_REQUIRED" if ss>=ts else "DO_NOT_PROMOTE",
            "limitations":["Simple deterministic rubric only; domain-owner grading and safety suites remain required.",
                           "A single score does not establish general capability or commercial readiness."]}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--manifest",type=Path,required=True); p.add_argument("--signature",type=Path,required=True); p.add_argument("--public-key",type=Path,required=True); p.add_argument("--student-url",required=True); p.add_argument("--student-model",required=True); p.add_argument("--teacher-url",required=True); p.add_argument("--teacher-model",required=True); p.add_argument("--api-key-env",default="DREAMCO_BENCHMARK_API_KEY"); p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    import os
    key=os.environ.get(a.api_key_env)
    if not key: raise PermissionError("benchmark API key environment variable is not set")
    rows=load_authorized_holdout(a.manifest,a.signature,a.public_key)
    report=run_comparison(rows,{"url":a.student_url,"model":a.student_model},{"url":a.teacher_url,"model":a.teacher_model},key)
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"examples":report["examples"],"student_score":report["student_mean_score"],"teacher_score":report["teacher_mean_score"],"delta":report["delta_student_minus_teacher"]}))
if __name__=="__main__": main()
