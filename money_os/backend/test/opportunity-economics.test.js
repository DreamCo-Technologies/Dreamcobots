import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  CATEGORY_ROUTES, calculateEconomics, rankOpportunities, routeOpportunity, scoreOpportunity, validateOpportunity
} from '../src/opportunity-economics.js';

const deal = (overrides = {}) => ({ id: 'd1', source: 'manual', title: 'Deal', category: 'deal', price: 20, coupon: 5, cashback: 2, resale: 30, confidence: 0.5, effort: 2, freshness: 1, ...overrides });

test('economics subtract discounts, fees and shipping', () => {
  assert.deepEqual(calculateEconomics({ price: 20, coupon: 5, cashback: 2, fees: 3, shipping: 4, resale: 30 }), { acquisitionCost: 13, totalCost: 20, netProfit: 10, roi: 0.5 });
});

test('discounts above the price never create negative cost, and free items have no ROI', () => {
  assert.deepEqual(calculateEconomics({ price: 5, coupon: 9, resale: 10 }), { acquisitionCost: 0, totalCost: 0, netProfit: 10, roi: null });
});

test('cents do not pick up floating-point error', () => {
  assert.equal(calculateEconomics({ price: 0.1, fees: 0.2, resale: 1 }).netProfit, 0.7);
});

test('score rewards profit, confidence and freshness and penalises effort', () => {
  const base = scoreOpportunity(deal());
  assert.ok(scoreOpportunity(deal({ resale: 60 })) > base);
  assert.ok(scoreOpportunity(deal({ confidence: 1 })) > base);
  assert.ok(scoreOpportunity(deal({ freshness: 0 })) < base);
  assert.ok(scoreOpportunity(deal({ effort: 9 })) < base);
});

test('validation rejects missing, unsafe and losing opportunities', () => {
  assert.deepEqual(validateOpportunity(deal()), []);
  assert.deepEqual(validateOpportunity(null), ['opportunity must be an object']);
  assert.deepEqual(validateOpportunity(deal({ source: '' })), ['source is required']);
  assert.deepEqual(validateOpportunity(deal({ url: 'https://example.com/item' })), []);
  for (const url of ['javascript:alert(1)', 'example.com', 'https://user:pass@example.com']) {
    assert.equal(validateOpportunity(deal({ url })).length, 1, url);
  }
  for (const price of ['20', -1, Infinity, NaN, null]) {
    assert.ok(validateOpportunity(deal({ price })).includes('price must be a non-negative number'), String(price));
  }
  assert.deepEqual(validateOpportunity(deal({ resale: 1 })), ['negative net profit']);
  assert.deepEqual(validateOpportunity(deal({ netProfit: 500 })), ['send price details or netProfit, not both']);
  assert.deepEqual(validateOpportunity({ id: 'x', source: 's', title: 't', category: 'job' }), ['price details or netProfit are required']);
});

test('legal opportunities need verified eligibility', () => {
  const claim = { id: 'l1', source: 'court notice', title: 'Settlement', category: 'legal', netProfit: 25 };
  assert.deepEqual(validateOpportunity(claim), ['legal opportunities require eligibilityVerified']);
  assert.deepEqual(validateOpportunity({ ...claim, eligibilityVerified: true }), []);
});

test('every route names a bot in the registry', () => {
  const registry = JSON.parse(readFileSync(new URL('../../config/bot_registry.json', import.meta.url), 'utf8'));
  const known = new Set([...registry.bots.map(bot => bot.path.split('/').pop()), ...registry.new_money_os_bots.map(bot => bot.name)]);
  for (const category of [...Object.keys(CATEGORY_ROUTES), 'something-else', 'constructor']) {
    assert.ok(known.has(routeOpportunity({ category })), category);
  }
  assert.equal(routeOpportunity({ category: 'constructor' }), 'global_bot_network');
});

test('ranking orders by score, keeps rejects separate and drops duplicates', () => {
  const { ranked, rejected } = rankOpportunities([deal(), deal({ id: 'd2', resale: 90 }), deal(), deal({ id: 'd3', title: '' })]);
  assert.deepEqual(ranked.map(item => item.id), ['d2', 'd1']);
  assert.equal(ranked[0].route, 'deal_hunter');
  assert.deepEqual(rejected, [{ index: 2, id: 'd1', errors: ['duplicate id'] }, { index: 3, id: 'd3', errors: ['title is required'] }]);
});
