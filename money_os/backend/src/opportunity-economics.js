// Deal economics, ranking and bot routing for opportunities supplied by the caller.
// Pure functions: no network, storage or spending. Every figure is an estimate.

export const MAX_BATCH = 100;

const AMOUNT_FIELDS = ['price', 'coupon', 'cashback', 'fees', 'shipping', 'resale'];
const MAX_AMOUNT = 1_000_000_000;
const ROI_CAP = 10;
const FALLBACK_BOT = 'global_bot_network';

// Values are bot names from money_os/config/bot_registry.json.
export const CATEGORY_ROUTES = Object.freeze({
  deal: 'deal_hunter',
  penny: 'penny_deal',
  coupon: 'coupon_stack',
  receipt: 'receipt_match',
  resale: 'flip_finder',
  legal: 'settlement_finder',
  'unclaimed-money': 'money_finder_bot',
  grant: 'government-contract-grant-bot',
  'government-contract': 'government-contract-grant-bot',
  fiverr: 'fiverr_bot',
  job: 'selenium-job-application-bot',
  lead: 'multi_source_lead_scraper',
  'real-estate': 'real_estate_bot'
});

const roundCents = value => Math.round((value + Number.EPSILON) * 100) / 100;
const isNumber = value => typeof value === 'number' && Number.isFinite(value);
const hasText = value => typeof value === 'string' && value.trim().length > 0;

function isWebUrl(value) {
  if (typeof value !== 'string') return false;
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password;
  } catch {
    return false;
  }
}

export function calculateEconomics({ price = 0, coupon = 0, cashback = 0, fees = 0, shipping = 0, resale = 0 } = {}) {
  const acquisitionCost = Math.max(0, price - coupon - cashback);
  const totalCost = acquisitionCost + fees + shipping;
  const netProfit = resale - totalCost;
  return {
    acquisitionCost: roundCents(acquisitionCost),
    totalCost: roundCents(totalCost),
    netProfit: roundCents(netProfit),
    // ROI is measured on everything spent. It is undefined, not infinite, when nothing is spent.
    roi: totalCost > 0 ? Number((netProfit / totalCost).toFixed(4)) : null
  };
}

// Receipt, legal and work items state an expected profit instead of a buy and sell price.
function resolveEconomics(item) {
  if (AMOUNT_FIELDS.some(field => item[field] !== undefined)) return calculateEconomics(item);
  return { acquisitionCost: 0, totalCost: 0, netProfit: roundCents(item.netProfit), roi: null };
}

export function validateOpportunity(item) {
  if (!item || typeof item !== 'object' || Array.isArray(item)) return ['opportunity must be an object'];
  const errors = [];
  for (const field of ['id', 'source', 'title', 'category']) {
    if (!hasText(item[field])) errors.push(`${field} is required`);
  }
  if (item.url !== undefined && !isWebUrl(item.url)) errors.push('url must be an http(s) URL without credentials');
  const amounts = AMOUNT_FIELDS.filter(field => item[field] !== undefined);
  for (const field of amounts) {
    if (!isNumber(item[field]) || item[field] < 0 || item[field] > MAX_AMOUNT) errors.push(`${field} must be a non-negative number`);
  }
  if (item.netProfit !== undefined && (!isNumber(item.netProfit) || Math.abs(item.netProfit) > MAX_AMOUNT)) errors.push('netProfit must be a number');
  if (amounts.length === 0 && item.netProfit === undefined) errors.push('price details or netProfit are required');
  if (amounts.length > 0 && item.netProfit !== undefined) errors.push('send price details or netProfit, not both');
  for (const [field, max] of [['confidence', 1], ['freshness', 1], ['effort', 10]]) {
    if (item[field] !== undefined && (!isNumber(item[field]) || item[field] < 0 || item[field] > max)) errors.push(`${field} must be between 0 and ${max}`);
  }
  if (item.category === 'legal' && item.eligibilityVerified !== true) errors.push('legal opportunities require eligibilityVerified');
  if (errors.length === 0 && resolveEconomics(item).netProfit < 0) errors.push('negative net profit');
  return errors;
}

export function scoreOpportunity(item) {
  const { netProfit, roi } = resolveEconomics(item);
  const { confidence = 0, effort = 5, freshness = 0.5 } = item;
  const cappedRoi = roi === null ? (netProfit > 0 ? ROI_CAP : 0) : Math.min(Math.max(roi, 0), ROI_CAP);
  const score = Math.max(0, netProfit) * 0.45 + cappedRoi * 2 + confidence * 4 + freshness - effort * 1.5;
  return Number(score.toFixed(2));
}

export function routeOpportunity(item) {
  return Object.hasOwn(CATEGORY_ROUTES, item.category) ? CATEGORY_ROUTES[item.category] : FALLBACK_BOT;
}

export function rankOpportunities(items) {
  const ranked = [];
  const rejected = [];
  const seen = new Set();
  items.forEach((item, index) => {
    const errors = validateOpportunity(item);
    if (errors.length === 0 && seen.has(item.id)) errors.push('duplicate id');
    if (errors.length > 0) {
      rejected.push({ index, id: hasText(item?.id) ? item.id : null, errors });
      return;
    }
    seen.add(item.id);
    ranked.push({
      id: item.id,
      title: item.title,
      category: item.category,
      source: item.source,
      ...(item.url ? { url: item.url } : {}),
      economics: resolveEconomics(item),
      score: scoreOpportunity(item),
      route: routeOpportunity(item)
    });
  });
  ranked.sort((a, b) => b.score - a.score || (a.id < b.id ? -1 : 1));
  return { ranked, rejected };
}
