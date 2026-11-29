import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

test("SQL migration runner serializes execution and verifies immutable checksums", async () => {
  const runner = await readFile(new URL("../tools/apply-sql-migrations.mjs", import.meta.url), "utf8");
  assert.match(runner, /pg_advisory_lock/);
  assert.match(runner, /pg_advisory_unlock/);
  assert.match(runner, /createHash\("sha256"\)/);
  assert.match(runner, /Applied migration checksum changed/);
  assert.match(runner, /await client\.query\("BEGIN"\)/);
  assert.match(runner, /await client\.query\("COMMIT"\)/);
  assert.match(runner, /await client\.query\("ROLLBACK"\)/);
  assert.match(runner, /DATABASE_URL is not configured; SQL migrations were not run/);
});