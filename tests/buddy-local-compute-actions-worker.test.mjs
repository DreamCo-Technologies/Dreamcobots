import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { createHash, webcrypto } from "node:crypto";
import { setTimeout as delay } from "node:timers/promises";

const read = (path) => readFileSync(new URL("../" + path, import.meta.url), "utf8");
const workerSource = read("website/buddy-local-compute-worker.js");
const uiSource = read("website/buddy-local-compute.js");
const html = read("website/actions.html");
const actionsSource = read("website/actions.js");
const sw = read("website/service-worker.js");
const fixedSeed = "00112233445566778899aabbccddeeff";
const HASH = "public.synthetic.sha256-chain";
const TOKEN = "public.synthetic.utf8-tokenizer-eval";
const json = (value) => JSON.parse(JSON.stringify(value));

function recompute(receipt) {
  const prefix = receipt.workload_id === HASH
    ? "dreamco.synthetic.sha256-chain.v1:"
    : "dreamco.synthetic.utf8-tokenizer-eval.v1:";
  let current = createHash("sha256").update(prefix + receipt.seed, "utf8").digest();
  for (let i = 0; i < receipt.iterations; i += 1) {
    const hash = createHash("sha256").update(current);
    if (receipt.workload_id === TOKEN) {
      const text = prefix + receipt.seed + ":" + i + ":Buddy | café | 你好 | 🚀\n";
      const bytes = Buffer.from(text, "utf8");
      assert.equal(bytes.toString("utf8"), text);
      hash.update(bytes);
    }
    current = hash.digest();
  }
  return current.toString("hex");
}

function workerHarness() {
  const messages = [];
  const timers = new Map();
  let offset = 0;
  let digestCalls = 0;
  let networkCalls = 0;
  const self = { postMessage(message) { messages.push(json(message)); } };
  const context = {
    self,
    crypto: {
      getRandomValues(bytes) { bytes.set(Buffer.from(fixedSeed, "hex")); return bytes; },
      subtle: { digest(algorithm, input) { digestCalls += 1; return webcrypto.subtle.digest(algorithm, input); } },
    },
    TextEncoder, TextDecoder,
    Date: { now: () => Date.now() + offset },
    performance: { now: () => performance.now() + offset },
    setTimeout(callback, ms) {
      const handle = setTimeout(() => { timers.delete(handle); callback(); }, ms);
      timers.set(handle, ms);
      return handle;
    },
    clearTimeout(handle) { clearTimeout(handle); timers.delete(handle); },
    fetch() { networkCalls += 1; throw new Error("Network use forbidden"); },
  };
  runInNewContext(workerSource, context);
  return {
    messages,
    send(data) { self.onmessage({ data }); },
    async wait(predicate, limit = 8000) {
      const until = Date.now() + limit;
      do {
        const found = messages.find(predicate);
        if (found) return found;
        await delay(10);
      } while (Date.now() < until);
      throw new Error("Timed out waiting for worker: " + JSON.stringify(messages.slice(-3)));
    },
    advance(ms) { offset += ms; },
    digestCalls: () => digestCalls,
    networkCalls: () => networkCalls,
    dispose() {
      self.onmessage({ data: { type: "stop" } });
      for (const handle of timers.keys()) clearTimeout(handle);
      timers.clear();
    },
  };
}

test("two real worker workloads produce owner-verifiable strict receipts from fixed vectors", async () => {
  for (const [workload, output] of [
    [HASH, "17ce33d243b4e360be6513c2b1e7e335e4c24f27ff5dafedabbc45507b02a2e0"],
    [TOKEN, "be99216157f712ba798760e63fa4252d72e1967521bf6058ed0225ea1caca612"],
  ]) {
    const h = workerHarness();
    try {
      h.send({ type: "start", workload_id: workload, iterations: 1024, session_duration_ms: 30000 });
      const { receipt } = await h.wait((message) => message.type === "receipt");
      assert.deepEqual(Object.keys(receipt).sort(), ["schema", "workload_id", "workload_version", "seed", "iterations", "output_sha256", "duration_ms"].sort());
      assert.equal(receipt.schema, "dreamco.donated_compute.receipt.v1");
      assert.equal(receipt.workload_id, workload);
      assert.equal(receipt.workload_version, 1);
      assert.equal(receipt.seed, fixedSeed);
      assert.equal(receipt.iterations, 1024);
      assert.equal(receipt.output_sha256, output);
      assert.equal(receipt.output_sha256, recompute(receipt));
      assert.ok(Number.isInteger(receipt.duration_ms) && receipt.duration_ms >= 1 && receipt.duration_ms <= 30000);
      assert.equal(h.networkCalls(), 0);
    } finally { h.dispose(); }
  }
});

