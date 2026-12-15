#!/usr/bin/env python3
"""Read-only static source inventory across the repositories in a portfolio scan.

Repositories are shallow-cloned for inspection only. No repository scripts, tests,
build steps, hooks, or generated commands are executed.
"""
from __future__ import annotations
import argparse, json, re, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path, PurePosixPath
from typing import Any

TEXT_SUFFIXES={".py",".js",".mjs",".cjs",".ts",".tsx",".jsx",".go",".rs",".java",".c",".cc",".cpp",".h",".hpp",".swift",".sh",".kt",".md",".rst",".yaml",".yml",".json",".toml",".sql",".html",".css"}
SKIP_PARTS={".git","node_modules","vendor","dist","build","__pycache__",".venv",".pytest_cache"}
GENERATED_PREFIXES=("config/generated/","website/data/","reports/","artifacts/","dist/","build/")
PATTERNS=[
 (re.compile(r"\b" + "Not" + "ImplementedError" + r"\b"),"explicit_not_implemented"),
 (re.compile(r"\b(?:" + "|".join(re.escape(word) for word in ("PLACE" + "HOLDER_IMPLEMENTATION", "STUB" + "_IMPLEMENTATION", "MOCK" + "_IMPLEMENTATION", "PLACE" + "HOLDER")) + r")\b",re.I),"placeholder_marker"),
 (re.compile(r"\b" + "TO" + "DO" + r"\s*:\s*(?:implement|replace|wire|connect|finish|complete)\b",re.I),"implementation_todo"),
 (re.compile(r"\b(?:" + "|".join(re.escape(phrase) for phrase in ("coming " + "soon", "not " + "implemented yet", "implementation " + "required")) + r")\b",re.I),"unfinished_marker"),
 (re.compile(r"\b" + "FIX" + "ME" + r"\b|\b" + "X" + "X" + "X" + r"\b"),"fixme_marker"),
]
MAX_FILE_BYTES=1_000_000
MAX_FINDINGS_PER_REPO=10000


def classify(path:str,marker:str,text:str,line_text:str|None=None)->tuple[str,str]:
    parts={x.lower() for x in PurePosixPath(path).parts}
    if any(x in parts for x in {"tests","test","__tests__","spec"}):
        return "test_fixture","info"
    if any(x in parts for x in {"bootcamp","study_packs","exercises","curriculum","lessons"}):
        return "learner_exercise","info"
    if "abstractmethod" in text and marker=="explicit_not_implemented":
        return "abstract_contract","info"
    if any(x in parts for x in {"demo","demos","examples","example","mock","mocks"}):
        return "demo_or_mock_implementation","medium"
    evidence_line=(line_text or text).lower()
    if any(token in evidence_line for token in ("external_config_required","credentials required","provider not configured","owner approval required")):
        return "blocked_external_integration","medium"
    if path.lower().endswith((".md",".rst")):
        return "documentation_or_acceptance_gap","medium"
    return "unfinished_production_implementation","high"


def scan_checkout(repo:str,root:Path,branch:str="main",stats:dict[str,Any]|None=None)->list[dict[str,Any]]:
    result=subprocess.run(["git","ls-files","-z"],cwd=root,capture_output=True,check=True)
    paths=[x.decode("utf-8","replace") for x in result.stdout.split(b"\0") if x]
    metrics=stats if stats is not None else {}
    metrics.update({"tracked_files":len(paths),"eligible_text_files":0,"files_scanned":0,
      "generated_files_excluded":0,"oversized_files_skipped":0,"symlink_files_skipped":0,
      "unreadable_files_skipped":0,"findings_capped":False})
    findings=[]
    for relative in paths:
        path=PurePosixPath(relative)
        if path.suffix.lower() not in TEXT_SUFFIXES or any(part in SKIP_PARTS for part in path.parts):
            continue
        if any(relative.startswith(prefix) for prefix in GENERATED_PREFIXES):
            metrics["generated_files_excluded"]+=1
            continue
        file_path=root.joinpath(*path.parts)
        if file_path.is_symlink():
            metrics["symlink_files_skipped"]+=1
            continue
        if not file_path.is_file(): continue
        if file_path.stat().st_size>MAX_FILE_BYTES:
            metrics["oversized_files_skipped"]+=1
            continue
        metrics["eligible_text_files"]+=1
        try: content=file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError,OSError):
            metrics["unreadable_files_skipped"]+=1
            continue
        metrics["files_scanned"]+=1
        for line_no,line in enumerate(content.splitlines(),1):
            for pattern,marker in PATTERNS:
                if pattern.search(line):
                    category,severity=classify(relative,marker,content,line)
                    findings.append({
                      "repository":repo,"path":relative,"line":line_no,"marker":marker,
                      "category":category,"severity":severity,
                      "source_url":f"https://github.com/{repo}/blob/{branch}/{relative}#L{line_no}",
                      "disposition":"review_required" if severity!="info" else "informational",
                      "excerpt_redacted":True
                    })
                    break
            if len(findings)>=MAX_FINDINGS_PER_REPO: break
        if len(findings)>=MAX_FINDINGS_PER_REPO:
            metrics["findings_capped"]=True
            break
    return findings


