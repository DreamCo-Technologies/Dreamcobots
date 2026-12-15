#!/usr/bin/env python3
"""Daily read-only portfolio scanner for every accessible DreamCo organization repository."""
from __future__ import annotations
import argparse, base64, json, re, subprocess, sys
from collections import Counter
from statistics import median
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote
from tools.buddy_hourly_reconciliation import gh_json, gh_pages, classify_issue

MAX_PAGES=20
DEFAULT_WORKFLOW_DAYS=30
CODE_SUFFIXES={".py",".js",".mjs",".cjs",".ts",".tsx",".jsx",".go",".rs",".java",".c",".cc",".cpp",".h",".hpp",".swift",".sh",".kt"}
TEST_PATH=re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)[^/]*(test|spec)[^/]*\.(py|js|mjs|cjs|ts|tsx|jsx|go|rs|java|swift|kt)$",re.I)
WORKFLOW_PATH=re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$",re.I)
DOC_PATH=re.compile(r"\.(md|rst|adoc)$",re.I)
MANIFEST_NAMES={"package.json","pyproject.toml","Cargo.toml","go.mod","Package.swift","build.gradle","build.gradle.kts","pom.xml"}
SECRET_PATH=re.compile(r"(^|/)(\.env($|\.)|.*\.(pem|p12|pfx|key)$|id_(rsa|ed25519)$)",re.I)
SEVERITY_ORDER={"sev0":0,"sev1":1,"sev2":2,"sev3":3,"sev4":4,"UNCLASSIFIED":9}

def api_pages(endpoint:str,max_pages:int=MAX_PAGES,items_key:str|None=None):
    return gh_pages(endpoint,items_key=items_key,max_pages=max_pages)

def source_url(repo:str,path:str="",ref:str="main")->str:
    suffix=f"/blob/{quote(ref,safe='')}/{path}" if path else ""
    return f"https://github.com/{repo}{suffix}"

def _read_github_json(repo:str,path:str)->dict[str,Any]:
    payload=gh_json(f"repos/{repo}/contents/{path}")
    if not isinstance(payload,dict) or payload.get("encoding")!="base64" or not isinstance(payload.get("content"),str):
        raise RuntimeError(f"GitHub content API did not return base64 JSON for {path}")
    try: value=json.loads(base64.b64decode(payload["content"]).decode("utf-8"))
    except (ValueError,UnicodeDecodeError,json.JSONDecodeError) as exc: raise RuntimeError(f"Invalid JSON source {path}: {exc}") from exc
    if not isinstance(value,dict): raise RuntimeError(f"Expected JSON object in {path}")
    return value


