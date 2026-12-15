"""Render source-linked, per-target training readiness from canonical registries and mastery plan."""
from __future__ import annotations
import argparse, json
from collections import Counter
from pathlib import Path

def _artifact_path(row:dict, key:str)->str:
    artifacts=row.get("artifacts",{}) if isinstance(row.get("artifacts"),dict) else {}
    root=str(artifacts.get("root","")).strip("/")
    value=str(artifacts.get(key,"")).strip("/")
    return f"{root}/{value}" if root and value else value

def _present(root:Path, path:str)->bool:
    if not path: return False
    candidate=Path(path)
    if not candidate.is_absolute(): candidate=root/candidate
    try: return candidate.is_file() and candidate.stat().st_size>0
    except OSError: return False

def build_report(root:Path, queue_path:Path, fleet_path:Path, domain_path:Path, distillation_path:Path|None=None)->dict:
    queue=json.loads(queue_path.read_text(encoding="utf-8"))
    fleet=json.loads(fleet_path.read_text(encoding="utf-8"))
    domains=json.loads(domain_path.read_text(encoding="utf-8"))
    master_rows=fleet.get("masterbot_models",[])
    domain_rows=domains.get("domains",[])
    if len(master_rows)!=65 or len(domain_rows)!=55 or fleet.get("canonical_model_count")!=120 or domains.get("canonical_count")!=55:
        raise ValueError("Training readiness requires the canonical 65+55 registry population.")
    if queue.get("schema")!="dreamco.division_mastery_queue.v1" or queue.get("expected_divisions")!=65:
        raise ValueError("Mastery orchestrator output is missing or has an unsupported schema.")
    master_caps={str(lane.get("division_name")):lane.get("capability_evidence",{}) for lane in queue.get("lanes",[])}
    domain_caps={str(row.get("domain_name")):row for row in queue.get("domain_capability_evidence",[])}
    measurement_by_id={}
    if distillation_path and distillation_path.is_file():
        daily=json.loads(distillation_path.read_text(encoding="utf-8"))
        measurement_by_id={str(row.get("model_id")):row.get("measurements",{}) for row in daily.get("models",[])}
    records=[]
    for kind,rows,caps in (("masterbot",master_rows,master_caps),("domain",domain_rows,domain_caps)):
        for row in rows:
            name=row.get("masterbot_name") if kind=="masterbot" else row.get("domain_name")
            model_id=row.get("model_id")
            cap=caps.get(str(name),{})
            resource=cap.get("resource",{}) if isinstance(cap.get("resource"),dict) else {}
            runtime=cap.get("runtime_route",{}) if isinstance(cap.get("runtime_route"),dict) else {}
            task_runner=cap.get("task_runner",{}) if isinstance(cap.get("task_runner"),dict) else {}
            tests=cap.get("tests",{}) if isinstance(cap.get("tests"),dict) else {}
            benchmark=cap.get("benchmark",{}) if isinstance(cap.get("benchmark"),dict) else {}
            if kind=="domain":
                runtime_status=cap.get("runtime_route_status","NOT_VERIFIED")
                runner_status=cap.get("capability_specific_task_runner_status","NOT_REGISTERED")
                test_status=cap.get("domain_specific_test_status","NOT_MAPPED")
                benchmark_status=cap.get("benchmark_status","NOT_MEASURED")
                mastery=cap.get("mastery_status","NOT_CLAIMED")
            else:
                runtime_status=runtime.get("status","NOT_VERIFIED")
                runner_status=task_runner.get("status","NOT_REGISTERED")
                test_status=tests.get("domain_specific_status","NOT_MAPPED")
                benchmark_status=benchmark.get("result_status","NOT_MEASURED")
                mastery=cap.get("mastery_status","NOT_CLAIMED")
            paths={key:_artifact_path(row,key) for key in ("weights","tokenizer","training_receipt","private_holdout")}
            present={key:_present(root,path) for key,path in paths.items()}
            license_status=str(row.get("base_model_license_status") or row.get("model_license_status") or "UNKNOWN")
            training_status=str(row.get("training_status") or "UNKNOWN")
            model_status=str(row.get("model_status") or "UNKNOWN")
            blockers=[]
            if model_status!="TRAINED_VERIFIED" or training_status not in {"TRAINED_VERIFIED","COMPLETED"}:
                blockers.append("No registry-verified completed training status.")
            if not present["weights"]: blockers.append("Full-weight checkpoint file missing or empty.")
            if not present["tokenizer"]: blockers.append("Division-owned tokenizer artifact missing or empty.")
            if not present["training_receipt"]: blockers.append("Immutable training receipt missing or empty.")
            if not present["private_holdout"]: blockers.append("Separate private holdout artifact missing or empty.")
            if resource.get("dataset_training_approved") is not True:
                blockers.append("Rights-cleared dataset training approval not verified.")
            if runtime.get("training_execution_enabled") is not True and kind=="masterbot":
                blockers.append("Runtime does not authorize training execution.")
            if kind=="domain" and ("not_verified" in runtime_status or not runtime_status.endswith("verified")):
                blockers.append("Domain runtime route is not verified.")
            if license_status!="VERIFIED": blockers.append("Base-model license is not verified.")
            if runner_status not in {"registered","verified","implemented"}:
                blockers.append("Capability-specific training/task runner is not verified.")
            if test_status not in {"passed","verified"}:
                blockers.append("Domain-specific test path/result is not verified.")
            if benchmark_status not in {"passed","verified","completed"}:
                blockers.append("Independent benchmark/holdout result is not verified.")
            measurements=measurement_by_id.get(str(model_id),{})
            daily_status={category:measurements.get(category,{}).get("status","UNKNOWN_REPORT_NOT_AVAILABLE" if not distillation_path or not distillation_path.is_file() else "UNKNOWN_NO_MODEL_ROW") for category in
                ("study_learning_completed","coding_exercise_completed","full_weight_update_completed","image_distillation_completed")}
            if daily_status["full_weight_update_completed"]!="passed":
                blockers.append("No signed full-weight update pass is recorded for this target in the current daily distillation report.")
            ticket_path=str(row.get("run_ticket_path") or "")
            compute_approval=str(row.get("compute_approval_id") or "")
            if not ticket_path or not _present(root,ticket_path):
                blockers.append("Per-target signed training run ticket is missing.")
            if not compute_approval:
                blockers.append("Explicit per-target compute approval is missing.")
            ready=not blockers
            weight_verified=(daily_status["full_weight_update_completed"]=="passed" and present["weights"] and present["training_receipt"] and model_status=="TRAINED_VERIFIED" and training_status in {"TRAINED_VERIFIED","COMPLETED"})
            records.append({
                "model_id":model_id,"name":name,"model_class":kind,
                "parameter_count_target":row.get("parameter_count_target"),
                "model_status":model_status,"training_status":training_status,
                "training_readiness":"READY_FOR_SEPARATE_TICKETED_EXECUTION" if ready else "BLOCKED_PRECONDITIONS",
                "execution_authorized":False,"weights_trained_verified":weight_verified,
                "daily_measurement_status":daily_status,
                "artifact_paths":paths,"artifact_presence":present,
                "dataset_training_approved":resource.get("dataset_training_approved") is True,
                "resource_readiness":resource.get("readiness_status","UNKNOWN"),
                "runtime_status":runtime_status,"task_runner_status":runner_status,
                "domain_test_status":test_status,"benchmark_status":benchmark_status,
                "base_model_license_status":license_status,"mastery_status":mastery,
                "blockers":blockers,
                "registry_source":f"config/model-fleet-120-registry.json" if kind=="masterbot" else "config/domain-55-training-registry.json",
                "capability_source":"tools/dreamco_division_mastery_orchestrator.py",
                "source_urls":[
                    f"https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/{'config/model-fleet-120-registry.json' if kind=='masterbot' else 'config/domain-55-training-registry.json'}",
                    "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/tools/dreamco_division_mastery_orchestrator.py",
                    "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/docs/DREAMCO_APPROVED_TRAINING_EXECUTION.md",
                ]
            })
    if len(records)!=120 or len({r["model_id"] for r in records})!=120:
        raise ValueError("Training readiness report must retain 120 unique independent model IDs.")
    statuses=Counter(row["training_readiness"] for row in records)
    classes=Counter(row["model_class"] for row in records)
    return {
      "schema":"dreamco.buddy.training_readiness_120.v1",
      "status":"READINESS_INVENTORY_ONLY_NO_TRAINING_EXECUTED",
      "target_count":120,"masterbot_count":classes["masterbot"],"domain_count":classes["domain"],
      "ready_for_ticketed_execution":statuses["READY_FOR_SEPARATE_TICKETED_EXECUTION"],
      "blocked_preconditions":statuses["BLOCKED_PRECONDITIONS"],
      "weights_trained_verified":sum(r["weights_trained_verified"] for r in records),
      "daily_measurement_status_counts":{category:dict(Counter(r["daily_measurement_status"][category] for r in records)) for category in
        ("study_learning_completed","coding_exercise_completed","full_weight_update_completed","image_distillation_completed")},
      "execution_authorized":False,"automatic_training":False,
      "mastery_orchestrator_summary":queue.get("capability_evidence_summary",{}),
      "source_hashes":queue.get("capability_evidence_source_hashes",{}),
      "records":records,
      "truth_boundary":"This is a readiness and blocker inventory. It does not execute training, prove weights, or grant compute approval."
    }

