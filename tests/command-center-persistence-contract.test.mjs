import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const schema = fs.readFileSync("shared/schema.ts", "utf8");
const routes = fs.readFileSync("server/routes.ts", "utf8");
const migration = fs.readFileSync("migrations/20261204_command_center_records.sql", "utf8");
const rlsMigration = fs.readFileSync("migrations/20261207_command_center_records_rls.sql", "utf8");
const repairMigration = fs.readFileSync("migrations/20261205_repair_owner_unique_constraints.sql", "utf8");
const page = fs.readFileSync("website/buddy-command-center.html", "utf8");
const script = fs.readFileSync("website/buddy-command-center.js", "utf8");

test("Command Center records have durable owner-scoped relational storage", () => {
  assert.match(schema, /commandCenterRecords = pgTable\("command_center_records"/);
  assert.match(schema, /ownerId: text\("owner_id"\)\.notNull\(\)/);
  assert.match(schema, /ownerTypeKeyUnique: uniqueIndex/);
  assert.match(migration, /owner_id TEXT NOT NULL/);
  assert.match(migration, /UNIQUE \(owner_id, record_type, record_key\)/);
  assert.match(migration, /updated_at DESC/);
  assert.match(rlsMigration, /ALTER TABLE command_center_records ENABLE ROW LEVEL SECURITY/);
  assert.match(rlsMigration, /ALTER TABLE command_center_records FORCE ROW LEVEL SECURITY/);
  assert.match(rlsMigration, /CREATE POLICY command_center_records_owner_isolation/);
  assert.match(rlsMigration, /current_setting\('app\.owner_id', true\)/);
  assert.match(repairMigration, /lead_engine_records_owner_lead_uq_idx/);
  assert.match(repairMigration, /command_center_records_owner_type_key_uq_idx/);
  assert.match(repairMigration, /HAVING COUNT\(\*\) > 1/);
  assert.match(repairMigration, /RAISE EXCEPTION/);
});

test("Buddy memory uses authenticated owner-scoped PostgreSQL records", () => {
  const start = routes.indexOf('app.post("/api/buddy/memory/save"');
  const end = routes.indexOf("// ===== REVOLUTIONARY: CODE REFACTOR ENGINE =====", start);
  assert.ok(start >= 0 && end > start);
  const memoryRoutes = routes.slice(start, end);
  assert.match(memoryRoutes, /isSameOriginRequest\(req\)/);
  assert.match(memoryRoutes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(memoryRoutes, /recordType: "buddy_memory"/);
  assert.match(memoryRoutes, /owner_id = \$\{identity\.ownerId\}/);
  assert.match(memoryRoutes, /record_type = 'buddy_memory'/);
  assert.match(memoryRoutes, /record_key = \$\{req\.params\.id\}/);
  assert.match(memoryRoutes, /Cache-Control", "no-store, private/);
  assert.doesNotMatch(memoryRoutes, /buddyMemory\.push|buddyMemory\.splice|const buddyMemory:/);
  assert.match(script, /privateType: "buddy_memory"/);
});

test("browser history storage is optional and cannot block persistent writes", () => {
  assert.match(script, /function readLocalHistory\(\)/);
  assert.match(script, /function persistLocalHistory\(history\)/);
  assert.match(script, /Browser storage is only a convenience cache/);
  assert.match(script, /void saveRecord\("activity_event"/);
  assert.match(script, /const prior = readLocalHistory\(\)/);
});

test("private record API enforces OAuth ownership and same-origin writes", () => {
  assert.match(routes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(routes, /isSameOriginRequest\(req\)/);
  assert.match(routes, /owner_id = \$\{identity\.ownerId\}/);
  assert.match(routes, /onConflictDoUpdate/);
  assert.match(routes, /toPublicCommandCenterRecord/);
  assert.match(routes, /ownerId: _ownerId/);
  assert.match(routes, /records\.map\(toPublicCommandCenterRecord\)/);
  assert.match(routes, /api\/command-center\/sync/);
  assert.match(routes, /createHash\("sha256"\)/);
  assert.match(routes, /artifactCollections/);
  assert.match(routes, /unsupportedArtifacts\.length/);
  assert.match(routes, /Generated artifact collection is missing or invalid/);
  assert.match(routes, /command_center_index/);
  assert.match(routes, /recordType: "catalog_sync"/);
  assert.match(routes, /repository-browser\.json/);
  assert.match(routes, /by_division/);
  assert.match(routes, /_metadata/);
  assert.match(routes, /_summary/);
  assert.match(routes, /legacy-bots\.json/);
  assert.match(routes, /project-coverage\.json/);
  assert.match(routes, /masterbot-65-registry\\.json/);
  assert.match(routes, /masterbot-65-mission-contracts\\.json/);
  assert.match(routes, /masterbot-55-domain-crosswalk\\.json/);
  assert.match(routes, /domain-55-training-registry\\.json/);
  assert.match(routes, /division-model-manifest\\.json/);
  assert.match(routes, /document\\.counts\\?\\.domain_divisions === 55/);
  assert.match(routes, /document\\.canonical_count === 65/);
  assert.match(routes, /document\\.canonical_count === 55/);
  assert.match(routes, /document\\.division_count === 65/);
  assert.match(routes, /unresolved_domain_divisions === 0/);
  assert.match(routes, /unresolved_masterbots === 0/);
  assert.match(routes, /approved_primary_domain_mappings === 45/);
  assert.match(routes, /approved_collaborator_mappings === 10/);
  assert.match(routes, /approved_shared_platform_services === 20/);
  assert.match(routes, /independentTrainingTargets: 120/);
  assert.match(routes, /masterbotModelRecords: 65/);
  assert.match(routes, /domainModelRecords: 55/);
  assert.match(routes, /sharedPlatformMasterbots: 20/);
  assert.match(routes, /withBuddyConversationOwner\\(identity\\.ownerId/);
  assert.match(routes, /tx\\.insert\\(commandCenterRecords\\)/);
  assert.match(routes, /64 \* 1024/);
  assert.match(routes, /Sign in is required/);
  assert.match(routes, /rateLimit\(\{ windowMs: 60_000/);
});

test("Command Center UI exposes authenticated search and reports unconfirmed writes honestly", () => {
  assert.match(page, /id="cc-search-query"/);
  assert.match(page, /id="cc-sync"/);
  assert.match(page, /id="cc-search-results"/);
  assert.match(script, /\/api\/command-center\/records/);
  assert.match(script, /Record not confirmed saved/);
  assert.match(script, /renderSavedRecords/);
  assert.match(script, /api\/command-center\/sync/);
  assert.match(script, /credentials: "same-origin"/);
});


test("backup export is authenticated, owner-scoped, bounded, and portable", () => {
  const start = routes.indexOf('app.get("/api/command-center/export"');
  const end = routes.indexOf("const commandCenterRestoreSchema", start);
  assert.ok(start >= 0 && end > start);
  const route = routes.slice(start, end);
  assert.match(route, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(route, /Cache-Control", "no-store, private/);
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
  assert.match(route, /withBuddyConversationOwner\(identity\.ownerId/);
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
  assert.match(script, /Backup contains duplicate record identities/);
  assert.match(script, /window\.confirm/);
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
  assert.match(script, /all_private_records: \{ privateRecords: true \}/);
  for (const recordType of [
    "masterbots", "masterbot_missions", "domain_crosswalk",
    "task_plan", "benchmark_contract", "activity_event", "catalog_sync", "github_snapshot", "model_snapshot", "buddy_memory",
  ]) assert.ok(script.includes(`privateType: "${recordType}"`), `missing private record type ${recordType}`);
  assert.match(script, /heading\.textContent/);
  assert.match(script, /body\.textContent/);
  assert.match(script, /generated repository snapshot/);
  assert.match(page, /Generated Command Center index/);
  assert.match(script, /loadSelectedCatalog\(\)/);
  assert.match(script, /matches\.slice\(0, 100\)/);
  assert.match(page, /id="cc-catalog-more"/);
  assert.match(page, /id="cc-catalog-save"/);
  for (const endpoint of ["/api/github/status", "/api/github/pulls", "/api/github/workflows", "/api/github/last-dashboard-run"]) {
    assert.ok(script.includes(endpoint), `missing live source ${endpoint}`);
  }
  assert.match(script, /github_snapshot/);
  for (const endpoint of [
    "/api/buddy/models/progress", "/api/buddy/models/encyclopedia",
    "/api/buddy/models/connections", "/api/buddy/model-benchmarks/catalog-audit",
  ]) assert.ok(script.includes(endpoint), `missing model source ${endpoint}`);
  assert.match(script, /model_snapshot/);
  assert.match(script, /live GitHub API response/);
  assert.match(script, /Live source snapshot saved/);
  assert.match(script, /"catalogued",\n\s+currentLiveSnapshot/);
  assert.match(routes, /commandCenterReadCursor/);
  assert.match(routes, /Invalid pagination cursor/);
  assert.match(routes, /nextCursor: records.length === limit/);
  assert.match(script, /beforeId: String\(catalogNextCursor\)/);
  assert.match(script, /catalogPrivateQuery/);
  assert.match(script, /params\.set\("q", catalogPrivateQuery\)/);
});