def _central_evidence_summary(repo:str,tracked_paths:list[str])->dict[str,Any]:
    if repo!="DreamCo-Technologies/Dreamcobots": return {}
    tracked=set(tracked_paths)
    sources={
      "model_fleet":"config/model-fleet-120-registry.json",
      "domain_fleet":"config/domain-55-training-registry.json",
      "production_ledger":"config/generated/production-evidence-ledger.json",
      "runtime_connections":"config/runtime-connection-evidence.json",
      "specialist_registry":"config/specialist-repository-registry.json",
      "completion_registry":"config/completion/chat-requirements-registry.json",
      "specialist_catalog":"config/specialist-repository-catalog.json",
    }
    loaded={}; missing=[]
    for key,path in sources.items():
        try: loaded[key]=_read_github_json(repo,path)
        except Exception: missing.append({"source":path,"reason":"source_unavailable_or_unreadable"})
    models=[]; model_source_counts={}
    fleet=loaded.get("model_fleet",{}); domains=loaded.get("domain_fleet",{})
    masterbots=fleet.get("masterbot_models",[]) if isinstance(fleet.get("masterbot_models"),list) else []
    domain_models=domains.get("domains",[]) if isinstance(domains.get("domains"),list) else []
    for model,model_class,source_path in (
      *((row,"masterbot",sources["model_fleet"]) for row in masterbots),
      *((row,"domain",sources["domain_fleet"]) for row in domain_models)
    ):
        artifact=model.get("artifacts",{}) if isinstance(model.get("artifacts"),dict) else {}
        root=str(artifact.get("root","")).strip("/")
        expected={name:(f"{root}/{str(artifact.get(name,'')).lstrip('/')}" if root and artifact.get(name) else "") for name in ("weights","tokenizer","training_receipt","private_holdout")}
        presence={name:bool(path and path in tracked) for name,path in expected.items()}
        status=str(model.get("model_status") or "UNKNOWN")
        model_source_counts[status]=model_source_counts.get(status,0)+1
        models.append({
          "model_id":model.get("model_id"),"model_name":model.get("masterbot_name") or model.get("domain_name"),
          "model_class":model_class,"model_status":status,
          "parameter_count_target":model.get("parameter_count_target"),
          "training_scope":model.get("training_scope"),
          "shared_trainable_weights":model.get("shared_trainable_weights"),
          "adapter_only_qualifies":model.get("adapter_only_qualifies"),
          "source_path":source_path,"source_url":f"https://github.com/{repo}/blob/main/{source_path}",
          "artifact_presence":presence,"all_required_artifact_paths_tracked":all(presence.values()),
          "sandbox_receipt_status":"NOT_ESTABLISHED_BY_MODEL_REGISTRY",
        })
    production=loaded.get("production_ledger",{})
    production_summary=production.get("summary",{}) if isinstance(production.get("summary"),dict) else {}
    global_gates=production.get("global_gates",[]) if isinstance(production.get("global_gates"),list) else []
    connection=loaded.get("runtime_connections",{})
    connection_rows=connection.get("evidence",[]) if isinstance(connection.get("evidence"),list) else []
    connection_counts={}
    for item in connection_rows:
        if isinstance(item,dict):
            status=str(item.get("status") or "UNKNOWN")
            connection_counts[status]=connection_counts.get(status,0)+1
    specialist_registry=loaded.get("specialist_registry",{})
    specialist_entries=specialist_registry.get("specialist_repositories",[]) if isinstance(specialist_registry.get("specialist_repositories"),list) else []
    engineering_specialist_repositories=[f"DreamCo-Technologies/{row.get('repository')}" for row in specialist_entries
      if isinstance(row,dict) and row.get("repository_exists") is True and row.get("repository")]
    media_studio_entries=[row for row in specialist_entries if isinstance(row,dict) and row.get("repository")=="dreamco-media-studio"]
    completion_registry=loaded.get("completion_registry",{})
    required_assistant_repositories=completion_registry.get("required_specialist_repositories",[]) if isinstance(completion_registry.get("required_specialist_repositories"),list) else []
    specialist_catalog=loaded.get("specialist_catalog",{})
    engineering_catalog_repositories=[row.get("repository") for row in specialist_catalog.get("repositories",[])
      if isinstance(row,dict) and row.get("repository")]
    sandbox_history_path="config/generated/sandbox-24h-history.json"
    sandbox_history_present=sandbox_history_path in tracked
    engineering_catalog_consistent=(set(engineering_specialist_repositories)==set(engineering_catalog_repositories))
    unique_ids=len({row.get("model_id") for row in models if row.get("model_id")})
    population_valid=(len(masterbots)==65 and len(domain_models)==55 and len(models)==120
      and unique_ids==120 and fleet.get("canonical_model_count")==120
      and all(row.get("parameter_count_target")==45038208
        and row.get("training_scope")=="all_model_parameters_full_weight"
        and row.get("shared_trainable_weights") is False
        and row.get("adapter_only_qualifies") is False for row in models))
    return {
      "source_coverage_complete":not missing,
      "model_registry_population_valid":population_valid,
      "sources":{key:{"path":path,"url":f"https://github.com/{repo}/blob/main/{path}","loaded":key in loaded} for key,path in sources.items()},
      "missing_sources":missing,
      "model_fleet":{
        "registry_status":fleet.get("status"),
        "registry_source_url":f"https://github.com/{repo}/blob/main/{sources['model_fleet']}",
        "architecture_runtime_status":fleet.get("architecture_runtime_status"),
        "canonical_target_count":fleet.get("canonical_model_count"),
        "masterbot_registry_count":len(masterbots),
        "domain_registry_count":len(domain_models),
        "unique_model_ids":unique_ids,
        "registry_population_valid":population_valid,
        "model_status_counts":dict(sorted(model_source_counts.items())),
        "target_count_with_all_required_artifact_paths_tracked":sum(row["all_required_artifact_paths_tracked"] for row in models),
        "target_count_with_weights_path_tracked":sum(row["artifact_presence"]["weights"] for row in models),
        "target_count_with_training_receipt_path_tracked":sum(row["artifact_presence"]["training_receipt"] for row in models),
        "targets":models,
      },
      "production_readiness":{
        "production_ready_divisions":production_summary.get("production_ready_divisions"),
        "trained_weight_artifacts":production_summary.get("trained_weight_artifacts"),
        "soak_24h_verified":production_summary.get("soak_24h_verified"),
        "professional_deployments_verified":production_summary.get("professional_deployments_verified"),
        "global_gates":[{"id":row.get("id"),"passed":row.get("passed"),"source":row.get("evidence")} for row in global_gates],
        "source_url":f"https://github.com/{repo}/blob/main/config/generated/production-evidence-ledger.json",
      },
      "runtime_connections":{
        "evidence_record_count":len(connection_rows),
        "status_counts":dict(sorted(connection_counts.items())),
        "sandbox_verified_count":connection_counts.get("sandbox_verified",0),
        "runtime_verified_count":connection_counts.get("runtime_verified",0),
        "truth_rule":connection.get("truth_rule"),
        "source_url":f"https://github.com/{repo}/blob/main/config/runtime-connection-evidence.json",
      },
      "repository_federation_expectations":{
        "engineering_specialist_repository_count":len(engineering_specialist_repositories),
        "engineering_specialist_repositories":engineering_specialist_repositories,
        "engineering_catalog_repositories":engineering_catalog_repositories,
        "engineering_catalog_matches_registry":engineering_catalog_consistent,
        "assistant_specialist_repository_count":len(required_assistant_repositories),
        "required_assistant_repositories":required_assistant_repositories,
        "media_studio_standalone_repository_exists":bool(media_studio_entries and media_studio_entries[0].get("repository_exists") is True),
        "registry_source_url":f"https://github.com/{repo}/blob/main/{sources['specialist_registry']}",
        "completion_source_url":f"https://github.com/{repo}/blob/main/{sources['completion_registry']}",
        "catalog_source_url":f"https://github.com/{repo}/blob/main/{sources['specialist_catalog']}",
      },
      "sandbox_soak":{
        "history_source":sandbox_history_path,
        "history_file_present":sandbox_history_present,
        "history_source_url":f"https://github.com/{repo}/blob/main/{sandbox_history_path}",
        "status":"NOT_VERIFIED" if not sandbox_history_present or production_summary.get("soak_24h_verified") is not True else "VERIFIED_BY_PRODUCTION_LEDGER",
      }
    }


def tree_summary(repo:str,branch:str)->dict[str,Any]:
    payload=gh_json(f"repos/{repo}/git/trees/{quote(branch,safe='')}?recursive=1")
    tree=payload.get("tree",[]) if isinstance(payload,dict) else []
    if not isinstance(tree,list): raise RuntimeError("Git tree response did not contain a tree array")
    paths=sorted(str(x.get("path","")) for x in tree if isinstance(x,dict) and x.get("type")=="blob" and x.get("path"))
    tests=[p for p in paths if TEST_PATH.search(p)]
    workflows=[p for p in paths if WORKFLOW_PATH.search(p)]
    sources=[p for p in paths if PurePosixPath(p).suffix.lower() in CODE_SUFFIXES]
    manifests=[p for p in paths if PurePosixPath(p).name in MANIFEST_NAMES]
    missing=[]
    if not any(PurePosixPath(p).name.lower().startswith("readme") for p in paths): missing.append("README")
    if not any(PurePosixPath(p).name.lower().startswith("license") for p in paths): missing.append("LICENSE")
    if not tests: missing.append("test_files")
    if not workflows: missing.append("GitHub Actions workflows")
    if not any(p in {"SECURITY.md",".github/SECURITY.md"} for p in paths): missing.append("security policy")
    if not manifests: missing.append("dependency manifest")
    return {
      "tree_complete":not bool(payload.get("truncated",False)),"tracked_file_count":len(paths),
      "source_file_count":len(sources),"test_file_count":len(tests),"workflow_file_count":len(workflows),
      "documentation_file_count":sum(bool(DOC_PATH.search(p)) for p in paths),
      "manifest_paths":manifests[:40],"test_paths_sample":tests[:30],"workflow_paths":workflows[:60],
      "missing_basics":missing,
      "secret_named_paths":[p for p in paths if SECRET_PATH.search(p) and PurePosixPath(p).name!=".env.example"][:100],
      "sandbox_named_paths":[p for p in paths if "sandbox" in p.lower() and ("evidence" in p.lower() or "receipt" in p.lower())][:30],
      "integration_named_paths":[p for p in paths if "integration" in p.lower() and ("evidence" in p.lower() or "receipt" in p.lower())][:30],
      "source_path_sample":sources[:30],"tree_source":source_url(repo,ref=branch),
      "central_evidence":_central_evidence_summary(repo,paths)
    }

