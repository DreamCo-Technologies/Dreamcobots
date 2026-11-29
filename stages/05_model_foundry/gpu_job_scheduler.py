"""Budget-aware, provider-neutral GPU job planning. This module only plans; it never provisions or spends."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

def plan_job(job: dict[str, Any], offers: list[dict[str, Any]]) -> dict[str, Any]:
    required=("job_id","division_id","estimated_hours","min_vram_gb","budget_usd","max_cost_usd","max_runtime_hours","authorization_reference")
    missing=[key for key in required if job.get(key) in (None,"")]
    if missing: raise ValueError(f"job is missing required fields: {', '.join(missing)}")
    if not isinstance(job["authorization_reference"],str) or not job["authorization_reference"].strip():
        raise PermissionError("a non-empty approved run authorization reference is required")
    hours,budget,cap,vram=map(float,(job["estimated_hours"],min(float(job["budget_usd"]),float(job["max_cost_usd"])),job["max_runtime_hours"],job["min_vram_gb"]))
    if min(hours,budget,cap,vram)<=0: raise ValueError("hours, budgets, runtime cap, and VRAM must be positive")
    if hours>cap: raise PermissionError("estimated runtime exceeds the job's maximum runtime")
    feasible=[]
    for offer in offers:
        try: hourly,capacity,throughput=float(offer["hourly_usd"]),float(offer["vram_gb"]),float(offer.get("relative_throughput",1))
        except (KeyError,TypeError,ValueError): continue
        if offer.get("available") is not True or min(hourly,throughput)<=0 or capacity<vram: continue
        effective=hours/throughput; cost=effective*hourly
        if effective<=cap and cost<=budget:
            feasible.append({"provider":str(offer.get("provider","unspecified")),"instance_type":str(offer.get("instance_type","unspecified")),"hourly_usd":hourly,"vram_gb":capacity,"relative_throughput":throughput,"estimated_hours":round(effective,4),"estimated_cost_usd":round(cost,4)})
    if not feasible: raise RuntimeError("no available GPU offer satisfies VRAM, runtime, and cost caps")
    selected=min(feasible,key=lambda x:(x["estimated_cost_usd"],x["estimated_hours"]))
    return {"schema":"dreamco.foundry.gpu_dispatch_plan.v1","job_id":str(job["job_id"]),"division_id":int(job["division_id"]),"authorization_reference":job["authorization_reference"].strip(),"selected_worker":selected,"budget_cap_usd":round(budget,4),"max_runtime_hours":cap,"provisioning_started":False,"training_started":False,"dispatch_status":"PLAN_ONLY_AWAITING_APPROVED_WORKER"}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--job",type=Path,required=True); p.add_argument("--offers",type=Path,required=True); p.add_argument("--output",type=Path,required=True); a=p.parse_args()
    job=json.loads(a.job.read_text()); offers=json.loads(a.offers.read_text())
    if not isinstance(offers,list): raise ValueError("offers file must contain a JSON array")
    result=plan_job(job,offers); a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,indent=2)+"\\n"); print(json.dumps(result,sort_keys=True))
if __name__=="__main__": main()
