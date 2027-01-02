import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
await import("../website/model-test-core.js");
const L = globalThis.DreamModelLab;
const page = readFileSync(new URL("../website/model-test-lab.html", import.meta.url), "utf8");

test("frontier models run through the user's OpenRouter account", () => {
  const req = L.buildRequest({ kind: "openrouter", model: "anthropic/claude-sonnet-4", key: "k" }, [{ role: "user", content: "hi" }]);
  assert.equal(req.url, "https://openrouter.ai/api/v1/chat/completions");
  assert.equal(req.body.model, "anthropic/claude-sonnet-4");
  assert.throws(() => L.buildRequest({ kind: "openrouter", model: "openai/gpt-5" }, []), /key/);
});
test("local and custom endpoints work, credential URLs refused", () => {
  assert.equal(L.buildRequest({ kind: "ollama", address: "http://localhost:11434", model: "llama3" }, []).url, "http://localhost:11434/api/chat");
  assert.throws(() => L.buildRequest({ kind: "other", address: "https://user:pass@example.com", model: "m" }, []), /safe/);
});
test("scoring catches wrong answers", () => {
  assert.equal(L.scoreCase({ mustInclude: ["42"] }, "The answer is 42").pass, true);
  assert.equal(L.scoreCase({ mustInclude: ["42"] }, "The answer is 41").pass, false);
});
test("simulated worlds track state across turns", () => {
  const world = L.WORLDS[0];
  const prompt = L.worldPrompt(world, world.state, "A customer arrives", "");
  assert.match(prompt[1].content, /corner shop/i);
  assert.deepEqual(L.parseWorldState("Sold bread. STATE: money=105, bread=19", world.state).money, 105);
});
test("page wires every mode and states the frontier limit honestly", () => {
  for (const id of ["mtl-ask", "mtl-run-suite", "mtl-compare", "mtl-world-step", "mtl-export"]) assert.ok(page.includes(id), id);
  assert.match(page, /cannot give free frontier access/);
  assert.match(page, /stored only in this browser/);
});
