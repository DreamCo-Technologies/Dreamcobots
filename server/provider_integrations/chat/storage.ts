import { storage } from "../../storage";
import { conversations, messages } from "@shared/schema";

/**
 * Compatibility adapter for the optional chat integration. All persistence is
 * delegated to the single owner-scoped storage implementation.
 */
export interface IChatStorage {
  getConversation(id: number, ownerId: string): Promise<typeof conversations.$inferSelect | undefined>;
  getAllConversations(ownerId: string): Promise<(typeof conversations.$inferSelect)[]>;
  createConversation(ownerId: string, title: string): Promise<typeof conversations.$inferSelect>;
  deleteConversation(id: number, ownerId: string): Promise<void>;
  getMessagesByConversation(conversationId: number, ownerId: string): Promise<(typeof messages.$inferSelect)[]>;
  createMessage(conversationId: number, ownerId: string, role: "user" | "assistant", content: string): Promise<typeof messages.$inferSelect>;
}

export const chatStorage: IChatStorage = {
  getConversation: (id, ownerId) => storage.getConversation(id, ownerId),
  getAllConversations: (ownerId) => storage.listConversations(ownerId),
  createConversation: (ownerId, title) => storage.createConversation(ownerId, title),
  deleteConversation: (id, ownerId) => storage.deleteConversation(id, ownerId),
  getMessagesByConversation: (conversationId, ownerId) => storage.getMessages(ownerId, conversationId),
  createMessage: (conversationId, ownerId, role, content) =>
    storage.createMessage(ownerId, conversationId, role, content),
};
