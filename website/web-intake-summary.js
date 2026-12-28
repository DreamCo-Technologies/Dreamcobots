(() => {
  "use strict";
  const fileInput = document.getElementById("web-intake-summary-file");
  const status = document.getElementById("web-intake-summary-status");
  if (!fileInput || !status) return;
  const languageKeys = ["python", "c", "cpp", "rust", "swift"];
  const methodKeys = ["sft", "qlora"];
  const fields = ["schema", "holdout_check_scope", "language_scope", "review_candidates", "holdouts_excluded", "languages", "methods", "training_rows_exported", "weight_updates", "training_authorized", "production_ready"];
  const exact = (obj, keys) => obj !== null && typeof obj === "object" && !Array.isArray(obj) && Object.keys(obj).length === keys.length && keys.every(key => Object.hasOwn(obj, key));
  const count = value => Number.isSafeInteger(value) && value >= 0 && value <= 1000;
  const sum = (obj, keys) => keys.reduce((n, key) => n + obj[key], 0);
  function valid(summary) {
    return exact(summary, fields) && summary.schema === "dreamco.web_training_intake_summary.v1" &&
      summary.holdout_check_scope === "current_batch_only" && summary.language_scope === "python_c_cpp_rust_swift_only" &&
      count(summary.review_candidates) && count(summary.holdouts_excluded) &&
      summary.review_candidates + summary.holdouts_excluded > 0 && summary.review_candidates + summary.holdouts_excluded <= 1000 &&
      exact(summary.languages, languageKeys) && languageKeys.every(key => count(summary.languages[key])) &&
      exact(summary.methods, methodKeys) && methodKeys.every(key => count(summary.methods[key])) &&
      sum(summary.languages, languageKeys) === summary.review_candidates && sum(summary.methods, methodKeys) === summary.review_candidates &&
      summary.training_rows_exported === 0 && summary.weight_updates === 0 &&
      summary.training_authorized === false && summary.production_ready === false;
  }
  let selection = 0;
  fileInput.addEventListener("change", async () => {
    const current = ++selection;
    const file = fileInput.files?.[0];
    status.textContent = "No local summary selected.";
    if (!file) return;
    try {
      if (file.size > 8192 || file.size <= 0) throw new Error("invalid size");
      const raw = await file.text();
      if (current !== selection) return;
      if (raw.length > 8192) throw new Error("invalid size");
      const summary = JSON.parse(raw);
      if (!valid(summary)) throw new Error("invalid summary");
      const languages = languageKeys.map(key => key + ": " + summary.languages[key]).join(", ");
      status.textContent = "Local unverified summary: " + summary.review_candidates + " review candidates; " + summary.holdouts_excluded +
        " holdouts excluded (within this batch only). " + languages + ". SFT: " + summary.methods.sft + "; QLoRA: " +
        summary.methods.qlora + ". Zero exported training rows or weight updates; not authorized for training or release.";
    } catch {
      if (current === selection) status.textContent = "Rejected: choose a bounded aggregate summary from the local intake, not raw receipts or source content.";
    }
  });
})();
