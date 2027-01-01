import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import test, { after } from "node:test";

const databaseReady = Boolean(process.env.DATABASE_ADMIN_URL && process.env.BUDDY_APP_DATABASE_URL);
let closeDatabase: (() => Promise<void>) | undefined;

function isPostgresRlsViolation(error: unknown, seen = new Set<object>()): boolean {
  if (typeof error !== "object" || error === null || seen.has(error)) return false;
  seen.add(error);
  const candidate = error as {
    code?: unknown;
    message?: unknown;
    cause?: unknown;
    originalError?: unknown;
  };
  const message = typeof candidate.message === "string" ? candidate.message : "";
  if (candidate.code === "42501" && /row-level security/i.test(message)) return true;
  return isPostgresRlsViolation(candidate.cause, seen)
    || isPostgresRlsViolation(candidate.originalError, seen);
}

after(async () => {
  await closeDatabase?.();
});

test("conversation storage enforces owner isolation for list, get, messages and delete", {
  skip: !databaseReady && "DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required for PostgreSQL integration coverage",
}, async () => {
  // Import database-backed modules only inside the non-skipped test so this file
  // remains safely discoverable on developer machines without DATABASE_URL.
  const pg = await import("pg");
  const AdminPool = pg.Pool ?? pg.default?.Pool;
  assert.ok(AdminPool, "pg.Pool must be available for the admin fixture connection");
  const admin = new AdminPool({ connectionString: process.env.DATABASE_ADMIN_URL, max: 1 });
  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const [{ pool }, { storage, withBuddyConversationOwner }, { conversations, commandCenterRecords }, { eq, sql }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabase = async () => { await pool.end(); await admin.end(); };

  const ownerA = `oauth_${randomBytes(24).toString("hex")}`;
  const ownerB = `oauth_${randomBytes(24).toString("hex")}`;
  const legacyTitle = `legacy-ownerless-${randomUUID()}`;
  let conversationA: { id: number } | undefined;
  let conversationB: { id: number } | undefined;
  let legacyConversation: { id: number } | undefined;

  try {
    conversationA = await storage.createConversation("Owner A private chat", ownerA);
    conversationB = await storage.createConversation("Owner B private chat", ownerB);
    const ownerContext = await withBuddyConversationOwner(ownerA, (tx) =>
      tx.execute(sql`SELECT current_setting('app.owner_id', true) AS owner_id`),
    );
    assert.equal(ownerContext.rows[0]?.owner_id, ownerA, "RLS context must be transaction-local and match the authenticated owner");
    const contextAfterCommit = await pool.query("SELECT current_setting('app.owner_id', true) AS owner_id");
    assert.ok(!contextAfterCommit.rows[0]?.owner_id, "owner context must reset when the transaction commits");
    await assert.rejects(
      withBuddyConversationOwner(ownerA, async (tx) => {
        await tx.execute(sql`SELECT 1`);
        throw new Error("intentional RLS rollback probe");
      }),
      /intentional RLS rollback probe/,
    );
    const contextAfterRollback = await pool.query("SELECT current_setting('app.owner_id', true) AS owner_id");
    assert.ok(!contextAfterRollback.rows[0]?.owner_id, "owner context must reset when the transaction rolls back");
    await storage.createMessage(conversationA.id, ownerA, "user", "private message for owner A");
    await storage.createMessage(conversationB.id, ownerB, "user", "private message for owner B");

    const listA = await storage.listConversations(ownerA);
    const listB = await storage.listConversations(ownerB);
    assert.ok(listA.some((item) => item.id === conversationA!.id));
    assert.ok(!listA.some((item) => item.id === conversationB!.id));
    assert.ok(listB.some((item) => item.id === conversationB!.id));
    assert.ok(!listB.some((item) => item.id === conversationA!.id));

    assert.equal(await storage.getConversation(conversationB.id, ownerA), undefined);
    assert.deepEqual(await storage.getMessages(conversationB.id, ownerA), []);
    await assert.rejects(
      storage.createMessage(conversationB.id, ownerA, "user", "cross-owner write attempt"),
      /Conversation not found/,
    );

    await storage.deleteConversation(conversationB.id, ownerA);
    assert.ok(await storage.getConversation(conversationB.id, ownerB));
    assert.equal((await storage.getMessages(conversationB.id, ownerB)).length, 1);

    // Command Center records use the same strict owner boundary. Identical
    // record keys are allowed across owners, but upserts never cross that boundary.
    const sharedRecordKey = `catalog-record-${randomUUID()}`;
    await withBuddyConversationOwner(ownerA, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: ownerA, recordType: "integration_test", recordKey: sharedRecordKey, source: "test", status: "catalogued", payload: { privateValue: "owner-a", revision: 1 },
    }));
    await withBuddyConversationOwner(ownerB, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: ownerB, recordType: "integration_test", recordKey: sharedRecordKey, source: "test", status: "catalogued", payload: { privateValue: "owner-b", revision: 1 },
    }));
    const commandCenterRowsA = await withBuddyConversationOwner(ownerA, (tx) => tx.select().from(commandCenterRecords));
    const commandCenterRowsB = await withBuddyConversationOwner(ownerB, (tx) => tx.select().from(commandCenterRecords));
    assert.ok(commandCenterRowsA.every((row) => row.ownerId === ownerA), "owner A must never receive owner B rows");
    assert.ok(commandCenterRowsB.every((row) => row.ownerId === ownerB), "owner B must never receive owner A rows");
    const crossTenantRead = await withBuddyConversationOwner(ownerA, (tx) =>
      tx.select().from(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerB)),
    );
    assert.deepEqual(crossTenantRead, [], "RLS must hide another tenant even when a caller filters for its owner ID");
    await assert.rejects(
      withBuddyConversationOwner(ownerA, (tx) => tx.insert(commandCenterRecords).values({
        ownerId: ownerB, recordType: "integration_test", recordKey: `spoof-${randomUUID()}`,
        source: "test", status: "catalogued", payload: { attemptedOwnerSpoof: true },
      })),
      (error: unknown) => isPostgresRlsViolation(error),
      "RLS WITH CHECK must reject writes that spoof another owner with PostgreSQL SQLSTATE 42501",
    );
    const commandCenterRowA = commandCenterRowsA.find((row) => row.recordKey === sharedRecordKey);
    const commandCenterRowB = commandCenterRowsB.find((row) => row.recordKey === sharedRecordKey);
    const commandCenterPayloadA = commandCenterRowA?.payload as Record<string, unknown> | undefined;
    const commandCenterPayloadB = commandCenterRowB?.payload as Record<string, unknown> | undefined;
    assert.equal(commandCenterPayloadA?.privateValue, "owner-a");
    assert.equal(commandCenterPayloadB?.privateValue, "owner-b");
    await withBuddyConversationOwner(ownerA, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: ownerA,
      recordType: "integration_test",
      recordKey: sharedRecordKey,
      source: "test",
      status: "implemented",
      payload: { privateValue: "owner-a-updated", revision: 2 },
    }).onConflictDoUpdate({
      target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
      set: { status: "implemented", payload: { privateValue: "owner-a-updated", revision: 2 }, updatedAt: new Date() },
    }));
    const refreshedRowsB = await withBuddyConversationOwner(ownerB, (tx) => tx.select().from(commandCenterRecords));
    const refreshedPayloadB = refreshedRowsB.find((row) => row.recordKey === sharedRecordKey)?.payload as Record<string, unknown> | undefined;
    assert.equal(refreshedPayloadB?.privateValue, "owner-b");
    assert.equal(refreshedPayloadB?.revision, 1);

    // Complaint records share the owner RLS boundary. Atomic JSONB increments
    // must not lose concurrent duplicate submissions or cross tenant boundaries.
    const complaintRecordKey = `complaint-${randomUUID()}`;
    const firstSubmittedAt = new Date().toISOString();
    const makeComplaint = (ownerId: string, privateValue: string) => ({
      ownerId,
      recordType: "buddy_complaint",
      recordKey: complaintRecordKey,
      source: "integration",
      status: "catalogued",
      payload: {
        details: privateValue,
        occurrenceCount: 1,
        submittedAt: firstSubmittedAt,
        firstSubmittedAt,
        lastSubmittedAt: firstSubmittedAt,
        trainingEligible: false,
      },
    });
    await withBuddyConversationOwner(ownerA, (tx) => tx.insert(commandCenterRecords).values(makeComplaint(ownerA, "complaint-owner-a")));
    await withBuddyConversationOwner(ownerB, (tx) => tx.insert(commandCenterRecords).values(makeComplaint(ownerB, "complaint-owner-b")));
    const incrementComplaint = (ownerId: string) => withBuddyConversationOwner(ownerId, (tx) =>
      tx.insert(commandCenterRecords).values(makeComplaint(ownerId, "ignored-on-conflict")).onConflictDoUpdate({
        target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
        set: {
          payload: sql`${commandCenterRecords.payload} || jsonb_build_object(
            'occurrenceCount',
            COALESCE(NULLIF(${commandCenterRecords.payload}->>'occurrenceCount', '')::integer, 0) + 1,
            'lastSubmittedAt', CURRENT_TIMESTAMP
          )`,
          updatedAt: sql`CURRENT_TIMESTAMP`,
        },
      }),
    );
    await Promise.all([incrementComplaint(ownerA), incrementComplaint(ownerA)]);
    const complaintsA = await withBuddyConversationOwner(ownerA, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.recordType, "buddy_complaint")));
    const complaintsB = await withBuddyConversationOwner(ownerB, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.recordType, "buddy_complaint")));
    const complaintA = complaintsA.find((row) => row.recordKey === complaintRecordKey)?.payload as Record<string, unknown>;
    const complaintB = complaintsB.find((row) => row.recordKey === complaintRecordKey)?.payload as Record<string, unknown>;
    assert.equal(complaintA.details, "complaint-owner-a");
    assert.equal(complaintA.submittedAt, firstSubmittedAt);
    assert.equal(complaintA.firstSubmittedAt, firstSubmittedAt);
    assert.ok(Date.parse(String(complaintA.lastSubmittedAt)));
    assert.equal(complaintA.occurrenceCount, 3);
    assert.equal(complaintA.trainingEligible, false);
    assert.equal(complaintB.details, "complaint-owner-b");
    assert.equal(complaintB.occurrenceCount, 1);
    assert.ok(complaintsA.every((row) => row.ownerId === ownerA));
    assert.ok(complaintsB.every((row) => row.ownerId === ownerB));

    // Legacy rows remain ownerless and invisible; no automatic ownership guess.
    const legacy = await admin.query(
      "INSERT INTO conversations (title, owner_id) VALUES ($1, NULL) RETURNING id",
      [legacyTitle],
    );
    legacyConversation = { id: legacy.rows[0].id };
    assert.equal(await storage.getConversation(legacy.id, ownerA), undefined);
    assert.equal(await storage.getConversation(legacy.id, ownerB), undefined);
    assert.ok(!(await storage.listConversations(ownerA)).some((item) => item.id === legacy.id));
  } finally {
    await withBuddyConversationOwner(ownerA, (tx) => tx.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerA)));
    await withBuddyConversationOwner(ownerB, (tx) => tx.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerB)));
    if (conversationA) await storage.deleteConversation(conversationA.id, ownerA);
    if (conversationB) await storage.deleteConversation(conversationB.id, ownerB);
    if (legacyConversation) {
      await admin.query("DELETE FROM conversations WHERE id = $1", [legacyConversation.id]);
    }
  }
});


