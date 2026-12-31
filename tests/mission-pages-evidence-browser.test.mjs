import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { extname, resolve, sep } from 'node:path';
import { test } from 'node:test';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const root = resolve('website');
const mime = { '.html':'text/html', '.js':'application/javascript', '.json':'application/json', '.css':'text/css', '.svg':'image/svg+xml' };

test('real offline HTTP browser verifies Mission Control audit, search and local model catalog', { timeout: 120000 }, async () => {
  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url, 'http://localhost');
      const relative = decodeURIComponent(url.pathname).replace(/^\/+/, '');
      const path = resolve(root, relative);
      if (!path.startsWith(root + sep) || relative.startsWith('api/')) { res.writeHead(404).end(); return; }
      const body = await readFile(path);
      res.writeHead(200, { 'Content-Type': mime[extname(path)] || 'application/octet-stream' }).end(body);
    } catch (_) { res.writeHead(404).end(); }
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  const base = `http://127.0.0.1:${server.address().port}`;
  let browser;
  try {
    browser = await chromium.launch({
      executablePath: process.env.DREAMCO_CHROMIUM_EXECUTABLE || undefined,
      args: ['--no-sandbox'], headless: true,
    });
    const context = await browser.newContext({ serviceWorkers: 'block' });
    const api = [];
    await context.route('**/*', (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== base) return route.abort();
      if (url.pathname.startsWith('/api/')) { api.push(url.pathname); return route.abort(); }
      return route.continue();
    });
    const page = await context.newPage();
    await page.goto(base + '/mission-control.html');
    await page.getByText(/500 matching · 500 desks/).waitFor();
    assert.equal(await page.locator('#factory-grid article').count(), 36);
    await page.locator('#factory-add').click();
    assert.equal(await page.locator('#factory-grid article').count(), 1);
    await page.locator('#factory-target').selectOption('1');
    await page.locator('#factory-repository').selectOption('Dreamcobots');
    await page.getByRole('button', {name:'Reserve selected model'}).click();
    await page.getByText(/1 local planning reservations/).waitFor();
    await page.getByRole('button', {name:'Release planning reservation'}).click();
    await page.getByRole('button', {name:'Remove local desk'}).click();
    await page.getByText(/500 desks · 0 local planning reservations/).waitFor();

    const published = JSON.parse(await readFile(resolve(root, 'data/pages-feature-audit.json'), 'utf8'));
    const attention = published.pages - published.summary.working;
    await page.getByText(new RegExp(attention + ' matching of ' + published.pages + ' published pages')).waitFor();
    assert.equal(await page.locator('#mc-pages-list article').count(), Math.min(24, attention));
    assert.match(await page.locator('#mc-pages-list').textContent(), /unavailable on static Pages/);
    // The backend route and the pages that need it come from the published audit itself.
    const searchTerm = '/api/auth/providers';
    const needing = published.rows.filter((row) => row.verdict !== 'working'
      && row.issues.some((issue) => issue.target === searchTerm));
    assert.ok(needing.length > 0 && needing.length < attention);
    await page.locator('#mc-pages-query').fill(searchTerm);
    assert.equal(await page.locator('#mc-pages-list article').count(), needing.length);
    for (const row of needing) {
      assert.ok((await page.locator('#mc-pages-list').textContent()).includes(row.page));
    }
    await page.locator('#mc-pages-query').fill('zz_no_such_page_123');
    assert.equal(await page.locator('#mc-pages-list article').count(), 0);
    await page.locator('#mc-pages-query').fill('');
    await page.locator('#mc-pages-verdict').selectOption('working');
    assert.equal(await page.locator('#mc-pages-list article').count(), 24);
    await page.locator('#mc-pages-more').click();
    assert.equal(await page.locator('#mc-pages-list article').count(), 48);
    await page.route('**/data/pages-feature-audit.json', (route) => route.fulfill({
      contentType: 'application/json', body: JSON.stringify({
        schema:'dreamco.pages_feature_audit.v1', pages:1,
        summary:{working:1, partial:0, stub:0, broken:0},
        rows:[{page:'../evil.html', verdict:'working', issues:[]}],
      }),
    }));
    await page.reload();
    await page.getByText(/Published audit unavailable or invalid/).waitFor();
    assert.equal(await page.locator('#mc-pages-list article').count(), 0);
    assert.equal(await page.locator('#mc-pages-query').isDisabled(), true);
    await page.unroute('**/data/pages-feature-audit.json');
    await page.goto(base + '/search.html');
    await page.locator('#dream-search-submit:enabled').waitFor();
    await page.locator('#dream-search-input').fill('zzqxxnonexistenttoken987654');
    await page.locator('#dream-search-submit').click();
    assert.match(await page.locator('#search-result-count').textContent(), /^0 matching records/);
    await page.locator('#dream-search-input').fill('tokenizer');
    await page.locator('#search-type-filter').selectOption('document');
    await page.locator('#dream-search-submit').click();
    assert.ok(await page.locator('#search-results article').count() > 0);
    await page.locator('#dream-search-input').fill('payments');
    await page.locator('#search-type-filter').selectOption('page');
    await page.locator('#dream-search-submit').click();
    const payments = published.rows.find((row) => row.page === 'payments.html');
    await page.getByText(new RegExp('Published static wiring: ' + payments.verdict)).first().waitFor();
    await page.locator('#dream-search-input').fill('sign in');
    await page.locator('#dream-search-submit').click();
    await page.getByText(/Published static wiring: partial; backend features unavailable on static Pages/).first().waitFor();

    await page.locator('#search-mode-web').click();
    assert.equal(await page.locator('#web-local-open').isDisabled(), true);
    assert.equal(await page.locator('#web-local-approval').isDisabled(), true);
    assert.match(await page.locator('#web-local-status').textContent(), /Unavailable on this static page/);
    assert.ok(await page.locator('#web-provider-links a').count() > 0);
    await page.route('**/data/dreamco-search-index.js', (route) => route.abort());
    await page.reload();
    assert.match(await page.locator('#search-result-count').textContent(), /Search index unavailable/);
    assert.equal(await page.locator('#dream-search-submit').isDisabled(), true);
    await page.unroute('**/data/dreamco-search-index.js');
    await page.route('**/data/markdown-documentation-search.js', (route) => route.abort());
    await page.reload();
    await page.locator('#dream-search-submit:enabled').waitFor();
    assert.match(await page.locator('#search-index-detail').textContent(), /Documentation index unavailable/);
    await page.unroute('**/data/markdown-documentation-search.js');
    await page.goto(base + '/models.html');
    await page.locator('#run-catalog-audit').click();
    assert.match(await page.locator('#benchmark-status').textContent(), /0 live models called/);
    assert.deepEqual(api, []);
    await context.close();
  } finally {
    if (browser) await browser.close();
    await new Promise((done) => server.close(done));
  }
});
