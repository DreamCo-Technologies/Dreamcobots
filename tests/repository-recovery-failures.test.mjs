import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = fs.readFileSync('website/repository-recovery-failures.js', 'utf8');
const repo = 'DreamCo-Technologies/Dreamcobots';
const sha = 'a'.repeat(40);

function element(tagName) {
  return {
    tagName, children: [], attrs: {}, handlers: {}, textContent: '', value: '',
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; },
    setAttribute(key, value) { this.attrs[key] = value; },
    addEventListener(key, handler) { this.handlers[key] = handler; },
  };
}

function all(node) { return [node, ...node.children.flatMap(all)]; }
function texts(node) { return all(node).map(item => item.textContent).join('\n'); }
function selectByText(node, text) { return all(node).find(item => item.textContent === text); }

async function render(data, { ok = true } = {}) {
  const mount = element('section');
  const calls = [];
  const document = {
    createElement: element,
    getElementById: key => key === 'repo-recovery-failure-panel' ? mount : null,
  };
  vm.runInNewContext(source, {
    document, Date,
    fetch: async (path, options) => {
      calls.push({ path, options });
      return { ok, json: async () => JSON.parse(JSON.stringify(data)) };
    },
  });
  await new Promise(resolve => setImmediate(resolve));
  return { mount, calls };
}

function row(runId, classification, overrides = {}) {
  return {
    repository: repo, workflow_name: 'Test Workflow', workflow_id: 9,
    run_id: runId, run_attempt: 2, head_sha: sha, classification,
    matching_open_prs: [42], run_associated_prs: [40],
    root_cause_evidence: [], jobs: [],
    job_coverage: { state: 'unavailable', observed_count: null, reason: 'job_page_budget' },
    ...overrides,
  };
}
const cause = {
  repository: repo, root_cause_id: 'RC-20128-001', family: 'runtime_regression',
  registry_status: 'IMPLEMENTED_NOT_YET_RETESTED',
  run_id: 11, job_id: 111, remediation_owner_pr: 20128,
};
function snapshot(runs, overrides = {}) {
  return {
    schema: 'dreamco.buddy.repository_recovery.v1',
    generated_at: new Date().toISOString(),
    failure_inventory: {
      schema: 'dreamco.buddy.actions_failure_inventory.v1',
      mode: 'read_only_sanitized_metadata',
      repository_count: 1, coverage_complete: false,
      observed_run_counts: { failed: 1, manual_action_required: 1, non_passing: 0, pending: 1, unknown: 0 },
      root_cause_registry_state: 'available', registered_root_causes: [cause],
      repositories: [{
        repository: repo, visibility: 'public',
        run_coverage: { state: 'partial', observed_count: 3, reported_total: 1000, reason: 'page_limit' },
        run_counts: { failed: 1, manual_action_required: 1 },
        runs,
      }],
      safety: { mutations_performed: false },
      ...overrides,
    },
  };
}

test('actual Actions page mounts one existing recovery script and registered owner controls', () => {
  const html = fs.readFileSync('website/actions.html', 'utf8');
  assert.equal((html.match(/id="repo-recovery-failure-panel"/g) || []).length, 1);
  assert.equal((html.match(/src="repository-recovery-failures\.js"/g) || []).length, 1);
  assert.match(html, /id="repo-recovery-failure-panel"[^>]*><\/section>\s*<script src="repository-recovery-failures\.js" defer><\/script>/);
  for (const path of ['website/repository-recovery-failures.js', 'website/data/recovery/repository-recovery-status.json', 'website/buddy-control.html']) assert.ok(fs.existsSync(path));
  const control = JSON.parse(fs.readFileSync('website/data/buddy-control-plane.json', 'utf8'));
  for (const id of ['actions_health', 'actions_failure_sweep']) {
    const registered = control.jobs.find(job => job.id === id);
    assert.ok(registered);
    assert.ok(fs.existsSync('.github/workflows/' + registered.workflow));
  }
});

test('Actions panel renders actual failure, manual action, bounded jobs and exact evidence links', async () => {
  const { mount, calls } = await render(snapshot([
    row(11, 'failed', {
      root_cause_evidence: [cause], job_coverage: { state: 'complete', observed_count: 1 },
      jobs: [{ job_id: 111, job_name: 'Tests', classification: 'failed', root_cause_evidence: [cause] }],
    }),
    row(12, 'manual_action_required'), row(13, 'pending'),
  ]));
  const visible = texts(mount);
  assert.match(visible, /partial or unknown coverage/);
  assert.match(visible, /observed 3 of reported 1,000/);
  assert.match(visible, /manual action: 1/i);
  assert.match(visible, /Manual action required/);
  assert.match(visible, /RC-20128-001/);
  assert.match(visible, /job evidence: complete/i);
  assert.match(visible, /job evidence: unavailable/i);
  assert.match(visible, /head [a-f0-9]{40}/);
  const hrefs = all(mount).map(item => item.href).filter(Boolean);
  assert.ok(hrefs.includes('buddy-control.html#job-actions_health'));
  assert.ok(hrefs.includes('buddy-control.html#job-actions_failure_sweep'));
  assert.ok(hrefs.includes('https://github.com/' + repo + '/actions/runs/11/job/111'));
  assert.ok(hrefs.includes('https://github.com/' + repo + '/actions/runs/12'));
  assert.ok(hrefs.includes('https://github.com/' + repo + '/pull/20128'));
  assert.ok(hrefs.includes('https://github.com/' + repo + '/pull/42'));
  assert.equal(calls.length, 1);
  assert.equal(calls[0].path, 'data/recovery/repository-recovery-status.json');
  assert.equal(calls[0].options.method, 'GET');
  assert.equal(calls[0].options.headers, undefined);
});

