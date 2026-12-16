import test from "node:test";
import assert from "node:assert/strict";
import {
  buddyComplaintSubmissionSchema,
  buildBuddyComplaintRecord,
  redactComplaintText,
} from "../server/buddy-complaints";

const valid = {
  title: "Buddy crashes on startup",
  details: "The application closes as soon as I open the Buddy chat.",
  area: "buddy" as const,
  severity: "high" as const,
  consentToDiagnostics: true,
};

test("validates bounded complaint submissions and rejects unknown fields", () => {
  assert.equal(buddyComplaintSubmissionSchema.parse(valid).area, "buddy");
  assert.throws(() => buddyComplaintSubmissionSchema.parse({ ...valid, extra: "no" }));
  assert.throws(() => buddyComplaintSubmissionSchema.parse({ ...valid, details: "short" }));
});

test("redacts secrets and contact identifiers before durable storage", () => {
  const value = redactComplaintText([
    "api_key=supersecret123 user@example.com 555-123-4567 123-45-6789",
    "AKIAIOSFODNN7EXAMPLE sk_live_1234567890abcdefghijkl xoxb-1234567890-abcdef",
    "sk-ant-1234567890abcdefghijklmnop hf_abcdefghijklmnopqrstuvwx",
    "AIzaSyA1234567890abcdefghijklmnopqrstuv eyJabcdefghij.abcdefghij.abcdefghij",
    "postgres://user:password@db.example.com:5432/private",
    "-----BEGIN PRIVATE KEY-----\\nprivate-material-not-real\\n-----END PRIVATE KEY-----",
  ].join(" "));
  for (const secret of ["supersecret123", "user@example.com", "555-123-4567", "123-45-6789", "AKIAIOSFODNN7EXAMPLE", "sk_live_1234567890abcdefghijkl", "xoxb-1234567890-abcdef", "sk-ant-1234567890abcdefghijklmnop", "hf_abcdefghijklmnopqrstuvwx", "AIzaSyA1234567890abcdefghijklmnopqrstuv", "eyJabcdefghij.abcdefghij.abcdefghij", "postgres://user:password@db.example.com:5432/private", "private-material-not-real"]) {
    assert.equal(value.includes(secret), false);
  }
});

test("deduplicates within an owner but isolates different owners", () => {
  const first = buildBuddyComplaintRecord("owner-a", valid, "2026-12-16T00:00:00.000Z");
  const duplicate = buildBuddyComplaintRecord("owner-a", valid, "2026-12-17T00:00:00.000Z");
  const otherOwner = buildBuddyComplaintRecord("owner-b", valid, "2026-12-16T00:00:00.000Z");
  assert.equal(first.recordKey, duplicate.recordKey);
  assert.notEqual(first.recordKey, otherOwner.recordKey);
  assert.equal(first.payload.trainingEligible, false);
  assert.equal(first.payload.lifecycle, "detected");
});

test("persisted payload contains no raw secrets and records consent separately", () => {
  const input = buddyComplaintSubmissionSchema.parse({
    ...valid,
    details: "Token api_key=supersecret123 caused a crash; contact user@example.com",
    consentToDiagnostics: false,
  });
  const record = buildBuddyComplaintRecord("owner-a", input);
  const serialized = JSON.stringify(record.payload);
  assert.equal(serialized.includes("supersecret123"), false);
  assert.equal(serialized.includes("user@example.com"), false);
  assert.equal(record.payload.consentToDiagnostics, false);
});
