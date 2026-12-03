import assert from "node:assert/strict";
import test from "node:test";

import { BUDDY_BOT } from "../server/seed-buddy-bot.ts";

const realtimeCapabilities = [
  "Production chatbot architecture across authenticated API, streaming transport, workers, and durable storage",
  "FastAPI and Python service design for bounded, independently deployable AI workloads",
  "Bidirectional WebSocket session design with SSE selection for one-way streaming",
  "Redis-backed ephemeral session state, distributed rate limits, caching, and coordination",
  "Redis Streams consumer groups with pending-entry recovery, bounded retries, dead-letter queues, and idempotency",
  "Worker isolation for model inference, tool execution, and long-running background jobs",
  "Conversation resume, replay-safe event IDs, reconnect handling, cancellation, and backpressure",
  "Dream Brain integration for durable, permission-scoped memory and retrieval",
  "Provider-neutral inference adapters with model capability checks, deadlines, cost budgets, and safe fallbacks",
  "Multi-tenant chat isolation, session rotation, retention, deletion, and audit controls",
  "Chat runtime observability across request IDs, traces, queue lag, provider latency, tokens, and cost",
  "End-to-end chatbot testing across concurrency, Redis failure, worker recovery, provider timeout, and reconnect",
] as const;

test("Buddy exposes the complete real-time chatbot engineering capability set", () => {
  for (const capability of realtimeCapabilities) {
    assert.ok(BUDDY_BOT.capabilities.includes(capability), `missing Buddy capability: ${capability}`);
  }
});

test("Buddy runtime instructions preserve the canonical durable-store and Redis boundaries", () => {
  const prompt = BUDDY_BOT.systemPrompt;
  assert.match(prompt, /REAL-TIME CHATBOT & DISTRIBUTED RUNTIME ENGINEERING/);
  assert.match(prompt, /PostgreSQL and Dream Brain/);
  assert.match(prompt, /Redis supplements PostgreSQL and Dream Brain/);
  assert.match(prompt, /Never treat a public UUID as authentication/);
  assert.match(prompt, /tenant isolation in every read, write, stream subscription, cache key, and reconnect path/);
  assert.match(prompt, /acknowledge only after durable completion/);
  assert.match(prompt, /never replay a non-idempotent tool action/);
  assert.match(prompt, /exact commit, test command, run ID, environment, and artifact/);
});

test("Buddy's chatbot instructions do not claim that optional infrastructure is deployed", () => {
  const prompt = BUDDY_BOT.systemPrompt;
  assert.match(prompt, /Redis is an ephemeral acceleration\/coordination layer/);
  assert.match(prompt, /FastAPI is an approved option for a bounded Python inference\/worker service/);
  assert.match(prompt, /Do not create a second chatbot, memory authority, or orchestrator/);
  assert.match(prompt, /A tutorial, prompt, dependency, mock response, or passing unit test alone is not production evidence/);
});
