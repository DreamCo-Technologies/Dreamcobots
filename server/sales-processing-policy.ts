import { createHash, randomUUID } from "node:crypto";
import { z } from "zod";

const lineItemSchema = z.object({
  sku: z.string().trim().min(1).max(128),
  description: z.string().trim().min(1).max(500),
  quantity: z.number().int().min(1).max(100_000),
  unitPriceMinor: z.number().int().min(0).max(1_000_000_000),
}).strict();

export const salesActionRequestSchema = z.object({
  merchantId: z.string().trim().min(2).max(128),
  opportunityId: z.string().trim().min(1).max(128).regex(/^[a-zA-Z0-9._:-]+$/).optional(),
  actionType: z.enum(["create_quote", "generate_payment_link", "create_invoice", "record_sale", "refund_request"]),
  customer: z.object({
    customerId: z.string().trim().min(1).max(128).optional(),
    email: z.string().trim().email().max(254).optional(),
    displayName: z.string().trim().max(160).optional(),
  }).strict().refine((value) => Boolean(value.customerId || value.email), {
    message: "Provide a customerId or email address.",
  }),
  lineItems: z.array(lineItemSchema).min(1).max(100),
  currency: z.string().regex(/^[A-Z]{3}$/),
  taxAmountMinor: z.number().int().min(0).max(1_000_000_000),
  totalAmountMinor: z.number().int().min(0).max(2_000_000_000),
  processorFeeAmountMinor: z.number().int().min(0).max(100_000_000).nullable().default(null),
  processorFeeBasis: z.string().trim().min(3).max(300).nullable().default(null),
  provider: z.enum(["stripe", "square"]),
}).strict().superRefine((value, ctx) => {
  const subtotal = value.lineItems.reduce((sum, item) => sum + item.quantity * item.unitPriceMinor, 0);
  if (!Number.isSafeInteger(subtotal) || subtotal > 2_000_000_000) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["lineItems"], message: "Line-item subtotal exceeds the supported amount." });
  }
  if (value.totalAmountMinor !== subtotal + value.taxAmountMinor) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["totalAmountMinor"], message: "Total must equal line-item subtotal plus tax, in minor currency units." });
  }
  if ((value.processorFeeAmountMinor === null) !== (value.processorFeeBasis === null)) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ["processorFeeBasis"], message: "Fee amount and fee basis must either both be supplied or both be null." });
  }
});

export type SalesActionRequest = z.infer<typeof salesActionRequestSchema>;

export interface SalesActionPacket {
  schema: "dreamco.sales_action_packet.v1";
  packetId: string;
  merchantId: string;
  opportunityId?: string;
  actionType: SalesActionRequest["actionType"];
  customer: SalesActionRequest["customer"];
  lineItems: SalesActionRequest["lineItems"];
  currency: string;
  subtotalMinor: number;
  taxAmountMinor: number;
  totalAmountMinor: number;
  processorFeeAmountMinor: number | null;
  processorFeeBasis: string | null;
  provider: SalesActionRequest["provider"];
  approvalStatus: "pending_owner_approval";
  approvalDigest: string;
  paymentStatus: "not_created";
  executionAllowed: false;
  createdAt: string;
  disclosures: string[];
}

function digestPayload(value: Omit<SalesActionPacket, "approvalDigest" | "createdAt" | "disclosures">): string {
  return createHash("sha256").update(JSON.stringify(value)).digest("hex");
}

export function createSalesActionPacket(input: unknown, now = new Date()): SalesActionPacket {
  const request = salesActionRequestSchema.parse(input);
  const subtotalMinor = request.lineItems.reduce((sum, item) => sum + item.quantity * item.unitPriceMinor, 0);
  const base = {
    schema: "dreamco.sales_action_packet.v1" as const,
    packetId: randomUUID(),
    merchantId: request.merchantId,
    ...(request.opportunityId ? { opportunityId: request.opportunityId } : {}),
    actionType: request.actionType,
    customer: request.customer,
    lineItems: request.lineItems,
    currency: request.currency,
    subtotalMinor,
    taxAmountMinor: request.taxAmountMinor,
    totalAmountMinor: request.totalAmountMinor,
    processorFeeAmountMinor: request.processorFeeAmountMinor,
    processorFeeBasis: request.processorFeeBasis,
    provider: request.provider,
    approvalStatus: "pending_owner_approval" as const,
    paymentStatus: "not_created" as const,
    executionAllowed: false as const,
  };
  return {
    ...base,
    approvalDigest: digestPayload(base),
    createdAt: now.toISOString(),
    disclosures: [
      "This packet is a preview only; no payment provider has been called.",
      request.processorFeeAmountMinor === null
        ? "Processor fees are not configured or quoted and must be disclosed before live execution."
        : "Processor fee is a merchant-supplied estimate, not a guaranteed provider settlement fee.",
      "Revenue is not recognized until a verified provider webhook confirms settlement.",
    ],
  };
}

export function assertSalesPacketApproval(packet: SalesActionPacket, suppliedDigest: string): void {
  if (packet.approvalStatus !== "pending_owner_approval" || packet.executionAllowed !== false) {
    throw new Error("Sales packet is not awaiting owner approval.");
  }
  const { approvalDigest, createdAt, disclosures, ...digestInput } = packet;
  void createdAt;
  void disclosures;
  const recomputedDigest = digestPayload(digestInput);
  if (
    !/^[a-f0-9]{64}$/.test(suppliedDigest)
    || suppliedDigest !== approvalDigest
    || approvalDigest !== recomputedDigest
  ) {
    throw new Error("Approval digest does not match the exact previewed sales packet.");
  }
  if (packet.processorFeeAmountMinor === null || packet.processorFeeBasis === null) {
    throw new Error("A disclosed processor fee estimate and its basis are required before approval.");
  }
}

interface ApprovedSaleTotal {
  total_amount_minor: number | string;
  currency: string;
}

function currencyMatches(sale: ApprovedSaleTotal, currency: string): boolean {
  return Boolean(currency) && String(sale.currency).trim().toUpperCase() === currency.trim().toUpperCase();
}

/** Only a paid event for the exact approved amount and currency counts as revenue. */
export function reconcilePaymentEvent(
  sale: ApprovedSaleTotal,
  event: { amountMinor: number; currency: string; paid: boolean },
): "verified_payment" | "awaiting_payment" | "reconciliation_exception" {
  if (Number(sale.total_amount_minor) !== event.amountMinor || !currencyMatches(sale, event.currency)) return "reconciliation_exception";
  return event.paid ? "verified_payment" : "awaiting_payment";
}

/** Stripe reports the cumulative amount refunded, so it can never exceed the approved total. */
export function reconcileRefundEvent(
  sale: ApprovedSaleTotal,
  event: { refundedMinor: number; currency: string },
): "partially_refunded" | "refunded" | "reconciliation_exception" {
  const total = Number(sale.total_amount_minor);
  if (!Number.isSafeInteger(event.refundedMinor) || event.refundedMinor <= 0 || event.refundedMinor > total || !currencyMatches(sale, event.currency)) {
    return "reconciliation_exception";
  }
  return event.refundedMinor === total ? "refunded" : "partially_refunded";
}
