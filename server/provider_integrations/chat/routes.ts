import type { Express, Request, Response } from "express";
import { createOpenAIProviderClient } from "../../openaiConfig";
import { chatStorage } from "./storage";
import { getAuthenticatedOAuthIdentity } from "../../oauth-login";

const openai = createOpenAIProviderClient();

function requireOwner(req: Request, res: Response): string | undefined {
  const identity = getAuthenticatedOAuthIdentity(req);
  if (!identity) {
    res.status(401).json({ error: "Verified Google or Apple sign-in is required." });
    return undefined;
  }
  return identity.ownerId;
}

export function registerChatRoutes(app: Express): void {
  // Get all conversations
  app.get("/api/conversations", async (req: Request, res: Response) => {
    try {
      const ownerId = requireOwner(req, res);
      if (!ownerId) return;
      const conversations = await chatStorage.getAllConversations(ownerId);
      res.setHeader("Cache-Control", "no-store");
      res.json(conversations.map(({ ownerId: _ownerId, ...conversation }) => conversation));
    } catch (error) {
      console.error("Error fetching conversations:", error);
      res.status(500).json({ error: "Failed to fetch conversations" });
    }
  });

  // Get single conversation with messages
  app.get("/api/conversations/:id", async (req: Request, res: Response) => {
    try {
      const ownerId = requireOwner(req, res);
      if (!ownerId) return;
      const id = parseInt(req.params.id as string);
      const conversation = await chatStorage.getConversation(id, ownerId);
      if (!conversation) {
        return res.status(404).json({ error: "Conversation not found" });
      }
      const messages = await chatStorage.getMessagesByConversation(id, ownerId);
      const { ownerId: _ownerId, ...publicConversation } = conversation;
      res.setHeader("Cache-Control", "no-store");
      res.json({ ...publicConversation, messages });
    } catch (error) {
      console.error("Error fetching conversation:", error);
      res.status(500).json({ error: "Failed to fetch conversation" });
    }
  });

  // Create new conversation
  app.post("/api/conversations", async (req: Request, res: Response) => {
    try {
      const ownerId = requireOwner(req, res);
      if (!ownerId) return;
      const { title } = req.body;
      const conversation = await chatStorage.createConversation(title || "New Chat", ownerId);
      const { ownerId: _ownerId, ...publicConversation } = conversation;
      res.setHeader("Cache-Control", "no-store");
      res.status(201).json(publicConversation);
    } catch (error) {
      console.error("Error creating conversation:", error);
      res.status(500).json({ error: "Failed to create conversation" });
    }
  });

  // Delete conversation
  app.delete("/api/conversations/:id", async (req: Request, res: Response) => {
    try {
      const ownerId = requireOwner(req, res);
      if (!ownerId) return;
      const id = parseInt(req.params.id as string);
      const conversation = await chatStorage.getConversation(id, ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      await chatStorage.deleteConversation(id, ownerId);
      res.status(204).send();
    } catch (error) {
      console.error("Error deleting conversation:", error);
      res.status(500).json({ error: "Failed to delete conversation" });
    }
  });

  // Send message and get AI response (streaming)
  app.post("/api/conversations/:id/messages", async (req: Request, res: Response) => {
    try {
      const ownerId = requireOwner(req, res);
      if (!ownerId) return;
      const conversationId = parseInt(req.params.id as string);
      const conversation = await chatStorage.getConversation(conversationId, ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });
      const { content } = req.body;

      // Save user message
      await chatStorage.createMessage(conversationId, ownerId, "user", content);

      // Get conversation history for context
      const messages = await chatStorage.getMessagesByConversation(conversationId, ownerId);
      const chatMessages = messages.map((m) => ({
        role: m.role as "user" | "assistant",
        content: m.content,
      }));

      // Set up SSE
      res.setHeader("Content-Type", "text/event-stream");
      res.setHeader("Cache-Control", "no-cache");
      res.setHeader("Connection", "keep-alive");

      // Stream response from OpenAI
      const stream = await openai.chat.completions.create({
        model: "gpt-5.1",
        messages: chatMessages,
        stream: true,
        max_completion_tokens: 2048,
      });

      let fullResponse = "";

      for await (const chunk of stream) {
        const content = chunk.choices[0]?.delta?.content || "";
        if (content) {
          fullResponse += content;
          res.write(`data: ${JSON.stringify({ content })}\n\n`);
        }
      }

      // Save assistant message
      await chatStorage.createMessage(conversationId, ownerId, "assistant", fullResponse);

      res.write(`data: ${JSON.stringify({ done: true })}\n\n`);
      res.end();
    } catch (error) {
      console.error("Error sending message:", error);
      // Check if headers already sent (SSE streaming started)
      if (res.headersSent) {
        res.write(`data: ${JSON.stringify({ error: "Failed to send message" })}\n\n`);
        res.end();
      } else {
        res.status(500).json({ error: "Failed to send message" });
      }
    }
  });
}
