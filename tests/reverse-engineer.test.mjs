import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { deflateRawSync } from "node:zlib";
await import("../website/reverse-reader.js");
await import("../website/reverse-studio.js");
const { DreamReader: R, DreamStudy: S } = globalThis;
const text = (value) => new TextEncoder().encode(value);
const page = '<title>Shop</title><form><input name="email" placeholder="Your name"><input name="token" type="hidden"><select name="day"></select><button>Book now</button></form>';

function zip(files) {
  const parts = [];
  const list = [];
  let at = 0;
  for (const [name, body] of Object.entries(files)) {
    const packed = deflateRawSync(Buffer.from(body));
    const head = Buffer.alloc(30);
    head.writeUInt32LE(0x04034b50, 0); head.writeUInt16LE(8, 8); head.writeUInt32LE(packed.length, 18); head.writeUInt32LE(body.length, 22); head.writeUInt16LE(name.length, 26);
    const row = Buffer.alloc(46);
    row.writeUInt32LE(0x02014b50, 0); row.writeUInt16LE(8, 10); row.writeUInt32LE(packed.length, 20); row.writeUInt32LE(body.length, 24); row.writeUInt16LE(name.length, 28); row.writeUInt32LE(at, 42);
    parts.push(head, Buffer.from(name), packed);
    list.push(row, Buffer.from(name));
    at += 30 + name.length + packed.length;
  }
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(Object.keys(files).length, 10); end.writeUInt32LE(at, 16);
  return new Uint8Array(Buffer.concat([...parts, ...list, end]));
}

test("it reads a zip of code: forms, requests, parts and libraries", async () => {
  const report = await R.read(zip({ "a/app.js": "const e=require('express');// app.get('/fake')\napp.get('/orders/:id', f);app.post('/pay', pay);function pay(){}", "a/index.html": page, "node_modules/x/i.js": "function hidden(){}" }), "shop.zip");
  assert.deepEqual(report.routes, ["GET /orders/:id", "POST /pay"]);
  assert.deepEqual(report.forms, [["Your name", "day"]]);
  assert.deepEqual(report.imports, ["express"]);
  assert.ok(!report.functions.includes("hidden"));
  assert.match(R.answer(report, "what does the form ask for?"), /Your name, day/);
  assert.equal(R.answer(report, "who is the prime minister?"), null);
});

test("it reads service descriptions, recordings and tables", async () => {
  const api = await R.read(text(JSON.stringify({ openapi: "3.0.0", info: { title: "Cuts" }, paths: { "/bookings": { get: {}, post: {} } } })), "api.json");
  assert.deepEqual(api.routes, ["GET /bookings", "POST /bookings"]);
  const har = await R.read(text(JSON.stringify({ log: { entries: [{ request: { method: "GET", url: "https://x.test/user/123?token=abc" } }] } })), "a.har");
  assert.deepEqual(har.routes, ["GET /user/{id}"]);
  assert.ok(!JSON.stringify(har).includes("abc"));
  assert.deepEqual((await R.read(text("name,price\nFade,30"), "cuts.csv")).tables, { cuts: ["name", "price"] });
});

test("secrets are hidden and damaged files never crash it", async () => {
  assert.ok(!JSON.stringify(R.readable(text("xx password=hunter2 me@shop.com"))).match(/hunter2|me@shop/));
  for (const start of ["\x7fELF\x02\x01", "MZ", "PK\x03\x04", "SQLite format 3\0", "\0asm\x01\0\0\0", "GGUF", "dex\n", "RIFF1234WAVE", "\x89PNG"]) {
    for (const tail of [0, 0xff, 7]) {
      const bytes = new Uint8Array(600).fill(tail);
      bytes.set([...start].map((c) => c.charCodeAt(0)));
      assert.equal((await R.read(bytes, "bad")).ran, false);
    }
  }
  await assert.rejects(R.read(new Uint8Array(), "empty"), /empty/);
});

test("a zip that lies about its size is stopped", async () => {
  const bytes = zip({ "a.js": "x".repeat(200000) });
  const at = Buffer.from(bytes).indexOf(Buffer.from([0x50, 0x4b, 1, 2]));
  new DataView(bytes.buffer, bytes.byteOffset).setUint32(at + 24, 10, true);
  assert.match((await R.read(bytes, "bomb.zip")).label, /Zip/);
});

async function study() {
  const report = await R.read(text(page), "page.html");
  let p = S.addFile(S.start("Barber booking", "website", "own"), report, R.facts(report));
  p = S.addNote(p, "When I pick a day, it shows the free times");
  return S.draft(p);
}

