import type { VerificationExpectation } from "./universal-verification-contract.js";
import type { UniversalVerificationMode } from "./universal-verification-policy.js";

const MAX_OBSERVATIONS = 1000;
const QUICK_EXPECTATIONS = new Set(["types", "dependencies", "governed-tests", "vision", "build"]);

export type SkipReason = "quick_scope" | "merge_scope" | "missing_setup" | "broken_test_setup" | "optional_extension" | "unexplained_skip";
export type SkipObservation = {
  expectationId: string;
  owner: string;
  scope: "expectation" | "test_output";
  reason: SkipReason;
  disposition: "scope_deferred" | "investigate";
  count: number;
  outputLine?: number;
  nextAction: string;
};

export function shouldRunVerification(mode: UniversalVerificationMode, item: VerificationExpectation): boolean {
  if (mode === "quick") return QUICK_EXPECTATIONS.has(item.id);
  if (mode === "ci") return item.requiredForMerge;
  return true;
}

export function scopeSkip(mode: UniversalVerificationMode, item: VerificationExpectation): SkipObservation | null {
  if (shouldRunVerification(mode, item)) return null;
  return {
    expectationId: item.id, owner: item.owner, scope: "expectation",
    reason: mode === "quick" ? "quick_scope" : "merge_scope",
    disposition: "scope_deferred", count: 1,
    nextAction: "Run the existing full verification locally or in the scheduled/manual Repository Test Matrix; do not count the deferred check as passed.",
  };
}

function classify(reason: string): Pick<SkipObservation, "reason" | "nextAction"> {
  if (/cannot be imported|import error|failed to (?:load|import)|broken (?:setup|fixture)/i.test(reason)) {
    return { reason: "broken_test_setup", nextAction: "Reproduce and repair the import, dependency or fixture failure; rerun the exact test." };
  }
  if (/optional SQL migration.*(?:extension|unavailable)/i.test(reason)) {
    return { reason: "optional_extension", nextAction: "Verify the dedicated extension-enabled job on this exact revision; provision the extension if no equivalent passing evidence exists." };
  }
  if (/required|not (?:available|installed|configured|set)|missing|unavailable|requires|no module named/i.test(reason)) {
    return { reason: "missing_setup", nextAction: "Identify the missing dependency or authorized test fixture, provision it in an isolated environment and rerun; do not supply production secrets." };
  }
  return { reason: "unexplained_skip", nextAction: "Inspect the referenced test output and test declaration, record the reason and equivalent evidence if justified, otherwise repair and rerun." };
}

/**
 * Collect skip observations, not unique logical test counts. A summary without
 * corresponding detail is retained as an investigation rather than assumed green.
 * Raw output, test parameters and credentials are never copied into this report.
 */
export function inspectTestSkips(item: VerificationExpectation, output: string): {
  observations: SkipObservation[]; omittedObservationCount: number;
} {
  const observations: SkipObservation[] = [];
  let omittedObservationCount = 0;
  let tapDetail = 0;
  let pythonDetail = 0;
  let summaryDetail = 0;
  function append(reason: string, count: number, outputLine: number) {
    if (!Number.isSafeInteger(count) || count < 1) return;
    const investigation = classify(reason);
    if (observations.length < MAX_OBSERVATIONS) {
      observations.push({ expectationId: item.id, owner: item.owner, scope: "test_output",
        ...investigation, disposition: "investigate", count, outputLine });
    } else {
      omittedObservationCount += count;
    }
  }

  for (const [index, line] of output.split(/\r?\n/).entries()) {
    let match: RegExpMatchArray | null;
    if ((match = line.match(/^\s*(?:not )?ok \d+.*?# SKIP\b\s*(.*)$/i))) {
      tapDetail++;
      append(match[1], 1, index + 1);
    } else if ((match = line.match(/^\s*﹣\s+.*?(?:\s+#\s*(.*))?$/))) {
      tapDetail++;
      append(match[1] ?? "", 1, index + 1);
    } else if (/^\s*Skipped optional SQL migration\b/i.test(line)) {
      append(line, 1, index + 1);
    } else if ((match = line.match(/^\s*test\S*.*?\.\.\. skipped\s+(.+)$/i))) {
      pythonDetail++;
      append(match[1], 1, index + 1);
    } else if ((match = line.match(/^\s*SKIPPED\s*\[(\d+)\]\s*(.*)$/i))) {
      summaryDetail += Number(match[1]);
      append(match[2], Number(match[1]), index + 1);
    } else if ((match = line.match(/^\s*(?:#|ℹ) skipped (\d+)\s*$/))) {
      append("summary only", Math.max(0, Number(match[1]) - tapDetail), index + 1);
      tapDetail = 0;
    } else if ((match = line.match(/^\s*OK\s*\(.*?skipped=(\d+).*?\)\s*$/))) {
      append("summary only", Math.max(0, Number(match[1]) - pythonDetail), index + 1);
      pythonDetail = 0;
    } else if ((match = line.match(/^\s*(?:=+\s*)?(?:\d+\s+(?:passed|failed|deselected|errors?|warnings?|xfailed|xpassed),\s*)*(\d+)\s+skipped\b(?:,|\s+in\s+|\s*=+)/i))) {
      append("summary only", Math.max(0, Number(match[1]) - summaryDetail), index + 1);
      summaryDetail = 0;
    } else if ((match = line.match(/^\s*⚠\s*SKIPPED\s*[—:-]\s*(.*)$/i))) {
      append(match[1], 1, index + 1);
    }
  }
  return { observations, omittedObservationCount };
}

export function allVerificationChecksPassed(
  expectations: readonly VerificationExpectation[],
  results: readonly { expectationId: string; state: string }[],
): boolean {
  return expectations.length > 0 && results.length === expectations.length
    && new Set(expectations.map(item => item.id)).size === expectations.length
    && expectations.every(item => results.filter(result => result.expectationId === item.id && result.state === "passed").length === 1);
}
