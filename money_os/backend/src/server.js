import express from 'express';
import { rateLimit } from 'express-rate-limit';
import { mkdir, access, readFile, writeFile, rename, unlink } from 'node:fs/promises';
import crypto, { randomUUID } from 'node:crypto';
import { checkPaymentLedgerReadiness, checkStripeWebhookReadiness, listVerifiedSettledReceipts, acquireMoneyOsWorkerLease, verifyMoneyOsWorkerLease, closePaymentLedgerPool } from './payment-reconciliation.js';
import { dirname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { listOpportunities, runDiscovery } from './opportunity-engine.js';
import { runOpportunityBridge } from './opportunity-bridge.js';
import { MAX_BATCH, rankOpportunities } from './opportunity-economics.js';
import { searchDuffelFlights, refreshDuffelFlightOffer, duffelConfigurationReady } from './travel-duffel.js';

const app = express();
app.disable('x-powered-by');
app.use((_req, res, next) => {
  res.set('X-Content-Type-Options', 'nosniff');
  res.set('Referrer-Policy', 'no-referrer');
  res.set('Cache-Control', 'no-store');
  next();
});
app.use(express.json({ limit: '64kb', strict: true }));
const state = {
  startedAt: new Date().toISOString(),
  mode: process.env.MONEY_OS_MODE || 'dry-run',
  workerEnabled: process.env.MONEY_OS_WORKER_ENABLED === 'true',
  lastWorkerRun: null,
  lastWorkerError: null,
  scanInFlight: false,
  workerLeaseAcquired: false
};
const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const DATA_DIR = resolve(process.env.MONEY_OS_PERSISTENT_DATA_DIR || join(REPO_ROOT, 'money_os/data'));
const EVALUATED_STORE = resolve(process.env.MONEY_OS_EVALUATED_STORE_PATH || join(DATA_DIR, 'evaluated_opportunities.json'));
let evaluationWrite = Promise.resolve();
const RATE_LIMIT = Math.max(10, Math.min(300, Number(process.env.MONEY_OS_RATE_LIMIT_PER_MINUTE || 60)));
const limiter = () => rateLimit({
  windowMs: 60_000,
  limit: RATE_LIMIT,
  standardHeaders: true,
  legacyHeaders: false,
  // Clients are counted by socket address; a forwarded address is not trusted here.
  validate: { xForwardedForHeader: false },
  message: { error: 'Rate limit exceeded' }
});
// Runs before the token check, so guessing tokens is limited too.
const apiRateLimit = limiter();
// Counted apart from the API, so API traffic cannot make health probes fail.
const readinessRateLimit = limiter();
let workerTimer = null;
let workerTask = null;
let shuttingDown = false;

function safeEqual(left, right) {
  const a = Buffer.from(String(left || ''), 'utf8');
  const b = Buffer.from(String(right || ''), 'utf8');
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

function requireApiAuth(req, res, next) {
  const token = process.env.MONEY_OS_API_TOKEN;
  if (!token || Buffer.byteLength(token, 'utf8') < 32) {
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

async function saveEvaluation(item) {
  if (process.env.NODE_ENV === 'production' && !state.workerLeaseAcquired) throw new Error('Only the Money OS worker leader can persist evaluations');
  if (!item || typeof item.idea_id !== 'string' || !item.idea_id.trim()) throw new Error('Evaluated opportunity requires idea_id');
  evaluationWrite = evaluationWrite.catch(() => {}).then(async () => {
    let items = [];
    try { const parsed = JSON.parse(await readFile(EVALUATED_STORE, 'utf8')); items = Array.isArray(parsed.items) ? parsed.items : []; }
    catch (error) { if (error.code !== 'ENOENT') throw error; }
    const cutoff = Date.now() - 180 * 24 * 60 * 60 * 1000;
    const retained = items.filter(value => {
      const timestamp = Date.parse(value.evaluated_at || '');
      return Number.isFinite(timestamp) && timestamp >= cutoff;
    });
    const byId = new Map(retained.map(value => [value.idea_id, value]));
    byId.set(item.idea_id, { ...item, evaluated_at: new Date().toISOString() });
    const bounded = [...byId.values()].sort((a, b) => String(a.evaluated_at || '').localeCompare(String(b.evaluated_at || ''))).slice(-5000);
    await mkdir(dirname(EVALUATED_STORE), { recursive: true });
    const temp = EVALUATED_STORE + '.' + randomUUID() + '.tmp';
    await writeFile(temp, JSON.stringify({ schema: 'dreamco.money_os.evaluated_opportunities.v1', items: bounded }, null, 2) + '\n', { mode: 0o600 });
    await rename(temp, EVALUATED_STORE);
  });
  return evaluationWrite;
}

async function listEvaluations(limit = 100) {
  try {
    const parsed = JSON.parse(await readFile(EVALUATED_STORE, 'utf8'));
    const items = Array.isArray(parsed.items) ? parsed.items : [];
    return { items: items.sort((a, b) => String(b.evaluated_at || '').localeCompare(String(a.evaluated_at || ''))).slice(0, Math.max(1, Math.min(500, Number(limit) || 100))) };
  } catch (error) { if (error.code === 'ENOENT') return { items: [] }; throw error; }
}
async function executeScan() {
  if (process.env.NODE_ENV === 'production' && (!state.workerLeaseAcquired || !await verifyMoneyOsWorkerLease())) throw new Error('This instance does not own a live Money OS worker lease');
  if (state.scanInFlight) return { accepted: false, status: 'already_running' };
  state.scanInFlight = true;
  try {
    const report = await runDiscovery();
    const resourceRefresh = await runOpportunityBridge({ operation: 'refresh_free_resources' });
    state.lastWorkerRun = new Date().toISOString();
    state.lastWorkerError = report.source_results.some(x => x.status === 'error' || Number(x.unverified_eligibility || 0) > 0)
      ? 'One or more configured sources failed or returned unverified eligibility details; inspect source_results.'
      : Number(resourceRefresh.result?.quarantined_count || 0) > 0
        ? 'One or more reviewed free resources failed verification and were quarantined.'
        : null;
    return { accepted: true, mode: state.mode, ...report, resource_refresh: resourceRefresh.result };
  } catch (error) {
    state.lastWorkerError = error?.name || 'WorkerError';
    throw error;
  } finally {
    state.scanInFlight = false;
  }
}

app.get('/health', (_req, res) => res.json({ ok: true, service: 'dreamco-money-os', ...state }));
app.get('/ready', readinessRateLimit, async (_req, res) => {
  const blockers = [];
  if (process.env.NODE_ENV === 'production' && (!process.env.MONEY_OS_API_TOKEN || Buffer.byteLength(process.env.MONEY_OS_API_TOKEN, 'utf8') < 32)) blockers.push('MONEY_OS_API_TOKEN must be configured with at least 32 bytes');
  if (process.env.NODE_ENV === 'production' && (!process.env.MONEY_OS_PERSISTENT_DATA_DIR || !isAbsolute(process.env.MONEY_OS_PERSISTENT_DATA_DIR))) {
    blockers.push('MONEY_OS_PERSISTENT_DATA_DIR must be an absolute path on a persistent writable volume');
  }
  if (process.env.NODE_ENV === 'production' && process.env.MONEY_OS_WORKER_ENABLED !== 'true') blockers.push('MONEY_OS_WORKER_ENABLED must be true for continuous discovery');
  if (process.env.NODE_ENV === 'production' && state.workerEnabled) {
    try {
      state.workerLeaseAcquired = state.workerLeaseAcquired
        ? await verifyMoneyOsWorkerLease()
        : await acquireMoneyOsWorkerLease();
    } catch { state.workerLeaseAcquired = false; }
    if (!state.workerLeaseAcquired) blockers.push('Another instance owns the Money OS worker lease or the lease database is unavailable');
  }
  if (process.env.NODE_ENV === 'production') {
    try {
      const paymentsBase = new URL(process.env.DREAMPAYMENTS_BASE_URL || '');
      if (paymentsBase.protocol !== 'https:' || paymentsBase.username || paymentsBase.password || !process.env.OWNER_BILLING_TOKEN) blockers.push('DreamPayments owner-authenticated HTTPS sales preview forwarding is not configured');
    } catch { blockers.push('DreamPayments owner-authenticated HTTPS sales preview forwarding is not configured'); }
  }
  const verifiedEligibilityTags = (process.env.MONEY_OS_VERIFIED_ELIGIBILITY_TAGS || '').split(',').map(x => x.trim()).filter(Boolean);
  if (process.env.NODE_ENV === 'production' && verifiedEligibilityTags.length === 0) blockers.push('No server-verified eligibility profile is configured');
  if (process.env.NODE_ENV === 'production' && process.env.MONEY_OS_COMMERCIAL_USE_REQUIRED !== 'true') blockers.push('Commercial-use rights must be required for client fulfillment');
  if (process.env.NODE_ENV === 'production' && (!process.env.MONEY_OS_HTTP_USER_AGENT || !process.env.MONEY_OS_HTTP_USER_AGENT.includes('@'))) blockers.push('MONEY_OS_HTTP_USER_AGENT must include a real operator contact email for public API terms compliance');
  try {
    const dataDir = resolve(process.env.MONEY_OS_PERSISTENT_DATA_DIR || join(REPO_ROOT, 'money_os/data'));
    await mkdir(dataDir, { recursive: true });
    await access(dataDir);
    const probe = resolve(dataDir, '.money-os-write-probe-' + randomUUID());
    await writeFile(probe, 'ok', { mode: 0o600 });
    await unlink(probe);
  } catch { blockers.push('Money OS data directory is not writable'); }
  let paymentLedger = { configured: false, ready: false, reason: 'DATABASE_URL is not configured' };
  let stripeWebhook = { configured: false, ready: false, reason: 'Not checked outside production' };
  if (process.env.NODE_ENV === 'production') {
    paymentLedger = await checkPaymentLedgerReadiness();
    if (!paymentLedger.ready) blockers.push(paymentLedger.reason || 'DreamPayments settlement ledger is not ready');
    stripeWebhook = await checkStripeWebhookReadiness();
    if (!stripeWebhook.ready) blockers.push(stripeWebhook.reason || 'Stripe payment/refund webhook configuration is not ready');
  }
  let sourceReadiness = { enabled: 0, credentialed: 0, valid: false, market_lanes: {} };
  try {
    const config = JSON.parse(await readFile(resolve(process.env.MONEY_OS_SOURCES_PATH || join(REPO_ROOT, 'money_os/config/opportunity_sources.runtime.json')), 'utf8'));
    const enabled = Array.isArray(config.sources) ? config.sources.filter(source => source.enabled === true) : [];
    sourceReadiness.enabled = enabled.length;
    sourceReadiness.market_lanes = {
      grants: enabled.some(source => source.type === 'grants_gov'),
      employment: enabled.some(source => source.type === 'usajobs'),
      public_contracts: enabled.some(source => source.type === 'sam_gov'),
      creator_opportunities: enabled.some(source => source.type === 'youtube_channel'),
      custom_leads: enabled.some(source => ['rss', 'json'].includes(source.type))
    };
    sourceReadiness.credentialed = enabled.filter(source => {
      if (source.type === 'sam_gov') return Boolean(process.env[source.api_key_env || 'SAM_GOV_API_KEY']);
      if (source.type === 'usajobs') return Boolean(process.env[source.api_key_env || 'USAJOBS_API_KEY'] && process.env[source.email_env || 'USAJOBS_USER_AGENT']);
      if (source.type === 'youtube_channel') return Boolean(process.env[source.api_key_env || 'YOUTUBE_DATA_API_KEY']);
      return ['rss', 'json', 'grants_gov'].includes(source.type);
    }).length;
    sourceReadiness.valid = enabled.length > 0 && sourceReadiness.credentialed === enabled.length;
  } catch { sourceReadiness.valid = false; }
  if (process.env.NODE_ENV === 'production' && !sourceReadiness.valid) blockers.push('No fully credentialed approved live opportunity source is enabled');
  if (process.env.NODE_ENV === 'production' && !sourceReadiness.market_lanes.employment && !sourceReadiness.market_lanes.custom_leads) blockers.push('No live employer-job or approved paid-work lead source is configured');
  if (process.env.NODE_ENV === 'production' && !sourceReadiness.market_lanes.public_contracts && !sourceReadiness.market_lanes.custom_leads) blockers.push('No live public-contract or approved commercial client-lead source is configured');
  let resourceReadiness = { verified: 0, commercial_eligible: 0 };
  try {
    const resourceStore = JSON.parse(await readFile(join(DATA_DIR, 'free_resources.json'), 'utf8'));
    resourceReadiness.verified = Array.isArray(resourceStore.resources) ? resourceStore.resources.length : 0;
    resourceReadiness.commercial_eligible = Array.isArray(resourceStore.resources) ? resourceStore.resources.filter(item => item.visible === true && item.is_truly_free === true && item.commercial_use_allowed === true).length : 0;
  } catch { resourceReadiness.verified = 0; }
  if (process.env.NODE_ENV === 'production' && resourceReadiness.verified === 0) blockers.push('No current free-resource records have passed official URL and independent terms review');
  if (process.env.NODE_ENV === 'production' && resourceReadiness.commercial_eligible === 0) blockers.push('No reviewed free-resource option is permitted for commercial fulfillment');
  let bridgeReadiness = { available: false, role_count: 0 };
  try {
    const roles = await runOpportunityBridge({ operation: 'list_roles' });
    bridgeReadiness = { available: true, role_count: Array.isArray(roles.roles) ? roles.roles.length : 0 };
  } catch { blockers.push('Python opportunity evaluation bridge is unavailable'); }
  if (process.env.NODE_ENV === 'production' && bridgeReadiness.role_count < 90) blockers.push('Paid-role ontology is incomplete or unavailable');
  const proofReadiness = { independent_smoke_test_verifier: false, buyer_commitment_verifier: false, public_bridge_can_promote_demand: false };
  if (process.env.NODE_ENV === 'production') blockers.push('Independent smoke-test, buyer-commitment, and demand-proof adapters are not implemented; public evaluations remain signal-only');
  const buddyIntegration = { session_auth_proxy: process.env.MONEY_OS_BUDDY_PROXY_CONFIGURED === 'true', browser_token_exposure_allowed: false };
  if (process.env.NODE_ENV === 'production' && !buddyIntegration.session_auth_proxy) blockers.push('Buddy session-auth proxy and user-facing Money OS integration are not configured; never expose the service bearer token to a browser');
  const travelReadiness = {
    flight_search_adapter: duffelConfigurationReady(),
    hotel_transfer_adapters: false,
    all_in_pricing: false,
    hosted_booking_compliance: false,
    quote_inputs: 'Duffel flight fares plus caller-supplied hotel/ground estimates'
  };
  if (process.env.NODE_ENV === 'production' && !travelReadiness.flight_search_adapter) blockers.push('Duffel flight-search token is not configured');
  if (process.env.NODE_ENV === 'production') blockers.push('Live hotel, transfer, insurance, loyalty, and complete all-in repricing adapters are not implemented');
  if (process.env.NODE_ENV === 'production') blockers.push('Hosted travel booking licensing, host-agency, seller-of-travel, and jurisdiction checks are not integrated');
  res.status(blockers.length ? 503 : 200).json({ ready: blockers.length === 0, blockers, payment_ledger: paymentLedger, stripe_webhook: stripeWebhook, source_readiness: sourceReadiness, resource_readiness: resourceReadiness, bridge_readiness: bridgeReadiness, proof_readiness: proofReadiness, buddy_integration: buddyIntegration, travel_readiness: travelReadiness, ...state });
});

app.get('/api/opportunities', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    const data = await listOpportunities({ limit: Math.min(200, Number(req.query.limit) || 100) });
    const verifiedTags = (process.env.MONEY_OS_VERIFIED_ELIGIBILITY_TAGS || '').split(',').map(x => x.trim()).filter(Boolean);
    const maxAgeHours = Math.max(1, Math.min(168, Number(process.env.MONEY_OS_OPPORTUNITY_MAX_AGE_HOURS || 24)));
    const now = Date.now();
    const todayEastern = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(now));
    const expired = item => {
      if (item.status === 'closed') return true;
      if (!item.deadline || item.deadline === 'rolling') return false;
      if (/^\d{4}-\d{2}-\d{2}$/.test(item.deadline)) return item.deadline < todayEastern;
      const deadlineMs = Date.parse(item.deadline);
      return !Number.isFinite(deadlineMs) || deadlineMs < now;
    };
    const fresh = item => {
      const checked = Date.parse(item.last_checked_at || item.discovered_at || '');
      return Number.isFinite(checked) && checked <= now + 5 * 60 * 1000 && now - checked <= maxAgeHours * 3600000;
    };
    const eligible = data.opportunities.filter(item => {
      if (!fresh(item) || expired(item)) return false;
      if (item.source_type !== 'grants_gov') return true;
      if (!['open', 'rolling'].includes(item.status) || item.eligibility_status !== 'source_listed') return false;
      return item.eligibility_tags?.includes('unrestricted') || item.eligibility_tags?.some(tag => verifiedTags.includes(tag));
    }).map(item => item.source_type === 'grants_gov' ? {
      ...item,
      eligibility_match: true,
      eligibility_match_status: 'applicant_type_match_detailed_review_required',
      eligibility_match_basis: 'Grants.gov applicant-type code matches the server-verified profile; review the full official notice for additional requirements before applying.'
    } : item);
    const matched = await runOpportunityBridge({ operation: 'match_roles_batch', items: eligible.map(item => ({ title: item.title || '', description: item.description || '' })) });
    const attributions = [...new Set(eligible.map(item => item.attribution).filter(Boolean))];
    res.json({
      ...data,
      count: eligible.length,
      hidden_ineligible_or_expired_count: data.opportunities.length - eligible.length,
      required_attributions: attributions,
      opportunities: eligible.map((item, index) => ({
        ...item,
        role_matches: matched.matches[index] || [],
        role_match_status: 'archetype_match_only_not_a_job_qualification'
      }))
    });
  } catch (error) { next(error); }
});

app.post('/api/run', apiRateLimit, requireApiAuth, async (_req, res, next) => {
  try {
    if (process.env.NODE_ENV === 'production' && !state.workerLeaseAcquired) return res.status(503).json({ error: 'This instance is not the active Money OS worker leader.' });
    const result = await executeScan();
    if (!result.accepted && result.status === 'already_running') return res.status(409).json(result);
    res.json(result);
  } catch (error) { next(error); }
});

app.get('/api/resources', apiRateLimit, requireApiAuth, async (_req, res, next) => {
  try {
    let resources = [];
    try {
      const stored = JSON.parse(await readFile(join(DATA_DIR, 'free_resources.json'), 'utf8'));
      resources = Array.isArray(stored.resources) ? stored.resources : [];
    } catch (error) { if (error.code !== 'ENOENT') throw error; }
    const tags = (process.env.MONEY_OS_VERIFIED_ELIGIBILITY_TAGS || '').split(',').map(x => x.trim()).filter(Boolean);
    const result = await runOpportunityBridge({ operation: 'evaluate_resources', resources, user_eligibility_tags: tags });
    res.json({ ...result, source_data_class: 'reviewed_registry_only', eligibility_context: 'server_configured_single_tenant', eligibility_configured: tags.length > 0, commercial_use_required: process.env.MONEY_OS_COMMERCIAL_USE_REQUIRED === 'true', last_refresh: state.lastWorkerRun });
  } catch (error) { next(error); }
});

app.get('/api/opportunities/evaluated', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try { res.json(await listEvaluations(req.query.limit)); } catch (error) { next(error); }
});