test("the whole method: study, rules, your changes, build, prove", async () => {
  let p = await study();
  assert.ok(p.rules.length >= 4 && p.rules.every((r) => r.from.length && !r.agreed), "drafts are not trusted until a person agrees");
  assert.throws(() => S.brief(p), /Agree on 3/);
  for (const rule of p.rules) p = S.setRule(p, rule.id, { agreed: true });
  assert.throws(() => S.brief(p), /2 more changes/);
  p = S.setYours(p, ["Book by talking", "Works with no internet"], "It is for barbers who work alone from a phone.");
  const brief = S.brief(p);
  assert.match(brief, /Book by talking/);
  assert.match(brief, /When I pick a day, it shows the free times/i);
  assert.equal(S.status(p).finished, false, "a plan is not a finished product");
  for (const rule of p.rules) p = S.setRule(p, rule.id, { result: "pass" });
  assert.match(S.status(p).next, /isn't a copy/);
  p.copy_check = { ok: true, text: "fine" };
  assert.equal(S.status(p).finished, true);
  p = S.setRule(p, p.rules[0].id, { then: "something new" });
  assert.equal(S.status(p).finished, false, "changing a rule means testing it again");
});

test("it needs a right to study, and using something normally does not open its code", async () => {
  assert.throws(() => S.start("X", "website", ""), /why/);
  assert.throws(() => S.start("X", "website", "permission", ""), /who said yes/i);
  const report = await R.read(text("function a(){}"), "a.js");
  assert.throws(() => S.addFile(S.start("X", "website", "public"), report, []), /normal way/);
});

test("the copy check catches copying, even with new comments, and passes original work", () => {
  const code = (seed) => Array.from({ length: 60 }, (_, i) => `const part${seed}_${i} = make${(i * seed) % 7}(${i + seed}, "w${seed * i}") + rate${seed};`).join("\n");
  assert.equal(S.compare(code(3), "// all mine\n" + code(3)).ok, false);
  assert.equal(S.compare(code(3), code(5) + code(3).slice(0, 1800)).ok, false);
  assert.equal(S.compare(code(3), code(5)).ok, true);
  assert.throws(() => S.compare("a", "b"), /fair check/);
});

test("saved studies come back, and tampered ones cannot claim they passed", async () => {
  const p = await study();
  assert.deepEqual(S.load(JSON.parse(JSON.stringify(p))), p);
  assert.equal(S.load({ ...p, copy_check: { ok: true, text: "x" } }).copy_check, undefined);
  for (const bad of [null, {}, { ...p, right: "none" }, { ...p, rules: "x" }]) assert.throws(() => S.load(bad));
});

test("the page is connected, private, and needs no outside tool", () => {
  const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), "utf8");
  for (const file of ["reverse-reader.js", "reverse-studio.js", "reverse-fetch.js", "reverse-engineer.js"]) {
    assert.ok(read("reverse-engineer.html").includes(`src="${file}"`));
    // Only reverse-fetch.js may touch the network, and only to read a link the user pasted.
    assert.doesNotMatch(read(file), /XMLHttpRequest|sendBeacon|WebSocket|innerHTML|\beval\(/);
    if (file !== "reverse-fetch.js") assert.doesNotMatch(read(file), /\bfetch\(/);
  }
  assert.ok(read("nav.js").includes("'reverse-engineer.html'") && read("buddy.js").includes("reverse-engineer.html#study="));
});

await import("../website/reverse-fetch.js");
const F = globalThis.DreamFetch;
const reply = (body, type = "text/plain") => ({
  ok: true, status: 200,
  headers: { get: (name) => name === "content-type" ? type : null },
  json: async () => JSON.parse(body),
  arrayBuffer: async () => text(body).buffer,
});

test("fetch plan: GitHub file, repo and plain links; unsafe links refused", () => {
  assert.equal(F.plan("https://github.com/o/r/blob/main/src/app.js").fetchUrl,
    "https://raw.githubusercontent.com/o/r/main/src/app.js");
  assert.deepEqual(F.plan("https://github.com/o/r").kind, "github-repo");
  assert.equal(F.plan("https://example.com/page").name, "index.html");
  assert.throws(() => F.plan("ftp://example.com/x.js"), /Only http/);
  assert.throws(() => F.plan("https://user:pass@example.com/x.js"), /password/);
});

test("fetch and analyze a raw code file without running it", async () => {
  const got = await F.fetchAndAnalyze("https://raw.githubusercontent.com/o/r/main/app.js", {
    fetchImpl: async () => reply("app.get('/orders', list); function list() {}"),
  });
  assert.equal(got.items.length, 1);
  assert.deepEqual(got.items[0].report.routes, ["GET /orders"]);
  assert.ok(got.items[0].facts.some((fact) => fact.kind === "routes"));
});

test("fetch and analyze a GitHub repository, skipping vendored code", async () => {
  const tree = JSON.stringify({ tree: [
    { type: "blob", path: "src/app.py", size: 40 },
    { type: "blob", path: "node_modules/x/index.js", size: 10 },
    { type: "blob", path: "packages/a/vendor/y.js", size: 10 },
    { type: "blob", path: "src/app.min.js", size: 10 },
    { type: "blob", path: "big.js", size: 999999 },
  ] });
  const got = await F.fetchAndAnalyze("https://github.com/o/r", {
    fetchImpl: async (url) => url.includes("/git/trees/") ? reply(tree, "application/json")
      : url.includes("api.github.com/repos/") ? reply(JSON.stringify({ default_branch: "main" }), "application/json")
      : reply("def book():\n    pass\n"),
  });
  assert.deepEqual(got.items.map((item) => item.name), ["app.py"]);
  assert.ok(got.items[0].report.functions.includes("book"));
});

test("a site that blocks cross-site reading gets an honest fallback", async () => {
  await assert.rejects(
    F.fetchAndAnalyze("https://example.com/app.js", { fetchImpl: async () => { throw new TypeError("Failed to fetch"); } }),
    /would not let this page read/);
  await assert.rejects(
    F.fetchAndAnalyze("https://example.com/missing.js", { fetchImpl: async () => ({ ok: false, status: 404, headers: { get: () => null } }) }),
    /nothing is there/);
});
