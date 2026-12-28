"""Compare licensed open-weight candidates on the same isolated holdout."""
from __future__ import annotations
import hashlib,json,math,os,re,time
from pathlib import Path
from typing import Any
from buddy.datasets.hub import DatasetHub
from .transformers_runner import _load_rows,_split_hash,TrainingExecutionError

class BenchmarkExecutionError(RuntimeError): pass

def validate_benchmark_job(job:dict,approval_id:str)->tuple[Path,list[dict]]:
 if job.get("schema")!="dreamco.cross_model_benchmark_job.v1" or job.get("execution_status")!="NOT_EXECUTED":
  raise BenchmarkExecutionError("Invalid or already executed benchmark manifest")
 if not approval_id or approval_id!=job.get("compute_approval_id"):
  raise BenchmarkExecutionError("Compute approval ID mismatch")
 hub=Path(job["dataset_hub_path"]).resolve()
 dataset_card=DatasetHub(hub).get(job["dataset_id"],int(job["dataset_version"]))
 if not dataset_card or dataset_card.get("rights_status")!="VERIFIED" or not dataset_card.get("training_approved") or dataset_card.get("holdout"):
  raise BenchmarkExecutionError("Dataset card no longer authorizes this benchmark")
 card_hash=hashlib.sha256(json.dumps(dataset_card,sort_keys=True).encode()).hexdigest()
 if card_hash!=job.get("dataset_card_sha256") or dataset_card.get("content_sha256")!=job.get("dataset_sha256") or dataset_card.get("split_manifest")!=job.get("split_manifest"):
  raise BenchmarkExecutionError("Dataset card, split manifest, or object provenance changed")
 allowed={int(dataset_card.get("primary_masterbot_id"))}|{int(x) for x in dataset_card.get("collaborating_masterbot_ids",[])}
 masterbot_id=int(job["masterbot_id"])
 if masterbot_id not in allowed:
  raise BenchmarkExecutionError("Benchmark dataset is not assigned to this MasterBot")
 evaluation=job.get("independent_evaluation") or {}
 if evaluation.get("status")!="REGISTERED_SEPARATE_HOLDOUT_PENDING_SIGNED_EVALUATION_AUTHORIZATION" or evaluation.get("evaluator_only") is not True or evaluation.get("training_worker_receives_holdout_path") is not False:
  raise BenchmarkExecutionError("Benchmark requires a separately registered evaluator-only holdout")
 holdout_card=DatasetHub(hub).get(str(evaluation.get("dataset_id","")),int(evaluation.get("dataset_version",0)))
 if not holdout_card:
  raise BenchmarkExecutionError("Separate benchmark holdout card is missing")
 holdout_splits=holdout_card.get("split_manifest") or {}
 holdout_card_hash=hashlib.sha256(json.dumps(holdout_card,sort_keys=True).encode()).hexdigest()
 if (holdout_card_hash!=evaluation.get("dataset_card_sha256")
     or holdout_card.get("data_plane")!="evaluation_only_holdout"
     or holdout_card.get("holdout") is not True
     or holdout_card.get("training_approved") is not False
     or holdout_card.get("evaluation_approved") is not True
     or holdout_card.get("rights_status")!="VERIFIED"
     or holdout_card.get("privacy_review")!="PASSED"
     or not holdout_card.get("rights_evidence")
     or int(holdout_card.get("primary_masterbot_id",-1))!=masterbot_id
     or holdout_card.get("content_sha256")!=evaluation.get("content_sha256")
     or holdout_splits.get("test_sha256")!=evaluation.get("test_sha256")
     or evaluation.get("test_sha256")!=(job.get("split_manifest") or {}).get("test_sha256")
     or holdout_card.get("object_path")==dataset_card.get("object_path")):
  raise BenchmarkExecutionError("Benchmark holdout rights, owner, or split binding changed")
 obj=(hub/job["dataset_object_path"]).resolve()
 if obj.is_symlink() or hub not in obj.parents or not obj.is_file() or dataset_card.get("object_path")!=job["dataset_object_path"]:
  raise BenchmarkExecutionError("Benchmark training object missing or path mismatch")
 if hashlib.sha256(obj.read_bytes()).hexdigest()!=job.get("dataset_sha256"):
  raise BenchmarkExecutionError("Benchmark training data hash mismatch")
 training_rows=_load_rows(obj)
 for split in ("train","validation"):
  if _split_hash(training_rows,split)!=(job.get("split_manifest") or {}).get(f"{split}_sha256"):
   raise BenchmarkExecutionError(f"{split} training split hash mismatch")
  if not any(row["split"]==split and row["masterbot_id"]==masterbot_id for row in training_rows):
   raise BenchmarkExecutionError(f"No {split} examples for this MasterBot")
 holdout_path=(hub/holdout_card["object_path"]).resolve()
 if holdout_path.is_symlink() or hub not in holdout_path.parents or not holdout_path.is_file():
  raise BenchmarkExecutionError("Benchmark evaluator-only holdout object is missing or outside the dataset hub")
 if hashlib.sha256(holdout_path.read_bytes()).hexdigest()!=evaluation.get("content_sha256"):
  raise BenchmarkExecutionError("Benchmark holdout content hash mismatch")
 holdout_rows=[]
 for number,line in enumerate(holdout_path.read_text(encoding="utf-8").splitlines(),1):
  if not line.strip(): continue
  try: row=json.loads(line)
  except json.JSONDecodeError as exc: raise BenchmarkExecutionError(f"Invalid holdout JSONL line {number}") from exc
  if (not isinstance(row,dict) or row.get("split")!="test" or int(row.get("masterbot_id",-1))!=masterbot_id
      or not str(row.get("task_id","")).strip() or not str(row.get("prompt","")).strip()
      or not str(row.get("expected","")).strip() or row.get("metric") not in {"exact_match","token_f1"}):
   raise BenchmarkExecutionError("Holdout rows must be evaluator-only test tasks owned by this MasterBot")
  holdout_rows.append(row)
 if not holdout_rows or _split_hash(holdout_rows,"test")!=evaluation.get("test_sha256"):
  raise BenchmarkExecutionError("Separate benchmark holdout is empty or its split hash changed")
 candidates=job.get("candidates",[])
 if len(candidates)<2 or sum(1 for x in candidates if x.get("role")=="baseline")!=1:
  raise BenchmarkExecutionError("Benchmark must have exactly one baseline and one alternative")
 for x in candidates:
  if x.get("license_status")!="VERIFIED" or not x.get("license_evidence") or not x.get("license") or not str(x.get("license_url","")).startswith("https://") or not re.fullmatch(r"[0-9a-f]{40}",str(x.get("revision",""))):
   raise BenchmarkExecutionError("Candidate license evidence or immutable revision is invalid")
 return obj,holdout_rows

