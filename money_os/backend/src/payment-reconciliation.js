import pg from 'pg';
import Stripe from 'stripe';

const { Pool } = pg;
const WORKER_LOCK_ID = '7402112293329114';
let pool;
let workerLeaseClient;
let workerLeasePromise;
let stripeReadinessCache = { checked_at: 0, value: null };

function databasePool() {
  if (!process.env.DATABASE_URL) return null;
  if (!pool) pool = new Pool({
    connectionString: process.env.DATABASE_URL,
    max: 3,
    connectionTimeoutMillis: 5000,
    idleTimeoutMillis: 10000,
    application_name: 'dreamco-money-os-reconciliation'
  });
  return pool;
}

export async function checkPaymentLedgerReadiness() {
  const db = databasePool();
  if (!db) return { configured: false, ready: false, reason: 'DATABASE_URL is not configured' };
  try {
    const result = await db.query("SELECT to_regclass('public.sales_action_packets') AS packets, to_regclass('public.sales_action_events') AS events, to_regclass('public.sales_action_reconciliation_exceptions') AS exceptions");
    const row = result.rows[0] || {};
    const tablesReady = Boolean(row.packets && row.events && row.exceptions);
    if (!tablesReady) return { configured: true, ready: false, reason: 'DreamPayments sales and reconciliation-exception migrations are not applied' };
    const pending = await db.query('SELECT COUNT(*)::int AS count FROM sales_action_reconciliation_exceptions WHERE livemode = TRUE AND resolved_at IS NULL');
    const unresolved = Number(pending.rows[0]?.count || 0);
    return { configured: true, ready: unresolved === 0, unresolved_live_exceptions: unresolved, reason: unresolved === 0 ? null : 'Unresolved live payment/refund reconciliation exceptions exist' };
  } catch {
    return { configured: true, ready: false, reason: 'DreamPayments ledger database is unreachable' };
  }
}


export async function checkStripeWebhookReadiness() {
  if (stripeReadinessCache.value && Date.now() - stripeReadinessCache.checked_at < 300000) return stripeReadinessCache.value;
  const secret = process.env.STRIPE_READONLY_KEY;
  const endpointUrl = process.env.DREAMPAYMENTS_STRIPE_WEBHOOK_URL;
  if (!secret || !secret.startsWith('rk_live_')) {
    const value = { configured: false, ready: false, reason: 'A Stripe restricted read-only live key (rk_live_) is required to verify webhook subscriptions' };
    stripeReadinessCache = { checked_at: Date.now(), value };
    return value;
  }
  if (!endpointUrl || !endpointUrl.startsWith('https://')) {
    const value = { configured: false, ready: false, reason: 'DREAMPAYMENTS_STRIPE_WEBHOOK_URL must be the exact HTTPS webhook endpoint URL' };
    stripeReadinessCache = { checked_at: Date.now(), value };
    return value;
  }
  try {
    const stripe = new Stripe(secret);
    const endpoints = await stripe.webhookEndpoints.list({ limit: 100 });
    const endpoint = endpoints.data.find(item => item.url === endpointUrl && item.status === 'enabled');
    const events = new Set(endpoint?.enabled_events || []);
    const wildcard = events.has('*');
    const required = ['payment_intent.succeeded', 'charge.refunded'];
    const missing = wildcard ? [] : required.filter(event => !events.has(event));
    const value = {
      configured: true,
      ready: Boolean(endpoint) && missing.length === 0,
      endpoint_verified: Boolean(endpoint),
      required_events: required,
      missing_events: missing,
      reason: !endpoint ? 'The configured live Stripe webhook endpoint is not enabled' : missing.length ? 'Required payment/refund events are not subscribed' : null
    };
    stripeReadinessCache = { checked_at: Date.now(), value };
    return value;
  } catch {
    const value = { configured: true, ready: false, reason: 'Unable to verify live Stripe webhook configuration using the read-only key' };
    stripeReadinessCache = { checked_at: Date.now(), value };
    return value;
  }
}

