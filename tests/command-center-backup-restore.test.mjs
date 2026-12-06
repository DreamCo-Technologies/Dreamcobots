import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const routes = fs.readFileSync("server/routes.ts", "utf8");
const page = fs.readFileSync("website/buddy-command-center.html", "utf8");
const script = fs.readFileSync("website/buddy-command-center.js", "utf8");

test("backup export is authenticated, owner-scoped, bounded, and portable", () => {
  const start = routes.indexOf('app.get("/api/command-center/export"');
  const end = routes.indexOf("const commandCenterRestoreSchema", start);
  assert.ok(start >= 0 && end > start);
  const route = routes.slice(start, end);
  assert.match(route, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(route, /owner_id = \$\{identity\.ownerId\}/);
  assert.match(route, /limit\(5001\)/);
  assert.match(route, /records: records\.map\(\(\{ recordType, recordKey, source, status, payload, createdAt, updatedAt \}\)/);
  const exportedRecordShape = route.match(/records: records\.map\([^\n]+/)?.[0] || "";
  assert.doesNotMatch(exportedRecordShape, /ownerId|\bid:/);
  assert.match(route, /25 \* 1024 \* 1024/);
  assert.match(route, /dreamco\.command_center\.backup\.v1/);
});

test("restore validates backup records, binds authenticated ownership, and is merge-only", () => {
  const start = routes.indexOf('app.post("/api/command-center/restore"');
  const end = routes.indexOf('app.post("/api/command-center/sync"', start);
  assert.ok(start >= 0 && end > start);
  const route = routes.slice(start, end);
  assert.match(route, /isSameOriginRequest\(req\)/);
  assert.match(route, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(route, /commandCenterRestoreSchema\.safeParse\(req\.body\)/);
  assert.match(route, /windowMs: 15 \* 60_000, limit: 600/);
  assert.match(route, /ownerId: identity\.ownerId/);
  assert.match(route, /db\.transaction/);
  assert.match(route, /onConflictDoUpdate/);
  assert.match(route, /duplicate record identities/);
  assert.match(route, /deletions: 0/);
  assert.doesNotMatch(route, /delete\(commandCenterRecords\)/);
  assert.match(route, /createdAt, updatedAt/);
});

test("Command Center exposes usable export and restore controls", () => {
  assert.match(page, /id="cc-export"/);
  assert.match(page, /id="cc-restore"/);
  assert.match(page, /id="cc-restore-file"/);
  assert.match(script, /\/api\/command-center\/export/);
  assert.match(script, /JSON\.stringify\(backup\)/);
  assert.match(script, /\/api\/command-center\/restore/);
  assert.match(script, /Re-running the same backup is safe/);
  assert.match(script, /loadPersistentRecords\(\)/);
});

test("Universal Data Explorer covers generated artifacts and private learning records", () => {
  assert.match(page, /id="cc-catalog-type"/);
  assert.match(page, /id="cc-catalog-query"/);
  assert.match(page, /id="cc-catalog-results"/);
  for (const artifact of [
    "bots.json", "divisions.json", "capabilities.json", "benchmarks.json",
    "workflows.json", "repository-browser.json", "legacy-bots.json",
    "project-coverage.json", "system-health.json", "release-readiness.json",
    "data-observability.json", "repository-inventory.json",
  ]) assert.ok(script.includes(`path: "${artifact}"`), `missing catalog ${artifact}`);
  for (const recordType of [
    "masterbots", "masterbot_missions", "domain_crosswalk",
    "task_plan", "benchmark_contract", "activity_event", "catalog_sync",
  ]) assert.ok(script.includes(`privateType: "${recordType}"`), `missing private record type ${recordType}`);
  assert.match(script, /heading\.textContent/);
  assert.match(script, /body\.textContent/);
  assert.match(script, /loadSelectedCatalog\(\)/);
  assert.match(script, /matches\.slice\(0, 100\)/);
  assert.match(page, /id="cc-catalog-more"/);
  assert.match(routes, /commandCenterReadOffset/);
  assert.match(routes, /nextOffset: records.length === limit/);
  assert.match(script, /offset: String\(catalogNextOffset\)/);
});
