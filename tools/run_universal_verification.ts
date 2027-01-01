import { spawnSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import type { VerificationExpectation, UniversalVerificationReport } from "../shared/universal-verification-contract.js";
import { isVerificationRunSuccessful } from "../shared/universal-verification-policy.js";
import { failingTestDetails, persistVerificationLog, summarizeVerificationOutput } from "../shared/universal-verification-diagnostics.js";
import { allVerificationChecksPassed, inspectTestSkips, scopeSkip, type SkipObservation } from "../shared/universal-verification-skip-audit.js";

const args = new Set(process.argv.slice(2));
const mode = args.has("--production") ? "production" : args.has("--full") ? "full" : args.has("--quick") ? "quick" : "ci";

const expectations: VerificationExpectation[] = [
  { id: "human-reviewed-evaluation", owner: "benchmarks", level: "security", description: "Human approval, evaluation evidence and generated Pages fail closed", command: "npm run test:general-intelligence && npm run buddy:general-intelligence", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "types", owner: "platform", level: "contract", description: "TypeScript contracts and imports compile cleanly", command: "npm run check", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "dependencies", owner: "platform", level: "security", description: "Repository dependency graph and required files are valid", command: "npm run buddy:dependencies", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  // Check generated inventory before test suites can create transient workspace artifacts.
  { id: "repository-audit", owner: "platform", level: "contract", description: "Repository registry is current with no blocked structural checks", command: "npm run buddy:repository-audit", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "governed-tests", owner: "fleet", level: "integration", description: "Governed bot, policy, runtime, UI, and Python tests pass", command: "npm run test:governed", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 1800 },
  { id: "vision", owner: "vision", level: "integration", description: "Buddy vision consent, upload validation, route boundaries, and adapter contracts pass", command: "npm run test:vision", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "fleet-catalog", owner: "fleet", level: "contract", description: "Canonical bot fleet catalog and routing metadata are current", command: "npm run buddy:fleet", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "fleet-quality", owner: "fleet", level: "contract", description: "All generated fleet quality plans are current and valid", command: "npm run buddy:fleet-quality", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "fleet-e2e", owner: "fleet", level: "e2e", description: "Bot fleet end-to-end execution profiles pass", command: "npm run buddy:fleet:e2e", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 3600 },
  { id: "connections", owner: "integrations", level: "integration", description: "Connection catalog, auth boundaries, and connector contracts are current", command: "npm run buddy:connections", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "models", owner: "ai-infra", level: "integration", description: "Model router catalog and provider selection contracts are current", command: "npm run buddy:models", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "model-benchmarks", owner: "ai-infra", level: "performance", description: "Model benchmark definitions and evaluation contracts are current", command: "npm run buddy:model-benchmarks", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 1200 },
  { id: "ai-organizations", owner: "research", level: "integration", description: "AI organization intelligence catalog is current", command: "npm run buddy:ai-organizations", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "open-model-lab", owner: "ai-infra", level: "integration", description: "Open model evaluation and training-lab contracts are current", command: "npm run buddy:open-model-lab", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "search", owner: "search", level: "integration", description: "DreamCo search index is current and valid", command: "npm run buddy:search", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "platform", owner: "platform", level: "integration", description: "Platform expansion contracts and provider adapters are current", command: "npm run buddy:platform", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "distribution", owner: "distribution", level: "integration", description: "Distribution and packaging targets are current", command: "npm run buddy:distribution", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "workforce", owner: "workforce", level: "integration", description: "Workforce, job, and task-routing systems are current", command: "npm run buddy:workforce", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "calculators", owner: "fleet", level: "integration", description: "Bot calculator systems and deterministic formulas are current", command: "npm run buddy:calculators", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "specialized-hubs", owner: "platform", level: "integration", description: "Specialized hub catalogs and routes are current", command: "npm run buddy:specialized-hubs", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 900 },
  { id: "defense", owner: "security", level: "security", description: "Defensive AI/security program checks pass", command: "npm run buddy:defense", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "success", owner: "benchmarks", level: "integration", description: "Buddy success and division benchmark program checks pass", command: "npm run buddy:success", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "creative", owner: "creator", level: "integration", description: "Creative studio generated systems are current", command: "npm run buddy:creative-studio", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "local-media", owner: "media", level: "integration", description: "Local media catalog and offline media contracts are current", command: "npm run buddy:local-media", requiredForMerge: false, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "media-quality", owner: "media", level: "integration", description: "Media quality lab checks pass", command: "npm run buddy:media-quality", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "behavior", owner: "behavior", level: "integration", description: "Communication behavior program checks pass", command: "npm run buddy:behavior", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "self-improvement", owner: "learning", level: "integration", description: "Self-improvement program checks pass", command: "npm run buddy:self-improvement", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "connected-life", owner: "devices", level: "integration", description: "Connected-life policies and generated systems are current", command: "npm run buddy:connected-life", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "practice", owner: "learning", level: "integration", description: "Practice lab checks pass", command: "npm run buddy:practice", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "site", owner: "web", level: "ui", description: "Public Buddy site is current and internally valid", command: "npm run buddy:site:check", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "deployment-cost", owner: "platform", level: "performance", description: "Deployment cost policy remains within configured limits", command: "npm run buddy:deployment-cost-check", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 600 },
  { id: "build", owner: "platform", level: "build", description: "Production application build completes successfully", command: "npm run build", requiredForMerge: true, requiredForProduction: true, requiresCredentials: false, timeoutSeconds: 1800 }
];

const skipObservations: SkipObservation[] = [];
let omittedObservationCount = 0;

function run(item: VerificationExpectation) {
  const started = Date.now();
  const deferred = scopeSkip(mode, item);
  if (deferred) {
    skipObservations.push(deferred);
    return { expectationId: item.id, state: "skipped" as const, exitCode: null, durationMs: 0, summary: `Deferred by ${deferred.reason}: ${deferred.nextAction}` };
  }
  const result = spawnSync(item.command, { shell: true, encoding: "utf8", timeout: item.timeoutSeconds * 1000, env: process.env });
  const output = `${result.stdout ?? ""}\n${result.stderr ?? ""}\n${result.error?.message ?? ""}`.trim();
  persistVerificationLog(resolve("tmp", "dreamco-verification"), item.id, output);
  const observed = inspectTestSkips(item, output);
  skipObservations.push(...observed.observations);
  omittedObservationCount += observed.omittedObservationCount;
  const timedOut = result.error && (result.error as NodeJS.ErrnoException).code === "ETIMEDOUT";
  const state = result.status === 0 ? "passed" as const : "failed" as const;
  const failures = state === "failed" ? failingTestDetails(output) : "";
  const failurePrefix = failures ? `Failing tests:\n${failures}\n--- end of failing tests ---\n` : "";
  return { expectationId: item.id, state, exitCode: result.status, durationMs: Date.now() - started, summary: timedOut ? `Timed out after ${item.timeoutSeconds}s` : failurePrefix + summarizeVerificationOutput(output, item.id === "governed-tests" ? 30000 : 4000) || (state === "passed" ? "Passed" : "Failed without output") };
}

const startedAt = new Date().toISOString();
const results = expectations.map((item) => {
  process.stdout.write(`\n[verify] ${item.id}: ${item.description}\n`);
  const result = run(item);
  process.stdout.write(`[verify] ${item.id}: ${result.state} (${result.durationMs}ms)\n`);
  if (result.state === "failed") process.stdout.write(`${result.summary}\n`);
  return result;
});

const totals = {
  passed: results.filter(r => r.state === "passed").length,
  failed: results.filter(r => r.state === "failed").length,
  skipped: results.filter(r => r.state === "skipped").length,
  blocked: results.filter(r => r.state === "blocked").length,
};
const failedIds = new Set(results.filter(r => r.state === "failed").map(r => r.expectationId));
const mergeReady = expectations.filter(e => e.requiredForMerge).every(e => !failedIds.has(e.id) && results.find(r => r.expectationId === e.id)?.state === "passed");
const productionReady = expectations.filter(e => e.requiredForProduction).every(e => results.find(r => r.expectationId === e.id)?.state === "passed");
const softwareVerified = allVerificationChecksPassed(expectations, results);
const report: UniversalVerificationReport = { softwareVerified, schema: "dreamco.universal_verification_report.v1", startedAt, completedAt: new Date().toISOString(), mode, results, totals, mergeReady, productionReady };

const outDir = resolve("tmp", "dreamco-verification");
mkdirSync(outDir, { recursive: true });
writeFileSync(resolve(outDir, "latest.json"), JSON.stringify(report, null, 2));
writeFileSync(resolve(outDir, "skip-investigation.json"), JSON.stringify({
  schema: "dreamco.verification_skip_investigation.v1", mode, startedAt, completedAt: report.completedAt,
  // The parent artifact's current commit/run identity remains authoritative. This is an invocation-local receipt.
  scope: "universal verification expectations and recognized skip markers in captured command output; not every external workflow or test framework",
  observations: skipObservations, omittedObservationCount,
  observedNestedSkips: skipObservations.filter(row => row.scope === "test_output").reduce((sum, row) => sum + row.count, 0),
  deferredExpectations: totals.skipped,
  softwareVerified,
}, null, 2));
const runPassed = isVerificationRunSuccessful({ mode, ...totals, mergeReady, productionReady, softwareVerified });
console.log(`\nVerification summary: ${JSON.stringify({ mode, ...totals, mergeReady, productionReady, softwareVerified, runPassed })}`);
process.exit(runPassed ? 0 : 1);