app.post('/api/roles/match', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    const { title = '', description = '' } = req.body || {};
    if (typeof title !== 'string' || typeof description !== 'string' || (!title.trim() && !description.trim())) return res.status(400).json({ error: 'A role title or description is required.' });
    const result = await runOpportunityBridge({ operation: 'match_roles', title, description });
    res.json({ ...result, match_type: 'role_archetype_similarity_not_a_live_vacancy_or_qualification' });
  } catch (error) { next(error); }
});

app.get('/api/roles', apiRateLimit, requireApiAuth, async (_req, res, next) => {
  try { res.json(await runOpportunityBridge({ operation: 'list_roles' })); } catch (error) { next(error); }
});

app.post('/api/opportunities/rank', apiRateLimit, requireApiAuth, (req, res) => {
  const opportunities = req.body?.opportunities;
  if (!Array.isArray(opportunities) || opportunities.length < 1 || opportunities.length > MAX_BATCH) {
    return res.status(400).json({ error: `1 to ${MAX_BATCH} opportunities are required.` });
  }
  return res.json({ estimates_only: true, ...rankOpportunities(opportunities) });
});

app.post('/api/opportunities/evaluate', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    if (process.env.NODE_ENV === 'production' && !state.workerLeaseAcquired) return res.status(503).json({ error: 'This instance is not the active Money OS writer.' });
    const { card } = req.body || {};
    if (!card || typeof card !== 'object' || Array.isArray(card)) {
      return res.status(400).json({ error: 'card object is required' });
    }
    const result = await runOpportunityBridge({ operation: 'evaluate_opportunity', card });
    await saveEvaluation(result.result);
    res.json(result);
  } catch (error) { next(error); }
});

