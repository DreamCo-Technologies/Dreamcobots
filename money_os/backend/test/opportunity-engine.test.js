import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { runDiscovery, listOpportunities, scoreOpportunity } from '../src/opportunity-engine.js';

test('JSON discovery normalizes, deduplicates and persists real source records', async () => {
  const root = await mkdtemp(join(tmpdir(), 'money-os-'));
  try {
    const sourcesPath = join(root, 'sources.json'), storePath = join(root, 'store.json');
    const source = { id: 'test', type: 'json', url: 'https://example.test', enabled: true, items_path: 'items', fields: { id: 'id', title: 'title', description: 'summary', url: 'link', published_at: 'date' } };
    await writeFile(sourcesPath, JSON.stringify({ sources: [source] }));
    const fetchImpl = async () => new Response(JSON.stringify({ items: [{ id: 'a', title: 'Business opportunity', summary: 'Detailed eligibility and application information '.repeat(5), link: 'https://example.test/opportunity', date: '2026-12-17T10:00:00Z' }] }), { status: 200 });
    const now = new Date('2026-12-17T12:00:00Z');
    await runDiscovery({ sourcesPath, storePath, fetchImpl, now, env: {} });
    const report = await runDiscovery({ sourcesPath, storePath, fetchImpl, now, env: {} });
    assert.equal(report.total_opportunities, 1);
    const saved = await listOpportunities({ storePath });
    assert.equal(saved.opportunities[0].verified, false);
    assert.equal(saved.opportunities[0].revenue_status, 'not_realized');
    assert.ok(saved.opportunities[0].score > 50);
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('unsafe URLs and missing titles are discarded', async () => {
  const root = await mkdtemp(join(tmpdir(), 'money-os-'));
  try {
    const sourcesPath = join(root, 'sources.json'), storePath = join(root, 'store.json');
    await writeFile(sourcesPath, JSON.stringify({ sources: [{ id: 'x', type: 'json', url: 'https://example.test', enabled: true }] }));
    const fetchImpl = async () => new Response(JSON.stringify({ items: [{ title: 'bad', url: 'javascript:alert(1)' }, { title: 'redirect', url: 'https://example.test/redirect/out' }, { url: 'https://example.test/no-title' }] }), { status: 200 });
    const report = await runDiscovery({ sourcesPath, storePath, fetchImpl, env: {} });
    assert.equal(report.total_opportunities, 0);
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('SAM source fails closed without an API key', async () => {
  const root = await mkdtemp(join(tmpdir(), 'money-os-'));
  try {
    const sourcesPath = join(root, 'sources.json'), storePath = join(root, 'store.json');
    await writeFile(sourcesPath, JSON.stringify({ sources: [{ id: 'sam', type: 'sam_gov', url: 'https://api.sam.gov/opportunities/v2/search', enabled: true, api_key_env: 'SAM_KEY' }] }));
    const report = await runDiscovery({ sourcesPath, storePath, env: {}, fetchImpl: async () => { throw new Error('must not fetch'); } });
    assert.equal(report.source_results[0].status, 'error');
    assert.equal(report.source_results[0].error_class, 'Error');
    assert.equal(report.total_opportunities, 0);
  } finally { await rm(root, { recursive: true, force: true }); }
});


test('Grants.gov public API resolves official detail, eligibility and expiry', async () => {
  const root = await mkdtemp(join(tmpdir(), 'money-os-'));
  try {
    const sourcesPath = join(root, 'sources.json'), storePath = join(root, 'store.json');
    const source = {
      id: 'grants', type: 'grants_gov', url: 'https://api.grants.gov/v1/api/search2',
      enabled: true, items_path: 'data.oppHits', category: 'grant',
      attribution_text: 'This product uses the Grants.gov API but is not endorsed or certified by the U.S. Department of Health and Human Services.',
      limit: 2, detail_limit: 2, statuses: 'posted'
    };
    await writeFile(sourcesPath, JSON.stringify({ sources: [source] }));
    const fetchImpl = async (url, options) => {
      if (String(url).endsWith('/search2')) return new Response(JSON.stringify({ data: { oppHits: [
        { id: 12345, title: 'Small Business Innovation Grant', oppStatus: 'posted', openDate: '12/10/2026', closeDate: '12/30/2026', agencyName: 'Example Agency' },
        { id: 12346, title: 'Expired Grant', oppStatus: 'posted', openDate: '12/01/2026', closeDate: '12/16/2026', agencyName: 'Example Agency' }
      ] } }), { status: 200 });
      const body = JSON.parse(options.body);
      const id = body.opportunityId;
      return new Response(JSON.stringify({ data: {
        opportunityTitle: id === 12345 ? 'Small Business Innovation Grant' : 'Expired Grant',
        synopsis: {
          synopsisDesc: 'Funding for eligible applicants.',
          applicantTypes: [{ id: id === 12345 ? '23' : '21', description: id === 12345 ? 'Small businesses' : 'Individuals' }],
          awardFloorFormatted: '$5,000', awardCeilingFormatted: '$50,000'
        }
      } }), { status: 200 });
    };
    const now = new Date('2026-12-17T12:00:00Z');
    await runDiscovery({ sourcesPath, storePath, fetchImpl, env: {}, now });
    const saved = await listOpportunities({ storePath });
    const active = saved.opportunities.find(item => item.external_id === '12345');
    const expired = saved.opportunities.find(item => item.external_id === '12346');
    assert.equal(active.status, 'open');
    assert.equal(active.deadline, '2026-12-30');
    assert.deepEqual(active.eligibility_tags, ['small_business']);
    assert.equal(active.eligibility_status, 'source_listed');
    assert.ok(active.url.startsWith('https://www.grants.gov/search-results-detail/'));
    assert.ok(active.attribution.includes('not endorsed or certified'));
    assert.equal(expired.status, 'closed');
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('score is bounded and is not a revenue assertion', () => {
  assert.equal(scoreOpportunity({ title: 'x', description: 'x'.repeat(150), url: 'https://example.test', source_type: 'sam_gov', published_at: '2026-12-17T00:00:00Z' }, Date.parse('2026-12-17T01:00:00Z')), 100);
});
