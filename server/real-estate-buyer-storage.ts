import { and, desc, eq, sql } from "drizzle-orm";
import { z } from "zod";
import { db } from "./db";
import { realEstateBuyerBuyBoxes } from "@shared/schema";

const ownerIdSchema = z.string().trim().min(2).max(80).regex(/^[A-Za-z0-9_.:-]+$/);
const propertyTypes = ["single_family", "small_multifamily", "condo", "land", "commercial"] as const;
const opaqueUuidPattern = /\b[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/gi;
const emailPattern = /[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/;
const phoneCandidatePattern = /\+?\d[\d\s().-]{7,}\d/g;

function containsPersonalContactInfo(value: string): boolean {
  if (emailPattern.test(value)) return true;
  // Opaque UUIDs are identifiers, not phone numbers. Remove them before
  // evaluating digit/separator sequences so numeric UUID groups cannot
  // randomly trip the phone-number privacy guard.
  const withoutOpaqueUuids = value.replace(opaqueUuidPattern, "");
  return (withoutOpaqueUuids.match(phoneCandidatePattern) ?? [])
    .some((candidate) => candidate.replace(/\D/g, "").length >= 9);
}

const proofReferenceSchema = z.string().trim().min(3).max(240)
  .regex(/^[A-Za-z0-9][A-Za-z0-9._:/-]+$/)
  .refine((value) => !containsPersonalContactInfo(value), "Proof reference must not contain personal contact information");

export const realEstateBuyerBuyboxSchema = z.object({
  buyerId: z.string().regex(/^buyer-[A-Za-z0-9][A-Za-z0-9._-]{2,74}$/),
  states: z.array(z.string().regex(/^[A-Za-z]{2}$/)).min(1).max(30),
  zipPrefixes: z.array(z.string().regex(/^\d{2,5}$/)).max(100).default([]),
  propertyTypes: z.array(z.enum(propertyTypes)).min(1).max(5),
  minPurchasePrice: z.number().finite().min(0).max(100_000_000),
  maxPurchasePrice: z.number().finite().min(0).max(100_000_000),
  maxRepairBudget: z.number().finite().min(0).max(100_000_000),
  maxLtvRatio: z.number().finite().min(0).max(1),
  cashProofReviewed: z.boolean(),
  proofReference: proofReferenceSchema,
  proofVerifiedAt: z.string().datetime({ offset: true }),
  proofExpiresAt: z.string().datetime({ offset: true }),
  termsReviewed: z.boolean(),
  consentToDealSummaries: z.boolean(),
  active: z.boolean().default(true),
}).strict().superRefine((value, context) => {
  if (value.maxPurchasePrice < value.minPurchasePrice) {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ["maxPurchasePrice"], message: "Maximum purchase price must be at least the minimum" });
  }
  if (Date.parse(value.proofExpiresAt) <= Date.parse(value.proofVerifiedAt)) {
    context.addIssue({ code: z.ZodIssueCode.custom, path: ["proofExpiresAt"], message: "Proof expiry must be after verification" });
  }
});

export const realEstateBuyerMatchRequestSchema = z.object({
  state: z.string().regex(/^[A-Za-z]{2}$/),
  zipCode: z.string().regex(/^\d{5}$/),
  propertyType: z.enum(propertyTypes),
  purchasePrice: z.number().finite().min(0).max(100_000_000),
  repairEstimate: z.number().finite().min(0).max(100_000_000),
  afterRepairValue: z.number().finite().positive().max(500_000_000),
}).strict();

type OwnerTx = Parameters<Parameters<typeof db.transaction>[0]>[0];

async function withOwner<T>(ownerId: string, operation: (tx: OwnerTx) => Promise<T>): Promise<T> {
  const safeOwnerId = ownerIdSchema.parse(ownerId);
  return db.transaction(async (tx) => {
    await tx.execute(
      // Transaction-local owner context is cleared automatically at commit/rollback.
      sql`select set_config('app.owner_id', ${safeOwnerId}, true)`,
    );
    return operation(tx);
  });
}

export async function saveRealEstateBuyerBuybox(ownerId: string, input: unknown) {
  const safeOwnerId = ownerIdSchema.parse(ownerId);
  const value = realEstateBuyerBuyboxSchema.parse(input);
  const states = [...new Set(value.states.map((item) => item.toUpperCase()))].sort();
  const zipPrefixes = [...new Set(value.zipPrefixes)].sort();
  const types = [...new Set(value.propertyTypes)].sort();
  return withOwner(safeOwnerId, async (tx) => {
    const [saved] = await tx.insert(realEstateBuyerBuyBoxes).values({
      ownerId: safeOwnerId,
      buyerId: value.buyerId,
      states,
      zipPrefixes,
      propertyTypes: types,
      minPurchasePrice: value.minPurchasePrice,
      maxPurchasePrice: value.maxPurchasePrice,
      maxRepairBudget: value.maxRepairBudget,
      maxLtvRatio: value.maxLtvRatio,
      cashProofReviewed: value.cashProofReviewed,
      proofReference: value.proofReference,
      proofVerifiedAt: new Date(value.proofVerifiedAt),
      proofExpiresAt: new Date(value.proofExpiresAt),
      termsReviewed: value.termsReviewed,
      consentToDealSummaries: value.consentToDealSummaries,
      active: value.active,
      updatedAt: new Date(),
    }).onConflictDoUpdate({
      target: [realEstateBuyerBuyBoxes.ownerId, realEstateBuyerBuyBoxes.buyerId],
      set: {
        states,
        zipPrefixes,
        propertyTypes: types,
        minPurchasePrice: value.minPurchasePrice,
        maxPurchasePrice: value.maxPurchasePrice,
        maxRepairBudget: value.maxRepairBudget,
        maxLtvRatio: value.maxLtvRatio,
        cashProofReviewed: value.cashProofReviewed,
        proofReference: value.proofReference,
        proofVerifiedAt: new Date(value.proofVerifiedAt),
        proofExpiresAt: new Date(value.proofExpiresAt),
        termsReviewed: value.termsReviewed,
        consentToDealSummaries: value.consentToDealSummaries,
        active: value.active,
        updatedAt: new Date(),
      },
    }).returning({
      buyerId: realEstateBuyerBuyBoxes.buyerId,
      active: realEstateBuyerBuyBoxes.active,
      proofVerifiedAt: realEstateBuyerBuyBoxes.proofVerifiedAt,
      proofExpiresAt: realEstateBuyerBuyBoxes.proofExpiresAt,
      updatedAt: realEstateBuyerBuyBoxes.updatedAt,
    });
    return { ...saved, saved: true, contactDetailsStored: false };
  });
}

