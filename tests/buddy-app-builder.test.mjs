import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import vm from "node:vm";
import { startMockModel } from "./support/mock-coding-model.mjs";
await import("../website/app-builder-core.js");
await import("../website/app-builder-starters.js");
const { DreamApp: A, DreamStarters } = globalThis;
const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), "utf8");
let mock;
before(async () => { mock = await startMockModel(); });
after(() => mock.server.close());
const link = () => ({ kind: "other", address: mock.address + "/v1", model: "test-coder", key: "k" });

test("a model's streamed answer becomes files, in both real formats", async () => {
  for (const to of [link(), { kind: "ollama", address: mock.address, model: "qwen" }]) {
    let text = "";
    const made = await A.build(to, "a counter", null, { onText: (now) => { text = now; } });
    assert.deepEqual(Object.keys(made.files), ["index.html", "style.css", "app.js"]);
    assert.match(made.files["index.html"], /Café counter ☕/);
    assert.equal(made.said, "I made a counter that remembers its number.");
    assert.equal(made.requests, 1);
    assert.match(text, /END FILE/);
  }
  assert.equal(mock.seen.at(-1).body.options.num_ctx, 32768);
  assert.equal(mock.seen.at(-2).key, "Bearer k");
});

test("a cut-off answer is finished and an unusable one is asked for again", async () => {
  const whole = await A.build(link(), "a counter", null);
  const long = await A.build(link(), "longanswer", null);
  assert.deepEqual(long.files, whole.files);
  assert.equal(long.requests, 2);
  const steps = [];
  assert.equal((await A.build(link(), "badreply", null, { onStep: (step) => steps.push(step) })).requests, 2);
  assert.match(steps[1], /weren't usable/);
});

test("changes keep the other files, and only the project and requests are sent", async () => {
  const { files } = await A.build(link(), "a counter", null);
  const made = await A.build(link(), "count by two", files, { history: ["a counter"] });
  assert.deepEqual(made.changed, ["app.js"]);
  assert.equal(made.files["style.css"], files["style.css"]);
  assert.match(made.files["app.js"], /count \+= 2/);
  const sent = mock.seen.at(-1).body.messages;
  assert.equal(sent.length, 2);
  assert.match(sent[1].content, /=== FILE: app\.js ===[\s\S]*- a counter[\s\S]*Change: count by two/);
});

test("problems are explained, and nothing is used from a failed answer", async () => {
  await assert.rejects(A.build(link(), "limitplease", null), { kind: "limit" });
  await assert.rejects(A.build(link(), "midway", null), /stopped with a problem: Provider returned error/);
  await assert.rejects(A.build({ kind: "ollama", address: "http://127.0.0.1:1", model: "m" }, "x", null), { kind: "offline" });
  const stop = new AbortController();
  stop.abort();
  await assert.rejects(A.build(link(), "x", null, { signal: stop.signal }), { kind: "stopped" });
  for (const [status, kind] of [[401, "signin"], [402, "balance"], [404, "model"], [500, "service"]]) {
    await assert.rejects(A.stream(link(), [], { fetch: async () => new Response("{}", { status }) }), { kind });
  }
});

test("Buddy never uses a paid OpenRouter model, and falls back only to a free one", async () => {
  const calls = [];
  const get = async (address, options) => { calls.push({ address, body: JSON.parse(options.body) }); return new Response('data: {"choices":[{"delta":{"content":"hi"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'); };
  await assert.rejects(A.stream({ kind: "openrouter", model: "openai/big" }, [], { fetch: get }), /costs money/);
  assert.equal(calls.length, 0);
  await A.stream({ kind: "openrouter", model: "x/coder:free", key: "k" }, [], { fetch: get });
  assert.equal(calls[0].address, "https://openrouter.ai/api/v1/chat/completions");
  assert.deepEqual(calls[0].body.models, ["x/coder:free", "openrouter/free"]);
  const row = (id, prompt, context_length) => ({ id, name: id, pricing: { prompt, completion: prompt }, context_length });
  assert.deepEqual(A.freeModels({ data: [row("a/chat:free", "0", 200000), row("b/coder:free", "0", 64000), row("c/coder", "0.1", 64000), row("d/tiny:free", "0", 4096)] }).map((m) => m.id), ["b/coder:free", "a/chat:free"]);
});

test("sign-in uses a one-way code, and the secret is only sent to finish", async () => {
  const flow = await A.signIn("https://example.org/app-builder.html");
  const query = new URL(flow.address).searchParams;
  const digest = Buffer.from(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(flow.secret))).toString("base64url");
  assert.equal(query.get("code_challenge"), digest);
  assert.equal(query.get("code_challenge_method"), "S256");
  assert.ok(!flow.address.includes(flow.secret));
  const key = await A.finishSignIn("abc", flow.secret, async (address, options) => {
    assert.equal(address, "https://openrouter.ai/api/v1/auth/keys");
    assert.deepEqual(JSON.parse(options.body), { code: "abc", code_verifier: flow.secret, code_challenge_method: "S256" });
    return Response.json({ key: "made-up" });
  });
  assert.equal(key, "made-up");
  await assert.rejects(A.finishSignIn("abc", "x", async () => new Response("{}", { status: 403 })), { kind: "signin" });
});