test("worker rejects unallowlisted work, excessive cap, unknown fields, and nonnumeric sizes", () => {
  const h = workerHarness();
  try {
    for (const input of [
      { workload_id: "run-github-actions", iterations: 1024, session_duration_ms: 30000 },
      { workload_id: HASH, iterations: 1024, session_duration_ms: 900001 },
      { workload_id: HASH, iterations: 1024, session_duration_ms: 30000, command: "arbitrary" },
      { workload_id: HASH, iterations: "1024", session_duration_ms: 30000 },
      { workload_id: [HASH], iterations: 1024, session_duration_ms: 30000 },
    ]) h.send({ type: "start", ...input });
    assert.equal(h.messages.length, 5);
    assert.ok(h.messages.every((message) => message.reason === "invalid-request"));
    assert.equal(h.digestCalls(), 0);
    assert.equal(h.networkCalls(), 0);
  } finally { h.dispose(); }
});

test("worker pauses bounded chunks, does not produce receipts while paused, and stops", async () => {
  const h = workerHarness();
  try {
    h.send({ type: "start", workload_id: HASH, iterations: 8192, session_duration_ms: 60000 });
    await h.wait((message) => message.type === "progress" && message.iterations_done > 0);
    h.send({ type: "pause" });
    await h.wait((message) => message.type === "paused");
    const calls = h.digestCalls();
    await delay(120);
    assert.equal(h.digestCalls(), calls, "no new work while paused");
    assert.equal(h.messages.filter((message) => message.type === "receipt").length, 0);
    h.send({ type: "resume" });
    await h.wait((message) => message.type === "resumed");
    await h.wait(() => h.digestCalls() > calls);
    h.send({ type: "stop" });
    await h.wait((message) => message.type === "finished" && message.reason === "stopped");
    const after = h.digestCalls();
    await delay(100);
    assert.equal(h.digestCalls(), after);
    assert.equal(h.messages.filter((message) => message.type === "receipt").length, 0);
  } finally { h.dispose(); }
});

test("worker checks hard wall/monotonic session and per-unit caps before accepting a receipt", async () => {
  for (const [duration, offset, reason] of [
    [30000, 31000, "session-ended"],
    [900000, 31000, "chunk-timeout"],
  ]) {
    const h = workerHarness();
    try {
      h.send({ type: "start", workload_id: HASH, iterations: 8192, session_duration_ms: duration });
      await h.wait((message) => message.type === "progress");
      h.advance(offset);
      const ended = await h.wait((message) => message.type === "finished");
      assert.equal(ended.reason, reason);
      assert.equal(h.messages.filter((message) => message.type === "receipt").length, 0);
    } finally { h.dispose(); }
  }
});

function uiHarness({ lockUnavailable = false } = {}) {
  const listeners = () => {
    const handlers = new Map();
    return {
      addEventListener(type, handler) { handlers.set(type, handler); },
      fire(type) { handlers.get(type)?.(); },
    };
  };
  const element = () => ({
    ...listeners(), disabled: false, checked: false, value: "", textContent: "", dataset: {},
    click() { if (!this.disabled) this.fire("click"); },
    remove() {},
  });
  const ids = new Map();
  const byId = (id) => {
    if (!ids.has(id)) ids.set(id, element());
    return ids.get(id);
  };
  const buttons = [HASH, TOKEN].map((workload) => {
    const button = element();
    button.dataset.publicComputeWorkload = workload;
    return button;
  });
  const panel = byId("buddy-local-compute");
  panel.querySelectorAll = () => buttons;
  byId("local-compute-consent").checked = true; // Simulate browser-restored form state.
  byId("local-compute-duration").value = "300000";
  byId("local-compute-iterations").value = "1024";

  const workers = [];
  const timers = [];
  const files = [];
  let networkCalls = 0;
  class MockWorker {
    constructor(url) { this.url = url; this.sent = []; this.terminated = false; workers.push(this); }
    postMessage(message) { this.sent.push(json(message)); }
    terminate() { this.terminated = true; }
    emit(data) { this.onmessage?.({ data }); }
  }
  const document = {
    ...listeners(), getElementById: byId,
    currentScript: { src: "https://example.test/Dreamcobots/buddy-local-compute.js?v=1" },
    visibilityState: "visible",
    createElement() { return element(); },
    body: { appendChild() {} },
  };
  const window = { ...listeners(), isSecureContext: true };
  class MockURL extends URL {
    static createObjectURL(blob) { files.push(blob); return "blob:test"; }
    static revokeObjectURL() {}
  }
  const navigator = lockUnavailable ? { locks: { request(_name, _options, callback) { return Promise.resolve(callback(null)); } } } : {};
  runInNewContext(uiSource, {
    document, window, navigator, Worker: MockWorker, crypto: webcrypto, URL: MockURL,
    Blob, performance, setTimeout(callback, ms) { const handle = { callback, ms, cancelled: false }; timers.push(handle); return handle; },
    clearTimeout(handle) { handle.cancelled = true; },
    fetch() { networkCalls += 1; throw new Error("Network writes forbidden"); },
  });
  return {
    byId, buttons, document, window, workers, timers, files, networkCalls: () => networkCalls,
    consent() { const c = byId("local-compute-consent"); c.checked = true; c.fire("change"); },
  };
}