def scan_portfolio(report:dict[str,Any],clone_root:Path|None=None)->dict[str,Any]:
    if report.get("schema")!="dreamco.buddy.portfolio_scan.v1":
        raise ValueError("unsupported portfolio scan schema")
    findings=[]; failures=[]; repo_stats=[]
    metadata_blocked=report.get("coverage",{}).get("inaccessible",[])
    metadata_blocked_count=len(metadata_blocked)
    expected_gaps=report.get("coverage",{}).get("expected_repository_gaps",[])
    for item in metadata_blocked:
        failures.append({"repository":item.get("repository","unknown"),
          "reason":"metadata inventory blocked: "+str(item.get("reason","inaccessible"))[:300],
          "status":"BLOCKED_METADATA_SCAN","source":item.get("source","")})
    repos=report.get("repositories")
    if not isinstance(repos,list): raise ValueError("portfolio report repositories must be an array")
    owned_temp=None
    if clone_root is None:
        owned_temp=tempfile.TemporaryDirectory(prefix="dreamco-portfolio-source-scan-")
        clone_root=Path(owned_temp.name)
    clone_root.mkdir(parents=True,exist_ok=True)
    def scan_one(row):
        repo = str(row.get("repository") or "")
        if not repo or "/" not in repo:
            return [], None, {"repository": repo or "unknown", "reason": "invalid_repository_identity", "status": "BLOCKED_SOURCE_SCAN"}
        target = clone_root / repo.replace("/", "__")
        try:
            subprocess.run(["gh", "repo", "clone", repo, str(target), "--", "--depth=1", "--single-branch"],
                           check=True, capture_output=True, text=True, timeout=90)
            stats = {}
            found = scan_checkout(repo, target, str(row.get("default_branch") or "main"), stats)
            return found, {"repository": repo, **stats}, None
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            return [], None, {"repository": repo, "reason": str(exc)[:400], "status": "BLOCKED_SOURCE_SCAN"}
    try:
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix="dreamco-source-scan") as pool:
            futures = [pool.submit(scan_one, row) for row in repos]
            for future in as_completed(futures):
                found, stats, failure = future.result()
                findings.extend(found)
                if stats is not None:
                    repo_stats.append(stats)
                if failure is not None:
                    failures.append(failure)
        findings.sort(key=lambda item: (item["repository"], item["path"], item["line"], item["marker"]))
        repo_stats.sort(key=lambda item: item["repository"])
        failures.sort(key=lambda item: item["repository"])
    finally:
        if owned_temp is not None: owned_temp.cleanup()
    counts={}
    for item in findings: counts[item["category"]]=counts.get(item["category"],0)+1
    return {
      "schema":"dreamco.buddy.portfolio_source_scan.v1",
      "generated_at":report.get("generated_at"),
      "repositories_discovered":report.get("coverage",{}).get("repositories_discovered",len(repos)),
      "repositories_attempted":len(repos),
      "repositories_scanned":len(repos)-(len(failures)-metadata_blocked_count),
      "repositories_blocked":len(failures),
      "expected_repository_gaps":len(expected_gaps),
      "expected_repository_gaps_details":expected_gaps,
      "coverage_complete":not failures and not any(row.get("findings_capped") or row.get("oversized_files_skipped") or row.get("symlink_files_skipped") or row.get("unreadable_files_skipped") for row in repo_stats) and report.get("coverage",{}).get("complete") is True,
      "file_scan_totals":{key:sum(int(row.get(key,0) or 0) for row in repo_stats) for key in
        ("tracked_files","eligible_text_files","files_scanned","generated_files_excluded","oversized_files_skipped","symlink_files_skipped","unreadable_files_skipped")},
      "repository_file_scan_stats":repo_stats,
      "findings_capped_repositories":[row["repository"] for row in repo_stats if row.get("findings_capped")],
      "repositories_with_excluded_or_unreadable_source_files":[row["repository"] for row in repo_stats if row.get("oversized_files_skipped") or row.get("symlink_files_skipped") or row.get("unreadable_files_skipped")],
      "summary":{"finding_count":len(findings),"by_category":dict(sorted(counts.items())),
        "high_unfinished_production_count":sum(x["category"]=="unfinished_production_implementation" for x in findings),
        "demo_or_mock_count":sum(x["category"]=="demo_or_mock_implementation" for x in findings),
        "informational_fixture_count":sum(x["severity"]=="info" for x in findings)},
      "findings":findings,"blocked_repositories":failures,
      "truth_boundary":"Static marker matches are triage candidates, not confirmed defects. Tests, exercises, abstract contracts, mocks, and external blockers are classified separately. No code was executed."
    }


