import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';

const actionsPageSource = readFileSync(new URL('../client/src/pages/ActionsPage.tsx', import.meta.url), 'utf8');
const serverRoutesSource = readFileSync(new URL('../server/routes.ts', import.meta.url), 'utf8');
const serverStorageSource = readFileSync(new URL('../server/storage.ts', import.meta.url), 'utf8');
const html = readFileSync(new URL('../website/actions.html', import.meta.url), 'utf8');
const buddyControl = readFileSync(new URL('../website/buddy-control.html', import.meta.url), 'utf8');
const source = readFileSync(new URL('../website/actions.js', import.meta.url), 'utf8');
const review = readFileSync(new URL('../website/actions-code-review.js', import.meta.url), 'utf8');
const nav = readFileSync(new URL('../website/nav.js', import.meta.url), 'utf8');
const worker = readFileSync(new URL('../website/service-worker.js', import.meta.url), 'utf8');
const report = JSON.parse(readFileSync(new URL('../website/data/actions-health-report.json', import.meta.url), 'utf8'));
const prospectus = JSON.parse(readFileSync(new URL('../website/data/actions-prospectus.json', import.meta.url), 'utf8'));
const repositoryProspectus = JSON.parse(readFileSync(new URL('../config/generated/actions-prospectus.json', import.meta.url), 'utf8'));
const codingGate = JSON.parse(readFileSync(new URL('../config/buddy-coding-mastery-gate.json', import.meta.url), 'utf8'));
const college = JSON.parse(readFileSync(new URL('../config/buddy-college-curriculum.json', import.meta.url), 'utf8'));

test('Actions page exposes health, filters, upgrades, safe GitHub handoff, and code review', () => {
  assert.match(html, /Actions control room/);
  assert.match(html, /id="workflow-list"/);
  assert.match(html, /id="refresh-actions"/);
  assert.match(html, /id="metric-benchmarks"/);
  assert.match(html, /id="metric-duplicates"/);
  assert.match(html, /id="actions-review-pr"/);
  assert.match(html, /Code Review Council/);
  assert.match(html, /Repository stages/);
  assert.match(html, /id="actions-agents"/);
  assert.match(html, /bots\.html\?div=DreamAgents/);
  assert.match(html, /bots\.html\?div=DreamAutomation/);
  assert.match(html, /issues-panel\.js/);
  assert.match(source, /master-directive-status\.json/);
  assert.match(source, /api\.github\.com\/repos\/\$\{REPOSITORY\}\/actions\/runs/);
  assert.match(review, /heuristic review score/);
  assert.match(review, /secret-like token/);
  assert.match(html, /cannot execute arbitrary shell commands/i);
  assert.match(html, /cannot.*deploy production/i);
});

