import assert from "node:assert/strict";
import test from "node:test";
import {
  BuddyLocalModelError,
  completeBuddyLocalChat,
  resolveBuddyLocalModel,
  streamBuddyLocalChat,
} from "../server/buddy-local-chat-adapter.ts";

const preferences = {
  strategy: "auto" as const,
  preferredProviders: [],
  exactModelId: "",
  preferredTier: "free" as const,
  minimumQuality: 0,
};
const environment = {
  LOCAL_MODEL_BASE_URL: "http://127.0.0.1:11434/v1",
  LOCAL_MODEL_ID: "qwen2.5:7b",
  LOCAL_MODEL_ALLOWED_MODELS: "qwen2.5:7b,deepseek-coder:6.7b",
  LOCAL_MODEL_REVISION: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  LOCAL_MODEL_CONTEXT_TOKENS: "32768",
  LOCAL_MODEL_MAX_OUTPUT_TOKENS: "2048",
};

test("local adapter requires exact backend model allowlist and pinned revision", () => {
  const resolved = resolveBuddyLocalModel(preferences, environment);
  assert.equal(resolved.modelId, "qwen2.5:7b");
  assert.equal(resolved.revision, environment.LOCAL_MODEL_REVISION);
  assert.equal(resolved.baseUrl, "http://127.0.0.1:11434/v1");
  assert.equal(resolved.contextTokens, 32768);
  assert.equal(resolved.maxTokens, 2048);
  assert.equal(resolved.maxInputTokens, 30464);
});

test("local adapter refuses missing configuration, unverified quality floors, and open-source overclaims", () => {
  assert.throws(() => resolveBuddyLocalModel(preferences, {}), (error: unknown) =>
    error instanceof BuddyLocalModelError && error.code === "local_model_not_configured");
  assert.throws(() => resolveBuddyLocalModel({ ...preferences, minimumQuality: 0.85 }, environment), (error: unknown) =>
    error instanceof BuddyLocalModelError && error.code === "quality_evidence_required");
  assert.throws(() => resolveBuddyLocalModel({ ...preferences, strategy: "open_source" }, environment), (error: unknown) =>
    error instanceof BuddyLocalModelError && error.code === "license_evidence_required");
});

test("automatic routing never overrides a different saved provider preference", () => {
  assert.throws(() => resolveBuddyLocalModel({
    ...preferences,
    preferredProviders: ["OpenAI"],
  }, environment), (error: unknown) =>
    error instanceof BuddyLocalModelError && error.code === "provider_preference_mismatch");
});

test("local adapter rejects non-loopback endpoints and unlisted exact model IDs", () => {
  assert.throws(() => resolveBuddyLocalModel(preferences, {
    ...environment,
    LOCAL_MODEL_BASE_URL: "https://provider.example/v1",
  }), (error: unknown) => error instanceof BuddyLocalModelError && error.code === "local_model_endpoint_not_loopback");
  assert.throws(() => resolveBuddyLocalModel({ ...preferences, exactModelId: "unlisted-model" }, environment), (error: unknown) =>
    error instanceof BuddyLocalModelError && error.code === "exact_model_id_mismatch");
  assert.throws(() => resolveBuddyLocalModel(preferences, {
    ...environment,
    LOCAL_MODEL_ALLOWED_MODELS: "other-model",
  }), (error: unknown) => error instanceof BuddyLocalModelError && error.code === "local_model_not_configured");
});

test("history compaction preserves the system prompt and newest user turn without silent truncation", async () => {
  const { trimBuddyLocalChatHistory, estimateBuddyLocalInputTokens } = await import("../server/buddy-local-chat-adapter.ts");
  const messages = [
    { role: "system" as const, content: "system" },
    { role: "user" as const, content: "old context ".repeat(200) },
    { role: "assistant" as const, content: "old answer ".repeat(200) },
    { role: "user" as const, content: "newest question" },
  ];
  const trimmed = trimBuddyLocalChatHistory(messages, 10, 80);
  assert.equal(trimmed[0].role, "system");
  assert.equal(trimmed[trimmed.length - 1].content, "newest question");
  assert.ok(trimmed.length < messages.length);
  assert.ok(estimateBuddyLocalInputTokens(trimmed) <= 80);
});

test("local adapter rejects a prompt above the configured context budget before any network call", async () => {
  let calls = 0;
  await assert.rejects(
    () => completeBuddyLocalChat(
      [{ role: "user", content: "too long ".repeat(10_000) }],
      preferences,
      { environment: { ...environment, LOCAL_MODEL_CONTEXT_TOKENS: "4096" }, fetchImpl: async () => { calls += 1; return new Response("{}", { status: 200 }); } },
    ),
    (error: unknown) => error instanceof BuddyLocalModelError && error.code === "input_budget_exceeded",
  );
  assert.equal(calls, 0);
});