function receiptFor(workload = HASH) {
  return { schema: "dreamco.donated_compute.receipt.v1", workload_id: workload, workload_version: 1,
    seed: fixedSeed, iterations: 1024, output_sha256: "17ce33d243b4e360be6513c2b1e7e335e4c24f27ff5dafedabbc45507b02a2e0", duration_ms: 100 };
}

test("Actions requires fresh explicit consent, selected bounds, manual start/resume, and immediate stop", () => {
  const h = uiHarness();
  assert.equal(h.byId("local-compute-consent").checked, false);
  h.buttons[0].click();
  assert.equal(h.workers.length, 0);
  h.consent();
  h.byId("local-compute-duration").value = "999999";
  h.buttons[0].fire("click");
  assert.equal(h.workers.length, 0);
  h.byId("local-compute-duration").value = "300000";
  h.buttons[0].click();
  assert.equal(h.workers.length, 1);
  const w = h.workers[0];
  assert.equal(w.url, "https://example.test/Dreamcobots/buddy-local-compute-worker.js?v=1");
  assert.deepEqual(w.sent[0], { type: "start", workload_id: HASH, iterations: 1024, session_duration_ms: 300000 });
  assert.ok(h.timers.some((timer) => timer.ms === 300000));
  h.buttons[1].fire("click");
  assert.equal(h.workers.length, 1);
  h.document.visibilityState = "hidden";
  h.document.fire("visibilitychange");
  assert.deepEqual(w.sent.at(-1), { type: "pause" });
  h.byId("local-compute-resume").fire("click");
  assert.deepEqual(w.sent.at(-1), { type: "pause" });
  h.document.visibilityState = "visible";
  h.document.fire("visibilitychange");
  assert.deepEqual(w.sent.at(-1), { type: "pause" }, "never resume automatically");
  h.byId("local-compute-resume").click();
  assert.deepEqual(w.sent.at(-1), { type: "resume" });
  h.byId("local-compute-stop").click();
  assert.equal(w.terminated, true);
  assert.equal(h.byId("local-compute-consent").checked, false);
  assert.equal(h.networkCalls(), 0);
});

test("Actions rejects invalid worker receipts, reports verified-owner boundary, and exports only explicitly", async () => {
  const h = uiHarness();
  h.consent();
  h.buttons[0].click();
  const w = h.workers[0];
  w.emit({ type: "receipt", receipt: receiptFor() });
  assert.equal(h.byId("local-compute-count").textContent, "1");
  assert.equal(h.files.length, 0);
  h.byId("local-compute-export").click();
  assert.deepEqual(JSON.parse(await h.files[0].text()), { schema: "dreamco.donated_compute.bundle.v1", receipts: [receiptFor()] });
  h.byId("local-compute-export-latest").click();
  assert.deepEqual(JSON.parse(await h.files[1].text()), receiptFor());

  w.emit({ type: "receipt", receipt: { ...receiptFor(), donor_id: "not-allowed" } });
  assert.equal(w.terminated, true);
  assert.equal(h.byId("local-compute-count").textContent, "1");
  assert.match(h.byId("local-compute-status").textContent, /Invalid or duplicate worker receipt rejected/);
  assert.match(h.byId("local-compute-status").textContent, /not independently verified/);
  h.byId("local-compute-clear").click();
  assert.equal(h.byId("local-compute-count").textContent, "0");
  assert.equal(h.byId("local-compute-consent").checked, false);
  assert.equal(h.networkCalls(), 0);
});

