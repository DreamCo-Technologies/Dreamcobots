import type { Request } from "express";
import { timingSafeEqual } from "node:crypto";

export function billingOwnerAuthorized(req: Pick<Request, "header">): boolean {
  const expected = process.env.OWNER_BILLING_TOKEN;
  const authorization = req.header("authorization") ?? "";
  const provided = /^Bearer\s+(\S.*)$/i.exec(authorization)?.[1] ?? "";
  if (!expected || !provided) return false;
  const expectedBytes = Buffer.from(expected, "utf8");
  const providedBytes = Buffer.from(provided, "utf8");
  if (expectedBytes.length !== providedBytes.length) return false;
  return timingSafeEqual(expectedBytes, providedBytes);
}
