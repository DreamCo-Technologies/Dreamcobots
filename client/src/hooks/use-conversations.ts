import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, buildUrl, streams } from "@shared/routes";
import type {
  CreateConversationRequest,
  CreateMessageRequest,
  Message,
} from "@shared/schema";
import { z } from "zod";
import { handleConversationUnauthorized } from "@/lib/conversation-auth";

function parseWithLogging<T>(schema: z.ZodSchema<T>, data: unknown, label: string): T {
  const result = schema.safeParse(data);
  if (!result.success) {
    console.error(`[Zod] ${label} validation failed:`, result.error.format());
    throw result.error;
  }
  return result.data;
}

async function waitForConversationTurn(opts: {
  conversationId: number;
  turnId: number;
  signal?: AbortSignal;
  /** Waiting for someone else's turn: any finished turn frees the conversation. */
  untilSettled?: boolean;
}) {
  const deadline = Date.now() + 120_000;
  const url = buildUrl(api.conversations.turnStatus.path, { id: opts.conversationId, turnId: opts.turnId });
  while (Date.now() < deadline) {
    if (opts.signal?.aborted) throw new DOMException("Turn status polling aborted", "AbortError");
    const response = await fetch(url, { credentials: "include", signal: opts.signal });
    if (handleConversationUnauthorized(url, response)) throw new Error("Sign-in required.");
    if (!response.ok) throw new Error("Unable to retrieve conversation turn status");
    const result = await response.json() as { turn: { status: string; errorCode?: string | null }; userMessage: Message | null; assistantMessage: Message | null };
    if (result.turn.status === "completed" && result.userMessage && result.assistantMessage) return result;
    if (result.turn.status === "failed" || result.turn.status === "cancelled") {
      if (opts.untilSettled) return result;
      throw new Error("Turn " + result.turn.status + ": " + (result.turn.errorCode ?? "retry this message"));
    }
    await new Promise<void>((resolve, reject) => {
      const onAbort = () => {
        clearTimeout(timer);
        opts.signal?.removeEventListener("abort", onAbort);
        reject(new DOMException("Turn status polling aborted", "AbortError"));
      };
      const timer = setTimeout(() => {
        opts.signal?.removeEventListener("abort", onAbort);
        resolve();
      }, 1000);
      opts.signal?.addEventListener("abort", onAbort, { once: true });
    });
  }
  throw new Error("Turn is still processing. Retry with the same idempotency key to retrieve its status.");
}
/** The chat list sits in the menu of every page, so a visitor gets `null` instead of being sent away. */
export function useConversations() {
  return useQuery({
    queryKey: [api.conversations.list.path],
    queryFn: async () => {
      const res = await fetch(api.conversations.list.path, { credentials: "include" });
      if (res.status === 401) return null;
      if (!res.ok) throw new Error("Failed to fetch conversations");
      return parseWithLogging(api.conversations.list.responses[200], await res.json(), "conversations.list");
    },
  });
}

export function useConversation(id?: number) {
  return useQuery({
    enabled: typeof id === "number" && Number.isFinite(id),
    queryKey: [api.conversations.get.path, id ?? -1],
    queryFn: async () => {
      const url = buildUrl(api.conversations.get.path, { id: id as number });
      const res = await fetch(url, { credentials: "include" });
      if (handleConversationUnauthorized(url, res)) throw new Error("Sign-in required.");
      if (res.status === 404) return null;
      if (!res.ok) throw new Error("Failed to fetch conversation");
      return parseWithLogging(api.conversations.get.responses[200], await res.json(), "conversations.get");
    },
  });
}

export function useCreateConversation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (data?: CreateConversationRequest) => {
      const validated = api.conversations.create.input.parse(data ?? {});
      const res = await fetch(api.conversations.create.path, {
        method: api.conversations.create.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(validated),
        credentials: "include",
      });
      if (handleConversationUnauthorized(api.conversations.create.path, res)) throw new Error("Sign-in required.");

      if (!res.ok) {
        if (res.status === 400) {
          const err = parseWithLogging(api.conversations.create.responses[400], await res.json(), "conversations.create[400]");
          throw new Error(err.message);
        }
        throw new Error("Failed to create conversation");
      }
      return parseWithLogging(api.conversations.create.responses[201], await res.json(), "conversations.create[201]");
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: [api.conversations.list.path] });
    },
  });
}

export function useDeleteConversation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      const url = buildUrl(api.conversations.delete.path, { id });
      const res = await fetch(url, {
        method: api.conversations.delete.method,
        credentials: "include",
      });
      if (handleConversationUnauthorized(url, res)) throw new Error("Sign-in required.");
      if (!res.ok) {
        if (res.status === 404) {
          const err = parseWithLogging(api.conversations.delete.responses[404], await res.json(), "conversations.delete[404]");
          throw new Error(err.message);
        }
        throw new Error("Failed to delete conversation");
      }
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: [api.conversations.list.path] });
    },
  });
}

