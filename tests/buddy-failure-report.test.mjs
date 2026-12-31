import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";
import vm from "node:vm";
import {
  FailureReportSession, MAX_JSON_BYTES, parseBoundedJson,
  redactReportText, verifyFailureReportExport,
} from "../website/buddy-failure-report-contract.js";

const clone = (value) => JSON.parse(JSON.stringify(value));
const input = (overrides = {}) => ({
  title: "Buddy report creation failed",
  details: "The application returned an error while creating the report.",
  area: "buddy", severity: "normal",
  expectedBehavior: "A local preview should appear.",
  actualBehavior: "The preview did not appear.",
  reproductionSteps: "Open report form and create preview.",
  ...overrides,
});
const withPrivate = { includeDiagnostics: true, includeHistory: true };
const consent = (draft, overrides = {}) => ({
  draftFingerprint: draft.draftFingerprint,
  reportText: true,
  diagnostics: draft.report.evidence.diagnostics !== null,
  history: draft.report.evidence.history !== null,
  ...overrides,
});
async function artifactFor(values = input(), selection) {
  const session = new FailureReportSession();
  const draft = await session.createDraft(values, selection);
  session.approve(consent(draft));
  return session.prepareExport(draft.draftFingerprint);
}

test("text-only report excludes all unselected diagnostics and history by default", async () => {
  const artifact = await artifactFor(input({ diagnostics: "private diagnostic excerpt", history: "private conversation excerpt" }));
  assert.equal(artifact.report.evidence.diagnostics, null);
  assert.equal(artifact.report.evidence.history, null);
  assert.ok(!JSON.stringify(artifact).includes("private diagnostic excerpt"));
  assert.ok(!JSON.stringify(artifact).includes("private conversation excerpt"));
  assert.deepEqual(artifact.receipt.approvedScopes, ["report_text"]);
  assert.equal(artifact.report.automaticCollection, false);
  assert.equal(artifact.report.diagnosticTruth, "USER_REPORTED_NOT_INDEPENDENTLY_VERIFIED");
  assert.equal(artifact.receipt.status, "LOCAL_EXPORT_PREPARED_NOT_SUBMITTED");
  assert.equal(artifact.receipt.externalDeliveryStatus, "NOT_ATTEMPTED");
  assert.equal(artifact.receipt.authenticatedConsent, false);
  assert.equal(artifact.receipt.providerReceipt, null);
  assert.equal((await verifyFailureReportExport(artifact)).integrity, "LOCAL_FINGERPRINT_MATCH");
});

test("redacts synthetic repo/provider secrets, contact info, cookie, URLs, key blocks and logs before preview", async () => {
  const repoToken = "ghp_" + "x".repeat(35);
  const providerToken = "sk-" + "w".repeat(27);
  const headerToken = "B" + "e".repeat(18);
  const privateKeyMaterial = "fake-key-material";
  const email = "person@example.invalid";
  const password = "a private phrase";
  const history = "Reporter " + email + " returned status 500.";
  const diagnostics = [
    "Authorization: Bearer " + headerToken,
    "Cookie: session=example-private-cookie",
    'password="' + password + '"',
    "Repo credential " + repoToken,
    "Provider credential " + providerToken,
    "URL https://user:pass@example.invalid/private",
    "Parameter https://example.invalid?api_key=example-fixture-secret",
    "Path /Users/fixture-person/tmp/log.txt",
    "-----BEGIN " + "PRIVATE KEY-----",
    privateKeyMaterial,
    "-----END " + "PRIVATE KEY-----",
    "HTTP 500 after reconnect",
  ].join("\n");
  const session = new FailureReportSession();
  const draft = await session.createDraft(input({ diagnostics, history }), withPrivate);
  const preview = JSON.stringify(draft);
  for (const raw of [repoToken, providerToken, headerToken, privateKeyMaterial, email, password,
    "example-private-cookie", "user:pass", "example-fixture-secret", "fixture-person"]) {
    assert.ok(!preview.includes(raw), "private value remained in preview");
  }
  assert.match(draft.report.evidence.diagnostics, /HTTP 500 after reconnect/);
  assert.match(draft.report.evidence.history, /\[REDACTED_EMAIL\]/);
  assert.ok(draft.report.redactionCount >= 10);
  assert.equal(session.state, "drafted");
  assert.throws(() => session.approve(consent(draft, { history:false })), /private_scope_invalid/);
  assert.throws(() => session.approve(consent(draft, { diagnostics:false })), /private_scope_invalid/);
  session.approve(consent(draft));
  const artifact = await session.prepareExport(draft.draftFingerprint);
  assert.deepEqual(artifact.receipt.approvedScopes, ["report_text", "diagnostics", "history"]);
  assert.equal((await verifyFailureReportExport(artifact)).integrity, "LOCAL_FINGERPRINT_MATCH");
});