test("Actions watchdog, withdrawn consent, pagehide, and another tab terminate/refuse work", async () => {
  for (const end of ["watchdog", "consent", "pagehide"]) {
    const h = uiHarness();
    h.consent();
    h.buttons[1].click();
    const w = h.workers[0];
    if (end === "watchdog") h.timers.find((timer) => timer.ms === 300000).callback();
    if (end === "consent") {
      h.byId("local-compute-consent").checked = false;
      h.byId("local-compute-consent").fire("change");
    }
    if (end === "pagehide") h.window.fire("pagehide");
    assert.equal(w.terminated, true);
    assert.equal(h.byId("local-compute-consent").checked, false);
    assert.equal(h.files.length, 0);
  }
  const h = uiHarness({ lockUnavailable: true });
  h.consent();
  h.buttons[0].click();
  await delay(0);
  assert.equal(h.workers.length, 0);
  assert.match(h.byId("local-compute-status").textContent, /Another tab/);
});

test("offline service worker precaches only static compute assets and serves Actions/worker offline", async () => {
  const listeners = new Map();
  const shell = { name: "actions" };
  const cachedWorker = { name: "worker" };
  let precached = [];
  const cache = {
    addAll(paths) { precached = Array.from(paths); return Promise.resolve(); },
    match() { return Promise.resolve(undefined); },
  };
  const caches = {
    open: async () => cache,
    async match(request) {
      if (request === "./actions.html") return shell;
      if (request?.url?.endsWith("/buddy-local-compute-worker.js?v=1")) return cachedWorker;
      return undefined;
    },
  };
  const self = {
    location: { origin: "https://example.test", href: "https://example.test/Dreamcobots/service-worker.js" },
    addEventListener(name, handler) { listeners.set(name, handler); },
    skipWaiting() {},
  };
  runInNewContext(sw, { self, caches, URL, Response, fetch: async () => { throw new Error("offline"); } });
  let install;
  listeners.get("install")({ waitUntil(promise) { install = promise; } });
  await install;
  assert.ok(precached.includes("./buddy-local-compute.js?v=1"));
  assert.ok(precached.includes("./buddy-local-compute-worker.js?v=1"));
  let result;
  listeners.get("fetch")({ request: { method: "GET", mode: "navigate", url: "https://example.test/Dreamcobots/actions.html" }, respondWith(promise) { result = promise; } });
  assert.equal(await result, shell);
  listeners.get("fetch")({ request: { method: "GET", mode: "same-origin", url: "https://example.test/Dreamcobots/buddy-local-compute-worker.js?v=1" }, respondWith(promise) { result = promise; } });
  assert.equal(await result, cachedWorker);
  assert.equal(listeners.has("sync"), false);
  assert.equal(listeners.has("periodicsync"), false);
});

test("Actions page renders two clearly eligible local workloads and labels hosted CI separately", () => {
  assert.match(html, /id="buddy-local-compute"/);
  assert.match(html, /data-public-compute-workload="public\.synthetic\.sha256-chain" disabled/);
  assert.match(html, /data-public-compute-workload="public\.synthetic\.utf8-tokenizer-eval" disabled/);
  assert.match(html, /All GitHub workflow rows below are hosted\/authorized-runner controls/);
  assert.match(html, /id="authorized-run-console"/);
  assert.match(html, /buddy-local-compute\.js\?v=1/);
  assert.match(actionsSource, /Hosted CI · authorized runner required · not runnable in a visitor browser/);
  for (const source of [workerSource, uiSource]) {
    assert.doesNotMatch(source, /\b(?:fetch|XMLHttpRequest|WebSocket|sendBeacon|importScripts|eval)\s*\(/);
    assert.doesNotMatch(source, /\b(?:localStorage|sessionStorage|indexedDB)\b/);
  }
});

test("public compute tests are included in both the canonical Actions gate and focused workflow", () => {
  const scripts = JSON.parse(read("package.json")).scripts;
  const dedicated = scripts["test:donated-compute"] || "";
  assert.match(dedicated, /node --test tests\/buddy-local-compute-actions-worker\.test\.mjs/);
  assert.match(dedicated, /python3 -m unittest discover -s tests -p 'test_buddy_donated_compute\.py'/);
  // Run this independent suite before unrelated Actions contracts so their
  // failures do not prevent us from collecting public-workload test evidence.
  assert.ok(scripts["test:actions-page"].startsWith("npm run test:donated-compute && "));
  assert.match(scripts["test:repository"], /npm run test:actions-page/);
  const focused = read(".github/workflows/buddy-game-companion-tests.yml");
  assert.match(focused, /node --test tests\/buddy-local-compute-actions-worker\.test\.mjs/);
  assert.match(focused, /python -m unittest discover -s tests -p 'test_buddy_donated_compute\.py'/);
});
