"""Human-resource discovery over the canonical Watchtower civic registry."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_FILE=ROOT/"config/watchtower/civic-opportunity-sources.json"
DOMAIN_LANES={
"housing":("public_benefits","community_support","housing_finance"),"food":("public_benefits","community_support"),"utilities":("public_benefits","community_support"),"healthcare":("public_benefits","community_support"),"disability":("public_benefits","community_support","workforce"),"veterans":("public_benefits","education_funding","workforce"),"education":("education_funding","workforce","public_benefits"),"employment":("workforce","public_benefits"),"childcare":("public_benefits","community_support"),"seniors":("public_benefits","community_support"),"legal_aid":("community_support","public_benefits"),"emergency":("community_support","public_benefits"),"small_business":("grants_and_funding","government_contracts","workforce","inventor_support"),"nonprofit":("grants_and_funding","community_support"),"agriculture":("grants_and_funding","loans","public_benefits"),"inventor":("inventor_support","grants_and_funding"),"credit":("credit","grants_and_funding"),"housing_finance":("housing_finance","public_benefits"),"transportation":("public_benefits","community_support","workforce"),"disaster":("public_benefits","community_support","loans"),"general":("public_benefits","community_support","workforce","grants_and_funding","government_contracts","inventor_support")}

def load_source_catalog(path:str|Path=DEFAULT_SOURCE_FILE)->list[dict[str,Any]]:
    file=Path(path); file=file if file.is_absolute() else ROOT/file
    data=json.loads(file.read_text(encoding="utf-8")); sources=data.get("sources") if isinstance(data,dict) else None
    if not isinstance(sources,list): raise ValueError("source registry must contain a sources array")
    seen=set(); result=[]
    for row in sources:
        if not isinstance(row,dict): raise ValueError("source rows must be objects")
        sid,url=row.get("source_id"),row.get("url"); parsed=urlparse(url if isinstance(url,str) else "")
        if not isinstance(sid,str) or not sid.strip() or sid in seen: raise ValueError("source_id values must be unique non-empty strings")
        if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password: raise ValueError(f"{sid}: URL must be credential-free HTTPS")
        seen.add(sid); result.append(dict(row))
    return result

def discover_resources(*,need:str,state_code:str|None=None,jurisdiction_id:str|None=None,source_file:str|Path=DEFAULT_SOURCE_FILE,limit:int=30)->dict[str,Any]:
    if not isinstance(need,str) or not 2<=len(need.strip())<=500: raise ValueError("need must be 2-500 characters")
    if state_code is not None and (not isinstance(state_code,str) or len(state_code)!=2 or not state_code.isalpha()): raise ValueError("state_code must be a two-letter code")
    if jurisdiction_id is not None and (not isinstance(jurisdiction_id,str) or not 3<=len(jurisdiction_id)<=128): raise ValueError("invalid jurisdiction_id")
    if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=100: raise ValueError("limit must be 1-100")
    raw_key=need.strip().lower().replace(" ","_")
    aliases={"rent":"housing","rental_assistance":"housing","homelessness":"housing","food_assistance":"food","foodshare":"food","energy":"utilities","utility_bill":"utilities","medical":"healthcare","health":"healthcare","health_insurance":"healthcare","job":"employment","jobs":"employment","career":"employment","tuition":"education","scholarship":"education","student_aid":"education","child_care":"childcare","senior":"seniors","elder":"seniors","lawyer":"legal_aid","legal":"legal_aid","crisis":"emergency","startup":"small_business","business":"small_business","farm":"agriculture","patent":"inventor","credit_repair":"credit","car":"transportation","transport":"transportation","fema":"disaster","storm":"disaster"}
    key=aliases.get(raw_key,raw_key)
    if key not in DOMAIN_LANES:
        keyword_routes=(("housing",("rent","rental","shelter","homeless","eviction","mortgage")),("food",("food","hunger","groceries","nutrition","snap","foodshare")),("utilities",("utility","electric","heating","water bill","energy bill")),("healthcare",("medical","health","medicaid","medicare","prescription","hospital")),("disability",("disability","accessibility","rehabilitation")),("veterans",("veteran","military","va benefits")),("education",("tuition","school","college","student aid","scholarship","pell")),("employment",("job","career","unemployment","workforce","apprentice","training")),("childcare",("child care","childcare","daycare")),("seniors",("senior","elder","retirement","caregiver")),("legal_aid",("legal aid","lawyer","attorney","eviction defense")),("emergency",("emergency","crisis","disaster relief")),("small_business",("business","startup","entrepreneur","microloan","sba")),("nonprofit",("nonprofit","charity","foundation grant")),("agriculture",("farm","agriculture","rural")),("inventor",("inventor","patent","sbir","sttr")),("credit",("credit","debt counseling","credit report")),("transportation",("transport","vehicle","car repair","bus pass")),("disaster",("disaster","fema","flood","storm")))
        key=next((route for route,terms in keyword_routes if any(term in need.lower() for term in terms)), "general")
    lanes=DOMAIN_LANES.get(key,DOMAIN_LANES["general"]); state=state_code.upper() if state_code else None
    matches=[]
    for row in load_source_catalog(source_file):
        if row.get("lane") not in lanes: continue
        row_state=row.get("state_code"); jurisdictions=row.get("jurisdiction_ids",[])
        if state and row_state and row_state.upper()!=state: continue
        if state and row.get("scope") in {"city","county","local"} and not row_state: continue
        if jurisdiction_id and jurisdictions and jurisdiction_id not in jurisdictions: continue
        if jurisdiction_id and not jurisdictions and row.get("scope") in {"city","county","local"}: continue
        matches.append({**row,"availability":"not_live_verified","eligibility_determined":False,"verification_required":True})
    matches.sort(key=lambda x:(not bool(x.get("authoritative")),x.get("title","").casefold(),x["source_id"]))
    return {"need":need.strip(),"state_code":state,"jurisdiction_id":jurisdiction_id,"matched_sources":matches[:limit],"candidate_count":len(matches),"coverage_claim":"curated leads only; not exhaustive and not proof of current availability","next_steps":["Verify current rules, service area, availability and deadline on each official source.","Compare only voluntarily supplied facts with published requirements.","Prepare documents and questions; the user reviews and submits any application."],"no_application_submitted":True}
