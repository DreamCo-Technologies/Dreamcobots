import test from 'node:test';
import assert from 'node:assert/strict';
import {
  checkPaymentLedgerReadiness, checkStripeWebhookReadiness,
  listVerifiedSettledReceipts, closePaymentLedgerPool
} from '../src/payment-reconciliation.js';

test('payment ledger readiness fails closed without a database', async () => {
  const prior = process.env.DATABASE_URL;
  delete process.env.DATABASE_URL;
  try {
    const result = await checkPaymentLedgerReadiness();
    assert.equal(result.ready, false);
    assert.equal(result.configured, false);
    assert.deepEqual(await listVerifiedSettledReceipts('idea-1'), []);
  } finally {
    if (prior === undefined) delete process.env.DATABASE_URL;
    else process.env.DATABASE_URL = prior;
    await closePaymentLedgerPool();
  }
});

test('Stripe webhook audit fails closed without a restricted live key and exact URL', async () => {
  const priorKey = process.env.STRIPE_READONLY_KEY;
  const priorUrl = process.env.DREAMPAYMENTS_STRIPE_WEBHOOK_URL;
  delete process.env.STRIPE_READONLY_KEY;
  delete process.env.DREAMPAYMENTS_STRIPE_WEBHOOK_URL;
  try {
    const result = await checkStripeWebhookReadiness();
    assert.equal(result.ready, false);
    assert.equal(result.configured, false);
  } finally {
    if (priorKey === undefined) delete process.env.STRIPE_READONLY_KEY;
    else process.env.STRIPE_READONLY_KEY = priorKey;
    if (priorUrl === undefined) delete process.env.DREAMPAYMENTS_STRIPE_WEBHOOK_URL;
    else process.env.DREAMPAYMENTS_STRIPE_WEBHOOK_URL = priorUrl;
  }
});
