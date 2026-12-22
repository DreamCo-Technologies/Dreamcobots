#!/usr/bin/env python3
"""Dry-run-first stale branch cleanup. Execution requires explicit repository confirmation."""
from __future__ import annotations
import argparse,json,os,urllib.error,urllib.parse,urllib.request
PROTECTED={"main","master","develop","staging","prod","production"}
PREFIXES=("release/","hotfix/")
def req(method,url,token,payload=None):
    data=json.dumps(payload).encode() if payload is not None else None
    headers={"Accept":"application/vnd.github+json","Authorization":f"Bearer {token}","X-GitHub-Api-Version":"2022-11-28","User-Agent":"DreamCo-Branch-Cleanup"}
    if data is not None: headers["Content-Type"]="application/json"
    r=urllib.request.Request(url,data=data,headers=headers,method=method)
    try:
        with urllib.request.urlopen(r,timeout=45) as x:
            raw=x.read().decode(); return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        if e.code==404 and method=="GET": return None
        raise
def protected(name): return name in PROTECTED or name.startswith(PREFIXES)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit-json",default="audit_output/branch_audit_state.json")
    p.add_argument("--min-behind",type=int,default=500)
    p.add_argument("--limit",type=int,default=200)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--confirm-repository",default="")
    a=p.parse_args()
    repo=os.getenv("GITHUB_REPOSITORY","DreamCo-Technologies/Dreamcobots")
    if a.min_behind<1 or a.limit<1: p.error("min-behind and limit must be positive")
    if a.execute and a.confirm_repository!=repo: p.error("--execute requires --confirm-repository exactly matching "+repo)
    token=os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
    if a.execute and not token: p.error("GH_TOKEN/GITHUB_TOKEN required for execution")
    data=json.load(open(a.audit_json,encoding="utf-8"))
    if not data.get("completed_full_cycle") or data.get("pending_count")!=0:
        p.error("Audit is incomplete or contains retry failures; cleanup is disabled")
    owner,name=repo.split("/",1); base=f"https://api.github.com/repos/{owner}/{name}"
    prs=req("GET",base+"/pulls?state=open&per_page=100",token or "dry-run") if a.execute else []
    pr_heads={((x.get("head") or {}).get("ref")) for x in (prs or [])}
    candidates=[b for b in data.get("results",{}).values()
        if b.get("status")=="BEHIND_ONLY_NO_UNIQUE_COMMITS" and b.get("ahead_by")==0
        and b.get("behind_by",0)>=a.min_behind and not protected(b.get("name",""))
        and b.get("name") not in pr_heads]
    for b in candidates[:a.limit]:
        name=b["name"]; print(f"{'REVIEW-ONLY' if not a.execute else 'EXECUTE'} {name}: 0 ahead, {b['behind_by']} behind")
        if not a.execute: continue
        enc=urllib.parse.quote(name,safe="")
        current=req("GET",base+"/git/ref/heads/"+enc,token)
        if not current or current.get("object",{}).get("sha")!=b.get("head_sha"):
            print("  SKIP: branch SHA changed since audit"); continue
        branch=req("GET",base+"/branches/"+enc,token)
        if not branch or branch.get("protected"):
            print("  SKIP: branch protected or unavailable"); continue
        compare=req("GET",base+"/compare/main..."+enc,token)
        if compare.get("ahead_by")!=0 or compare.get("behind_by",0)<a.min_behind:
            print("  SKIP: divergence changed since audit"); continue
        sha=current["object"]["sha"]; tag="archive/branches/"+name
        tag_ref=req("GET",base+"/git/ref/tags/"+urllib.parse.quote(tag,safe=""),token)
        if tag_ref and tag_ref.get("object",{}).get("sha")!=sha:
            print("  SKIP: archive tag exists at a different SHA"); continue
        if not tag_ref:
            req("POST",base+"/git/refs",token,{"ref":"refs/tags/"+tag,"sha":sha})
        verified=req("GET",base+"/git/ref/tags/"+urllib.parse.quote(tag,safe=""),token)
        if not verified or verified.get("object",{}).get("sha")!=sha:
            print("  SKIP: archive tag verification failed"); continue
        # Final race check immediately before deletion.
        final=req("GET",base+"/git/ref/heads/"+enc,token)
        if not final or final.get("object",{}).get("sha")!=sha:
            print("  SKIP: branch changed before deletion"); continue
        req("DELETE",base+"/git/refs/heads/"+enc,token)
        print("  DELETED after verified archive tag")
if __name__=="__main__": main()
