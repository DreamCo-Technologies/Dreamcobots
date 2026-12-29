import { spawn } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');

const MAX_OUTPUT_BYTES = 2 * 1024 * 1024;

export function runOpportunityBridge(payload, {
  pythonBin = process.env.MONEY_OS_PYTHON_BIN || 'python3',
  timeoutMs = Number(process.env.MONEY_OS_PYTHON_TIMEOUT_MS || 30000),
  cwd = REPO_ROOT
} = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(pythonBin, ['-m', 'services.opportunity_engine.bridge'], {
      cwd, shell: false, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, PYTHONPATH: cwd }
    });
    let stdout = '', stderr = '', outputBytes = 0, settled = false;
    const finish = (error, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error); else resolve(value);
    };
    const timer = setTimeout(() => {
      child.kill('SIGKILL');
      finish(new Error('Python evaluation bridge timed out'));
    }, Math.max(1000, Math.min(timeoutMs, 30000)));
    child.stdout.on('data', chunk => {
      outputBytes += chunk.length;
      if (outputBytes > MAX_OUTPUT_BYTES) {
        child.kill('SIGKILL');
        finish(new Error('Python evaluation output exceeded the safety limit'));
        return;
      }
      stdout += chunk.toString('utf8');
    });
    child.stderr.on('data', chunk => { stderr = (stderr + chunk.toString('utf8')).slice(-4000); });
    child.on('error', error => finish(new Error('Python evaluation runtime unavailable: ' + error.message)));
    child.on('close', code => {
      if (settled) return;
      let parsed;
      try { parsed = JSON.parse(stdout); }
      catch { return finish(new Error('Python evaluation returned invalid JSON' + (stderr ? ': ' + stderr : ''))); }
      if (code !== 0 || parsed.ok !== true) return finish(new Error(parsed.error || 'Python evaluation failed'));
      finish(null, parsed);
    });
    child.stdin.on('error', error => finish(error));
    child.stdin.end(JSON.stringify(payload));
  });
}
