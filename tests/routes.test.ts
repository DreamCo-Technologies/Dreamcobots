import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";

const routesSource = readFileSync(resolve(process.cwd(), "server/routes.ts"), "utf8");

function routeBlock(startMarker: string, endMarker: string): string {
  const start = routesSource.indexOf(startMarker);
  assert.notEqual(start, -1, "route registration must exist");
  const end = routesSource.indexOf(endMarker, start);
  assert.notEqual(end, -1, "route block must have a following registration");
  return routesSource.slice(start, end);
}

test("arena telemetry route is authenticated and reads the generated snapshot only", () => {
  const block = routeBlock(
    'app.get("/api/buddy/arena/telemetry"',
    'app.post("/api/buddy/code/dispatch"',
  );
  assert.match(block, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(block, /readArenaTelemetrySnapshot\(\)/);
  assert.match(block, /status\(503\)/);
  assert.match(block, /live_database_connected: false/);
  assert.match(block, /production_ready: false/);
  assert.doesNotMatch(block, /fetch\s*\(/);
});

test("code dispatch route enforces OAuth, same-origin, strict schema and a fail-closed plan", () => {
  const block = routeBlock(
    'app.post("/api/buddy/code/dispatch"',
    'app.get("/api/buddy/model-benchmarks/catalog-audit"',
  );
  assert.match(block, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(block, /isSameOriginRequest\(req\)/);
  assert.match(block, /buddyCodeDispatchRequestSchema\.safeParse\(req\.body\)/);
  assert.match(block, /buildCodeDispatchPlan\(parsed\.data\)/);
  assert.match(block, /dispatch_performed: false/);
  assert.match(block, /statusCode/);
  assert.doesNotMatch(block, /fetch\s*\(/);
});
