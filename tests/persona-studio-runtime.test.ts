import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const routes = readFileSync(new URL("../server/routes.ts", import.meta.url), "utf8");
const audioRoutes = readFileSync(new URL("../server/provider_integrations/audio/routes.ts", import.meta.url), "utf8");
const service = readFileSync(new URL("../server/persona-studio.ts", import.meta.url), "utf8");
const builder = readFileSync(new URL("../client/src/components/PersonaStudioPanel.tsx", import.meta.url), "utf8");
const page = readFileSync(new URL("../client/src/pages/PersonalAIBuilderPage.tsx", import.meta.url), "utf8");

test("Persona Studio HTTP routes derive owner identity from signed OAuth sessions", () => {
  const getRoute = routes.slice(routes.indexOf('app.get("/api/buddy/persona-studio"'), routes.indexOf('app.put("/api/buddy/persona-studio"'));
  const putRoute = routes.slice(routes.indexOf('app.put("/api/buddy/persona-studio"'), routes.indexOf("const commandCenterReadLimit"));
  assert.match(getRoute, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(getRoute, /getPersonaStudioProfile\(identity\.ownerId\)/);
  assert.match(putRoute, /isSameOriginRequest\(req\)/);
  assert.match(putRoute, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(putRoute, /savePersonaStudioProfile\(identity\.ownerId, req\.body\)/);
  assert.doesNotMatch(putRoute, /req\.body\.ownerId|req\.body\.tenantId|X-User-ID|X-Tenant-ID/);
});

test("Standard, streaming, and audio chat apply the authenticated owner's preferences", () => {
  assert.equal((routes.match(/getPersonaStudioSystemPrompt\(identity\.ownerId\)/g) ?? []).length, 2);
  assert.match(audioRoutes, /getPersonaStudioProfile\(ownerId\)/);
  assert.match(audioRoutes, /compilePersonaPreferences\(personaProfile\)/);
  assert.match(audioRoutes, /messages: voiceMessages/);
  assert.match(audioRoutes, /role: "user" as const, content: personaPrompt/);
  assert.match(audioRoutes, /personaProfile\?\.voicePreset/);
  assert.match(audioRoutes, /Unsupported voice preset/);
  assert.equal((routes.match(/role: "user" as const, content: personaPrompt/g) ?? []).length, 2);
  assert.match(service, /eq\(commandCenterRecords\.ownerId, ownerId\)/);
  assert.match(service, /withBuddyConversationOwner\(ownerId/);
});

test("Personal AI Builder mounts the authenticated Persona Studio UI", () => {
  assert.match(page, /PersonaStudioPanel/);
  assert.match(builder, /GET|fetch\("\/api\/buddy\/persona-studio"/);
  assert.match(builder, /method: "PUT"/);
  assert.match(builder, /Save not confirmed/);
  assert.match(builder, /Connection unavailable/);
  assert.match(builder, /not activated by this panel/);
});
