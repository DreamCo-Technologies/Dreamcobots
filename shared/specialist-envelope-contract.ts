import { createHash, createHmac, timingSafeEqual } from "node:crypto";
import { z } from "zod";

const sha40 = z.string().regex(/^[0-9a-f]{40}$/i);
const sha256 = z.string().regex(/^[0-9a-f]{64}$/i);
const timestamp = z.string().datetime({ offset: true });

export const specialistSignatureSchema = z.object({
  algorithm: z.literal("HMAC-SHA256"),
  key_id: z.string().min(1).max(128),
  value: sha256,
}).strict();

const specialistInputSchema = z.record(z.string(), z.unknown()).superRefine((input, ctx) => {
  for (const forbidden of ["command", "shell", "script", "exec", "executable"]) {
    if (Object.prototype.hasOwnProperty.call(input, forbidden)) {
      ctx.addIssue({ code: z.ZodIssueCode.custom, path: [forbidden], message: `input.${forbidden} is forbidden; use a registered operation` });
    }
  }
});

export const specialistTaskUnsignedSchema = z.object({
  schema: z.literal("dreamco.specialist_task.v1"),
  task_id: z.string().uuid(),
  capability_id: z.string().regex(/^dreamco\.[a-z0-9_.]+$/),
  operation: z.string().regex(/^[a-z][a-z0-9_.-]{1,127}$/),
  target_repository: z.string().regex(/^DreamCo-Technologies\/[a-z0-9-]+$/),
  target_commit_sha: sha40,
  issued_at: timestamp,
  expires_at: timestamp,
  attempt: z.number().int().min(1).max(5),
  idempotency_key: z.string().regex(/^[A-Za-z0-9._:-]{16,128}$/),
  orchestrator: z.object({
    repository: z.literal("DreamCo-Technologies/Dreamcobots"),
    component: z.literal("Buddy OS / CommandCore"),
    commit_sha: sha40,
  }).strict(),
  input: specialistInputSchema,
  data: z.object({
    classification: z.enum(["public", "permissive_commercial", "internal", "restricted"]),
    rights_status: z.enum(["PUBLIC_DOMAIN", "PERMISSIVE_COMMERCIAL", "FACT_EXTRACTION_ONLY"]),
    source_refs: z.array(z.string().url()).max(100),
    license_ids: z.array(z.string().min(1).max(128)).max(100),
  }).strict(),
  constraints: z.object({
    network_access: z.literal("deny"),
    filesystem_access: z.enum(["none", "workspace_read_only", "workspace_write_limited"]),
    hardware_access: z.literal("deny"),
    max_duration_seconds: z.number().int().min(1).max(3600),
    max_memory_mb: z.number().int().min(64).max(16384),
    max_output_bytes: z.number().int().min(1024).max(104857600),
  }).strict(),
  approval: z.object({
    required: z.literal(true),
    approved: z.literal(true),
    approval_id: z.string().min(1).max(256),
    approved_by: z.string().min(1).max(256),
    approved_at: timestamp,
  }).strict(),
}).strict();

export const specialistTaskSchema = specialistTaskUnsignedSchema.extend({
  signature: specialistSignatureSchema,
}).strict().superRefine((task, ctx) => {
  if (Date.parse(task.expires_at) <= Date.parse(task.issued_at)) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["expires_at"], message: "expires_at must be after issued_at" });
  }
});

export const specialistResultUnsignedSchema = z.object({
  schema: z.literal("dreamco.specialist_result.v1"),
  task_id: z.string().uuid(),
  capability_id: z.string().regex(/^dreamco\.[a-z0-9_.]+$/),
  operation: z.string().regex(/^[a-z][a-z0-9_.-]{1,127}$/),
  repository: z.string().regex(/^DreamCo-Technologies\/[a-z0-9-]+$/),
  commit_sha: sha40,
  status: z.enum(["succeeded", "failed", "blocked"]),
  started_at: timestamp,
  completed_at: timestamp,
  duration_ms: z.number().int().min(0).max(86400000),
  output: z.record(z.string(), z.unknown()),
  evidence: z.array(z.object({
    kind: z.enum(["test", "benchmark", "artifact", "log", "attestation"]),
    path: z.string().min(1).max(1024),
    sha256,
    size_bytes: z.number().int().min(0),
    description: z.string().min(1).max(1000),
  }).strict()).min(1).max(100),
  execution: z.object({
    sandbox_profile: z.enum(["network-disabled", "workspace-read-only", "workspace-write-limited"]),
    network_access_disabled: z.literal(true),
    filesystem_access: z.enum(["none", "workspace_read_only", "workspace_write_limited"]),
    side_effects: z.array(z.string().min(1).max(128)).max(10),
    resource_usage: z.object({
      cpu_ms: z.number().int().min(0),
      peak_memory_mb: z.number().int().min(0),
      output_bytes: z.number().int().min(0),
    }).strict(),
  }).strict(),
  error: z.object({
    code: z.string().min(1).max(128),
    message: z.string().min(1).max(2000),
    retryable: z.boolean(),
  }).strict().nullable(),
}).strict();

export const specialistResultSchema = specialistResultUnsignedSchema.extend({
  signature: specialistSignatureSchema,
}).strict().superRefine((result, ctx) => {
  if (Date.parse(result.completed_at) < Date.parse(result.started_at)) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["completed_at"], message: "completed_at must not precede started_at" });
  }
  if (result.status === "succeeded" && result.error !== null) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["error"], message: "successful results cannot include an error" });
  }
  if (result.status !== "succeeded" && result.error === null) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["error"], message: "failed or blocked results require an error record" });
  }
});

