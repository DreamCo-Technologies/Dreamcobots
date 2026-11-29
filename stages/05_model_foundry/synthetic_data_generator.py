"""Generate candidate synthetic rows from signed, rights-cleared source prompts.

A separate Ed25519 teacher-output-rights attestation is mandatory. Generated
rows remain candidates until reviewed, filtered, and placed in a newly signed
dataset manifest by the policy owner.
"""
from __future__ import annotations
import argparse,base64,hashlib,importlib,json,re,uuid
from datetime import datetime,timezone
from pathlib import Path
from guardrails import canonical_json,iter_authorized_records,verify_signed_manifest

EMAIL=re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I)
PHONE=re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
SECRET=re.compile(r"""(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['"]?[A-Za-z0-9_./+\-=]{12,}""")

def verify_teacher_rights(path:Path,signature_path:Path,public_key_path:Path)->dict:
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc: raise RuntimeError("cryptography is required to verify teacher-output rights") from exc
    payload=json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema")!="dreamco.teacher_output_rights.v1": raise ValueError("unsupported teacher rights schema")
    key=load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key,Ed25519PublicKey): raise ValueError("teacher rights key must be Ed25519")
    signature=base64.b64decode(signature_path.read_text(encoding="ascii").strip(),validate=True)
    key.verify(signature,canonical_json(payload))
    if "commercial_training" not in payload.get("permitted_uses",[]): raise PermissionError("teacher-output attestation does not permit commercial training")
    if not payload.get("policy_decision_id") or not payload.get("approved_by"): raise PermissionError("teacher-output attestation lacks policy approval evidence")
    expiry=payload.get("expires_at")
    if expiry and datetime.fromisoformat(expiry.replace("Z","+00:00"))<=datetime.now(timezone.utc): raise PermissionError("teacher-output rights attestation has expired")
    revision=payload.get("revision")
    if not isinstance(revision,str) or len(revision)!=40 or any(c not in "0123456789abcdef" for c in revision): raise ValueError("teacher model revision must be a pinned 40-character commit SHA")
    return payload

def load_callable(spec:str):
    if ":" not in spec: raise ValueError("quality evaluator must be module:function")
    mod,name=spec.split(":",1); fn=getattr(importlib.import_module(mod),name)
    if not callable(fn): raise TypeError("quality evaluator is not callable")
    return fn

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-manifest",type=Path,required=True); p.add_argument("--source-signature",type=Path,required=True); p.add_argument("--public-key",type=Path,required=True)
    p.add_argument("--teacher-rights",type=Path,required=True); p.add_argument("--teacher-rights-signature",type=Path,required=True)
    p.add_argument("--quality-evaluator",required=True,help="Reviewed module:function returning a quality score in [0,1]")
    p.add_argument("--division-id",type=int,required=True); p.add_argument("--output",type=Path,required=True); p.add_argument("--max-new-tokens",type=int,default=256); p.add_argument("--max-records",type=int,default=100); a=p.parse_args()
    if not 1<=a.division_id<=65 or a.max_new_tokens<1 or a.max_records<1: raise ValueError("invalid division, generation length, or max-records budget")
    rights=verify_teacher_rights(a.teacher_rights,a.teacher_rights_signature,a.public_key)
    manifest=verify_signed_manifest(a.source_manifest,a.source_signature,a.public_key,verify_dataset_hashes=True)
    rows=list(iter_authorized_records(manifest,categories={"study_guides","verified_trajectories"},splits={"train"}))
    if not rows: raise ValueError("no authorized training prompts in signed source manifest")
    try:
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer
    except ImportError as exc: raise RuntimeError("synthetic generation requires the optional Foundry training dependencies") from exc
    model_id=rights.get("model_id")
    if not isinstance(model_id,str) or not model_id.strip(): raise ValueError("teacher rights attestation must name a model_id")
    tokenizer=AutoTokenizer.from_pretrained(model_id,revision=rights["revision"],trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=rights["revision"],trust_remote_code=False,use_safetensors=True,torch_dtype="auto")
    if tokenizer.pad_token_id is None: tokenizer.pad_token=tokenizer.eos_token
    model.eval()
    evaluator=load_callable(a.quality_evaluator); run_id=str(uuid.uuid4())
    a.output.parent.mkdir(parents=True,exist_ok=True); count=0
    with a.output.open("w",encoding="utf-8") as out:
        for source in rows:
            if count >= a.max_records: break
            prompt=str(source.get("prompt") or source.get("title") or "").strip()
            if not prompt or EMAIL.search(prompt) or PHONE.search(prompt) or SECRET.search(prompt): continue
            batch=tokenizer(prompt,return_tensors="pt",truncation=True,max_length=2048).to(model.device)
            with torch.no_grad():
                generated=model.generate(**batch,max_new_tokens=a.max_new_tokens,do_sample=True,temperature=.7,top_p=.9,pad_token_id=tokenizer.pad_token_id,eos_token_id=tokenizer.eos_token_id)
            response=tokenizer.decode(generated[0][batch["input_ids"].shape[1]:],skip_special_tokens=True).strip()
            if not response: continue
            quality=float(evaluator(prompt,response))
            privacy_ok=not (EMAIL.search(response) or PHONE.search(response) or SECRET.search(response))
            record={"id":str(uuid.uuid4()),"task_id":str(source.get("task_id") or source.get("id") or uuid.uuid4()),"division_id":a.division_id,"category":"synthetic_exercise","prompt":prompt,"response":response,"quality_score":quality if privacy_ok else 0.0,"training_permission":True,"rights_status":"APPROVED","teacher_output_rights":True,"privacy_review":"PENDING_HUMAN_REVIEW","source_record_id":str(source.get("task_id") or source.get("id") or ""),"teacher_model_id":model_id,"teacher_model_revision":rights["revision"],"teacher_rights_decision_id":rights["policy_decision_id"],"automated_privacy_scan":"PASSED" if privacy_ok else "FAILED","generation_run_id":run_id,"prompt_template_sha256":hashlib.sha256(b"DreamCo synthetic exercise v1").hexdigest()}
            out.write(json.dumps(record,ensure_ascii=False,sort_keys=True)+"\n"); count+=1
    print(json.dumps({"generation_run_id":run_id,"candidate_records":count,"teacher_rights_decision_id":rights["policy_decision_id"],"output_sha256":hashlib.sha256(a.output.read_bytes()).hexdigest(),"dataset_signed":False,"training_started":False},sort_keys=True))
if __name__=="__main__": main()
