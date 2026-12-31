(() => {
"use strict";
const metrics=document.getElementById("cc-recovery-metrics"); if(!metrics)return;
const status=document.getElementById("cc-recovery-updated"), safety=document.getElementById("cc-recovery-safety");
const repos=document.getElementById("cc-recovery-repositories");
const modelMetrics=document.getElementById("cc-recovery-model-metrics"),modelStatus=document.getElementById("cc-recovery-model-status");
const businessMetrics=document.getElementById("cc-recovery-business-metrics"),businessStatus=document.getElementById("cc-recovery-business-status");
const labels=[["repository_count","Repositories"],["open_pull_requests","Open pull requests"],["branches","Branches inventoried"],["workflow_runs","Workflow runs"],["checks_failing","PRs with failing/other non-passing checks"],["checks_action_required","PRs requiring manual check action"],["checks_pending","PRs with pending checks"],["checks_unavailable","PRs with unavailable check data"],["no_check_runs","PRs without check runs"],["checks_completed_successfully_review_required","PRs with checks passed · review required"],["coverage_errors","Inventory errors"],["merge_ready","Merge-ready (not inferred)"]];
function display(value){return value===null||value===undefined?"Unknown":Number(value).toLocaleString();}
function card(value,label){const item=document.createElement("article");item.className="cc-metric";const number=document.createElement("strong");number.textContent=display(value);const caption=document.createElement("span");caption.textContent=label;item.append(number,caption);return item;}
fetch("data/recovery/repository-recovery-status.json",{cache:"no-store"}).then(response=>{if(!response.ok)throw new Error("HTTP "+response.status);return response.json();}).then(data=>{
 if(data.schema!=="dreamco.buddy.repository_recovery.v1"||!data.summary)throw new Error("Unsupported recovery data schema");
 metrics.replaceChildren(...labels.map(([key,label])=>card(data.summary[key],label)));
 status.textContent="Snapshot: "+(data.generated_at?new Date(data.generated_at).toLocaleString():"timestamp unavailable")+" · "+(data.repositories||[]).length+" repository records";
 safety.textContent="Mode: "+data.mode+" · Mutations: "+(data.safety?.mutations_performed?"yes":"none")+" · "+(data.coverage_errors?.length||0)+" coverage errors. Unknown is not success; merge eligibility is not inferred.";
 const manualActionCount=data.summary.checks_action_required;
 safety.textContent+=manualActionCount===null||manualActionCount===undefined
  ?" Manual check action count is unknown in this snapshot."
  :manualActionCount>0?" Manual check action is required; affected PRs are not merge-ready.":"";
 safety.className="cc-status "+((data.coverage_errors||[]).length||manualActionCount===null||manualActionCount===undefined||manualActionCount>0?"warn":"good");
 const model=data.model_evidence;
 if(modelMetrics){
  const modelLabels=[
   ["masterbot_targets","MasterBots"],
   ["domain_targets","Domain models"],
   ["total_independent_targets","Independent targets"],
   ["specified_not_trained","Specified, not trained"],
   ["planned_artifact_roots_not_created","Planned artifact roots"],
   ["training_receipt_paths_declared","Receipt paths declared"],
   ["trained_weight_artifacts","Trained weight artifacts"],
   ["production_ready_divisions","Production-ready divisions"],
   ["global_gates_passed","Passed global gates"],
   ["global_gates_total","Global gates total"],
   ["connection_evidence_records","Connection evidence records"],
   ["runtime_verified_connections","Runtime-verified integrations"],
   ["sandbox_verified_connections","Sandbox-verified integrations"]
  ];
  modelMetrics.replaceChildren(...modelLabels.map(([key,label])=>card(model?model[key]:null,label)));
 }
 if(modelStatus){
  modelStatus.textContent=model
   ? "Architecture: "+(model.architecture_decision_status||"unknown")+" · Owner-approved MasterBot target: "+display(model.owner_approved_masterbot_parameter_target)+" (PR #"+display(model.architecture_approval_pr_number)+" "+(model.architecture_approval_pr_state||"unknown")+") · Main registry target: "+JSON.stringify(model.masterbot_parameter_targets||{})+" · Domain target: "+JSON.stringify(model.domain_parameter_targets||{})+" · Training authorized: "+(model.architecture_approval_training_authorized?"yes":"no")+" · Registry conflict: "+(model.architecture_registry_conflict?"yes":"no")+". "+(model.truth_rule||"")
   : "Model evidence unavailable; no training or readiness claims are inferred.";
  modelStatus.className="cc-status "+(model&&model.architecture_registry_conflict?"warn":"");
 }
 const business=data.business_evidence;
 if(businessMetrics){
  const businessLabels=[
   ["profiles_routed","Profiles routed"],
   ["revenue_readiness_bot_count","Revenue readiness bots"],
   ["live_enabled_revenue_bots","Live-enabled revenue bots"],
   ["referenced_resource_hosts","Resource hosts referenced"],
   ["verified_live_resource_hosts","Live resource hosts verified"],
   ["model_benchmark_targets","Model benchmark targets"],
   ["production_ready_divisions","Production-ready divisions"]
  ];
  businessMetrics.replaceChildren(...businessLabels.map(([key,label])=>card(business?business[key]:null,label)));
 }
 if(businessStatus){
  businessStatus.textContent=business
   ? "Revenue states: "+JSON.stringify(business.revenue_state_counts||{})+" · Events: "+(business.event_runtime_status||"unknown")+" · "+(business.truth_rule||"")
   : "Business/revenue evidence unavailable; no live-revenue claims are inferred.";
  businessStatus.className="cc-status warn";
 }
 repos.replaceChildren();
 for(const item of data.repositories||[]){
  const line=document.createElement("div");
  line.textContent=item.name+" — open PRs: "+display(item.open_pr_count)+" · branches: "+display(item.branch_count)+" · workflow runs: "+display(item.workflow_run_count);
  repos.append(line);
 }
}).catch(error=>{metrics.replaceChildren(card(null,"Recovery snapshot unavailable"));status.textContent="No verified recovery snapshot: "+error.message;status.className="cc-status warn";safety.textContent="Metrics are unavailable, not zero. Run the authorized recovery inventory workflow.";safety.className="cc-status warn";repos.textContent="Per-repository counts unavailable.";});
})();
