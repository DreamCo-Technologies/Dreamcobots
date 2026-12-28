/* Public Actions device compute: explicit consent, one bounded worker, local file export only. */
(() => {
  "use strict";

  const panel = document.getElementById("buddy-local-compute");
  if (!panel || panel.dataset.publicComputeInitialized) return;
  panel.dataset.publicComputeInitialized = "true";
  const byId = (id) => document.getElementById(id);
  const consent = byId("local-compute-consent");
  const duration = byId("local-compute-duration");
  const iterations = byId("local-compute-iterations");
  const status = byId("local-compute-status");
  const progress = byId("local-compute-progress");
  const count = byId("local-compute-count");
  const pause = byId("local-compute-pause");
  const resume = byId("local-compute-resume");
  const stop = byId("local-compute-stop");
  const exportBundle = byId("local-compute-export");
  const exportLatest = byId("local-compute-export-latest");
  const clear = byId("local-compute-clear");
  const runButtons = Array.from(panel.querySelectorAll("[data-public-compute-workload]"));
  const WORKLOADS = new Set(["public.synthetic.sha256-chain", "public.synthetic.utf8-tokenizer-eval"]);
  const LIMITS = new Set([30000, 60000, 300000, 900000]);
  const SIZES = new Set([1024, 4096, 8192]);
  const RECEIPT_SCHEMA = "dreamco.donated_compute.receipt.v1";
  const BUNDLE_SCHEMA = "dreamco.donated_compute.bundle.v1";
  const MAX_RECEIPTS = 64;
  const workerURL = new URL("buddy-local-compute-worker.js?v=1", document.currentScript.src).href;
  const supported = window.isSecureContext === true && typeof Worker === "function" &&
    typeof Object.hasOwn === "function" && !!globalThis.crypto?.subtle;
  const receipts = [];
  let worker = null;
  let watchdog = null;
  let selected = null;
  let paused = false;
  let starting = false;
  let releaseLock = null;
  let launchNonce = 0;
  let lastProgressStatus = -Infinity;

  function display(text) {
    status.textContent = text;
  }

  function updateControls() {
    const busy = worker !== null || starting;
    const canRun = supported && consent.checked === true && document.visibilityState === "visible" && !busy && receipts.length === 0;
    for (const button of runButtons) button.disabled = !canRun;
    duration.disabled = busy;
    iterations.disabled = busy;
    pause.disabled = !worker || paused;
    resume.disabled = !worker || !paused || consent.checked !== true || document.visibilityState !== "visible";
    stop.disabled = !busy;
    exportLatest.disabled = receipts.length === 0;
    exportBundle.disabled = receipts.length === 0;
    clear.disabled = busy || receipts.length === 0;
    count.textContent = String(receipts.length);
  }

  function release() {
    if (releaseLock) {
      const unlock = releaseLock;
      releaseLock = null;
      unlock();
    }
  }

  function finish(reason) {
    launchNonce += 1; // Invalidate a pending Web Lock or a late worker message.
    starting = false;
    if (worker) {
      worker.terminate(); // Hard stop, not a promise to stop eventually.
      worker = null;
    }
    if (watchdog !== null) clearTimeout(watchdog);
    watchdog = null;
    selected = null;
    paused = false;
    release();
    consent.checked = false; // A fresh explicit opt-in is required next time.
    progress.value = 0;
    display(reason + " " + receipts.length + " completed local receipt(s) retained in this tab; not independently verified. Nothing uploaded.");
    updateControls();
  }

  function validReceipt(receipt) {
    if (!receipt || !selected || typeof receipt !== "object" || Array.isArray(receipt)) return false;
    const keys = ["schema", "workload_id", "workload_version", "seed", "iterations", "output_sha256", "duration_ms"];
    if (Object.keys(receipt).length !== keys.length || !keys.every((key) => Object.hasOwn(receipt, key))) return false;
    return receipt.schema === RECEIPT_SCHEMA &&
      receipt.workload_id === selected.workload_id &&
      WORKLOADS.has(receipt.workload_id) &&
      receipt.workload_version === 1 &&
      typeof receipt.seed === "string" && /^[0-9a-f]{32}$/.test(receipt.seed) &&
      receipt.iterations === selected.iterations && SIZES.has(receipt.iterations) &&
      typeof receipt.output_sha256 === "string" && /^[0-9a-f]{64}$/.test(receipt.output_sha256) &&
      Number.isInteger(receipt.duration_ms) && receipt.duration_ms >= 1 && receipt.duration_ms <= 30000;
  }

  const finishReasons = Object.freeze({
    "session-ended": "Selected maximum session time reached.",
    "receipt-limit": "64-receipt session limit reached.",
    "chunk-timeout": "A work unit exceeded its 30-second limit. Choose a smaller unit if your device is slow.",
    "compute-error": "The local benchmark could not finish safely.",
    "invalid-request": "The worker refused an unsupported workload or limit.",
    unsupported: "This browser cannot run the required secure local computation.",
    stopped: "Stopped.",
  });

  function onWorkerMessage(candidate, message) {
    if (candidate !== worker || !message || typeof message !== "object") return;
    if (message.type === "finished") {
      finish(Object.hasOwn(finishReasons, message.reason) ? finishReasons[message.reason] : "Session ended.");
      return;
    }
    if (message.type === "receipt") {
      // A completed result is not accepted while consent is absent or the page
      // is hidden/paused. The independent owner verifier still decides validity.
      if (paused || !consent.checked || document.visibilityState !== "visible") return;
      if (!validReceipt(message.receipt) || receipts.length >= MAX_RECEIPTS ||
          receipts.some((r) => r.workload_id === message.receipt.workload_id &&
            r.seed === message.receipt.seed && r.iterations === message.receipt.iterations)) {
        finish("Invalid or duplicate worker receipt rejected.");
        return;
      }
      receipts.push(Object.freeze({ ...message.receipt }));
      updateControls();
      display("Completed " + receipts.length + " local benchmark unit(s). Owner verification still required.");
      return;
    }
    if (message.type === "progress" && !paused && selected &&
        Number.isInteger(message.iterations_done) && message.iterations_done >= 0 &&
        message.iterations === selected.iterations && message.iterations_done <= selected.iterations &&
        Number.isInteger(message.remaining_ms) && message.remaining_ms >= 0 &&
        message.remaining_ms <= selected.session_duration_ms) {
      progress.max = selected.iterations;
      progress.value = message.iterations_done;
      if (performance.now() - lastProgressStatus >= 500) {
        lastProgressStatus = performance.now();
        display("Local worker: " + message.iterations_done + "/" + selected.iterations +
          " iterations in this unit; " + Math.ceil(message.remaining_ms / 1000) + "s maximum session time remaining.");
      }
    }
  }

  function beginWorker(request) {
    if (!supported || consent.checked !== true || document.visibilityState !== "visible") {
      finish("Consent or foreground access unavailable.");
      return;
    }
    try {
      const candidate = new Worker(workerURL, { name: "buddy-public-compute-v1" });
      worker = candidate;
      selected = request;
      starting = false;
      paused = false;
      lastProgressStatus = -Infinity;
      progress.max = request.iterations;
      progress.value = 0;
      candidate.onmessage = (event) => onWorkerMessage(candidate, event.data);
      candidate.onerror = () => {
        if (candidate === worker) finish("Local worker failed to load or execute.");
      };
      // Browser-side watchdog supplements the worker's own absolute and
      // monotonic deadlines. Pagehide and manual Stop terminate immediately.
      watchdog = setTimeout(() => {
        if (candidate === worker) finish("Selected maximum session time reached.");
      }, request.session_duration_ms);
      candidate.postMessage({ type: "start", ...request });
      display("Running public synthetic work locally, with bounded batches and rest periods.");
      updateControls();
    } catch {
      finish("Local worker unavailable; no remote fallback was attempted.");
    }
  }

  function start(workload) {
    const request = {
      workload_id: workload,
      iterations: Number(iterations.value),
      session_duration_ms: Number(duration.value),
    };
    if (!supported || worker || starting || receipts.length || consent.checked !== true ||
        document.visibilityState !== "visible" || !WORKLOADS.has(workload) ||
        !SIZES.has(request.iterations) || !LIMITS.has(request.session_duration_ms)) return;
    starting = true;
    const nonce = ++launchNonce;
    updateControls();
    // When supported, an origin-scoped Web Lock limits cooperating tabs to one
    // active compute session. Unsupported browsers still enforce one per tab.
    if (navigator.locks && typeof navigator.locks.request === "function") {
      navigator.locks.request("dreamco-public-compute-v1", { mode: "exclusive", ifAvailable: true }, async (lock) => {
        if (nonce !== launchNonce || !starting) return;
        if (!lock) return finish("Another tab already has an active compute session.");
        await new Promise((resolve) => {
          releaseLock = resolve;
          beginWorker(request);
        });
      }).catch(() => {
        if (nonce === launchNonce) finish("Unable to acquire the single-session device lock.");
      });
    } else {
      beginWorker(request);
    }
  }

  function pauseSession(reason) {
    if (!worker || paused) return;
    paused = true;
    worker.postMessage({ type: "pause" });
    display(reason + " Incomplete work is discarded. Resume manually before the original deadline; no background compute.");
    updateControls();
  }

  function download(payload, filename) {
    // Only the explicit download action creates a browser-local file.
    // No account identity, telemetry, cloud storage or repository write.
    const blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  for (const button of runButtons) {
    button.addEventListener("click", () => start(button.dataset.publicComputeWorkload));
  }
  consent.addEventListener("change", () => {
    if (!consent.checked && (worker || starting)) finish("Consent withdrawn; stopped immediately.");
    else updateControls();
  });
  pause.addEventListener("click", () => pauseSession("Paused on request."));
  resume.addEventListener("click", () => {
    if (!worker || !paused || !consent.checked || document.visibilityState !== "visible") return;
    paused = false;
    worker.postMessage({ type: "resume" });
    display("Resumed with a fresh, bounded work unit.");
    updateControls();
  });
  stop.addEventListener("click", () => {
    if (worker || starting) finish("Stopped immediately by the device owner.");
  });
  exportBundle.addEventListener("click", () => {
    if (receipts.length) download({ schema: BUNDLE_SCHEMA, receipts }, "buddy-compute-receipts.json");
  });
  exportLatest.addEventListener("click", () => {
    if (receipts.length) download(receipts[receipts.length - 1], "buddy-compute-receipt.json");
  });
  clear.addEventListener("click", () => {
    if (worker || starting) return;
    receipts.length = 0;
    consent.checked = false;
    display("Local receipts cleared. Choose a maximum duration and give consent to start again.");
    updateControls();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "visible") {
      if (starting) finish("Page hidden before start; consent cleared.");
      else pauseSession("Page hidden; paused.");
    }
    updateControls();
  });
  window.addEventListener("pagehide", () => {
    if (worker || starting) finish("Page closed; stopped.");
    // Receipts are deliberately not persisted or resumed across reloads.
  });
  document.addEventListener("freeze", () => {
    if (worker || starting) finish("Page frozen; stopped.");
  });

  // Browser form restoration must never restore consent across a reload.
  consent.checked = false;
  display(supported
    ? "Ready. No worker started. Review the consent checkbox and choose a local workload."
    : "Secure Web Workers and Web Crypto are required. Hosted workflows are not a fallback.");
  updateControls();
})();
