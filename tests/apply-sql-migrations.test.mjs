import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

import { optionalCacheExtension } from "../tools/sql-migration-extension-policy.mjs";

const root = new URL("../", import.meta.url);
const optional = "20261226_buddy_semantic_cache_pgvector.sql";

test("an optional migration declares the extension it needs", () => {
  const sql = readFileSync(new URL(`migrations/${optional}`, root), "utf8");
  assert.equal(optionalCacheExtension(optional, sql), "vector");
});

test("ordinary migrations are never treated as optional", () => {
  const names = readdirSync(new URL("migrations/", root)).filter(
    (name) => name.endsWith(".sql") && !name.includes("pgvector"),
  );
  assert.ok(names.length > 0);
  for (const name of names) {
    const sql = readFileSync(new URL(`migrations/${name}`, root), "utf8");
    assert.equal(optionalCacheExtension(name, sql), null, name);
  }
  assert.equal(
    optionalCacheExtension("example.sql", "SELECT 1; -- dreamco:requires-extension vector"),
    null,
  );
});