test('manual approval filter and search operate on observed runs only', async () => {
  const { mount } = await render(snapshot([
    row(11, 'failed', { workflow_name: 'OnlyFail' }),
    row(12, 'manual_action_required', { workflow_name: 'OnlyApproval' }),
  ]));
  const filter = all(mount).find(item => item.attrs['aria-label'] === 'Filter recovery by state');
  filter.value = 'manual_action_required';
  filter.handlers.change();
  assert.match(texts(mount), /OnlyApproval/);
  assert.doesNotMatch(texts(mount), /OnlyFail/);
  const search = all(mount).find(item => item.tagName === 'input');
  const searchLabel = all(mount).find(item => item.tagName === 'label' && item.children.includes(search));
  assert.equal(searchLabel.textContent, 'Search workflow, run, job or root cause');
  assert.equal(search.attrs['aria-label'], searchLabel.textContent);
  search.value = 'unmatched';
  search.handlers.input();
  assert.match(texts(mount), /No matching observed runs/);
  assert.doesNotMatch(texts(mount), /OnlyApproval/);
});

test('old and unavailable snapshots keep coverage unknown and owner controls available', async () => {
  for (const { data, ok } of [
    { data: { schema: 'dreamco.buddy.repository_recovery.v1' }, ok: true },
    { data: {}, ok: false },
  ]) {
    const { mount, calls } = await render(data, { ok });
    assert.match(texts(mount), /Coverage is unknown; no zero or passing claim/);
    assert.ok(all(mount).some(item => item.href === 'buddy-control.html#job-actions_health'));
    await selectByText(mount, 'Refresh recovery snapshot').handlers.click();
    assert.equal(calls.length, 2);
    assert.ok(calls.every(call => call.options.method === 'GET'));
  }
});

test('malformed identifiers cannot construct unsafe links; arbitrary labels render as text', async () => {
  const injection = '<img src=x onerror=alert(1)>';
  const data = snapshot([row(11, 'failed', { workflow_name: injection, matching_open_prs: ['javascript:alert(1)'] })]);
  data.failure_inventory.repositories.push({
    repository: 'https://evil.example/path',
    runs: [row(55, 'failed', { repository: 'https://evil.example/path' })],
  });
  const { mount } = await render(data);
  assert.match(texts(mount), /<img src=x onerror=alert\(1\)>/);
  assert.equal(all(mount).some(item => item.tagName === 'img'), false);
  const hrefs = all(mount).map(item => item.href).filter(Boolean);
  assert.ok(hrefs.every(href => !href.includes('evil.example') && !href.includes('javascript:')));
});

test('pagination is bounded and older timestamp is explicitly stale', async () => {
  const data = snapshot(Array.from({ length: 26 }, (_, i) => row(i + 1, 'failed')));
  data.generated_at = '2000-01-01T00:00:00Z';
  const { mount } = await render(data);
  assert.match(texts(mount), /Stale or unknown snapshot time/);
  assert.match(texts(mount), /Showing 25 of 26/);
  selectByText(mount, 'Show more recorded runs').handlers.click();
  assert.match(texts(mount), /Showing 26 of 26/);
});

test('coding-agent aggregate reports local claims only and never displays private details', async () => {
  const data = snapshot([]);
  data.coding_agent_coordination = {
    schema: 'dreamco.coding_agent_coordination_summary.v1',
    coverage: 'local_ledger_valid',
    source: 'local_owner_reviewed_ledger_only',
    active_count: 2,
    assignment_count: 3,
    live_github_verified: false,
    execution_authorized: false,
    assignments: [{ private: 'hidden-private-branch' }],
  };
  const { mount, calls } = await render(data);
  assert.match(texts(mount), /2 active recorded claims of 3 records/);
  assert.match(texts(mount), /Provider activation and live GitHub coverage: unknown/);
  assert.doesNotMatch(texts(mount), /hidden-private-branch/);
  assert.equal(calls.length, 1);
});

test('coding-agent aggregate missing, invalid or falsely verified remains unknown', async () => {
  for (const coordination of [undefined, { coverage: 'unavailable' }, {
    schema: 'dreamco.coding_agent_coordination_summary.v1',
    coverage: 'local_ledger_valid', source: 'local_owner_reviewed_ledger_only',
    active_count: 0, assignment_count: 0, live_github_verified: true, execution_authorized: false,
  }]) {
    const data = snapshot([]);
    data.coding_agent_coordination = coordination;
    const { mount } = await render(data);
    assert.match(texts(mount), /Coding-agent coordination: local ledger coverage unknown/);
    assert.doesNotMatch(texts(mount), /0 active recorded claims/);
  }
});

test('controller displays aggregate only when snapshot-bound and never authorizes execution', async () => {
  const data = snapshot([]);
  data.recovery_controller = {
    schema: 'dreamco.recovery_controller.v1', mode: 'local_queue_validation',
    observed_at: data.generated_at, queued_tasks: 4, deferred_tasks: 9,
    execution_authorized: false, merge_authorized: false, tasks: [{private: 'hidden-task'}],
  };
  const {mount} = await render(data);
  assert.match(texts(mount), /4 queued observations; 9 deferred by quota/);
  assert.doesNotMatch(texts(mount), /hidden-task/);
  data.recovery_controller.merge_authorized = true;
  assert.match(texts((await render(data)).mount), /queue evidence unavailable/);
});

test('local lab instructions require exact revision, authorized clone and pinned digest; no upload', async () => {
  const { mount, calls } = await render(snapshot([]));
  const visible = texts(mount);
  assert.match(visible, /Local lab:.*--lab-receipt.*authorized clone receipt.*exact revision.*pinned digest/);
  assert.match(visible, /static PASS is not execution, production readiness or training proof/);
  assert.equal(calls.length, 1);
});
