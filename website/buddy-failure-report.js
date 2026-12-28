import { FailureReportSession, verifyFailureReportExport } from "./buddy-failure-report-contract.js";

const el = (id) => document.getElementById(id);
const form = el("report-form");
const preview = el("report-preview");
const panel = el("review-panel");
const status = el("report-status");
const exportButton = el("export-report");
const checkboxes = ["approve-text", "approve-diagnostics", "approve-history"];
let session = null;
let draft = null;
let revision = 0;
function invalidate(message) {
  revision++;
  session?.cancel();
  session = null;
  draft = null;
  preview.textContent = "";
  panel.hidden = true;
  for (const id of checkboxes) el(id).checked = false;
  exportButton.disabled = true;
  status.textContent = message;
}
function updateApproval() {
  exportButton.disabled = !(draft && session?.state === "drafted" && el("approve-text").checked &&
    (draft.report.evidence.diagnostics === null || el("approve-diagnostics").checked) &&
    (draft.report.evidence.history === null || el("approve-history").checked));
}
form.addEventListener("input", () => invalidate("Draft cleared. Create a new preview after your edits."));
form.addEventListener("change", () => invalidate("Draft cleared. Create a new preview after your edits."));
el("cancel-report").addEventListener("click", () => {
  form.reset();
  invalidate("Cancelled. Form and preview cleared. Nothing was sent.");
});
for (const id of checkboxes) el(id).addEventListener("change", updateApproval);
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  invalidate("Creating a local redacted preview…");
  const currentRevision = revision;
  const next = new FailureReportSession();
  const input = {};
  for (const name of ["title", "details", "area", "severity", "expectedBehavior", "actualBehavior",
    "reproductionSteps", "diagnostics", "history"]) input[name] = el(name).value;
  try {
    const result = await next.createDraft(input, {
      includeDiagnostics: el("include-diagnostics").checked,
      includeHistory: el("include-history").checked,
    });
    if (currentRevision !== revision) { next.cancel(); return; }
    session = next;
    draft = result;
    preview.textContent = JSON.stringify(result, null, 2); // Never HTML-inject user input.
    el("diagnostics-scope").hidden = result.report.evidence.diagnostics === null;
    el("history-scope").hidden = result.report.evidence.history === null;
    panel.hidden = false;
    status.textContent = "Preview ready. Nothing has been sent. Review and separately approve any selected private excerpts.";
    updateApproval();
  } catch (error) {
    next.cancel();
    if (currentRevision === revision) status.textContent = "Preview could not be created: " + (error?.name === "FailureReportError" ? error.message : "local_error");
  }
});
exportButton.addEventListener("click", async () => {
  if (!draft || !session) return;
  const currentRevision = revision;
  const currentSession = session;
  const fingerprint = draft.draftFingerprint;
  exportButton.disabled = true;
  try {
    currentSession.approve({ draftFingerprint: fingerprint, reportText: el("approve-text").checked,
      diagnostics: !el("diagnostics-scope").hidden && el("approve-diagnostics").checked,
      history: !el("history-scope").hidden && el("approve-history").checked });
    const artifact = await currentSession.prepareExport(fingerprint);
    await verifyFailureReportExport(artifact);
    if (currentRevision !== revision) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(artifact, null, 2) + "\n"], { type: "application/json" }));
    try {
      const link = document.createElement("a");
      link.href = url;
      link.download = artifact.reportId + ".json";
      document.body.append(link);
      link.click();
      link.remove();
    } finally { setTimeout(() => URL.revokeObjectURL(url), 1000); }
    form.reset();
    invalidate("Local report " + artifact.reportId + " prepared; download requested. Nothing was submitted to support.");
  } catch (error) {
    if (currentRevision === revision) invalidate("Local export not confirmed: " + (error?.name === "FailureReportError" ? error.message : "local_error"));
  }
});
