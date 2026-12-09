import type { Express, Request, Response } from "express";
import type { ChatCompletionChunk } from "openai/resources/chat/completions";
import { createOpenAIProviderClient } from "../../openaiConfig";
import { getAuthenticatedOAuthIdentity, isSameOriginRequest } from "../../oauth-login";
import { chatStorage } from "./storage";

const openai = createOpenAIProviderClient();

function toPublicConversation<T extends { ownerId: string | null }>(conversation: T) {
  const { ownerId, ...publicConversation } = conversation;
  void ownerId;
  return publicConversation;
}

export function registerChatRoutes(app: Express): void {
  // This legacy router is currently not registered by the application. Keep it
  // owner-scoped so a future registration cannot restore global transcript access.
  app.get("/api/conversations", async (req: Request, res: Response) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    try {
      const conversations = await chatStorage.getAllConversations(identity.ownerId);
      res.setHeader("Cache-Control", "no-store");
      res.json(conversations.map(toPublicConversation));
    } catch (error) {
      console.error("Error fetching conversations:", error);
      res.status(500).json({ error: "Failed to fetch conversations" });
    }
  });

  app.get("/api/conversations/:id", async (req: Request, res: Response) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    try {
      const id = Number(req.params.id);
      const conversation = await chatStorage.getConversation(id, identity.ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      const messages = await chatStorage.getMessagesByConversation(id, identity.ownerId);
      res.setHeader("Cache-Control", "no-store");
      res.json({ ...toPublicConversation(conversation), messages });
    } catch (error) {
      console.error("Error fetching conversation:", error);
      res.status(500).json({ error: "Failed to fetch conversation" });
    }
  });

  app.post("/api/conversations", async (req: Request, res: Response) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required" });
    try {
      const { title } = req.body;
      const conversation = await chatStorage.createConversation(title || "New Chat", identity.ownerId);
      res.setHeader("Cache-Control", "no-store");
      res.status(201).json(toPublicConversation(conversation));
    } catch (error) {
      console.error("Error creating conversation:", error);
      res.status(500).json({ error: "Failed to create conversation" });
    }
  });

  app.delete("/api/conversations/:id", async (req: Request, res: Response) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required" });
    try {
      const id = Number(req.params.id);
      const conversation = await chatStorage.getConversation(id, identity.ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      await chatStorage.deleteConversation(id, identity.ownerId);
      res.status(204).send();
    } catch (error) {
      console.error("Error deleting conversation:", error);
      res.status(500).json({ error: "Failed to delete conversation" });
    }
  });

  app.post("/api/conversations/:id/messages", async (req: Request, res: Response) => {
    const identity = getAuthenticatedOAuthIdentity(req);
    if (!identity) return res.status(401).json({ error: "Authentication required" });
    if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required" });
    const conversationId = Number(req.params.id);
    try {
      const conversation = await chatStorage.getConversation(conversationId, identity.ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      const { content } = req.body;
      if (typeof content !== "string" || !content.trim()) {
        return res.status(400).json({ error: "Message content is required" });
      }

      await chatStorage.createMessage(conversationId, identity.ownerId, "user", content);
      const messages = await chatStorage.getMessagesByConversation(conversationId, identity.ownerId);
      const chatMessages = messages.map((m) => ({
        role: m.role as "user" | "assistant",
        content: m.content,
      }));

      const abortController = new AbortController();
      let disconnected = false;
      let completed = false;
      const abortOnDisconnect = () => {
        if (!completed) {
          disconnected = true;
          abortController.abort();
        }
      };
      res.on("close", abortOnDisconnect);

      let stream: AsyncIterable<ChatCompletionChunk>;
      try {
        stream = await openai.chat.completions.create({
          model: "gpt-5.1",
          messages: chatMessages,
          stream: true,
          max_completion_tokens: 2048,
        }, { signal: abortController.signal, timeout: 90_000 });
      } catch (error) {
        res.off("close", abortOnDisconnect);
        if (disconnected || res.destroyed) return;
        console.error("Error initializing legacy chat stream:", error);
        return res.status(502).json({ error: "Chat provider unavailable" });
      }

      if (disconnected || res.destroyed) {
        res.off("close", abortOnDisconnect);
        return;
      }

      res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
      res.setHeader("Cache-Control", "private, no-store, no-cache, no-transform");
      res.setHeader("Connection", "keep-alive");
      res.setHeader("X-Accel-Buffering", "no");

      let fullResponse = "";
      try {
        for await (const chunk of stream) {
          if (abortController.signal.aborted || res.destroyed) break;
          const delta = chunk.choices[0]?.delta?.content || "";
          if (delta) {
            fullResponse += delta;
            res.write(`data: ${JSON.stringify({ content: delta })}\n\n`);
          }
        }
        if (disconnected || abortController.signal.aborted || res.destroyed) return;
        await chatStorage.createMessage(conversationId, identity.ownerId, "assistant", fullResponse);
        completed = true;
        res.write(`data: ${JSON.stringify({ done: true })}\n\n`);
        res.end();
      } catch (error) {
        if (disconnected || abortController.signal.aborted || res.destroyed) return;
        console.error("Error consuming legacy chat stream:", error);
        completed = true;
        res.write(`data: ${JSON.stringify({ error: "Failed to send message" })}\n\n`);
        res.end();
      } finally {
        res.off("close", abortOnDisconnect);
      }
    } catch (error) {
      console.error("Error sending message:", error);
      if (res.headersSent && !res.destroyed) {
        res.write(`data: ${JSON.stringify({ error: "Failed to send message" })}\n\n`);
        res.end();
      } else if (!res.headersSent) {
        res.status(500).json({ error: "Failed to send message" });
      }
    }
  });
}