def security_inventory(repo:str,max_pages:int)->dict[str,Any]:
    definitions={
      "dependabot":f"repos/{repo}/dependabot/alerts?state=open",
      "code_scanning":f"repos/{repo}/code-scanning/alerts?state=open",
      "secret_scanning":f"repos/{repo}/secret-scanning/alerts?state=open",
    }
    sources={}; findings=[]; complete=True
    for source,endpoint in definitions.items():
        try:
            rows,coverage=api_pages(endpoint,max_pages)
            sources[source]={"status":"AVAILABLE","coverage":coverage,"open_alert_count":len(rows)}
        except Exception as exc:
            complete=False
            sources[source]={"status":"UNAVAILABLE_OR_NOT_AUTHORIZED","coverage":{"complete":False},
              "reason":str(exc)[:300],"open_alert_count":None}
            continue
        for alert in rows:
            rule=alert.get("rule") or {}
            vuln=alert.get("security_vulnerability") or {}
            advisory=alert.get("security_advisory") or {}
            severity=str(rule.get("security_severity_level") or rule.get("severity") or vuln.get("severity") or advisory.get("severity") or "unknown").lower()
            severity_map={"critical":"sev1","high":"sev2","medium":"sev3","low":"sev4"}
            url=alert.get("html_url") or f"https://github.com/{repo}"
            number=alert.get("number") or alert.get("id")
            title=(alert.get("summary") or alert.get("secret_type_display_name") or alert.get("secret_type") or rule.get("description") or f"{source} alert {number}")
            findings.append({"repository":repo,"source":source,"alert_id":number,"title":str(title)[:240],
              "severity":severity_map.get(severity,"UNCLASSIFIED"),"source_url":url,
              "state":alert.get("state","open"),"created_at":alert.get("created_at"),
              "updated_at":alert.get("updated_at"),"secret_value_collected":False})
            if not coverage.get("complete",False): complete=False
    return {"coverage_complete":complete,"sources":sources,"open_alert_count":len(findings),"findings":findings}


