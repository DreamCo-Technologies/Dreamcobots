import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";

const root = new URL("../", import.meta.url);
const runner = readFileSync(new URL("tools/apply-sql-migrations.mjs", root), "utf8");
const source = runner.match(/\/(\^--.*requires-extension.*)\/im/)?.[1];
const required = (sql) => sql.match(new RegExp(source, "im"))?.[1];

test("an optional migration declares the extension it needs", () => {
  const sql = readFileSync(
    new URL("migrations/20261226_buddy_semantic_cache_pgvector.sql", root),
    "utf8",
  );
  assert.equal(required(sql), "vector");
});

test("ordinary migrations are never treated as optional", () => {
  const names = readdirSync(new URL("migrations/", root)).filter(
    (name) => name.endsWith(".sql") && !name.includes("pgvector"),
  );
  assert.ok(names.length > 0);
  for (const name of names) {
    assert.equal(required(readFileSync(new URL(`migrations/${name}`, root), "utf8")), undefined, name);
  }
  assert.equal(required("SELECT 1; -- dreamco:requires-extension vector"), undefined);
});
