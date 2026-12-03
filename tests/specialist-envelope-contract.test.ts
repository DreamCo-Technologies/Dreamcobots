import assert from "node:assert/strict";
import test from "node:test";
import {
  hashSpecialistEnvelope,
  signSpecialistDispatchReceipt,
  signSpecialistResult,
  signSpecialistTask,
  verifySpecialistDispatchReceipt,
  verifySpecialistResult,
  verifySpecialistTask,
  type SpecialistTaskUnsigned,
  type SpecialistResultUnsigned,
} from "../shared/specialist-envelope-contract";

const key = "dreamco-specialist-hmac-test-key-".padEnd(48, "x");
const keyId = "dreamco-game-simulation-test-v1";
const now = new Date("2026-12-03T12:00:00.000Z");

function taskInput(overrides: Partial<SpecialistTaskUnsigned> = {}): SpecialistTaskUnsigned {
  return {
    schema: "dreamco.specialist_task.v1",
    task_id: "7e57c6a4-6a4f-4a2a-8c1f-8c4c9d7d3a10",
    capability_id: "dreamco.game_simulation",
    operation: "advance_fixed_step_world",
    target_repository: "DreamCo-Technologies/dreamco-game-simulation",
    target_commit_sha: "a".repeat(40),
    issued_at: now.toISOString(),
    expires_at: new Date(now.getTime() + 60000).toISOString(),
    attempt: 1,
    idempotency_key: "game-sim-task-000000000001",
    orchestrator: {
      repository: "DreamCo-Technologies/Dreamcobots",
      component: "Buddy OS / CommandCore",
      commit_sha: "b".repeat(40),
    },
    input: { ticks: 10, seed: 42 },
    data: {
      classification: "public",
      rights_status: "PUBLIC_DOMAIN",
      source_refs: ["https://example.org/public-fixture"],
      license_ids: ["CC0-1.0"],
    },
    constraints: {
      network_access: "deny",
      filesystem_access: "workspace_read_only",
      hardware_access: "deny",
      max_duration_seconds: 120,
      max_memory_mb: 256,
      max_output_bytes: 1048576,
    },
    approval: {
      required: true,
      approved: true,
      approval_id: "approval-123",
      approved_by: "owner:test",
      approved_at: now.toISOString(),
    },
    ...overrides,
  };
}

function resultInput(task: ReturnType<typeof signSpecialistTask>): SpecialistResultUnsigned {
  return {
    schema: "dreamco.specialist_result.v1",
    task_id: task.task_id,
    capability_id: task.capability_id,
    operation: task.operation,
    repository: task.target_repository,
    commit_sha: task.target_commit_sha,
    status: "succeeded",
    started_at: now.toISOString(),
    completed_at: new Date(now.getTime() + 10).toISOString(),
    duration_ms: 10,
    output: { ticks_advanced: 10, checksum: "abc123" },
    evidence: [{
      kind: "test",
      path: "tests/test_simulation_world.py",
      sha256: "c".repeat(64),
      size_bytes: 512,
      description: "Deterministic fixed-step replay test passed.",
    }],
    execution: {
      sandbox_profile: "network-disabled",
      network_access_disabled: true,
      filesystem_access: "workspace_read_only",
      side_effects: [],
      resource_usage: { cpu_ms: 8, peak_memory_mb: 32, output_bytes: 128 },
    },
    error: null,
  };
}

test("specialist task is signed, verified, and bound to an immutable repository commit", () => {
  const task = signSpecialistTask(taskInput(), key, keyId);
  assert.equal(verifySpecialistTask(task, key, now).target_commit_sha, "a".repeat(40));
  const tampered = { ...task, input: { ticks: 999, seed: 42 } };
  assert.throws(() => verifySpecialistTask(tampered, key, now), /specialist_signature_invalid/);
});

test("task contract rejects arbitrary shell/script execution and unsafe access", () => {
  assert.throws(() => signSpecialistTask(taskInput({ input: { script: "rm -rf /" } }), key, keyId));
  assert.throws(() => signSpecialistTask(taskInput({ constraints: { ...taskInput().constraints, network_access: "allow" } as SpecialistTaskUnsigned["constraints"] }), key, keyId));
  const task = signSpecialistTask(taskInput(), key, keyId);
  assert.throws(() => verifySpecialistTask(task, key, new Date(now.getTime() + 120000)), /specialist_task_expired/);
});

test("specialist result is signed and must match the exact task, repository, and commit", () => {
  const task = signSpecialistTask(taskInput(), key, keyId);
  const result = signSpecialistResult(resultInput(task), key, keyId);
  assert.equal(verifySpecialistResult(result, task, key).status, "succeeded");
  const wrongCommit = { ...result, commit_sha: "d".repeat(40) };
  assert.throws(() => verifySpecialistResult(wrongCommit, task, key), /specialist_signature_invalid|specialist_result_task_mismatch/);
});

test("dispatch receipt binds the immutable result digest and workflow run", () => {
  const task = signSpecialistTask(taskInput(), key, keyId);
  const result = signSpecialistResult(resultInput(task), key, keyId);
  const receipt = signSpecialistDispatchReceipt({
    schema: "dreamco.specialist_dispatch_receipt.v1",
    task_id: result.task_id,
    capability_id: result.capability_id,
    repository: result.repository,
    commit_sha: result.commit_sha,
    workflow_run_id: "123456789",
    run_url: "https://github.com/DreamCo-Technologies/dreamco-game-simulation/actions/runs/123456789",
    result_sha256: hashSpecialistEnvelope(result),
    verified_at: now.toISOString(),
    verified_by: "DreamCo-Buddy-Registry",
  }, key, keyId);
  assert.equal(verifySpecialistDispatchReceipt(receipt, result, key).result_sha256, hashSpecialistEnvelope(result));
  assert.throws(() => verifySpecialistDispatchReceipt({ ...receipt, result_sha256: "f".repeat(64) }, result, key), /specialist_signature_invalid|specialist_dispatch_receipt_mismatch/);
});
