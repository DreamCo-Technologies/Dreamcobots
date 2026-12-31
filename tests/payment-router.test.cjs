const assert = require('assert');
const { rankOptions, selectRoute } = require('../money/payment_router.cjs');

const options = rankOptions([
  { providerId: 'a', approvalRate: .97, p95LatencyMs: 250, effectiveCostRate: .030, healthScore: .99 },
  { providerId: 'b', approvalRate: .98, p95LatencyMs: 180, effectiveCostRate: .020, healthScore: .995 },
]);
assert.strictEqual(options[0].providerId, 'b');
const route = selectRoute(options);
assert.strictEqual(route.selected.providerId, 'b');
assert.strictEqual(route.executionRequired, true);
console.log('payment router tests passed');

// Unknown latency never earns the best speed score.
const [first] = rankOptions([
  { providerId: 'unknown', approvalRate: .97, effectiveCostRate: .02, healthScore: .99 },
  { providerId: 'measured', approvalRate: .97, p95LatencyMs: 400, effectiveCostRate: .02, healthScore: .99 },
]);
assert.strictEqual(first.providerId, 'measured');

// Speed alone cannot beat a clearly better approval rate.
const [best] = rankOptions([
  { providerId: 'fast', approvalRate: .70, p95LatencyMs: 5, effectiveCostRate: .02, healthScore: .99 },
  { providerId: 'approves', approvalRate: .98, p95LatencyMs: 250, effectiveCostRate: .02, healthScore: .99 },
]);
assert.strictEqual(best.providerId, 'approves');