def scan_repository(meta:dict[str,Any],max_pages:int=MAX_PAGES,workflow_days:int=DEFAULT_WORKFLOW_DAYS)->dict[str,Any]:
    repo=str(meta.get("full_name") or "")
    if "/" not in repo: raise ValueError("Repository record has no full_name")
    branch=str(meta.get("default_branch") or "main")
    branch_read_error=None
    try:
        branch_payload=gh_json(f"repos/{repo}/branches/{quote(branch,safe='')}")
        branch_commit=branch_payload.get("commit",{}) if isinstance(branch_payload,dict) else {}
        default_sha=branch_commit.get("sha") if isinstance(branch_commit,dict) else None
    except Exception as exc:
        default_sha=None
        branch_read_error=str(exc)[:300]
    if not isinstance(default_sha,str) or not re.fullmatch(r"[0-9a-f]{40}",default_sha):
        default_sha=None
    pulls,pc=api_pages(f"repos/{repo}/pulls?state=open&sort=updated&direction=desc",max_pages)
    raw_issues,ic=api_pages(f"repos/{repo}/issues?state=open&sort=updated&direction=desc",max_pages)
    end=datetime.now(timezone.utc).date(); start=end-timedelta(days=workflow_days)
    date_range=f"{start.isoformat()}..{end.isoformat()}"
    runs,rc=api_pages(f"repos/{repo}/actions/runs?created={date_range}",max_pages,"workflow_runs")
    security=security_inventory(repo,max_pages)
    tree=tree_summary(repo,branch)
    issue_rows=[]
    for issue in raw_issues:
        if "pull_request" in issue: continue
        labels=[x.get("name","") if isinstance(x,dict) else str(x) for x in issue.get("labels",[])]
        issue_rows.append({"repository":repo,"number":int(issue.get("number",0)),"title":issue.get("title",""),
          "url":issue.get("html_url",""),"updated_at":issue.get("updated_at",""),"labels":labels,
          **classify_issue({**issue,"labels":labels})})
    pr_rows=[]
    for pr in pulls:
        head=pr.get("head") or {}; base=pr.get("base") or {}
        pr_rows.append({"repository":repo,"number":int(pr.get("number",0)),"title":pr.get("title",""),
          "url":pr.get("html_url",""),"draft":bool(pr.get("draft")),"updated_at":pr.get("updated_at",""),
          "base_branch":base.get("ref"),"base_sha":base.get("sha"),"head_branch":head.get("ref"),
          "head_sha":head.get("sha"),"head_repository":(head.get("repo") or {}).get("full_name"),
          "mergeable":pr.get("mergeable"),"mergeable_state":pr.get("mergeable_state"),
          "changed_files":pr.get("changed_files"),"status":"exact_head_checks_not_fetched_by_portfolio_fast_scan"})
    run_rows=[]
    for run in runs:
        conclusion=str(run.get("conclusion") or "in_progress")
        family_state=("failure","sev2","detected") if conclusion in {"failure","timed_out","action_required"} else (("cancelled","sev3","needs_classification") if conclusion=="cancelled" else (("success","info","observed_success") if conclusion=="success" else ("pending","info","pending")))
        run_rows.append({"repository":repo,"run_id":int(run.get("id",0)),"name":run.get("name",""),
          "workflow_path":run.get("path",""),"branch":run.get("head_branch",""),"head_sha":run.get("head_sha",""),
          "event":run.get("event",""),"status":run.get("status",""),"conclusion":conclusion,
          "classification":{"family":"workflow","severity":family_state[1],"state":family_state[2]},
          "created_at":run.get("created_at",""),"url":run.get("html_url","")})
    failed=[x for x in run_rows if x["conclusion"] in {"failure","timed_out","action_required"}]
    pending=[x for x in run_rows if x["status"]!="completed"]
    success=[x for x in run_rows if x["conclusion"]=="success"]
    coverage={"open_pull_requests":pc,"open_issues":ic,"workflow_runs":{**rc,"created_range":date_range,"window_days":workflow_days},
      "security_alerts":{"complete":security["coverage_complete"],"sources":security["sources"]},
      "default_branch":{"complete":default_sha is not None,"sha":default_sha,"error":branch_read_error},
      "repository_tree":{"complete":tree["tree_complete"],"tracked_files":tree["tracked_file_count"]}}
    exact_runs=[row for row in run_rows if default_sha and row["head_sha"]==default_sha and row["branch"]==branch]
    exact_success=sum(row["conclusion"]=="success" for row in exact_runs)
    exact_failure=sum(row["conclusion"] in {"failure","timed_out","action_required"} for row in exact_runs)
    exact_pending=sum(row["status"]!="completed" for row in exact_runs)
    if default_sha is None:
        repository_test_status="DEFAULT_BRANCH_SHA_UNAVAILABLE"
    elif tree["test_file_count"]==0:
        repository_test_status="MISSING_TEST_FILES"
    elif exact_failure:
        repository_test_status="FAILING_ON_EXACT_DEFAULT_HEAD"
    elif exact_success:
        repository_test_status="SOME_WORKFLOW_SUCCESS_ON_EXACT_DEFAULT_HEAD_REQUIRED_CHECK_SET_UNKNOWN"
    else:
        repository_test_status="NEEDS_TESTING_NO_EXACT_HEAD_WORKFLOW_EVIDENCE"
    sandbox_paths=tree.get("sandbox_named_paths",[])
    integration_paths=tree.get("integration_named_paths",[])
    central=tree.get("central_evidence",{})
    sandbox_connections=central.get("runtime_connections",{}).get("sandbox_verified_count",0)
    runtime_connections=central.get("runtime_connections",{}).get("runtime_verified_count",0)
    sandbox_status=("SANDBOX_CONNECTION_RECEIPTS_RECORDED" if sandbox_connections else
      ("RECEIPT_PATHS_PRESENT_UNVERIFIED" if sandbox_paths else "NOT_VERIFIED"))
    integration_status=("RUNTIME_CONNECTION_RECEIPTS_RECORDED" if runtime_connections else
      ("RECEIPT_PATHS_PRESENT_UNVERIFIED" if integration_paths else "NOT_VERIFIED"))
    production_ready=central.get("production_readiness",{}).get("production_ready_divisions")
    production_status=("NO_PRODUCTION_READY_DIVISIONS_IN_CANONICAL_LEDGER" if production_ready==0 else
      ("LEDGER_REPORTED_READY_DIVISIONS" if isinstance(production_ready,int) and production_ready>0 else "NOT_VERIFIED"))
    lifecycle={
      "catalogued":"VERIFIED",
      "designed":"NOT_INFERRED_FROM_REPOSITORY_INVENTORY",
      "implemented":"SOURCE_FILES_PRESENT" if tree["source_file_count"] else "NO_SOURCE_FILES_FOUND",
      "repository_tested":repository_test_status,
      "sandbox_tested":sandbox_status,
      "integration_tested":integration_status,
      "live_verified":"NOT_VERIFIED",
      "production_ready":production_status,
    }
    complete=all([pc["complete"],ic["complete"],rc["complete"],tree["tree_complete"],security["coverage_complete"],default_sha is not None])
    return {"repository":repo,"visibility":meta.get("visibility","unknown"),"archived":bool(meta.get("archived",False)),
      "default_branch":branch,"default_branch_sha":default_sha,
      "default_branch_url":f"https://github.com/{repo}/tree/{quote(branch,safe='')}",
      "html_url":meta.get("html_url") or f"https://github.com/{repo}",
      "description":meta.get("description") or "","language":meta.get("language"),"updated_at":meta.get("updated_at"),
      "pushed_at":meta.get("pushed_at"),"size_kb":meta.get("size"),"tree":tree,"coverage":coverage,
      "coverage_status":"COMPLETE" if complete else "INCOMPLETE","open_issue_count":len(issue_rows),"open_pr_count":len(pr_rows),
      "security_alerts":security,"default_branch_sha":default_sha,
      "exact_default_head_workflow_run_count":len(exact_runs),
      "exact_default_head_success_run_count":exact_success,
      "exact_default_head_failure_run_count":exact_failure,
      "exact_default_head_pending_run_count":exact_pending,
      "repository_test_status":repository_test_status,"lifecycle":lifecycle,
      "sandbox_status":sandbox_status,"integration_status":integration_status,
      "production_status":production_status,"issues":issue_rows,"pull_requests":pr_rows,"workflow_runs":run_rows}

