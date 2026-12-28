import assert from "node:assert/strict";
import test from "node:test";

import {
  calculateEstimatedCostUsd,
  estimateTokensFromText,
  planTokenBudget,
  rankCostEfficientModels,
} from "../server/buddy-cost-optimizer";

const candidate = (overrides = {}) => ({
  id: "local-small",
  provider: "local",
  inputUsdPerMillionTokens: 0,
  outputUsdPerMillionTokens: 0,
  qualityScore: 0.94,
  qualityVerified: true,
  adapterReady: true,
  contextWindowTokens: 16_384,
  paid: false,
  paidApprovedForRequest: false,
  privacyCompatible: true,
  reliabilityScore: 0.995,
  measuredLatencyMs: 80,
  ...overrides,
});

test("cost calculation uses input and output token rates independently", () => {
  assert.equal(calculateEstimatedCostUsd(1_000_000, 500_000, 1, 2), 2);
});

test("generic token estimate is explicitly approximate", () => {
  assert.equal(estimateTokensFromText("12345678"), 2);
});

test("cheapest eligible model wins only after every quality and governance gate", () => {
  const result = rankCostEfficientModels([
    candidate({ id: "cheap-but-bad", inputUsdPerMillionTokens: 0, qualityScore: 0.6 }),
    candidate({ id: "unknown-quality", qualityVerified: false, qualityScore: null }),
    candidate({ id: "paid-unapproved", paid: true, inputUsdPerMillionTokens: 0.1 }),
    candidate({ id: "verified-cloud", provider: "cloud", paid: true, paidApprovedForRequest: true,
      inputUsdPerMillionTokens: 0.2, outputUsdPerMillionTokens: 0.8, measuredLatencyMs: 150 }),
    candidate({ id: "local-qualified", inputUsdPerMillionTokens: 0.01, outputUsdPerMillionTokens: 0.01 }),
  ], { inputTokens: 2_000, outputTokens: 500, minimumQuality: 0.9 });
  assert.equal(result.selectedModelId, "local-qualified");
  assert.equal(result.providerCallExecuted, false);
  assert.equal(result.automaticPaidUpgrade, false);
  assert.ok(result.candidates.find((item) => item.id === "cheap-but-bad")?.reasons.includes("quality_below_floor"));
  assert.ok(result.candidates.find((item) => item.id === "paid-unapproved")?.reasons.includes("paid_approval_required"));
});

test("unpriced models cannot be selected as cheapest", () => {
  const result = rankCostEfficientModels([
    candidate({ inputUsdPerMillionTokens: null, outputUsdPerMillionTokens: null }),
  ], { inputTokens: 100, outputTokens: 100, minimumQuality: 0.9 });
  assert.equal(result.status, "BLOCKED_NO_ELIGIBLE_MODEL");
  assert.equal(result.selectedModelId, null);
});

test("privacy, reliability, adapter and context constraints cannot be traded for price", () => {
  const result = rankCostEfficientModels([
    candidate({ id: "cheap-context-fail", contextWindowTokens: 100 }),
    candidate({ id: "cheap-privacy-fail", privacyCompatible: false }),
    candidate({ id: "cheap-reliability-fail", reliabilityScore: 0.5 }),
    candidate({ id: "cheap-adapter-fail", adapterReady: false }),
  ], { inputTokens: 1_000, outputTokens: 500, minimumQuality: 0.9 });
  assert.equal(result.selectedModelId, null);
  assert.ok(result.candidates.every((item) => !item.eligible));
});

test("token planner reserves output, system/tool space and safety margin", () => {
  const plan = planTokenBudget({
    text: "x".repeat(4_000),
    contextWindowTokens: 4_000,
    requestedOutputTokens: 500,
    systemAndToolReserveTokens: 300,
    safetyMarginRatio: 0.1,
  });
  assert.equal(plan.estimatedInputTokens, 1_000);
  assert.equal(plan.outputBudgetTokens, 500);
  assert.equal(plan.inputBudgetTokens, 2_800);
  assert.equal(plan.compactionRequired, false);
  assert.equal(plan.silentTruncationAllowed, false);
});

test("oversized prompts trigger retrieval and provenance-preserving compaction, never truncation", () => {
  const plan = planTokenBudget({
    text: "x".repeat(40_000),
    contextWindowTokens: 2_000,
    requestedOutputTokens: 500,
    systemAndToolReserveTokens: 200,
  });
  assert.equal(plan.compactionRequired, true);
  assert.equal(plan.silentTruncationAllowed, false);
  assert.equal(plan.action, "retrieve_relevant_passages_then_compact_with_provenance_before_dispatch");
  assert.ok(plan.estimatedExcessInputTokens > 0);
});

test("invalid cost and budget inputs fail closed", () => {
  assert.throws(() => calculateEstimatedCostUsd(-1, 0, 1, 1));
  assert.throws(() => planTokenBudget({
    text: "x", contextWindowTokens: 1.5, requestedOutputTokens: 1,
  }));
  assert.throws(() => rankCostEfficientModels([], {
    inputTokens: 1, outputTokens: 1, minimumQuality: 1.1,
  }));
});