app.get('/api/opportunities/:ideaId/revenue', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    const receipts = await listVerifiedSettledReceipts(String(req.params.ideaId || ''));
    const customerCount = new Set(receipts.map(item => item.customer_id)).size;
    const amount = receipts.reduce((sum, item) => sum + item.amount_usd, 0);
    res.json({
      opportunity_id: req.params.ideaId,
      status: customerCount > 0 ? 'verified_settled_payments' : 'no_verified_settled_payments',
      paying_customer_count: customerCount,
      net_settled_customer_payments_usd: Math.round(amount * 100) / 100,
      last_settled_at: receipts.reduce((latest, item) => !latest || item.settled_at > latest ? item.settled_at : latest, null),
      profit_calculated: false,
      refunds_included: true,
      source: 'DreamPayments signed live Stripe webhook ledger'
    });
  } catch (error) { next(error); }
});

app.post('/api/opportunities/:ideaId/sales-preview', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    const baseValue = process.env.DREAMPAYMENTS_BASE_URL;
    const ownerToken = process.env.OWNER_BILLING_TOKEN;
    if (!baseValue || !ownerToken) return res.status(503).json({ error: 'DreamPayments preview forwarding is not configured.' });
    const base = new URL(baseValue);
    if (base.protocol !== 'https:' || base.username || base.password) return res.status(503).json({ error: 'DreamPayments base URL must be a credential-free HTTPS origin.' });
    const ideaId = String(req.params.ideaId || '');
    const saved = await listEvaluations(500);
    const opportunity = saved.items.find(item => item.idea_id === ideaId);
    if (!opportunity) return res.status(404).json({ error: 'Evaluated opportunity not found.' });
    const body = req.body || {};
    const demandValidated = ['demand_evidenced', 'buyer_committed', 'revenue_verified'].includes(opportunity.status);
    const explicitlyPreviewOnly = opportunity.status === 'signal' && body.operator_confirmation === 'preview_only';
    if (!demandValidated && !explicitlyPreviewOnly) {
      return res.status(409).json({ error: 'This idea is still an unvalidated signal. To create a non-binding preview only, explicitly set operator_confirmation to preview_only.', current_status: opportunity.status });
    }
    const lineItems = body.lineItems;
    if (!Array.isArray(lineItems) || lineItems.length < 1 || lineItems.length > 100) return res.status(400).json({ error: '1 to 100 lineItems are required.' });
    let subtotal = 0;
    for (const item of lineItems) {
      if (!Number.isSafeInteger(item?.quantity) || item.quantity < 1 || !Number.isSafeInteger(item?.unitPriceMinor) || item.unitPriceMinor < 0 || typeof item?.sku !== 'string' || !item.sku.trim() || typeof item?.description !== 'string' || !item.description.trim()) {
        return res.status(400).json({ error: 'Each line item needs a SKU, description, positive integer quantity, and non-negative integer unitPriceMinor.' });
      }
      subtotal += item.quantity * item.unitPriceMinor;
      if (!Number.isSafeInteger(subtotal)) return res.status(400).json({ error: 'Line item total exceeds safe integer precision.' });
    }
    const tax = body.taxAmountMinor ?? 0;
    if (!Number.isSafeInteger(tax) || tax < 0 || subtotal + tax <= 0 || !/^[A-Z]{3}$/.test(String(body.currency || ''))) {
      return res.status(400).json({ error: 'A positive total, non-negative tax, and three-letter uppercase currency are required.' });
    }
    if (body.provider && body.provider !== 'stripe') return res.status(400).json({ error: 'Only the currently supported Stripe payment-link preview is available.' });
    if (!body.customer || typeof body.customer.email !== 'string' || !body.customer.email.includes('@')) {
      return res.status(400).json({ error: 'A customer email is required for the current Stripe payment-link workflow.' });
    }
    if (typeof body.merchantId !== 'string' || body.merchantId.trim().length < 2) return res.status(400).json({ error: 'A valid merchantId is required.' });
    const feeAmount = body.processorFeeAmountMinor ?? null;
    const feeBasis = body.processorFeeBasis ?? null;
    if ((feeAmount === null) !== (feeBasis === null) || (feeAmount !== null && (!Number.isSafeInteger(feeAmount) || feeAmount < 0 || typeof feeBasis !== 'string' || feeBasis.trim().length < 3))) {
      return res.status(400).json({ error: 'Processor fee amount and fee basis must be supplied together.' });
    }
    const previewPayload = {
      merchantId: body.merchantId.trim(),
      opportunityId: ideaId,
      actionType: 'generate_payment_link',
      customer: body.customer,
      lineItems,
      currency: body.currency,
      taxAmountMinor: tax,
      totalAmountMinor: subtotal + tax,
      processorFeeAmountMinor: feeAmount,
      processorFeeBasis: feeBasis,
      provider: body.provider || 'stripe'
    };
    const response = await fetch(new URL('/api/sales/packets/preview', base.origin), {
      method: 'POST',
      redirect: 'error',
      headers: { 'content-type': 'application/json', authorization: 'Bearer ' + ownerToken },
      body: JSON.stringify(previewPayload),
      signal: AbortSignal.timeout(10000)
    });
    const result = await response.json().catch(() => ({ error: 'DreamPayments returned a non-JSON response.' }));
    if (!response.ok) return res.status(response.status).json({ error: result.error || 'DreamPayments rejected the sales preview.' });
    return res.status(201).json({ ...result, opportunity_id: ideaId, demand_validation_status: demandValidated ? 'evidence_gated' : 'not_validated_operator_preview_only', executionStarted: false, payment_link_created: false, owner_approval_required: true });
  } catch (error) { next(error); }
});

