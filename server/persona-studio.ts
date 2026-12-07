import { and, eq } from "drizzle-orm";
import { commandCenterRecords } from "@shared/schema";
import { withBuddyConversationOwner } from "./storage";
import { compilePersonaPreferences, parsePersonaStudioProfile, personaStudioProfileSchema, type PersonaStudioProfile } from "@shared/persona-studio";

const RECORD_TYPE = "persona.studio.profile";
const RECORD_SOURCE = "buddy-persona-studio";

export async function getPersonaStudioProfile(ownerId: string): Promise<PersonaStudioProfile | null> {
  if (!ownerId) throw new Error("Authenticated owner is required.");
  const [record] = await withBuddyConversationOwner(ownerId, (tx) => tx.select().from(commandCenterRecords).where(and(
    eq(commandCenterRecords.ownerId, ownerId),
    eq(commandCenterRecords.recordType, RECORD_TYPE),
    eq(commandCenterRecords.recordKey, "default"),
  )).limit(1));
  if (!record || !record.payload || typeof record.payload !== "object") return null;
  const parsed = personaStudioProfileSchema.safeParse(record.payload);
  return parsed.success ? parsed.data : null;
}

export async function savePersonaStudioProfile(ownerId: string, input: unknown): Promise<PersonaStudioProfile> {
  if (!ownerId) throw new Error("Authenticated owner is required.");
  const profile = parsePersonaStudioProfile(input);
  const now = new Date();
  await withBuddyConversationOwner(ownerId, (tx) => tx.insert(commandCenterRecords).values({
    ownerId, recordType: RECORD_TYPE, recordKey: "default", source: RECORD_SOURCE,
    status: "implemented", payload: profile, updatedAt: now,
  }).onConflictDoUpdate({
    target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
    set: { source: RECORD_SOURCE, status: "implemented", payload: profile, updatedAt: now },
  }));
  return profile;
}

export async function getPersonaStudioSystemPrompt(ownerId: string): Promise<string> {
  const profile = await getPersonaStudioProfile(ownerId);
  if (!profile) return "";
  return compilePersonaPreferences(profile);
}
