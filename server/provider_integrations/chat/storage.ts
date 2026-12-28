import { storage } from "../../storage";
import type { conversations, messages } from "@shared/schema";

export interface IChatStorage {
  getConversation(id: number, ownerId: string): Promise<typeof conversations.$inferSelect | undefined>;
  getAllConversations(ownerId: string): Promise<(typeof conversations.$inferSelect)[]>;
  createConversation(title: string, ownerId: string): Promise<typeof conversations.$inferSelect>;
  deleteConversation(id: number, ownerId: string): Promise<void>;
  getMessagesByConversation(conversationId: number, ownerId: string): Promise<(typeof messages.$inferSelect)[]>;
  createMessage(conversationId: number, ownerId: string, role: "user" | "assistant", content: string): Promise<typeof messages.$inferSelect>;
}

/** Keep the optional chat adapter on the same RLS-protected storage path as Buddy's primary API. */
export const chatStorage: IChatStorage = {
  getConversation: (id, ownerId) => storage.getConversation(id, ownerId),
  getAllConversations: (ownerId) => storage.listConversations(ownerId),
  createConversation: (title, ownerId) => storage.createConversation(title, ownerId),
  deleteConversation: (id, ownerId) => storage.deleteConversation(id, ownerId),
  getMessagesByConversation: (conversationId, ownerId) => storage.getMessages(conversationId, ownerId),
  createMessage: (conversationId, ownerId, role, content) =>
    storage.createMessage(conversationId, ownerId, role, content),
};
