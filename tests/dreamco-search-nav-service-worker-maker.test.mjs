import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
const site = new URL("../website/", import.meta.url);
const read = (name) => readFileSync(new URL(name, site), "utf8");

test("every file kept for offline use exists, and none is listed twice", () => {
  const list = read("service-worker.js").match(/APP_SHELL = \[([\s\S]*?)\];/)[1].match(/'\.\/[^']*'/g).map((s) => s.slice(3, -1));
  assert.equal(new Set(list).size, list.length);
  for (const name of list) if (name) assert.ok(existsSync(new URL(name.split("?")[0], site)), name);
});

test("the maker can be found in the menu, in search and from the old address", () => {
  assert.match(read("nav.js"), /href: 'dream-maker\.html', label: 'Make anything/);
  assert.match(read("data/dreamco-search-index.js"), /dream-maker\.html/);
  assert.match(readFileSync(new URL("../dream-maker.html", import.meta.url), "utf8"), /url=website\/dream-maker\.html/);
});
