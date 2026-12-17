/**
 * Evidence-gated cost and token controls shared by Buddy model runtimes.
 *
 * Prices and quality are never inferred from provider names or tier labels.
 * Unknown prices stay unknown; unverified candidates cannot win production routing.
 */
export type CostCandidate = {
  id: string;
  provider: string;
  inputUsdPerMillionTokens?: number | null;
  outputUsdPerMillionTokens?: number | null;
  qualityScore?: number | null;
  qualityVerified: boolean;
  adapterReady: boolean;
  contextWindowTokens: number;
  paid: boolean;
  paidApprovedForRequest: boolean;
  privacyCompatible: boolean;
  reliabilityScore?: number | null;
  measuredLatencyMs?: number | null;
};

export type CostRouteRequest = {
  inputTokens: number;
  outputTokens: number;
  minimumQuality: number;
  minimumReliability?: number;
};

function finiteNonNegative(value: number, name: string): void {
  if (!Number.isFinite(value) || value < 0) throw new Error(`${name}_must_be_finite_and_non_negative`);
}

export function estimateTokensFromText(text: string): number {
  if (typeof text !== "string") throw new Error("text_must_be_a_string");
  // Conservative generic estimate only. Provider tokenizers override this when available.
  return Math.ceil(text.length / 4);
}

export function calculateEstimatedCostUsd(
  inputTokens: number,
  outputTokens: number,
  inputUsdPerMillionTokens: number,
  outputUsdPerMillionTokens: number,
): number {
  for (const [value, name] of [
    [inputTokens, "input_tokens"],
    [outputTokens, "output_tokens"],
    [inputUsdPerMillionTokens, "input_price"],
    [outputUsdPerMillionTokens, "output_price"],
  ] as const) finiteNonNegative(value, name);
  return (inputTokens * inputUsdPerMillionTokens + outputTokens * outputUsdPerMillionTokens) / 1_000_000;
}

export function rankCostEfficientModels(
  candidates: CostCandidate[],
  request: CostRouteRequest,
) {
  finiteNonNegative(request.inputTokens, "input_tokens");
  finiteNonNegative(request.outputTokens, "output_tokens");
  if (!Number.isFinite(request.minimumQuality) || request.minimumQuality < 0 || request.minimumQuality > 1) {
    throw new Error("minimum_quality_must_be_between_zero_and_one");
  }
  const minimumReliability = request.minimumReliability ?? 0.98;
  if (!Number.isFinite(minimumReliability) || minimumReliability < 0 || minimumReliability > 1) {
    throw new Error("minimum_reliability_must_be_between_zero_and_one");
  }

  const evaluated = candidates.map((candidate) => {
    const reasons: string[] = [];
    if (!candidate.adapterReady) reasons.push("adapter_not_verified");
    if (!candidate.qualityVerified || candidate.qualityScore == null) reasons.push("quality_not_verified");
    else if (candidate.qualityScore < request.minimumQuality) reasons.push("quality_below_floor");
    if (candidate.contextWindowTokens < request.inputTokens + request.outputTokens) reasons.push("context_window_too_small");
    if (!candidate.privacyCompatible) reasons.push("privacy_policy_mismatch");
    if (candidate.paid && !candidate.paidApprovedForRequest) reasons.push("paid_approval_required");
    if (candidate.reliabilityScore == null || candidate.reliabilityScore < minimumReliability) reasons.push("reliability_below_floor");
    const hasPrice = Number.isFinite(candidate.inputUsdPerMillionTokens)
      && Number.isFinite(candidate.outputUsdPerMillionTokens)
      && candidate.inputUsdPerMillionTokens! >= 0
      && candidate.outputUsdPerMillionTokens! >= 0;
    if (!hasPrice) reasons.push("price_unverified");
    const eligible = reasons.length === 0;
    const estimatedCostUsd = eligible
      ? calculateEstimatedCostUsd(
        request.inputTokens,
        request.outputTokens,
        candidate.inputUsdPerMillionTokens!,
        candidate.outputUsdPerMillionTokens!,
      )
      : null;
    return {
      id: candidate.id,
      provider: candidate.provider,
      eligible,
      reasons,
      estimatedCostUsd,
      qualityScore: candidate.qualityScore ?? null,
      reliabilityScore: candidate.reliabilityScore ?? null,
      measuredLatencyMs: candidate.measuredLatencyMs ?? null,
      costEvidence: hasPrice ? "priced" : "unknown",
    };
  });

  const eligible = evaluated
    .filter((candidate) => candidate.eligible)
    .sort((a, b) =>
      a.estimatedCostUsd! - b.estimatedCostUsd!
      || (a.measuredLatencyMs ?? Number.POSITIVE_INFINITY) - (b.measuredLatencyMs ?? Number.POSITIVE_INFINITY)
      || a.id.localeCompare(b.id),
    );
  return {
    schema: "dreamco.buddy_cost_route.v1" as const,
    selectedModelId: eligible[0]?.id ?? null,
    status: eligible.length ? "eligible_cost_minimum" as const : "BLOCKED_NO_ELIGIBLE_MODEL" as const,
    selectionBasis: "lowest measured price among candidates that pass capability, quality, reliability, context, privacy, adapter, and paid-approval gates",
    automaticPaidUpgrade: false as const,
    providerCallExecuted: false as const,
    candidates: evaluated,
  };
}

