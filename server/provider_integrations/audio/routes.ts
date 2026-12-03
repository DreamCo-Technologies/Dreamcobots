import express, { type Express, type Request, type Response } from "express";
import { rateLimit } from "express-rate-limit";
import { getAuthenticatedOAuthIdentity } from "../../oauth-login";
import { chatStorage } from "../chat/storage";
import { openai, speechToText, ensureCompatibleFormat } from "./client";

// The route-level parser is retained after the owner guard; the server-wide JSON parser also applies its configured limit.
const audioBodyParser = express.json({ limit: "50mb" });
const audioRateLimit = rateLimit({
  windowMs: 60_000,
  limit: 12,
  standardHeaders: "draft-8",
  legacyHeaders: false,
});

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

export function registerAudioRoutes(app: Express): void {
  app.post(
    "/api/conversations/:id/voice",
    audioRateLimit,
    (req: Request, res: Response, next) => {
      const identity = getAuthenticatedOAuthIdentity(req);
      if (!identity) return res.status(401).json({ error: "Verified Google or Apple sign-in is required." });
      if (!sameOrigin(req)) return res.status(403).json({ error: "Same-origin request required." });
      res.locals.conversationOwnerId = identity.ownerId;
      next();
    },
    audioBodyParser,
    async (req: Request, res: Response) => {
      try {
        const ownerId = res.locals.conversationOwnerId as string;
        const conversationId = Number(req.params.id);
        if (!Number.isSafeInteger(conversationId) || conversationId < 1) {
          return res.status(404).json({ error: "Conversation not found" });
        }
        const conversation = await chatStorage.getConversation(conversationId, ownerId);
        if (!conversation) return res.status(404).json({ error: "Conversation not found" });

        const { audio, voice = "alloy" } = req.body ?? {};
        if (typeof audio !== "string" || audio.length === 0 || audio.length > 12_000_000 || !/^[A-Za-z0-9+/]+={0,2}$/.test(audio)) {
          return res.status(400).json({ error: "Audio must be valid base64 data within the supported size limit." });
        }
        const selectedVoice = typeof voice === "string" && /^[a-z0-9_-]{1,32}$/i.test(voice) ? voice : "alloy";

        const rawBuffer = Buffer.from(audio, "base64");
        const { buffer: audioBuffer, format: inputFormat } = await ensureCompatibleFormat(rawBuffer);
        const userTranscript = await speechToText(audioBuffer, inputFormat);

        await chatStorage.createMessage(conversationId, ownerId, "user", userTranscript);
        const existingMessages = await chatStorage.getMessagesByConversation(conversationId, ownerId);
        const chatHistory = existingMessages.map((message) => ({
          role: message.role as "user" | "assistant",
          content: message.content,
        }));

        res.setHeader("Content-Type", "text/event-stream");
        res.setHeader("Cache-Control", "no-cache, no-store, private");
        res.setHeader("Connection", "keep-alive");
        res.write(`data: ${JSON.stringify({ type: "user_transcript", data: userTranscript })}\n\n`);

        const stream = await openai.chat.completions.create({
          model: "gpt-audio",
          modalities: ["text", "audio"],
          audio: { voice: selectedVoice, format: "pcm16" },
          messages: chatHistory,
          stream: true,
        });

        let assistantTranscript = "";
        for await (const chunk of stream) {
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

        await chatStorage.createMessage(conversationId, ownerId, "assistant", assistantTranscript);
        res.write(`data: ${JSON.stringify({ type: "done", transcript: assistantTranscript })}\n\n`);
        res.end();
      } catch (error) {
        console.error("Error processing voice message:", error);
        if (res.headersSent) {
          res.write(`data: ${JSON.stringify({ type: "error", error: "Failed to process voice message" })}\n\n`);
          res.end();
        } else {
          res.status(500).json({ error: "Failed to process voice message" });
        }
      }
    },
  );
}
