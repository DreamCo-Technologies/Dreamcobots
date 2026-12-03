"""Budget-aware, provider-neutral GPU job planning. This module only plans; it never provisions or spends."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from typing import Any

def plan_job(job: dict[str, Any], offers: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(job.get("authorization_reference"),str) or not job["authorization_reference"].strip():
        raise PermissionError("a non-empty approved run authorization reference is required")
    required=("job_id","division_id","estimated_hours","min_vram_gb","budget_usd","max_cost_usd","max_runtime_hours")
    missing=[key for key in required if job.get(key) in (None,"")]
    if missing: raise ValueError(f"job is missing required fields: {', '.join(missing)}")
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


MAX_PARALLEL_JOBS = 20


def plan_queue(
    jobs: list[dict[str, Any]],
    offers: list[dict[str, Any]],
    max_parallel_jobs: int = MAX_PARALLEL_JOBS,
) -> dict[str, Any]:
    """Plan a queue with at most 20 concurrent jobs; never dispatch or spend."""
    if isinstance(max_parallel_jobs, bool) or not isinstance(max_parallel_jobs, int) or not 1 <= max_parallel_jobs <= MAX_PARALLEL_JOBS:
        raise ValueError(f"max_parallel_jobs must be an integer between 1 and {MAX_PARALLEL_JOBS}")
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("jobs must be a non-empty array")
    lanes = []
    for offer in offers:
        try:
            slots = max(0, int(offer.get("slots", 1)))
            hourly = float(offer["hourly_usd"])
            vram = float(offer["vram_gb"])
            throughput = float(offer.get("relative_throughput", 1))
        except (KeyError, TypeError, ValueError):
            continue
        if offer.get("available") is not True or slots < 1 or min(hourly, vram, throughput) <= 0:
            continue
        for slot in range(slots):
            if len(lanes) >= max_parallel_jobs:
                break
            lanes.append({"offer": offer, "slot": slot, "busy_until_hours": 0.0})
        if len(lanes) >= max_parallel_jobs:
            break
    if not lanes:
        raise RuntimeError("no available GPU worker slots were supplied")
    ordered = sorted(
        jobs,
        key=lambda job: (
            -int(job.get("priority", 0)),
            float(job.get("deadline_hours", float("inf"))),
            str(job.get("job_id", "")),
        ),
    )
    scheduled, unscheduled = [], []
    for job in ordered:
        # Reuse the single-job validator for required fields and authorization.
        try:
            plan_job(job, offers)
        except RuntimeError:
            unscheduled.append({"job_id": str(job.get("job_id", "")), "reason": "no offer meets the per-job VRAM, runtime, and budget caps"})
            continue
        hours = float(job["estimated_hours"])
        budget = min(float(job["budget_usd"]), float(job["max_cost_usd"]))
        cap = float(job["max_runtime_hours"])
        min_vram = float(job["min_vram_gb"])
        options = []
        for lane in lanes:
            offer = lane["offer"]
            vram = float(offer["vram_gb"])
            hourly = float(offer["hourly_usd"])
            throughput = float(offer.get("relative_throughput", 1))
            duration = hours / throughput
            start = lane["busy_until_hours"]
            finish = start + duration
            cost = duration * hourly
            deadline = float(job.get("deadline_hours", float("inf")))
            if vram < min_vram or duration > cap or cost > budget or finish > deadline:
                continue
            options.append((cost, finish, lane, duration, start))
        if not options:
            unscheduled.append({"job_id": str(job["job_id"]), "reason": "no worker slot meets VRAM, runtime, cost, and deadline constraints"})
            continue
        cost, finish, lane, duration, start = min(options, key=lambda item: (item[0], item[1], str(item[2]["offer"].get("instance_type", ""))))
        lane["busy_until_hours"] = finish
        offer = lane["offer"]
        scheduled.append({
            "job_id": str(job["job_id"]),
            "division_id": int(job["division_id"]),
            "priority": int(job.get("priority", 0)),
            "worker": {
                "provider": str(offer.get("provider", "unspecified")),
                "instance_type": str(offer.get("instance_type", "unspecified")),
                "runner_label": str(offer.get("runner_label", offer.get("instance_type", "gpu"))),
                "slot": lane["slot"],
                "hourly_usd": float(offer["hourly_usd"]),
                "vram_gb": float(offer["vram_gb"]),
            },
            "start_after_hours": round(start, 4),
            "estimated_duration_hours": round(duration, 4),
            "estimated_finish_hours": round(finish, 4),
            "estimated_cost_usd": round(cost, 4),
            "authorization_reference": str(job["authorization_reference"]).strip(),
        })
    events = []
    for item in scheduled:
        events.append((float(item["start_after_hours"]), 1))
        events.append((float(item["estimated_finish_hours"]), -1))
    active_jobs = peak_parallel_jobs = 0
    for _, delta in sorted(events, key=lambda event: (event[0], event[1])):
        active_jobs += delta
        peak_parallel_jobs = max(peak_parallel_jobs, active_jobs)

    return {
        "schema": "dreamco.foundry.gpu_queue_plan.v1",
        "max_parallel_jobs": max_parallel_jobs,
        "available_parallel_slots": len(lanes),
        "peak_parallel_jobs": peak_parallel_jobs,
        "scheduled_jobs": scheduled,
        "unscheduled_jobs": unscheduled,
        "estimated_total_cost_usd": round(sum(item["estimated_cost_usd"] for item in scheduled), 4),
        "provisioning_started": False,
        "training_started": False,
        "dispatch_status": "PLAN_ONLY_AWAITING_APPROVED_WORKERS",
    }

def main():
    p=argparse.ArgumentParser(description=__doc__); group=p.add_mutually_exclusive_group(required=True); group.add_argument("--job",type=Path); group.add_argument("--jobs",type=Path); p.add_argument("--offers",type=Path,required=True); p.add_argument("--output",type=Path,required=True); p.add_argument("--max-parallel-jobs",type=int,default=MAX_PARALLEL_JOBS); a=p.parse_args()
    offers=json.loads(a.offers.read_text())
    if not isinstance(offers,list): raise ValueError("offers file must contain a JSON array")
    if a.jobs:
        jobs=json.loads(a.jobs.read_text())
        result=plan_queue(jobs,offers,max_parallel_jobs=a.max_parallel_jobs)
    else:
        job=json.loads(a.job.read_text())
        result=plan_job(job,offers)
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,indent=2)+"\n"); print(json.dumps(result,sort_keys=True))
if __name__=="__main__": main()