test("messy answers are read, and unsafe or missing files are refused", () => {
  assert.equal(A.readFiles("<think>=== FILE: x.js ===</think>\n```html\n<!doctype html><p>hi</p>\n```").files["index.html"], "<!doctype html><p>hi</p>\n");
  assert.deepEqual(Object.keys(A.readFiles("=== FILE: a.css ===\n```css\nb{}\n```\n=== END FILE ===").files), ["a.css"]);
  assert.equal(A.readFiles("=== FILE: index.html ===\n<p>cut").unfinished, "index.html");
  for (const bad of ["../x.js", "/etc/passwd", "a/../b.js", ".env", "x.exe", "a b.js", "a//b.js"]) assert.equal(A.safeName(bad), null, bad);
  assert.match(A.check({ "index.html": '<script src="gone.js"></script>' })[0], /gone\.js, which does not exist/);
  assert.match(A.check({ "index.html": "<p>", "app.js": "// ... rest of the code here" })[0], /leaves out code/);
  assert.throws(() => A.safeAddress("http://example.org/v1"), /https/);
  assert.throws(() => A.safeAddress("https://a:b@example.org"), /https/);
  assert.equal(A.safeAddress("http://127.0.0.1:11434/"), "http://127.0.0.1:11434");
});

test("the preview joins files, closes the network and can't be broken out of", () => {
  const files = { "index.html": '<!doctype html><head><link rel="stylesheet" href="./s.css"><script defer src="a.js"></script></head><body><img src="i.svg"><a href="b.html">b</a></body>', "s.css": "p{}</style><b>", "a.js": 'x="</script><b>$&"', "i.svg": "<svg/>", "b.html": "<p>b</p>" };
  const page = A.join(files);
  assert.ok(page.indexOf("<script>") > page.indexOf("<img"), "a deferred script runs after the page");
  assert.match(page, /<\\\/script><b>\$&/);
  assert.match(page, /<\\\/style><b>/);
  assert.match(page, /data:image\/svg\+xml,%3Csvg/);
  const shown = A.preview(files, "index.html", { saved: { a: "</script><script>alert(1)" }, token: "t" });
  assert.ok(shown.startsWith("<!doctype html><meta http-equiv=\"Content-Security-Policy\""));
  assert.match(shown, /connect-src data: blob:;/);
  assert.ok(!shown.includes("</script><script>alert(1)"));
  assert.match(A.preview(files, "index.html", { internet: true }), /connect-src data: blob: https:;/);
  assert.equal(A.localName("../b.html?x#y", "pages/a.html"), "b.html");
  assert.equal(A.localName("https://x.org/a.html"), null);
});

test("starters are complete and their code is valid", () => {
  for (const starter of DreamStarters) {
    assert.deepEqual(A.check(starter.files), [], starter.name);
    new vm.Script(starter.files["app.js"]);
  }
});

test("the zip opens in an ordinary unzip program", async () => {
  const at = join(mkdtempSync(join(tmpdir(), "buddy-")), "a.zip");
  writeFileSync(at, Buffer.from(await A.zip({ "index.html": "héllo\n", "pages/a.css": "" }).arrayBuffer()));
  const out = execFileSync("python3", ["-I", "-c", "import sys,zipfile;z=zipfile.ZipFile(sys.argv[1]);assert z.testzip() is None;print(z.namelist(),z.read('index.html').decode())", at], { encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf8" } });
  assert.match(out, /\['index\.html', 'pages\/a\.css'\] héllo/);
});

test("Buddy chat takes app requests and leaves other work alone", () => {
  for (const yes of ["build me a website for my plumbing business", "Buddy, make a simple tip calculator", "can you make me a habit tracker app with charts", "build an app"]) assert.ok(A.wants(yes), yes);
  for (const no of ["create a business plan for a dog walking app", "make a logo for my site", "fix the app in this repo", "create a list of app ideas", "write a contract", "what is the best app"]) assert.ok(!A.wants(no), no);
  assert.match(read("buddy.js"), /app-builder\.html#idea=/);
});

test("the page keeps model code away from the site and is in the menu", () => {
  const page = read("app-builder.html");
  assert.match(page, /sandbox="allow-scripts allow-forms allow-modals"/);
  for (const script of ["app-builder-core.js", "app-builder-starters.js", "app-builder.js"]) assert.ok(page.includes(`src="${script}"`));
  assert.ok(read("nav.js").includes("'app-builder.html'"));
  assert.match(read("service-worker.js"), /searchParams\.has\('code'\)\) return/);
});

test("publish pack adds GitHub Pages workflow, README and entry page", () => {
  const pack = globalThis.DreamApp.publishPack({ "home.html": "<h1>Hi</h1>", "app.js": "1" }, "Barber bookings");
  assert.match(pack[".github/workflows/pages.yml"], /deploy-pages/);
  assert.match(pack["README.md"], /# Barber bookings/);
  assert.match(pack["README.md"], /no server, database, accounts or payments/);
  assert.match(pack["index.html"], /url=home\.html/);
  assert.equal(pack[".nojekyll"], "");
  const kept = globalThis.DreamApp.publishPack({ "index.html": "<h1>Mine</h1>" }, "x");
  assert.equal(kept["index.html"], "<h1>Mine</h1>");
});

test("connect is one tap: build connects, keeps the request, builds on return", () => {
  const js = read("app-builder.js");
  assert.match(read("app-builder.html"), /Connect free model &amp; build/);
  assert.match(js, /await connect\(\);/);
  assert.match(js, /Building your request now/);
});
