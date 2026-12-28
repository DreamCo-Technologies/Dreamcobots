"""Cost-aware queue planner for approved DreamCo GPU training jobs.

This module never provisions a cloud resource or spends money. It estimates costs,
applies hard ceilings, and emits a signed-run-ticket-ready queue plan for a separately
provisioned self-hosted GPU worker.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
from typing import Any

PROVIDERS = {
    "runpod": {"gpu_hour_usd": 0.69, "storage_gb_month_usd": 0.10, "worker_label": "dreamco-gpu"},
    "vast": {"gpu_hour_usd": 0.55, "storage_gb_month_usd": 0.10, "worker_label": "dreamco-gpu"},
    "lambda": {"gpu_hour_usd": 1.10, "storage_gb_month_usd": 0.20, "worker_label": "dreamco-gpu"},
    "self_hosted": {"gpu_hour_usd": 0.0, "storage_gb_month_usd": 0.0, "worker_label": "dreamco-gpu"},
}
PRIORITY = {"release_blocker": 100, "division_launch": 80, "course": 60, "research": 30}

def estimate_job(job: dict[str, Any], provider: str) -> dict[str, Any]:
    if provider not in PROVIDERS: raise ValueError(f"unknown provider: {provider}")
    hours=float(job.get("estimated_gpu_hours", 0))
    if not math.isfinite(hours) or hours <= 0: raise ValueError("estimated_gpu_hours must be positive")
    disk=float(job.get("storage_gb", 0)); days=float(job.get("storage_days", 0))
    if not math.isfinite(disk) or not math.isfinite(days) or min(disk, days) < 0: raise ValueError("storage estimates must be finite and non-negative")
    rate=PROVIDERS[provider]["gpu_hour_usd"]
    storage=PROVIDERS[provider]["storage_gb_month_usd"]*disk*days/30
    subtotal=hours*rate+storage
    contingency=float(job.get("contingency_fraction", .15))
    if not 0 <= contingency <= .5: raise ValueError("contingency_fraction must be between 0 and 0.5")
    return {"provider":provider,"estimated_gpu_hours":hours,"gpu_rate_usd_per_hour":rate,
            "storage_estimate_usd":round(storage,4),"subtotal_usd":round(subtotal,4),
            "contingency_usd":round(subtotal*contingency,4),
            "estimated_total_usd":round(subtotal*(1+contingency),4)}

def plan_queue(jobs: list[dict[str,Any]], *, provider: str, budget_usd: float,
               max_parallel: int=1) -> dict[str,Any]:
    if not math.isfinite(budget_usd) or budget_usd < 0: raise ValueError("budget_usd must be non-negative")
    if not 1 <= max_parallel <= 32: raise ValueError("max_parallel must be between 1 and 32")
    seen=set(); planned=[]; blocked=[]
    for job in jobs:
        jid=str(job.get("job_id","")).strip()
        if not jid or jid in seen: raise ValueError("job_id values must be unique and non-empty")
        seen.add(jid)
        if job.get("authorization_status") != "SIGNED_APPROVED" or not job.get("run_ticket"):
            blocked.append({"job_id":jid,"reason":"missing signed approval status or run ticket"}); continue
        if job.get("rights_status") != "VERIFIED" or not job.get("dataset_manifest_sha256"):
            blocked.append({"job_id":jid,"reason":"rights or signed dataset manifest not verified"}); continue
        estimate=estimate_job(job,provider)
        ceiling=float(job.get("max_cost_usd",-1))
        if not math.isfinite(ceiling) or ceiling < 0 or estimate["estimated_total_usd"] > ceiling:
            blocked.append({"job_id":jid,"reason":"estimated cost exceeds job ceiling","estimate":estimate,"job_ceiling_usd":ceiling}); continue
        planned.append({**job,"priority_score":PRIORITY.get(job.get("class"),10), "estimate":estimate})
    planned.sort(key=lambda x:(-x["priority_score"],x.get("created_at",""),x["job_id"]))
    selected=[]; total=0
    for job in planned:
        cost=job["estimate"]["estimated_total_usd"]
        if total+cost > budget_usd:
            blocked.append({"job_id":job["job_id"],"reason":"queue budget would be exceeded","estimate":job["estimate"]})
        else:
            selected.append(job); total+=cost
    return {"schema":"dreamco.gpu_queue_plan.v1","status":"PLANNED_NOT_DISPATCHED",
            "provider":provider,"budget_usd":budget_usd,"reserved_estimate_usd":round(total,4),
            "remaining_budget_usd":round(budget_usd-total,4),"max_parallel":max_parallel,
            "worker_label":PROVIDERS[provider]["worker_label"],"selected":selected,"blocked":blocked,
            "truth_boundary":{"cloud_resources_provisioned":False,"jobs_dispatched":False,"money_spent":False}}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--jobs",type=Path,required=True); p.add_argument("--provider",choices=PROVIDERS,required=True); p.add_argument("--budget-usd",type=float,required=True); p.add_argument("--max-parallel",type=int,default=1); p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(); result=plan_queue(json.loads(a.jobs.read_text()),provider=a.provider,budget_usd=a.budget_usd,max_parallel=a.max_parallel)
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(result,indent=2)+"\\n")
    print(json.dumps({"status":result["status"],"selected":len(result["selected"]),"blocked":len(result["blocked"]),"estimate_usd":result["reserved_estimate_usd"]}))
if __name__=="__main__": main()
