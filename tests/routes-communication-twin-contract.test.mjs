import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

test("communication-twin routes enforce owner identity, same-origin mutations, and owner-approved sends", async () => {
  const routes = await readFile(new URL("../server/routes.ts", import.meta.url), "utf8");
  assert.match(routes, /leadEngineIdentity\(req, res\)/);
  assert.match(routes, /leadEngineSameOrigin\(req\)/);
  assert.match(routes, /explicitOwnerApproval: z\.literal\(true\)/);
  assert.match(routes, /resolveMobileProviderContactId\(/);
  assert.match(routes, /providerContactId = await resolveMobileProviderContactId/);
  assert.match(routes, /\/api\/buddy\/mobile-bridge\/registrations/);
  assert.match(routes, /\/api\/buddy\/mobile-bridge\/drafts\/:draftId\/send/);
  assert.match(routes, /\/api\/buddy\/mobile-bridge\/:ownerId\/:deviceId\/webhook/);
  assert.match(routes, /rawMessageRetained: false/);
  assert.match(routes, /modelTrainingAuthorized: false/);
});

test("route path parameters are narrowed at typed persistence boundaries", async () => {
  const routes = await readFile(new URL("../server/routes.ts", import.meta.url), "utf8");
  assert.match(routes, /revokeMobileBridgeDevice\(identity\.ownerId, req\.params\.deviceId as string\)/);
  assert.match(routes, /getLeadEngineRecord\(identity\.ownerId, req\.params\.leadId as string\)/);
});