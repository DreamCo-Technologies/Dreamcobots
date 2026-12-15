import type { Request } from "express";
import { createGovernedPrincipalAssertion } from "./governed-runtime-identity";

type BridgeResult = { status: number; body: Record<string, unknown> };

function runtimeEndpoint(path: string): URL | null {
  const configured = process.env.BUDDY_GOVERNED_RUNTIME_URL;
  if (!configured) return null;
  try {
    const base = new URL(configured);
    const local = base.hostname === "localhost" || base.hostname === "127.0.0.1";
    if (base.protocol !== "https:" && !(process.env.NODE_ENV !== "production" && local && base.protocol === "http:")) {
      return null;
    }
    if (base.username || base.password || base.search || base.hash) return null;
    return new URL(path, base);
  } catch {
    return null;
  }
}

async function forward(
  request: Request,
  path: string,
  payload: Record<string, unknown>,
): Promise<BridgeResult> {
  const endpoint = runtimeEndpoint(path);
  if (!endpoint) {
    return { status: 503, body: { status: "BLOCKED", reason: "governed_runtime_service_not_configured" } };
  }
  let assertion;
  try {
    assertion = await createGovernedPrincipalAssertion(request, payload);
  } catch {
    return { status: 503, body: { status: "BLOCKED", reason: "governed_runtime_identity_assertion_unavailable" } };
  }
  if (!assertion) {
    return { status: 401, body: { status: "BLOCKED", reason: "authenticated_oauth_identity_required" } };
  }
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ principal_assertion: assertion, request: payload }),
      signal: AbortSignal.timeout(30_000),
    });
    const data = await response.json().catch(() => ({})) as Record<string, unknown>;
    return { status: response.status, body: data };
  } catch {
    return { status: 503, body: { status: "BLOCKED", reason: "governed_runtime_service_unavailable" } };
  }
}

export function forwardGovernedExecution(
  request: Request,
  payload: Record<string, unknown>,
): Promise<BridgeResult> {
  return forward(request, "/v1/execute", payload);
}

export async function fetchGovernedEvidence(request: Request): Promise<BridgeResult> {
  const commitSha = process.env.BUDDY_RUNTIME_COMMIT_SHA ?? "";
  if (!/^[0-9a-f]{40}$/.test(commitSha)) {
    return { status: 503, body: { status: "BLOCKED", reason: "current_deployment_commit_sha_not_configured" } };
  }
  const result = await forward(request, "/v1/evidence", { commit_sha: commitSha });
  const body = result.body;
  if (result.status === 200 && body.current_main_sha !== commitSha) {
    return { status: 503, body: { status: "BLOCKED", reason: "runtime_evidence_sha_mismatch" } };
  }
  return result;
}
