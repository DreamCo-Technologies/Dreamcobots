import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const schema = readFileSync(new URL("../shared/schema.ts", import.meta.url), "utf8");
const migration = readFileSync(new URL("../migrations/20261213_buddy_real_estate_buyer_registry.sql", import.meta.url), "utf8");
const storage = readFileSync(new URL("../server/real-estate-buyer-storage.ts", import.meta.url), "utf8");
const routes = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");

test("buyer buy-box table is owner-scoped and has no personal contact columns", () => {
  assert.match(schema, /realEstateBuyerBuyBoxes = pgTable\("real_estate_buyer_buyboxes"/);
  assert.match(schema, /ownerBuyerUnique/);
  assert.match(migration, /ENABLE ROW LEVEL SECURITY/);
  assert.match(migration, /FORCE ROW LEVEL SECURITY/);
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.match(migration, /DO \$migration\$[\s\S]*?\$migration\$;/);
  assert.match(migration, /real_estate_buyer_buyboxes_proof_window/);
  assert.doesNotMatch(migration, /phone|email|contact_name|owner_name/i);
  assert.doesNotMatch(schema.slice(schema.indexOf("realEstateBuyerBuyBoxes"), schema.indexOf("Owner-scoped CRM persistence")), /phone|email|contactName|ownerName/i);
});

test("buyer storage sets transaction-local owner context and filters every read by owner", () => {
  assert.match(storage, /set_config\('app\.owner_id'/);
  assert.match(storage, /eq\(realEstateBuyerBuyBoxes\.ownerId, ownerId\)/);
  assert.match(storage, /eq\(realEstateBuyerBuyBoxes\.ownerId, safeOwnerId\)/);
  assert.match(storage, /buyer-\[A-Za-z0-9\]/);
  assert.match(storage, /cashProofReviewed/);
  assert.match(storage, /termsReviewed/);
  assert.match(storage, /consentToDealSummaries/);
  assert.match(storage, /proofVerifiedAt\.getTime\(\) <= now\.getTime\(\)/);
  assert.match(storage, /proofExpiresAt\.getTime\(\) > now\.getTime\(\)/);
  assert.match(storage, /combinedLtv <= row\.maxLtvRatio/);
});

test("buyer proof validity always uses server time and cannot be backdated by request JSON", () => {
  const requestSchema = storage.slice(storage.indexOf("export const realEstateBuyerMatchRequestSchema"), storage.indexOf("type OwnerTx"));
  assert.doesNotMatch(requestSchema, /\bnow\b/);
  assert.match(storage, /const now = new Date\(\)/);
});

test("authenticated routes require owner identity and same-origin writes", () => {
  assert.match(routes, /app\.get\("\/api\/buddy\/real-estate\/buyers"/);
  assert.match(routes, /app\.put\("\/api\/buddy\/real-estate\/buyers"/);
  assert.match(routes, /app\.post\("\/api\/buddy\/real-estate\/buyers\/match"/);
  const start = routes.indexOf('app.get("/api/buddy/real-estate/buyers"');
  const end = routes.indexOf('app.get("/api/buddy/features"', start);
  const buyerRoutes = routes.slice(start, end);
  assert.match(buyerRoutes, /leadEngineIdentity\(req, res\)/);
  assert.match(buyerRoutes, /leadEngineSameOrigin\(req\)/);
  assert.match(buyerRoutes, /identity\.ownerId/);
  assert.doesNotMatch(buyerRoutes, /req\.body\.ownerId|req\.body\.tenantId/);
  assert.match(buyerRoutes, /humanApprovalRequired: true/);
  assert.match(buyerRoutes, /externalActionsEnabled: false/);
});

test("matching output excludes contact details and never initiates outreach", () => {
  assert.match(storage, /contactDetailsReturned: false/);
  assert.match(storage, /humanApprovalRequired: true/);
  assert.match(storage, /externalActionsEnabled: false/);
  assert.doesNotMatch(storage, /sendEmail|sendSms|sendMail|skip.?trace/i);
});