test("local adapter returns bounded assistant text and token usage without provider API billing", async () => {
  let called = false;
  const result = await completeBuddyLocalChat(
    [{ role: "user", content: "Hello Buddy" }],
    preferences,
    {
      environment,
      fetchImpl: async (url, init) => {
        if (String(url) === "http://127.0.0.1:11434/api/tags") {
          return new Response(JSON.stringify({ models: [{ name: environment.LOCAL_MODEL_ID, digest: environment.LOCAL_MODEL_REVISION }] }), { status: 200 });
        }
        called = true;
        assert.equal(String(url), environment.LOCAL_MODEL_BASE_URL + "/chat/completions");
        const body = JSON.parse(String(init?.body));
        assert.equal(body.model, environment.LOCAL_MODEL_ID);
        assert.equal(body.stream, false);
        return new Response(JSON.stringify({
          choices: [{ message: { content: "Hello. I am running locally." } }],
          usage: { prompt_tokens: 7, completion_tokens: 8, total_tokens: 15 },
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      },
    },
  );
  assert.equal(called, true);
  assert.equal(result.content, "Hello. I am running locally.");
  assert.equal(result.usage.totalTokens, 15);
  assert.equal(result.providerApiCostUsd, null);
  assert.equal(result.credentialsEmitted, false);
});


test("local adapter rejects an Ollama model whose loaded digest differs from the allowlisted revision", async () => {
  await assert.rejects(
    completeBuddyLocalChat([{ role: "user", content: "Hello" }], preferences, {
      environment,
      fetchImpl: async () => new Response(JSON.stringify({ models: [{ name: environment.LOCAL_MODEL_ID, digest: "sha256:" + "f".repeat(64) }] }), { status: 200 }),
    }),
    (error: unknown) => error instanceof BuddyLocalModelError && error.code === "local_model_revision_mismatch",
  );
});

test("local adapter streams text deltas and supports cancellation", async () => {
  const payload = [
    'data: {"choices":[{"delta":{"content":"Hello "}}]}\r\n\r\n',
    'data: {"choices":[{"delta":{"content":"there."}}]}\r\n\r\n',
    "data: [DONE]\r\n\r\n",
  ].join("");
  const chunks = [new TextEncoder().encode(payload)];
  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      const chunk = chunks.shift();
      if (chunk) controller.enqueue(chunk);
      else controller.close();
    },
  });
  const deltas: string[] = [];
  const result = await streamBuddyLocalChat(
    [{ role: "user", content: "Hello" }],
    preferences,
    (delta) => deltas.push(delta),
    { environment, fetchImpl: async (url) => String(url) === "http://127.0.0.1:11434/api/tags"
      ? new Response(JSON.stringify({ models: [{ name: environment.LOCAL_MODEL_ID, digest: environment.LOCAL_MODEL_REVISION }] }), { status: 200 })
      : new Response(body, { status: 200 }) },
  );
  assert.deepEqual(deltas, ["Hello ", "there."]);
  assert.equal(result.content, "Hello there.");
});

for (const streaming of [false, true]) {
  for (const deadline of [false, true]) {
    test(`local ${streaming ? "SSE" : "completion"} aborts pending provider work on ${deadline ? "timeout" : "caller disconnect"}`, async (t) => {
      if (deadline) t.mock.timers.enable({ apis: ["setTimeout"] });
      const outer = new AbortController();
      const messages = [{ role: "user" as const, content: "Hello" }];
      let markStarted!: () => void;
      const started = new Promise<void>((resolve) => { markStarted = resolve; });
      let providerSignal: AbortSignal | null | undefined;
      const fetchImpl: typeof fetch = async (url, init) => {
        if (String(url) === "http://127.0.0.1:11434/api/tags") {
          return new Response(JSON.stringify({ models: [{ name: environment.LOCAL_MODEL_ID, digest: environment.LOCAL_MODEL_REVISION }] }), { status: 200 });
        }
        providerSignal = init?.signal;
        assert.ok(providerSignal, "the provider request must carry an abort signal");
        const signal = providerSignal;
        return new Promise<Response>((_resolve, reject) => {
          signal.addEventListener("abort", () => reject(signal.reason), { once: true });
          markStarted();
        });
      };
      const options = { environment, fetchImpl, signal: outer.signal };
      const deltas: string[] = [];
      const result = streaming
        ? streamBuddyLocalChat(messages, preferences, (delta) => deltas.push(delta), options)
        : completeBuddyLocalChat(messages, preferences, options);
      const rejection = assert.rejects(result, (error: unknown) =>
        error instanceof BuddyLocalModelError &&
        error.code === (deadline ? "local_model_timeout" : "request_cancelled"));
      await started;
      assert.equal(providerSignal?.aborted, false);
      if (deadline) {
        t.mock.timers.tick(89_999);
        assert.equal(providerSignal?.aborted, false);
        t.mock.timers.tick(1);
      } else {
        outer.abort();
      }
      await rejection;
      assert.equal(providerSignal?.aborted, true);
      assert.deepEqual(deltas, []);
    });
  }
}

test("local adapter enforces a stricter caller timeout", async () => {
  await assert.rejects(
    completeBuddyLocalChat([{ role: "user", content: "Hello" }], preferences, {
      environment,
      timeout: 15,
      fetchImpl: async (url, init) => {
        if (String(url) === "http://127.0.0.1:11434/api/tags") {
          return new Response(JSON.stringify({ models: [{ name: environment.LOCAL_MODEL_ID, digest: environment.LOCAL_MODEL_REVISION }] }), { status: 200 });
        }
        return await new Promise<Response>((_resolve, reject) => {
          const signal = init?.signal;
          if (signal?.aborted) reject(new Error("aborted"));
          else signal?.addEventListener("abort", () => reject(new Error("aborted")), { once: true });
        });
      },
    }),
    (error: unknown) => error instanceof BuddyLocalModelError && error.code === "local_model_timeout",
  );
});
