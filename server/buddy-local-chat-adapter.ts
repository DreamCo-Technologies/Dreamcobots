import { performance } from "node:perf_hooks";

export type BuddyLocalChatMessage = {
  role: "system" | "user" | "assistant";
  content: string;
};

export type BuddyLocalChatPreferences = {
  strategy: "auto" | "open_source" | "open_weight" | "frontier" | "buddy" | "custom" | "council";
  preferredProviders: string[];
  exactModelId: string;
  preferredTier: "free" | "premium" | "any";
  minimumQuality: number;
};

export type BuddyLocalModelEnvironment = Record<string, string | undefined>;

export class BuddyLocalModelError extends Error {
  constructor(readonly code: string, message: string) {
    super(message);
    this.name = "BuddyLocalModelError";
  }
}

export type BuddyLocalModelConfig = {
  baseUrl: string;
  modelId: string;
  revision: string;
  tagsUrl: string;
  maxTokens: number;
  maxInputTokens: number;
  contextTokens: number;
  timeoutMs: number;
};

function isLoopback(hostname: string): boolean {
  const host = hostname.toLowerCase().replace(/^\[|\]$/g, "");
  return host === "localhost" || host === "127.0.0.1" || host === "::1";
}

export function resolveBuddyLocalModel(
  preferences: BuddyLocalChatPreferences,
  environment: BuddyLocalModelEnvironment = process.env,
): BuddyLocalModelConfig {
  if (preferences.preferredTier === "premium" || ["frontier", "council", "buddy"].includes(preferences.strategy)) {
    throw new BuddyLocalModelError("provider_adapter_required", "The selected route does not have an eligible local inference adapter.");
  }
  if (preferences.strategy === "open_source") {
    throw new BuddyLocalModelError("license_evidence_required", "Open-source inference requires exact model license evidence; a local endpoint alone does not prove open-source rights.");
  }
  if (preferences.minimumQuality > 0) {
    throw new BuddyLocalModelError("quality_evidence_required", "The selected quality floor requires a verified model-specific benchmark receipt. Set the floor to zero only if you explicitly accept an unbenchmarked local model.");
  }
  const localProviderPreferred = preferences.preferredProviders.some((provider) =>
    ["ollama", "local open model"].includes(provider.trim().toLowerCase()));
  if (preferences.strategy === "custom" && !localProviderPreferred) {
    throw new BuddyLocalModelError("custom_provider_adapter_required", "The custom provider does not match the implemented local Ollama-compatible adapter.");
  }
  if (preferences.strategy === "open_weight" && preferences.preferredProviders.length && !localProviderPreferred) {
    throw new BuddyLocalModelError("open_weight_provider_mismatch", "Choose Ollama / Local Open Model for this local adapter.");
  }
  if (preferences.strategy === "auto" && preferences.preferredProviders.length && !localProviderPreferred) {
    throw new BuddyLocalModelError("provider_preference_mismatch", "The saved provider preference does not include the configured local Ollama adapter. No provider fallback was attempted.");
  }

  const rawBaseUrl = environment.LOCAL_MODEL_BASE_URL?.trim();
  const modelId = environment.LOCAL_MODEL_ID?.trim();
  const allowedModels = (environment.LOCAL_MODEL_ALLOWED_MODELS || "").split(",").map((value) => value.trim()).filter(Boolean);
  const revision = environment.LOCAL_MODEL_REVISION?.trim();
  if (!rawBaseUrl || !modelId || !revision || !/^sha256:[a-f0-9]{64}$/i.test(revision) || !allowedModels.includes(modelId)) {
    throw new BuddyLocalModelError("local_model_not_configured", "Configure LOCAL_MODEL_BASE_URL, LOCAL_MODEL_ID, LOCAL_MODEL_ALLOWED_MODELS (exact match), and LOCAL_MODEL_REVISION as the exact Ollama model digest on the Buddy backend.");
  }
  if (preferences.exactModelId && preferences.exactModelId !== modelId) {
    throw new BuddyLocalModelError("exact_model_id_mismatch", "The saved exact model ID does not match the backend's configured local model.");
  }

  let url: URL;
  try {
    url = new URL(rawBaseUrl);
  } catch {
    throw new BuddyLocalModelError("local_model_endpoint_invalid", "The local model endpoint must be a valid URL.");
  }
  if (url.username || url.password || url.search || url.hash || !isLoopback(url.hostname)
    || !["http:", "https:"].includes(url.protocol)
    || !["", "/", "/v1"].includes(url.pathname.replace(/\/$/, ""))) {
    throw new BuddyLocalModelError("local_model_endpoint_not_loopback", "Local model inference is restricted to a loopback endpoint without embedded credentials, query strings, or fragments.");
  }
  const contextTokens = Number(environment.LOCAL_MODEL_CONTEXT_TOKENS);
  const configuredOutputTokens = Number(environment.LOCAL_MODEL_MAX_OUTPUT_TOKENS || "2048");
  if (!Number.isSafeInteger(contextTokens) || contextTokens < 4096 || contextTokens > 200_000
    || !Number.isSafeInteger(configuredOutputTokens) || configuredOutputTokens < 128
    || configuredOutputTokens > 4096 || configuredOutputTokens > contextTokens - 1024) {
    throw new BuddyLocalModelError("local_model_context_not_configured", "Set LOCAL_MODEL_CONTEXT_TOKENS to the verified model context window. LOCAL_MODEL_MAX_OUTPUT_TOKENS must leave at least 1024 tokens for input and safety margin.");
  }
  const maxTokens = configuredOutputTokens;
  const maxInputTokens = contextTokens - maxTokens - 256;
  const baseUrl = url.origin + "/v1";
  const tagsUrl = url.origin + "/api/tags";
  return { baseUrl, modelId, revision, tagsUrl, maxTokens, maxInputTokens, contextTokens, timeoutMs: 90_000 };
}

