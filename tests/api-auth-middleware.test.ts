import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import { after, afterEach, before, test } from "node:test";
import express from "express";
import { rateLimit } from "express-rate-limit";

import { API_PUBLIC_ALLOWLIST, requireApiAuth } from "../server/api-auth.ts";
import { safeReturnTo } from "../client/src/lib/conversation-auth.ts";
import { api } from "../shared/routes.ts";

const SECRET = "test-session-secret-for-api-auth";
const saved = { ...process.env };
let server: http.Server;
let port = 0;

function cookie(payload: object, secret = SECRET) {
  const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return `buddy_auth_session=${body}.${createHmac("sha256", secret).update(body).digest("base64url")}`;
}
const inAnHour = () => Math.floor(Date.now() / 1000) + 3600;
const signedIn = () => cookie({ provider: "google", sub: "user-1", exp: inAnHour() });

function call(method: string, path: string, headers: Record<string, string> = {}): Promise<number> {
  return new Promise((resolve, reject) => {
    http
      .request({ host: "127.0.0.1", port, method, path, headers: { host: "buddy.example", ...headers } }, (res) => {
        res.resume();
        res.on("end", () => resolve(res.statusCode ?? 0));
      })
      .on("error", reject)
      .end();
  });
}

/** Every `/api` route written in the server source, including those that use the shared route table. */
function registeredRoutes(): Array<{ method: string; path: string }> {
  const files = readdirSync("server", { recursive: true, encoding: "utf8" }).filter((file) => file.endsWith(".ts"));
  const found: Array<{ method: string; path: string }> = [];
  for (const file of files) {
    const source = readFileSync(`server/${file}`, "utf8");
    for (const match of source.matchAll(/\bapp\.(get|post|put|patch|delete)\(\s*(?:["'`](\/api\/[^"'`]+)["'`]|api\.([\w.]+)\.path)/g)) {
      const shared = match[3]?.split(".").reduce<any>((node, key) => node[key], api);
      found.push({ method: match[1].toUpperCase(), path: match[2] ?? shared.path });
    }
  }
  return found;
}
const sample = (path: string) => path.replace(/:(\w+)/g, (_all, name) => (name === "provider" ? "google" : "1"));

const PUBLIC_ROUTES = [
  "GET /api/auth/:provider/callback", "GET /api/auth/:provider/start", "GET /api/auth/providers", "GET /api/auth/session",
  "GET /api/bots", "GET /api/bots/division/:division",
  "GET /api/buddy/ai-organizations", "GET /api/buddy/behavior/catalog", "GET /api/buddy/calculators",
  "GET /api/buddy/connected-life/catalog", "GET /api/buddy/creative-production-group", "GET /api/buddy/creator-showrunner",
  "GET /api/buddy/distribution", "GET /api/buddy/divisions/production-registry", "GET /api/buddy/expert-mode/catalog",
  "GET /api/buddy/features", "GET /api/buddy/government/resources", "GET /api/buddy/lead-system", "GET /api/buddy/media/engines",
  "GET /api/buddy/media/quality/catalog", "GET /api/buddy/model-benchmarks/catalog-audit", "GET /api/buddy/models/connections",
  "GET /api/buddy/models/demand-ontology", "GET /api/buddy/models/encyclopedia", "GET /api/buddy/models/progress",
  "GET /api/buddy/open-core/catalog", "GET /api/buddy/open-core/learning-strategies", "GET /api/buddy/open-model-lab/catalog",
  "GET /api/buddy/open-secure-ai-defense/catalog", "GET /api/buddy/platform-expansion", "GET /api/buddy/practice/catalog",
  "GET /api/buddy/repository-test-registry", "GET /api/buddy/resources/onboarding-catalog", "GET /api/buddy/self-improvement/catalog",
  "GET /api/buddy/workforce", "GET /api/data-packages", "GET /api/empire/divisions", "GET /api/empire/overview",
  "GET /api/fleet/runtime/health", "GET /api/gmail/connect/callback", "GET /api/health", "GET /api/local-test/status",
  "GET /api/ready", "GET /api/stripe/checkout-availability", "GET /api/stripe/products", "GET /api/stripe/publishable-key",
  "GET /api/voice/voices", "POST /api/auth/sign-out", "POST /api/buddy/mobile-bridge/:ownerId/:deviceId/webhook",
  "POST /api/buddy/route-capability", "POST /api/signup-handoffs", "POST /api/stripe/webhook",
];

before(async () => {
  const app = express();
  // Generous limit: this test calls every route once without a credential.
  app.use(rateLimit({ windowMs: 60_000, limit: 10_000, standardHeaders: true, legacyHeaders: false }));
  app.use("/api", requireApiAuth());
  app.use((_req, res) => res.sendStatus(200));
  server = app.listen(0, "127.0.0.1");
  await new Promise((resolve) => server.once("listening", resolve));
  port = (server.address() as AddressInfo).port;
});
after(() => server.close());
afterEach(() => {
  process.env = { ...saved };
});

test("without a credential, only the reviewed public routes answer", async () => {
  process.env.AUTH_SESSION_SECRET = SECRET;
  const routes = registeredRoutes();
  assert.ok(routes.length > 250, `only ${routes.length} routes found`);
  const open = new Set<string>();
  for (const { method, path } of routes) {
    const status = await call(method, sample(path));
    if (status === 200) open.add(`${method} ${path}`);
    else assert.equal(status, 401, `${method} ${path}`);
  }
  assert.deepEqual([...open].sort(), [...PUBLIC_ROUTES].sort());
});

test("each credential the server issues is accepted, and nothing else is", async () => {
  process.env.AUTH_SESSION_SECRET = SECRET;
  process.env.OWNER_ACTION_TOKEN = "owner-action-token";
  process.env.OWNER_BILLING_TOKEN = "owner-billing-token";
  const path = "/api/buddy/agent-run";
  assert.equal(await call("POST", path), 401);
  assert.equal(await call("POST", path, { cookie: signedIn() }), 200);
  assert.equal(await call("POST", path, { authorization: "Bearer owner-action-token" }), 200);
  assert.equal(await call("POST", path, { authorization: "Bearer owner-billing-token" }), 200);
  assert.equal(await call("POST", path, { authorization: "Bearer wrong" }), 401);
  assert.equal(await call("POST", path, { cookie: cookie({ provider: "google", sub: "user-1", exp: 1 }) }), 401);
  assert.equal(await call("POST", path, { cookie: cookie({ provider: "google", sub: "user-1", exp: inAnHour() }, "forged") }), 401);
});

test("with no secrets configured, private routes stay closed", async () => {
  for (const name of ["AUTH_SESSION_SECRET", "OWNER_ACTION_TOKEN", "OWNER_BILLING_TOKEN"]) delete process.env[name];
  assert.equal(await call("GET", "/api/tasks", { cookie: cookie({ provider: "google", sub: "a", exp: inAnHour() }, "") }), 401);
  assert.equal(await call("GET", "/api/tasks", { authorization: "Bearer " }), 401);
});

test("look-alike paths and other methods do not inherit public access", async () => {
  for (const [method, path] of [
    ["POST", "/api/bots"], ["GET", "/API/TASKS"], ["GET", "/api/bots/1"], ["GET", "/api/health/extra"], ["DELETE", "/api/stripe/products"],
    ["POST", "/api/buddy/mobile-bridge/registrations"], ["GET", "/api/empire/settings/kill_switch"], ["PUT", "/api/empire/settings/kill_switch"],
  ]) assert.equal(await call(method, path), 401, `${method} ${path}`);
});

test("local test mode opens only for the same computer, and never in production", async () => {
  process.env.DREAMCO_ENABLE_LOCAL_TEST_ACCOUNT = "1";
  process.env.NODE_ENV = "development";
  const host = `localhost:${port}`;
  assert.equal(await call("POST", "/api/tasks", { host }), 200);
  assert.equal(await call("POST", "/api/tasks", { host, origin: `http://${host}`, "sec-fetch-site": "same-origin" }), 200);
  assert.equal(await call("POST", "/api/tasks", { host: "buddy.example" }), 401, "DNS rebinding");
  assert.equal(await call("POST", "/api/tasks", { host, "x-forwarded-for": "203.0.113.9" }), 401, "behind a proxy");
  assert.equal(await call("POST", "/api/tasks", { host, origin: "https://evil.example" }), 401, "another site");
  assert.equal(await call("POST", "/api/tasks", { host, "sec-fetch-site": "cross-site" }), 401, "another site");
  process.env.NODE_ENV = "production";
  assert.equal(await call("POST", "/api/tasks", { host }), 401);
});

test("the server mounts the guard before its routes, and shared data is owner-only to change", () => {
  const index = readFileSync("server/index.ts", "utf8");
  const guard = index.indexOf('app.use("/api", requireApiAuth())');
  assert.ok(guard > index.indexOf("app.use('/api/stripe/webhook'"));
  assert.ok(guard > 0 && guard < index.indexOf('"/api/superbots"') && guard < index.indexOf("registerRoutes(httpServer, app)"));
  const routes = readFileSync("server/routes.ts", "utf8");
  for (const route of [
    "post(api.bots.create.path", "put(api.bots.update.path", "post(api.bots.setDefault.path", 'post("/api/bots/normalize"',
    "post(api.tasks.create.path", "put(api.tasks.update.path", "delete(api.tasks.delete.path", "post(api.tasks.run.path",
    "put(api.empire.settings.set.path",
  ]) assert.ok(routes.includes(`app.${route}, ownerMutationRateLimit, sharedStateMiddleware,`), route);
  assert.match(routes, /bots\.map\(\(bot\) => \(\{ \.\.\.bot, systemPrompt: "" \}\)\)/);
  for (const entry of API_PUBLIC_ALLOWLIST) assert.ok(entry.reason.length > 10 && entry.pattern.source.startsWith("^") && entry.pattern.source.endsWith("$"));
});

test("sign-in returns only to this app's own pages", () => {
  const origin = "https://buddy.example";
  assert.equal(safeReturnTo("/c/7?x=1#end", origin), "/c/7?x=1#end");
  for (const value of [null, "", "https://evil.example/", "//evil.example", "/\\evil.example", "/api/tasks", "/sign-in.html"]) {
    assert.equal(safeReturnTo(value, origin), "/", String(value));
  }
});