def render_markdown(scan:dict[str,Any])->str:
    summary=scan["summary"]
    lines=["# DreamCo Portfolio Source Findings","",
      f"- Repositories scanned: {scan['repositories_scanned']}/{scan['repositories_discovered']}",
      f"- Tracked files: {scan['file_scan_totals']['tracked_files']}",
      f"- Eligible text files scanned: {scan['file_scan_totals']['files_scanned']}/{scan['file_scan_totals']['eligible_text_files']}",
      f"- Generated files excluded: {scan['file_scan_totals']['generated_files_excluded']}",
      f"- Oversized files skipped: {scan['file_scan_totals']['oversized_files_skipped']}",
      f"- Unreadable files skipped: {scan['file_scan_totals']['unreadable_files_skipped']}",
      f"- Coverage complete: {scan['coverage_complete']}",
      f"- Static findings: {summary['finding_count']}",
      f"- Unfinished production candidates: {summary['high_unfinished_production_count']}",
      f"- Demo/mock candidates: {summary['demo_or_mock_count']}",
      f"- Informational fixtures/exercises/contracts: {summary['informational_fixture_count']}",
      "","## Findings",""]
    for item in sorted(scan["findings"],key=lambda x:(0 if x["severity"]=="high" else 1 if x["severity"]=="medium" else 2,x["repository"],x["path"],x["line"])):
        lines.append(f"- [{item['repository']}:{item['path']}:{item['line']}]({item['source_url']}) — {item['category']} / {item['severity']} / {item['marker']}")
    lines.extend(["","## Blocked repositories",""])
    for item in scan["blocked_repositories"]:
        lines.append(f"- {item['repository']}: {item['reason']}")
    lines.extend(["","## Expected specialist repository gaps",""])
    for item in scan.get("expected_repository_gaps_details",[]):
        lines.append(f"- [{item.get('repository')}]({item.get('source_url')}) — {item.get('group')} / {item.get('status')}")
    lines.extend(["","## Interpretation","",
      "Static marker matches are candidates, not confirmed defects. Abstract contracts, learner exercises, and test fixtures are retained as informational records. Demo/mocks must remain out of production paths. Unfinished production candidates require reproduction, ownership review, and a regression test. Generated files are excluded from source marker scanning and reported separately. Files over the 1 MiB limit or unreadable files are counted as skipped. No repository code was executed.",""])
    return "\n".join(lines)


def merge_bootcamp_queue(queue:dict[str,Any],scan:dict[str,Any])->dict[str,Any]:
    if queue.get("schema")!="dreamco.buddy.portfolio_bootcamp_queue.v1":
        raise ValueError("unsupported Bootcamp queue schema")
    tasks=list(queue.get("tasks",[]))
    seen={x.get("task_id") for x in tasks if isinstance(x,dict)}
    for item in scan["findings"]:
        identity=re.sub(r"[^a-z0-9]+","-",f"{item['repository']}-{item['path']}-{item['line']}-{item['marker']}".lower()).strip("-")
        task_id="source-"+identity
        if task_id in seen: continue
        seen.add(task_id)
        tasks.append({"task_id":task_id,"task_type":"source_code_marker_review","repository":item["repository"],
          "source_url":item["source_url"],"source_title":f"{item['marker']} in {item['path']}:{item['line']}",
          "failure_family":"quality" if item["severity"]!="info" else "traceability",
          "severity":item["severity"],"priority":"P2" if item["severity"]=="high" else "P3",
          "training_eligible":False,"rights_status":"REVIEW_REQUIRED",
          "learning_objective":f"Classify {item['marker']} as intentional fixture, abstract contract, external blocker, or unfinished production work; then prove the disposition.",
          "status":"queued_for_buddy_bootcamp_triage"})
    return {"schema":"dreamco.buddy.portfolio_bootcamp_queue.v1","tasks":tasks}


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--portfolio-report",type=Path,default=Path("reports/dreamco-portfolio-scan.json"))
    p.add_argument("--queue",type=Path,default=Path("reports/buddy-portfolio-bootcamp-queue.json"))
    p.add_argument("--out",type=Path,default=Path("reports/dreamco-portfolio-source-scan.json"))
    p.add_argument("--out-markdown",type=Path,default=Path("reports/DREAMCO_PORTFOLIO_SOURCE_FINDINGS.md"))
    p.add_argument("--out-queue",type=Path,default=Path("reports/buddy-portfolio-bootcamp-queue.json"))
    a=p.parse_args()
    report=json.loads(a.portfolio_report.read_text(encoding="utf-8"))
    scan=scan_portfolio(report)
    queue=json.loads(a.queue.read_text(encoding="utf-8"))
    merged=merge_bootcamp_queue(queue,scan)
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(scan,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    a.out_markdown.parent.mkdir(parents=True,exist_ok=True); a.out_markdown.write_text(render_markdown(scan),encoding="utf-8")
    a.out_queue.parent.mkdir(parents=True,exist_ok=True); a.out_queue.write_text(json.dumps(merged,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"coverage_complete":scan["coverage_complete"],"summary":scan["summary"],"blocked_repositories":scan["repositories_blocked"]},indent=2))
    return 0 if scan["coverage_complete"] else 2

if __name__=="__main__": raise SystemExit(main())
