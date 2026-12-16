import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const apps = [
  "command-center/app.js",
  "website/command-center/app.js",
];

function response(data, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

async function mount(source, governedResponse) {
  const nodes = new Map();
  const calls = [];
  const element = () => ({
    innerHTML: "",
    textContent: "",
    value: "",
    children: [],
    handlers: {},
    append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items; },
    addEventListener(name, handler) { this.handlers[name] = handler; },
  });
  const document = {
    getElementById(id) {
      if (!nodes.has(id)) nodes.set(id, element());
      return nodes.get(id);
    },
    createElement: element,
  };
  const fetch = async (url, options = {}) => {
    calls.push({ url, options });
    if (url === "/api/governed-receipts") return governedResponse;
    if (url === "/api/health") return response({ status: "ok", bots: 1 });
    if (url === "/api/export/investor") return response({ dealsScored: 0, memoryItems: 0 });
    return response({}, false, 404);
  };
  const window = {};
  const context = vm.createContext({
    document, fetch, window, Date, navigator: {},
    localStorage: { getItem: () => null, setItem: () => {} },
    setImmediate,
    alert: () => {},
  });
  vm.runInContext(source, context, { filename: "command-center-app.js" });
  await new Promise(resolve => setImmediate(resolve));
  window.setTab("Governance");
  await new Promise(resolve => setImmediate(resolve));
  return { html: nodes.get("app").innerHTML, calls };
}

for (const path of apps) {
  test(`${path} only displays green with fresh signed current-main evidence`, async () => {
    const source = fs.readFileSync(path, "utf8");
    const report = {
      status: "HEALTHY",
      green_badge_allowed: true,
      commit_sha: "a".repeat(40),
      freshness_ttl_seconds: 900,
      receipt_count: 1,
      checks: { receipt_hmac_key_configured: true, receipt_table_available: true },
      evidence: [{ run_id: "run-1", commit_sha: "a".repeat(40) }],
      receipts: [{
        run_id: "run-1",
        capability_id: "dreamco.command_center_probe",
        commit_sha: "a".repeat(40),
        status: "VERIFIED",
        signature_valid: true,
        fresh: true,
        current_main_match: true,
        certified_for_current_main: true,
        receipt_sha256: "b".repeat(64),
      }],
    };
    const mounted = await mount(source, response(report));
    assert.match(mounted.html, /class="ok">HEALTHY/);
    assert.ok(mounted.calls.some(call =>
      call.url === "/api/governed-receipts" && call.options.cache === "no-store"
    ));
  });

  test(`${path} rejects a claimed healthy response without receipt proof`, async () => {
    const source = fs.readFileSync(path, "utf8");
    const report = {
      status: "HEALTHY",
      green_badge_allowed: true,
      commit_sha: "a".repeat(40),
      evidence: [],
      receipts: [],
    };
    const mounted = await mount(source, response(report));
    assert.match(mounted.html, /class="warn">HEALTHY/);
    assert.match(mounted.html, /Not certified/);
  });

  test(`${path} shows UNKNOWN when the live API is unavailable`, async () => {
    const source = fs.readFileSync(path, "utf8");
    const mounted = await mount(source, response({}, false, 503));
    assert.match(mounted.html, /UNKNOWN — live evidence API unavailable/);
    assert.doesNotMatch(mounted.html, /class="ok">HEALTHY/);
  });
}
