import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const html = readFileSync('website/search.html', 'utf8');
const script = readFileSync('website/dream-search.js', 'utf8');
const css = readFileSync('website/dream-search.css', 'utf8');
const indexSource = readFileSync('website/data/dreamco-search-index.js', 'utf8');
const markdownIndexSource = readFileSync('website/data/markdown-documentation-search.js', 'utf8');
const context = { window: {} };
vm.runInNewContext(indexSource, context);
vm.runInNewContext(markdownIndexSource, context);
const markdownIndex = context.window.DREAMCO_MARKDOWN_DOCUMENTATION_DATA;
const searchIndex = context.window.DREAMCO_SEARCH_DATA;
const fleet = JSON.parse(readFileSync('config/generated/bots.catalog.json', 'utf8'));

test('DreamSearch page exposes local, web, filter, and Buddy controls', () => {
  for (const id of [
    'dream-search-form', 'dream-search-input', 'search-mode-dreamco', 'search-mode-web',
    'search-type-filter', 'search-division-filter', 'search-evidence-filter', 'search-results',
    'search-ask-buddy', 'web-provider-links', 'web-ask-buddy', 'web-local-approval', 'web-local-open',
  ]) {
    assert.match(html, new RegExp(`id=["']${id}["']`), `missing #${id}`);
  }
  assert.match(html, /data\/dreamco-search-index\.js/);
  assert.match(html, /data\/markdown-documentation-search\.js/);
  assert.match(html, /<option value="document">Documentation<\/option>/);
  assert.match(script, /document: 'Documentation'/);
  assert.match(html, /DreamSearch does not crawl or invent web results/);
});

test('DreamSearch renders repository records without injecting indexed HTML', () => {
  assert.doesNotMatch(script, /innerHTML\s*=/);
  assert.match(script, /textContent\s*=/);
  assert.match(script, /evidence_level/);
  assert.match(script, /roadmap/);
  assert.match(script, /reference_catalog/);
});

test('DreamSearch publishes the current governed repository inventory', () => {
  assert.equal(searchIndex.schema, 'dreamco.search_index.v1');
  assert.equal(markdownIndex.schema, 'dreamco.markdown_search_index.v1');
  assert.ok(markdownIndex.documents.length >= 2000);
  assert.ok(searchIndex.documents.length >= 2300);
  assert.equal(searchIndex.summary.counts_by_type.bot, fleet.bots.length + fleet.supplemental_bots.length);
  assert.equal(searchIndex.summary.canonical_indexed_bot_profiles, fleet.bots.length);
  assert.equal(searchIndex.summary.supplemental_indexed_bot_profiles, fleet.supplemental_bots.length);
  assert.equal(searchIndex.summary.counts_by_type.model, 500);
  assert.equal(searchIndex.summary.counts_by_type.division, fleet.divisions.length + fleet.supplemental_divisions.length);
  assert.equal(searchIndex.summary.canonical_indexed_divisions, fleet.divisions.length);
  assert.equal(searchIndex.summary.supplemental_indexed_divisions, fleet.supplemental_divisions.length);
});

test('DreamSearch web mode remains user initiated and privacy gated', () => {
  assert.doesNotMatch(script, /fetch\(['"]https?:\/\//);
  assert.match(script, /noopener noreferrer/);
  assert.match(script, /web-local-approval/);
  assert.match(script, /buddy-local-token/);
  assert.match(script, /approved: true/);
});

test('DreamSearch layout has responsive stable controls', () => {
  assert.match(css, /grid-template-columns:/);
  assert.match(css, /@media \(max-width: 640px\)/);
  assert.match(css, /height: 60px/);
  assert.doesNotMatch(css, /font-size:\s*[^;]*vw/);
  assert.doesNotMatch(css, /letter-spacing:\s*-/);
});

test('DreamSearch excludes unrelated records even when their evidence boosts are high', () => {
  const start = script.indexOf('function normalize(');
  const end = script.indexOf('function create(', start);
  assert.ok(start >= 0 && end > start);
  const common = { category:'', division:'', type:'page', evidence:'receipt', status:'working', keywords:[], summary:'' };
  const sandbox = {
    data: {
      engine: { query_policy:{ max_length:100, stop_words:[], synonym_groups:[] },
        ranking:{ type_boosts:{page:100}, evidence_bonus:100, status_bonus:100, exact_title:40, title_phrase:20,
          title_token:10, keyword_token:10, summary_token:10, category_token:10, summary_phrase:10, keyword_phrase:10 } },
      documents:[{...common,id:'unrelated',title:'Payments'}, {...common,id:'match',title:'Tokenizer'}],
    },
    state:{query:'tokenizer'}, typeFilter:{value:'all'}, divisionFilter:{value:'all'},
    evidenceFilter:{value:'all'}, sortControl:{value:'relevance'},
  };
  const result = vm.runInNewContext(script.slice(start,end) + ';rankDocuments().map(x => x.item.id)', sandbox);
  assert.equal(JSON.stringify(result), '["match"]');
  sandbox.state.query = 'nonexistent';
  assert.equal(JSON.stringify(vm.runInNewContext(script.slice(start,end) + ';rankDocuments()', sandbox)), '[]');
});

test('DreamSearch local bridge approval is consumed even when the request fails', async () => {
  const start = script.indexOf('function localBridgeToken(');
  const end = script.indexOf('function populateFilters(', start);
  assert.ok(start >= 0 && end > start);
  const controls = {'web-local-approval':{checked:true},'web-local-status':{},'web-local-open':{},'web-local-provider':{value:'google'}};
  let calls = 0;
  const sandbox = { location:{hostname:'localhost'}, sessionStorage:{getItem:()=> 'fixture-token'},
    byId:(id)=>controls[id], webQuery:()=> 'test question', fetch:async()=>{calls++; throw new Error('fixture');} };
  vm.runInNewContext(script.slice(start,end), sandbox);
  await vm.runInNewContext('openWithLocalBridge()', sandbox);
  assert.equal(controls['web-local-approval'].checked,false);
  assert.match(controls['web-local-status'].textContent,/Approve again/);
  await vm.runInNewContext('openWithLocalBridge()', sandbox);
  assert.equal(calls,1);
  sandbox.location.hostname = 'public.example';
  vm.runInNewContext('updateLocalBridgeControls()', sandbox);
  assert.equal(controls['web-local-open'].disabled,true);
});
