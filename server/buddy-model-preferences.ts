import { eq, sql } from "drizzle-orm";
import { z } from "zod";
import { db } from "./db";
import { buddyModelPreferences as preferencesTable } from "@shared/schema";
import { MODEL_BENCHMARK_TARGETS } from "@shared/model-benchmark-targets";

const ownerIdSchema = z.string().regex(/^oauth_[a-f0-9]{48}$/);
export const buddyModelPreferencesSchema = z.object({
  strategy: z.enum(["auto", "open_source", "open_weight", "frontier", "buddy", "custom", "council"]).default("auto"),
  preferredProviders: z.array(z.string().trim().min(1).max(80)).max(12).default([]),
  exactModelId: z.string().trim().max(180).default(""),
  preferredTier: z.enum(["free", "premium", "any"]).default("free"),
  priorities: z.object({
    quality: z.number().min(0).max(1).default(0.7),
    cost: z.number().min(0).max(1).default(0.9),
    latency: z.number().min(0).max(1).default(0.5),
    privacy: z.number().min(0).max(1).default(0.8),
  }).strict().default({ quality: 0.7, cost: 0.9, latency: 0.5, privacy: 0.8 }),
  minimumQuality: z.number().min(0).max(1).default(0.85),
  maximumCostUsd: z.number().min(0).max(100).default(0),
  maxCandidates: z.number().int().min(1).max(20).default(5),
  allowDiscovery: z.boolean().default(false),
}).strict().superRefine((value, context) => {
  const curatedTargets = MODEL_BENCHMARK_TARGETS.filter((target) => !target.discoveryTarget);
  const knownProviders = new Set(MODEL_BENCHMARK_TARGETS.map((target) => target.provider.toLowerCase()));
  if (value.strategy === "custom" && !value.exactModelId && value.preferredProviders.length === 0) {
    context.addIssue({
      code: z.ZodIssueCode.custom,
      path: ["exactModelId"],
      message: "custom_route_requires_exact_model_or_provider",
    });
  }
  if (value.strategy === "custom" && value.exactModelId
    && !curatedTargets.some((target) => target.exactModelId?.toLowerCase() === value.exactModelId.toLowerCase())) {
    context.addIssue({
      code: z.ZodIssueCode.custom,
      path: ["exactModelId"],
      message: "custom_model_must_match_a_catalogued_exact_model",
    });
  }
  {
    value.preferredProviders.forEach((provider, index) => {
      if (!knownProviders.has(provider.toLowerCase())) {
        context.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["preferredProviders", index],
          message: "custom_provider_must_match_a_catalogued_provider",
        });
      }
    });
  }
});

export type BuddyModelPreferences = z.infer<typeof buddyModelPreferencesSchema>;

/** The legacy chat route only supports its untouched default OpenAI configuration.
 * Any saved customization must fail closed until a matching dispatch adapter is registered.
 */
export function isLegacyBuddyChatDefault(preferences: BuddyModelPreferences): boolean {
  return preferences.strategy === "auto"
    && preferences.preferredProviders.length === 0
    && preferences.exactModelId === ""
    && preferences.preferredTier === "free"
    && preferences.priorities.quality === 0.7
    && preferences.priorities.cost === 0.9
    && preferences.priorities.latency === 0.5
    && preferences.priorities.privacy === 0.8
    && preferences.minimumQuality === 0.85
    && preferences.maximumCostUsd === 0
    && preferences.maxCandidates === 5
    && preferences.allowDiscovery === false;
}
type OwnerTx = Parameters<Parameters<typeof db.transaction>[0]>[0];

async function withOwner<T>(ownerId: string, operation: (tx: OwnerTx) => Promise<T>): Promise<T> {
  const safeOwnerId = ownerIdSchema.parse(ownerId);
  return db.transaction(async (tx) => {
    await tx.execute(sql`DO $$
      BEGIN
        IF COALESCE((SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user), true) THEN
          RAISE EXCEPTION 'buddy_model_preferences_rls_requires_non_bypass_database_role';
        END IF;
      END
    $$`);
    await tx.execute(sql`select set_config('app.owner_id', ${safeOwnerId}, true)`);
    return operation(tx);
  });
}

export async function getBuddyModelPreferences(ownerId: string): Promise<BuddyModelPreferences> {
  return withOwner(ownerId, async (tx) => {
    const [row] = await tx.select().from(preferencesTable)
      .where(eq(preferencesTable.ownerId, ownerId)).limit(1);
    return buddyModelPreferencesSchema.parse(row?.preferences ?? {});
  });
}

export async function saveBuddyModelPreferences(ownerId: string, input: unknown): Promise<BuddyModelPreferences> {
  const preferences = buddyModelPreferencesSchema.parse(input);
  if (preferences.strategy === "custom" && !preferences.exactModelId && !preferences.preferredProviders.length) {
    throw new Error("custom_route_requires_exact_model_or_provider");
  }
  await withOwner(ownerId, async (tx) => {
    await tx.insert(preferencesTable).values({ ownerId, preferences, updatedAt: new Date() })
      .onConflictDoUpdate({
        target: preferencesTable.ownerId,
        set: { preferences, updatedAt: new Date() },
      });
  });
  return preferences;
}