export function estimateBuddyLocalInputTokens(messages: BuddyLocalChatMessage[]): number {
  const characters = messages.reduce((total, message) => total + message.content.length, 0);
  // Conservative character-based estimate; exact prompt_tokens from the model response remain authoritative.
  return Math.ceil(characters / 3.5) + messages.length * 8;
}

export function trimBuddyLocalChatHistory(
  messages: BuddyLocalChatMessage[],
  maxMessages: number,
  maxInputTokens: number,
): BuddyLocalChatMessage[] {
  if (!Number.isSafeInteger(maxMessages) || maxMessages < 2 || !Number.isSafeInteger(maxInputTokens) || maxInputTokens < 1) {
    throw new BuddyLocalModelError("input_budget_invalid", "The local chat history budget is invalid.");
  }
  let selected = messages.length > maxMessages
    ? [messages[0], ...messages.slice(-(maxMessages - 1))]
    : [...messages];
  while (selected.length > 2 && estimateBuddyLocalInputTokens(selected) > maxInputTokens) {
    // Preserve the system prompt and newest turn; remove the oldest conversation context first.
    selected.splice(1, 1);
  }
  if (estimateBuddyLocalInputTokens(selected) > maxInputTokens) {
    throw new BuddyLocalModelError("input_budget_exceeded", "The current prompt exceeds the configured local model input budget. Shorten the prompt or raise the verified context window; no content was silently truncated.");
  }
  return selected;
}

function validateMessages(messages: BuddyLocalChatMessage[]): void {
  if (!Array.isArray(messages) || messages.length < 1 || messages.length > 100) {
    throw new BuddyLocalModelError("messages_out_of_range", "A chat request must contain between one and 100 messages.");
  }
  for (const message of messages) {
    if (!message || !["system", "user", "assistant"].includes(message.role)
      || typeof message.content !== "string" || !message.content.trim() || message.content.length > 100_000) {
      throw new BuddyLocalModelError("message_invalid", "A chat message has an invalid role or content.");
    }
  }
}

async function readBoundedText(response: Response, maximumBytes = 2_000_000): Promise<string> {
  const declaredLength = Number(response.headers.get("content-length"));
  if (Number.isFinite(declaredLength) && declaredLength > maximumBytes) {
    throw new BuddyLocalModelError("provider_response_too_large", "Local model response exceeded the configured response limit.");
  }
  if (!response.body) return "";
  const reader = response.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maximumBytes) {
        await reader.cancel().catch(() => undefined);
        throw new BuddyLocalModelError("provider_response_too_large", "Local model response exceeded the configured response limit.");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(bytes);
}