def build_portfolio(org:str,max_pages:int=MAX_PAGES,workflow_days:int=DEFAULT_WORKFLOW_DAYS)->dict[str,Any]:
    repos,repo_cov=api_pages(f"orgs/{org}/repos?type=all&sort=updated",max_pages)
    org_repo_count=len(repos)
    records=[]; inaccessible=[]
    for meta in sorted(repos,key=lambda x:str(x.get("full_name","")).lower()):
        try: records.append(scan_repository(meta,max_pages,workflow_days))
        except Exception as exc:
            inaccessible.append({"repository":str(meta.get("full_name") or "unknown"),"reason":str(exc)[:500],
              "source":meta.get("html_url") or "","status":"BLOCKED_INCOMPLETE_INVENTORY"})
    central_evidence=next((r["tree"].get("central_evidence",{}) for r in records if r["repository"]=="DreamCo-Technologies/Dreamcobots"),{})
    federation=central_evidence.get("repository_federation_expectations",{})
    engineering_expected=federation.get("engineering_specialist_repositories",[])
    assistant_expected=federation.get("required_assistant_repositories",[])
    expected_repository_gaps=[]
    expected_repository_checks=[]
    known_names={str(item.get("full_name")) for item in repos if item.get("full_name")}
    for group,expected in (("engineering_specialist",engineering_expected),("assistant_specialist",assistant_expected)):
        for full_name in expected:
            if full_name in known_names:
                expected_repository_checks.append({"repository":full_name,"group":group,"status":"PRESENT_IN_ORGANIZATION_INVENTORY",
                  "source_url":f"https://github.com/{full_name}"})
                continue
            try:
                direct_meta=gh_json(f"repos/{full_name}")
                if not isinstance(direct_meta,dict) or not direct_meta.get("full_name"):
                    raise RuntimeError("direct repository lookup returned no repository identity")
                if full_name not in known_names:
                    try:
                        records.append(scan_repository(direct_meta,max_pages,workflow_days))
                        known_names.add(full_name)
                    except Exception as exc:
                        inaccessible.append({"repository":full_name,"reason":str(exc)[:500],
                          "source":direct_meta.get("html_url") or f"https://github.com/{full_name}",
                          "status":"BLOCKED_INCOMPLETE_INVENTORY"})
                expected_repository_checks.append({"repository":full_name,"group":group,
                  "status":"PRESENT_BY_DIRECT_LOOKUP","source_url":direct_meta.get("html_url") or f"https://github.com/{full_name}"})
            except Exception as exc:
                gap={"repository":full_name,"group":group,"status":"NOT_FOUND_OR_NOT_ACCESSIBLE",
                  "reason":str(exc)[:300],"source_url":f"https://github.com/{full_name}",
                  "registry_source_url":federation.get("completion_source_url") if group=="assistant_specialist" else federation.get("registry_source_url"),
                  "tracking_issue":"https://github.com/DreamCo-Technologies/Dreamcobots/issues/19279"}
                expected_repository_gaps.append(gap)
                expected_repository_checks.append(gap)
    issues=[x for r in records for x in r["issues"]]; pulls=[x for r in records for x in r["pull_requests"]]
    security_findings=[x for r in records for x in r.get("security_alerts",{}).get("findings",[])]
    security_unavailable=[{"repository":r["repository"],"source":name,"status":value["status"],"reason":value.get("reason","")}
      for r in records for name,value in r.get("security_alerts",{}).get("sources",{}).items() if value.get("status")!="AVAILABLE"]
    runs=[x for r in records for x in r["workflow_runs"]]
    completed=[x for x in runs if x["status"]=="completed"]
    completed_with_conclusion=[x for x in completed if x["conclusion"] is not None]
    completed_not_cancelled=[x for x in completed if x["conclusion"] not in {None,"cancelled"}]
    pending=[x for x in runs if x["status"]!="completed"]
    cancelled=[x for x in completed if x["conclusion"]=="cancelled"]
    success=[x for x in completed if x["conclusion"]=="success"]
    issue_counts_per_repo=[row["open_issue_count"] for row in records]
    pr_counts_per_repo=[row["open_pr_count"] for row in records]
    repos_with_tests=sum(row["tree"]["test_file_count"]>0 for row in records)
    failures=[x for x in runs if x["conclusion"] in {"failure","timed_out","action_required"}]
    family=Counter(x["failure_family"] for x in issues); severity=Counter(x["severity"] for x in issues)
    fail_repos=Counter(x["repository"] for x in failures); missing=Counter(x for r in records for x in r["tree"]["missing_basics"])
    central_evidence=next((r["tree"].get("central_evidence",{}) for r in records if r["repository"]=="DreamCo-Technologies/Dreamcobots"),{})
    central_source_complete=(not central_evidence or (central_evidence.get("source_coverage_complete") is True
      and central_evidence.get("model_registry_population_valid") is True))
    central_repo_present=any(row["repository"]=="DreamCo-Technologies/Dreamcobots" for row in records)
    engineering_present=sum(row["group"]=="engineering_specialist" and row["status"].startswith("PRESENT") for row in expected_repository_checks)
    assistant_present=sum(row["group"]=="assistant_specialist" and row["status"].startswith("PRESENT") for row in expected_repository_checks)
    directly_accessible_expected_count=sum(row["status"]=="PRESENT_BY_DIRECT_LOOKUP" for row in expected_repository_checks)
    complete=repo_cov["complete"] and not inaccessible and all(x["coverage_status"]=="COMPLETE" for x in records) and central_repo_present and central_source_complete
    federation_complete=not expected_repository_gaps and federation.get("engineering_catalog_matches_registry") is True
    queue=[]
    def add_learning_task(task_type:str, repository:str, source_url:str, title:str, family_name:str, severity_name:str, source_key:str)->None:
        identity=re.sub(r"[^a-z0-9]+","-",f"{repository}-{source_key}-{family_name}".lower()).strip("-")
        queue.append({"task_id":"portfolio-"+identity,"task_type":task_type,"repository":repository,
          "source_url":source_url,"source_title":title,"failure_family":family_name,"severity":severity_name,
          "learning_objective":f"Diagnose and safely resolve a {family_name} problem using source-linked evidence.",
          "required_cycle":["observe","baseline","reproduce","root_cause","repair_candidate","focused_tests","regression","independent_verification","teach_back","record"],
          "training_eligible":False,"rights_status":"REVIEW_REQUIRED","status":"queued_for_buddy_bootcamp_triage"})
    for row in issues:
        add_learning_task("repository_failure_diagnosis",row["repository"],row["url"],row["title"],row["failure_family"],row["severity"],f"issue-{row['number']}")
    for model in central_evidence.get("model_fleet",{}).get("targets",[]):
        if model.get("model_status")!="TRAINED_VERIFIED" or not model.get("all_required_artifact_paths_tracked"):
            add_learning_task("model_target_readiness_diagnosis","DreamCo-Technologies/Dreamcobots",
              model.get("source_url","https://github.com/DreamCo-Technologies/Dreamcobots"),
              f"Model target readiness: {model.get('model_name') or model.get('model_id')}",
              "evidence","sev2",f"model-{model.get('model_id')}")
    for row in failures:
        add_learning_task("workflow_failure_diagnosis",row["repository"],row["url"],row["name"],"workflow",row["classification"]["severity"],f"run-{row['run_id']}")
    for row in security_findings:
        add_learning_task("security_alert_diagnosis",row["repository"],row["source_url"],row["title"],"security",row["severity"],f"{row['source']}-{row['alert_id']}")
    for gap in expected_repository_gaps:
        add_learning_task("missing_specialist_repository",gap["repository"],gap.get("registry_source_url") or gap["source_url"],
          f"Expected {gap['group']} repository unavailable: {gap['repository']}","architecture","sev1",
          f"expected-repository-{gap['repository'].split('/')[-1]}")
    if federation and federation.get("engineering_catalog_matches_registry") is False:
        add_learning_task("specialist_repository_registry_conflict","DreamCo-Technologies/Dreamcobots",
          federation.get("catalog_source_url") or "https://github.com/DreamCo-Technologies/Dreamcobots",
          "Engineering specialist repository catalog disagrees with specialist federation registry",
          "architecture","sev2","specialist-registry-conflict")
    for gap in security_unavailable:
        source_url=next((row["html_url"] for row in records if row["repository"]==gap["repository"]),f"https://github.com/{gap['repository']}")
        add_learning_task("security_visibility_blocker",gap["repository"],source_url,
          f"Security alert source unavailable: {gap['source']}","external_blocker","sev2",f"security-access-{gap['source']}")
    add_learning_task("buddy_reasoning_adapter_gap","DreamCo-Technologies/Dreamcobots",
      "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/buddy/agent/agentic_workbench.py",
      "Connect an explicit reasoning adapter to Buddy's guarded deterministic workbench",
      "bot_agent","sev2","reasoning-adapter-not-configured")
    for blocked in inaccessible:
        blocked_repo=blocked["repository"]
        add_learning_task("repository_access_blocker",blocked_repo,blocked.get("source") or f"https://github.com/{blocked_repo}",
          f"Repository scan blocked: {blocked['reason']}","external_blocker","sev2","access-blocker")
    for repo_row in records:
        for missing_item in repo_row["tree"]["missing_basics"]:
            add_learning_task("repository_foundation_gap",repo_row["repository"],repo_row["tree"]["tree_source"],
              f"Repository foundation missing: {missing_item}","traceability","sev3",f"missing-{missing_item}")
    return {"schema":"dreamco.buddy.portfolio_scan.v1","generated_at":datetime.now(timezone.utc).isoformat(),
      "organization":org,"scan_mode":"read_only_repository_metadata_tree_security_alerts_and_canonical_evidence_manifests",
      "source_policy":{"primary_sources":["GitHub organization repository API","GitHub issues API","GitHub pull requests API","GitHub Actions workflow-runs API","Git trees API","Dependabot alerts API","code-scanning alerts API","secret-scanning alerts API","central Dreamcobots evidence JSON manifests"],
        "central_evidence_files_read":["config/model-fleet-120-registry.json","config/domain-55-training-registry.json","config/generated/production-evidence-ledger.json","config/runtime-connection-evidence.json","config/specialist-repository-registry.json","config/completion/chat-requirements-registry.json","config/specialist-repository-catalog.json"],
        "every_finding_has_source_url":True,"source_code_executed":False,"repository_contents_read":"only the seven central JSON evidence manifests listed above",
        "automatic_source_mutation":False,"automatic_issue_or_pr_mutation":False},
      "coverage":{"organization_repositories":repo_cov,"organization_api_repository_count":org_repo_count,
        "directly_accessible_expected_repositories_added":directly_accessible_expected_count,
        "repositories_discovered":org_repo_count+directly_accessible_expected_count,"repositories_scanned":len(records),
        "repositories_inaccessible_or_failed":len(inaccessible),"complete":complete,"inaccessible":inaccessible,
        "expected_repository_gaps":expected_repository_gaps,"expected_repository_checks":expected_repository_checks,
        "workflow_window_days":workflow_days},
      "summary":{"repository_count":len(records),"open_issue_count":len(issues),"open_pull_request_count":len(pulls),
        "recent_workflow_run_count":len(runs),"completed_workflow_run_count":len(completed),
        "completed_runs_with_conclusion":len(completed_with_conclusion),
        "failed_workflow_run_count":len(failures),
        "pending_workflow_run_count":len(pending),
        "cancelled_workflow_run_count":len(cancelled),
        "successful_workflow_run_count":len(success),
        "workflow_failure_rate":round(len(failures)/len(completed_not_cancelled),4) if completed_not_cancelled else None,
        "workflow_success_rate":round(len(success)/len(completed_not_cancelled),4) if completed_not_cancelled else None,
        "workflow_rate_denominator":len(completed_not_cancelled),
        "workflow_cancellation_rate":round(len(cancelled)/len(completed_with_conclusion),4) if completed_with_conclusion else None,
        "workflow_cancellation_denominator":len(completed_with_conclusion),
        "repositories_with_recent_failures":len(fail_repos),
        "repositories_failing_on_exact_default_head":sum(row.get("repository_test_status")=="FAILING_ON_EXACT_DEFAULT_HEAD" for row in records),
        "repositories_needing_exact_head_testing":sum(row.get("repository_test_status")=="NEEDS_TESTING_NO_EXACT_HEAD_WORKFLOW_EVIDENCE" for row in records),
        "repositories_with_partial_exact_head_ci_success":sum(row.get("repository_test_status")=="SOME_WORKFLOW_SUCCESS_ON_EXACT_DEFAULT_HEAD_REQUIRED_CHECK_SET_UNKNOWN" for row in records),
        "repositories_with_sandbox_receipt_paths_unverified":sum(row.get("sandbox_status")=="RECEIPT_PATHS_PRESENT_UNVERIFIED" for row in records),
        "repositories_with_test_files":repos_with_tests,
        "repository_test_file_presence_rate":round(repos_with_tests/len(records),4) if records else None,
        "repository_test_presence_denominator":len(records),
        "median_open_issues_per_repository":median(issue_counts_per_repo) if issue_counts_per_repo else None,
        "median_open_prs_per_repository":median(pr_counts_per_repo) if pr_counts_per_repo else None,
        "median_count_denominator":len(records),
        "repositories_missing_test_files":sum("test_files" in x["tree"]["missing_basics"] for x in records),
        "repositories_missing_ci_workflows":sum("GitHub Actions workflows" in x["tree"]["missing_basics"] for x in records),
        "repositories_with_incomplete_tree":sum(not x["tree"]["tree_complete"] for x in records),
        "open_security_alert_count":len(security_findings),
        "repositories_with_security_visibility_gaps":len({x["repository"] for x in security_unavailable}),
        "security_visibility_gaps_by_source":dict(sorted(Counter(x["source"] for x in security_unavailable).items())),
        "central_evidence_source_coverage_complete":central_evidence.get("source_coverage_complete"),
        "central_model_registry_population_valid":central_evidence.get("model_registry_population_valid"),
        "central_repository_present":central_repo_present,
        "engineering_specialist_expected_count":len(engineering_expected),
        "engineering_specialist_present_count":engineering_present,
        "engineering_catalog_matches_registry":federation.get("engineering_catalog_matches_registry"),
        "engineering_specialist_missing_or_inaccessible_count":len(engineering_expected)-engineering_present,
        "assistant_specialist_expected_count":len(assistant_expected),
        "assistant_specialist_present_count":assistant_present,
        "assistant_specialist_missing_or_inaccessible_count":sum(row["group"]=="assistant_specialist" for row in expected_repository_gaps),
        "media_studio_standalone_repository_exists":federation.get("media_studio_standalone_repository_exists"),
        "repository_federation_complete":federation_complete,
        "central_model_targets":central_evidence.get("model_fleet",{}).get("canonical_target_count"),
        "central_model_targets_with_weights_path_tracked":central_evidence.get("model_fleet",{}).get("target_count_with_weights_path_tracked"),
        "central_model_targets_with_training_receipt_path_tracked":central_evidence.get("model_fleet",{}).get("target_count_with_training_receipt_path_tracked"),
        "central_production_ready_divisions":central_evidence.get("production_readiness",{}).get("production_ready_divisions"),
        "central_sandbox_verified_connections":central_evidence.get("runtime_connections",{}).get("sandbox_verified_count"),
        "issues_by_family":dict(sorted(family.items())),
        "issues_by_severity":dict(sorted(severity.items(),key=lambda p:SEVERITY_ORDER.get(p[0],99))),
        "failed_runs_by_repository":dict(sorted(fail_repos.items())),
        "missing_basics_by_category":dict(sorted(missing.items()))},
      "repositories":records,"central_evidence":central_evidence,
      "repository_federation":{**federation,"complete":federation_complete,
        "status":"COMPLETE" if federation_complete else "EXPECTED_SPECIALIST_REPOSITORIES_NOT_FOUND_OR_NOT_ACCESSIBLE",
        "expected_repository_checks":expected_repository_checks,"gaps":expected_repository_gaps},
      "expected_repository_checks":expected_repository_checks,"security_findings":security_findings,
      "security_visibility_gaps":security_unavailable,"bootcamp_learning_queue":queue,
      "measurement_contract":{"unit_of_analysis":"repository for inventory metrics; individual issue, pull request, and workflow run for operational observations",
        "workflow_rate_denominator":"completed workflow runs with a non-null conclusion, excluding cancelled runs, inside the configured date window",
        "workflow_cancellation_denominator":"completed workflow runs with a non-null conclusion, including cancelled runs",
        "median_count_denominator":"repositories successfully scanned",
        "test_presence_denominator":"repositories successfully scanned; test-file presence is not test pass rate",
        "missing_data_rule":"unknown or inaccessible is never converted to zero",
        "rate_precision":"rates are rounded to four decimal places and retain their denominator"},
      "truth_boundary":"Repository metadata and tree inventory do not prove code correctness, test execution, sandbox execution, integration, live behavior, model training, or production readiness."}