def render_markdown(report:dict)->str:
    lines=["# Buddy 120-Target Training Readiness","",
      f"- Status: {report['status']}",
      f"- Independent model targets: {report['target_count']} (MasterBots {report['masterbot_count']}; domain models {report['domain_count']})",
      f"- Ready for separate ticketed execution: {report['ready_for_ticketed_execution']}/120",
      f"- Blocked preconditions: {report['blocked_preconditions']}/120",
      f"- Weights trained and verified by signed daily evidence plus artifacts: {report['weights_trained_verified']}/120",
      "- Automatic training: disabled; this report does not authorize compute or execution.",
      "","## Daily measurement status counts",""]
    for category,counts in report["daily_measurement_status_counts"].items():
        lines.append(f"- {category}: " + ", ".join(f"{status}={count}" for status,count in sorted(counts.items())))
    lines.extend(["","## Per-target status","","| Model ID | Target | Class | Model status | Training status | Readiness | Study | Coding | Weight update | Image | Weights file | Tokenizer file | Training receipt | Holdout | Dataset rights | Runtime | Benchmark | Mastery |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"])
    for r in report["records"]:
        a=r["artifact_presence"]
        m=r["daily_measurement_status"]
        lines.append(f"| {r['model_id']} | {r['name']} | {r['model_class']} | {r['model_status']} | {r['training_status']} | {r['training_readiness']} | {m['study_learning_completed']} | {m['coding_exercise_completed']} | {m['full_weight_update_completed']} | {m['image_distillation_completed']} | {a['weights']} | {a['tokenizer']} | {a['training_receipt']} | {a['private_holdout']} | {r['dataset_training_approved']} | {r['runtime_status']} | {r['benchmark_status']} | {r['mastery_status']} |")
    lines.extend(["","## Blockers by target",""])
    for r in report["records"]:
        lines.append(f"### {r['name']} ({r['model_id']})")
        lines.extend(f"- {item}" for item in r["blockers"])
        lines.append("- Sources: " + " · ".join(f"[{i+1}]({url})" for i,url in enumerate(r["source_urls"])))
        lines.append("")
    lines.extend(["## Source hashes",""])
    lines.extend(f"- {name}: {digest}" for name,digest in sorted(report["source_hashes"].items()))
    lines.extend(["","## Truth boundary","",report["truth_boundary"],""])
    return "\n".join(lines)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--queue",type=Path,default=Path("artifacts/division-mastery/division-mastery-queue.json"))
    p.add_argument("--fleet",type=Path,default=Path("config/model-fleet-120-registry.json"))
    p.add_argument("--domains",type=Path,default=Path("config/domain-55-training-registry.json"))
    p.add_argument("--distillation-report",type=Path,default=Path("artifacts/daily-distillation-report.json"))
    p.add_argument("--out-json",type=Path,default=Path("reports/buddy-120-training-readiness.json"))
    p.add_argument("--out-markdown",type=Path,default=Path("reports/BUDDY_120_TRAINING_READINESS.md"))
    a=p.parse_args()
    report=build_report(Path.cwd(),a.queue,a.fleet,a.domains,a.distillation_report)
    a.out_json.parent.mkdir(parents=True,exist_ok=True)
    a.out_json.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    a.out_markdown.parent.mkdir(parents=True,exist_ok=True)
    a.out_markdown.write_text(render_markdown(report),encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("target_count","ready_for_ticketed_execution","blocked_preconditions","weights_trained_verified")},indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