test("Command Center backup restore is owner-bound, merge-only, and idempotent", {
  skip: !databaseReady && "DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required for PostgreSQL integration coverage",
}, async () => {
  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const [{ pool }, { withBuddyConversationOwner }, { commandCenterRecords }, { eq, sql }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabase ??= () => pool.end();

  const sourceOwner = `oauth_${randomBytes(24).toString("hex")}`;
  const otherOwner = `oauth_${randomBytes(24).toString("hex")}`;
  const targetOwner = `oauth_${randomBytes(24).toString("hex")}`;
  const sharedKey = `backup-shared-${randomUUID()}`;
  const unrelatedKey = `backup-unrelated-${randomUUID()}`;

  try {
    await withBuddyConversationOwner(sourceOwner, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: sourceOwner, recordType: "backup_test", recordKey: sharedKey, source: "integration", status: "implemented", payload: { privateValue: "source-owner", revision: 7 },
    }));
    await withBuddyConversationOwner(otherOwner, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: otherOwner, recordType: "backup_test", recordKey: sharedKey, source: "integration", status: "catalogued", payload: { privateValue: "other-owner", revision: 1 },
    }));
    await withBuddyConversationOwner(targetOwner, (tx) => tx.insert(commandCenterRecords).values([
      { ownerId: targetOwner, recordType: "backup_test", recordKey: sharedKey, source: "old-backup", status: "planned", payload: { privateValue: "target-before-restore", revision: 2 } },
      { ownerId: targetOwner, recordType: "backup_test", recordKey: unrelatedKey, source: "integration", status: "catalogued", payload: { privateValue: "keep-existing-record" } },
    ]));

    const sourceRows = await withBuddyConversationOwner(sourceOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, sourceOwner)));
    const backupRecords = sourceRows.map(({ id: _id, ownerId: _ownerId, ...record }) => record);
    assert.equal(backupRecords.length, 1);
    assert.ok(!("ownerId" in backupRecords[0]));
    assert.ok(!("id" in backupRecords[0]));

    // This is the same owner/type/key upsert used by the authenticated restore route.
    await withBuddyConversationOwner(targetOwner, async (tx) => {
      await tx.insert(commandCenterRecords).values(backupRecords.map((record) => ({
        ownerId: targetOwner,
        ...record,
      }))).onConflictDoUpdate({
        target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
        set: {
          source: sql`excluded.source`,
          status: sql`excluded.status`,
          payload: sql`excluded.payload`,
          updatedAt: new Date(),
        },
      });
    });

    const restoredRows = await withBuddyConversationOwner(targetOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, targetOwner)));
    assert.equal(restoredRows.length, 2, "restore must preserve unrelated destination records");
    const restored = restoredRows.find((row) => row.recordKey === sharedKey)?.payload as Record<string, unknown>;
    const retained = restoredRows.find((row) => row.recordKey === unrelatedKey)?.payload as Record<string, unknown>;
    assert.equal(restored.privateValue, "source-owner");
    assert.equal(restored.revision, 7);
    assert.equal(retained.privateValue, "keep-existing-record");

    // Replaying a backup is safe and does not create duplicate rows.
    await withBuddyConversationOwner(targetOwner, async (tx) => {
      await tx.insert(commandCenterRecords).values(backupRecords.map((record) => ({
        ownerId: targetOwner,
        ...record,
      }))).onConflictDoUpdate({
        target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
        set: { payload: sql`excluded.payload`, updatedAt: new Date() },
      });
    });
    const replayedRows = await withBuddyConversationOwner(targetOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, targetOwner)));
    assert.equal(replayedRows.length, 2);

    const unchangedOtherOwner = await withBuddyConversationOwner(otherOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, otherOwner)));
    assert.equal((unchangedOtherOwner[0].payload as Record<string, unknown>).privateValue, "other-owner");
    const unchangedSourceOwner = await withBuddyConversationOwner(sourceOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, sourceOwner)));
    assert.equal((unchangedSourceOwner[0].payload as Record<string, unknown>).revision, 7);

    const memoryKey = `memory-owner-check-${randomUUID()}`;
    await withBuddyConversationOwner(sourceOwner, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: sourceOwner, recordType: "buddy_memory", recordKey: memoryKey, source: "buddy-memory-api", status: "catalogued", payload: { value: "source memory" },
    }));
    await withBuddyConversationOwner(otherOwner, (tx) => tx.insert(commandCenterRecords).values({
      ownerId: otherOwner, recordType: "buddy_memory", recordKey: memoryKey, source: "buddy-memory-api", status: "catalogued", payload: { value: "other memory" },
    }));
    const sourceMemory = await withBuddyConversationOwner(sourceOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(sql`owner_id = ${sourceOwner} AND record_type = 'buddy_memory'`));
    assert.equal(sourceMemory.length, 1);
    assert.equal((sourceMemory[0].payload as Record<string, unknown>).value, "source memory");
    await withBuddyConversationOwner(sourceOwner, (tx) => tx.delete(commandCenterRecords)
      .where(sql`owner_id = ${sourceOwner} AND record_type = 'buddy_memory' AND record_key = ${memoryKey}`));
    const otherMemory = await withBuddyConversationOwner(otherOwner, (tx) => tx.select().from(commandCenterRecords)
      .where(sql`owner_id = ${otherOwner} AND record_type = 'buddy_memory'`));
    assert.equal(otherMemory.length, 1, "deleting one owner's memory must not delete another owner's entry");
    assert.equal((otherMemory[0].payload as Record<string, unknown>).value, "other memory");
  } finally {
    await withBuddyConversationOwner(sourceOwner, (tx) => tx.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, sourceOwner)));
    await withBuddyConversationOwner(otherOwner, (tx) => tx.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, otherOwner)));
    await withBuddyConversationOwner(targetOwner, (tx) => tx.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, targetOwner)));
  }
});


