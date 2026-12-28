#!/usr/bin/env python3
"""Build an evidence-only Buddy Bootcamp tokenizer and model-training progress report."""
from __future__ import annotations
import argparse, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def sha256_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def safe_file(root:Path, relative:str):
    if not isinstance(relative,str) or not relative.strip(): return None
    candidate=(root/relative).resolve()
    try: candidate.relative_to(root.resolve())
    except ValueError: return None
    return candidate if candidate.is_file() else None

def count_bpe_tokens(raw:bytes, tokenizer:dict[str,Any])->int:
    pieces=[bytes((value,)) for value in raw]
    for merge in tokenizer.get("merges",[]):
        left=bytes.fromhex(merge["left_hex"]); right=bytes.fromhex(merge["right_hex"]); merged=bytes.fromhex(merge["token_hex"])
        out=[]; i=0
        while i<len(pieces):
            if i+1<len(pieces) and pieces[i]==left and pieces[i+1]==right:
                out.append(merged); i+=2
            else: out.append(pieces[i]); i+=1
        pieces=out
    return len(pieces)

def read_tokenizers(artifacts_root:Path, repo_root:Path):
    found=[]
    if not artifacts_root.exists(): return found
    for path in sorted(artifacts_root.rglob("*.json")):
        try: data=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,UnicodeDecodeError,json.JSONDecodeError): continue
        if data.get("schema")!="dreamco.byte_bpe_tokenizer.v1": continue
        item={"artifact":str(path.relative_to(repo_root)),"valid":data.get("training_executed") is True and data.get("rights_gate_passed") is True and data.get("holdout_used_for_training") is False and data.get("model_weight_training_executed") is False,"vocab_size":data.get("vocab_size",0),"merge_count":len(data.get("merges",[])),"source_count":len(data.get("training_provenance",[])),"training_bytes":0,"training_tokens":0,"examples":0,"corpus_hashes_verified":True,"sha256":sha256_file(path),"scope":"tokenizer_only","model_weight_training":False}
        for source in data.get("training_provenance",[]):
            corpus=safe_file(repo_root,source.get("path",""))
            if corpus is None or sha256_file(corpus)!=source.get("sha256"):
                item["corpus_hashes_verified"]=False; continue
            raw=corpus.read_bytes()
            item["training_bytes"]+=len(raw); item["training_tokens"]+=count_bpe_tokens(raw,data)
            item["examples"]+=sum(1 for line in raw.splitlines() if line.strip())
        item["valid"]=item["valid"] and item["corpus_hashes_verified"]
        found.append(item)
    return found

def read_checkpoints(artifacts_root:Path, repo_root:Path, names:dict[int,str]):
    found=[]; warnings=[]
    if not artifacts_root.exists(): return found,warnings
    for meta_path in sorted(artifacts_root.rglob("*.pt.json")):
        try: meta=json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError,UnicodeDecodeError,json.JSONDecodeError):
            warnings.append("Unreadable checkpoint metadata: "+str(meta_path)); continue
        if meta.get("schema")!="dreamco.model_checkpoint.v1": continue
        checkpoint=meta_path.with_suffix("")
        division=meta.get("division_id")
        actual=sha256_file(checkpoint) if checkpoint.is_file() else None
        verified=isinstance(division,int) and 1<=division<=65 and bool(actual) and actual==meta.get("weights_sha256") and isinstance(meta.get("total_steps"),int) and meta["total_steps"]>0 and isinstance(meta.get("parameter_count"),int) and meta["parameter_count"]>0
        if not verified: warnings.append("Checkpoint failed hash or metadata validation: "+str(meta_path))
        found.append({"division_id":division,"division_name":names.get(division,"Unknown") if isinstance(division,int) else "Unknown","checkpoint":str(checkpoint.relative_to(repo_root)) if checkpoint.exists() else None,"metadata":str(meta_path.relative_to(repo_root)),"weights_sha256":actual,"weights_hash_verified":bool(actual and actual==meta.get("weights_sha256")),"verified_training_run":verified,"parameter_count":meta.get("parameter_count"),"parameter_target":meta.get("parameter_target"),"total_steps":meta.get("total_steps"),"steps_this_run":meta.get("steps"),"train_bytes":meta.get("train_bytes"),"validation_loss":meta.get("validation_loss"),"holdout_loss":meta.get("holdout_loss"),"holdout_used_for_training":meta.get("holdout_used_for_training"),"training_status":meta.get("training_status"),"training_code_revision":meta.get("training_code_revision")})
    return found,warnings

