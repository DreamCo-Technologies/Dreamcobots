import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const html = readFileSync('website/models.html', 'utf8');
const script = readFileSync('website/models.js', 'utf8');
const demandSource = readFileSync('website/data/buddy-demand-ontology.js', 'utf8');
const context = { window: {} };
vm.runInNewContext(demandSource, context);
const ontology = context.window.BUDDY_DEMAND_ONTOLOGY;

test('Models page exposes three demand catalogs and 20-choice routing', () => {
  assert.equal(ontology.summary.catalogs, 3);
  assert.equal(ontology.summary.reasons, 300);
  assert.equal(ontology.summary.modelOptionsPerReason, 20);
  for (const id of ['demand-catalog-tabs', 'demand-search', 'demand-category', 'demand-reason-list']) {
    assert.match(html, new RegExp(`id=["']${id}["']`), `missing #${id}`);
    assert.match(script, new RegExp(`byId\\(["']${id}["']\\)`), `unbound #${id}`);
  }
  assert.match(script, /Compare 20/);
  assert.match(script, /Selection does not call the provider, authorize payment, or prove live availability/);
});

test('static Models page only probes a backend when explicitly configured', () => {
  assert.match(script, /window\.BUDDY_BACKEND_API_BASE/);
  assert.match(script, /get\('backend'\) === '1'/);
  assert.match(script, /if \(!backendBase\) return/);
});

test('all model rows expose official signup and bounded Buddy setup', () => {
  assert.match(html, /Signup &amp; Buddy/);
  assert.match(script, /Sign up \/ connect/);
  assert.match(script, /Buddy setup/);
  assert.match(script, /terms, identity checks, CAPTCHA, MFA, payment, and final account creation/);
  assert.match(script, /Do not ask for or store a password, raw token, API key, recovery code, or payment data/);
  assert.match(script, /Do not claim the model is live until the exact model probe passes/);
});

test('Models page shows a sign-in notice on gated 401 and keeps the local fallback', () => {
  assert.match(html, /id=["']model-live-auth-notice["']/);
  assert.match(html, /Sign in to see live model data/);
  assert.match(html, /href=["']sign-in\.html["']/);
  assert.match(script, /response\.status === 401/);
  assert.match(script, /showModelLiveAuthNotice/);
  assert.match(script, /model-live-auth-notice/);
  assert.doesNotMatch(script, /console\.(error|warn|log).*401/);
});


test('model routing preferences persist through the authenticated owner-scoped API', () => {
  assert.match(html, /id="model-route-preference-status"/);
  assert.match(script, /async function hydrateModelPreferences/);
  assert.match(script, /async function saveModelPreferences/);
  assert.match(script, /\/api\/buddy\/models\/preferences/);
  assert.match(script, /credentials: 'same-origin'/);
  assert.match(script, /Routing preferences saved privately to your Buddy account/);
  assert.match(script, /Paid approval is still required separately/);
});


test('users can select all six routing strategies and exact custom model filters', () => {
  for (const id of ['model-route-strategy', 'model-route-providers', 'model-route-custom-model']) {
    assert.ok(html.includes('id="' + id + '"'), 'missing ' + id);
    assert.ok(script.includes("byId('" + id + "')"), 'unbound ' + id);
  }
  for (const strategy of ['auto', 'open_source', 'open_weight', 'frontier', 'buddy', 'custom', 'council']) {
    assert.ok(html.includes('value="' + strategy + '"'), 'missing strategy ' + strategy);
    assert.ok(script.includes(strategy), 'strategy is not handled: ' + strategy);
  }
  assert.match(html, /Open-weight is not the same as open-source/);
  assert.match(html, /Verified open-source only/);
  assert.match(html, /model-route-max-cost/);
  assert.match(html, /model-route-min-quality/);
  assert.match(html, /Must match a verified provider API model ID exactly/);
  assert.match(script, /license review required/);
  assert.match(script, /no provider has been called/);
  assert.match(script, /target\.openSource === true && target\.licenseVerified === true/);
  assert.match(script, /maximumCostUsd: Number/);
});

test('model preference hydration is async and uses same-origin authenticated requests', () => {
  assert.match(script, /async function hydrateBackendConnectionState/);
  assert.match(script, /async function hydrateModelPreferences/);
  assert.match(script, /async function saveModelPreferences/);
  assert.match(script, /credentials: 'same-origin'/);
});


test('authenticated server-side selection constrains the visible shortlist when the backend is available', () => {
  assert.match(script, /\/api\/buddy\/models\/select/);
  assert.match(script, /serverAllowedIds/);
  assert.match(script, /No same-origin Buddy backend is configured; this is a public catalog shortlist only/);
  assert.match(html, /id="model-route-discovery" type="checkbox"/);
});

test('Model Lab distinguishes the local chat runtime from its benchmark catalog shortlist', () => {
  assert.match(script, /Live chat uses the exact loopback model configured on the Buddy backend/);
  assert.match(script, /does not enumerate installed Ollama models or certify their quality\/license/);
  assert.match(script, /No provider has been called/);
});
