import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = fs.readFileSync("website/command-center/app.js", "utf8");
const snapshot = JSON.parse(fs.readFileSync("website/data/command-center/bootcamp-readiness.json", "utf8"));

function contextFor(response) {
  const app = {innerHTML: ""}, tabs = {innerHTML: ""};
  const paths = [];
  const context = vm.createContext({
    document: {getElementById: (id) => id === "app" ? app : tabs},
    window: {},
    fetch: async (path) => {
      paths.push(path);
      if (path === "/api/health") return {ok:true,json:async()=>({status:"test",bots:0})};
      if (path === "/api/export/investor") return {ok:true,json:async()=>({dealsScored:0,memoryItems:0,revenue:0})};
      return response(path);
    },
  });
  vm.runInContext(source.replace(/render\(\);\s*$/, ""), context);
  return {context,app,tabs,paths};
}

test("real Bootcamp tab renders generated source snapshot and unknown counts", async () => {
  const {context, app, tabs, paths} = contextFor(async () => ({ok:true,json:async()=>snapshot}));
  await vm.runInContext('current = "Bootcamp"; render()', context);
  assert.match(tabs.innerHTML, /Bootcamp/);
  assert.match(app.innerHTML, /Independent target identities<\/h3><strong>120/);
  assert.match(app.innerHTML, /Verified full-weight models trained<\/h3><strong>Unavailable/);
  assert.match(app.innerHTML, /PASS_CANDIDATES_ONLY/);
  assert.match(app.innerHTML, /No production-ready claim/);
  assert.equal(paths[0], "data/command-center/bootcamp-readiness.json");
});

test("Bootcamp tab falls back to canonical path and escapes source data", async () => {
  const altered = {...snapshot, blockers: ["<img src=x onerror=alert(1)>"]};
  const {context, app, paths} = contextFor(async path => path.startsWith("data/") ? {ok:false} : {ok:true,json:async()=>altered});
  await vm.runInContext('current = "Bootcamp"; render()', context);
  assert.deepEqual(paths, ["data/command-center/bootcamp-readiness.json","command-center/data/bootcamp-readiness.json"]);
  assert.match(app.innerHTML, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(app.innerHTML, /<img src=x/);
});

test("missing or invalid snapshot shows unavailable rather than readiness", async () => {
  const {context,app} = contextFor(async()=>({ok:false}));
  await vm.runInContext('current = "Bootcamp"; render()', context);
  assert.match(app.innerHTML, /No current readiness evidence snapshot available/);
});

test("web modules display targets only and no training claim", async () => {
  const {context, app} = contextFor(async () => ({ok:true,json:async()=>snapshot}));
  await vm.runInContext('current = "Bootcamp"; render()', context);
  assert.match(app.innerHTML, /WEB-101/);
  assert.match(app.innerHTML, /Target: 92% entity_triple_precision/);
  assert.match(app.innerHTML, /Target: 88% solution_accuracy/);
  assert.match(app.innerHTML, /Target: 90% pairwise_order_accuracy/);
  assert.match(app.innerHTML, /Verified mastery: Unavailable/);
  assert.doesNotMatch(app.innerHTML, /fictional reviewed/);
});