test("unterminated private key material is omitted, even at end of excerpt", () => {
  const raw = "Observed failure\n-----BEGIN " + "PRIVATE KEY-----\n" + "synthetic fragment";
  const safe = redactReportText(raw).text;
  assert.equal(safe, "Observed failure\n[REDACTED_PRIVATE_KEY]");
});

test("deterministic exact draft fingerprint, approval invalidation, and one-use export", async () => {
  const a = new FailureReportSession();
  const b = new FailureReportSession();
  const draft = await a.createDraft(input());
  const same = await b.createDraft(input());
  assert.equal(draft.reportId, same.reportId);
  assert.equal(draft.draftFingerprint, same.draftFingerprint);
  await assert.rejects(a.prepareExport(draft.draftFingerprint), /not_approved/);
  const changed = new FailureReportSession();
  const changedDraft = await changed.createDraft(input({ severity: "high" }));
  assert.notEqual(changedDraft.draftFingerprint, draft.draftFingerprint);
  assert.throws(() => a.approve(consent(changedDraft)), /fingerprint/);
  draft.report.fields.title = "tampered returned copy";
  a.approve(consent(draft));
  const artifact = await a.prepareExport(draft.draftFingerprint);
  assert.equal(artifact.report.fields.title, input().title);
  await assert.rejects(a.prepareExport(draft.draftFingerprint), /not_approved/);
  assert.throws(() => a.approve(consent(draft)), /not_awaiting_approval/);
  b.approve(consent(same));
  assert.deepEqual(await b.prepareExport(same.draftFingerprint), artifact);
});

test("cancellation and concurrent export cannot reuse an approval", async () => {
  const session = new FailureReportSession();
  const draft = await session.createDraft(input());
  session.approve(consent(draft));
  session.cancel();
  await assert.rejects(session.prepareExport(draft.draftFingerprint), /not_approved/);
  assert.throws(() => session.approve(consent(draft)), /not_awaiting_approval/);
  const other = new FailureReportSession();
  const next = await other.createDraft(input());
  other.approve(consent(next));
  const pending = other.prepareExport(next.draftFingerprint);
  await assert.rejects(other.prepareExport(next.draftFingerprint), /not_approved/);
  await pending;
  const during = new FailureReportSession();
  const preview = await during.createDraft(input());
  during.approve(consent(preview));
  const interrupted = during.prepareExport(preview.draftFingerprint);
  during.cancel();
  await assert.rejects(interrupted, /cancelled/);
});

test("artifact tampering or claimed external submission fails closed", async () => {
  const original = await artifactFor(input());
  for (const alter of [
    (a) => a.report.fields.details += " edited",
    (a) => a.receipt.approvedScopes.push("history"),
    (a) => a.receipt.externalDeliveryStatus = "SUBMITTED",
    (a) => a.receipt.receiptFingerprint = "0".repeat(64),
    (a) => a.receipt.authenticatedConsent = true,
    (a) => a.report.extra = 1,
  ]) {
    const value = clone(original);
    alter(value);
    await assert.rejects(verifyFailureReportExport(value));
  }
});