app.post('/api/travel/flights/search', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    if (!duffelConfigurationReady()) return res.status(503).json({ error: 'Read-only Duffel flight search is not configured.' });
    const result = await searchDuffelFlights(req.body || {});
    if (!result.ok) return res.status(400).json(result);
    res.json(result);
  } catch (error) { next(error); }
});

app.get('/api/travel/flights/offers/:offerId/refresh', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    if (!duffelConfigurationReady()) return res.status(503).json({ error: 'Read-only Duffel flight search is not configured.' });
    const result = await refreshDuffelFlightOffer(req.params.offerId);
    res.json(result);
  } catch (error) { next(error); }
});

app.post('/api/travel/compare', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    const quotes = req.body?.quotes;
    if (!Array.isArray(quotes) || quotes.length < 2 || quotes.length > 20) return res.status(400).json({ error: 'Provide 2 to 20 quotes' });
    const result = await runOpportunityBridge({ operation: 'compare_travel_quotes', quotes });
    res.json({ ...result, quote_data_class: 'caller_supplied_estimates', live_supplier_verification: false });
  } catch (error) { next(error); }
});

app.post('/api/travel/proposals', apiRateLimit, requireApiAuth, async (req, res, next) => {
  try {
    const pkg = req.body?.package;
    if (!pkg || typeof pkg !== 'object' || Array.isArray(pkg)) return res.status(400).json({ error: 'package object is required' });
    const result = await runOpportunityBridge({ operation: 'build_travel_package', package: pkg });
    res.json({ ...result, booking_executed: false, payment_executed: false });
  } catch (error) { next(error); }
});