def execute_benchmark(job_path:str|Path,approval_id:str,output_root:str|Path,allow_model_download:bool=False)->dict[str,Any]:
 job=json.loads(Path(job_path).read_text(encoding="utf-8"))
 _,rows=validate_benchmark_job(job,approval_id)
 if allow_model_download and os.environ.get("DREAMCO_ALLOW_MODEL_DOWNLOAD")!="1":
  raise BenchmarkExecutionError("Set DREAMCO_ALLOW_MODEL_DOWNLOAD=1 to authorize model downloads")
 try:
  import torch
  from transformers import AutoModelForCausalLM,AutoTokenizer
 except ImportError as exc: raise BenchmarkExecutionError("torch and transformers are required for model benchmarks") from exc
 results=[]
 for candidate in job["candidates"]:
  load_start=time.perf_counter()
  try:
   tokenizer=AutoTokenizer.from_pretrained(candidate["model_id"],revision=candidate["revision"],local_files_only=not allow_model_download)
   model=AutoModelForCausalLM.from_pretrained(candidate["model_id"],revision=candidate["revision"],local_files_only=not allow_model_download)
   load_seconds=time.perf_counter()-load_start
   model.eval()
   if tokenizer.pad_token is None: tokenizer.pad_token=tokenizer.eos_token
   total_nll=0.0;total_bytes=0;total_tokens=0
   device="cuda" if torch.cuda.is_available() else "cpu";model.to(device)
   if device=="cuda": torch.cuda.reset_peak_memory_stats()
   eval_start=time.perf_counter()
   with torch.no_grad():
    for row in rows:
     text=row.get("text") or f"Prompt: {row.get('prompt',row.get('instruction',''))} Expected: {row.get('expected',row.get('output',''))}"
     encoded=tokenizer(text,return_tensors="pt",truncation=True,max_length=512)
     input_ids=encoded["input_ids"].to(device)
     if input_ids.shape[1]<2: continue
     outputs=model(input_ids=input_ids,labels=input_ids)
     count=input_ids.shape[1]-1
     total_nll+=float(outputs.loss.detach().cpu())*count
     total_tokens+=count;total_bytes+=len(text.encode("utf-8"))
   elapsed=time.perf_counter()-eval_start
   result={"model_id":candidate["model_id"],"revision":candidate["revision"],"role":candidate["role"],
    "bits_per_utf8_byte":total_nll/math.log(2)/max(1,total_bytes),"tokens":total_tokens,
    "bytes":total_bytes,"load_seconds":load_seconds,"evaluation_seconds":elapsed,"tokens_per_second":total_tokens/max(elapsed,1e-9),
    "device":device,"peak_cuda_memory_bytes":torch.cuda.max_memory_allocated() if device=="cuda" else None,
    "status":"SCORED"}
  except Exception as exc:
   result={"model_id":candidate["model_id"],"revision":candidate["revision"],"role":candidate["role"],
    "status":"FAILED","error_type":type(exc).__name__}
  results.append(result)
 scored=sorted((x for x in results if x["status"]=="SCORED"),key=lambda x:x["bits_per_utf8_byte"])
 baseline=next(x for x in results if x["role"]=="baseline")
 report={"schema":"dreamco.cross_model_benchmark_result.v1","job_id":job["job_id"],
  "dataset_id":job["dataset_id"],"masterbot_id":job["masterbot_id"],"metric":"bits_per_utf8_byte",
  "results":results,"ranking":[x["model_id"] for x in scored],
  "baseline_model":baseline["model_id"],"baseline_score":baseline.get("bits_per_utf8_byte"),
  "test_split_used_for_training":False,"production_promotion":False,
  "interpretation":"Lower bits-per-UTF8-byte is better on this language-modeling holdout; this metric is not a complete domain task benchmark."}
 root=Path(output_root);root.mkdir(parents=True,exist_ok=True)
 path=root/f"{job['job_id']}-results.json";path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
 report["result_path"]=str(path);return report