test("bounds, strict fields, and duplicate JSON member names are rejected", async () => {
  for (const item of [
    input({title:"a"}), input({details:"x".repeat(4001)}), input({diagnostics:"x".repeat(16385)}),
    input({area:"unknown"}), input({severity:5}), input({credentials:"never"}),
  ]) await assert.rejects(new FailureReportSession().createDraft(item));
  await assert.rejects(new FailureReportSession().createDraft(input(), withPrivate), /selected_evidence_missing/);
  assert.throws(() => parseBoundedJson('{"title":"first","title":"second"}'), /duplicate_json_key/);
  assert.throws(() => parseBoundedJson('{"text":{"a":1,"\\u0061":2}}'), /duplicate_json_key/);
  assert.deepEqual(parseBoundedJson('{"a":{"x":1},"b":{"x":2}}'), {a:{x:1},b:{x:2}});
  assert.throws(() => parseBoundedJson(" ".repeat(MAX_JSON_BYTES+1)), /size_out_of_bounds/);
});

test("contract does not use a network during preview, approval, or export", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = () => { throw new Error("unexpected network"); };
  try {
    const report = await artifactFor(input());
    assert.equal((await verifyFailureReportExport(report)).externalDeliveryStatus, "NOT_ATTEMPTED");
  } finally { globalThis.fetch = original; }
});

test("actual local CLI previews, cancels missing private consent, exports, and verifies", () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "buddy-failure-report-"));
  try {
    const source = path.join(folder, "input.json"), output = path.join(folder, "report.json");
    const values = input({ diagnostics:"HTTP 500 in local fixture", history:"Selected user report fixture." });
    fs.writeFileSync(source, JSON.stringify(values));
    const cli = (...args) => spawnSync(process.execPath, ["tools/buddy_failure_report.mjs", ...args], { encoding:"utf8" });
    const preview = cli("preview", source);
    assert.equal(preview.status, 0, preview.stderr);
    assert.equal(JSON.parse(preview.stdout).report.evidence.history, null);
    const opts = ["--include-diagnostics", "--include-history"];
    const included = cli("preview", source, ...opts);
    assert.equal(included.status, 0, included.stderr);
    const draft = JSON.parse(included.stdout);
    const run = (approval, target = output) => spawnSync(process.execPath,
      ["tools/buddy_failure_report.mjs", "export", source, "--output", target, ...opts],
      { encoding:"utf8", input:approval });
    const cancelled = run(draft.draftFingerprint + "\nINCLUDE DIAGNOSTICS\nCANCEL\n");
    assert.match(cancelled.stderr, /CANCELLED_NOT_EXPORTED/);
    assert.equal(fs.existsSync(output), false);
    const approved = draft.draftFingerprint + "\nINCLUDE DIAGNOSTICS\nINCLUDE HISTORY\n";
    const exported = run(approved);
    assert.equal(exported.status, 0, exported.stderr);
    assert.match(exported.stderr, /LOCAL_EXPORT_WRITTEN_NOT_SUBMITTED/);
    const artifact = JSON.parse(fs.readFileSync(output, "utf8"));
    assert.equal(artifact.reportId, draft.reportId);
    const verified = cli("verify", output);
    assert.equal(verified.status, 0, verified.stderr);
    assert.equal(JSON.parse(verified.stdout).externalDeliveryStatus, "NOT_ATTEMPTED");
    const replay = run(approved);
    assert.equal(replay.status, 2);
    assert.equal(JSON.parse(fs.readFileSync(output, "utf8")).reportId, draft.reportId);
    const repoPath = path.resolve("must-not-create-private-failure-report.json");
    const unsafe = run(approved, repoPath);
    assert.equal(unsafe.status, 2);
    assert.match(unsafe.stderr, /outside_repository/);
    assert.equal(fs.existsSync(repoPath), false);
    fs.writeFileSync(source, '{"title":"first","title":"second"}');
    assert.match(cli("preview", source).stderr, /duplicate_json_key/);
  } finally { fs.rmSync(folder, {recursive:true,force:true}); }
});

