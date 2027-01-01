import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const manifest = JSON.parse(readFileSync('website/data/buddy-ui-interface-manifest.json', 'utf8'));
const schema = JSON.parse(readFileSync('ui_interface_manifest.schema.json', 'utf8'));
const html = readFileSync('website/buddy.html', 'utf8');
const script = readFileSync('website/buddy-interface-studio.js', 'utf8');
const buddyScript = readFileSync('website/buddy.js', 'utf8');
const css = readFileSync('website/buddy-interface-studio.css', 'utf8');

test('manifest defines exactly 100 uniquely identified presets across all ten interface categories', () => {
  assert.equal(manifest.schema, 'dreamco.buddy_ui_interface_manifest.v1');
  assert.equal(manifest.interfaces.length, 100);
  assert.equal(schema.properties.interfaces.minItems, 100);
  assert.equal(schema.properties.interfaces.maxItems, 100);
  assert.equal(new Set(manifest.interfaces.map((item) => item.id)).size, 100);
  assert.deepEqual(manifest.interfaces.map((item) => item.number), Array.from({ length: 100 }, (_, index) => index + 1));
  assert.equal(new Set(manifest.interfaces.map((item) => item.categoryId)).size, 10);
});

test('the five anchor templates are present in the shared manifest', () => {
  const names = new Set(manifest.interfaces.map((item) => item.name));
  for (const name of [
    'Clean Thread (Classic)',
    'IDE Co-Pilot (Buddy Style)',
    'JARVIS Holographic HUD',
    'FaceTime Video Call',
    'Unified Omnichannel Inbox',
  ]) assert.ok(names.has(name), 'missing anchor interface: ' + name);
});

test('voice and likeness presets remain preview-only and require explicit consent or adapters', () => {
  const likeness = manifest.interfaces.filter((item) => item.consentRequired);
  assert.ok(likeness.length >= 5);
  for (const item of likeness) {
    assert.equal(item.previewOnly, true);
    assert.ok(item.requiredAdapters.includes('signed_consent_record'));
    assert.ok(item.requiredAdapters.includes('provenance_badge'));
    assert.ok(item.requiredAdapters.includes('estate_or_next_of_kin_authorization_if_deceased'));
  }
  assert.ok(manifest.interfaces.every((item) => item.availability === 'layout_preview'));
});

test('interface studio supports search, three user filters, persistent selection, and four independent slots', () => {
  for (const id of [
    'buddy-interface-open',
    'buddy-interface-dialog',
    'buddy-interface-search',
    'buddy-interface-category',
    'buddy-interface-sensory',
    'buddy-interface-persona',
    'buddy-interface-context',
    'buddy-interface-provenance',
    'buddy-interface-grid',
  ]) assert.ok(html.includes('id="' + id + '"'), 'missing interface control: ' + id);
  assert.match(script, /buddy-ui-interface-manifest\.json/);
  assert.match(script, /manifest\.interfaces\.length !== 100/);
  assert.match(script, /localStorage\.setItem\(STORAGE_KEY/);
  assert.match(script, /dataset\.buddyShell/);
  assert.match(script, /dataset\.buddyPersona/);
  assert.match(script, /dataset\.buddyIo/);
  assert.match(script, /AI Voice \/ Likeness Simulation · locked pending consent/);
  assert.match(script, /textContent = item\.name/);
  assert.match(css, /--buddy-ui-background/);
});

test('GitHub Pages preview never claims that a model or repository task executed', () => {
  assert.match(html, /GitHub Pages interface preview/);
  assert.match(buddyScript, /previewOnly: true, providerCallExecuted: false/);
  assert.match(buddyScript, /local routing preview—not an AI-generated answer/);
  assert.match(buddyScript, /if \(route\.previewOnly\) \{[^}]*addBuddyMessage\(route\);\s*if \(currentTaskId\) updateCurrentTask\(currentTaskId, \{ status: 'preview_only'/);
  assert.match(buddyScript, /Pages preview only · no model\/provider call · no backend execution\.'/);
  assert.doesNotMatch(buddyScript, /Direct task started/);
});

test('studio catalog page is wired to the same 100-view manifest', () => {
  const studio = readFileSync('website/buddy-interface-studio.html', 'utf8');
  for (const id of ['bis-total', 'bis-business', 'bis-nextgen', 'bis-search', 'bis-collection', 'bis-category', 'bis-count', 'bis-grid', 'bis-detail']) {
    assert.ok(studio.includes('id="' + id + '"'), 'missing studio control: ' + id);
    assert.ok(script.includes("getElementById('" + id + "')"), 'studio control not wired: ' + id);
  }
  assert.match(studio, /100 ways to view Buddy/);
  assert.match(css, /\.bis-grid/);
});