test("opaque UUID proof references pass while phone and email contact data are rejected", async () => {
  const previousDatabaseUrl = process.env.DATABASE_URL;
  process.env.DATABASE_URL ??= "postgres://unused:unused@localhost:5432/unused";
  const [{ pool }, { realEstateBuyerBuyboxSchema }] = await Promise.all([
    import("../server/db"),
    import("../server/real-estate-buyer-storage"),
  ]);
  closeDatabase ??= () => pool.end();

  const buyerId = "buyer-12345678-1234-4123-8123-123456789012";
  const valid = {
    buyerId,
    states: ["WI"],
    zipPrefixes: ["535"],
    propertyTypes: ["single_family"],
    minPurchasePrice: 50_000,
    maxPurchasePrice: 180_000,
    maxRepairBudget: 30_000,
    maxLtvRatio: 0.75,
    cashProofReviewed: true,
    proofReference: "vault://proof/" + buyerId,
    proofVerifiedAt: "2026-12-14T12:00:00.000Z",
    proofExpiresAt: "2026-12-15T12:00:00.000Z",
    termsReviewed: true,
    consentToDealSummaries: true,
    active: true,
  };

  try {
    assert.doesNotThrow(() => realEstateBuyerBuyboxSchema.parse(valid));
    assert.throws(
      () => realEstateBuyerBuyboxSchema.parse({ ...valid, proofReference: "vault://proof/555-123-4567" }),
      /Proof reference must not contain personal contact information/,
    );
    assert.throws(
      () => realEstateBuyerBuyboxSchema.parse({ ...valid, proofReference: "vault://proof/owner@example.com" }),
      /Proof reference must not contain personal contact information/,
    );
  } finally {
    if (previousDatabaseUrl === undefined) delete process.env.DATABASE_URL;
    else process.env.DATABASE_URL = previousDatabaseUrl;
  }
});

