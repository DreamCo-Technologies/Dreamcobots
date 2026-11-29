import assert from "node:assert/strict";
import test from "node:test";

import { buildLibraryExport, normalizeCategory, validateLibrary } from "../website/my-subjects.js";

const valid = {
  id: "ai-business-operations",
  name: "AI Business Operations",
  description: "Design and improve business operations with people and AI working together.",
  subcategories: ["Inventory", "Customer support"],
  human: "Approve high-impact decisions.",
  ai: "Draft analyses and automate routine tasks.",
  robot: "Perform bounded physical inspections.",
  together: "People supervise AI plans and robot actions.",
};

test("custom subjects preserve original DreamCo explanations and collaboration fields", () => {
  const item = normalizeCategory(valid);
  assert.equal(item.id, valid.id);
  assert.equal(item.description, valid.description);
  assert.deepEqual(item.subcategories, valid.subcategories);
  assert.equal(item.human, valid.human);
  assert.equal(item.ai, valid.ai);
  assert.equal(item.robot, valid.robot);
  assert.equal(item.together, valid.together);
});

test("category IDs and explanations are validated", () => {
  assert.throws(() => normalizeCategory({ ...valid, id: "../outside" }), /Category ID/);
  assert.throws(() => normalizeCategory({ ...valid, description: "short" }), /explanation/);
});

test("library import rejects unknown schema, duplicates, and oversized category counts", () => {
  assert.throws(() => validateLibrary({ schema: "other", version: 1, categories: [valid] }), /not a supported/);
  assert.throws(() => validateLibrary({ schema: "dreamco.custom_subject_library.v1", version: 1, categories: [valid, valid] }), /unique/);
  assert.throws(() => validateLibrary({ schema: "dreamco.custom_subject_library.v1", version: 1, categories: Array(501).fill(valid) }), /500/);
});

test("export is versioned, normalized, and contains only custom subject data", () => {
  const result = buildLibraryExport([valid]);
  assert.equal(result.schema, "dreamco.custom_subject_library.v1");
  assert.equal(result.version, 1);
  assert.equal(result.categories.length, 1);
  assert.equal(result.categories[0].name, valid.name);
});
