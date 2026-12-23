import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const manifest = JSON.parse(readFileSync("website/manifest.webmanifest", "utf8"));
const serviceWorker = readFileSync("website/service-worker.js", "utf8");
const buddyHtml = readFileSync("website/buddy.html", "utf8");

const shellMatch = serviceWorker.match(/const APP_SHELL = \[([\s\S]*?)\n\];/);
assert.ok(shellMatch, "service worker must declare a parseable APP_SHELL array");
const shellPaths = [...shellMatch[1].matchAll(/'([^']+)'/g)].map((match) => match[1]);

test("PWA manifest has a valid standalone Buddy launch contract", () => {
  assert.equal(manifest.name, "Buddy by DreamCo");
  assert.equal(manifest.short_name, "Buddy");
  assert.equal(manifest.display, "standalone");
  assert.ok(manifest.start_url);
  assert.ok(manifest.scope);
  assert.ok(manifest.start_url.startsWith(manifest.scope));
  assert.ok(manifest.icons.length >= 2);
  assert.match(buddyHtml, /rel=["']manifest["']/);
});

test("PWA shell precaches the minimum offline launch surface", () => {
  for (const required of [
    "./buddy.html",
    "./phone.html",
    "./manifest.webmanifest",
    "./buddy.js?v=37",
    "./assets/images/buddy-icon-192.png",
    "./assets/images/buddy-icon-512.png",
  ]) {
    assert.ok(shellPaths.includes(required), `offline shell is missing ${required}`);
  }
  assert.match(serviceWorker, /cache\.addAll\(APP_SHELL\)/);
  assert.match(serviceWorker, /self\.skipWaiting\(\)/);
  assert.match(serviceWorker, /self\.clients\.claim\(\)/);
});

test("service worker excludes API and cross-origin requests from its cache strategy", () => {
  assert.match(serviceWorker, /if \(request\.method !== 'GET'\) return/);
  assert.match(serviceWorker, /url\.origin !== self\.location\.origin \|\| url\.pathname\.includes\('\/api\/'\)/);
});

test("service worker provides a navigation fallback for offline launch", () => {
  assert.match(serviceWorker, /request\.mode === 'navigate'/);
  assert.match(serviceWorker, /caches\.match\('\.\/buddy\.html'\)/);
});
