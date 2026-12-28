import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { optionalCacheExtension, shouldSkipOptionalCacheMigration } from "../tools/sql-migration-extension-policy.mjs";

test("only the exact optional pgvector migration can be deferred", () => {
  const name = "20261226_buddy_semantic_cache_pgvector.sql";
  const contents = readFileSync(new URL("../migrations/" + name, import.meta.url), "utf8");
  assert.equal(optionalCacheExtension(name, contents), "vector");
  assert.equal(optionalCacheExtension("20261201_required.sql", "CREATE TABLE required(id integer);"), null);
  assert.throws(() => optionalCacheExtension("20261201_required.sql", "-- dreamco:requires-extension vector"), /Unreviewed/);
  assert.throws(() => optionalCacheExtension(name, "-- dreamco:requires-extension other"), /Unreviewed/);
  assert.equal(shouldSkipOptionalCacheMigration(true, "configured"), false);
  assert.equal(shouldSkipOptionalCacheMigration(false, undefined), true);
  assert.throws(() => shouldSkipOptionalCacheMigration(false, "configured"), /requires the pgvector extension/);
});
