(() => {
"use strict";
const metrics=document.getElementById("cc-recovery-metrics"); if(!metrics)return;
const status=document.getElementById("cc-recovery-updated"), safety=document.getElementById("cc-recovery-safety");
const repos=document.getElementById("cc-recovery-repositories");
const labels=[["repository_count","Repositories"],["open_pull_requests","Open pull requests"],["branches","Branches inventoried"],["workflow_runs","Workflow runs"],["checks_failing","Failing checks"],["checks_pending","Pending checks"],["checks_unavailable","Unavailable check data"],["no_check_runs","No check runs"],["checks_completed_successfully_review_required","Checks passed · review required"],["coverage_errors","Inventory errors"],["merge_ready","Merge-ready (not inferred)"]];
function display(value){return value===null||value===undefined?"Unknown":Number(value).toLocaleString();}
function card(value,label){const item=document.createElement("article");item.className="cc-metric";const number=document.createElement("strong");number.textContent=display(value);const caption=document.createElement("span");caption.textContent=label;item.append(number,caption);return item;}
fetch("data/recovery/repository-recovery-status.json",{cache:"no-store"}).then(response=>{if(!response.ok)throw new Error("HTTP "+response.status);return response.json();}).then(data=>{
 if(data.schema!=="dreamco.buddy.repository_recovery.v1"||!data.summary)throw new Error("Unsupported recovery data schema");
 metrics.replaceChildren(...labels.map(([key,label])=>card(data.summary[key],label)));
 status.textContent="Snapshot: "+(data.generated_at?new Date(data.generated_at).toLocaleString():"timestamp unavailable")+" · "+(data.repositories||[]).length+" repository records";
 safety.textContent="Mode: "+data.mode+" · Mutations: "+(data.safety?.mutations_performed?"yes":"none")+" · "+(data.coverage_errors?.length||0)+" coverage errors. Unknown is not success; merge eligibility is not inferred.";
 safety.className="cc-status "+((data.coverage_errors||[]).length?"warn":"good");
 repos.replaceChildren();
 for(const item of data.repositories||[]){
  const line=document.createElement("div");
  line.textContent=item.name+" — open PRs: "+display(item.open_pr_count)+" · branches: "+display(item.branch_count)+" · workflow runs: "+display(item.workflow_run_count);
  repos.append(line);
 }
}).catch(error=>{metrics.replaceChildren(card(null,"Recovery snapshot unavailable"));status.textContent="No verified recovery snapshot: "+error.message;status.className="cc-status warn";safety.textContent="Metrics are unavailable, not zero. Run the authorized recovery inventory workflow.";safety.className="cc-status warn";repos.textContent="Per-repository counts unavailable.";});
})();
