import { describe, expect, it } from "vitest";
import { assertSalesPacketApproval, createSalesActionPacket } from "../server/sales-processing-policy";

const valid = {
  merchantId: "merchant_demo",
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

describe("governed sales action packets", () => {
  it("creates a preview that cannot execute and starts pending approval", () => {
    const packet = createSalesActionPacket(valid, new Date("2026-11-30T12:00:00.000Z"));
    expect(packet.approvalStatus).toBe("pending_owner_approval");
    expect(packet.executionAllowed).toBe(false);
    expect(packet.subtotalMinor).toBe(25000);
    expect(packet.totalAmountMinor).toBe(27000);
    expect(packet.approvalDigest).toMatch(/^[a-f0-9]{64}$/);
  });

  it("rejects totals that do not reconcile to line items plus tax", () => {
    expect(() => createSalesActionPacket({ ...valid, totalAmountMinor: 26999 })).toThrow();
  });

  it("requires a fee estimate before an approval can be accepted", () => {
    const packet = createSalesActionPacket({ ...valid, processorFeeAmountMinor: null, processorFeeBasis: null });
    expect(() => assertSalesPacketApproval(packet, packet.approvalDigest)).toThrow(/processor fee/i);
  });

  it("binds approval to the exact packet digest", () => {
    const packet = createSalesActionPacket(valid);
    expect(() => assertSalesPacketApproval(packet, "0".repeat(64))).toThrow(/digest/i);
    expect(() => assertSalesPacketApproval(packet, packet.approvalDigest)).not.toThrow();
  });

  it("rejects unknown fields rather than silently accepting them", () => {
    expect(() => createSalesActionPacket({ ...valid, rawCardNumber: "4242424242424242" })).toThrow();
  });
});
