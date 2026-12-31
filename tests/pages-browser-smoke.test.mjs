import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pages, assetFor, classifyRequest, serve, PREFIX } from '../tools/verify_pages_browser.mjs';

test('project path and inventory do not treat an escaped or absent route as a valid asset', () => {
  const dir=mkdtempSync(join(tmpdir(),'dreamco-pages-'));
  try {
    const site=join(dir,'site'); mkdirSync(site); mkdirSync(join(site,'nested'));
    writeFileSync(join(site,'index.html'),'<!doctype html><title>Home</title>');
    writeFileSync(join(site,'nested','index.html'),'<!doctype html><title>Nested</title>');
    writeFileSync(join(dir,'secret.html'),'outside fixture');
    symlinkSync(join(dir,'secret.html'),join(site,'escape.html'));
    assert.deepEqual(pages(site),['index.html','nested/index.html']);
    assert.ok(assetFor(site,PREFIX));
    assert.ok(assetFor(site,PREFIX+'nested/'));
    assert.equal(assetFor(site,PREFIX+'missing.html'),null);
    assert.equal(assetFor(site,PREFIX+'../secret.html'),null);
    assert.equal(assetFor(site,PREFIX+'escape.html'),null);
    assert.equal(assetFor(site,'/index.html'),null);
  } finally {rmSync(dir,{recursive:true,force:true});}
});
test('browser network policy denies external traffic, backend endpoints and writes', () => {
  const origin='http://127.0.0.1:1234';
  assert.equal(classifyRequest(origin+PREFIX+'buddy.html',origin,'GET'),'local');
  assert.equal(classifyRequest(origin+'/api/health',origin,'GET'),'backend_or_write');
  assert.equal(classifyRequest(origin+PREFIX+'api/health',origin,'GET'),'backend_or_write');
  assert.equal(classifyRequest(origin+PREFIX+'buddy.html',origin,'POST'),'backend_or_write');
  assert.equal(classifyRequest(origin+'/buddy.html',origin,'GET'),'outside_project');
  assert.equal(classifyRequest('https://example.com/a',origin,'GET'),'external');
});
test('static HTTP fixture exposes project path and rejects missing routes and POSTs', async () => {
  const site=mkdtempSync(join(tmpdir(),'dreamco-http-'));
  writeFileSync(join(site,'index.html'),'<title>Fixture</title>');
  const server=await serve(site);
  try {
    const response=await fetch(server.origin+PREFIX);
    assert.equal(response.status,200);
    assert.match(response.headers.get('content-type'),/text\/html/);
    assert.equal(await response.text(),'<title>Fixture</title>');
    assert.equal((await fetch(server.origin+PREFIX+'missing.html')).status,404);
    assert.equal((await fetch(server.origin+PREFIX,{method:'POST'})).status,405);
  } finally {await server.close(); rmSync(site,{recursive:true,force:true});}
});