export async function listVerifiedSettledReceipts(opportunityId) {
  if (typeof opportunityId !== 'string' || !opportunityId.trim()) return [];
  const db = databasePool();
  if (!db) return [];
  const result = await db.query(
    `WITH per_packet AS (
       SELECT
         p.id AS packet_id,
         COALESCE(p.packet->'customer'->>'customerId', p.packet->'customer'->>'email') AS customer_id,
         COALESCE(MAX(e.amount_minor) FILTER (WHERE e.event_status = 'verified_payment' AND e.event_type = 'payment_intent.succeeded' AND e.amount_minor = p.total_amount_minor), 0) AS gross_minor,
         COALESCE(MAX(e.amount_minor) FILTER (WHERE e.event_status = 'refund_verified'), 0) AS refunded_minor,
         MAX(e.created_at) FILTER (WHERE e.event_status = 'verified_payment' AND e.event_type = 'payment_intent.succeeded') AS settled_at,
         STRING_AGG(e.provider_event_id, ',' ORDER BY e.created_at)
           FILTER (WHERE e.event_status = 'verified_payment' AND e.event_type = 'payment_intent.succeeded') AS payment_event_ids,
         COUNT(*) FILTER (WHERE e.event_status = 'reconciliation_exception') AS exception_count
       FROM sales_action_events e
       JOIN sales_action_packets p ON p.id = e.packet_id
       WHERE e.provider = 'stripe'
         AND e.livemode = TRUE
         AND e.currency = 'USD'
         AND p.currency = 'USD'
         AND p.packet->>'opportunityId' = $1
         AND e.event_status IN ('verified_payment', 'refund_verified', 'reconciliation_exception')
         AND p.payment_status IN ('settled', 'partially_refunded', 'refunded')
       GROUP BY p.id, p.packet
     ), per_customer AS (
       SELECT customer_id,
         SUM(gross_minor - refunded_minor) AS net_minor,
         MAX(settled_at) AS settled_at,
         STRING_AGG(payment_event_ids, ',' ORDER BY settled_at) AS payment_event_ids
       FROM per_packet
       WHERE gross_minor > 0 AND exception_count = 0
       GROUP BY customer_id
     )
     SELECT payment_event_ids AS provider_event_id, customer_id,
       (net_minor::numeric / 100)::numeric(18,2)::text AS amount_usd, settled_at
     FROM per_customer
     WHERE net_minor > 0 AND customer_id IS NOT NULL
     ORDER BY settled_at ASC`,
    [opportunityId]
  );
  return result.rows.map(row => ({
    provider_event_id: row.provider_event_id,
    customer_id: row.customer_id,
    amount_usd: Number(row.amount_usd),
    settled_at: new Date(row.settled_at).toISOString(),
    status: 'settled',
    verified: true,
    verification_source: 'DreamPayments signed Stripe payment/refund webhooks + reconciled net ledger'
  })).filter(row => Number.isFinite(row.amount_usd) && row.amount_usd > 0);
}

export async function acquireMoneyOsWorkerLease() {
  if (workerLeaseClient) return true;
  if (workerLeasePromise) return workerLeasePromise;
  workerLeasePromise = (async () => {
    const db = databasePool();
    if (!db) return false;
    const client = await db.connect();
    try {
      const result = await client.query('SELECT pg_try_advisory_lock($1::bigint) AS acquired', [WORKER_LOCK_ID]);
      if (result.rows[0]?.acquired === true) {
        workerLeaseClient = client;
        return true;
      }
      client.release();
      return false;
    } catch (error) {
      client.release();
      throw error;
    }
  })();
  try { return await workerLeasePromise; }
  finally { workerLeasePromise = undefined; }
}

export async function verifyMoneyOsWorkerLease() {
  if (!workerLeaseClient) return false;
  try {
    await workerLeaseClient.query('SELECT 1');
    return true;
  } catch {
    const client = workerLeaseClient;
    workerLeaseClient = undefined;
    client?.release();
    return false;
  }
}

export async function releaseMoneyOsWorkerLease() {
  if (!workerLeaseClient) return;
  const client = workerLeaseClient;
  workerLeaseClient = undefined;
  try { await client.query('SELECT pg_advisory_unlock($1::bigint)', [WORKER_LOCK_ID]); }
  finally { client.release(); }
}

export async function closePaymentLedgerPool() {
  await releaseMoneyOsWorkerLease();
  if (pool) {
    const current = pool;
    pool = undefined;
    await current.end();
  }
}
