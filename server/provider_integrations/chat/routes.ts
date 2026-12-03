import type { Express, Request, Response } from "express";
import { rateLimit } from "express-rate-limit";
import { createOpenAIProviderClient } from "../../openaiConfig";
import { getAuthenticatedOAuthIdentity } from "../../oauth-login";
import { chatStorage } from "./storage";

const openai = createOpenAIProviderClient();
const chatRateLimit = rateLimit({
  windowMs: 60_000,
  limit: 60,
  standardHeaders: "draft-8",
  legacyHeaders: false,
});

function chatIdentity(req: Request, res: Response) {
  const identity = getAuthenticatedOAuthIdentity(req);
  if (!identity) {
    res.status(401).json({ error: "Verified Google or Apple sign-in is required." });
    return undefined;
  }
  return identity;
}

function sameOrigin(req: Request) {
  const origin = req.get("origin");
  const host = req.get("host");
  if (!origin || !host) return false;
  try {
    return new URL(origin).host.toLowerCase() === host.toLowerCase();
  } catch {
    return false;
  }
}

function publicConversation<T extends { ownerId: string }>(conversation: T) {
  const { ownerId, ...publicRecord } = conversation;
  void ownerId;
  return publicRecord;
}

export function registerChatRoutes(app: Express): void {
  app.get("/api/conversations", chatRateLimit, async (req: Request, res: Response) => {
    const identity = chatIdentity(req, res);
    if (!identity) return;
    try {
      res.setHeader("Cache-Control", "no-store");
      const conversations = await chatStorage.getAllConversations(identity.ownerId);
      res.json(conversations.map(publicConversation));
    } catch (error) {
      console.error("Error fetching conversations:", error);
      res.status(500).json({ error: "Failed to fetch conversations" });
    }
  });

  app.get("/api/conversations/:id", chatRateLimit, async (req: Request, res: Response) => {
    const identity = chatIdentity(req, res);
    if (!identity) return;
    try {
      const id = Number(req.params.id);
      if (!Number.isSafeInteger(id) || id < 1) return res.status(404).json({ error: "Conversation not found" });
      const conversation = await chatStorage.getConversation(id, identity.ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      const messages = await chatStorage.getMessagesByConversation(id, identity.ownerId);
      res.setHeader("Cache-Control", "no-store");
      res.json({ ...publicConversation(conversation), messages });
    } catch (error) {
      console.error("Error fetching conversation:", error);
      res.status(500).json({ error: "Failed to fetch conversation" });
    }
  });

  app.post("/api/conversations", chatRateLimit, async (req: Request, res: Response) => {
    const identity = chatIdentity(req, res);
    if (!identity) return;
    if (!sameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const title = typeof req.body?.title === "string" ? req.body.title.trim().slice(0, 140) : "";
      const conversation = await chatStorage.createConversation(identity.ownerId, title || "New Chat");
      res.setHeader("Cache-Control", "no-store");
      res.status(201).json(publicConversation(conversation));
    } catch (error) {
      console.error("Error creating conversation:", error);
      res.status(500).json({ error: "Failed to create conversation" });
    }
  });

  app.delete("/api/conversations/:id", chatRateLimit, async (req: Request, res: Response) => {
    const identity = chatIdentity(req, res);
    if (!identity) return;
    if (!sameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const id = Number(req.params.id);
      if (!Number.isSafeInteger(id) || id < 1) return res.status(404).json({ error: "Conversation not found" });
      const conversation = await chatStorage.getConversation(id, identity.ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      await chatStorage.deleteConversation(id, identity.ownerId);
      res.status(204).send();
    } catch (error) {
      console.error("Error deleting conversation:", error);
      res.status(500).json({ error: "Failed to delete conversation" });
    }
  });

  app.post("/api/conversations/:id/messages", chatRateLimit, async (req: Request, res: Response) => {
    const identity = chatIdentity(req, res);
    if (!identity) return;
    if (!sameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
    try {
      const conversationId = Number(req.params.id);
      if (!Number.isSafeInteger(conversationId) || conversationId < 1) {
        return res.status(404).json({ error: "Conversation not found" });
      }
      const conversation = await chatStorage.getConversation(conversationId, identity.ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      const content = typeof req.body?.content === "string" ? req.body.content.trim() : "";
      if (!content || content.length > 8000) return res.status(400).json({ error: "Message content must be 1–8000 characters." });

      const userMessage = await chatStorage.createMessage(conversationId, identity.ownerId, "user", content);
      const history = await chatStorage.getMessagesByConversation(conversationId, identity.ownerId);
      const chatMessages = history.map((message) => ({
        role: message.role as "user" | "assistant",
        content: message.content,
      }));

      res.setHeader("Content-Type", "text/event-stream");
      res.setHeader("Cache-Control", "no-cache, no-store, private");
      res.setHeader("Connection", "keep-alive");

      const stream = await openai.chat.completions.create({
        model: "gpt-5.1",
        messages: chatMessages,
        stream: true,
        max_completion_tokens: 2048,
      });

      let fullResponse = "";
      for await (const chunk of stream) {
        const delta = chunk.choices[0]?.delta?.content || "";
        if (delta) {
          fullResponse += delta;
          res.write(`data: ${JSON.stringify({ content: delta })}\n\n`);
        }
      }

      await chatStorage.createMessage(conversationId, identity.ownerId, "assistant", fullResponse);
      res.write(`data: ${JSON.stringify({ done: true, messageId: userMessage.id })}\n\n`);
      res.end();
    } catch (error) {
      console.error("Error sending message:", error);
      if (res.headersSent) {
        res.write(`data: ${JSON.stringify({ error: "Failed to send message" })}\n\n`);
        res.end();
      } else {
        res.status(500).json({ error: "Failed to send message" });
      }
    }
  });
}
