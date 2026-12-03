import { db } from "../../db";
import { conversations, messages } from "@shared/schema";
import { and, desc, eq, count } from "drizzle-orm";

export interface IChatStorage {
  getConversation(id: number, ownerId: string): Promise<typeof conversations.$inferSelect | undefined>;
  getAllConversations(ownerId: string): Promise<(typeof conversations.$inferSelect)[]>;
  createConversation(title: string, ownerId: string): Promise<typeof conversations.$inferSelect>;
  deleteConversation(id: number, ownerId: string): Promise<void>;
  getMessagesByConversation(conversationId: number, ownerId: string): Promise<(typeof messages.$inferSelect)[]>;
  createMessage(conversationId: number, ownerId: string, role: string, content: string): Promise<typeof messages.$inferSelect>;
  countConversations(): Promise<number>;
}

export const chatStorage: IChatStorage = {
  async getConversation(id: number, ownerId: string) {
    const [conversation] = await db.select().from(conversations)
      .where(and(eq(conversations.id, id), eq(conversations.ownerId, ownerId)));
    return conversation;
  },

  async getAllConversations(ownerId: string) {
    return db.select().from(conversations)
      .where(eq(conversations.ownerId, ownerId))
      .orderBy(desc(conversations.createdAt));
  },

  async createConversation(title: string, ownerId: string) {
    const [conversation] = await db.insert(conversations).values({ title, ownerId }).returning();
    return conversation;
  },

  async deleteConversation(id: number, ownerId: string) {
    await db.delete(conversations)
      .where(and(eq(conversations.id, id), eq(conversations.ownerId, ownerId)));
  },

  async getMessagesByConversation(conversationId: number, ownerId: string) {
    return db.select({
      id: messages.id,
      conversationId: messages.conversationId,
      role: messages.role,
      content: messages.content,
      createdAt: messages.createdAt,
    }).from(messages)
      .innerJoin(conversations, eq(messages.conversationId, conversations.id))
      .where(and(eq(messages.conversationId, conversationId), eq(conversations.ownerId, ownerId)))
      .orderBy(messages.createdAt);
  },

  async createMessage(conversationId: number, ownerId: string, role: string, content: string) {
    const [owned] = await db.select({ id: conversations.id }).from(conversations)
      .where(and(eq(conversations.id, conversationId), eq(conversations.ownerId, ownerId)));
    if (!owned) throw new Error("Conversation not found");
    const [message] = await db.insert(messages).values({ conversationId, role, content }).returning();
    return message;
  },

  async countConversations() {
    const [result] = await db.select({ total: count() }).from(conversations);
    return Number(result?.total ?? 0);
  },
};
