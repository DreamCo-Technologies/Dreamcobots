import express, { type Express, type NextFunction, type Request, type Response } from "express";
import type { ChatCompletionChunk } from "openai/resources/chat/completions";
import { getAuthenticatedOAuthIdentity, isSameOriginRequest } from "../../oauth-login";
import { chatStorage } from "../chat/storage";
import { openai, speechToText, ensureCompatibleFormat } from "./client";

// Body parser with 50MB limit for audio payloads. Authentication runs before parsing.
const audioBodyParser = express.json({ limit: "50mb" });

function requireConversationOwner(req: Request, res: Response, next: NextFunction) {
  const identity = getAuthenticatedOAuthIdentity(req);
  if (!identity) return res.status(401).json({ error: "Authentication required" });
  if (!isSameOriginRequest(req)) return res.status(403).json({ error: "Same-origin request required" });
  res.locals.conversationOwnerId = identity.ownerId;
  next();
}

export function registerAudioRoutes(app: Express): void {
  app.post("/api/conversations/:id/voice", requireConversationOwner, audioBodyParser, async (req: Request, res: Response) => {
    const ownerId = res.locals.conversationOwnerId as string;
    const conversationId = Number(req.params.id);

    try {
      const conversation = await chatStorage.getConversation(conversationId, ownerId);
      if (!conversation) return res.status(404).json({ error: "Conversation not found" });

      const { audio, voice = "alloy" } = req.body;
      if (typeof audio !== "string" || !audio) {
        return res.status(400).json({ error: "Audio data (base64) is required" });
      }

      // Convert and transcribe only after authenticating and verifying ownership.
      const rawBuffer = Buffer.from(audio, "base64");
      const { buffer: audioBuffer, format: inputFormat } = await ensureCompatibleFormat(rawBuffer);
      const userTranscript = await speechToText(audioBuffer, inputFormat);
      await chatStorage.createMessage(conversationId, ownerId, "user", userTranscript);

      const existingMessages = await chatStorage.getMessagesByConversation(conversationId, ownerId);
      const chatHistory = existingMessages.map((m) => ({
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
          model: "gpt-audio",
          modalities: ["text", "audio"],
          audio: { voice, format: "pcm16" },
          messages: chatHistory,
          stream: true,
        }, { signal: abortController.signal, timeout: 90_000 });
      } catch (error) {
        res.off("close", abortOnDisconnect);
        if (disconnected || res.destroyed) return;
        console.error("Error initializing voice provider stream:", error);
        return res.status(502).json({ error: "Voice provider unavailable" });
      }

      if (disconnected || res.destroyed) {
        res.off("close", abortOnDisconnect);
        return;
      }

      res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
      res.setHeader("Cache-Control", "no-cache, no-transform");
      res.setHeader("Connection", "keep-alive");
      res.setHeader("X-Accel-Buffering", "no");
      res.write(`data: ${JSON.stringify({ type: "user_transcript", data: userTranscript })}\n\n`);

      let assistantTranscript = "";
      try {
        for await (const chunk of stream) {
          if (abortController.signal.aborted || res.destroyed) break;
          const delta = chunk.choices?.[0]?.delta as any;
          if (!delta) continue;

          if (delta?.audio?.transcript) {
            assistantTranscript += delta.audio.transcript;
            res.write(`data: ${JSON.stringify({ type: "transcript", data: delta.audio.transcript })}\n\n`);
          }
          if (delta?.audio?.data) {
            res.write(`data: ${JSON.stringify({ type: "audio", data: delta.audio.data })}\n\n`);
          }
        }

        if (disconnected || abortController.signal.aborted || res.destroyed) return;
        await chatStorage.createMessage(conversationId, ownerId, "assistant", assistantTranscript);
        completed = true;
        res.write(`data: ${JSON.stringify({ type: "done", transcript: assistantTranscript })}\n\n`);
        res.end();
      } catch (error) {
        if (disconnected || abortController.signal.aborted || res.destroyed) return;
        console.error("Error consuming voice provider stream:", error);
        completed = true;
        res.write(`data: ${JSON.stringify({ type: "error", error: "Failed to process voice message" })}\n\n`);
        res.end();
      } finally {
        res.off("close", abortOnDisconnect);
      }
    } catch (error) {
      console.error("Error processing voice message:", error);
      if (res.headersSent && !res.destroyed) {
        res.write(`data: ${JSON.stringify({ type: "error", error: "Failed to process voice message" })}\n\n`);
        res.end();
      } else if (!res.headersSent) {
        res.status(500).json({ error: "Failed to process voice message" });
      }
    }
  });
}
