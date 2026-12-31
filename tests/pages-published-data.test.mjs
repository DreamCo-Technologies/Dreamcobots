import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const site = new URL('../website/', import.meta.url);
const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');

// GitHub Pages publishes only website/, so pages cannot read ../config or ../buddy.
const COPIES = {
  'config/buddy-bootcamp-curriculum-v1.json': 'buddy-live-demos.html',
  'buddy/openrouter/client_model_catalog.json': 'buddy-live-demos.html',
  'config/buddy/500-model-registry.json': 'buddy-live-demos.html',
  'buddy/store/packages.json': 'buddy-live-demos.html',
  'config/marketplace/pretrained-model-catalog.json': 'pretrained-model-store.html',
};

test('published data copies match their source and the page reads the copy', () => {
  const names = Object.keys(COPIES).map((source) => source.split('/').at(-1));
  assert.deepEqual(readdirSync(new URL('data/source-copies/', site)).sort(), names.sort());
  for (const [source, page] of Object.entries(COPIES)) {
    const copy = `data/source-copies/${source.split('/').at(-1)}`;
    assert.equal(read(`website/${copy}`), read(source), `copy ${source} to website/${copy}`);
    assert.ok(read(`website/${page}`).includes(`'${copy}'`), page);
    assert.ok(!read(`website/${page}`).includes(`'../${source}'`), page);
  }
});

test('inline scripts parse on every page', () => {
  for (const page of readdirSync(site).filter((name) => name.endsWith('.html'))) {
    for (const [, attributes, code] of read(`website/${page}`).matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
      if (/\bsrc=|type=["'](?!text\/javascript)/i.test(attributes)) continue;
      assert.doesNotThrow(() => new vm.Script(code, { filename: page }), page);
    }
  }
});

test('buttons used by the teaching plan page exist', () => {
  const page = read('website/teach-plans.html');
  for (const [, id] of page.matchAll(/getElementById\("([^"]+)"\)\.addEventListener/g)) assert.ok(page.includes(`id="${id}"`), id);
});