def read_history(path:Path):
    result={"events":0,"verified":0,"native_verified":0,"external_assisted":0,"promoted":0}
    if not path.is_file(): return result
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        event=json.loads(line); result["events"]+=1
        if event.get("verified") is True:
            result["verified"]+=1
            if event.get("native_success") is True and event.get("external_assistance") is not True: result["native_verified"]+=1
            if event.get("external_assistance") is True: result["external_assisted"]+=1
        if event.get("promote") is True: result["promoted"]+=1
    return result

def build_report(repo_root:Path, artifacts_root:Path, registry_path:Path, manifest_path:Path, history_path:Path):
    registry=json.loads(registry_path.read_text(encoding="utf-8")); divisions=registry.get("divisions")
    if registry.get("canonical_count")!=65 or not isinstance(divisions,list) or len(divisions)!=65: raise ValueError("canonical registry must contain exactly 65 divisions")
    names={row.get("id"):row.get("name") for row in divisions}
    if sorted(names)!=list(range(1,66)) or len(set(names.values()))!=65: raise ValueError("canonical division IDs and names must be unique and complete")
    try: manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError: manifest={"datasets":[]}
    datasets=manifest.get("datasets",[])
    if not isinstance(datasets,list): raise ValueError("authorized training manifest datasets must be a list")
    eligible=sorted({d for row in datasets if isinstance(row,dict) and row.get("rights_status")=="APPROVED" and isinstance(row.get("approved_division_ids"),list) for d in row["approved_division_ids"] if isinstance(d,int) and 1<=d<=65})
    tokenizers=read_tokenizers(artifacts_root,repo_root)
    checkpoints,warnings=read_checkpoints(artifacts_root,repo_root,names)
    valid=[x for x in checkpoints if x["verified_training_run"]]
    hashes=[x["weights_sha256"] for x in valid]
    duplicate={h for h in hashes if hashes.count(h)>1}
    trained=sorted({x["division_id"] for x in valid})
    independent=sorted({d for d in trained if all(x["weights_sha256"] not in duplicate for x in valid if x["division_id"]==d)})
    rows=[]
    for d in range(1,66):
        items=[x for x in valid if x["division_id"]==d]; latest=items[-1] if items else None
        rows.append({"division_id":d,"division_name":names[d],"status":"WEIGHTS_CHECKPOINT_VERIFIED" if latest else ("DATASET_CANDIDATE_REQUIRES_RUNTIME_PREFLIGHT" if d in eligible else "NOT_STARTED_NO_AUTHORIZED_DATASET"),"verified_checkpoints":len(items),"independent_weight_hash":bool(latest and latest["weights_sha256"] not in duplicate),"latest_checkpoint":latest,"mastery_verified":False})
    return {"schema":"dreamco.buddy_bootcamp_learning_progress.v1","generated_at":datetime.now(timezone.utc).isoformat(),"source_of_truth":"verified local artifacts and canonical repository registries","division_count":65,"divisions_with_verified_checkpoints":len(trained),"divisions_with_independent_weight_hashes":len(independent),"duplicate_weight_hash_count":len(duplicate),"verified_checkpoint_count":len(valid),"total_verified_optimizer_steps":sum(x["total_steps"] for x in valid),"total_verified_parameters_across_latest_divisions":sum(max((x["parameter_count"] for x in valid if x["division_id"]==d),default=0) for d in trained),"authorized_dataset_manifest_entries":len(datasets),"divisions_with_authorized_dataset_candidates":len(eligible),"weight_training_readiness":"CANDIDATES_REQUIRE_RUNTIME_PREFLIGHT" if eligible else "BLOCKED_NO_AUTHORIZED_WEIGHT_TRAINING_DATASETS","tokenizer":{"verified_artifacts":sum(x["valid"] for x in tokenizers),"artifacts":tokenizers,"tokenizer_training_is_model_weight_training":False},"learning_history":read_history(history_path),"mastery_claims":"NOT_ESTABLISHED_BY_TRAINING_METRICS_ALONE","warnings":warnings,"divisions":rows}

