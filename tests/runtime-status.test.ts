import test from "node:test";
import assert from "node:assert/strict";
import {
  buildReadinessSnapshot,
  buildRuntimeMode,
  createRouteRuntimeStatus,
} from "../server/runtime-status.ts";

test("DATABASE_URL alone never reports the full route runtime", () => {
  const status = createRouteRuntimeStatus();
  assert.equal(buildRuntimeMode(true, status.snapshot()), "health-only");
  status.markUnavailable();
  assert.equal(buildRuntimeMode(true, status.snapshot()), "health-only");
  assert.equal(status.snapshot().failureCode, "route_registration_failed");
});

test("full runtime requires successful route registration and database configuration", () => {
  const status = createRouteRuntimeStatus();
  status.markInitialized();
  assert.equal(buildRuntimeMode(true, status.snapshot()), "full");
  assert.equal(buildRuntimeMode(false, status.snapshot()), "health-only");
});

test("readiness requires database health, route registration, and billing configuration", () => {
  const status = createRouteRuntimeStatus();
  status.markInitialized();
  const ready = buildReadinessSnapshot({
    databaseConfigured: true,
    databaseHealthy: true,
    stripeConfigured: true,
    stripeWebhookConfigured: true,
    routeRuntime: status.snapshot(),
  });
  assert.equal(ready.ready, true);
  for (const override of [
    { databaseConfigured: false },
    { databaseHealthy: false },
    { stripeConfigured: false },
    { stripeWebhookConfigured: false },
  ]) {
    assert.equal(buildReadinessSnapshot({
      databaseConfigured: true,
      databaseHealthy: true,
      stripeConfigured: true,
      stripeWebhookConfigured: true,
      routeRuntime: status.snapshot(),
      ...override,
    }).ready, false);
  }
});

test("readiness fails when route registration is unavailable", () => {
  const status = createRouteRuntimeStatus();
  status.markUnavailable();
  const result = buildReadinessSnapshot({
    databaseConfigured: true,
    databaseHealthy: true,
    stripeConfigured: true,
    stripeWebhookConfigured: true,
    routeRuntime: status.snapshot(),
  });
  assert.equal(result.ready, false);
  assert.equal(result.checks.routeRuntimeFailure, "route_registration_failed");
});