app.use((error, _req, res, _next) => {
  const status = error?.type === 'entity.too.large' ? 413 : error instanceof SyntaxError ? 400 : 500;
  console.error('Money OS request failed; details withheld from logs to protect credentials.');
  res.status(status).json({ error: status === 413 ? 'Request body too large' : status === 400 ? 'Invalid JSON request body' : 'Money OS request failed' });
});

const port = Number(process.env.PORT || 3100);
const server = app.listen(port, () => console.log('DreamCo Money OS listening on ' + port + ' (' + state.mode + ')'));

if (state.workerEnabled) {
  const intervalMs = Math.max(900000, Math.min(86400000, Number(process.env.MONEY_OS_WORKER_INTERVAL_MS || 86400000)));
  const runWorker = async () => {
    if (workerTask || shuttingDown) return;
    workerTask = (async () => {
      try {
        const result = await executeScan();
        if (result.accepted) console.log(JSON.stringify({ worker: 'money-os', ...result }));
      } catch (error) {
        state.lastWorkerError = error?.name || 'WorkerError';
        console.error('Money OS scheduled scan failed; inspect sanitized run status.');
      }
    })();
    try { await workerTask; } finally { workerTask = null; }
  };
  const scheduleNext = delay => {
    if (shuttingDown) return;
    workerTimer = setTimeout(async () => {
      await runWorker();
      const retryMs = Math.max(60000, Math.min(3600000, Number(process.env.MONEY_OS_WORKER_RETRY_MS || 900000)));
      await scheduleNext(state.lastWorkerError ? retryMs : intervalMs);
    }, delay);
    workerTimer.unref();
  };
  const startWorker = async () => {
    try {
      state.workerLeaseAcquired = await acquireMoneyOsWorkerLease();
      if (!state.workerLeaseAcquired) {
        state.lastWorkerError = 'Another instance owns the Money OS worker lease';
        return;
      }
      await runWorker();
      scheduleNext(state.lastWorkerError ? Math.max(60000, Math.min(3600000, Number(process.env.MONEY_OS_WORKER_RETRY_MS || 900000))) : intervalMs);
    } catch (error) {
      state.lastWorkerError = error?.name || 'WorkerError';
      console.error('Money OS worker lease acquisition failed; inspect readiness status.');
    }
  };
  void startWorker();
}

function shutdown(signal) {
  console.log('Money OS received ' + signal);
  shuttingDown = true;
  if (workerTimer) clearTimeout(workerTimer);
  server.close(async () => {
    if (workerTask) await workerTask.catch(() => {});
    await closePaymentLedgerPool().catch(() => {});
    process.exit(0);
  });
  setTimeout(() => process.exit(1), 10000).unref();
}
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
