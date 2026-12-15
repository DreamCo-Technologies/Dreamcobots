#!/usr/bin/env python3
"""Fail-closed clean-room curriculum rights prefilter; not a legal opinion."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DOMAINS = {"freecodecamp_engineering","huggingface_ml_benchmarks","onet_occupations_tasks","official_vendor_security_docs","open_academic_textbooks","gov_grants_procurement","dreamco_ci_debugging_sims"}
ALLOWED_LICENSES = {"PUBLIC_DOMAIN","CC0-1.0","CC-BY-4.0","MIT","BSD-2-Clause","BSD-3-Clause","Apache-2.0","DREAMCO_PROPRIETARY"}
AUTHORSHIP = {"FIRST_PARTY","PUBLIC_DOMAIN_FACTS","CLEAN_ROOM_SYNTHESIS"}
TOKEN_RE = re.compile(r"[a-z0-9_]+", re.I)

def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def ngrams(value: str, n: int = 5) -> set[tuple[str, ...]]:
    tokens = TOKEN_RE.findall(value.lower())
    return {tuple(tokens[i:i+n]) for i in range(max(0, len(tokens)-n+1))}

def overlap_ratio(source: str, candidate: str, n: int = 5) -> float:
    a, b = ngrams(source, n), ngrams(candidate, n)
    return len(a & b) / len(b) if b else 0.0

@dataclass(frozen=True)
class Decision:
    record_id: str
    decision: str
    reason: str
    content_sha256: str | None = None

def validate_record(record: dict[str, Any], max_overlap: float = 0.05):
    rid = str(record.get("record_id", "")).strip()
    def reject(reason):
        return None, Decision(rid or "UNKNOWN", "BLOCKED", reason)
    required = ("domain","source_reference","source_license","authorship_mode","prompt","completion","verification_test","rights_evidence_ref")
    missing = [k for k in required if not str(record.get(k, "")).strip()]
    if missing: return reject("MISSING_FIELDS:" + ",".join(missing))
    if record["domain"] not in DOMAINS: return reject("UNKNOWN_DOMAIN")
    license_id, mode = str(record["source_license"]).strip(), str(record["authorship_mode"]).strip()
    if license_id not in ALLOWED_LICENSES: return reject("LICENSE_NOT_ALLOWLISTED")
    if mode not in AUTHORSHIP: return reject("UNKNOWN_AUTHORSHIP_MODE")
    if license_id == "DREAMCO_PROPRIETARY" and mode != "FIRST_PARTY": return reject("PROPRIETARY_SOURCE_REQUIRES_FIRST_PARTY_AUTHORSHIP")
    if mode == "FIRST_PARTY" and license_id != "DREAMCO_PROPRIETARY": return reject("FIRST_PARTY_MUST_USE_DREAMCO_PROPRIETARY")
    if license_id == "CC-BY-4.0" and not str(record.get("attribution", "")).strip(): return reject("CC_BY_ATTRIBUTION_REQUIRED")
    if record.get("training_permission") is not True: return reject("TRAINING_PERMISSION_NOT_EXPLICIT")
    if record.get("commercial_use_allowed") is not True: return reject("COMMERCIAL_PERMISSION_NOT_EXPLICIT")
    if record.get("privacy_review") is not True or record.get("pii_review") is not True: return reject("PRIVACY_OR_PII_REVIEW_MISSING")
    prompt, completion, test = (str(record[k]).strip() for k in ("prompt","completion","verification_test"))
    if min(len(prompt), len(completion), len(test)) < 4: return reject("CONTENT_TOO_SHORT_OR_UNVERIFIABLE")
    source_facts = str(record.get("source_facts_for_overlap_check", ""))
    if mode == "CLEAN_ROOM_SYNTHESIS":
        if not source_facts.strip(): return reject("CLEAN_ROOM_FACTS_REQUIRED")
        score = overlap_ratio(source_facts, prompt + "\n" + completion)
        if score > max_overlap: return reject(f"OVERLAP_THRESHOLD_EXCEEDED:{score:.4f}")
    else: score = 0.0
    item = {
        "record_id": rid, "domain": record["domain"], "subtopic": str(record.get("subtopic","")),
        "prompt": prompt, "completion": completion, "verification_test": test,
        "source_reference": str(record["source_reference"]), "source_license": license_id,
        "authorship_mode": mode, "attribution": str(record.get("attribution","")),
        "rights_evidence_ref": str(record["rights_evidence_ref"]), "training_permission": True,
        "commercial_use_allowed": True, "overlap_5gram_ratio": round(score,6),
        "provenance_status": "ENGINEERING_CHECKS_PASSED_PENDING_HUMAN_RIGHTS_REVIEW",
        "claimed_exclusive_ownership": False,
    }
    digest = sha256_text(json.dumps(item, sort_keys=True, ensure_ascii=False))
    item["content_sha256"] = digest
    return item, Decision(rid, "CANDIDATE", "ENGINEERING_CHECKS_PASSED", digest)

def run(input_path: Path, output_path: Path, manifest_path: Path, require_all_domains: bool, max_overlap: float = 0.05) -> int:
    accepted, decisions = [], []
    for line_no, line in enumerate(input_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try:
            record = json.loads(line)
            if not isinstance(record, dict): raise ValueError("record must be an object")
            item, decision = validate_record(record, max_overlap)
        except Exception as exc:
            item, decision = None, Decision(f"LINE_{line_no}", "BLOCKED", f"INVALID_RECORD:{type(exc).__name__}")
        decisions.append(asdict(decision))
        if item: accepted.append(item)
    represented = sorted({x["domain"] for x in accepted})
    missing = sorted(DOMAINS - set(represented))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in accepted),encoding="utf-8")
    blocked = sum(d["decision"] == "BLOCKED" for d in decisions)
    manifest = {
        "schema_version":1,"generated_at_unix":int(time.time()),
        "owner_of_originally_authored_content":"DreamCo Technologies, subject to documented authorship and applicable law",
        "commercial_release_status":"BLOCKED_PENDING_COUNSEL_AND_HUMAN_RIGHTS_REVIEW",
        "training_unlock":False,"exclusive_ownership_guaranteed":False,
        "accepted_candidate_count":len(accepted),"blocked_count":blocked,
        "represented_domains":represented,"missing_domains":missing,
        "all_domains_required":require_all_domains,"all_domains_present":not missing,
        "decisions":decisions,"training_corpus":str(output_path),
        "notice":"N-gram similarity is a heuristic, not proof of authorship, non-infringement, license compliance, or ownership. Human legal review is mandatory."
    }
    manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return 1 if not accepted or blocked or (require_all_domains and missing) else 0

def self_test() -> int:
    base = {"record_id":"selftest-1","domain":"dreamco_ci_debugging_sims","source_reference":"dreamco://fixture","source_license":"DREAMCO_PROPRIETARY","authorship_mode":"FIRST_PARTY","prompt":"Explain the isolated test contract.","completion":"Run the test in a network-disabled sandbox and inspect its receipt.","verification_test":"assert sandbox.network_disabled","rights_evidence_ref":"fixture:author-assignment","training_permission":True,"commercial_use_allowed":True,"privacy_review":True,"pii_review":True}
    item, decision = validate_record(base)
    if not item or decision.decision != "CANDIDATE" or item["claimed_exclusive_ownership"]: return 1
    if validate_record(dict(base,source_license="CC-BY-NC-4.0"))[1].decision != "BLOCKED": return 1
    if validate_record(dict(base,training_permission=False))[1].decision != "BLOCKED": return 1
    return 0

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--input",type=Path); p.add_argument("--output",type=Path); p.add_argument("--manifest",type=Path)
    p.add_argument("--require-all-domains",action="store_true"); p.add_argument("--max-overlap",type=float,default=0.05); p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test: return self_test()
    if not all((a.input,a.output,a.manifest)): p.error("--input, --output and --manifest are required unless --self-test is used")
    if not 0 <= a.max_overlap <= 1: p.error("--max-overlap must be between 0 and 1")
    return run(a.input,a.output,a.manifest,a.require_all_domains,a.max_overlap)
if __name__ == "__main__": sys.exit(main())
