import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const schema = fs.readFileSync("shared/schema.ts", "utf8");
const routes = fs.readFileSync("server/routes.ts", "utf8");
const migration = fs.readFileSync("migrations/20261204_command_center_records.sql", "utf8");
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
  assert.match(repairMigration, /lead_engine_records_owner_lead_uq_idx/);
  assert.match(repairMigration, /command_center_records_owner_type_key_uq_idx/);
  assert.match(repairMigration, /HAVING COUNT\(\*\) > 1/);
  assert.match(repairMigration, /RAISE EXCEPTION/);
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
  assert.match(routes, /masterbot-65-registry\.json/);
  assert.match(routes, /masterbot-65-mission-contracts\.json/);
  assert.match(routes, /masterbot-55-domain-crosswalk\.json/);
  assert.match(routes, /domain_divisions !== 55/);
  assert.match(routes, /canonical_count !== 65/);
  assert.match(routes, /unresolved_domain_divisions !== 10/);
  assert.match(routes, /unresolved_masterbots !== 20/);
  assert.match(routes, /sharedPlatformMasterbots: 20/);
  assert.match(routes, /db\.transaction/);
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