export function useCreateMessage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ conversationId, data, idempotencyKey }: { conversationId: number; data: CreateMessageRequest; idempotencyKey?: string }) => {
      const url = buildUrl(api.conversations.createMessage.path, { id: conversationId });
      const validated = api.conversations.createMessage.input.parse({
        content: data.content,
        botSlug: data.botSlug,
      });

      const requestKey = idempotencyKey ?? crypto.randomUUID();
      let res: Response | undefined;
      for (let attempt = 0; attempt < 4; attempt++) {
        res = await fetch(url, {
          method: api.conversations.createMessage.method,
          headers: { "Content-Type": "application/json", "Idempotency-Key": requestKey },
          body: JSON.stringify(validated),
          credentials: "include",
        });
        if (handleConversationUnauthorized(url, res)) throw new Error("Sign-in required.");
        if (res.status !== 409) break;
        const conflict = await res.json().catch(() => ({})) as { code?: string; turnId?: number; message?: string };
        if (conflict.code !== "conversation_turn_in_progress" || typeof conflict.turnId !== "number") {
          throw new Error(conflict.message ?? "Conversation turn conflict");
        }
        if (attempt === 3) throw new Error("Another conversation turn is still processing. Retry this message shortly.");
        await waitForConversationTurn({ conversationId, turnId: conflict.turnId, untilSettled: true });
      }
      if (!res) throw new Error("Unable to submit conversation turn");

      if (res.status === 202) {
        const pending = await res.json() as { turnId: number };
        const completed = await waitForConversationTurn({ conversationId, turnId: pending.turnId });
        return { message: completed.userMessage, assistantMessage: completed.assistantMessage, turnId: pending.turnId };
      }

      if (!res.ok) {
        if (res.status === 400) {
          const err = parseWithLogging(api.conversations.createMessage.responses[400], await res.json(), "conversations.createMessage[400]");
          throw new Error(err.message);
        }
        if (res.status === 404) {
          const err = parseWithLogging(api.conversations.createMessage.responses[404], await res.json(), "conversations.createMessage[404]");
          throw new Error(err.message);
        }
        throw new Error("Failed to send message");
      }

      const json = await res.json();
      const schema = res.status === 200
        ? api.conversations.createMessage.responses[200]
        : api.conversations.createMessage.responses[201];
      return parseWithLogging(schema, json, "conversations.createMessage[result]");
    },
    onSuccess: async (_data, vars) => {
      await qc.invalidateQueries({ queryKey: [api.conversations.get.path, vars.conversationId] });
      await qc.invalidateQueries({ queryKey: [api.conversations.list.path] });
    },
  });
}

/**
 * Streaming: POST /api/conversations/:id/stream => SSE
 * Client-side helper (NOT a React hook) you can call from pages.
 */
export async function streamAssistantReply(opts: {
  conversationId: number;
  input: z.infer<typeof api.conversations.stream.input>;
  onEvent: (chunk: z.infer<typeof streams.chat.chunk>) => void;
  signal?: AbortSignal;
  idempotencyKey?: string;
  busyRetryCount?: number;
}) {
  const idempotencyKey = opts.idempotencyKey ?? crypto.randomUUID();
  const url = buildUrl(api.conversations.stream.path, { id: opts.conversationId });
  const validated = api.conversations.stream.input.parse(opts.input);

  const res = await fetch(url, {
    method: api.conversations.stream.method,
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": idempotencyKey,
    },
    body: JSON.stringify(validated),
    credentials: "include",
    signal: opts.signal,
  });
  if (handleConversationUnauthorized(url, res)) throw new Error("Sign-in required.");

  if (res.status === 409) {
    const conflict = await res.json().catch(() => ({})) as { code?: string; turnId?: number; message?: string };
    if (conflict.code === "conversation_turn_in_progress" && typeof conflict.turnId === "number") {
      const retryCount = opts.busyRetryCount ?? 0;
      if (retryCount >= 3) throw new Error("Another conversation turn is still processing. Retry this message shortly.");
      await waitForConversationTurn({
        conversationId: opts.conversationId,
        turnId: conflict.turnId,
        signal: opts.signal,
        untilSettled: true,
      });
      return streamAssistantReply({ ...opts, idempotencyKey, busyRetryCount: retryCount + 1 });
    }
    throw new Error(conflict.message ?? "Conversation turn conflict");
  }

  if (res.status === 202) {
    const pending = await res.json() as { turnId: number };
    const completed = await waitForConversationTurn({
      conversationId: opts.conversationId,
      turnId: pending.turnId,
      signal: opts.signal,
    });
    opts.onEvent({
      type: "done",
      conversationId: opts.conversationId,
      messageId: completed.assistantMessage!.id,
      turnId: pending.turnId,
    });
    return;
  }

  if (!res.ok) {
    if (res.status === 400) {
      const err = parseWithLogging(api.conversations.stream.responses[400], await res.json(), "conversations.stream[400]");
      throw new Error(err.message);
    }
    if (res.status === 404) {
      const err = parseWithLogging(api.conversations.stream.responses[404], await res.json(), "conversations.stream[404]");
      throw new Error(err.message);
    }
    throw new Error("Failed to start stream");
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error("Streaming not supported (no reader)");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const part of parts) {
      const lines = part.split("\n");
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        const payload = line.slice(5).trim();
        if (!payload) continue;

        let evt: z.infer<typeof streams.chat.chunk>;
        try {
          const raw = JSON.parse(payload);
          evt = parseWithLogging(streams.chat.chunk, raw, "streams.chat.chunk");
        } catch (e) {
          console.error("[SSE] failed to parse chunk:", e);
          continue;
        }
        opts.onEvent(evt);
        if (evt.type === "error") throw new Error(evt.error ?? "Stream failed");
      }
    }
  }
}
