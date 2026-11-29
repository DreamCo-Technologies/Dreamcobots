"""Verify an independent Ed25519 attestation over a teacher/student benchmark report."""
from __future__ import annotations
import argparse,base64,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from guardrails import canonical_json

def verify_attestation(report_path:Path,attestation_path:Path,signature_path:Path,public_key_path:Path)->dict:
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc: raise RuntimeError("cryptography is required for independent benchmark verification") from exc
    report=json.loads(report_path.read_text(encoding="utf-8"))
    attestation=json.loads(attestation_path.read_text(encoding="utf-8"))
    if report.get("schema")!="dreamco.foundry.teacher_student_benchmark.v1": raise ValueError("unsupported benchmark report schema")
    if attestation.get("schema")!="dreamco.foundry.independent_benchmark_attestation.v1": raise ValueError("unsupported independent attestation schema")
    key=load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key,Ed25519PublicKey): raise ValueError("independent evaluator key must be Ed25519")
    signature=base64.b64decode(signature_path.read_text(encoding="ascii").strip(),validate=True)
    key.verify(signature,canonical_json(attestation))
    report_hash=hashlib.sha256(report_path.read_bytes()).hexdigest()
    if attestation.get("report_sha256")!=report_hash: raise PermissionError("independent attestation does not bind to this exact benchmark report")
    if attestation.get("reviewer_role")!="INDEPENDENT_EVALUATOR" or not attestation.get("reviewer_id") or not attestation.get("policy_decision_id"):
        raise PermissionError("independent reviewer identity and policy decision are required")
    if attestation.get("approved") is not True: raise PermissionError("independent evaluator did not approve the report")
    if report.get("holdout_used_for_training") is not False: raise PermissionError("benchmark report does not prove holdout isolation")
    teacher=report.get("teacher",{}); student=report.get("student",{})
    if teacher.get("examples",0)<=0 or teacher.get("examples")!=student.get("examples"):
        raise ValueError("teacher and student must be evaluated on the same non-empty holdout")
    try: allowed_regression=float(attestation["max_allowed_regression"])
    except (KeyError,TypeError,ValueError) as exc: raise ValueError("max_allowed_regression must be a number") from exc
    if not 0<=allowed_regression<=1: raise ValueError("max_allowed_regression must be between zero and one")
    delta=float(report.get("student_minus_teacher_exact_match",float("-inf")))
    if delta < -allowed_regression: raise PermissionError("student regression exceeds the independent evaluator's approved tolerance")
    expiry=attestation.get("expires_at")
    if expiry and datetime.fromisoformat(expiry.replace("Z","+00:00"))<=datetime.now(timezone.utc):
        raise PermissionError("independent benchmark attestation has expired")
    verified=dict(report)
    verified["independent_verification"]="ATTESTED"
    verified["independent_attestation"]={"reviewer_id":attestation["reviewer_id"],"policy_decision_id":attestation["policy_decision_id"],"report_sha256":report_hash}
    verified["commercial_release_eligible"]=False
    return verified

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,required=True); p.add_argument("--attestation",type=Path,required=True); p.add_argument("--signature",type=Path,required=True); p.add_argument("--public-key",type=Path,required=True); p.add_argument("--output",type=Path,required=True); a=p.parse_args()
    result=verify_attestation(a.report,a.attestation,a.signature,a.public_key)
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"independent_verification":result["independent_verification"],"commercial_release_eligible":False,"reviewer_id":result["independent_attestation"]["reviewer_id"]},sort_keys=True))
if __name__=="__main__": main()