test("real-estate buyer buy boxes enforce PostgreSQL owner isolation and server-time proof gates", {
  skip: !databaseReady && "DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required for PostgreSQL integration coverage",
}, async () => {
  const pg = await import("pg");
  const AdminPool = pg.Pool ?? pg.default?.Pool;
  assert.ok(AdminPool, "pg.Pool must be available for the admin fixture connection");
  const admin = new AdminPool({ connectionString: process.env.DATABASE_ADMIN_URL, max: 1 });
  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const [{ pool }, { saveRealEstateBuyerBuybox, listRealEstateBuyerBuyboxes, matchRealEstateBuyers }] = await Promise.all([
    import("../server/db"),
    import("../server/real-estate-buyer-storage"),
  ]);

  const ownerA = "oauth_" + randomBytes(24).toString("hex");
  const ownerB = "oauth_" + randomBytes(24).toString("hex");
  const buyerId = "buyer-" + randomUUID();
  const now = new Date();
  const proofVerifiedAt = new Date(now.getTime() - 60_000).toISOString();
  const proofExpiresAt = new Date(now.getTime() + 86_400_000).toISOString();

  try {
    await saveRealEstateBuyerBuybox(ownerA, {
      buyerId,
      states: ["WI"],
      zipPrefixes: ["535"],
      propertyTypes: ["single_family"],
      minPurchasePrice: 50_000,
      maxPurchasePrice: 180_000,
      maxRepairBudget: 30_000,
      maxLtvRatio: 0.75,
      cashProofReviewed: true,
      proofReference: "vault://proof/" + buyerId,
      proofVerifiedAt,
      proofExpiresAt,
      termsReviewed: true,
      consentToDealSummaries: true,
      active: true,
    });

    const ownerABuyers = await listRealEstateBuyerBuyboxes(ownerA);
    const ownerBBuyers = await listRealEstateBuyerBuyboxes(ownerB);
    assert.ok(ownerABuyers.some((row) => row.buyerId === buyerId));
    assert.ok(!ownerBBuyers.some((row) => row.buyerId === buyerId));

    const matchRequest = {
      state: "WI",
      zipCode: "53545",
      propertyType: "single_family",
      purchasePrice: 100_000,
      repairEstimate: 20_000,
      afterRepairValue: 200_000,
    };
    const ownerAMatches = await matchRealEstateBuyers(ownerA, matchRequest);
    const ownerBMatches = await matchRealEstateBuyers(ownerB, matchRequest);
    assert.equal(ownerAMatches.matchCount, 1);
    assert.equal(ownerAMatches.matches[0].buyerId, buyerId);
    assert.equal(ownerBMatches.matchCount, 0);
    assert.equal(ownerAMatches.contactDetailsReturned, false);
    assert.equal(ownerAMatches.humanApprovalRequired, true);
    assert.equal(ownerAMatches.externalActionsEnabled, false);

    await saveRealEstateBuyerBuybox(ownerA, {
      buyerId: buyerId + "-expired",
      states: ["WI"],
      zipPrefixes: ["535"],
      propertyTypes: ["single_family"],
      minPurchasePrice: 50_000,
      maxPurchasePrice: 180_000,
      maxRepairBudget: 30_000,
      maxLtvRatio: 0.75,
      cashProofReviewed: true,
      proofReference: "vault://proof/" + buyerId + "-expired",
      proofVerifiedAt: new Date(now.getTime() - 172_800_000).toISOString(),
      proofExpiresAt: new Date(now.getTime() - 86_400_000).toISOString(),
      termsReviewed: true,
      consentToDealSummaries: true,
      active: true,
    });
    const afterExpired = await matchRealEstateBuyers(ownerA, matchRequest);
    assert.equal(afterExpired.matchCount, 1);
    assert.equal(afterExpired.heldUnverifiedOrExpiredCount, 1);
  } finally {
    await admin.query("DELETE FROM real_estate_buyer_buyboxes WHERE owner_id = ANY($1::text[])", [[ownerA, ownerB]]);
    await admin.end();
  }
});
