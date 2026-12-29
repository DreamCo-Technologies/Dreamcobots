import test from "node:test";
import assert from "node:assert/strict";
import { assertSalesPacketApproval, createSalesActionPacket, reconcilePaymentEvent, reconcileRefundEvent } from "../server/sales-processing-policy";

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

const sale = { total_amount_minor: "27000", currency: "USD" };

test("counts a payment as revenue only when paid in the exact approved amount and currency", () => {
  const event = { amountMinor: 27000, currency: "usd", paid: true };
  assert.equal(reconcilePaymentEvent(sale, event), "verified_payment");
  assert.equal(reconcilePaymentEvent(sale, { ...event, paid: false }), "awaiting_payment");
  for (const change of [{ amountMinor: 26999 }, { amountMinor: 27001 }, { amountMinor: NaN }, { currency: "EUR" }, { currency: "" }]) {
    assert.equal(reconcilePaymentEvent(sale, { ...event, ...change }), "reconciliation_exception", JSON.stringify(change));
    assert.equal(reconcilePaymentEvent(sale, { ...event, ...change, paid: false }), "reconciliation_exception");
  }
});

test("separates partial, full and unexplained refunds", () => {
  assert.equal(reconcileRefundEvent(sale, { refundedMinor: 1, currency: "USD" }), "partially_refunded");
  assert.equal(reconcileRefundEvent(sale, { refundedMinor: 27000, currency: "usd" }), "refunded");
  for (const event of [{ refundedMinor: 27001, currency: "USD" }, { refundedMinor: 0, currency: "USD" }, { refundedMinor: -5, currency: "USD" }, { refundedMinor: NaN, currency: "USD" }, { refundedMinor: 1.5, currency: "USD" }, { refundedMinor: 100, currency: "EUR" }, { refundedMinor: 100, currency: "" }]) {
    assert.equal(reconcileRefundEvent(sale, event), "reconciliation_exception", JSON.stringify(event));
  }
});
