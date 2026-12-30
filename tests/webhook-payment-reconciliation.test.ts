import assert from "node:assert/strict";
import test from "node:test";

import { reconcilePaymentEvent, reconcileRefundEvent } from "../server/sales-processing-policy";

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
