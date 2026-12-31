import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../website/train/app.js", import.meta.url), "utf8");
const body = source.match(/function countTok\(\)\{[\s\S]*?\n\}/)?.[0];

function count(text) {
  const fields = { tok: { value: text }, tokOut: { textContent: "" } };
  const context = vm.createContext({ document: { getElementById: (id) => fields[id] } });
  vm.runInContext(`${body}\ncountTok();`, context);
  return fields.tokOut.textContent;
}

test("the training page counts words split by any white space", () => {
  assert.ok(body, "countTok is still in the training page");
  assert.match(count("one two  three\nfour\tfive"), / 5 words\.$/);
  assert.match(count("lessons first"), / 2 words\.$/);
});

test("empty and blank text has no words", () => {
  assert.match(count(""), / 0 words\.$/);
  assert.match(count("   \n "), / 0 words\.$/);
});
