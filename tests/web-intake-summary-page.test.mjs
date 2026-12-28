import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = fs.readFileSync("website/web-intake-summary.js", "utf8");
const page = fs.readFileSync("website/buddy-learning-lab.html", "utf8");
const sample = {
  schema: "dreamco.web_training_intake_summary.v1", holdout_check_scope: "current_batch_only",
  language_scope: "python_c_cpp_rust_swift_only", review_candidates: 1, holdouts_excluded: 1,
  languages: {python:0,c:0,cpp:0,rust:1,swift:0}, methods: {sft:0,qlora:1},
  training_rows_exported: 0, weight_updates: 0, training_authorized: false, production_ready: false
};

function harness() {
  let handler;
  const file = {files: [], addEventListener(name, fn) {assert.equal(name, "change");handler=fn;}};
  const status = {textContent: ""};
  const document = {getElementById(id) {return id === "web-intake-summary-file" ? file : status;}};
  vm.runInNewContext(source, {document, fetch(){throw Error("network forbidden");}, localStorage:{setItem(){throw Error("storage forbidden");}}});
  return {status, file, change:()=>handler()};
}
test("actual local handler displays only bounded aggregate", async () => {
  assert.match(page,/web-intake-summary-file/);
  assert.match(page,/web-intake-summary\.js/);
  const h=harness();const raw=JSON.stringify(sample);
  h.file.files=[{size:raw.length,text:async()=>raw}];
  await h.change();
  assert.match(h.status.textContent,/Local unverified summary: 1 review candidates/);
  assert.match(h.status.textContent,/Zero exported training rows or weight updates/);
});
test("forged counts, raw content and training flags are refused",async()=>{
  const h=harness();
  for (const variant of [{...sample,weight_updates:1},{...sample,source_sha256:"secret"},{...sample,languages:{...sample.languages,rust:2}}]) {
    const raw=JSON.stringify(variant);h.file.files=[{size:raw.length,text:async()=>raw}];
    await h.change();assert.match(h.status.textContent,/Rejected/);assert.doesNotMatch(h.status.textContent,/secret/);
  }
  h.file.files=[{size:8193,text:async()=>{throw Error("must not read");}}];
  await h.change();assert.match(h.status.textContent,/Rejected/);
});
test("stale asynchronous selection cannot overwrite newer result",async()=>{
  const h=harness();let finish;
  h.file.files=[{size:100,text:()=>new Promise(resolve=>{finish=resolve;})}];
  const older=h.change();h.file.files=[];await h.change();finish(JSON.stringify(sample));await older;
  assert.equal(h.status.textContent,"No local summary selected.");
});