def render_markdown(report:dict[str,Any])->str:
    lines=["# Buddy Bootcamp Learning Progress","",f"Generated: {report['generated_at']}","","## Verified progress","",f"- Canonical divisions: {report['division_count']}",f"- Divisions with verified weight checkpoints: {report['divisions_with_verified_checkpoints']}/65",f"- Divisions with independent weight hashes: {report['divisions_with_independent_weight_hashes']}/65",f"- Verified checkpoints: {report['verified_checkpoint_count']}",f"- Verified optimizer steps: {report['total_verified_optimizer_steps']}",f"- Parameters across latest verified division checkpoints: {report['total_verified_parameters_across_latest_divisions']}",f"- Weight-training readiness: {report['weight_training_readiness']}",f"- Authorized dataset manifest entries: {report['authorized_dataset_manifest_entries']}","","## Tokenizer evidence","","| Artifact | Status | Vocabulary | Merges | Training tokens | Examples | SHA-256 |","|---|---:|---:|---:|---:|---:|---|"]
    for x in report["tokenizer"]["artifacts"]:
        lines.append(f"| {x['artifact']} | {'verified' if x['valid'] else 'unverified'} | {x['vocab_size']} | {x['merge_count']} | {x['training_tokens']} | {x['examples']} | {x['sha256']} |")
    if not report["tokenizer"]["artifacts"]: lines.append("| No tokenizer artifact found | not started | 0 | 0 | 0 | 0 | — |")
    h=report["learning_history"]; lines+=["","Tokenizer training is separate from neural model-weight training.","","## Learning history","",f"- Recorded events: {h['events']}",f"- Verified events: {h['verified']}",f"- Native verified successes: {h['native_verified']}",f"- Externally assisted verified events: {h['external_assisted']}",f"- Promotions: {h['promoted']}","","## Division checkpoint status","","| ID | Division | Status | Checkpoints | Independent hash |","|---:|---|---|---:|---:|"]
    for x in report["divisions"]: lines.append(f"| {x['division_id']} | {x['division_name']} | {x['status']} | {x['verified_checkpoints']} | {'yes' if x['independent_weight_hash'] else 'no'} |")
    lines+=["","## Truth and safety boundaries","","- Tokenizer vocabulary and merges do not mean neural model weights were trained.","- A checkpoint counts only when its file hash matches metadata and optimizer steps and parameter count are present.","- Duplicate checkpoint hashes across divisions are flagged and do not count as independent weights.","- Training is not mastery; mastery requires separate independent benchmark and holdout evidence.","- Missing dataset rights, compute approval, or runtime evidence remains blocked or not started.","","## Warnings",""]
    lines += ["- "+x for x in report["warnings"]] if report["warnings"] else ["- None"]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--repo-root",type=Path,default=Path.cwd()); p.add_argument("--artifacts-root",type=Path,default=Path("artifacts/imported-learning-evidence")); p.add_argument("--registry",type=Path,default=Path("config/masterbot-65-registry.json")); p.add_argument("--training-manifest",type=Path,default=Path("config/authorized-training-datasets/manifest.json")); p.add_argument("--learning-history",type=Path,default=Path("evidence/buddy-learning-history.jsonl")); p.add_argument("--output-json",type=Path,default=Path("reports/BUDDY_BOOTCAMP_LEARNING_PROGRESS.json")); p.add_argument("--output-markdown",type=Path,default=Path("reports/BUDDY_BOOTCAMP_LEARNING_PROGRESS.md")); a=p.parse_args()
    root=a.repo_root.resolve()
    def resolve(v): return v if v.is_absolute() else (root/v).resolve()
    report=build_report(root,resolve(a.artifacts_root),resolve(a.registry),resolve(a.training_manifest),resolve(a.learning_history))
    jp,mp=resolve(a.output_json),resolve(a.output_markdown); jp.parent.mkdir(parents=True,exist_ok=True); mp.parent.mkdir(parents=True,exist_ok=True)
    jp.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8"); mp.write_text(render_markdown(report),encoding="utf-8")
    print(json.dumps({"status":"progress_report_generated","divisions_with_verified_checkpoints":report["divisions_with_verified_checkpoints"],"verified_optimizer_steps":report["total_verified_optimizer_steps"],"tokenizer_artifacts":report["tokenizer"]["verified_artifacts"],"weight_training_readiness":report["weight_training_readiness"]},indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