export async function listRealEstateBuyerBuyboxes(ownerId: string, limit = 100) {
  const safeLimit = z.number().int().min(1).max(250).parse(limit);
  return withOwner(ownerId, async (tx) => tx.select({
    buyerId: realEstateBuyerBuyBoxes.buyerId,
    states: realEstateBuyerBuyBoxes.states,
    zipPrefixes: realEstateBuyerBuyBoxes.zipPrefixes,
    propertyTypes: realEstateBuyerBuyBoxes.propertyTypes,
    minPurchasePrice: realEstateBuyerBuyBoxes.minPurchasePrice,
    maxPurchasePrice: realEstateBuyerBuyBoxes.maxPurchasePrice,
    maxRepairBudget: realEstateBuyerBuyBoxes.maxRepairBudget,
    maxLtvRatio: realEstateBuyerBuyBoxes.maxLtvRatio,
    cashProofReviewed: realEstateBuyerBuyBoxes.cashProofReviewed,
    proofVerifiedAt: realEstateBuyerBuyBoxes.proofVerifiedAt,
    proofExpiresAt: realEstateBuyerBuyBoxes.proofExpiresAt,
    termsReviewed: realEstateBuyerBuyBoxes.termsReviewed,
    consentToDealSummaries: realEstateBuyerBuyBoxes.consentToDealSummaries,
    active: realEstateBuyerBuyBoxes.active,
    updatedAt: realEstateBuyerBuyBoxes.updatedAt,
  }).from(realEstateBuyerBuyBoxes)
    .where(eq(realEstateBuyerBuyBoxes.ownerId, ownerId))
    .orderBy(desc(realEstateBuyerBuyBoxes.updatedAt))
    .limit(safeLimit));
}

export async function matchRealEstateBuyers(ownerId: string, input: unknown) {
  const safeOwnerId = ownerIdSchema.parse(ownerId);
  const request = realEstateBuyerMatchRequestSchema.parse(input);
  // The caller cannot backdate proof validity; always use the server clock.
  const now = new Date();
  const state = request.state.toUpperCase();
  const combinedLtv = (request.purchasePrice + request.repairEstimate) / request.afterRepairValue;

  return withOwner(safeOwnerId, async (tx) => {
    const rows = await tx.select().from(realEstateBuyerBuyBoxes).where(and(
      eq(realEstateBuyerBuyBoxes.ownerId, safeOwnerId),
      eq(realEstateBuyerBuyBoxes.active, true),
    ));
    const matches = [];
    let heldUnverifiedOrExpiredCount = 0;
    let operatorReviewedBuyerCount = 0;
    for (const row of rows) {
      const proofValid = row.cashProofReviewed
        && row.termsReviewed
        && row.consentToDealSummaries
        && row.proofVerifiedAt.getTime() <= now.getTime()
        && row.proofExpiresAt.getTime() > now.getTime();
      if (!proofValid) {
        heldUnverifiedOrExpiredCount += 1;
        continue;
      }
      operatorReviewedBuyerCount += 1;
      const zipFit = row.zipPrefixes.length === 0
        || row.zipPrefixes.some((prefix) => request.zipCode.startsWith(prefix));
      const matchesBuybox = row.states.includes(state)
        && zipFit
        && row.propertyTypes.includes(request.propertyType)
        && request.purchasePrice >= row.minPurchasePrice
        && request.purchasePrice <= row.maxPurchasePrice
        && request.repairEstimate <= row.maxRepairBudget
        && combinedLtv <= row.maxLtvRatio;
      if (!matchesBuybox) continue;
      matches.push({
        buyerId: row.buyerId,
        evidence: {
          marketFit: true,
          propertyTypeFit: true,
          purchasePriceFit: true,
          repairBudgetFit: true,
          ltvFit: true,
          cashCapacityProofOperatorReviewed: true,
          proofReferencePresent: Boolean(row.proofReference),
          proofExpiresAt: row.proofExpiresAt.toISOString(),
          termsReviewed: true,
          dealSummaryConsent: true,
        },
      });
    }
    return {
      ownerScoped: true,
      matchCount: matches.length,
      operatorReviewedBuyerCount,
      heldUnverifiedOrExpiredCount,
      matches,
      contactDetailsReturned: false,
      humanApprovalRequired: true,
      externalActionsEnabled: false,
    };
  });
}