export type TokenBudgetRequest = {
  text: string;
  contextWindowTokens: number;
  requestedOutputTokens: number;
  systemAndToolReserveTokens?: number;
  safetyMarginRatio?: number;
};

export function planTokenBudget(request: TokenBudgetRequest) {
  if (typeof request.text !== "string") throw new Error("text_must_be_a_string");
  for (const [value, name] of [
    [request.contextWindowTokens, "context_window_tokens"],
    [request.requestedOutputTokens, "requested_output_tokens"],
    [request.systemAndToolReserveTokens ?? 0, "system_and_tool_reserve_tokens"],
  ] as const) {
    if (!Number.isInteger(value) || value < 0) throw new Error(`${name}_must_be_a_non_negative_integer`);
  }
  const safetyMarginRatio = request.safetyMarginRatio ?? 0.1;
  if (!Number.isFinite(safetyMarginRatio) || safetyMarginRatio < 0 || safetyMarginRatio >= 0.5) {
    throw new Error("safety_margin_ratio_out_of_range");
  }
  const safetyReserve = Math.ceil(request.contextWindowTokens * safetyMarginRatio);
  const outputBudget = Math.min(
    request.requestedOutputTokens,
    Math.max(0, request.contextWindowTokens - (request.systemAndToolReserveTokens ?? 0) - safetyReserve),
  );
  const inputBudget = Math.max(
    0,
    request.contextWindowTokens - (request.systemAndToolReserveTokens ?? 0) - safetyReserve - outputBudget,
  );
  const estimatedInputTokens = estimateTokensFromText(request.text);
  return {
    schema: "dreamco.buddy_token_budget.v1" as const,
    estimator: "characters_divided_by_four_estimate_only",
    estimatedInputTokens,
    inputBudgetTokens: inputBudget,
    outputBudgetTokens: outputBudget,
    systemAndToolReserveTokens: request.systemAndToolReserveTokens ?? 0,
    safetyReserveTokens: safetyReserve,
    compactionRequired: estimatedInputTokens > inputBudget,
    estimatedExcessInputTokens: Math.max(0, estimatedInputTokens - inputBudget),
    action: estimatedInputTokens > inputBudget
      ? "retrieve_relevant_passages_then_compact_with_provenance_before_dispatch"
      : "dispatch_with_reserved_output_and_safety_margin",
    silentTruncationAllowed: false as const,
  };
}
