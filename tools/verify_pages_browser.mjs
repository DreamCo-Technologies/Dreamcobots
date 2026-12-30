#!/usr/bin/env node
/** Read-only browser smoke over the Pages project path, with no external traffic.
 * Run: node tools/verify_pages_browser.mjs --site website --source website --report reports/pages-browser-smoke.json
 * The report is not proof of backend operations or unexercised buttons.
 */
import { createServer } from 'node:http';
import { createReadStream, existsSync, readdirSync, statSync, realpathSync, mkdirSync, writeFileSync } from 'node:fs';
import { resolve, relative, dirname, extname, sep } from 'node:path';
import { pathToFileURL } from 'node:url';

export const PREFIX = '/Dreamcobots/';
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webmanifest': 'application/manifest+json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.ico': 'image/x-icon', '.wasm': 'application/wasm', '.txt': 'text/plain', '.xml': 'application/xml', '.woff2': 'font/woff2' };
const within = (base, file) => file === base || file.startsWith(base + sep);
export function pages(root) {
  const base = resolve(root);
  const walk = dir => readdirSync(dir, { withFileTypes: true }).flatMap(entry => {
    if (entry.isSymbolicLink() || ['node_modules', '.git', 'vendor'].includes(entry.name)) return [];
    const path = resolve(dir, entry.name);
    return entry.isDirectory() ? walk(path) : entry.isFile() && entry.name.endsWith('.html') ? [relative(base, path).split(sep).join('/')] : [];
  });
  return walk(base).sort();
}
export function assetFor(root, pathname) {
  const base = realpathSync(root);
  if (!pathname.startsWith(PREFIX)) return null;
  try {
    let file = resolve(base, decodeURIComponent(pathname.slice(PREFIX.length)));
    if (!within(base, file) || !existsSync(file)) return null;
    if (statSync(file).isDirectory()) file = resolve(file, 'index.html');
    if (!within(base, file) || !existsSync(file) || !statSync(file).isFile()) return null;
    const actual = realpathSync(file);
    return within(base, actual) ? actual : null;
  } catch { return null; }
}
export async function serve(root) {
  const server = createServer((req, res) => {
    if (!['GET', 'HEAD'].includes(req.method)) { res.writeHead(405).end(); return; }
    let file;
    try { file = assetFor(root, new URL(req.url, 'http://localhost').pathname); } catch {}
    if (!file) { res.writeHead(404, {'content-type':'text/plain'}).end('Not found'); return; }
    res.writeHead(200, {'Content-Type': MIME[extname(file).toLowerCase()] || 'application/octet-stream', 'Content-Length': statSync(file).size, 'Cache-Control': 'no-store'});
    if (req.method === 'HEAD') res.end();
    else createReadStream(file).on('error', () => res.destroy()).pipe(res);
  });
  await new Promise((accept, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', accept); });
  return { origin: 'http://127.0.0.1:' + server.address().port, close: () => new Promise(accept => {server.close(accept); server.closeAllConnections();}) };
}
export function isBackend(pathname) { return /(?:^|\/)api(?:\/|$)/.test(pathname); }
export function classifyRequest(url, origin, method) {
  const target = new URL(url);
  if (['data:', 'blob:'].includes(target.protocol)) return 'local';
  if (target.origin !== origin) return 'external';
  if (!['GET', 'HEAD'].includes(method) || isBackend(target.pathname)) return 'backend_or_write';
  return target.pathname.startsWith(PREFIX) ? 'local' : 'outside_project';
}
function issue(code, detail) { return {code, detail}; }
async function smokePage(browser, origin, route, viewport) {
  const context = await browser.newContext({viewport, serviceWorkers:'block', acceptDownloads:false});
  const failures = [], skipped = new Set(), consoleErrors = [];
  try {
    await context.route('**/*', async intercepted => {
      const request = intercepted.request();
      const classification = classifyRequest(request.url(), origin, request.method());
      if (classification === 'local') return intercepted.continue();
      const url = new URL(request.url());
      if (classification === 'outside_project') failures.push(issue('outside_project', url.pathname));
      else skipped.add(classification + ': ' + url.origin + url.pathname);
      return intercepted.abort();
    });
    const page = await context.newPage();
    page.on('pageerror', err => failures.push(issue('javascript', err.message)));
    page.on('console', msg => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
    page.on('response', res => {
      if (classifyRequest(res.url(), origin, res.request().method()) === 'local' && res.status() >= 400)
        failures.push(issue('http_' + res.status(), new URL(res.url()).pathname));
    });
    const encoded = route.split('/').map(encodeURIComponent).join('/');
    const response = await page.goto(origin + PREFIX + encoded, {waitUntil:'load', timeout:20000});
    if (!response || !response.ok()) failures.push(issue('document_status', String(response?.status() ?? 'no response')));
    // Allow render callbacks and early asynchronous data handlers to settle.
    await page.waitForTimeout(300);
    const metrics = await page.evaluate(() => ({
      title: document.title,
      width: document.documentElement.scrollWidth,
      viewport: document.documentElement.clientWidth,
      links: document.querySelectorAll('a[href]').length,
      controls: document.querySelectorAll('button,input,select,textarea,[role=button]').length
    }));
    if (!metrics.title.trim()) failures.push(issue('missing_title', route));
    if (metrics.width > metrics.viewport + 2) failures.push(issue('horizontal_overflow', metrics.width + ' > ' + metrics.viewport));
    return {route, viewport, finalPath:new URL(page.url()).pathname, metrics, failures, skipped:[...skipped].sort(), consoleErrors:[...new Set(consoleErrors)].slice(0,30)};
  } catch (err) {
    failures.push(issue('browser_error', String(err.message || err)));
    return {route, viewport, failures, skipped:[...skipped].sort(), consoleErrors:[...new Set(consoleErrors)].slice(0,30)};
  } finally { await context.close(); }
}
async function personaFlow(browser, origin) {
  const context = await browser.newContext({serviceWorkers:'block', acceptDownloads:true});
  try {
    await context.route('**/*', route => classifyRequest(route.request().url(), origin, route.request().method()) === 'local' ? route.continue() : route.abort());
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(origin + PREFIX + 'buddy-personality-studio.html', {waitUntil:'load'});
    const check = (condition, message) => { if (!condition) throw Error(message); };
    check(await page.getByRole('slider', {name:'warmth', exact:true}).count() === 1, 'trait slider lacks accessible label');
    await page.locator('#displayName').fill('__proto__');
    await page.locator('#speechRate').fill('1.5');
    await page.locator('#saveCharacter').click();
    await page.reload();
    await page.locator('#savedCharacters').selectOption('__proto__');
    await page.locator('#loadCharacter').click();
    check(await page.locator('#speechRateValue').textContent() === '1.50', 'saved speaking rate label not restored');
    await page.locator('#preview').click();
    const profile = JSON.parse(await page.locator('#result').textContent());
    check(profile.display_name === '__proto__' && profile.voice.speaking_rate === 1.5 && profile.privacy.local_only, 'local profile round trip mismatch');
    const download = page.waitForEvent('download');
    await page.locator('#export').click();
    check((await download).suggestedFilename().endsWith('-profile.json'), 'profile export absent');
    await page.locator('#deleteCharacter').click();
    check(await page.locator('#savedCharacters option').count() === 1, 'profile deletion failed');
    check(errors.length === 0, errors.join('; '));
    return {flow:'persona local save/load/preview/export/delete', passed:true};
  } catch (error) { return {flow:'persona local save/load/preview/export/delete',passed:false,error:String(error.message || error)}; }
  finally { await context.close(); }
}
async function offlineShellFlow(browser, origin) {
  const context = await browser.newContext({serviceWorkers:'allow'});
  try {
    await context.route('**/*', route => classifyRequest(route.request().url(), origin, route.request().method()) === 'local' ? route.continue() : route.abort());
    const page = await context.newPage();
    await page.goto(origin + PREFIX + 'buddy.html',{waitUntil:'load',timeout:30000});
    await page.waitForFunction(() => Boolean(navigator.serviceWorker?.controller),null,{timeout:60000});
    await context.setOffline(true);
    await page.reload({waitUntil:'domcontentloaded',timeout:30000});
    await page.locator('#buddy-input').waitFor({state:'visible',timeout:10000});
    if (!(await page.title()).includes('Buddy')) throw Error('Offline Buddy shell title mismatch');
    return {flow:'installed service-worker Buddy shell offline reload',passed:true};
  } catch (error) { return {flow:'installed service-worker Buddy shell offline reload',passed:false,error:String(error.message || error)}; }
  finally { await context.close(); }
}
async function main() {
  const args = process.argv.slice(2);
  const value = (key, fallback) => { const index = args.indexOf(key); return index < 0 ? fallback : args[index+1]; };
  const site = resolve(value('--site','website')), source = resolve(value('--source','website'));
  const reportPath = resolve(value('--report','reports/pages-browser-smoke.json'));
  const inventory = pages(source);
  if (!inventory.length) throw Error('No source HTML pages found');
  const only = value('--only', null);
  const selected = only ? inventory.filter(path => path === only) : inventory;
  if (!selected.length) throw Error('No matching HTML pages');
  const { chromium } = await import('@playwright/test');
  const local = await serve(site);
  let browser;
  try {
    browser = await chromium.launch({headless:true, executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH || undefined});
    const workloads = selected.flatMap(route => [{route,viewport:{width:1440,height:900}},{route,viewport:{width:390,height:844}}]);
    const results = new Array(workloads.length);
    let next = 0;
    await Promise.all(Array.from({length:Math.min(3,workloads.length)}, async () => {
      while (next < workloads.length) {
        const index = next++, {route,viewport} = workloads[index];
        results[index] = await smokePage(browser, local.origin, route, viewport);
      }
    }));
    const flows = selected.includes('buddy-personality-studio.html') ? [await personaFlow(browser,local.origin)] : [];
    if (selected.includes('buddy.html')) flows.push(await offlineShellFlow(browser,local.origin));
    const failed = results.filter(r => r.failures.length).length;
    const report = {schema:'dreamco.pages_browser_smoke.v1', headSha:process.env.GITHUB_SHA || null, checkedAt:new Date().toISOString(), sourcePages:inventory.length, selectedPages:selected.length, pageViewportChecks:results.length, failedPageViewportChecks:failed, passedPageViewportChecks:results.length-failed, flows, results, ok:failed===0 && flows.every(f=>f.passed), boundary:'Chromium navigation, early JS/data errors, horizontal overflow and explicit local persona and offline-shell flows where selected. External requests, credentials, APIs, paid and write actions blocked. Unclicked controls, real devices, offline behavior beyond the Buddy shell, and backend functionality are not certified.'};
    mkdirSync(dirname(reportPath), {recursive:true});
    writeFileSync(reportPath, JSON.stringify(report,null,2)+'\n');
    console.log(JSON.stringify({sourcePages:report.sourcePages,selectedPages:report.selectedPages,pageViewportChecks:report.pageViewportChecks,failed,flows,ok:report.ok}));
    if (!report.ok) process.exitCode=1;
  } finally { if (browser) await browser.close(); await local.close(); }
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) await main();