export const specialistDispatchReceiptUnsignedSchema = z.object({
  schema: z.literal("dreamco.specialist_dispatch_receipt.v1"),
  task_id: z.string().uuid(),
  capability_id: z.string().regex(/^dreamco\.[a-z0-9_.]+$/),
  repository: z.string().regex(/^DreamCo-Technologies\/[a-z0-9-]+$/),
  commit_sha: sha40,
  workflow_run_id: z.string().regex(/^[0-9]{1,32}$/),
  run_url: z.string().url().refine((value) => value.startsWith("https://github.com/DreamCo-Technologies/")),
  result_sha256: sha256,
  verified_at: timestamp,
  verified_by: z.string().min(1).max(256),
}).strict();

export const specialistDispatchReceiptSchema = specialistDispatchReceiptUnsignedSchema.extend({
  signature: specialistSignatureSchema,
}).strict();

export type SpecialistTask = z.infer<typeof specialistTaskSchema>;
export type SpecialistTaskUnsigned = z.infer<typeof specialistTaskUnsignedSchema>;
export type SpecialistResult = z.infer<typeof specialistResultSchema>;
export type SpecialistResultUnsigned = z.infer<typeof specialistResultUnsignedSchema>;
export type SpecialistDispatchReceipt = z.infer<typeof specialistDispatchReceiptSchema>;
export type SpecialistDispatchReceiptUnsigned = z.infer<typeof specialistDispatchReceiptUnsignedSchema>;

type SigningKey = string | Uint8Array;

function keyBytes(key: SigningKey): Buffer {
  const bytes = typeof key === "string" ? Buffer.from(key, "utf8") : Buffer.from(key);
  if (bytes.length < 32) throw new Error("specialist_hmac_key_too_short");
  return bytes;
}

function sortJson(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortJson);
  if (value && typeof value === "object") {
    const record = value as Record<string, unknown>;
    return Object.fromEntries(Object.keys(record).sort().map((key) => [key, sortJson(record[key])]));
  }
  return value;
}

export function canonicalizeSpecialistEnvelope(value: unknown): string {
  return JSON.stringify(sortJson(value));
}

function makeSignature(payload: unknown, key: SigningKey, keyId: string) {
  const value = createHmac("sha256", keyBytes(key)).update(canonicalizeSpecialistEnvelope(payload)).digest("hex");
  return { algorithm: "HMAC-SHA256" as const, key_id: keyId, value };
}

function verifySignature(payload: unknown, signature: z.infer<typeof specialistSignatureSchema>, key: SigningKey): void {
  const expected = makeSignature(payload, key, signature.key_id).value;
  const expectedBytes = Buffer.from(expected, "hex");
  const actualBytes = Buffer.from(signature.value, "hex");
  if (expectedBytes.length !== actualBytes.length || !timingSafeEqual(expectedBytes, actualBytes)) {
    throw new Error("specialist_signature_invalid");
  }
}

export function signSpecialistTask(input: SpecialistTaskUnsigned, key: SigningKey, keyId: string): SpecialistTask {
  const unsigned = specialistTaskUnsignedSchema.parse(input);
  return specialistTaskSchema.parse({ ...unsigned, signature: makeSignature(unsigned, key, keyId) });
}

export function verifySpecialistTask(input: unknown, key: SigningKey, now = new Date()): SpecialistTask {
  const task = specialistTaskSchema.parse(input);
  const { signature, ...unsigned } = task;
  verifySignature(unsigned, signature, key);
  if (Date.parse(task.expires_at) <= now.getTime()) throw new Error("specialist_task_expired");
  if (Date.parse(task.issued_at) > now.getTime() + 300000) throw new Error("specialist_task_issued_in_future");
  return task;
}

export function signSpecialistResult(input: SpecialistResultUnsigned, key: SigningKey, keyId: string): SpecialistResult {
  const unsigned = specialistResultUnsignedSchema.parse(input);
  return specialistResultSchema.parse({ ...unsigned, signature: makeSignature(unsigned, key, keyId) });
}

export function verifySpecialistResult(input: unknown, task: SpecialistTask, key: SigningKey): SpecialistResult {
  const result = specialistResultSchema.parse(input);
  const { signature, ...unsigned } = result;
  verifySignature(unsigned, signature, key);
  if (result.task_id !== task.task_id || result.capability_id !== task.capability_id ||
      result.operation !== task.operation || result.repository !== task.target_repository ||
      result.commit_sha !== task.target_commit_sha) {
    throw new Error("specialist_result_task_mismatch");
  }
  return result;
}

export function hashSpecialistEnvelope(value: unknown): string {
  return createHash("sha256").update(canonicalizeSpecialistEnvelope(value)).digest("hex");
}

export function signSpecialistDispatchReceipt(input: SpecialistDispatchReceiptUnsigned, key: SigningKey, keyId: string): SpecialistDispatchReceipt {
  const unsigned = specialistDispatchReceiptUnsignedSchema.parse(input);
  return specialistDispatchReceiptSchema.parse({ ...unsigned, signature: makeSignature(unsigned, key, keyId) });
}

export function verifySpecialistDispatchReceipt(input: unknown, result: SpecialistResult, key: SigningKey): SpecialistDispatchReceipt {
  const receipt = specialistDispatchReceiptSchema.parse(input);
  const { signature, ...unsigned } = receipt;
  verifySignature(unsigned, signature, key);
  if (receipt.task_id !== result.task_id || receipt.capability_id !== result.capability_id ||
      receipt.repository !== result.repository || receipt.commit_sha !== result.commit_sha ||
      receipt.result_sha256 !== hashSpecialistEnvelope(result)) {
    throw new Error("specialist_dispatch_receipt_mismatch");
  }
  return receipt;
}
