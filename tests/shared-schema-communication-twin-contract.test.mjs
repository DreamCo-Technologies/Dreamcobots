import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

test("communication twin persistence schema has owner-scoped tables and ciphertext fields", async () => {
  const schema = await readFile(new URL("../shared/schema.ts", import.meta.url), "utf8");
  for (const table of ["communication_twin_settings", "mobile_bridge_devices", "mobile_bridge_contact_mappings", "mobile_bridge_replay_events", "communication_twin_drafts", "communication_twin_audit_events", "mobile_bridge_delivery_receipts"]) {
    assert.match(schema, new RegExp(`pgTable\\("${table}"`));
  }
  assert.match(schema, /providerContactCiphertext/);
  assert.match(schema, /draftBodyCiphertext/);
  assert.match(schema, /ownerId: text\("owner_id"\)\.notNull\(\)/);
  assert.match(schema, /mobile_bridge_replay_owner_device_event_uq/);
  assert.match(schema, /communication_twin_drafts_owner_draft_uq/);
});