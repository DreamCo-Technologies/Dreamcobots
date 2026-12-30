import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";

const schema = readFileSync(
  resolve(process.cwd(), "foundry/sql/pgvector_hybrid_retrieval_prototype.sql"),
  "utf8",
);

test("prototype schema pins embedding dimensions and exact model revision", () => {
  assert.match(schema, /embedding VECTOR\(384\)/);
  assert.match(schema, /embedding_model_id TEXT/);
  assert.match(schema, /embedding_dimensions = 384/);
});

test("source, document and chunk tables all enforce owner RLS", () => {
  for (const table of [
    "dreamco_knowledge_sources",
    "dreamco_knowledge_documents",
    "dreamco_knowledge_chunks",
  ]) {
    assert.match(schema, new RegExp("ALTER TABLE " + table + " ENABLE ROW LEVEL SECURITY"));
    assert.match(schema, new RegExp("ALTER TABLE " + table + " FORCE ROW LEVEL SECURITY"));
  }
  assert.match(schema, /current_setting\('app\.owner_id', true\)/);
});

test("retrieval and training permissions remain separate", () => {
  assert.match(schema, /retrieval_permission BOOLEAN/);
  assert.match(schema, /training_permission BOOLEAN/);
  assert.match(schema, /license_status IN \('approved', 'unknown_pending_review', 'blocked'\)/);
});