test('Actions O*NET control link targets the existing jobs section anchor', () => {
  assert.match(html, /buddy-control\.html#bcp-jobs/);
  assert.match(buddyControl, /id="bcp-jobs"/);
  assert.doesNotMatch(html, /buddy-control\.html#job-onet_catalog/);
  assert.match(html, /O\\*NET\\/data-package build/);
});

test('Actions prospectus explains every workflow without turning static checks into runtime proof', () => {
  assert.equal(report.schema, 'dreamco.actions_health.v2');
  assert.equal(prospectus.schema, 'dreamco.actions_prospectus.v2');
  assert.equal(prospectus.workflow_count, report.workflow_count);
  // Drift guard: the committed report must cover every live workflow file
  // (it once said 91 while .github/workflows had 103).
  const liveWorkflows = readdirSync(new URL('../.github/workflows/', import.meta.url), { withFileTypes: true }).filter((entry) => entry.isFile() && /\.ya?ml$/.test(entry.name)).length;
  assert.equal(report.workflow_count, liveWorkflows);
  assert.equal(prospectus.workflow_catalog_url, 'data/actions-health-report.json');
  assert.equal(repositoryProspectus.workflows.length, report.workflow_count);
  assert.equal(report.summary.runtime_unknown_workflows, report.workflow_count);
  assert.equal(report.operational_workflow_count, 0);
  for (const workflow of report.findings) {
    assert.ok(workflow.goal.length > 2, workflow.filename);
    assert.ok(workflow.purpose.length > 10, workflow.filename);
    assert.ok(workflow.what_happens.length > 0, workflow.filename);
    assert.ok(workflow.outputs.length > 0, workflow.filename);
    assert.equal(workflow.runtime_status, 'unknown_until_run_evidence_loaded');
    assert.equal(typeof workflow.possible_duplicate, 'boolean');
  }
  assert.match(source, /What happens when it runs/);
  assert.match(source, /Known findings/);
  assert.match(source, /Duplication review/);
  assert.match(source, /Declared benchmark commands/);
});

test('Every workflow has at least three upgrades and a workflow-specific GitHub URL', () => {
  assert.equal(report.findings.length, report.workflow_count);
  assert.equal(report.critical_error_count, 0);
  for (const workflow of report.findings) {
    // The first three upgrades are the stable workflow contract. The health
    // auditor may append evidence-backed maintenance recommendations (for
    // example, an action-major upgrade), so the contract must not reject a
    // useful additional recommendation.
    assert.ok(workflow.upgrades.length >= 3, workflow.filename);
    assert.ok(workflow.github_url.endsWith(workflow.filename));
  }
});

test('Coding mastery gates college curriculum and requires evidence', () => {
  assert.equal(codingGate.promotion.includes('college curriculum'), true);
  assert.equal(codingGate.gate_levels.length >= 4, true);
  assert.equal(codingGate.anti_shortcut_rules.length >= 5, true);
  assert.equal(college.unlock, 'config/buddy-coding-mastery-gate.json');
  assert.equal(college.domains.length >= 15, true);
  assert.equal(college.mastery_rules.never_mark_mastered_from_reading_only, true);
});

test('Actions is linked and cached in the GitHub Pages shell', () => {
  assert.match(nav, /actions\.html/);
  assert.match(worker, /\.\/actions\.html/);
  assert.match(worker, /\.\/data\/actions-health-report\.json/);
});

test('React Actions page presents revenue providers as planning candidates, not guaranteed earnings', () => {
  const catalog = actionsPageSource.slice(actionsPageSource.indexOf('const REVENUE_INTEGRATIONS'), actionsPageSource.indexOf('function statusBadge'));
  assert.match(actionsPageSource, /Revenue Integrations/);
  assert.doesNotMatch(actionsPageSource, /MONEY_APIS|money-apis/i);
  assert.match(catalog, /purpose:/);
  assert.doesNotMatch(catalog, /revenue\s*:/i);
  assert.doesNotMatch(catalog, /\$[0-9]/);
  assert.match(actionsPageSource, /Plan with Buddy/);
  assert.match(actionsPageSource, /does not connect or authorize the external service/i);
});

test('Restart All Failed targets only failed tasks and task actions are scoped per task', () => {
  const failedAction = actionsPageSource.slice(actionsPageSource.indexOf('const restartFailed'), actionsPageSource.indexOf('const restartTask'));
  assert.match(failedAction, /\/api\/tasks\/restart-failed/);
  assert.match(serverRoutesSource, /app\.post\("\/api\/tasks\/restart-failed"/);
  assert.match(serverRoutesSource, /storage\.restartFailedTasks\(\)/);
  assert.match(serverStorageSource, /where\(eq\(autonomousTasks\.status, "failed"\)\)/);
  const failedLabel = actionsPageSource.indexOf('Restart All Failed');
  const failedPanelStart = actionsPageSource.lastIndexOf('<Card', failedLabel);
  const failedPanel = actionsPageSource.slice(failedPanelStart, actionsPageSource.indexOf('GitHub connection status', failedLabel));
  assert.match(failedPanel, /restartFailed\.mutate\(\)/);
  assert.doesNotMatch(failedPanel, /restartAll\.mutate/);
  assert.match(failedPanel, /Restart All Failed/);
  assert.match(failedPanel, /"Restarting" : "Restart"/);
  assert.match(actionsPageSource, /activeTaskIds\.has\(task\.id\)/);
});

test('All division filters remain available without a fake reset-to-All control', () => {
  assert.doesNotMatch(actionsPageSource, /divisions\.slice\(0,\s*8\)/);
  assert.doesNotMatch(actionsPageSource, /\+\{divisions\.length\s*-\s*8\}\s*more/);
});

test('Task statistic classes use static utility names that survive production CSS builds', () => {
  assert.ok(!actionsPageSource.includes('`border-${s.color}'));
  assert.ok(!actionsPageSource.includes('`text-${s.color}'));
  assert.match(actionsPageSource, /TASK_STAT_STYLES\[s\.color\]\.card/);
  assert.match(actionsPageSource, /TASK_STAT_STYLES\[s\.color\]\.value/);
});

test('Actions React page distinguishes loading, API failure, disconnected, and empty states', () => {
  assert.match(actionsPageSource, /pullsQ\.isError/);
  assert.match(actionsPageSource, /wfQ\.isError/);
  assert.match(actionsPageSource, /repoTreeQ\.isError/);
  assert.match(actionsPageSource, /botsQ\.isError/);
  assert.match(actionsPageSource, /tasksQ\.isError/);
  assert.match(actionsPageSource, /GitHub is not connected/);
  assert.match(actionsPageSource, /No workflow runs were returned/);
});

test('GitHub status, pull requests, workflows, and repository tree can be refreshed independently', () => {
  for (const query of ['githubQ.refetch()', 'pullsQ.refetch()', 'wfQ.refetch()', 'repoTreeQ.refetch()']) {
    assert.ok(actionsPageSource.includes(query), query);
  }
  assert.match(actionsPageSource, /pr\.number \?\? pr\.id/);
});
