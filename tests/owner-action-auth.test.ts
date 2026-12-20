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
  assert.match(source, /mobile-bridge\\/\[\^/\]\+\\/\[\^/\]\+\\/webhook/);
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
  } finally {
    if (previous === undefined) delete process.env.OWNER_ACTION_TOKEN;
    else process.env.OWNER_ACTION_TOKEN = previous;
  }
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
