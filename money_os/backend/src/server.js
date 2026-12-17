import crypto from 'node:crypto';
import express from 'express';
import { mkdir, access } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { listOpportunities, runDiscovery } from './opportunity-engine.js';
import { runOpportunityBridge } from './opportunity-bridge.js';

const app = express();
app.disable('x-powered-by');
app.use(express.json({ limit: '64kb', strict: true }));
const state = {
  startedAt: new Date().toISOString(),
  mode: process.env.MONEY_OS_MODE || 'dry-run',
  workerEnabled: process.env.MONEY_OS_WORKER_ENABLED === 'true',
  lastWorkerRun: null,
  lastWorkerError: null,
  scanInFlight: false
};
const rateWindows = new Map();
const RATE_LIMIT = Math.max(10, Math.min(300, Number(process.env.MONEY_OS_RATE_LIMIT_PER_MINUTE || 60)));

function safeEqual(left, right) {
  const a = Buffer.from(String(left || ''), 'utf8');
  const b = Buffer.from(String(right || ''), 'utf8');
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

function requireApiAuth(req, res, next) {
  const token = process.env.MONEY_OS_API_TOKEN;
  if (!token) {
    if (process.env.NODE_ENV === 'production') {
      return res.status(503).json({ error: 'MONEY_OS_API_TOKEN is required before production API access is enabled.' });
    }
    return next();
  }
  if (!safeEqual(req.get('authorization'), 'Bearer ' + token)) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  return next();
}

function rateLimit(req, res, next) {
  const key = req.ip || req.socket.remoteAddress || 'unknown';
  const now = Date.now();
  const prior = rateWindows.get(key);
  const window = !prior || now - prior.startedAt >= 60000 ? { startedAt: now, count: 0 } : prior;
  window.count += 1;
  rateWindows.set(key, window);
  if (rateWindows.size > 10000) {
    for (const [k, v] of rateWindows) if (now - v.startedAt >= 60000) rateWindows.delete(k);
  }
  if (window.count > RATE_LIMIT) return res.status(429).json({ error: 'Rate limit exceeded' });
  return next();
}

async function executeScan() {
  if (state.scanInFlight) return { accepted: false, status: 'already_running' };
  state.scanInFlight = true;
  try {
    const report = await runDiscovery();
    const resourceRefresh = await runOpportunityBridge({ operation: 'refresh_free_resources' });
    state.lastWorkerRun = new Date().toISOString();
    state.lastWorkerError = report.source_results.some(x => x.status === 'error')
      ? 'One or more configured sources failed; inspect source_results.' : null;
    return { accepted: true, mode: state.mode, ...report, resource_refresh: resourceRefresh.result };
  } catch (error) {
    state.lastWorkerError = error.message;
    throw error;
  } finally {
    state.scanInFlight = false;
  }
}

app.get('/health', (_req, res) => res.json({ ok: true, service: 'dreamco-money-os', ...state }));
app.get('/ready', async (_req, res) => {
  const blockers = [];
  if (process.env.NODE_ENV === 'production' && !process.env.MONEY_OS_API_TOKEN) blockers.push('MONEY_OS_API_TOKEN is not configured');
  if (process.env.NODE_ENV === 'production' && !process.env.MONEY_OS_PERSISTENT_DATA_DIR) blockers.push('MONEY_OS_PERSISTENT_DATA_DIR must point to a persistent writable volume');
  if (process.env.NODE_ENV === 'production' && !process.env.MONEY_OS_WORKER_ENABLED) blockers.push('MONEY_OS_WORKER_ENABLED must be true for continuous discovery');
  try {
    const dataDir = resolve(process.env.MONEY_OS_PERSISTENT_DATA_DIR || 'money_os/data');
    await mkdir(dataDir, { recursive: true });
    await access(dataDir);
  } catch { blockers.push('Money OS data directory is not writable'); }
  res.status(blockers.length ? 503 : 200).json({ ready: blockers.length === 0, blockers, ...state });
});

app.get('/api/opportunities', requireApiAuth, rateLimit, async (req, res, next) => {
  try { res.json(await listOpportunities({ limit: req.query.limit })); } catch (error) { next(error); }
});

app.post('/api/run', requireApiAuth, rateLimit, async (_req, res, next) => {
  try {
    const result = await executeScan();
    if (!result.accepted && result.status === 'already_running') return res.status(409).json(result);
    res.json(result);
  } catch (error) { next(error); }
});

app.get('/api/resources', requireApiAuth, rateLimit, async (req, res, next) => {
  try {
    const raw = typeof req.query.eligibility === 'string' ? req.query.eligibility : '';
    const tags = raw.split(',').map(x => x.trim()).filter(Boolean).slice(0, 30);
    const result = await runOpportunityBridge({ operation: 'evaluate_resources', user_eligibility_tags: tags });
    res.json({ ...result, source_data_class: 'reviewed_registry_only', last_refresh: state.lastWorkerRun });
  } catch (error) { next(error); }
});

app.get('/api/roles', requireApiAuth, rateLimit, async (_req, res, next) => {
  try { res.json(await runOpportunityBridge({ operation: 'list_roles' })); } catch (error) { next(error); }
});

app.post('/api/opportunities/evaluate', requireApiAuth, rateLimit, async (req, res, next) => {
  try {
    const { card, user_eligibility_tags = [] } = req.body || {};
    if (!card || typeof card !== 'object' || Array.isArray(card) || !Array.isArray(user_eligibility_tags)) {
      return res.status(400).json({ error: 'card object and user_eligibility_tags array are required' });
    }
    const result = await runOpportunityBridge({ operation: 'evaluate_opportunity', card, user_eligibility_tags });
    res.json(result);
  } catch (error) { next(error); }
});

app.post('/api/travel/compare', requireApiAuth, rateLimit, async (req, res, next) => {
  try {
    const quotes = req.body?.quotes;
    if (!Array.isArray(quotes) || quotes.length < 2 || quotes.length > 20) return res.status(400).json({ error: 'Provide 2 to 20 quotes' });
    const result = await runOpportunityBridge({ operation: 'compare_travel_quotes', quotes });
    res.json({ ...result, quote_data_class: 'caller_supplied_estimates', live_supplier_verification: false });
  } catch (error) { next(error); }
});

app.post('/api/travel/proposals', requireApiAuth, rateLimit, async (req, res, next) => {
  try {
    const pkg = req.body?.package;
    if (!pkg || typeof pkg !== 'object' || Array.isArray(pkg)) return res.status(400).json({ error: 'package object is required' });
    const result = await runOpportunityBridge({ operation: 'build_travel_package', package: pkg });
    res.json({ ...result, booking_executed: false, payment_executed: false });
  } catch (error) { next(error); }
});

app.use((error, _req, res, _next) => {
  console.error('Money OS request failed:', error.message);
  res.status(500).json({ error: 'Money OS request failed', detail: process.env.NODE_ENV === 'production' ? undefined : error.message });
});

const port = Number(process.env.PORT || 3100);
const server = app.listen(port, () => console.log('DreamCo Money OS listening on ' + port + ' (' + state.mode + ')'));

if (state.workerEnabled) {
  const intervalMs = Math.max(900000, Math.min(86400000, Number(process.env.MONEY_OS_WORKER_INTERVAL_MS || 86400000)));
  const runWorker = async () => {
    try {
      const result = await executeScan();
      if (result.accepted) console.log(JSON.stringify({ worker: 'money-os', ...result }));
    } catch (error) {
      console.error('Money OS scheduled scan failed:', error.message);
    }
  };
  void runWorker();
  const timer = setInterval(runWorker, intervalMs);
  timer.unref();
}

function shutdown(signal) {
  console.log('Money OS received ' + signal);
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10000).unref();
}
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
