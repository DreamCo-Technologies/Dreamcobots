import type { InsertBotProfile } from "@shared/schema";

export type BuddyBotSeedStorage = {
  getBotProfileBySlug(slug: string): Promise<{ id: number } | undefined>;
  createBotProfile(input: InsertBotProfile): Promise<unknown>;
  updateBotProfile(id: number, updates: Partial<InsertBotProfile>): Promise<unknown>;
};

export type BuddyBotSeedResult = "created" | "updated" | "updated_after_concurrent_insert";

function isUniqueConstraintViolation(error: unknown): boolean {
  return typeof error === "object" && error !== null
    && "code" in error && (error as { code?: unknown }).code === "23505";
}

/**
 * Idempotently applies Buddy's canonical seed profile.
 * A concurrent process may win the insert; in that case re-read and update the winner.
 */
export async function upsertBuddyBot(
  storage: BuddyBotSeedStorage,
  buddy: InsertBotProfile,
): Promise<BuddyBotSeedResult> {
  const updates: Partial<InsertBotProfile> = {
    systemPrompt: buddy.systemPrompt,
    capabilities: buddy.capabilities,
    description: buddy.description,
    traits: buddy.traits,
    tier: buddy.tier,
  };

  const existing = await storage.getBotProfileBySlug(buddy.slug);
  if (existing) {
    await storage.updateBotProfile(existing.id, updates);
    return "updated";
  }

  try {
    await storage.createBotProfile(buddy);
    return "created";
  } catch (error) {
    if (!isUniqueConstraintViolation(error)) throw error;
    const concurrentlyCreated = await storage.getBotProfileBySlug(buddy.slug);
    if (!concurrentlyCreated) throw error;
    await storage.updateBotProfile(concurrentlyCreated.id, updates);
    return "updated_after_concurrent_insert";
  }
}