def render_markdown(report:dict[str,Any])->str:
    s=report["summary"]; c=report["coverage"]
    lines=["# DreamCo Portfolio Health & Repair Queue","",f"- Generated: {report['generated_at']}",
      f"- Organization: {report['organization']}",
      f"- Coverage: {c['repositories_scanned']}/{c['repositories_discovered']} repositories — {'COMPLETE' if c['complete'] else 'INCOMPLETE'}",
      "- Scope: read-only repository metadata, open issues/PRs, recent Actions outcomes, Git-tree structure, security alert metadata, and canonical evidence manifests.","",
      "## Portfolio summary","","| Measure | Count |","|---|---:|",
      f"| Repositories | {s['repository_count']} |",f"| Open issues | {s['open_issue_count']} |",
      f"| Open pull requests | {s['open_pull_request_count']} |",
      f"| Open security alerts | {s.get('open_security_alert_count', 0)} |",
      f"| Repositories with security visibility gaps | {s.get('repositories_with_security_visibility_gaps', 0)} |",f"| Recent workflow runs | {s['recent_workflow_run_count']} |",
      f"| Failed workflow runs | {s['failed_workflow_run_count']} |",f"| Pending workflow runs | {s['pending_workflow_run_count']} |",
      f"| Repositories missing test files | {s['repositories_missing_test_files']} |",
      f"| Repositories failing on exact default-branch SHA | {s['repositories_failing_on_exact_default_head']} |",
      f"| Repositories needing exact-head testing | {s['repositories_needing_exact_head_testing']} |",
      f"| Repositories with partial exact-head CI success | {s['repositories_with_partial_exact_head_ci_success']} |",
      f"| Repositories with unverified sandbox receipt paths | {s['repositories_with_sandbox_receipt_paths_unverified']} |",
      f"| Repositories missing CI workflows | {s['repositories_missing_ci_workflows']} |",
      f"| Engineering specialist repositories | {s.get('engineering_specialist_present_count', 0)} / {s.get('engineering_specialist_expected_count', 0)} |",
      f"| Independent Buddy assistant repositories | {s.get('assistant_specialist_present_count', 0)} / {s.get('assistant_specialist_expected_count', 0)} |",
      f"| Assistant repositories missing or inaccessible | {s.get('assistant_specialist_missing_or_inaccessible_count', 0)} |",
      f"| Media Studio standalone repository | {s.get('media_studio_standalone_repository_exists', 'unknown')} |",
      f"| Canonical model targets | {s.get('central_model_targets', 'unknown')} |",
      f"| Model targets with weights present | {s.get('central_model_targets_with_weights_path_tracked', 'unknown')} |",
      f"| Model targets with training receipts present | {s.get('central_model_targets_with_training_receipt_path_tracked', 'unknown')} |",
      f"| Production-ready divisions in canonical ledger | {s.get('central_production_ready_divisions', 'unknown')} |",
      f"| Runtime connections with sandbox receipts | {s.get('central_sandbox_verified_connections', 'unknown')} |","",
      "## Repository federation: keep the two 14-repository groups separate",""]
    federation=report.get("repository_federation",{})
    lines.extend([
      f"- Engineering/language-platform repositories: {s.get('engineering_specialist_present_count',0)}/{s.get('engineering_specialist_expected_count',0)} present from the specialist registry; catalog matches registry: {s.get('engineering_catalog_matches_registry','unknown')}.",
      f"- Independent Buddy assistant repositories: {s.get('assistant_specialist_present_count',0)}/{s.get('assistant_specialist_expected_count',0)} confirmed; {s.get('assistant_specialist_missing_or_inaccessible_count',0)} not found or not accessible.",
      f"- Media Studio standalone repository exists: {federation.get('media_studio_standalone_repository_exists','unknown')}; its catalog record says it remains within Dreamcobots rather than a separate repo.",
      f"- [Engineering specialist registry]({federation.get('registry_source_url','https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/specialist-repository-registry.json')}) · [required assistant repository registry]({federation.get('completion_source_url','https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/completion/chat-requirements-registry.json')}) · [missing-repository issue #19279](https://github.com/DreamCo-Technologies/Dreamcobots/issues/19279).",
      "","## Canonical model, sandbox, and production evidence",""])
    evidence=report.get("central_evidence",{})
    model=evidence.get("model_fleet",{})
    production=evidence.get("production_readiness",{})
    connections=evidence.get("runtime_connections",{})
    soak=evidence.get("sandbox_soak",{})
    lines.extend([
      f"- Model registry: {model.get('masterbot_registry_count','unknown')} MasterBots + {model.get('domain_registry_count','unknown')} domain models; unique IDs: {model.get('unique_model_ids','unknown')}; population valid: {model.get('registry_population_valid','unknown')}.",
      f"- Architecture runtime status: {model.get('architecture_runtime_status','unknown')}.",
      f"- Tracked model weight paths: {model.get('target_count_with_weights_path_tracked','unknown')}; tracked training-receipt paths: {model.get('target_count_with_training_receipt_path_tracked','unknown')}; full required artifact paths: {model.get('target_count_with_all_required_artifact_paths_tracked','unknown')}.",
      f"- Production-ready divisions: {production.get('production_ready_divisions','unknown')}; trained weight artifacts: {production.get('trained_weight_artifacts','unknown')}.",
      f"- Runtime connection receipts: {connections.get('evidence_record_count','unknown')}; sandbox-verified: {connections.get('sandbox_verified_count','unknown')}; runtime-verified: {connections.get('runtime_verified_count','unknown')}.",
      f"- 24-hour sandbox soak: {soak.get('status','unknown')} (history file present: {soak.get('history_file_present','unknown')}).",
      f"- [120-model registry]({model.get('registry_source_url','https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/model-fleet-120-registry.json')}) · [runtime connection evidence]({connections.get('source_url','https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/runtime-connection-evidence.json')}) · [production ledger]({production.get('source_url','https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/generated/production-evidence-ledger.json')}).",
      "","## Repository status","","| Repository | Language | Issues | PRs | Failed runs | Tests | Workflows | Sandbox | Integration | Production |",
      "|---|---|---:|---:|---:|---:|---:|---|---|---|"]
    for r in report["repositories"]:
        lines.append(f"| [{r['repository']}]({r['html_url']}) | {r['language'] or '—'} | {r['open_issue_count']} | {r['open_pr_count']} | {r['failed_workflow_run_count']} | {r['tree']['test_file_count']} | {r['repository_test_status']} | {r['tree']['workflow_file_count']} | {r['sandbox_status']} | {r['integration_status']} | {r['production_status']} |")
    lines.extend(["","## Security alerts",""])
    for x in report.get("security_findings",[]):
        lines.append(f"- [{x['repository']} · {x['source']} · {x['title']}]({x['source_url']}) — {x['severity']}")
    for x in report.get("security_visibility_gaps",[]):
        lines.append(f"- {x['repository']} · {x['source']}: {x['status']} — {x['reason']}")
    lines.extend(["","## Open issues requiring triage",""])
    for x in sorted((x for r in report["repositories"] for x in r["issues"]),key=lambda x:(SEVERITY_ORDER.get(x["severity"],99),x["repository"],x["number"])):
        lines.append(f"- [{x['repository']} #{x['number']}: {x['title']}]({x['url']}) — {x['failure_family']} / {x['severity']} / {x['priority']} / {x['triage_state']}")
    lines.extend(["","## Failed workflow runs",""])
    for r in report["repositories"]:
        for x in r["workflow_runs"]:
            if x["conclusion"] in {"failure","timed_out","action_required"}:
                lines.append(f"- [{r['repository']} · {x['name']} · run {x['run_id']}]({x['url']}) — {x['conclusion']} on {x['head_sha']}")
    lines.extend(["","## Missing repository foundations",""])
    for r in report["repositories"]:
        if r["tree"]["missing_basics"]: lines.append(f"- [{r['repository']}]({r['html_url']}): "+", ".join(r["tree"]["missing_basics"]))
    lines.extend(["","## Coverage gaps",""])
    for x in c["inaccessible"]: lines.append(f"- [{x['repository']}]({x['source']}) — {x['status']}: {x['reason']}")
    lines.extend(["","## Buddy Bootcamp learning queue","",
      f"Queued learning tasks: {len(report['bootcamp_learning_queue'])}. Each task links to its originating issue and requires reproduction, baseline, bounded repair, focused tests, regression, independent verification, and teach-back. Tasks are not training-eligible until rights and data handling are reviewed.",
      "","## Status truth","",
      "Source files, test files, workflows, and historical green runs do not establish current sandbox, integration, live, or production verification. Those states remain NOT VERIFIED until exact-SHA receipts exist.",""])
    return "\n".join(lines)

def main(argv:list[str]|None=None)->int:
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--org",default="DreamCo-Technologies")
    p.add_argument("--max-pages",type=int,default=MAX_PAGES); p.add_argument("--workflow-days",type=int,default=DEFAULT_WORKFLOW_DAYS)
    p.add_argument("--out-json",default="reports/dreamco-portfolio-scan.json")
    p.add_argument("--out-markdown",default="reports/DREAMCO_PORTFOLIO_HEALTH.md")
    p.add_argument("--out-learning-queue",default="reports/buddy-portfolio-bootcamp-queue.json")
    a=p.parse_args(argv)
    if a.max_pages<1 or a.workflow_days<1: p.error("--max-pages and --workflow-days must be positive")
    try:
        report=build_portfolio(a.org,a.max_pages,a.workflow_days)
        outputs=[(a.out_json,json.dumps(report,indent=2,sort_keys=True)+"\n"),
          (a.out_markdown,render_markdown(report)),
          (a.out_learning_queue,json.dumps({"schema":"dreamco.buddy.portfolio_bootcamp_queue.v1","tasks":report["bootcamp_learning_queue"]},indent=2,sort_keys=True)+"\n")]
        from pathlib import Path
        for name,content in outputs:
            path=PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts: raise ValueError("Output paths must be repository-relative without traversal")
            target=Path(*path.parts); target.parent.mkdir(parents=True,exist_ok=True); target.write_text(content,encoding="utf-8")
        print(json.dumps({"coverage_complete":report["coverage"]["complete"],"repositories_scanned":report["coverage"]["repositories_scanned"],
          "repositories_discovered":report["coverage"]["repositories_discovered"],"summary":report["summary"]},indent=2))
        return 0 if report["coverage"]["complete"] else 2
    except (OSError,RuntimeError,ValueError,subprocess.SubprocessError,json.JSONDecodeError) as exc:
        print(f"PORTFOLIO_SCAN_BLOCKED: {exc}",file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())
