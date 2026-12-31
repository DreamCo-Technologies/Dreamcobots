const assert = require('assert');
const { rankProviders } = require('../money/provider_comparison.cjs');
const ranked = rankProviders([
  { providerId:'bank-a', effectiveRate:.020, monthlyFee:20, disclosedDreamcoRevenue:5, riskAdjustment:50 },
  { providerId:'bank-b', effectiveRate:.018, monthlyFee:10, disclosedDreamcoRevenue:100, riskAdjustment:10 },
], { monthlyVolume:100000, baselineAnnualCost:30000 });
assert.strictEqual(ranked[0].providerId, 'bank-b');
assert(ranked[0].savingsVsBaseline > 0);
assert(ranked[0].disclosed);
console.log('provider comparison tests passed');

// The one-off switching cost counts once, inside annualCost.
const [switched] = rankProviders([
  { providerId: 'c', effectiveRate: 0, switchingCost: 100, disclosedDreamcoRevenue: 0 },
], { monthlyVolume: 0, baselineAnnualCost: 1000 });
assert.strictEqual(switched.annualCost, 100);
assert.strictEqual(switched.recommendationScore, 900);

// Missing or invalid pricing is unknown, not free, so it is never ranked.
for (const effectiveRate of [undefined, null, '', 'call us', -0.01, NaN]) {
  assert.deepStrictEqual(
    rankProviders([{ providerId: 'x', effectiveRate, disclosedDreamcoRevenue: 0 }], { monthlyVolume: 1000 }),
    [],
  );
}
