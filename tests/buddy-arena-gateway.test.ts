import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

import {
  buddyCodeDispatchRequestSchema,
  buildCodeDispatchPlan,
  readArenaTelemetrySnapshot,
} from "../server/buddy-arena-gateway";

function withTempRoot(run: (root: string) => void) {
  const root = mkdtempSync(join(tmpdir(), "buddy-arena-gateway-"));
  try {
    run(root);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

function writeRegistry(root: string, row: Record<string, unknown>) {
  mkdirSync(join(root, "config"), { recursive: true });
  writeFileSync(join(root, "config/specialist-repository-registry.json"), JSON.stringify({
    schema: "dreamco.specialist_repository_registry.v1",
    orchestration: {
      single_orchestrator: true,
      specialist_local_orchestration: false,
    },
    specialist_repositories: [row],
  }));
}

const validRequest = {
  capability_id: "dreamco.rust_runtime",
  task_id: "arena-contract-001",
  objective: "Run the approved specialist runtime contract test.",
  context: { operation: "healthcheck" },
};

test("dispatch request schema rejects credentials and unbounded context", () => {
  assert.equal(buddyCodeDispatchRequestSchema.safeParse(validRequest).success, true);
  assert.equal(buddyCodeDispatchRequestSchema.safeParse({
    ...validRequest,
    context: { github_token: "never-send-this" },
  }).success, false);
  assert.equal(buddyCodeDispatchRequestSchema.safeParse({
    ...validRequest,
    unexpected: true,
  }).success, false);
});

test("unverified specialist runtime is blocked and never dispatched", () => {
  withTempRoot((root) => {
    writeRegistry(root, {
      repository: "dreamco-rust-runtime",
      capability_id: "dreamco.rust_runtime",
      status: "manifest_pr_open",
      runtime_verified: false,
      current_state: "discovered",
      local_orchestration: false,
    });
    const request = buddyCodeDispatchRequestSchema.parse(validRequest);
    const plan = buildCodeDispatchPlan(request, root);
    assert.equal(plan.status, "blocked");
    assert.equal(plan.reason, "specialist_runtime_not_verified");
    assert.equal(plan.target_repository, "DreamCo-Technologies/dreamco-rust-runtime");
    assert.equal(plan.dispatch_performed, false);
  });
});

test("verified runtime still requires per-request confirmation and signed transport", () => {
  withTempRoot((root) => {
    writeRegistry(root, {
      repository: "dreamco-rust-runtime",
      capability_id: "dreamco.rust_runtime",
      status: "implemented",
      runtime_verified: true,
      current_state: "sandbox-verified",
      local_orchestration: false,
    });
    const request = buddyCodeDispatchRequestSchema.parse(validRequest);
    const needsApproval = buildCodeDispatchPlan(request, root);
    assert.equal(needsApproval.status, "approval_required");
    assert.equal(needsApproval.reason, "explicit_per_request_confirmation_required");

    const confirmed = buddyCodeDispatchRequestSchema.parse({
      ...validRequest,
      confirm_dispatch: true,
    });
    const blocked = buildCodeDispatchPlan(confirmed, root);
    assert.equal(blocked.status, "blocked");
    assert.equal(blocked.reason, "signed_receiver_contract_and_dispatch_transport_not_enabled");
    assert.equal(blocked.dispatch_performed, false);
  });
});

test("unknown capability is rejected without a target repository", () => {
  withTempRoot((root) => {
    writeRegistry(root, {
      repository: "dreamco-rust-runtime",
      capability_id: "dreamco.rust_runtime",
      status: "manifest_pr_open",
      runtime_verified: false,
      current_state: "discovered",
      local_orchestration: false,
    });
    const request = buddyCodeDispatchRequestSchema.parse({
      ...validRequest,
      capability_id: "dreamco.unknown",
    });
    const plan = buildCodeDispatchPlan(request, root);
    assert.equal(plan.reason, "unknown_capability");
    assert.equal(plan.target_repository, null);
  });
});

test("arena telemetry is returned only as a generated snapshot, never live evidence", () => {
  withTempRoot((root) => {
    const directory = join(root, "website/data");
    mkdirSync(directory, { recursive: true });
    writeFileSync(join(directory, "language-arena-leaderboard.json"), JSON.stringify({
      schema: "dreamco.language_arena_leaderboard.v1",
      status: "evidence_available",
      summary: { challenge_count: 1, passing_submissions: 1 },
      challenges: [{ challenge_id: "VC-INDEX-001", contenders: [] }],
    }));
    const snapshot = readArenaTelemetrySnapshot(root);
    assert.equal(snapshot.freshness, "generated_snapshot_not_live");
    assert.equal(snapshot.live_database_connected, false);
    assert.equal(snapshot.production_ready, false);
  });
});

test("missing or malformed arena telemetry never fabricates a zero-result snapshot", () => {
  withTempRoot((root) => {
    assert.throws(() => readArenaTelemetrySnapshot(root), /ENOENT/);
    const directory = join(root, "website/data");
    mkdirSync(directory, { recursive: true });
    writeFileSync(join(directory, "language-arena-leaderboard.json"), JSON.stringify({
      schema: "wrong.schema",
      status: "evidence_available",
      summary: {},
      challenges: [],
    }));
    assert.throws(() => readArenaTelemetrySnapshot(root), /schema_invalid/);
  });
});