async function readJson(response: Response): Promise<Record<string, any>> {
  const body = await readBoundedText(response);
  let parsed: unknown;
  try { parsed = JSON.parse(body); } catch { throw new BuddyLocalModelError("provider_response_invalid_json", "Local model returned invalid JSON."); }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new BuddyLocalModelError("provider_response_invalid_shape", "Local model response must be a JSON object.");
  }
  return parsed as Record<string, any>;
}

async function verifyOllamaModel(config: BuddyLocalModelConfig, fetcher: typeof fetch, signal: AbortSignal): Promise<void> {
  const response = await fetcher(config.tagsUrl, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) throw new BuddyLocalModelError("local_model_inventory_unavailable", "Could not verify the configured Ollama model inventory.");
  const inventory = await readJson(response);
  const models = Array.isArray(inventory.models) ? inventory.models : [];
  const match = models.find((item: any) => item && (item.name === config.modelId || item.model === config.modelId));
  if (!match || typeof match.digest !== "string" || match.digest.toLowerCase() !== config.revision.toLowerCase()) {
    throw new BuddyLocalModelError("local_model_revision_mismatch", "The loaded Ollama model name and SHA-256 digest do not match the backend allowlist.");
  }
}

export async function completeBuddyLocalChat(
  messages: BuddyLocalChatMessage[],
  preferences: BuddyLocalChatPreferences,
  options: {
    environment?: BuddyLocalModelEnvironment;
    fetchImpl?: typeof fetch;
    signal?: AbortSignal;
    timeout?: number;
  } = {},
) {
  validateMessages(messages);
  const config = resolveBuddyLocalModel(preferences, options.environment || process.env);
  const estimatedInputTokens = estimateBuddyLocalInputTokens(messages);
  if (estimatedInputTokens > config.maxInputTokens) throw new BuddyLocalModelError("input_budget_exceeded", "The current prompt exceeds the configured local model input budget. Shorten the prompt; no content was silently truncated.");
  const controller = new AbortController();
  const abort = () => controller.abort();
  options.signal?.addEventListener("abort", abort, { once: true });
  if (options.signal?.aborted) controller.abort();
  const timeoutMs = typeof options.timeout === "number" && Number.isFinite(options.timeout) && options.timeout > 0
    ? Math.min(config.timeoutMs, Math.floor(options.timeout))
    : config.timeoutMs;
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  const started = performance.now();
  try {
    const fetcher = options.fetchImpl || fetch;
    await verifyOllamaModel(config, fetcher, controller.signal);
    const response = await fetcher(config.baseUrl + "/chat/completions", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ model: config.modelId, messages, max_tokens: config.maxTokens, stream: false, temperature: 0.2 }),
      signal: controller.signal,
    });
    if (!response.ok) throw new BuddyLocalModelError("local_model_http_error", "Local model endpoint returned HTTP " + response.status + ".");
    const payload = await readJson(response);
    const content = payload.choices?.[0]?.message?.content;
    if (typeof content !== "string" || !content.trim()) {
      throw new BuddyLocalModelError("local_model_response_missing_text", "Local model response did not contain assistant text.");
    }
    const usage = payload.usage || {};
    return {
      provider: "local_open_model",
      modelId: config.modelId,
      modelRevision: config.revision,
      content,
      estimatedInputTokens,
      contextTokens: config.contextTokens,
      maxInputTokens: config.maxInputTokens,
      usage: {
        inputTokens: Number.isFinite(usage.prompt_tokens) ? usage.prompt_tokens : null,
        outputTokens: Number.isFinite(usage.completion_tokens) ? usage.completion_tokens : null,
        totalTokens: Number.isFinite(usage.total_tokens) ? usage.total_tokens : null,
      },
      latencyMs: Math.round(performance.now() - started),
      providerApiCostUsd: null,
      billingNote: "Loopback inference; provider API billing is not incurred. Local compute/electricity cost is not measured.",
      credentialsEmitted: false,
    };
  } catch (error) {
    if (error instanceof BuddyLocalModelError) throw error;
    if (controller.signal.aborted) {
      throw new BuddyLocalModelError(options.signal?.aborted ? "request_cancelled" : "local_model_timeout", "Local model request was cancelled or timed out.");
    }
    throw new BuddyLocalModelError("local_model_unavailable", "The configured local model endpoint is unavailable.");
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener("abort", abort);
  }
}

