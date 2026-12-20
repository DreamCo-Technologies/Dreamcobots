import type { Request } from "express";
import { timingSafeEqual } from "node:crypto";

export function billingOwnerAuthorized(req: Pick<Request, "header">): boolean {
  const expected = process.env.OWNER_BILLING_TOKEN;
  const provided = req.header("authorization")?.replace(/^Bearer\s+/i, "") ?? "";
  if (!expected || !provided) return false;
  const expectedBytes = Buffer.from(expected, "utf8");
  const providedBytes = Buffer.from(provided, "utf8");
  if (expectedBytes.length !== providedBytes.length) return false;
  return timingSafeEqual(expectedBytes, providedBytes);
}
