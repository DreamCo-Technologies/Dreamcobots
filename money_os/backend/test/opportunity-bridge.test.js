import test from 'node:test';
import assert from 'node:assert/strict';
import { runOpportunityBridge } from '../src/opportunity-bridge.js';

test('Node service reaches Python role catalogue from backend working directory', async () => {
  const result = await runOpportunityBridge({ operation: 'list_roles' });
  assert.equal(result.ok, true);
  assert.ok(result.roles.length >= 60);
});

test('Node service exposes a travel proposal without booking authorization', async () => {
  const result = await runOpportunityBridge({
    operation: 'build_travel_package',
    package: {
      package_id: 'demo', target_persona: 'Family', season_window: 'Spring',
      base_cost_estimate_usd: 500,
      markup_or_fee_model: { type: 'fixed_fee', amount_usd: 100, payment_fee_pct: 3, payment_fee_fixed_usd: 0.3 },
      supplier_links: ['https://supplier.example/offer'],
      cancellation_policy: 'Supplier terms apply.',
      disclosures: ['No booking is included.'],
      booking_type: 'hosted_booking'
    }
  });
  assert.equal(result.ok, true);
  assert.equal(result.result.bookable, false);
  assert.equal(result.result.booking_gate.authorized, false);
});

test('Node bridge rejects unsupported operations', async () => {
  await assert.rejects(() => runOpportunityBridge({ operation: 'send_email' }), /unsupported operation/i);
});
