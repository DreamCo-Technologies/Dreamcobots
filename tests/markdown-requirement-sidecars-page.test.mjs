import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import assert from "node:assert/strict";
import test from "node:test";

const source = readFileSync(new URL("../website/markdown-requirement-sidecars.js", import.meta.url), "utf8");
const id = "md-" + "a".repeat(64);
function row(path = "docs/example.md") {
  return { document_id: id, path, sidecar: "documents/" + id + ".json",
    sidecar_sha256: "b".repeat(64), requirement_count: 3, audit_state: "not_started" };
}
function fixture(r = row()) {
  return {
    schema: "dreamco.markdown_requirement_sidecars.v1", scope: "public_safe_metadata_only",
    source_commit: "c".repeat(40), documents: [r], projected_document_count: 1,
    tracked_markdown_count: 2, withheld_document_count: 1,
  };
}
function element() {
  return { children: [], textContent: "", value: "", callbacks: {},
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; },
    addEventListener(name, callback) { this.callbacks[name] = callback; },
  };
}
async function render(data) {
  const input = element(), status = element(), list = element();
  const map = { "requirement-sidecar-search": input,
    "requirement-sidecar-status": status, "requirement-sidecar-results": list };
  runInNewContext(source, {
    document: { getElementById: key => map[key], createElement: element },
    fetch: async (url) => {
      assert.equal(url, "data/markdown-requirement-sidecars/index.json");
      return { ok: true, json: async () => data };
    },
  });
  await new Promise(resolve => setImmediate(resolve));
  return { input, status, list };
}
test("renders per-source sidecar link, count and searchable source", async () => {
  const { input, status, list } = await render(fixture());
  assert.match(status.textContent, /1\/2 public-safe source sidecars available; 1 retained locally/);
  assert.equal(list.children[0].children[0].href, "data/markdown-requirement-sidecars/documents/" + id + ".json");
  assert.equal(list.children[0].children[0].textContent, "docs/example.md");
  input.value = "unmatched";
  input.callbacks.input();
  assert.equal(list.children.length, 0);
});
test("rejects malformed sidecar paths rather than rendering unsafe links", async () => {
  const bad = row(); bad.sidecar = "../../secret.json";
  const { status, list } = await render(fixture(bad));
  assert.match(status.textContent, /unavailable or invalid/);
  assert.equal(list.children.length, 0);
});
test("path is literal text, not injected HTML", async () => {
  const { list } = await render(fixture(row("<script>alert(1)</script>")));
  assert.equal(list.children[0].children[0].textContent, "<script>alert(1)</script>");
});

test("renders the actual generated projection when supplied", async () => {
  const path = process.env.DREAMCO_SIDECAR_PUBLIC_INDEX;
  if (!path) return; // deterministic unit invocation runs the fixture cases above.
  const data = JSON.parse(readFileSync(path, "utf8"));
  assert.ok(data.documents.length > 0);
  const { status, list } = await render(data);
  assert.match(status.textContent, new RegExp(data.projected_document_count + "/" + data.tracked_markdown_count));
  assert.equal(list.children[0].children[0].href, "data/markdown-requirement-sidecars/" + data.documents[0].sidecar);
});
