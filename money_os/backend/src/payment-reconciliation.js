import pg from 'pg';

const { Pool } = pg;
let pool;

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
    const result = await db.query("SELECT to_regclass('public.sales_action_packets') AS packets, to_regclass('public.sales_action_events') AS events");
    const row = result.rows[0] || {};
    const ready = Boolean(row.packets && row.events);
    return { configured: true, ready, reason: ready ? null : 'DreamPayments sales ledger migrations are not applied' };
  } catch {
    return { configured: true, ready: false, reason: 'DreamPayments ledger database is unreachable' };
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
         COALESCE(MAX(e.amount_minor) FILTER (WHERE e.event_status = 'verified_payment'), 0) AS gross_minor,
         COALESCE(MAX(e.amount_minor) FILTER (WHERE e.event_status = 'refund_verified'), 0) AS refunded_minor,
         MAX(e.created_at) FILTER (WHERE e.event_status = 'verified_payment') AS settled_at,
         STRING_AGG(e.provider_event_id, ',' ORDER BY e.created_at)
           FILTER (WHERE e.event_status = 'verified_payment') AS payment_event_ids
       FROM sales_action_events e
       JOIN sales_action_packets p ON p.id = e.packet_id
       WHERE e.provider = 'stripe'
         AND e.livemode = TRUE
         AND e.currency = 'USD'
         AND p.currency = 'USD'
         AND p.packet->>'opportunityId' = $1
         AND e.event_status IN ('verified_payment', 'refund_verified')
         AND p.payment_status IN ('settled', 'partially_refunded', 'refunded')
       GROUP BY p.id, p.packet
     ), per_customer AS (
       SELECT customer_id,
         SUM(gross_minor - refunded_minor) AS net_minor,
         MAX(settled_at) AS settled_at,
         STRING_AGG(payment_event_ids, ',' ORDER BY settled_at) AS payment_event_ids
       FROM per_packet
       WHERE gross_minor > 0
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

export async function closePaymentLedgerPool() {
  if (pool) {
    const current = pool;
    pool = undefined;
    await current.end();
  }
}
