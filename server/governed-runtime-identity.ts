import { createHash, createHmac, randomUUID } from "node:crypto";
import type { Request } from "express";
import { getAuthenticatedOAuthIdentity } from "./oauth-login.js";

type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue };

function normalizeJson(value: unknown): JsonValue {
  if (value === null || typeof value === "boolean" || typeof value === "string") return value;
  if (typeof value === "number") {
    if (!Number.isFinite(value)) throw new Error("runtime_request_contains_non_finite_number");
    return value;
  }
  if (Array.isArray(value)) return value.map(normalizeJson);
  if (typeof value === "object") {
    const source = value as Record<string, unknown>;
    const result: Record<string, JsonValue> = {};
    for (const key of Object.keys(source).sort()) {
      if (source[key] === undefined) throw new Error("runtime_request_contains_undefined");
      result[key] = normalizeJson(source[key]);
    }
    return result;
  }
  throw new Error("runtime_request_contains_non_json_value");
}

function canonicalJson(value: unknown): string {
  return JSON.stringify(normalizeJson(value));
}

export type GovernedPrincipalAssertion = {
  schema: "dreamco.authenticated_principal.v1";
  provider: "google" | "apple";
  subject: string;
  owner_id: string;
  issued_at: number;
  expires_at: number;
  nonce: string;
  source: "server.oauth.getAuthenticatedOAuthIdentity";
  request_hash: string;
  signature: string;
};

/**
 * Build a short-lived, request-bound principal assertion only after the
 * canonical OAuth session verifier has authenticated the incoming request.
 * Never construct this assertion from request-body identity fields.
 */
export async function createGovernedPrincipalAssertion(
  request: Request,
  executionRequest: Record<string, unknown>,
  nowMs = Date.now(),
): Promise<GovernedPrincipalAssertion | null> {
  const identity = await getAuthenticatedOAuthIdentity(request);
  if (!identity) return null;
  if (identity.provider !== "google" && identity.provider !== "apple") {
    throw new Error("governed_runtime_oauth_provider_unsupported");
  }
  if (!identity.sub || !identity.ownerId) {
    throw new Error("governed_runtime_oauth_identity_incomplete");
  }
  const key = process.env.BUDDY_GOVERNED_RUNTIME_IDENTITY_HMAC_KEY ?? "";
  if (Buffer.byteLength(key, "utf8") < 32) {
    throw new Error("governed_runtime_identity_hmac_key_not_configured");
  }
  const issuedAt = Math.floor(nowMs / 1000);
  const payload = {
    schema: "dreamco.authenticated_principal.v1" as const,
    provider: identity.provider,
    subject: identity.sub,
    owner_id: identity.ownerId,
    issued_at: issuedAt,
    expires_at: issuedAt + 60,
    nonce: randomUUID(),
    source: "server.oauth.getAuthenticatedOAuthIdentity" as const,
    request_hash: createHash("sha256").update(canonicalJson(executionRequest)).digest("hex"),
  };
  const signature = createHmac("sha256", key).update(canonicalJson(payload)).digest("hex");
  return { ...payload, signature };
}
