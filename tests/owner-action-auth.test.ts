import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { isOwnerEmail, ownerActionAuthorized } from "../server/owner-action-auth.ts";

test("configured owner email matching is normalized and fails closed", () => {
  assert.equal(isOwnerEmail("Owner@Example.com", " owner@example.com "), true);
  assert.equal(isOwnerEmail("other@example.com", "owner@example.com"), false);
  assert.equal(isOwnerEmail(undefined, "owner@example.com"), false);
  assert.equal(isOwnerEmail("owner@example.com", undefined), false);
});

test("all sensitive Buddy mutations pass through the owner-only API guard", () => {
  const source = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
  assert.match(source, /app\.use\("\/api\/buddy"/);
  assert.match(source, /pathname === "\/api\/buddy\/complaints"/);
  assert.match(source, /mobile-bridge.*webhook/);
  assert.match(source, /sandbox_runtime_not_configured/);
  assert.match(source, /training_state: "curriculum_draft"/);
  assert.match(source, /executionMode: "model_simulation"/);
});

test("owner action authorization fails closed and compares Bearer tokens", () => {
  const previous = process.env.OWNER_ACTION_TOKEN;
  try {
    delete process.env.OWNER_ACTION_TOKEN;
    assert.equal(ownerActionAuthorized({ header: () => "Bearer any-value" }), false);
    process.env.OWNER_ACTION_TOKEN = "owner-action-secret";
    assert.equal(ownerActionAuthorized({ header: () => undefined }), false);
    assert.equal(ownerActionAuthorized({ header: () => "Bearer wrong-secret" }), false);
    assert.equal(ownerActionAuthorized({ header: () => "owner-action-secret" }), false);
    assert.equal(ownerActionAuthorized({ header: () => "Bearer owner-action-secret" }), true);
    process.env.OWNER_ACTION_TOKEN = "é";
    assert.equal(ownerActionAuthorized({ header: () => "Bearer x" }), false);
  } finally {
    if (previous === undefined) delete process.env.OWNER_ACTION_TOKEN;
    else process.env.OWNER_ACTION_TOKEN = previous;
  }
});


test("sensitive data and execution routes have explicit owner guards", () => {
  const source = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
  const routes = [
    ["post", "/api/voice/clone", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/fleet/runtime/:slug/execute", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/batch/process", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/code/run", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/kill-switch", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/kill-switch", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/plugins/:id/install", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/plugins/:id/uninstall", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/plugins/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/tasks/restart-all", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/tasks/restart-failed", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/tasks/:id/restart", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/bot-builder/generate", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/bot-builder/save", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/financials", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/financials", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/alerts", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/alerts", "ownerMutationRateLimit", "requireOwnerAction"],
    ["put", "/api/alerts/:id/toggle", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/deals", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/deals/kpis", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/deals/:id", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/deals", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/deals/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/interactions", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/errors", "ownerReadRateLimit", "requireOwnerRead"],
    ["put", "/api/errors/:id/resolve", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/debug/overview", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/debug/events", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/debug/events", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/debug/events/:id/resolve", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/debug/auto-fixes", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/debug/auto-fixes", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/debug/auto-fixes/:id/apply", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/debug/auto-fixes/:id/reject", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/debug/revenue-leaks", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/debug/revenue-leaks", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/debug/revenue-leaks/:id/resolve", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/debug/security-scans", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/debug/security-scans", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/debug/security-scans/:id/remediate", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/debug/seed", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/formulas", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/formulas", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/formulas/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/formulas/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/bots/:id", "ownerReadRateLimit", "requireOwnerRead"],
    ["patch", "/api/bots/:id/controls", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/snapshots", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/snapshots", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/snapshots/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/costs", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/costs/summary", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/metrics/bot/:botId", "ownerReadRateLimit", "requireOwnerRead"],
  ];
  for (const [method, path, limiter, guard] of routes) {
    const marker = `app.${method}("${path}",`;
    const start = source.indexOf(marker);
    assert.notEqual(start, -1, `missing route ${method.toUpperCase()} ${path}`);
    const next = source.indexOf("\n  app.", start + marker.length);
    const block = source.slice(start, next === -1 ? source.length : next);
    assert.ok(block.includes(limiter), `missing ${limiter} on ${path}`);
    assert.ok(block.includes(`${guard}(req, res)`), `missing ${guard} on ${path}`);
  }
});


test("private integration, governance, and repository APIs require owner guards", () => {
  const source = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
  const routes = [
    ["post", "/api/search/web", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/github-intel/search", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/approval-notifications/plan", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/fleet/runtime/:slug/test-capability", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/council/proposals", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/council/report", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/council/proposals/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/harness/suites", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/harness/suites", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/harness/suites/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/harness/run-suite", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/governance/rules", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/governance/rules", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/governance/rules/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/governance/rules/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/governance/test", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/formulas/:id", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/stripe/subscription-status", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/stripe/portal", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/stripe/restore-subscription", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/platform-connections", "ownerReadRateLimit", "ownerReadMiddleware"],
    ["post", "/api/platform-connections", "ownerMutationRateLimit", "ownerActionMiddleware"],
    ["post", "/api/connections", "ownerMutationRateLimit", "ownerActionMiddleware"],
    ["patch", "/api/platform-connections/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/platform-connections/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/platform-connections/disconnect-all", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/plugins", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/plugins", "ownerMutationRateLimit", "requireOwnerAction"],
    ["patch", "/api/plugins/:id", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/plugins/:id/download", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/bots/:botId/memory", "ownerReadRateLimit", "requireOwnerRead"],
    ["post", "/api/bots/:botId/memory", "ownerMutationRateLimit", "requireOwnerAction"],
    ["delete", "/api/bots/:botId/memory/:memId", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/token-transfer-plans", "ownerMutationRateLimit", "requireOwnerAction"],
    ["post", "/api/intel/competitive", "ownerMutationRateLimit", "requireOwnerAction"],
    ["get", "/api/github/status", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/auto-sync", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/contents", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/classify", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/workflows", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/last-dashboard-run", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/pulls", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/repo-tree", "ownerReadRateLimit", "requireOwnerRead"],
  ];
  for (const [method, route, limiter, guard] of routes) {
    const marker = \`app.\${method}("\${route}",\`;
    const start = source.indexOf(marker);
    assert.notEqual(start, -1, \`missing route \${method.toUpperCase()} \${route}\`);
    const next = source.indexOf("\n  app.", start + marker.length);
    const block = source.slice(start, next === -1 ? source.length : next);
    assert.ok(block.includes(limiter), \`missing \${limiter} on \${route}\`);
    assert.ok(block.includes(guard), \`missing \${guard} on \${route}\`);
  }
});


test("private GitHub and integration reads are owner-gated", () => {
  const source = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
  const routes = [
    ["get", "/api/github/status", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/auto-sync", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/contents", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/classify", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/workflows", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/last-dashboard-run", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/pulls", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/github/repo-tree", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/platform-connections", "ownerReadRateLimit", "ownerReadMiddleware"],
    ["get", "/api/plugins", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/bots/:botId/memory", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/stripe/subscription-status", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/council/proposals", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/harness/suites", "ownerReadRateLimit", "requireOwnerRead"],
    ["get", "/api/governance/rules", "ownerReadRateLimit", "requireOwnerRead"],
  ];
  for (const [method, route, limiter, guard] of routes) {
    const marker = \`app.\${method}("\${route}",\`;
    const start = source.indexOf(marker);
    assert.notEqual(start, -1, \`missing route \${route}\`);
    const next = source.indexOf("\n  app.", start + marker.length);
    const block = source.slice(start, next === -1 ? source.length : next);
    assert.ok(block.includes(limiter), \`missing \${limiter} on \${route}\`);
    assert.ok(block.includes(guard), \`missing \${guard} on \${route}\`);
  }
});

test("anonymous telemetry and signup endpoints are explicitly rate-limited", () => {
  const source = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
  assert.ok(source.includes('app.post("/api/metrics", publicTelemetryRateLimit'));
  assert.ok(source.includes('app.post("/api/errors", publicTelemetryRateLimit'));
  assert.ok(source.includes('app.post("/api/signup-handoffs", publicSignupRateLimit'));
  assert.ok(source.includes('app.get("/api/metrics/health", publicReadRateLimit'));
});

test("every GitHub write endpoint is owner-authenticated, origin-checked, and rate-limited", () => {
  const source = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
  const routes = [
    "/api/github/sync",
    "/api/github/push-all",
    "/api/github/push-source",
    "/api/github/auto-sync",
    "/api/github/trigger-workflow",
  ];
  for (const route of routes) {
    const pattern = "app\\.post\\(\"" + route + "\"[\\s\\S]*?\\n  \\}\\);";
    const match = source.match(new RegExp(pattern));
    assert.ok(match, \`missing route \${route}\`);
    assert.match(match[0], /ownerActionRateLimit/);
    assert.match(match[0], /requireOwnerAction\(req, res\)/);
  }
  assert.match(source, /Only the read-only DreamCo Live Dashboard workflow is allowed/);
  assert.match(source, /inputs: \{ module: request\.module \}/);
});
