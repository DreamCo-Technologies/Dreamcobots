import test from "node:test";
import assert from "node:assert/strict";
import { assertSalesPacketApproval, createSalesActionPacket } from "../server/sales-processing-policy";

const valid = {
  merchantId: "merchant_demo",
  opportunityId: "opp_bookkeeper_close",
  actionType: "generate_payment_link",
  customer: { email: "customer@example.com", displayName: "Demo Customer" },
  lineItems: [{ sku: "SKU-001", description: "Consulting session", quantity: 2, unitPriceMinor: 12500 }],
  currency: "USD",
  taxAmountMinor: 2000,
  totalAmountMinor: 27000,
  processorFeeAmountMinor: 864,
  processorFeeBasis: "Merchant configured estimate; subject to provider settlement statement.",
  provider: "stripe",
};

test("creates a preview that cannot execute and starts pending approval", () => {
  const packet = createSalesActionPacket(valid, new Date("2026-11-30T12:00:00.000Z"));
  assert.equal(packet.approvalStatus, "pending_owner_approval");
  assert.equal(packet.executionAllowed, false);
  assert.equal(packet.opportunityId, "opp_bookkeeper_close");
  assert.equal(packet.subtotalMinor, 25000);
  assert.equal(packet.totalAmountMinor, 27000);
  assert.match(packet.approvalDigest, /^[a-f0-9]{64}$/);
});

test("rejects totals that do not reconcile to line items plus tax", () => {
  assert.throws(() => createSalesActionPacket({ ...valid, totalAmountMinor: 26999 }));
});

test("requires a fee estimate before approval can be accepted", () => {
  const packet = createSalesActionPacket({ ...valid, processorFeeAmountMinor: null, processorFeeBasis: null });
  assert.throws(() => assertSalesPacketApproval(packet, packet.approvalDigest), /processor fee/i);
});

test("binds approval to the exact preview digest", () => {
  const packet = createSalesActionPacket(valid);
  assert.throws(() => assertSalesPacketApproval(packet, "0".repeat(64)), /digest/i);
  assert.doesNotThrow(() => assertSalesPacketApproval(packet, packet.approvalDigest));
});

test("rejects unknown fields rather than silently accepting them", () => {
  assert.throws(() => createSalesActionPacket({ ...valid, rawCardNumber: "4242424242424242" }));
});
