import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const migration = readFileSync(new URL("../migrations/0002_lead_engine_crm.sql", import.meta.url), "utf8");
const ownerUniqueRepair = readFileSync(new URL("../migrations/20261209_lead_engine_owner_composite_fk.sql", import.meta.url), "utf8");
const storage = readFileSync(new URL("../server/lead-engine-storage.ts", import.meta.url), "utf8");
const schema = readFileSync(new URL("../shared/schema.ts", import.meta.url), "utf8");
const routes = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
const oauth = readFileSync(new URL("../server/oauth-login.ts", import.meta.url), "utf8");

test("Lead Engine CRM tables enforce owner-scoped PostgreSQL row security", () => {
  for (const table of ["lead_engine_records", "lead_engine_activities"]) {
    assert.match(migration, new RegExp(`ALTER TABLE ${table} ENABLE ROW LEVEL SECURITY`, "i"));
    assert.match(migration, new RegExp(`ALTER TABLE ${table} FORCE ROW LEVEL SECURITY`, "i"));
    assert.match(migration, new RegExp(`CREATE POLICY ${table}_owner_isolation`, "i"));
  }
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.match(migration, /FOREIGN KEY \(owner_id, lead_id\)/);
});

test("Lead Engine storage sets transaction-local owner context before each operation", () => {
  assert.match(storage, /set_config\('app\.owner_id'/);
  assert.match(storage, /return db\.transaction\(async \(tx\)/);
  assert.match(storage, /parsedRecord\.ownerUserId !== parsedOwner/);
  for (const method of [
    "saveLeadEngineRecord",
    "getLeadEngineRecord",
    "listLeadEngineRecords",
    "appendLeadEngineActivity",
    "listLeadEngineActivities",
  ]) {
    assert.match(storage, new RegExp(`export async function ${method}\\(`));
    assert.match(storage.slice(storage.indexOf(`export async function ${method}`)), /withOwner\(/);
  }
});

test("Lead Engine database schema defines owner and idempotency indexes", () => {
  assert.match(schema, /export const leadEngineRecords = pgTable\("lead_engine_records"/);
  assert.match(schema, /unique\("lead_engine_records_owner_lead_uq_constraint"\)\.on\(table\.ownerId, table\.leadId\)/);
  assert.match(schema, /export const leadEngineActivities = pgTable\("lead_engine_activities"/);
  assert.match(schema, /lead_engine_activities_owner_event_uq/);
});

test("legacy Lead Engine databases gain a real composite UNIQUE constraint before foreign-key enforcement", () => {
  assert.ok(ownerUniqueRepair.includes("GROUP BY owner_id, lead_id"));
  assert.ok(ownerUniqueRepair.includes("HAVING COUNT(*) > 1"));
  assert.match(ownerUniqueRepair, /RAISE EXCEPTION/);
  assert.match(ownerUniqueRepair, /pg_constraint/);
  assert.ok(ownerUniqueRepair.includes("ADD CONSTRAINT lead_engine_records_owner_lead_uq_constraint"));
  assert.ok(ownerUniqueRepair.includes("UNIQUE (owner_id, lead_id)"));
});

test("activity events cannot be edited while authorized deletion remains possible", () => {
  assert.match(migration, /BEFORE UPDATE ON lead_engine_activities/);
  assert.match(migration, /lead engine activity history is append-only/);
  assert.doesNotMatch(migration, /BEFORE DELETE ON lead_engine_activities/);
});

test("CRM HTTP routes derive tenant identity from a verified OAuth session", () => {
  assert.match(oauth, /export function getAuthenticatedOAuthIdentity/);
  assert.match(oauth, /session\.exp <= Math\.floor\(Date\.now\(\) \/ 1000\)/);
  assert.match(oauth, /createHash\("sha256"\)/);
  assert.match(routes, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(routes, /leadEngineIdentity/);
  assert.match(routes, /leadEngineSameOrigin/);
  assert.match(routes, /rateLimit\(/);
  assert.match(routes, /ownerUserId: identity\.ownerId/);
  assert.doesNotMatch(routes, /ownerUserId: req\.body\.ownerUserId/);
});

test("CRM write routes do not send messages or execute external conversion actions", () => {
  const crmRoutes = routes.slice(routes.indexOf('app.get("/api/buddy/lead-engine/records"'));
  assert.doesNotMatch(crmRoutes, /sendMail|sendEmail|dispatchLead|bookAppointment|createPaymentIntent/);
});

test("Buddy advertises the five-stage Lead Engine and safe readiness metadata", () => {
  assert.match(routes, /api\/buddy\/lead-engine\/readiness/);
  assert.match(routes, /server\/lead-engine\.ts \+ server\/lead-engine-storage\.ts \+ server\/governed-leads\.ts/);
  assert.match(routes, /pipeline: \["attract", "capture", "qualify", "nurture", "convert"\]/);
});

test("conversion requires a persisted owner approval event that ordinary activity writes cannot forge", () => {
  assert.match(migration, /conversion_approved/);
  assert.match(storage, /export async function approveLeadConversion/);
  assert.match(storage, /eventType: "conversion_approved"/);
  assert.match(storage, /eq\(leadEngineActivities\.eventType, "conversion_approved"\)/);
  assert.match(storage, /lead_engine_conversion_approval_evidence_missing/);
  const publicActivitySchema = storage.slice(storage.indexOf("const activitySchema"), storage.indexOf("export type LeadEngineActivityInput"));
  assert.doesNotMatch(publicActivitySchema, /conversion_approved/);
  assert.match(routes, /records\/:leadId\/approve-conversion/);
  assert.match(routes, /approveLeadConversion\(identity\.ownerId, req\.params\.leadId(?: as string)?\)/);
});

test("nurture and conversion require timestamped, current, channel-specific consent", () => {
  assert.match(storage, /hasCurrentLeadConsent\(lead\)/);
  assert.match(storage, /lead_engine_conversion_not_eligible_for_owner_approval/);
  assert.match(storage, /consentExpiresAt/);
  assert.match(storage, /consentObtainedAt/);
});

test("CRM lifecycle changes are audited and opt-out suppression cannot be silently cleared", () => {
  assert.match(storage, /eventType: "lead_created"/);
  assert.match(storage, /eventType: "suppression_changed"/);
  assert.match(storage, /for \(const event of auditEvents\)/);
  assert.match(storage, /eventType: event\.eventType/);
  assert.match(storage, /lead-event-\$\{randomUUID\(\)\}/);
  assert.match(readFileSync(new URL("../server/lead-engine.ts", import.meta.url), "utf8"), /suppression_cannot_be_cleared_without_new_explicit_opt_in/);
});
