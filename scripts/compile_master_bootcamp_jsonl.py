#!/usr/bin/env python3
"""Deterministic provenance-first Buddy bootcamp dataset compiler.

Only sources explicitly approved in data/training/source_registry.json enter
training JSONL. All other records are quarantined for human review.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import re
from difflib import SequenceMatcher
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT=ROOT/"data/training/buddy_master_curriculum.jsonl"
DEFAULT_RECEIPT=ROOT/"artifacts/bootcamp_compile_receipt.json"
DEFAULT_REVIEW=ROOT/"artifacts/bootcamp_review_queue.jsonl"
DEFAULT_REGISTRY=ROOT/"data/training/source_registry.json"
SCHEMA="buddy-sft-v1"
SYSTEM=("You are Buddy, an assistant for DreamCo Technologies. Be accurate, state uncertainty, "
        "distinguish educational information from professional advice, respect consent and licensing, "
        "and never claim verification, training, or legal conclusions without evidence.")
APPROVED={"APPROVED_PROPRIETARY","APPROVED_PUBLIC_DOMAIN","APPROVED_LICENSED"}

def canonical(value: Any)->str:
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),default=str)

def sha(value: bytes|str)->str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value,str) else value).hexdigest()

def norm(value: str)->str:
    return re.sub(r"\s+"," ",value).strip()

def load_registry(path: Path)->dict[str,dict[str,Any]]:
    data=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"sources":{}}
    sources=data.get("sources",{}) if isinstance(data,dict) else {}
    if not isinstance(sources,dict): raise ValueError("registry sources must be an object")
    return sources

def rights_for(source_id: str, registry: dict[str,dict[str,Any]])->tuple[str,dict[str,Any]]:
    item=registry.get(source_id,{})
    if not isinstance(item,dict): return "UNVERIFIED",{}
    status=str(item.get("rights_status","UNVERIFIED")).upper()
    complete=bool(item.get("evidence_ref") and item.get("reviewed_by") and item.get("reviewed_at"))
    training_permission=item.get("training_permission") is True
    return (status,item) if status in APPROVED and complete and training_permission else ("UNVERIFIED",item)

def make_record(domain:str,subdomain:str,prompt:str,answer:str,source_id:str,source_ref:str,
                source_hash:str,registry:dict[str,dict[str,Any]])->dict[str,Any]:
    prompt=norm(prompt); answer=answer.strip()
    if len(prompt)<8 or len(answer)<8: raise ValueError("prompt and answer must each be at least 8 characters")
    identity={"schema":SCHEMA,"prompt":prompt,"answer":norm(answer)}
    digest=sha(canonical(identity)); status,meta=rights_for(source_id,registry)
    return {"schema_version":SCHEMA,"sample_id":f"buddy-{digest[:20]}","content_sha256":digest,
      "domain":domain,"subdomain":subdomain,"domain_tags":[domain],"subdomain_tags":[subdomain],
      "source":{"source_id":source_id,"source_ref":source_ref,"source_sha256":source_hash},
      "source_lineage":[{"source_id":source_id,"source_ref":source_ref,"source_sha256":source_hash}],
      "rights":{"rights_status":status,"ownership_claim":meta.get("ownership_claim","Not established"),
        "evidence_ref":meta.get("evidence_ref"),"reviewed_by":meta.get("reviewed_by"),
        "reviewed_at":meta.get("reviewed_at"),"verified_as_of":meta.get("verified_as_of"),"review_due_at":meta.get("review_due_at"),"license":meta.get("license"),
        "training_permission":meta.get("training_permission") is True},
      "target_model_ids":[],
      "messages":[{"role":"system","content":SYSTEM},{"role":"user","content":prompt},{"role":"assistant","content":answer}]}

def file_hash(path:Path)->str:
    return sha(path.read_bytes()) if path.exists() else sha(f"missing:{path.as_posix()}")

def collect_engine_records(registry:dict[str,dict[str,Any]])->tuple[list[dict[str,Any]],list[dict[str,str]]]:
    rows=[]; manifest=[]
    specs=[
      ("capital_funding","buddy.finance.capital_funding_engine","BuddyCapitalFundingEngine"),
      ("multi_domain_advisory","buddy.advisory.multi_domain_advisory_engine","BuddyMultiDomainAdvisoryEngine"),
      ("ai_law_compliance","buddy.compliance.ai_law_compliance_engine","BuddyAILawComplianceEngine")]
    for domain,module_name,class_name in specs:
        try:
            module=importlib.import_module(module_name); engine=getattr(module,class_name)()
        except (ImportError,AttributeError,TypeError) as exc:
            manifest.append({"source_id":domain,"status":"UNAVAILABLE","detail":type(exc).__name__}); continue
        path=Path(module.__file__).resolve()
        try: source_ref=path.relative_to(ROOT).as_posix()
        except ValueError: source_ref=module_name
        digest=file_hash(path); source_id=f"repo:{source_ref}"
        manifest.append({"source_id":source_id,"status":"LOADED","sha256":digest})
        if domain=="capital_funding":
            items=engine.list_all_instruments()
            for item in items:
                rows.append(make_record(domain,str(item.get("category","general")),
                  f"Explain the funding instrument {item.get('name','unnamed')}, its structure, requirements, costs, and risks.",
                  canonical(item),source_id,module_name,digest,registry))
        elif domain=="multi_domain_advisory":
            for item in engine.list_all_domains():
                key=str(item.get("domain","general"))
                rows.append(make_record(domain,key,f"Explain Buddy's {key} advisory scope, boundaries, and review requirements.",
                  canonical(item),source_id,module_name,digest,registry))
        else:
            for item in engine.list_all_laws():
                key=str(item.get("law_id","law"))
                rows.append(make_record(domain,key,f"Summarize the applicability and requirements of {item.get('title',key)}.",
                  canonical(item),source_id,module_name,digest,registry))
    # Optional global intelligence module: compile only static, source-backed
    # resource catalogs. Never call live geocoding, Overpass, World Bank, or travel APIs.
    try:
        world=importlib.import_module("buddy.world.global_intelligence_hub")
        world_path=Path(world.__file__).resolve()
        try: world_ref=world_path.relative_to(ROOT).as_posix()
        except ValueError: world_ref="buddy.world.global_intelligence_hub"
        world_hash=file_hash(world_path); world_id=f"repo:{world_ref}"
        manifest.append({"source_id":world_id,"status":"LOADED","sha256":world_hash})
        for category,items in sorted(getattr(world,"US_RESOURCES",{}).items()):
            prompt=f"Which official United States public-resource directories are listed for {category.replace('_',' ')}?"
            answer=canonical({"category":category,"resources":items,
              "eligibility_determined":False,"availability_verified":False,
              "caution":"Directory entries are discovery starting points; independently verify current eligibility and availability."})
            rows.append(make_record("global_intelligence",category,prompt,answer,world_id,
              "US_RESOURCES",world_hash,registry))
        indicators=getattr(world,"WB_INDICATORS",{})
        units=getattr(world,"WB_INDICATOR_UNITS",{})
        for key,indicator in sorted(indicators.items()):
            answer=canonical({"indicator":key,"world_bank_indicator_code":indicator,
              "unit":units.get(key),"source":"World Bank Open Data",
              "interpretation_guardrail":"A code and unit identify a measure; they are not a current observation or forecast."})
            rows.append(make_record("global_intelligence","economic_indicators",
              f"What does the World Bank indicator {key} measure, and how should Buddy describe it?",answer,
              world_id,f"WB_INDICATORS.{key}",world_hash,registry))
    except ModuleNotFoundError:
        manifest.append({"source_id":"buddy.world.global_intelligence_hub","status":"UNAVAILABLE",
          "detail":"module_not_present_on_compiler_branch"})
    except (AttributeError,TypeError) as exc:
        manifest.append({"source_id":"buddy.world.global_intelligence_hub","status":"UNAVAILABLE",
          "detail":type(exc).__name__})
    return rows,manifest

def collect_repair_lessons(registry:dict[str,dict[str,Any]])->tuple[list[dict[str,Any]],int]:
    rows=[]; rejected=0
    for path in (ROOT/"data/training/self_healing_lessons.jsonl",ROOT/"data/training/user_bug_lessons.jsonl"):
        if not path.exists(): continue
        digest=file_hash(path); source_id=f"repo:{path.relative_to(ROOT).as_posix()}"
        for line_no,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
            if not line.strip(): continue
            try: item=json.loads(line)
            except json.JSONDecodeError: rejected+=1; continue
            if not isinstance(item,dict): rejected+=1; continue
            verified=(item.get("merged") is True and item.get("relevant_checks_passed") is True
              and bool(item.get("head_sha") or item.get("merge_commit_sha"))
              and bool(item.get("regression_test_ref")) and bool(item.get("verification_timestamp")))
            prompt=next((item.get(k) for k in ("prompt","user_prompt","instruction","question") if isinstance(item.get(k),str) and item[k].strip()),"")
            answer=next((item.get(k) for k in ("verified_completion","verified_patch","completion","assistant_response","response","answer") if isinstance(item.get(k),str) and item[k].strip()),"")
            if not verified or not prompt or not answer: rejected+=1; continue
            row=make_record("autonomous_self_healing","verified_repair",prompt,answer,source_id,
              f"{path.relative_to(ROOT).as_posix()}:{line_no}",digest,registry)
            row["repair_evidence"]={"merged":True,"head_sha":item.get("head_sha"),
              "merge_commit_sha":item.get("merge_commit_sha"),"regression_test_ref":item.get("regression_test_ref"),
              "verification_timestamp":item.get("verification_timestamp")}
            rows.append(row)
    return rows,rejected

def validate_record(row:dict[str,Any], today:date|None=None)->list[str]:
    errors=[]; messages=row.get("messages")
    if not isinstance(messages,list) or len(messages)!=3: return ["messages must contain exactly system, user, assistant"]
    if [m.get("role") for m in messages]!=["system","user","assistant"]: errors.append("invalid ChatML roles")
    if any(not isinstance(m.get("content"),str) or not m["content"].strip() for m in messages): errors.append("empty message")
    identity={"schema":row["schema_version"],"prompt":messages[1]["content"],"answer":norm(messages[2]["content"])}
    if row.get("content_sha256")!=sha(canonical(identity)): errors.append("content hash mismatch")
    if not row.get("source",{}).get("source_sha256"): errors.append("source hash missing")
    if row.get("rights",{}).get("rights_status") not in APPROVED: errors.append("source rights not approved")
    if row.get("rights",{}).get("training_permission") is not True: errors.append("explicit training permission missing")
    sensitive=scan_sensitive_text(messages[1]["content"]+"\n"+messages[2]["content"])
    if sensitive: errors.extend(sensitive)
    if row.get("domain")=="ai_law_compliance":
        rights=row.get("rights",{})
        try:
            verified=date.fromisoformat(str(rights.get("verified_as_of","")))
            due=date.fromisoformat(str(rights.get("review_due_at","")))
            current=today or datetime.now(timezone.utc).date()
            if verified>current: errors.append("legal source verification date is in the future")
            if due<current: errors.append("legal source review is overdue")
            if due<verified: errors.append("legal review due date precedes verification date")
        except (TypeError,ValueError):
            errors.append("legal source requires ISO verified_as_of and review_due_at dates")
    return errors


def inspect_canonical_targets()->dict[str,Any]:
    master_path=ROOT/"config/masterbot-65-registry.json"
    domain_path=ROOT/"config/domain-55-training-registry.json"
    master=json.loads(master_path.read_text(encoding="utf-8"))
    domains=json.loads(domain_path.read_text(encoding="utf-8"))
    master_rows=master.get("divisions",[])
    domain_rows=domains.get("domains",[])
    master_ids=[int(row["id"]) for row in master_rows]
    model_ids=[str(row["model_id"]) for row in domain_rows]
    if len(master_rows)!=65 or len(set(master_ids))!=65:
        raise ValueError("canonical MasterBot registry must contain 65 unique IDs")
    if len(domain_rows)!=55 or len(set(model_ids))!=55:
        raise ValueError("canonical Domain Model registry must contain 55 unique model IDs")
    if domains.get("canonical_count")!=55 or domains.get("independent_models") is not True:
        raise ValueError("Domain Model registry contract is inconsistent")
    if any(row.get("parameter_count_target")!=45038208 for row in domain_rows):
        raise ValueError("Domain Model parameter target mismatch")
    return {
      "masterbot_count":len(master_rows),"masterbot_ids":sorted(master_ids),
      "domain_model_count":len(domain_rows),"domain_model_ids":sorted(model_ids),
      "total_independent_targets":len(master_rows)+len(domain_rows),
      "domain_parameter_target":45038208,
      "domain_model_status_counts":dict(sorted(Counter(str(row.get("model_status","UNKNOWN")) for row in domain_rows).items())),
      "training_claim":False,
      "source_hashes":{"masterbot_registry_sha256":file_hash(master_path),"domain_registry_sha256":file_hash(domain_path)}
    }

def static_source_manifest()->list[dict[str,str]]:
    paths=[
      "config/masterbot-65-registry.json","config/domain-55-training-registry.json",
      "config/authorized-training-datasets/manifest.json","config/buddy-bootcamp-curriculum-v1.json",
      "buddy/bootcamp/buddy_bootcamp.yaml","buddy/bootcamp/resource_registry.yaml",
      "buddy/bootcamp/learning_source_catalog.yaml",
      "buddy/world/global_intelligence_hub.py","buddy/world/data_quality.py","buddy/api/world_hub_router.py",
      "docs/BUDDY_GLOBAL_INTELLIGENCE_HUB.md","docs/DATA_SCIENCE_PRODUCTION_CONTRACT.md",
      "tools/buddy_complaint_intake.py","docs/BUDDY_COMPLAINT_SELF_HEALING.md",
      "data/training/self_healing_lessons.jsonl","data/training/user_bug_lessons.jsonl",
      "buddy/learning/division_curriculum_builder.py",
    ]
    return [{"source_id":f"repo:{name}","status":"PRESENT" if (ROOT/name).is_file() else "MISSING",
      "sha256":file_hash(ROOT/name)} for name in paths]

def deduplicate_records(rows:list[dict[str,Any]])->tuple[dict[str,dict[str,Any]],int]:
    unique={}; duplicates=0
    for row in rows:
        key=row["content_sha256"]
        if key in unique:
            duplicates+=1
            existing=unique[key]
            existing["domain_tags"]=sorted(set(existing.get("domain_tags",[])+row.get("domain_tags",[])))
            existing["subdomain_tags"]=sorted(set(existing.get("subdomain_tags",[])+row.get("subdomain_tags",[])))
            known={canonical(x) for x in existing.get("source_lineage",[])}
            for lineage in row.get("source_lineage",[]):
                if canonical(lineage) not in known:
                    existing.setdefault("source_lineage",[]).append(lineage)
                    known.add(canonical(lineage))
            existing["source_lineage"].sort(key=lambda x:(x["source_id"],x["source_ref"]))
        else:
            unique[key]=row
    return unique,duplicates


EMAIL_RE=re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
PHONE_RE=re.compile(r"(?<!\d)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]\d{4}(?!\d)")
SECRET_PATTERNS=(
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)

def scan_sensitive_text(value:str)->list[str]:
    findings=[]
    if EMAIL_RE.search(value): findings.append("possible_email_address")
    if PHONE_RE.search(value): findings.append("possible_phone_number")
    if any(pattern.search(value) for pattern in SECRET_PATTERNS): findings.append("possible_secret_or_private_key")
    return findings

def _prompt_shingles(value:str)->set[str]:
    tokens=re.findall(r"[a-z0-9]+",value.casefold())
    if len(tokens)<3:
        compact=" ".join(tokens)
        return {compact[i:i+5] for i in range(max(1,len(compact)-4))} if compact else set()
    return {" ".join(tokens[i:i+3]) for i in range(len(tokens)-2)}

def find_near_duplicate_pairs(rows:list[dict[str,Any]],threshold:float=0.92)->list[tuple[str,str,float]]:
    """Find highly similar prompts using trigram blocking and normalized sequence ratio."""
    if len(rows)>5000:
        raise ValueError("near-duplicate scan is capped at 5000 rows; use a scalable reviewed deduplication job")
    shingles=[_prompt_shingles(row["messages"][1]["content"]) for row in rows]
    inverted:dict[str,list[int]]={}
    for index,items in enumerate(shingles):
        for item in items: inverted.setdefault(item,[]).append(index)
    candidates=set()
    for indexes in inverted.values():
        if len(indexes)>250: continue
        for offset,left in enumerate(indexes):
            for right in indexes[offset+1:]:
                candidates.add((left,right))
    pairs=[]
    for left,right in sorted(candidates):
        a,b=shingles[left],shingles[right]
        if not a or not b: continue
        left_text=norm(rows[left]["messages"][1]["content"]).casefold()
        right_text=norm(rows[right]["messages"][1]["content"]).casefold()
        score=SequenceMatcher(None,left_text,right_text,autojunk=False).ratio()
        if score>=threshold:
            pairs.append((rows[left]["sample_id"],rows[right]["sample_id"],round(score,4)))
    return pairs

def deterministic_splits(rows:list[dict[str,Any]],split_dir:Path)->dict[str,Any]:
    """Split by domain/subdomain or repair incident group to reduce leakage."""
    grouped:dict[str,list[dict[str,Any]]]=defaultdict(list)
    for row in rows:
        evidence=row.get("repair_evidence",{})
        incident=evidence.get("merge_commit_sha") or evidence.get("head_sha")
        group_id=f"repair:{incident}" if incident else (
            "curriculum:"+",".join(sorted(row.get("domain_tags",[row["domain"]])))+"|"+
            ",".join(sorted(row.get("subdomain_tags",[row["subdomain"]])))
        )
        grouped[group_id].append(row)
    total=len(rows)
    targets={"train":total*0.8,"validation":total*0.1,"test":total*0.1}
    buckets={"train":[],"validation":[],"test":[]}
    group_assignments={"train":0,"validation":0,"test":0}
    ordered=sorted(grouped.items(),key=lambda item:(-len(item[1]),sha(item[0])))
    # Keep each incident/curriculum group intact. With fewer than three
    # independent groups, a leakage-safe three-way split is impossible.
    # Fail closed instead of silently emitting empty validation/test sets.
    if len(ordered)<3:
        split_dir.mkdir(parents=True,exist_ok=True)
        hashes={}
        counts={}
        for name in ("train","validation","test"):
            payload=b""
            (split_dir/f"{name}.jsonl").write_bytes(payload)
            hashes[name]=sha(payload)
            counts[name]=0
        return {
            "status":"BLOCKED_INSUFFICIENT_INDEPENDENT_GROUPS",
            "strategy":"deterministic_grouped_greedy_80_10_10_v1",
            "counts":counts,
            "group_counts":{"total":len(grouped),"train":0,"validation":0,"test":0},
            "sha256":hashes,
            "private_holdout_included":False,
        }
    for _group_id,items in ordered:
        deficits={name:targets[name]-len(buckets[name]) for name in buckets}
        destination=max(("train","validation","test"),
            key=lambda name:(deficits[name],-("train","validation","test").index(name)))
        buckets[destination].extend(items)
        group_assignments[destination]+=1
    split_dir.mkdir(parents=True,exist_ok=True)
    hashes={}; counts={}
    for name,items in buckets.items():
        items.sort(key=lambda row:row["content_sha256"])
        payload="".join(canonical(row)+"\n" for row in items).encode("utf-8")
        (split_dir/f"{name}.jsonl").write_bytes(payload)
        hashes[name]=sha(payload); counts[name]=len(items)
    return {"status":"GROUPED_SPLIT_CREATED","strategy":"deterministic_grouped_greedy_80_10_10_v1","counts":counts,
      "group_counts":{"total":len(grouped),**group_assignments},
      "sha256":hashes,"private_holdout_included":False}

def compile_master_dataset(output_path:Path=DEFAULT_OUTPUT,receipt_path:Path=DEFAULT_RECEIPT,
    review_path:Path=DEFAULT_REVIEW,registry_path:Path=DEFAULT_REGISTRY,strict:bool=False)->dict[str,Any]:
    registry=load_registry(registry_path)
    target_catalog=inspect_canonical_targets()
    manifest=static_source_manifest()
    rows,engine_manifest=collect_engine_records(registry); manifest.extend(engine_manifest); repairs,rejected=collect_repair_lessons(registry); rows.extend(repairs)
    unique,duplicates=deduplicate_records(rows)
    eligible=[]; review=[]; invalid=0
    for row in unique.values():
        errors=validate_record(row)
        if errors: invalid+=1; row["review_reasons"]=errors; review.append(row)
        elif row["rights"]["rights_status"] in APPROVED: eligible.append(row)
        else: row["review_reasons"]=["rights approval missing or incomplete"]; review.append(row)
    order=lambda r:(r["domain"],r["subdomain"],r["content_sha256"])
    near_pairs=find_near_duplicate_pairs(eligible)
    near_ids={sample_id for left,right,_score in near_pairs for sample_id in (left,right)}
    remaining=[]
    for row in eligible:
        if row["sample_id"] in near_ids:
            row["review_reasons"]=["near_duplicate_prompt_requires_human_resolution"]
            review.append(row)
        else:
            remaining.append(row)
    eligible=remaining
    eligible.sort(key=order); review.sort(key=order)
    output_path.parent.mkdir(parents=True,exist_ok=True); review_path.parent.mkdir(parents=True,exist_ok=True); receipt_path.parent.mkdir(parents=True,exist_ok=True)
    output_bytes=("".join(canonical(r)+"\n" for r in eligible)).encode()
    review_bytes=("".join(canonical(r)+"\n" for r in review)).encode()
    output_path.write_bytes(output_bytes); review_path.write_bytes(review_bytes)
    split_manifest=deterministic_splits(eligible,ROOT/"artifacts/bootcamp_splits")
    manifest.sort(key=lambda x:x["source_id"])
    receipt={"schema_version":1,"compiler_schema":SCHEMA,"compiler_version":"1.0.0",
      "compiled_at":datetime.now(timezone.utc).isoformat(),
      "compiler_sha256":file_hash(Path(__file__)),
      "output_file":str(output_path),"output_sha256":sha(output_bytes),
      "review_file":str(review_path),
      "review_sha256":sha(review_bytes),"total_training_pairs":len(eligible),"quarantined_pairs":len(review),
      "rejected_repair_rows":rejected,"duplicate_count":duplicates,"validation_error_count":invalid,
      "domain_breakdown":dict(sorted(Counter(r["domain"] for r in eligible).items())),
      "source_manifest":manifest,"canonical_target_catalog":target_catalog,"rights_policy":"Only explicitly approved sources enter training JSONL.",
      "training_status":"DATASET_COMPILED_NOT_TRAINED","model_training_claim":False,
      "dataset_release_status":"BLOCKED_NO_APPROVED_ROWS" if not eligible else "REQUIRES_HOLDOUT_AND_DATASET_REVIEW",
      "holdout_status":"NOT_CREATED","split_directory":"artifacts/bootcamp_splits","split_manifest":split_manifest,
      "quality_checks":{"schema_validation":"PASS" if invalid==0 else "FAIL",
        "exact_content_deduplication":"APPLIED","source_sha256":"RECORDED",
        "rights_evidence":"REQUIRED","legal_freshness":"REQUIRED_FOR_AI_LAW",
        "repair_evidence":"MERGED_CHECKED_SHA_AND_REGRESSION_REQUIRED",
        "near_duplicate_scan":"NO_APPROVED_ROWS" if not eligible and not near_pairs else "PASS" if not near_pairs else "REVIEW_REQUIRED",
        "pii_secret_scan":"APPLIED_DURING_SCHEMA_VALIDATION",
        "train_validation_test_split":split_manifest["status"]},
      "known_gaps":["semantic near-duplicate detection beyond normalized sequence similarity",
        "advanced PII detection beyond email/phone patterns and common secret formats",
        "source-group and incident-group leakage controls","private per-target holdout creation",
        "target-specific curriculum assignment and coverage audit",
        "human review of source facts and legal freshness"]}
    receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    if strict and (review or rejected or invalid): raise RuntimeError("strict compilation failed: records require review or were rejected")
    return receipt

def main(argv:list[str]|None=None)->int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=DEFAULT_OUTPUT); parser.add_argument("--receipt",type=Path,default=DEFAULT_RECEIPT)
    parser.add_argument("--review",type=Path,default=DEFAULT_REVIEW); parser.add_argument("--registry",type=Path,default=DEFAULT_REGISTRY)
    parser.add_argument("--strict",action="store_true"); args=parser.parse_args(argv)
    result=compile_master_dataset(args.output,args.receipt,args.review,args.registry,args.strict)
    print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
if __name__=="__main__": raise SystemExit(main())
