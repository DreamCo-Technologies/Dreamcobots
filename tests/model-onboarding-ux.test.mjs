import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const modelPage = fs.readFileSync("website/models.html", "utf8");
const connectionPage = fs.readFileSync("website/connections.html", "utf8");
const connectionScript = fs.readFileSync("website/connections.js", "utf8");

test("Model Lab provides direct setup paths for new model and provider key", () => {
  assert.match(modelPage, /connections\.html\?action=store-secret/);
  assert.match(modelPage, /Add provider key/);
  assert.match(modelPage, /Add a model with Buddy/);
});

test("Connections Center opens secret intake from a simple URL action", () => {
  assert.match(connectionPage, /Model Benchmark Lab/);
  assert.match(connectionPage, /Store provider key securely/);
  assert.match(connectionScript, /action === 'store-secret'/);
  assert.match(connectionScript, /openSecretIntake\(\)/);
});

test("Provider onboarding documentation is linked from the connection center", () => {
  assert.match(connectionPage, /https:\/\/github\.com\/DreamCo-Technologies\/Dreamcobots\/blob\/main\/docs\/BUDDY_PROVIDER_AND_MODEL_ONBOARDING\.md/);
});
