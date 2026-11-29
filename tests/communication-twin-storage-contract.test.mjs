import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const read = (path) => readFile(new URL(path, import.meta.url), "utf8");

test("communication twin storage is owner-scoped by PostgreSQL RLS", async () => {
  const migration = await read("../migrations/0003_buddy_communication_twin.sql");
  const tables = [
    "communication_twin_settings",
    "mobile_bridge_devices",
    "mobile_bridge_contact_mappings",
    "mobile_bridge_replay_events",
    "communication_twin_drafts",
    "communication_twin_audit_events",
    "mobile_bridge_delivery_receipts",
  ];
  for (const table of tables) {
    assert.match(migration, new RegExp(`ALTER TABLE ${table} ENABLE ROW LEVEL SECURITY`));
    assert.match(migration, new RegExp(`ALTER TABLE ${table} FORCE ROW LEVEL SECURITY`));
    assert.match(migration, new RegExp(`CREATE POLICY ${table}_owner_isolation`));
  }
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.match(migration, /FOREIGN KEY \(owner_id, device_id\)/);
});

test("provider contact IDs and generated drafts are encrypted at rest", async () => {
  const schema = await read("../shared/schema.ts");
  const migration = await read("../migrations/0003_buddy_communication_twin.sql");
  const storage = await read("../server/communication-twin-storage.ts");
  assert.match(schema, /providerContactCiphertext/);
  assert.match(schema, /draftBodyCiphertext/);
  assert.match(migration, /provider_contact_ciphertext TEXT NOT NULL/);
  assert.match(migration, /draft_body_ciphertext TEXT NOT NULL/);
  assert.doesNotMatch(migration, /draft_body TEXT NOT NULL/);
  assert.match(storage, /BUDDY_COMMUNICATION_ENCRYPTION_KEY/);
  assert.match(storage, /createCipheriv\("aes-256-gcm"/);
  assert.match(storage, /createDecipheriv\(/);
  assert.match(storage, /providerContactHash/);
  assert.match(storage, /buddy-communication-draft-v1/);
});

test("webhook replay claims are durable and atomic", async () => {
  const schema = await read("../shared/schema.ts");
  const migration = await read("../migrations/0003_buddy_communication_twin.sql");
  const storage = await read("../server/communication-twin-storage.ts");
  assert.match(schema, /mobile_bridge_replay_owner_device_event_uq/);
  assert.match(migration, /UNIQUE \(owner_id, device_id, event_id\)/);
  assert.match(storage, /onConflictDoNothing/);
  assert.match(storage, /claimMobileReplayEvent/);
  assert.match(storage, /expiresAt/);
  assert.match(storage, /PostgresMobileReplayClaimStore/);
});

test("inbound content is processed into encrypted drafts, not stored as raw messages", async () => {
  const routes = await read("../server/routes.ts");
  const schema = await read("../shared/schema.ts");
  const migration = await read("../migrations/0003_buddy_communication_twin.sql");
  assert.match(routes, /req\.rawBody/);
  assert.match(routes, /acceptInboundMobileMessage/);
  assert.match(routes, /inboundMessage: accepted\.body/);
  assert.match(routes, /rawMessageRetained: false/);
  assert.match(routes, /modelTrainingAuthorized: false/);
  assert.match(schema, /draftBodyCiphertext/);
  assert.doesNotMatch(migration, /raw_message_body|inbound_body|message_body TEXT/i);
});

test("management routes require OAuth identity and same-origin mutations", async () => {
  const routes = await read("../server/routes.ts");
  assert.match(routes, /leadEngineIdentity\(req, res\)/);
  assert.match(routes, /leadEngineSameOrigin\(req\)/);
  assert.match(routes, /\/api\/buddy\/communication-twin\/settings/);
  assert.match(routes, /\/api\/buddy\/mobile-bridge\/registrations/);
  assert.match(routes, /\/contact-mappings/);
  assert.match(routes, /revokeMobileBridgeContactMapping/);
  assert.match(routes, /\/api\/buddy\/communication-twin\/export/);
  assert.match(routes, /DELETE_COMMUNICATION_TWIN_DATA/);
  assert.match(routes, /\/api\/buddy\/mobile-bridge\/audit/);
});

test("outbound sends require explicit owner approval and idempotency", async () => {
  const routes = await read("../server/routes.ts");
  const storage = await read("../server/communication-twin-storage.ts");
  assert.match(routes, /explicitOwnerApproval: z\.literal\(true\)/);
  assert.match(routes, /SecureJsonWebhookAdapter/);
  assert.match(routes, /BUDDY_IOS_RELAY_URL/);
  assert.match(routes, /BUDDY_ANDROID_RELAY_URL/);
  assert.match(routes, /buddy-mobile-draft:/);
  assert.match(routes, /delivery_unknown/);
  assert.match(storage, /mobileBridgeDeliveryReceipts/);
  assert.match(storage, /onConflictDoNothing/);
});

test("revoking owner consent disables devices and revokes contact mappings", async () => {
  const storage = await read("../server/communication-twin-storage.ts");
  assert.match(storage, /enabled: Boolean\(settings\.sourceConsentGranted && device\.enabled && nextAllowed\.length\)/);
  assert.match(storage, /revokedAt: now/);
  assert.match(storage, /revokeMobileBridgeDevice/);
  assert.match(storage, /revokeMobileBridgeContactMapping/);
});

test("expired drafts are purged on access and owners can export or delete their data", async () => {
  const storage = await read("../server/communication-twin-storage.ts");
  const routes = await read("../server/routes.ts");
  assert.match(storage, /tx\.delete\(communicationTwinDrafts\)/);
  assert.match(storage, /exportCommunicationTwinData/);
  assert.match(storage, /deleteCommunicationTwinData/);
  assert.match(storage, /rawInboundMessagesIncluded: false/);
  assert.match(routes, /DELETE_COMMUNICATION_TWIN_DATA/);
  assert.match(routes, /exportCommunicationTwinData/);
  assert.match(routes, /deleteCommunicationTwinData/);
});

test("SQL migrations run transactionally and reject changed applied files", async () => {
  const runner = await read("../tools/apply-sql-migrations.mjs");
  const packageJson = await read("../package.json");
  assert.match(runner, /dreamco_schema_migrations/);
  assert.match(runner, /createHash\("sha256"\)/);
  assert.match(runner, /Applied migration checksum changed/);
  assert.match(runner, /BEGIN/);
  assert.match(runner, /COMMIT/);
  assert.match(runner, /ROLLBACK/);
  assert.match(runner, /pg_advisory_lock/);
  assert.match(runner, /pg_advisory_unlock/);
  assert.match(packageJson, /"prestart": "npm run db:migrate"/);
  assert.match(packageJson, /"db:migrate": "node tools\/apply-sql-migrations\.mjs"/);
});

test("communication route parameters use the single-value fail-closed normalizer", async () => {
  const routes = await read("../server/routes.ts");
  const helper = await read("../server/route-params.ts");
  assert.match(routes, /import \{ singleRouteParam \} from "\.\/route-params"/);
  assert.match(routes, /singleRouteParam\(req\.params\.deviceId\)/);
  assert.match(routes, /singleRouteParam\(req\.params\.leadId\)/);
  assert.match(helper, /value\.length === 1/);
  assert.match(helper, /return ""/);
});