export async function streamBuddyLocalChat(
  messages: BuddyLocalChatMessage[],
  preferences: BuddyLocalChatPreferences,
  onDelta: (content: string) => void,
  options: {
    environment?: BuddyLocalModelEnvironment;
    fetchImpl?: typeof fetch;
    signal?: AbortSignal;
    timeout?: number;
  } = {},
) {
  validateMessages(messages);
  const config = resolveBuddyLocalModel(preferences, options.environment || process.env);
  const estimatedInputTokens = estimateBuddyLocalInputTokens(messages);
  if (estimatedInputTokens > config.maxInputTokens) throw new BuddyLocalModelError("input_budget_exceeded", "The current prompt exceeds the configured local model input budget. Shorten the prompt; no content was silently truncated.");
  const controller = new AbortController();
  const abort = () => controller.abort();
  options.signal?.addEventListener("abort", abort, { once: true });
  if (options.signal?.aborted) controller.abort();
  const timeoutMs = typeof options.timeout === "number" && Number.isFinite(options.timeout) && options.timeout > 0
    ? Math.min(config.timeoutMs, Math.floor(options.timeout))
    : config.timeoutMs;
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  const started = performance.now();
  let assistantText = "";
  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
  try {
    const fetcher = options.fetchImpl || fetch;
    await verifyOllamaModel(config, fetcher, controller.signal);
    const response = await fetcher(config.baseUrl + "/chat/completions", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ model: config.modelId, messages, max_tokens: config.maxTokens, stream: true, temperature: 0.2 }),
      signal: controller.signal,
    });
    if (!response.ok || !response.body) throw new BuddyLocalModelError("local_model_stream_unavailable", "Local model endpoint did not provide a streaming response.");
    reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finished = false;
    while (!finished) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      if (buffer.length > 2_000_000 || assistantText.length > 1_000_000) {
        throw new BuddyLocalModelError("local_model_stream_too_large", "Local model stream exceeded the configured response limit.");
      }
      const events = buffer.split(/\r?\n\r?\n/);
      buffer = events.pop() || "";
      for (const event of events) {
        const line = event.split(/\r?\n/).find((part) => part.startsWith("data:"));
        if (!line) continue;
        const data = line.slice(5).trim();
        if (data === "[DONE]") { finished = true; break; }
        let payload: any;
        try { payload = JSON.parse(data); } catch { continue; }
        const delta = payload.choices?.[0]?.delta?.content;
        if (typeof delta === "string" && delta) {
          assistantText += delta;
          if (assistantText.length > 1_000_000) throw new BuddyLocalModelError("local_model_stream_too_large", "Local model stream exceeded the configured response limit.");
          onDelta(delta);
        }
      }
    }
    if (!assistantText.trim()) throw new BuddyLocalModelError("local_model_stream_empty", "Local model stream completed without assistant text.");
    return {
      provider: "local_open_model",
      modelId: config.modelId,
      modelRevision: config.revision,
      content: assistantText,
      estimatedInputTokens,
      contextTokens: config.contextTokens,
      maxInputTokens: config.maxInputTokens,
      latencyMs: Math.round(performance.now() - started),
      providerApiCostUsd: null,
      billingNote: "Loopback inference; provider API billing is not incurred. Local compute/electricity cost is not measured.",
      credentialsEmitted: false,
    };
  } catch (error) {
    if (error instanceof BuddyLocalModelError) throw error;
    if (controller.signal.aborted) {
      throw new BuddyLocalModelError(options.signal?.aborted ? "request_cancelled" : "local_model_timeout", "Local model stream was cancelled or timed out.");
    }
    throw new BuddyLocalModelError("local_model_stream_failed", "Local model stream failed.");
  } finally {
    if (reader) await reader.cancel().catch(() => undefined);
    reader?.releaseLock();
    clearTimeout(timeout);
    options.signal?.removeEventListener("abort", abort);
  }
}
