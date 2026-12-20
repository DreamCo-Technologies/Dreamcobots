import type { Request } from "express";
import { timingSafeEqual } from "node:crypto";

/** Separate high-entropy owner token for privileged repository actions. */
export function ownerActionAuthorized(req: Pick<Request, "header">): boolean {
  const expected = process.env.OWNER_ACTION_TOKEN;
  const provided = req.header("authorization")?.replace(/^Bearer\s+/i, "") ?? "";
  if (!expected || !provided || expected.length !== provided.length) return false;
  return timingSafeEqual(Buffer.from(expected), Buffer.from(provided));
}