test("local UI connects to Complaints entrypoint without network/storage", () => {
  const html = fs.readFileSync("website/buddy-failure-report.html", "utf8");
  const controller = fs.readFileSync("website/buddy-failure-report.js", "utf8");
  const commandCenter = fs.readFileSync("website/command-center/app.js", "utf8");
  assert.match(html, /connect-src 'none'/);
  assert.match(html, /<body data-private-local-report>/);
  assert.match(html, /src="repository-actions\.js"/);
  const shared = fs.readFileSync("website/repository-actions.js", "utf8");
  const privateStart = shared.indexOf("if(document.body.hasAttribute('data-private-local-report'))");
  const selectionStart = shared.indexOf("document.addEventListener('selectionchange'");
  assert.ok(privateStart >= 0 && selectionStart > privateStart);
  const block = shared.slice(privateStart, shared.indexOf("document.addEventListener('click'", privateStart));
  assert.match(block, /prepend\(dock\);return;/);
  assert.doesNotMatch(block, /explore\(|getSelection|prompt=/);
  assert.match(html, /form-action 'none'/);
  assert.ok(fs.existsSync("website/command-center.html"));
  assert.match(commandCenter, /href="buddy-failure-report\.html"/);
  assert.match(controller, /preview\.textContent = JSON\.stringify/);
  assert.match(controller, /form\.addEventListener\("input", \(\) => invalidate/);
  assert.match(controller, /form\.reset\(\)/);
  assert.match(controller, /prepareExport/);
  assert.match(controller, /verifyFailureReportExport/);
  assert.doesNotMatch(controller, /\bfetch\s*\(|localStorage|sessionStorage|innerHTML\s*=/);
});

test("shared repository controls on private reporting page expose navigation only", () => {
  const inserted = [];
  const loaded = [];
  class Element {
    constructor(tag) { this.tag = tag; this.children = []; }
    append(...children) { this.children.push(...children); }
    setAttribute(name, value) { this[name] = value; }
    addEventListener() { assert.fail("private report must not register exploration controls"); }
  }
  const body = { hasAttribute: name => name === "data-private-local-report" };
  const main = { prepend: dock => inserted.push(dock) };
  const document = { body, currentScript: {src: "https://example.invalid/website/repository-actions.js"},
    head: {append: node => loaded.push(node)}, readyState: "complete",
    createElement: tag => new Element(tag), querySelector: selector => selector === "main" ? main : null,
    addEventListener() { assert.fail("private report must not register selection or click handlers"); },
    querySelectorAll() { assert.fail("private report must not inspect headings or preview"); }
  };
  vm.runInNewContext(fs.readFileSync("website/repository-actions.js", "utf8"), {
    window: {getSelection() { assert.fail("private report must not inspect selection"); }}, document, URL,
    location: {pathname: "/website/buddy-failure-report.html"},
  });
  assert.equal(inserted.length, 1);
  const links = inserted[0].children[0].children;
  assert.deepEqual(Array.from(links, link => link.textContent), ["Command center", "All pages"]);
  assert.ok(Array.from(links).every(link => !link.href.includes("prompt=")));
  assert.equal(loaded[0].href, "https://example.invalid/website/repository-actions.css");
});

test("actual page controller invalidates edited drafts, requires private scopes, exports once, and clears on cancel", async () => {
  // A tiny DOM fixture runs the real controller module without a browser binary.
  // This verifies event/state wiring, not rendering or browser download acceptance.
  const fields = ["title", "details", "area", "severity", "expectedBehavior", "actualBehavior",
    "reproductionSteps", "diagnostics", "history", "include-diagnostics", "include-history"];
  const ids = [...fields, "report-form", "report-preview", "review-panel", "report-status",
    "export-report", "approve-text", "approve-diagnostics", "approve-history",
    "diagnostics-scope", "history-scope", "cancel-report"];
  class Element {
    constructor() { this.value = ""; this.checked = false; this.hidden = false; this.disabled = false; this.textContent = ""; }
    listeners = new Map();
    addEventListener(name, handler) {
      if (!this.listeners.has(name)) this.listeners.set(name, []);
      this.listeners.get(name).push(handler);
    }
    async emit(name) { for (const handler of this.listeners.get(name) ?? []) await handler({preventDefault(){}}); }
    remove() {}
  }
  const nodes = new Map(ids.map(id => [id, new Element()]));
  const get = id => nodes.get(id);
  get("report-form").reset = () => {
    for (const name of fields) { get(name).value = ""; get(name).checked = false; }
    get("area").value = "buddy";
    get("severity").value = "normal";
  };
  get("report-form").reset();
  const previousDocument = globalThis.document;
  const previousCreate = URL.createObjectURL, previousRevoke = URL.revokeObjectURL;
  let downloadedBlob = null, clicked = 0;
  globalThis.document = {
    getElementById: get,
    body:{append(){}},
    createElement(name){ assert.equal(name,"a"); const a = new Element(); a.click=()=>clicked++; return a; },
  };
  URL.createObjectURL = blob => { downloadedBlob = blob; return "blob:local-test"; };
  URL.revokeObjectURL = () => {};
  try {
    await import("../website/buddy-failure-report.js?dom-fixture");
    get("title").value = "Synthetic browser failure";
    get("details").value = "Observed error while creating the local preview.";
    get("diagnostics").value = "Status HTTP 500\nAuthorization: Bearer " + "x".repeat(25);
    get("history").value = "Selected conversation from user@example.invalid.";
    get("include-diagnostics").checked = true;
    get("include-history").checked = true;
    await get("report-form").emit("submit");
    assert.equal(get("review-panel").hidden, false);
    assert.match(get("report-preview").textContent, /HTTP 500/);
    assert.ok(!get("report-preview").textContent.includes("user@example.invalid"));
    assert.ok(!get("report-preview").textContent.includes("x".repeat(25)));
    for (const id of ["approve-text", "approve-diagnostics"]) {
      get(id).checked = true;
      await get(id).emit("change");
      assert.equal(get("export-report").disabled, true);
    }
    get("approve-history").checked = true;
    await get("approve-history").emit("change");
    assert.equal(get("export-report").disabled, false);
    get("details").value += " Changed input.";
    await get("report-form").emit("input");
    assert.equal(get("review-panel").hidden, true);
    assert.equal(get("export-report").disabled, true);
    await get("report-form").emit("submit");
    for (const id of ["approve-text", "approve-diagnostics", "approve-history"]) {
      get(id).checked = true;
      await get(id).emit("change");
    }
    await get("export-report").emit("click");
    assert.equal(clicked,1);
    const artifact = JSON.parse(await downloadedBlob.text());
    assert.equal((await verifyFailureReportExport(artifact)).externalDeliveryStatus, "NOT_ATTEMPTED");
    assert.deepEqual(artifact.receipt.approvedScopes, ["report_text", "diagnostics", "history"]);
    assert.match(get("report-status").textContent, /Nothing was submitted to support/);
    assert.equal(get("diagnostics").value, "");
    await get("export-report").emit("click");
    assert.equal(clicked,1);
    get("title").value="Second synthetic failure";
    get("details").value="Another synthetic report awaiting a review.";
    await get("report-form").emit("submit");
    await get("cancel-report").emit("click");
    assert.equal(get("title").value,"");
    assert.equal(get("report-preview").textContent,"");
    assert.equal(get("review-panel").hidden,true);
    assert.equal(clicked,1);
  } finally {
    if (previousDocument === undefined) delete globalThis.document;
    else globalThis.document = previousDocument;
    URL.createObjectURL = previousCreate;
    URL.revokeObjectURL = previousRevoke;
  }
});
