import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

// The Python bridge is replaced by a stub, so no test run touches the network.
function runScan(t, bridgeReply) {
  const dir = mkdtempSync(join(tmpdir(), 'money-os-runner-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const sources = join(dir, 'sources.json');
  const bridge = join(dir, 'bridge.sh');
  writeFileSync(sources, JSON.stringify({ sources: [] }));
  writeFileSync(bridge, `#!/bin/sh\ncat >/dev/null\necho '${JSON.stringify(bridgeReply)}'\n`, { mode: 0o755 });
  return spawnSync(process.execPath, [fileURLToPath(new URL('../src/runner.js', import.meta.url))], {
    encoding: 'utf8',
    env: { PATH: process.env.PATH, MONEY_OS_SOURCES_PATH: sources, MONEY_OS_PERSISTENT_DATA_DIR: dir, MONEY_OS_PYTHON_BIN: bridge }
  });
}

test('a scan reports discovery and the free-resource refresh', t => {
  const run = runScan(t, { ok: true, result: { refreshed: 2 } });
  assert.equal(run.status, 0, run.stderr);
  const report = JSON.parse(run.stdout);
  assert.equal(report.status, 'completed');
  assert.equal(report.mode, 'dry-run');
  assert.deepEqual(report.resource_refresh, { refreshed: 2 });
});

test('a failed refresh fails the scan instead of reporting success', t => {
  const run = runScan(t, { ok: false, error: 'registry unavailable' });
  assert.equal(run.status, 1);
  assert.equal(run.stdout, '');
  assert.deepEqual(JSON.parse(run.stderr), { status: 'failed', error: 'registry unavailable' });
});
