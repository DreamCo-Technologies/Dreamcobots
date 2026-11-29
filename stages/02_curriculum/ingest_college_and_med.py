#!/usr/bin/env python3
"""Create reviewable resource metadata for science, medicine, college, and O*NET.
Fetches bounded public metadata only; does not scrape course content, infer licenses,
authorize commercial use, or create training data. All items require Stage 01 review."""
from __future__ import annotations
import argparse,csv,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote
from urllib.request import Request,urlopen
USER_AGENT="DreamCoCurriculumMetadataBot/1.0 (rights-review-required)"
MAX_RESPONSE_BYTES=2_000_000
def fetch_json(url:str,timeout:int=20)->dict[str,Any]:
    req=Request(url,headers={"User-Agent":USER_AGENT,"Accept":"application/json"})
    with urlopen(req,timeout=timeout) as response: payload=response.read(MAX_RESPONSE_BYTES+1)
    if len(payload)>MAX_RESPONSE_BYTES: raise ValueError("response exceeds configured size limit")
    value=json.loads(payload.decode("utf-8"))
    if not isinstance(value,dict): raise ValueError("expected JSON object")
    return value
def record(source_id:str,source_url:str,resource_type:str,title:str,external_id:str|None,metadata:dict[str,Any])->dict[str,Any]:
    payload={"source_id":source_id,"source_url":source_url,"resource_type":resource_type,"title":title,"external_id":external_id,"metadata":metadata}
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"schema":"dreamco.resource_candidate.v1",**payload,"retrieved_at":datetime.now(timezone.utc).isoformat(),"metadata_sha256":digest,
      "rights_review":{"status":"pending_item_level_review","license":"UNKNOWN_UNVERIFIED","evidence_url":None,"evidence_snapshot_sha256":None,"commercial_training_authorized":False,"redistribution_authorized":False},
      "ingestion_scope":"metadata_only_no_full_text_or_training_payload"}
def openfda_drug_labels(query:str,limit:int)->list[dict[str,Any]]:
    url="https://api.fda.gov/drug/label.json?search="+quote(query,safe=":")+f"&limit={min(max(limit,1),100)}"
    data=fetch_json(url); rows=[]
    for item in data.get("results",[]):
        of=item.get("openfda") or {}; ids=of.get("spl_id") or []
        title=(of.get("brand_name") or of.get("generic_name") or ["FDA drug label record"])[0]
        rows.append(record("openfda-drug-labels",url,"drug_label_metadata",title,ids[0] if ids else None,
          {"effective_time":item.get("effective_time"),"manufacturer":(of.get("manufacturer_name") or [None])[0],
           "label_sections_available":sorted(k for k,v in item.items() if isinstance(v,list) and v),
           "clinical_use":"reference metadata only; consult current official labeling and qualified clinicians"}))
    return rows
def pubchem_compounds(query:str,limit:int)->list[dict[str,Any]]:
    url="https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"+quote(query,safe="")+"/property/Title,MolecularFormula,CanonicalSMILES,IUPACName/JSON"
    data=fetch_json(url); rows=[]
    for item in (data.get("PropertyTable") or {}).get("Properties",[])[:min(max(limit,1),100)]:
        cid=item.get("CID")
        rows.append(record("pubchem-pug-rest",url,"chemical_compound_metadata",item.get("Title") or f"PubChem CID {cid}",str(cid) if cid else None,
          {k:item.get(k) for k in ("MolecularFormula","IUPACName","CanonicalSMILES") if item.get(k)}))
    return rows
def onet_csv(path:Path)->list[dict[str,Any]]:
    rows=[]
    with path.open("r",encoding="utf-8-sig",newline="") as handle:
        for row in csv.DictReader(handle):
            code=row.get("O*NET-SOC Code") or row.get("O*NET SOC Code") or row.get("onetsoc_code")
            task_id=row.get("Task ID") or row.get("task_id"); title=row.get("Task") or row.get("Task Statement") or row.get("task")
            if code and task_id and title:
                rows.append(record("onet-database","https://www.onetcenter.org/database.html","occupation_task_metadata",title,str(task_id),
                  {"occupation_code":code,"occupation_title":row.get("Title") or row.get("Occupation Title"),"task_type":row.get("Task Type"),"source_file":path.name}))
    return rows
def catalog_records(path:Path)->list[dict[str,Any]]:
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,list): raise ValueError("catalog JSON must be an array")
    rows=[]
    for item in data:
        if not isinstance(item,dict): raise ValueError("catalog items must be objects")
        sid=str(item.get("source_id") or "").strip(); url=str(item.get("source_url") or "").strip(); title=str(item.get("title") or "").strip()
        if not sid or not url.startswith("https://") or not title: raise ValueError("each item needs source_id, HTTPS source_url, and title")
        rows.append(record(sid,url,str(item.get("resource_type") or "course_metadata"),title,str(item.get("external_id")) if item.get("external_id") else None,
          {"academic_level":item.get("academic_level"),"subjects":item.get("subjects",[]),"provider":item.get("provider"),"license_claim":item.get("license_claim"),"license_claim_is_unverified":True}))
    return rows
def main()->int:
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output",type=Path,required=True)
    p.add_argument("--openfda-query",action="append",default=[]); p.add_argument("--pubchem-query",action="append",default=[])
    p.add_argument("--onet-csv",type=Path); p.add_argument("--course-catalog-json",type=Path)
    a=p.parse_args(); rows=[]
    for q in a.openfda_query: rows.extend(openfda_drug_labels(q,25))
    for q in a.pubchem_query: rows.extend(pubchem_compounds(q,25))
    if a.onet_csv: rows.extend(onet_csv(a.onet_csv))
    if a.course_catalog_json: rows.extend(catalog_records(a.course_catalog_json))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    if a.output.exists(): raise FileExistsError(f"refusing to overwrite {a.output}")
    a.output.write_text("".join(json.dumps(x,sort_keys=True,ensure_ascii=False)+"\n" for x in rows),encoding="utf-8")
    print(json.dumps({"records_written":len(rows),"output":str(a.output),"rights_review_required":True,"commercial_training_authorized":False,"full_text_downloaded":False,"training_started":False},indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
