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
    'JARVIS Holographic HUD',
    'FaceTime Video Call',
    'Unified Omnichannel Inbox',
  ]) assert.ok(names.has(name), 'missing anchor interface: ' + name);
  assert.ok(
    names.has('IDE Co-Pilot') || names.has('IDE Co-Pilot (Buddy Style)'),
    'missing Buddy-owned IDE co-pilot anchor',
  );
  assert.equal(names.has('IDE Co-Pilot (Replit Style)'), false);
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

test('interface studio supports search, user filters, persistent selection, and provenance attributes', () => {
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
  assert.match(script, /document\.body\.dataset\.buddyShell = item\.shell/);
  assert.match(script, /document\.body\.dataset\.buddyPersona = item\.persona/);
  assert.match(script, /document\.body\.dataset\.buddyIo = item\.inputOutput/);
  assert.match(script, /AI Voice \/ Likeness Simulation · locked pending consent/);
  assert.match(script, /textContent = item\.name/);
  assert.match(css, /--buddy-ui-background/);
});

test('GitHub Pages preview never claims that a model or repository task executed', () => {
  assert.match(html, /GitHub Pages interface preview/);
  assert.match(buddyScript, /previewOnly: true, providerCallExecuted: false/);
  assert.match(buddyScript, /local routing preview—not an AI-generated answer/);
  assert.match(buddyScript, /This GitHub Pages preview does not run a language model/);
  const previewReturn = buddyScript.match(/if \(route\.previewOnly\) \{[\s\S]*?return;\s*\}/)?.[0];
  assert.ok(previewReturn, 'preview must return before backend chat');
  assert.match(previewReturn, /status: 'preview_only'/);
  assert.doesNotMatch(previewReturn, /sendBuddyConversationStream/);
  assert.doesNotMatch(buddyScript, /Direct task started/);
});
