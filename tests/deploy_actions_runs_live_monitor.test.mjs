import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const root = new URL("../", import.meta.url);
const page = await readFile(new URL("website/live-monitor.html", root), "utf8");
const script = await readFile(new URL("website/actions-runs-monitor.js", root), "utf8");
const workflow = await readFile(new URL(".github/workflows/deploy-buddy-pages.yml", root), "utf8");

test("Live Monitor loads the all-runs client and exposes accessible run controls", () => {
  assert.match(page, /actions-runs-monitor\.js/);
  assert.match(page, /runs-list/);
  assert.match(page, /runs-refresh/);
  assert.match(page, /runs-older/);
  assert.match(page, /runs-status/);
  assert.match(page, /runs-workflow/);
  assert.match(page, /runs-event/);
});

test("monitor reads the public repository Actions API without embedded credentials", () => {
  assert.match(script, /api\.github\.com\/repos\/DreamCo-Technologies\/Dreamcobots/);
  assert.match(script, /\/actions\/runs\?per_page=/);
  assert.doesNotMatch(script, /gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}/);
  assert.doesNotMatch(script, /localStorage|sessionStorage/);
});

test("run history is paginated and refresh preserves previously loaded pages", () => {
  assert.match(script, /PAGE_SIZE = 100/);
  assert.match(script, /page=\"\+page/);
  assert.match(script, /Load older runs/);
  assert.match(script, /new Map\(state\.runs\.map/);
  assert.match(script, /byId\.set\(r\.id,r\)/);
});

test("monitor shows run metadata, filters, job details and failed steps", () => {
  for (const token of ["head_branch", "head_sha", "run_attempt", "workflow_id", "event", "actions/runs/"]) {
    assert.ok(script.includes(token), "missing monitor field or API path: " + token);
  }
  assert.match(script, /Failed step:/);
  assert.match(script, /Show jobs/);
  assert.match(script, /runs-search/);
});

test("monitor refreshes periodically and surfaces API failures without hiding prior rows", () => {
  assert.match(script, /REFRESH_MS = 120000/);
  assert.match(script, /window\.setInterval/);
  assert.match(script, /Previously loaded rows remain visible/);
  assert.match(script, /Rate limit may have been reached/);
});

test("Pages build syntax-checks and requires the monitor assets", () => {
  assert.match(workflow, /node --check website\/actions-runs-monitor\.js/);
  assert.match(workflow, /test -s website\/live-monitor\.html/);
  assert.match(workflow, /test -s website\/actions-runs-monitor\.js/);
});
