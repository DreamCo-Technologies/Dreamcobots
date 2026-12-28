import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";

const manifest = JSON.parse(fs.readFileSync("config/buddy/interface-ecosystem.v1.json", "utf8"));

test("Buddy interface ecosystem registers exactly 25 business and 25 revolutionary modes", () => {
  assert.equal(manifest.schema, "dreamco.buddy_interface_ecosystem.v1");
  assert.equal(manifest.counts.business_first, 25);
  assert.equal(manifest.counts.revolutionary, 25);
  assert.equal(manifest.counts.total, 50);
  assert.equal(manifest.features.length, 50);
  assert.equal(manifest.features.filter(item => item.collection === "business_first").length, 25);
  assert.equal(manifest.features.filter(item => item.collection === "revolutionary").length, 25);
});

test("every mode has a unique stable ID, capability contract, dependencies, and honest initial state", () => {
  const ids = manifest.features.map(item => item.id);
  assert.equal(new Set(ids).size, 50);
  for (const item of manifest.features) {
    assert.match(item.id, /^[a-z0-9]+(?:-[a-z0-9]+)*$/);
    assert.ok(item.name);
    assert.ok(item.category);
    assert.ok(item.description);
    assert.match(item.capability_id, /^[a-z0-9_]+$/);
    assert.ok(Array.isArray(item.dependencies));
    assert.ok(item.dependencies.length > 0);
    assert.equal(item.lifecycle_status, "catalogued");
    assert.equal(item.evidence_status, "not_verified");
    assert.ok(item.interaction_contract);
    assert.ok(item.safety);
  }
});

test("shared platform contracts and lifecycle rules prevent catalog entries being represented as live capabilities", () => {
  assert.ok(manifest.shared_platform_contracts.length >= 8);
  assert.deepEqual(manifest.truth_policy.lifecycle_states, [
    "catalogued", "implemented", "sandbox_verified", "benchmark_verified",
    "regression_verified", "production_verified"
  ]);
  assert.ok(manifest.truth_policy.rules.some(rule => /catalog entry is not an implementation/i.test(rule)));
  assert.ok(manifest.truth_policy.rules.some(rule => /rendered control is not a live integration/i.test(rule)));
  assert.ok(manifest.truth_policy.rules.some(rule => /forecast is not a measured result/i.test(rule)));
});

test("higher-risk modes retain explicit authorization, consent, or human approval dependencies", () => {
  const byId = Object.fromEntries(manifest.features.map(item => [item.id, item]));
  for (const id of ["zero-inbox-conveyor", "human-ai-robot-dispatch", "deal-room-vault", "white-label-client-portal", "silent-guardian-perimeter"]) {
    assert.ok(byId[id].safety);
    assert.ok(byId[id].dependencies.length);
  }
  assert.match(byId["zero-inbox-conveyor"].description, /approval/i);
  assert.match(byId["sales-support-arena"].dependencies.join(" "), /consent/i);
  assert.match(byId["future-self-legacy-room"].dependencies.join(" "), /consent/i);
});
