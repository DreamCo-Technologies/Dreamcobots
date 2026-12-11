import { readFileSync } from "node:fs";
import { resolve, sep } from "node:path";
import { z } from "zod";

const MAX_TELEMETRY_BYTES = 2_000_000;
const TELEMETRY_RELATIVE_PATH = "website/data/language-arena-leaderboard.json";
const REGISTRY_RELATIVE_PATH = "config/specialist-repository-registry.json";

function containsSensitiveKey(value: unknown, depth = 0): boolean {
  if (depth > 8) return true;
  if (value === null || typeof value !== "object") return false;
  if (Array.isArray(value)) return value.some((item) => containsSensitiveKey(item, depth + 1));
  return Object.entries(value as Record<string, unknown>).some(([key, item]) =>
    /(?:secret|token|password|api[_-]?key|credential|authorization|private[_-]?key)/i.test(key)
    || containsSensitiveKey(item, depth + 1),
  );
}

const contextSchema = z.record(z.string().min(1).max(100), z.unknown())
  .default({})
  .refine((context) => Object.keys(context).length <= 50, "context may contain at most 50 keys")
  .refine((context) => JSON.stringify(context).length <= 16_384, "context exceeds 16 KiB")
  .refine((context) => !containsSensitiveKey(context), "context must not contain secret or credential fields");

export const buddyCodeDispatchRequestSchema = z.object({
  capability_id: z.string().trim().min(3).max(128).regex(/^[a-z0-9][a-z0-9._-]+$/),
  task_id: z.string().trim().regex(/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/),
  objective: z.string().trim().min(1).max(8_000),
  context: contextSchema,
  confirm_dispatch: z.boolean().default(false),
}).strict();

export type BuddyCodeDispatchRequest = z.infer<typeof buddyCodeDispatchRequestSchema>;

export type BuddyCodeDispatchPlan = {
  schema: "dreamco.buddy_code_dispatch_plan.v1";
  status: "blocked" | "approval_required";
  dispatch_performed: false;
  target_repository: string | null;
  capability_id: string;
  task_id: string;
  runtime_verified: boolean;
  current_state: string | null;
  registry_status: string | null;
  reason: string;
  next_gate: string;
};

function readJsonFile(path: string): unknown {
  const raw = readFileSync(path);
  if (raw.byteLength > MAX_TELEMETRY_BYTES) {
    throw new Error("artifact_exceeds_size_limit");
  }
  return JSON.parse(raw.toString("utf8"));
}

export function readArenaTelemetrySnapshot(rootDirectory = process.cwd()) {
  const root = resolve(rootDirectory);
  const artifactPath = resolve(root, TELEMETRY_RELATIVE_PATH);
  if (!artifactPath.startsWith(root + sep)) {
    throw new Error("arena_artifact_path_outside_repository");
  }
  const payload = readJsonFile(artifactPath) as Record<string, unknown>;
  if (
    payload.schema !== "dreamco.language_arena_leaderboard.v1"
    || !["evidence_available", "not_available"].includes(String(payload.status))
    || !payload.summary
    || !Array.isArray(payload.challenges)
  ) {
    throw new Error("arena_telemetry_artifact_schema_invalid");
  }
  return {
    ...payload,
    status: payload.status,
    telemetry_source: TELEMETRY_RELATIVE_PATH,
    freshness: "generated_snapshot_not_live",
    live_database_connected: false,
    production_ready: false,
  };
}

export function buildCodeDispatchPlan(
  request: BuddyCodeDispatchRequest,
  rootDirectory = process.cwd(),
): BuddyCodeDispatchPlan {
  const root = resolve(rootDirectory);
  const registryPath = resolve(root, REGISTRY_RELATIVE_PATH);
  if (!registryPath.startsWith(root + sep)) {
    throw new Error("specialist_registry_path_outside_repository");
  }
  const registry = readJsonFile(registryPath) as {
    schema?: string;
    orchestration?: { single_orchestrator?: boolean; specialist_local_orchestration?: boolean };
    specialist_repositories?: Array<Record<string, unknown>>;
  };
  if (
    registry.schema !== "dreamco.specialist_repository_registry.v1"
    || registry.orchestration?.single_orchestrator !== true
    || registry.orchestration?.specialist_local_orchestration !== false
    || !Array.isArray(registry.specialist_repositories)
  ) {
    throw new Error("specialist_registry_contract_invalid");
  }

  const row = registry.specialist_repositories.find((candidate) => candidate.capability_id === request.capability_id);
  const targetRepository = typeof row?.repository === "string"
    ? "DreamCo-Technologies/" + row.repository
    : null;
  const base = {
    schema: "dreamco.buddy_code_dispatch_plan.v1" as const,
    dispatch_performed: false as const,
    target_repository: targetRepository,
    capability_id: request.capability_id,
    task_id: request.task_id,
    runtime_verified: row?.runtime_verified === true,
    current_state: typeof row?.current_state === "string" ? row.current_state : null,
    registry_status: typeof row?.status === "string" ? row.status : null,
  };

  if (!row) {
    return {
      ...base,
      status: "blocked",
      reason: "unknown_capability",
      next_gate: "register_the_capability_in_the_canonical_specialist_registry",
    };
  }
  if (row.local_orchestration !== false) {
    return {
      ...base,
      status: "blocked",
      reason: "specialist_local_orchestration_must_remain_disabled",
      next_gate: "restore_buddy_as_the_single_orchestrator",
    };
  }
  if (
    row.runtime_verified !== true
    || row.status !== "implemented"
    || !["sandbox-verified", "production-verified"].includes(String(row.current_state))
  ) {
    return {
      ...base,
      status: "blocked",
      reason: "specialist_runtime_not_verified",
      next_gate: "pass_manifest_ci_dispatch_receipt_and_human_approval_gates",
    };
  }
  if (!request.confirm_dispatch) {
    return {
      ...base,
      status: "approval_required",
      reason: "explicit_per_request_confirmation_required",
      next_gate: "obtain_explicit_confirmation_for_this_dispatch",
    };
  }
  return {
    ...base,
    status: "blocked",
    reason: "signed_receiver_contract_and_dispatch_transport_not_enabled",
    next_gate: "implement_and_verify_signed_receiver_envelope_before_remote_dispatch",
  };
}
