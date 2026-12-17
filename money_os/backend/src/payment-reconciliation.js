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
    const result = await db.query(
      "SELECT to_regclass('public.sales_action_packets') AS packets, to_regclass('public.sales_action_events') AS events"
    );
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
    `SELECT
       e.provider_event_id,
       COALESCE(p.packet->'customer'->>'customerId', p.packet->'customer'->>'email') AS customer_id,
       (e.amount_minor::numeric / 100)::numeric(18,2)::text AS amount_usd,
       e.created_at AS settled_at,
       e.currency,
       e.livemode
     FROM sales_action_events e
     JOIN sales_action_packets p ON p.id = e.packet_id
     WHERE e.provider = 'stripe'
       AND e.event_status = 'verified_payment'
       AND e.livemode = TRUE
       AND p.payment_status = 'settled'
       AND p.currency = 'USD'
       AND e.currency = 'USD'
       AND e.amount_minor = p.total_amount_minor
       AND e.evidence->>'opportunityId' = $1
       AND COALESCE(p.packet->'customer'->>'customerId', p.packet->'customer'->>'email') IS NOT NULL
     ORDER BY e.created_at ASC`,
    [opportunityId]
  );
  return result.rows.map(row => ({
    provider_event_id: row.provider_event_id,
    customer_id: row.customer_id,
    amount_usd: Number(row.amount_usd),
    settled_at: new Date(row.settled_at).toISOString(),
    status: 'settled',
    verified: true,
    verification_source: 'DreamPayments signed Stripe webhook + reconciled sales ledger'
  })).filter(row => Number.isFinite(row.amount_usd) && row.amount_usd > 0);
}

export async function closePaymentLedgerPool() {
  if (pool) {
    const current = pool;
    pool = undefined;
    await current.end();
  }
}
