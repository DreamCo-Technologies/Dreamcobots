"""Execute a preflight-passed course package on an explicitly approved GPU worker."""
from __future__ import annotations
import argparse,json,os,re,subprocess,sys,shutil
from pathlib import Path

def execute(package_path:Path, ticket:str, max_cost:float, approved:bool, output:Path)->dict:
    if not approved: raise PermissionError("explicit training_approved=true is required")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{2,127}",ticket.strip()): raise PermissionError("invalid or missing approved run ticket")
    if max_cost<0: raise ValueError("max_cost must be non-negative")
    package=json.loads(package_path.read_text(encoding="utf-8"))
    if package.get("status")!="PREFLIGHT_PASSED_READY_FOR_EXPLICIT_GPU_JOB_APPROVAL": raise PermissionError("course package must have a successful signed-manifest preflight")
    budget=package.get("compute_budget",{})
    if float(budget.get("max_cost_usd",-1))<0 or float(budget["max_cost_usd"])>max_cost: raise PermissionError("package cost ceiling exceeds the manually approved run ceiling")
    if float(budget.get("max_wall_hours",0))<=0: raise ValueError("package wall-clock limit is missing")
    import torch
    if not torch.cuda.is_available(): raise RuntimeError("registered worker has no available CUDA device")
    command=list(package.get("execution_command_template",[]))
    if not command or "<approved-run-ticket>" not in command: raise ValueError("package lacks the expected explicit execution command")
    if len(command)<4 or not Path(command[1]).as_posix().endswith("stages/05_model_foundry/train_weights.py"):
        raise ValueError("course package does not target the approved Foundry trainer")
    if not all(flag in command for flag in ("--execute","--authorize-weight-updates","--authorization-reference")):
        raise PermissionError("course package execution command is missing explicit weight-update authorization flags")
    command[0]=sys.executable
    command[1]=str(Path(__file__).resolve().parents[1]/"stages/05_model_foundry/train_weights.py")
    command=[ticket if item=="<approved-run-ticket>" else item for item in command]
    output.mkdir(parents=True,exist_ok=True)
    result=subprocess.run(command,capture_output=True,text=True,check=False,timeout=int(float(budget["max_wall_hours"])*3600))
    final_checkpoint=None
    checkpoint_copy=None
    if result.returncode==0:
        try:
            final_payload=json.loads([line for line in result.stdout.splitlines() if line.strip()][-1])
            final_checkpoint=final_payload.get("final_checkpoint")
            if final_checkpoint and Path(final_checkpoint).is_dir():
                checkpoint_copy=output/"checkpoint"
                shutil.copytree(final_checkpoint,checkpoint_copy,dirs_exist_ok=True)
        except (ValueError,IndexError,OSError):
            final_checkpoint=None
    summary={"schema":"dreamco.gpu_training_execution.v1","package_id":package.get("package_id"),"run_ticket":ticket,
             "final_checkpoint_path":str(final_checkpoint) if final_checkpoint else None,
             "downloadable_checkpoint_copy":str(checkpoint_copy) if checkpoint_copy else None,
             "returncode":result.returncode,"command":command,"stdout_tail":result.stdout[-12000:],
             "stderr_tail":result.stderr[-12000:],"training_process_started":True,"training_succeeded":result.returncode==0,"checkpoint_verification":"PENDING_INDEPENDENT_ARTIFACT_INSPECTION",
             "worker_cuda_device":torch.cuda.get_device_name(0),"approved_max_cost_usd":max_cost,
             "package_cost_ceiling_usd":budget["max_cost_usd"]}
    (output/"execution-summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    if result.returncode: raise RuntimeError("Foundry training failed; see execution-summary.json")
    return summary

def main():
    p=argparse.ArgumentParser(); p.add_argument("--package",type=Path,required=True); p.add_argument("--ticket-env",required=True); p.add_argument("--max-cost-env",required=True); p.add_argument("--approval-env",required=True); p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(); ticket=os.environ.get(a.ticket_env,""); max_cost=float(os.environ.get(a.max_cost_env,"-1")); approved=os.environ.get(a.approval_env,"").lower()=="true"
    result=execute(a.package,ticket,max_cost,approved,a.out); print(json.dumps({"returncode":result["returncode"],"training_process_started":result["training_process_started"],"training_succeeded":result["training_succeeded"]}))
if __name__=="__main__": main()
